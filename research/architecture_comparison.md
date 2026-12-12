# Architecture Comparison: Graph RAG Systems vs. EAGLE

Companion to `competitor_analysis.md`, which holds the per-system evidence and the list of source files read. Everything here comes from code or docs read on 2026-12-11 unless it is marked *(unverified)*.

- MS-GR = Microsoft GraphRAG
- LR = LightRAG
- N4J = neo4j-graphrag-python
- LI-PG = LlamaIndex PropertyGraphIndex
- FDB = FalkorDB GraphRAG-SDK

## 1. Indexing pipeline

| System | Chunk → extraction | Entity resolution | Summaries / hierarchy | LLM calls at index time |
|---|---|---|---|---|
| MS-GR | LLM entity+relation tuples per chunk, plus gleaning (default 1); optional claims; "Fast" mode uses NLP noun phrases + co-occurrence | Exact `(title,type)` grouping | LLM description summarization; hierarchical Leiden (graspologic-native) → LLM community reports per level | High: extraction + summaries + reports for every community and level |
| LR | LLM entity+relation(+keywords) per chunk, plus gleaning; JSON or delimited | Exact name | LLM description merge when over the limit; **no communities** | Medium: extraction + occasional summaries |
| N4J | LLM extraction guided by schema (user / FREE / EXTRACTED) + pruning | Exact by default; optional fuzzy (rapidfuzz) or spaCy semantic, O(n²) per label, APOC merge | None | Low-medium: extraction only |
| LI-PG | Pluggable path extractors (simple / schema / dynamic LLM, implicit) | Store-dependent *(not checked)* | None | Low-medium |
| RAPTOR | No graph; UMAP+GMM soft clustering of chunks, recursive LLM summaries | n/a | Summary tree | Medium: one summary per cluster per layer |
| G-Retriever | None (works on existing KGs) | n/a | n/a | None (needs GNN/LLM training) |
| KAG | Schema-constrained + schema-free + outline/summary/table extractors; schema alignment | Aligners *(details unverified)* | Summaries / outlines | High *(unverified)* |
| Cognee | `cognify` pipeline + "memify" post-passes (consolidate entities, conflict review, cross-connect) | Consolidation passes | Summaries | Medium-high |
| FDB | Chunking strategies, coref, extraction, LLM-verified resolution | Hard / soft threshold + LLM YES/NO, identifier guards | n/a | Medium |

## 2. Graph schema

| System | Node types | Edge model | Lexical (chunk) layer |
|---|---|---|---|
| MS-GR | Entity (title, type, description, text_unit_ids, rank), Community, CommunityReport, Covariate/Claim, TextUnit, Document | Relationship(source, target, description, weight=sum, text_unit_ids, rank); **treated as undirected for clustering** | Tables (parquet), not graph edges |
| LR | Entity (name, type, description, source_id, file_path, created_at) | Relation (keywords, description, weight, source_id); **undirected by prompt** | Chunk KV + chunk vectors |
| N4J | User schema labels + `__Entity__` | Typed relationships (schema) | `Document`, `Chunk`, `FROM_DOCUMENT`, `NEXT_CHUNK`, `FROM_CHUNK` |
| LI-PG | EntityNode, ChunkNode | Relation + `triplet_source_id`; `SOURCE` rel | Chunk nodes |
| FDB | Entities (ontology) | RELATES edges (vector-indexed facts) | `MENTIONED_IN` edges with **char spans + evidence text** |
| Cognee | DataPoints (Entity, …, **FactConflict**) | Triplets | Chunks |

## 3. Retrieval modes

