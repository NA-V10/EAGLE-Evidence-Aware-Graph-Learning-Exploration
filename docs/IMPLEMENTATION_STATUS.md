# Implementation Status

Last updated: 2026-12-12. Legend: ✅ implemented and covered by tests · 🟡 implemented, partial or untested ·
⬜ not started. "MVP" = works and is tested, but simpler than the research-grade target.

Test suite: `pytest` → 158 passed, 2 skipped (the two Neo4j integration tests need `EAGLE_NEO4J_TEST_URI`; both pass against Neo4j 5.26 in Docker). Windows 11, Python 3.14.6. No external services or network are required: tests force offline providers and never read `.env`.

## Milestones

| Milestone | State | Notes |
|---|---|---|
| M1 Research | ✅ | 4 parallel research passes plus integration docs in `research/`. Five arXiv IDs spot-checked |
| M2 Foundations | ✅ | Config, canonical model, ontology, storage protocols, tests. Docker Compose written but **not run** (Docker daemon unavailable) |
| M3 Ingestion | ✅ MVP | Markdown, CSV, XLSX, PDF (pypdf), HTML, TXT, Python AST, repository walk with git commit. Idempotent and versioned |
| M4 Graph construction | ✅ MVP | Structural (deterministic), pattern, mention and LLM extractors. Entity resolution with proposals. Contradictions |
| M5 Baseline retrieval | ✅ | Vector, BM25, hybrid RRF, 1-hop graph (E1) |
| M6 AER | ✅ MVP | Planner, PPR, query-aware expansion, beam paths, greedy PCST, selection with relevance floor |
| M7 Evidence intelligence | ✅ MVP | Completeness engine, targeted expansion, bridge search, adaptive stopping, insufficient-evidence status, contradiction surfacing |
| M8 Evaluation | 🟡 | Harness, matched-budget metrics (R@T-filled) and runs 0–17, with real models since run 5, on 2Wiki, MuSiQue, HotpotQA and private documents, for retrieval and answers. The 2Wiki test split (200–999) has not been run. No external baselines run (GraphRAG/LightRAG/HippoRAG) |
| M9 Production API | 🟡 | FastAPI with API keys, workspaces, ACL filtering, rate limiting, upload limits. In-memory only |

## Component detail

| Component | State | Limitations |
|---|---|---|
| Canonical document model | ✅ | Deterministic ids, `SourceLocation.cite()` |
| Markdown adapter | ✅ | Exact line ranges, sections, tables (rows carry column names), links, code fences |
| CSV / XLSX adapters | ✅ | Cell ranges, formulas. First row is assumed to be the header (flagged `header_inferred`) |
| PDF adapter (pypdf) | ✅ MVP | Page and paragraph only. No layout, tables or OCR. Docling ⬜ |
| HTML adapter | ✅ MVP | Static HTML only. No URL fetching connector yet (SSRF guard exists) |
| Code adapter | ✅ Python / 🟡 others | Python via `ast`. Other languages use line windows (tree-sitter ⬜) |
| DOCX / PPTX / JSON | ⬜ | Planned via Docling / dedicated adapter |
| Repository ingestion | ✅ MVP | Local directory + HEAD commit. GitHub API, issues/PRs and per-file history ⬜ |
| Chunking | ✅ | Structure-aware. Table rows and code symbols are their own chunks |
| Structural extractor | ✅ | Code DEFINES/IMPORTS/CALLS/INHERITS (cross-file resolution, unambiguous only). Table claims |
| LLM extractor | ✅ | Deferred and concurrent in `finalize()`, cost-capped. Run on 300 2Wiki passages (pilot) and the 338 prose passages of 33 private documents (run 18: 1,962 facts, 1 failure; no measurable answer gain). Prose only: table rows already give exact claims. Extraction quality is not yet measured |
| Pattern / mention extractors | ✅ | Low recall/precision, offline only |
| Entity resolution | ✅ | Prefix + token blocking. Proposals need approval (API endpoint exists) |
| Contradiction detection | ✅ | Unit normalization (time, bytes, %). Qualifiers come only from LLM claims |
| Versioning | ✅ | Retire old version, keep fact and claim history. World-time validity ⬜ |
| GraphStore: memory | ✅ | |
| GraphStore: Neo4j | ✅ MVP | `EAGLE_GRAPH_BACKEND=neo4j`. Integration-tested: same passages, scores, facts and contradictions as in memory on the test corpus. Holds the graph only; chunks, evidence and indexes stay in memory. One round trip per write, so loading is slow, and whole-graph PPR falls back to per-query subgraph export |
| Vector store: Qdrant · Postgres metadata | ⬜ | Settings and compose services exist |
| Embeddings | ✅ hashing / ✅ OpenAI-compatible | Built from `.env` via `eagle.factory`. Batched, retried and cached on disk. Smoke-tested live with `text-embedding-3-small` (1536-d) on the fixture corpus |
| PPR | ✅ | Matches `networkx.pagerank` to 1e-6. Hub dampening tested |
| Spreading activation | ✅ (unit) | Implemented and tested; **not wired into AER** (PPR + best-first used instead) |
| Beam paths · PCST | ✅ | Greedy PCST heuristic, not Goemans–Williamson |
| Communities | 🟡 | Louvain helper only. No summaries or global search |
| Planner | ✅ MVP | Rule-based. Open relations ("what does X depend on") supported. Paraphrases and implicit entities are missed |
| Completeness engine | ✅ | Text-mention fallback added after the 2Wiki run-1 failure |
| API | ✅ MVP | No persistence, no audit log yet |
| Observability | ⬜ | Per-query trace in results. Langfuse ⬜ |

## Known issues

1. The default pipeline (E7, hop following) beats hybrid only on 2Wiki dev (R@5 0.885 vs 0.699, run 7). On MuSiQue and HotpotQA it ties on R@5 and ranks the top results significantly worse (run 8). The opt-in LLM question splitting with a final pick (E9) has the best R@5 on MuSiQue, HotpotQA and 2Wiki dev (0.784 / 0.965 / 0.950, runs 10–13) and beats a same-model control on each. With it, the co-mention graph adds no recall and worsens top ranking on two of the three. The graph therefore no longer ranks passages when splitting is on (ADR-023). It takes 7–9 s per question, is opt-in in the API with a spending cap (tested with scripted models, not yet against the live provider). Over 300 questions, answers from its passages score F1 0.669, vs 0.523 for hybrid and 0.529 for the model answering from memory (runs 14–15); not significant on HotpotQA alone. On the 114 questions the model does not know from memory the gain over hybrid is borderline (+0.070 [−0.001, +0.145]). On 33 private documents (42 answerable questions, run 16) splitting, a single model pick and hybrid do not differ significantly (F1 0.831 / 0.867 / 0.801; 0.126 from memory). After table rows got their column names (run 17, the same questions): 0.952 / 0.902 / 0.840.
2. Entities that share a name are merged into one node (ids derive from the name). Likely cases are reported as `namesake` contradictions but not split (ADR-018).
3. Entity nodes are workspace-wide. Restricted-only entities can influence ranking (not content) for unauthorized callers.
4. `retrieve()` keeps per-call state on the retriever instance, so it is not thread-safe. The API creates one retriever per request.
