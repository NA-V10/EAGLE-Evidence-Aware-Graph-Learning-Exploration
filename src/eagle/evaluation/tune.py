"""Dev-split tuning for AER (never touches test queries).

  python -m eagle.evaluation.tune --corpus data/hipporag2/2wikimultihopqa_corpus.json \
      --queries data/hipporag2/2wikimultihopqa.json --limit 100 --out evaluation/reports/tune_2wiki

Indexes once, then evaluates each config variant in GRID on dev queries [offset, offset+limit).
Refuses to run if that range extends past ``--dev-end`` (default 200: 2Wiki queries 200–999 are test).
Primary metric: Recall@2000 tokens filled from each system's full ranking (matched budget); also reports irrelevant-context ratio, tokens, latency.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

from eagle.config import AERConfig
from eagle.evaluation.datasets import load_hipporag_corpus, load_hipporag_queries
from eagle.evaluation.metrics import irrelevant_context_ratio, recall_at_k, recall_at_tokens
from eagle.evaluation.runner import add_model_args, build_passage_kb, kb_from_args
from eagle.ingestion.chunking import estimate_tokens
from eagle.retrieval.aer import AdaptiveEvidenceRetriever

BASE = AERConfig().score_weights


def _w(**kw) -> dict[str, float]:
    return {**BASE, **kw}


# Each variant changes one dimension from the default, so effects are attributable.
GRID: dict[str, dict] = {
    "default": {},
    "hybrid_heavy": {"score_weights": _w(hybrid=0.6, ppr=0.25, expansion=0.15)},
    "graph_heavy": {"score_weights": _w(hybrid=0.2, ppr=0.5, expansion=0.3)},
    "no_expansion_score": {"score_weights": _w(expansion=0.0)},
    "floor_0.2": {"min_relative_score": 0.2},
    "floor_0.5": {"min_relative_score": 0.5},
    "ppr_alpha_0.3": {"ppr_alpha": 0.3},
    "ppr_alpha_0.7": {"ppr_alpha": 0.7},
    "rrf_k_10": {"rrf_k": 10},
}


def evaluate(kb, uri_to_key, queries, cfg: AERConfig, budget: int = 2000) -> dict[str, float]:
    aer = AdaptiveEvidenceRetriever(kb, config=cfg)
    rows = []
    for q in queries:
        t0 = time.perf_counter()
        r = aer.retrieve(q.question)
        lat = (time.perf_counter() - t0) * 1000
        def kt(cid: str) -> tuple[str, int]:
            return uri_to_key[str(kb.chunks[cid].metadata.get("uri"))], estimate_tokens(kb.chunks[cid].text)
        rt = [kt(c.chunk_id) for c in r.chunks]
        full = [kt(c) for c in r.ranked_candidates]
        ranked = list(dict.fromkeys(k for k, _ in full))
        rows.append({"R@5": recall_at_k(ranked, q.gold, 5), f"R@{budget}fill": recall_at_tokens(full, q.gold, budget),
                     "irrelevant": irrelevant_context_ratio(rt, q.gold), "tokens": sum(t for _, t in rt),
                     "latency_ms": lat, "abstain": float(r.status == "insufficient_evidence")})
    return {k: round(statistics.mean(r[k] for r in rows), 4) for k in rows[0]}


def main(argv: list[str] | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--queries", required=True)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--dev-end", type=int, default=200)
    ap.add_argument("--variants", nargs="*")
    ap.add_argument("--out", required=True)
    add_model_args(ap)
    a = ap.parse_args(argv)
    if a.offset + a.limit > a.dev_end:
        sys.exit(f"refusing: queries [{a.offset}, {a.offset + a.limit}) exceed dev split end {a.dev_end}")
    passages = load_hipporag_corpus(a.corpus)
    queries = [q for q in load_hipporag_queries(a.queries, corpus=passages)[a.offset: a.offset + a.limit] if q.gold]
    t0 = time.perf_counter()
    kb, uri_to_key = build_passage_kb(passages, kb_from_args(a))
    print(f"indexed in {time.perf_counter() - t0:.0f}s; {kb.stats()}", flush=True)
    results = {}
    for name, overrides in GRID.items():
        if a.variants and name not in a.variants:
            continue
        cfg = AERConfig(**{**AERConfig().model_dump(), **overrides})
        results[name] = {"overrides": overrides, **evaluate(kb, uri_to_key, queries, cfg)}
        print(name, {k: v for k, v in results[name].items() if k != "overrides"}, flush=True)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "tune.json").write_text(json.dumps({"queries": [a.offset, a.offset + a.limit], "models": a.models,
                                               "embedder": kb.embedder.name, "results": results},
                                              indent=1), encoding="utf-8")
    cols = ["R@5", "R@2000fill", "irrelevant", "tokens", "latency_ms", "abstain"]
    lines = [f"# Dev tuning — queries [{a.offset}, {a.offset + a.limit}) of {Path(a.queries).name}", "",
             "| variant | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
    lines += [f"| {n} | " + " | ".join(str(r[c]) for c in cols) + " |" for n, r in results.items()]
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
