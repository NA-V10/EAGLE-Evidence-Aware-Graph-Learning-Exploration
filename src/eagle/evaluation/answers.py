"""Answer quality: does the same model answer correctly from the passages each retrieval system selects?

  python -m eagle.evaluation.answers --set musique:200:100 --set hotpotqa:200:100 --budget-inr 15 --out DIR

Systems: hybrid, the model-pick control, question splitting with the final pick, and ``closed_book`` (no passages),
which shows how much the model already knows about these public datasets. Every system uses the same model and, apart
from closed_book, the same prompt; only the passages differ.

Scoring is deterministic (no LLM judge): SQuAD-style exact match and token F1 against the gold answer and its aliases.
Exact match undercounts correct answers that are worded differently, equally for every system.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import string
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import BaseModel

from eagle.evaluation.datasets import load_hipporag_corpus, load_hipporag_queries
from eagle.evaluation.metrics import paired_bootstrap
from eagle.evaluation.runner import PICK, SPLIT_PICK_NG, Experiment, build_passage_kb
from eagle.llm.base import BudgetExceeded, LLMError, StructuredLLM, wrap_data

HYBRID, CLOSED = "E0h_hybrid", "closed_book"
SYSTEMS = (HYBRID, PICK, SPLIT_PICK_NG, CLOSED)

_FORM = """Give only the shortest exact answer: a name, place, date, number, or yes/no. No sentence, no explanation."""
_GROUNDED = f"""Answer the question using only the passages. {_FORM}
If the passages do not contain enough to answer, return an empty answer."""
_CLOSED = f"""Answer the question from your own knowledge. {_FORM}
If you do not know, return an empty answer."""


class _Answer(BaseModel):
    answer: str = ""


def normalize_answer(s: str) -> str:
    s = "".join(c for c in s.lower() if c not in string.punctuation)
    return " ".join(re.sub(r"\b(a|an|the)\b", " ", s).split())


def exact_match(pred: str, golds: list[str]) -> float:
    return float(bool(normalize_answer(pred)) and any(normalize_answer(pred) == normalize_answer(g) for g in golds))


def f1(pred: str, golds: list[str]) -> float:
    def one(g: str) -> float:
        p, t = normalize_answer(pred).split(), normalize_answer(g).split()
        if {"yes", "no"} & {" ".join(p), " ".join(t)} and p != t:
            return 0.0  # official rule: yes/no earns no partial credit
        same = sum((Counter(p) & Counter(t)).values())
        return 2 * same / (len(p) + len(t)) if same else 0.0
    return max(map(one, golds), default=0.0)


def _bare(reply: str) -> _Answer | None:
    """Asked for "only the shortest answer", the model often replies with just that, without JSON. That is an answer:
    retrying costs money, and counting it as unanswered would be wrong."""
    text = reply.strip().strip("`\"'").strip()
    return _Answer(answer=text) if "\n" not in text and len(text) <= 200 else None


def answer(llm: StructuredLLM, question: str, passages: list[str] | None) -> str:
    if passages is None:
        return llm.generate(_Answer, _CLOSED, f"Question: {question}", from_text=_bare).answer.strip()
    body = "\n\n".join(f"[{i}] {p}" for i, p in enumerate(passages, 1))
    return llm.generate(_Answer, _GROUNDED, f"Question: {question}\n\nPassages:\n{wrap_data(body)}",
                        from_text=_bare).answer.strip()


def answer_all(llm: StructuredLLM, items: list[tuple[str, list[str] | None]], workers: int = 4) -> list[dict]:
    """One {"answer", "error"} per item. A spent budget stops everything: a partly answered system is not a score."""
    def one(it):
        try:
            return {"answer": answer(llm, *it), "error": None}
        except BudgetExceeded:
            raise
        except LLMError as e:
            return {"answer": "", "error": str(e)[:200]}
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(one, items))


class _ByChunk(Experiment):
    def _key(self, chunk_id: str) -> str:
        return chunk_id


def _norm(s: str) -> str:
    return re.sub(r"[^\w.%₹$]+", " ", s.lower()).strip()


def evidence_found(evidence: list[list[dict]], chunks: list) -> bool:
    """Every evidence item is covered: one of its alternative quotes is in a selected chunk of that document."""
    have = [(c.metadata["uri"], f"{_norm(c.reading_text())} | {_norm(c.text)}") for c in chunks]  # quotes may be raw table rows
    return all(any(uri == e["doc"] and _norm(e["quote"]) in t for e in alts for uri, t in have) for alts in evidence)


def load_documents(folder: str, kb) -> None:
    root = Path(folder)
    for f in sorted(p for p in root.rglob("*") if p.is_file()):
        rep = kb.ingest_bytes(f.read_bytes(), f.relative_to(root).as_posix(), finalize=False)
        if rep.status != "created":
            raise SystemExit(f"[eagle] cannot read {f}: {rep.status} {rep.warnings}")
    kb.finalize()


def summarize(rows: list[dict]) -> dict:
    full = [r for r in rows if r["all_gold"]]
    mean = statistics.mean
    return {"n": len(rows), "EM": round(mean(r["em"] for r in rows), 4), "F1": round(mean(r["f1"] for r in rows), 4),
            "no_answer": round(mean(not r["answer"] for r in rows), 4),
            # answered, but with no word in common with the gold answer
            "wrong": round(mean(bool(r["answer"]) and r["f1"] == 0 for r in rows), 4),
            "all_gold_in_context": round(len(full) / len(rows), 4),
            "F1_when_all_gold": round(mean(r["f1"] for r in full), 4) if full else None,
            "errors": sum(bool(r["error"]) for r in rows)}


def main(argv: list[str] | None = None) -> None:
    from eagle.config import Settings
    from eagle.factory import build_kb, build_splitter

    ap = argparse.ArgumentParser()
    ap.add_argument("--set", action="append", default=[], help="dataset:offset:count, e.g. musique:200:100")
    ap.add_argument("--docs", help="folder of own documents, with --questions (JSON: question, answer, evidence quotes)")
    ap.add_argument("--questions")
    ap.add_argument("--data", default="data/hipporag2")
    ap.add_argument("--systems", nargs="*", default=list(SYSTEMS))
    ap.add_argument("--budget-inr", type=float, required=True)
    ap.add_argument("--budget-name", default="answer-quality")
    ap.add_argument("--out", required=True)
    ap.add_argument("--extract-budget-inr", type=float, default=None,
                    help="with --docs: LLM fact extraction from text passages first, capped in rupees (separate budget)")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    settings = Settings()
    splitter = build_splitter(settings, budget_inr=args.budget_inr, budget_name=args.budget_name)
    llm, spent0 = splitter.llm, splitter.ledger.spent()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    saved = out / "contexts.json"  # selected passages per question, so a resumed run need not rebuild the indexes
    contexts = json.loads(saved.read_text(encoding="utf-8")) if saved.exists() else {}
    work: dict[str, dict] = {}
    extraction = None
    for spec in args.set:
        name, lo, n = spec.split(":")
        corpus = load_hipporag_corpus(f"{args.data}/{name}_corpus.json")
        qs = load_hipporag_queries(f"{args.data}/{name}.json", corpus=corpus)[int(lo): int(lo) + int(n)]
        text = {p.key: p.text for p in corpus}
        need = [s for s in args.systems if s != CLOSED]
        have = contexts.setdefault(name, {})  # question id -> system -> passage keys
        if not all(s in have.get(q.id, {}) for q in qs for s in need):
            kb, uris = build_passage_kb(corpus, build_kb(settings, llm_extract=False))
            fns = Experiment(kb, uris, splitter).systems()
            for q in qs:
                have[q.id] = {s: list(dict.fromkeys(k for k, _ in fns[s](q.question)[0])) for s in need}
            saved.write_text(json.dumps(contexts), encoding="utf-8")
            del kb, fns
        ctx = {s: [have[q.id][s] for q in qs] for s in need}
        work[name] = {"qs": qs, "text": text, "ctx": ctx}
        print(f"[progress] {name}: contexts ready, ₹{splitter.ledger.spent() - spent0:.2f} spent", file=sys.stderr, flush=True)

    if args.docs:
        from eagle.evaluation.datasets import BenchQuery

        ledger = None
        if args.extract_budget_inr:
            from eagle.llm.budget import SpendLedger

            ledger = SpendLedger(Path(settings.data_dir) / "spend.sqlite", f"{args.budget_name}-extraction",
                                 args.extract_budget_inr)
        kb = build_kb(settings, llm_extract=bool(ledger), extraction_ledger=ledger)
        load_documents(args.docs, kb)
        if ledger is not None:
            extraction = {**kb.extraction_log, "spent_inr": round(ledger.spent(), 2), **kb.stats()}
            print(f"[progress] extraction: {extraction}", file=sys.stderr, flush=True)
            if kb.extraction_log["deferred_budget"]:
                raise SystemExit("[eagle] extraction stopped at the spending cap; results would mix two graphs")
        fns = _ByChunk(kb, {}, splitter).systems()
        items = json.loads(Path(args.questions).read_text(encoding="utf-8"))
        text = {c.id: c.reading_text() for c in kb.chunks.values()}
        for name, keep in (("own_docs", True), ("own_docs_unanswerable", False)):  # unanswerable: see no_answer
            raw = {x["id"]: x for x in items if x["answerable"] is keep}
            qs = [BenchQuery(id=i, question=x["question"], gold=set(), answerable=keep, qtype=x["type"],
                             answer=x["answer"], meta={"answer_aliases": x["answer_aliases"]}) for i, x in raw.items()]
            ctx = {s: [[k for k, _ in fns[s](q.question)[0]] for q in qs] for s in args.systems if s != CLOSED}
            work[name] = {"qs": qs, "text": text, "ctx": ctx, "found": lambda q, k, raw=raw, keep=keep: keep and evidence_found(
                raw[q.id]["evidence"], [kb.chunks[c] for c in k])}
            print(f"[progress] {name}: contexts ready, ₹{splitter.ledger.spent() - spent0:.2f} spent", file=sys.stderr,
                  flush=True)

    results: dict[str, dict[str, list[dict]]] = {d: {} for d in work}
    stopped = None
    for d, w in work.items():  # one dataset at a time, so a spent budget still leaves complete comparisons
        try:
            for s in args.systems:
                keys = w["ctx"].get(s) or [None] * len(w["qs"])
                items = [(q.question, None if k is None else [w["text"][x] for x in k]) for q, k in zip(w["qs"], keys)]
                results[d][s] = [
                    {"id": q.id, "question": q.question, "gold_answer": q.answer, **a, "context": k,
                     "all_gold": k is not None and (w["found"](q, k) if "found" in w else q.gold <= set(k)),
                     "em": exact_match(a["answer"], [q.answer or "", *q.meta["answer_aliases"]]),
                     "f1": f1(a["answer"], [q.answer or "", *q.meta["answer_aliases"]])}
                    for q, k, a in zip(w["qs"], keys, answer_all(llm, items))]
                print(f"[progress] {d} {s}: {summarize(results[d][s])}", file=sys.stderr, flush=True)
        except BudgetExceeded as e:
            stopped = f"{d} {s} not completed: {e}"
            print(f"[eagle] {stopped}", file=sys.stderr, flush=True)
            break

    lines = ["# Answer quality", "", f"sets: {args.set}, model: {settings.llm_model}, "
             f"spent ₹{splitter.ledger.spent() - spent0:.2f} (cap ₹{args.budget_inr}), stopped: {stopped}", ""]
    summary, tests = {}, {}
    for d, by in results.items():
        summary[d] = {s: summarize(r) for s, r in by.items()}
        cols = ["EM", "F1", "no_answer", "wrong", "all_gold_in_context", "F1_when_all_gold", "errors"]
        lines += [f"## {d}", "", "| system | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
        lines += [f"| {s} | " + " | ".join(str(v[c]) for c in cols) + " |" for s, v in summary[d].items()]
        lines.append("")
        for base in (HYBRID, PICK, CLOSED):
            if SPLIT_PICK_NG in by and base in by:
                for m in ("em", "f1"):
                    t = paired_bootstrap([r[m] for r in by[base]], [r[m] for r in by[SPLIT_PICK_NG]], n=5000)
                    tests[f"{d}: splitting vs {base} ({m})"] = t
                    lines.append(f"- splitting vs {base} ({m}): {t['delta']:+.3f} [{t['ci_low']:+.3f}, {t['ci_high']:+.3f}]")
        lines.append("")
    (out / "results.json").write_text(json.dumps({"summary": summary, "significance": tests, "per_query": results,
                                                  "stopped": stopped, "extraction": extraction}, indent=1), encoding="utf-8")
    (out / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
