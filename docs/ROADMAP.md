# Roadmap

Ordered by expected value for the core research question (does evidence-aware adaptive graph retrieval
improve multi-hop evidence recall at matched budget?). Milestones refer to the original brief.

## Next (highest value)

1. **Real dense embeddings + LLM extraction on the 2Wiki dev split** (M5/M8). The offline graph is too sparse to
   test the hypothesis fairly (EXPERIMENT_LOG run 1: 68 entities for 6,119 passages). Needs an embedding endpoint and
   an LLM key. `OpenAICompatibleEmbedder` and `LLMExtractor` already exist; wire them into config and the runner CLI.
2. ~~Open-relation requirements~~ (done 2026-12-11). Next: requirements for implicit relations ("When did X's
   mother die?" → RELATION(X, mother, ?) + ATTRIBUTE(?, death date)). Coverage is only as strong as the plan.
3. **LLM planner (validated and merged with the rule plan)** for paraphrased or implicit questions. Measure plan quality.
4. **Tune on the dev split only**: RRF k, PPR α, hub β, expansion weights, `min_relative_score`. Then **one** run on
   test queries 200–999. Add MuSiQue (abstention via MuSiQue-Full).
5. **Entity visibility derived from evidence** (close the ACL score side-channel noted in ARCHITECTURE).

## Persistence & production (M9)

6. ~~Integration-test `Neo4jGraphStore`~~ (done 2026-12-19). Next: batched writes (UNWIND) and saving chunks and evidence, so Neo4j can restore a knowledge base after a restart.
7. Qdrant vector backend behind the `VectorIndex` interface; Postgres repository for documents, versions, chunks,
   evidence, facts, claims, proposals and audit log (Alembic migrations).
8. Background ingestion workers, job tracking, persistent workspaces, structured logging, Langfuse tracing.
9. URL/website connector using `check_url` (redirect re-validation, IP pinning) and a GitHub API connector
   (issues/PRs, per-file commit history).

## Capability expansion

10. Docling adapter (PDF layout, tables, DOCX, PPTX) mapped into the canonical model. tree-sitter for non-Python code.
11. Local push PPR (Andersen–Chung–Lang) to avoid exporting subgraphs; compare with the matrix PPR.
12. `pcst_fast` as an optional solver; compare against the greedy PCST at a matched budget.
13. Temporal: world-time validity extraction (`valid_from/until` from text), as-of queries, temporal question subset.
14. Communities: Leiden (graspologic/igraph) and extractive community summaries with evidence; route GLOBAL intents to them.
15. Graph health: isolated entities, unsupported edges, stale summaries, broken provenance → repair proposals.
16. Feedback pipeline (auditable; no retraining on unverified feedback); learning-to-retrieve for expansion weights.
17. Custom heterogeneous benchmark: grow `evaluation/datasets/orion_custom.json` into 150–300 **human-reviewed**
    questions using the annotation schema in `research/evaluation_methodology.md` §5.