| System | Modes | Seed selection | Expansion | Stop criterion |
|---|---|---|---|---|
| MS-GR | local, global (map-reduce), DRIFT, basic | Entity description vectors (top 10, 2x oversample) | 1-hop: in-network edges first, then out-network edges ranked by shared links; community reports | Token budget (fixed proportions); global: dynamic community selection by LLM rating; DRIFT: `n_depth`, `k_followups` |
| LR | local, global, hybrid, mix (default), naive, bypass | LLM low/high keywords → entity vectors / **relation vectors**; + chunk vectors in mix | 1-hop (entities ↔ incident edges) | Per-type token budgets |
| N4J | Vector, VectorCypher, Hybrid, HybridCypher, Text2Cypher, Tools, external (Qdrant/Pinecone/Weaviate) | Vector and/or full-text (max-normalized, naive/linear fusion) | User-written Cypher `retrieval_query` | `top_k` |
| LI-PG | Vector-context, LLM-synonym, Text2Cypher, Cypher-template, custom | Vector / LLM synonyms | `path_depth` (default 1) | `top_k`, limit |
| RAPTOR | Collapsed tree / tree traversal | Embedding top-k or threshold | Tree layers | `max_tokens` |
| G-Retriever | PCST subgraph | Top-k node and edge cosine prizes | **PCST connected subgraph** | Prize/cost optimum |
| KAG | Logical-form planner → `kg_cs` → `kg_fr` (PPR) → `rc` | Schema-exact one-hop, PPR | PPR over graph → chunks | **Break as soon as any SPO is found** |
| Cognee | ~20 SearchTypes incl. COT, context-extension, decomposition, TEMPORAL | Vector / triplet | Iterative triplet fetching | **No new triplets**, or 4 rounds |
| FDB | Multi-path (relates, entity_cypher, entity_fulltext, expansion 1-2 hop, chunks) + LLM path router | Edge-vector + name + full-text | 1-2 hop | Latency budget; router falls back to all paths |

## 4. Provenance granularity

| System | Finest provenance unit | Relation-level provenance | Answer citation |
|---|---|---|---|
| MS-GR | Chunk (text_unit_ids) | Yes (chunk ids) | `[Data: Sources/Entities/Relationships/Reports/Claims (ids)]` |
| LR | Chunk (`source_id`) + file_path | Yes | Document-level references list (≤5) |
| N4J | Chunk | **No** (entity→chunk only; inferred) | Retriever items |
| LI-PG | Chunk (`triplet_source_id`) | Yes | Source nodes |
| FDB | **Character span + sentence window** | Via MENTIONED_IN on entities | *(not checked)* |
| Cognee | Fact / DataPoint with `sources` on conflicts | Yes (triplets) | *(not checked)* |
| MS-GR claims | Verbatim source quotes | n/a | — |

None of the systems attaches provenance to *summarized* text (entity descriptions, community reports). Once text is summarized, attribution at the level of individual statements is lost.

## 5. Incremental updates

| System | Add docs | Delete docs | Re-cluster / recompute |
|---|---|---|---|
| MS-GR | Yes (`standard-update`); delta indexed separately and merged; new docs detected by **title** | **No**: deleted docs are computed but not applied | **No global re-clustering**: delta communities are appended with offset ids; affected entities are re-summarized |
| LR | Yes (natural upsert/merge); content-hash dedup | **Yes**: affected entities/relations are rebuilt from cached per-chunk extractions | n/a (no communities) |
| N4J | Rerun pipeline; resolver merges afterwards | Not built in *(not found)* | n/a |
| RAPTOR | **No** (full rebuild; `add_to_existing` commented out) | No | Full |
| Cognee | Yes (`cognify` on new data + memify passes) | *(not checked)* | Memify passes |
| FDB | Yes (`backfill.py`, cached chunk extraction) *(details unverified)* | *(not checked)* | — |

## 6. Temporal support

| System | Temporal model |
|---|---|
| MS-GR | Only optional claims (`start_date`, `end_date`); off by default |
| LR | Ingestion `timestamp`/`created_at` only (not validity) |
| N4J, LI-PG, RAPTOR, G-Retriever, FDB | None found |
| KAG | Not checked |
| Cognee | **TEMPORAL search**: LLM extracts a query interval (`QueryInterval`); conflicts typed `time_varying` vs `fixed` |

## 7. Contradiction handling

| System | Approach | Structural? |
|---|---|---|
| MS-GR | Summarization prompt: "resolve the contradictions… single coherent summary" | No (information destroyed) |
| LR | Summarization prompt: separate homonyms; otherwise "present both viewpoints with noted uncertainty" | No (free text) |
| N4J | `apoc.refactor.mergeNodes` with `properties:'discard'` | No (information lost) |
| KAG | Not observed | — |
| Cognee | **`FactConflict`** node: attribute, competing values, sources, kind, status, selected/rejected facts, resolver, reason; offline review pipeline + user resolution | **Yes** |
| Others | None | — |

