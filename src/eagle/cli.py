"""Command-line entry point.

  eagle ask --path tests/fixtures/corpus "How is the Ingest Service related to the Platform Cluster?"
  eagle ask --path ./docs --json "..."
  eagle eval ...            (alias of python -m eagle.evaluation.runner)

The MVP knowledge base is in-memory, so ``ask`` ingests the path and queries in one process.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "eval":
        from eagle.evaluation.runner import main as eval_main
        eval_main(argv[1:])
        return
    ap = argparse.ArgumentParser(prog="eagle")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ask = sub.add_parser("ask", help="ingest a path and ask a question")
    ask.add_argument("--path", required=True, action="append")
    ask.add_argument("--json", action="store_true")
    ask.add_argument("--offline", action="store_true",
                     help="ignore .env providers: hashing embedder, no LLM (no network, no cost)")
    ask.add_argument("--llm-extract", action="store_true", help="LLM extraction at ingestion (one call per chunk)")
    ask.add_argument("question")
    args = ap.parse_args(argv)

    from eagle.config import Settings
    from eagle.factory import build_kb, describe
    from eagle.knowledge_base import KnowledgeBase
    from eagle.retrieval.aer import AdaptiveEvidenceRetriever

    from eagle.factory import MissingCredentialError

    try:
        kb = KnowledgeBase() if args.offline else build_kb(Settings(), llm_extract=args.llm_extract or None)
    except MissingCredentialError as e:
        sys.exit(f"[eagle] {e}  (or pass --offline)")
    for p in args.path:
        reports = kb.ingest_path(Path(p))
        bad = [r for r in reports if r.status in ("rejected", "unsupported")]
        for r in bad:
            print(f"[skip] {r.uri}: {r.status} {r.warnings[:1]}", file=sys.stderr)
    print(f"[kb] {kb.stats()}", file=sys.stderr)
    print(f"[models] {describe(kb)}", file=sys.stderr)
    result = AdaptiveEvidenceRetriever(kb).retrieve(args.question)
    print(result.model_dump_json(indent=2) if args.json else result.to_text())


if __name__ == "__main__":
    main()
