"""Reproducible retrieval experiments: E0..E6 ablation ladder on a passage corpus.

Usage:
  python -m eagle.evaluation.runner --corpus data/2wikimultihopqa_corpus.json \
      --queries data/2wikimultihopqa.json --limit 200 --out evaluation/reports/2wiki_dev
  python -m eagle.evaluation.runner --custom evaluation/datasets/orion_custom.json --corpus-dir tests/fixtures/corpus

All systems share the same index, embedder, chunker and token accounting. Every run writes the
full config, environment and per-query outputs next to the summary so results can be audited.
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable

from eagle import __version__
from eagle.evaluation.datasets import BenchQuery, load_custom, load_hipporag_corpus, load_hipporag_queries
from eagle.factory import describe
from eagle.evaluation.metrics import (
    abstention_scores,
    all_recall_at_k,
    irrelevant_context_ratio,
    mrr,
    ndcg_at_k,
    paired_bootstrap,
    precision_at_k,
    recall_at_k,
    recall_at_tokens,
)
from eagle.ingestion.chunking import estimate_tokens
from eagle.knowledge_base import KnowledgeBase
from eagle.retrieval.aer import AdaptiveEvidenceRetriever, AERFlags
from eagle.retrieval.indexes import Principal, reciprocal_rank_fusion

LADDER: dict[str, AERFlags] = {
    "E1_graph_1hop": AERFlags(True, False, False, False, False, False, use_hops=False),
    "E2_ppr": AERFlags(True, True, False, False, False, False, use_hops=False),
    "E3_query_aware_expansion": AERFlags(True, True, True, False, False, False, use_hops=False),
    "E4_multipath": AERFlags(True, True, True, True, False, False, use_hops=False),
    "E5_completeness": AERFlags(True, True, True, True, True, False, use_hops=False),
    "E6_contradictions": AERFlags(True, True, True, True, True, True, use_hops=False),
    "E7_hops": AERFlags(),  # the default pipeline: hybrid + PPR + hop following, completeness assessed once
}
# E1–E6 keep the settings they were measured with in runs 1–6, so the ablation stays comparable
LEGACY = {"score_weights": {"hybrid": 0.35, "ppr": 0.35, "expansion": 0.3, "one_hop": 0.2, "boost": 1.0},
          "max_rounds": 3}
SPLIT = "E8_question_splitting"
SPLIT_PICK = "E9_splitting_final_pick"  # E8, then the model orders the top passages for the whole question
# ablations: the same two systems with every graph component off (the steps themselves never use the graph)
SPLIT_NG, SPLIT_PICK_NG = "E8g_splitting_no_graph", "E9g_splitting_final_pick_no_graph"
NO_GRAPH = AERFlags(False, False, False, False, False, False, use_hops=False)
PICK = "E0p_hybrid_llm_pick"  # control: same model reads the top 20 hybrid passages, no question splitting
PICK_DEPTH = 20
SAME_BUDGET = "E0b_hybrid_E7_budget"  # control: hybrid cut, per query, to the tokens E7 used


class Experiment:
    def __init__(self, kb: KnowledgeBase, uri_to_key: dict[str, str], splitter=None) -> None:
        self.kb = kb
        self.splitter = splitter  # adds E8_question_splitting (LLM calls per query)
        self.split_log: list[dict] = []
        self.uri_to_key = uri_to_key

    def _key(self, chunk_id: str) -> str:
        c = self.kb.chunks[chunk_id]
        return self.uri_to_key.get(str(c.metadata.get("uri")), str(c.metadata.get("uri")))

    def _as_ranked(self, chunk_ids: list[str]) -> list[tuple[str, int]]:
        return [(self._key(c), estimate_tokens(self.kb.chunks[c].text)) for c in chunk_ids]

    def systems(self) -> dict[str, Callable[[str], tuple[list[tuple[str, int]], list[tuple[str, int]], bool]]]:
        """Each system returns (context, full_ranking, abstained).

        context      : what the system would hand to a generator (its own selection/budget)
        full_ranking : its complete ranked list (context first), used for rank metrics and for
                       *filled* matched-budget recall, where the evaluator fills exactly T tokens.
        """
        n = self.kb.config.max_chunks
        depth = 100
        p = Principal()

        def vector(q: str):
            ranked = self._as_ranked([c for c, _ in self.kb.chunk_vec.search(q, depth, p)])
            return ranked[:n], ranked, False

        def fused_ids(q: str):
            k = max(self.kb.config.candidates_per_retriever, depth)
            return reciprocal_rank_fusion({"dense": self.kb.chunk_vec.search(q, k, p),
                                           "lexical": self.kb.chunk_bm25.search(q, k, p)}, self.kb.config.rrf_k)[:depth]

        def hybrid(q: str):
            ranked = self._as_ranked([c for c, _, _ in fused_ids(q)])
            return ranked[:n], ranked, False

        out: dict[str, Callable] = {"E0_vector": vector, "E0h_hybrid": hybrid}
        for name, flags in LADDER.items():
            cfg = self.kb.config if flags.use_hops else self.kb.config.model_copy(update=LEGACY)
            aer = AdaptiveEvidenceRetriever(self.kb, flags=flags, config=cfg)

            def run(q: str, aer=aer):
                r = aer.retrieve(q)
                return (self._as_ranked([c.chunk_id for c in r.chunks]), self._as_ranked(r.ranked_candidates),
                        r.status == "insufficient_evidence")
            out[name] = run

        if self.splitter is not None:
            def split(q: str, name: str = SPLIT):
                n_pick = self.kb.config.split_pick if name in (SPLIT_PICK, SPLIT_PICK_NG) else 0
                cfg = self.kb.config.model_copy(update={"split_pick": n_pick, "split_use_graph": True})
                flags = NO_GRAPH if name in (SPLIT_NG, SPLIT_PICK_NG) else AERFlags()
                r = AdaptiveEvidenceRetriever(self.kb, splitter=self.splitter, config=cfg, flags=flags).retrieve(q)
                self.split_log.append({"system": name, "question": q, **next(t for t in r.trace if t["stage"] == "question_splitting")})
                if str(self.split_log[-1].get("fallback", "")).startswith("budget"):
                    # a run that silently switched to plain AER halfway would report a meaningless average
                    raise SystemExit(f"[eagle] {self.split_log[-1]['fallback']}; stopped before the results were mixed")
                return (self._as_ranked([c.chunk_id for c in r.chunks]), self._as_ranked(r.ranked_candidates),
                        r.status == "insufficient_evidence")

            def pick(q: str):
                from eagle.llm.base import BudgetExceeded, LLMError

                ids = [c for c, _, _ in fused_ids(q)]
                try:
                    chosen = [ids[i] for i in self.splitter.pick(q, [self.kb.chunks[c].reading_text() for c in ids[:PICK_DEPTH]])]
                except BudgetExceeded as e:
                    raise SystemExit(f"[eagle] {e}; stopped before the results were mixed") from None
                except LLMError:
                    chosen = []
                ranked = self._as_ranked(chosen + [c for c in ids if c not in chosen])
                return (ranked[:len(chosen)] or ranked[:n]), ranked, False
            out[PICK] = pick
            out[SPLIT] = split
            for name in (SPLIT_NG, SPLIT_PICK, SPLIT_PICK_NG):
                out[name] = lambda q, name=name: split(q, name)

        def hybrid_same_budget(q: str):
            budget = sum(t for _, t in out["E7_hops"](q)[0])
            _, ranked, _ = hybrid(q)
            context, used = [], 0
            for k, t in ranked:
                if used + t > budget:
                    break
                context.append((k, t))
                used += t
            return context, ranked, False
        out[SAME_BUDGET] = hybrid_same_budget
        return out

    def run(self, queries: list[BenchQuery], budgets=(1000, 2000), only: list[str] | None = None,
            baselines: tuple[str, ...] = ("E0_vector", PICK, SPLIT, SPLIT_NG, SPLIT_PICK_NG, "E0h_hybrid", "E2_ppr", SAME_BUDGET),
            test_metrics: tuple[str, ...] = ("R@2", "R@5", "MRR", "R@2000fill", "ctx_recall", "irrelevant_ratio", "tokens")) -> dict:
        per_query: dict[str, list[dict]] = {}
        summary: dict[str, dict] = {}
        for name, fn in self.systems().items():
            if only and name not in only:
                continue
            rows = []
            for q in queries:
                t0 = time.perf_counter()
                context, full, abstained = fn(q.question)
                lat = (time.perf_counter() - t0) * 1000
                ranked = list(dict.fromkeys(k for k, _ in full))
                ctx_keys = set(k for k, _ in context)
                row = {"id": q.id, "latency_ms": lat, "tokens": float(sum(t for _, t in context)),
                       "abstained": abstained, "answerable": q.answerable, "retrieved": ranked[:10]}
                if q.gold:
                    row.update({"R@2": recall_at_k(ranked, q.gold, 2), "R@5": recall_at_k(ranked, q.gold, 5),
                                "AR@5": all_recall_at_k(ranked, q.gold, 5), "P@5": precision_at_k(ranked, q.gold, 5),
                                "MRR": mrr(ranked, q.gold), "nDCG@10": ndcg_at_k(ranked, q.gold, 10),
                                # context-level: what the system actually selected
                                "ctx_recall": len(ctx_keys & q.gold) / len(q.gold),
                                "irrelevant_ratio": irrelevant_context_ratio(context, q.gold)})
                    for b in budgets:
                        row[f"R@{b}fill"] = recall_at_tokens(full, q.gold, b)  # matched budget, filled from ranking
                rows.append(row)
            per_query[name] = rows
            summary[name] = _summarize(rows)
            print(f"[progress] {name} done: {len(rows)} queries, "
                  f"R@5={summary[name].get('R@5')}, p50={summary[name]['latency_p50_ms']}ms", file=sys.stderr, flush=True)
        tests: dict[str, dict] = {}
        for base in baselines:
            if base not in per_query:
                continue
            for other in per_query:
                if other == base:
                    continue
                for m in test_metrics:
                    a = [r[m] for r in per_query[base] if m in r]
                    b = [r[m] for r in per_query[other] if m in r]
                    if a and len(a) == len(b):
                        tests[f"{other} vs {base} ({m})"] = paired_bootstrap(a, b, n=5000)
        return {"summary": summary, "significance": tests, "per_query": per_query}


def _summarize(rows: list[dict]) -> dict:
    out: dict[str, float] = {"n": len(rows)}
    keys = sorted({k for r in rows for k, v in r.items() if isinstance(v, float) and k not in ("latency_ms", "tokens")})
    for k in keys:
        vals = [r[k] for r in rows if k in r]
        out[k] = round(statistics.mean(vals), 4) if vals else float("nan")
    lats = sorted(r["latency_ms"] for r in rows)
    out["latency_p50_ms"] = round(lats[len(lats) // 2], 2)
    out["latency_p95_ms"] = round(lats[min(len(lats) - 1, int(0.95 * len(lats)))], 2)
    out["tokens_mean"] = round(statistics.mean(r["tokens"] for r in rows), 1)
    out["n_with_gold"] = sum(1 for r in rows if "R@5" in r)
    if any(not r["answerable"] for r in rows):
        out.update({k: round(v, 4) for k, v in abstention_scores(
            [r["abstained"] for r in rows], [not r["answerable"] for r in rows]).items()})
    else:
        out["abstain_rate"] = round(sum(r["abstained"] for r in rows) / len(rows), 4)
    return out


def build_passage_kb(passages, kb: KnowledgeBase | None = None) -> tuple[KnowledgeBase, dict[str, str]]:
    kb = kb or KnowledgeBase()
    uri_to_key: dict[str, str] = {}
    for i, p in enumerate(passages):
        uri = f"passage/{i:06d}.txt"
        uri_to_key[uri] = p.key
        kb.ingest_bytes(p.text.encode("utf-8"), uri, finalize=False)
    kb.finalize()
    return kb, uri_to_key


def add_model_args(ap: argparse.ArgumentParser) -> None:
    ap.add_argument("--models", choices=["offline", "env"], default="offline",
                    help="offline: hashing embedder, no LLM (default, free). env: providers from .env / EAGLE_* "
                         "(network calls, costs money; embeddings and completions are cached on disk)")
    ap.add_argument("--llm-extract", action="store_true",
                    help="with --models env: LLM extraction at ingestion (one call per text chunk)")
    ap.add_argument("--max-llm-chunks", type=int, default=None,
                    help="cost cap for --llm-extract: only the first N chunks (ingestion order) are LLM-extracted")
    ap.add_argument("--workers", type=int, default=8, help="concurrent LLM extraction calls")


def kb_from_args(args) -> KnowledgeBase:
    if args.models == "offline":
        if args.llm_extract:
            raise SystemExit("--llm-extract needs --models env")
        return KnowledgeBase()
    from eagle.config import Settings
    from eagle.factory import MissingCredentialError, build_kb

    try:
        kb = build_kb(Settings(), llm_extract=args.llm_extract, max_llm_chunks=args.max_llm_chunks,
                      workers=args.workers)
    except MissingCredentialError as e:
        raise SystemExit(f"[eagle] {e}") from None
    print(f"[models] {describe(kb)}", file=sys.stderr, flush=True)
    return kb


def to_markdown(result: dict, title: str, meta: dict) -> str:
    s = result["summary"]
    cols = ["R@2", "R@5", "AR@5", "MRR", "nDCG@10", "R@1000fill", "R@2000fill", "ctx_recall", "irrelevant_ratio",
            "tokens_mean", "latency_p50_ms", "latency_p95_ms", "abstain_rate", "abstain_f1"]
    cols = [c for c in cols if any(c in v for v in s.values())]
    lines = [f"# {title}", "", "```", json.dumps(meta, indent=2), "```", "",
             "| system | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
    for name, v in s.items():
        lines.append(f"| {name} | " + " | ".join(str(v.get(c, "")) for c in cols) + " |")
    if result["significance"]:
        lines += ["", "Paired bootstrap (5k resamples), delta = system − baseline. For irrelevant_ratio and tokens,"
                  " negative is better (p is the probability the system is NOT higher):", ""]
        for k, t in result["significance"].items():
            lines.append(f"- {k}: Δ={t['delta']:+.4f}, 95% CI [{t['ci_low']:+.4f}, {t['ci_high']:+.4f}], p={t['p_value']:.4f}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus")
    ap.add_argument("--queries")
    ap.add_argument("--custom")
    ap.add_argument("--corpus-dir")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--systems", nargs="*")
    ap.add_argument("--out", required=True)
    add_model_args(ap)
    ap.add_argument("--split-budget-inr", type=float, default=None,
                    help="with --models env: also run E8 (LLM question splitting). Hard cap in rupees on its total "
                         "LLM spend across all runs")
    ap.add_argument("--split-budget-name", default="question-splitting",
                    help="which budget the spend counts towards; each name has its own running total")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    t0 = time.perf_counter()
    kb = kb_from_args(args)
    if args.custom:
        root = Path(args.corpus_dir)
        uri_to_key: dict[str, str] = {}
        for f in sorted(root.rglob("*")):
            if f.is_file() and kb.registry.for_uri(f.name):
                rel = f.relative_to(root).as_posix()
                kb.ingest_bytes(f.read_bytes(), rel, finalize=False, repo_path=rel if f.suffix == ".py" else None)
                uri_to_key[rel] = rel
        kb.finalize()
        queries = load_custom(args.custom)
        dataset = args.custom
    else:
        passages = load_hipporag_corpus(args.corpus)
        kb, uri_to_key = build_passage_kb(passages, kb)
        queries = load_hipporag_queries(args.queries, corpus=passages)
        queries = queries[args.offset: args.offset + args.limit if args.limit else None]
        dataset = args.queries
    index_s = time.perf_counter() - t0
    splitter = None
    if args.split_budget_inr is not None:
        if args.models != "env":
            raise SystemExit("--split-budget-inr needs --models env")
        from eagle.config import Settings
        from eagle.factory import build_splitter

        splitter = build_splitter(Settings(), budget_inr=args.split_budget_inr, budget_name=args.split_budget_name)
        spent0 = splitter.ledger.spent()
    exp = Experiment(kb, uri_to_key, splitter)
    res = exp.run(queries, only=args.systems)
    meta = {"dataset": dataset, "n_queries": len(queries), "offset": args.offset, "eagle_version": __version__,
            "embedder": kb.embedder.name, "text_extractors": [e.name for e in kb.text_extractors],
            "models": describe(kb),
            "config": kb.config.model_dump(), "kb_stats": kb.stats(), "index_seconds": round(index_s, 1),
            "python": sys.version.split()[0], "platform": platform.platform(),
            "timestamp": datetime.now(UTC).isoformat()}
    if splitter is not None:
        res["split_log"] = exp.split_log
        meta["question_splitting"] = {
            "budget": args.split_budget_name, "cap_inr": splitter.ledger.limit, "spent_this_run_inr": round(splitter.ledger.spent() - spent0, 3),
            "spent_total_inr": round(splitter.ledger.spent(), 3), "llm_calls": splitter.llm.calls,
            "cached": splitter.llm.provider.hits,
            "fallbacks": sum("fallback" in x for x in exp.split_log)}
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps({"meta": meta, **res}, indent=1, default=str), encoding="utf-8")
    (out / "summary.md").write_text(to_markdown(res, f"EAGLE retrieval experiment — {Path(dataset).name}", meta),
                                    encoding="utf-8")
    print((out / "summary.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