## 8. Storage backends

| System | Graph | Vector | KV / metadata |
|---|---|---|---|
| MS-GR | In-memory (pandas / NetworkX) + parquet tables | LanceDB, Azure AI Search, CosmosDB | File, Blob, Cosmos |
| LR | NetworkX, **Neo4j**, Memgraph, **Postgres**, Mongo | **Qdrant**, Milvus, FAISS, NanoVectorDB, OpenSearch, **Postgres** | JSON, Redis, Mongo, **Postgres** |
| N4J | **Neo4j** | Neo4j vector index; external **Qdrant**, Pinecone, Weaviate | Neo4j |
| LI-PG | Many (Neo4j, Memgraph, Nebula, Falkor, in-memory …) *(store list unverified)* | Any LlamaIndex vector store | — |
| FDB | FalkorDB | FalkorDB vector index | FalkorDB |
| Cognee | Multiple adapters *(unverified list)* | Multiple | Relational DB *(unverified)* |

## 9. License

| System | License (verified) |
|---|---|
| Microsoft GraphRAG | MIT |
| LightRAG | MIT |
| neo4j-graphrag-python | Apache-2.0 (pyproject; GitHub API reports NOASSERTION) |
| LlamaIndex | MIT |
| RAPTOR | MIT |
| G-Retriever | MIT |
| KAG | Apache-2.0 |
| Cognee | Apache-2.0 |
| FalkorDB GraphRAG-SDK | Apache-2.0 |

All are permissive. Reusing *ideas* is unrestricted. Copying code requires keeping the license notices, plus the NOTICE file for Apache-2.0.

## 10. Cost profile (qualitative; no benchmark numbers quoted)

| System | Index cost | Query cost | Notes |
|---|---|---|---|
| MS-GR Standard | Highest (extraction + summaries + reports for every community and level) | Local: 1 call; Global: N map calls + reduce; DRIFT: primer folds + depth × k_followups local searches + reduce | README explicitly warns about index cost; FastGraphRAG lowers index cost |
| LR | Medium | 1 keyword call + 1 answer call (+ optional rerank) | No community layer, so cheap incremental updates |
| N4J | Low-medium | 0 LLM calls for vector/hybrid retrievers; 1 for Text2Cypher | Resolver is O(n²) in CPU |
| RAPTOR | Medium | Embedding only + answer | Full rebuild on change |
| KAG | High *(unverified)* | Planner + multiple executor calls | |
| Cognee | Medium-high | Varies by SearchType (up to 4 extension rounds) | |
| FDB | Medium | Optional 1 router call; latency budget enforced | |

---

## Implications for EAGLE

Concrete gaps that no inspected system fills, each with the design direction it suggests.

1. **Evidence completeness checking is missing everywhere.** Every system stops on a token budget, `top_k`, a fixed depth, novelty exhaustion (Cognee) or "any triple found" (KAG `break_judge`). None checks whether the retrieved evidence *covers the query's information needs*.
   - EAGLE's checker should decompose the query into required evidence slots (entities, relations, constraints, time scope) and test coverage per slot. Unfilled slots should drive the next expansion step, as in DRIFT follow-ups but at the graph level.
   - The output should be an explicit "insufficient evidence" signal instead of a hallucinated answer.
2. **Adaptive, query-aware multi-hop expansion.** All primary systems expand 1 hop (MS-GR local, LR), or follow a fixed `path_depth` or user-written Cypher (N4J, LI-PG). FDB reaches 2 hops.
   - AER should pick frontiers by query relevance and evidence gaps. GraphRAG's in-network-first plus shared-neighbor heuristic is a cheap prior.
   - Use **PCST (G-Retriever)** or **PPR (KAG)** as principled objectives for connecting seeds into a compact evidence subgraph.
   - Expose depth and breadth budgets as in DRIFT (`n_depth`, `k_followups`).
