# EAGLE — Evidence-Aware Graph Learning & Exploration

EAGLE ingests heterogeneous sources (Markdown, CSV, Excel, PDF, HTML, text, Python repositories) into an
**evidence-linked knowledge graph**. It retrieves context with **AER (Adaptive Evidence Retrieval)**, which
returns the evidence and also reports:

- **why** each passage was retrieved (`reasons` per chunk, plus a stage trace),
- **what evidence supports** each fact (exact quote + page / line / cell / code symbol + source version),
- **what is missing** (per-requirement coverage: satisfied / partial / missing / conflicting),
- **whether the evidence is sufficient** (`answerable` | `partial` | `insufficient_evidence`),
- **what conflicts** (contradictions are surfaced with citations, never silently resolved).

> Status: research MVP. See [docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md) for what is
> tested and what is not, and [research/EXPERIMENT_LOG.md](research/EXPERIMENT_LOG.md) for measured results,
> including where AER does **not** yet beat simpler baselines.

## Quick start

```bash
python -m venv .venv && .venv/Scripts/activate        # Windows (use bin/activate elsewhere)
pip install -e ".[dev]"
pytest                                                 # offline; no services or API keys needed

eagle ask --path tests/fixtures/corpus "How is the Ingest Service related to the Platform Cluster?"
uvicorn eagle.api.app:app --reload                     # EAGLE_ENV=dev allows anonymous local access
```

Example (fixture corpus, offline defaults):

```
STATUS: answerable
COVERAGE: 1.00 (complete)
  [satisfied] evidenced connection between Ingest Service and Platform Cluster — evidenced path of length 4
EVIDENCE:
[1] (deployment.md — L5-6) The Message Queue is part of the Platform Cluster. ...
[2] (architecture.md — L7-8) The Ingest Service depends on the Message Queue. ...
REASONING PATHS:
- Ingest Service -> Message Queue -> L5-6 -> Platform Cluster
```

## Benchmarks

```bash
# HippoRAG 2 processed data: https://huggingface.co/datasets/osunlp/HippoRAG_2
eagle eval --corpus data/hipporag2/2wikimultihopqa_corpus.json \
           --queries data/hipporag2/2wikimultihopqa.json --limit 200 --out evaluation/reports/my_run
```

Runs the E0 (vector), E0h (hybrid), E1–E6 ablation ladder with matched token accounting, paired bootstrap
significance tests, and full config and per-query outputs. Queries 0–199 are the **dev** split; 200–999 are
held out as test.

## Layout

`src/eagle/` — canonical model, ingestion adapters, knowledge extraction, graph store and algorithms, AER retrieval,
evaluation, API. `research/` — literature, competitor and algorithm research. `docs/` — architecture, decisions,
status, roadmap. Details are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Configuration

Settings are read from environment variables (`EAGLE_*`) or `.env`; see [.env.example](.env.example). The
defaults are fully offline: a hashing embedder, which is a *lexical proxy* and not a semantic model, and
rule-based extractors. Use a real embedding model (`EAGLE_EMBEDDING_PROVIDER=openai_compatible`) and an LLM
extractor before comparing against published systems.