3. **Multi-path retrieval with an explicit fusion and fallback policy.** FDB's five gateable paths plus router-with-fallback, LR's entity-vector vs. **relation-vector** split, and N4J's max-normalized hybrid fusion are the parts to combine.
   - EAGLE should record which path contributed each evidence item (LR's per-stage `retrieval_diagnostics` is a model) so that the completeness checker can reason about which paths have not yet been tried.
4. **Statement-level provenance that survives summarization.** At best, systems keep chunk ids (MS-GR, LR) or mention spans (FDB). Summaries (descriptions, community reports) lose attribution.
   - EAGLE should store atomic facts/claims, each with a chunk id + char span + verbatim quote (combining FDB's spans with the MS-GR claim schema).
   - Any summary should carry the fact ids it was built from.
   - Relationship-level provenance is mandatory (N4J lacks it).
5. **Contradictions as first-class data, not prompt instructions.** MS-GR and N4J destroy conflicts, and LR keeps them only in free text. Cognee's `FactConflict` (time-varying vs. fixed, values, sources, status, resolution) is the reference design.
   - EAGLE should detect conflicts at ingest, keep every competing assertion, and surface conflicts in retrieved evidence sets.
   - The completeness checker should treat an unresolved conflict on a required slot as "evidence present but contested".
6. **Temporal validity.** Only Cognee (query intervals) and MS-GR claims (date ranges, off by default) model time. LR's timestamps are ingestion times.
   - EAGLE should store `valid_from`/`valid_to` and the observation/ingest time separately on facts and edges (bitemporal).
   - It should extract the query time scope and filter or rank evidence by it. Time-varying attributes should not be flagged as contradictions when their validity intervals differ.
7. **Robust, scalable entity resolution.** Exact-name merging (MS-GR, LR, N4J default) causes duplicates and homonym conflation. N4J's fuzzy/semantic resolver is O(n²).
   - Adopt FDB's tiered approach (hard threshold, soft threshold with LLM verification, identifier guards such as `GPT-3` vs `GPT-4`).
   - Use blocking or ANN candidate generation via Qdrant instead of all-pairs comparison.
   - Keep merge decisions reversible and logged in Postgres.
8. **True incremental maintenance, including deletes.** MS-GR does not apply deletes and never re-clusters. RAPTOR rebuilds everything. LR's "rebuild affected entities from cached per-chunk extractions" is the best pattern.
   - EAGLE should persist per-chunk extraction records (Postgres) so that it can delete, re-extract or re-resolve locally.
   - If EAGLE adds communities or summaries, it needs a dirty-region recomputation policy.
9. **Topology fit.** N4J's `QdrantNeo4jRetriever` id-join pattern (Qdrant payload id → Neo4j node property, then a Cypher expansion) and LR's storage abstraction (`BaseGraphStorage` with batch degree and edge APIs, which already ships Neo4j, Qdrant and Postgres implementations) are directly relevant to EAGLE's Neo4j+Qdrant+Postgres stack.
   - Design the AER graph interface around **batch** neighbor, degree and edge fetches to avoid N+1 round-trips.
10. **Cost discipline.** MS-GR's community reports dominate index cost and go stale under incremental updates.
    - EAGLE should make summary layers optional or lazy (built on demand for global questions), as a FastGraphRAG-like option.
    - It should spend LLM calls at query time only when the completeness checker reports a gap.
    - Report per-query token and LLM-call accounting (MS-GR's search results already track `llm_calls`/`prompt_tokens` per stage).

## References
- https://github.com/microsoft/graphrag (paper arXiv:2404.16130)
- https://github.com/HKUDS/LightRAG (paper arXiv:2410.05779)
- https://github.com/neo4j/neo4j-graphrag-python
- https://github.com/run-llama/llama_index
- https://github.com/parthsarthi03/raptor (paper arXiv:2401.18059)
- https://github.com/XiaoxinHe/G-Retriever (paper arXiv:2402.07630)
- https://github.com/OpenSPG/KAG (paper arXiv:2409.13731)
- https://github.com/topoteretes/cognee
- https://github.com/FalkorDB/GraphRAG-SDK
