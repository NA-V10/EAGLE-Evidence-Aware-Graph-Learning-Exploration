# Competitor Analysis: Graph-based RAG Systems (for EAGLE)

Research date: 2026-12-11. All code was read from the default branch of each GitHub repository on that date (via `raw.githubusercontent.com` and `api.github.com`). The repositories change quickly, so line-level details may drift.

**Legend**
- **VERIFIED**: I read the source file or doc named.
- **UNVERIFIED**: claimed in a README or paper, or inferred, and not checked in code.

EAGLE context: Python, Neo4j + Qdrant + Postgres. Core algorithm "AER" does query-aware adaptive graph expansion, multi-path retrieval and evidence-completeness checking.

---

## 1. Microsoft GraphRAG

- Repo: https://github.com/microsoft/graphrag. License: **MIT** (VERIFIED, GitHub API `spdx_id`, and file headers say "Licensed under the MIT License").
- Layout (VERIFIED): a monorepo under `packages/`: `graphrag` (core), `graphrag-llm` (LiteLLM-based completion and embedding, caching, rate limiting, cost registry), `graphrag-vectors` (LanceDB, Azure AI Search, CosmosDB), `graphrag-storage` (file, blob, Cosmos; parquet/csv tables), `graphrag-chunking`, `graphrag-input`, `graphrag-cache`. Package version 3.3.0 (from `packages/graphrag/pyproject.toml`).
- Paper: "From Local to Global: A Graph RAG Approach to Query-Focused Summarization", arXiv **2404.16130** (VERIFIED: the README links it).

### 1.1 Architecture summary

**Indexing pipeline** (VERIFIED, `graphrag/index/workflows/factory.py`): the pipeline is an ordered list of workflows. There are four methods: `Standard`, `Fast`, `StandardUpdate` and `FastUpdate`. The update variants run `load_update_documents`, then the normal workflows on the delta, then `update_final_documents`, `update_entities_relationships`, `update_text_units`, `update_covariates`, `update_communities`, `update_community_reports`, `update_text_embeddings` and `update_clean_state`.

1. **Chunking** into "text units" (`create_base_text_units`).
2. **Entity and relationship extraction** (VERIFIED, `prompts/index/extract_graph.py`, `index/operations/extract_graph/graph_extractor.py`):
   - The prompt asks one LLM call per chunk for entities `(name, type, description)` and relationships `(source, target, description, strength 1-10)`, using `<|>` and `##` delimiters.
   - Entity types are a configured list.
   - **Gleaning** re-prompts with `CONTINUE_PROMPT` / `LOOP_PROMPT` up to `max_gleanings` times. The default is 1 (`config/defaults.py`).
   - Each record carries `source_id` = text unit id.
3. **Merging and entity resolution** (VERIFIED, `extract_graph.py::_merge_entities/_merge_relationships`):
   - Entities are grouped by exact `(title, type)`. Relationships are grouped by exact `(source, target)`.
   - Descriptions are collected into lists, `text_unit_ids` are collected, and relationship `weight` is **summed**.
   - There is **no fuzzy or semantic entity resolution**. Resolution is string identity on the upper-cased name.
4. **Description summarization** (VERIFIED, `prompts/index/summarize_descriptions.py`):
   - An LLM merges all descriptions of an entity or relation into one.
   - The prompt says: *"If the provided descriptions are contradictory, please resolve the contradictions and provide a single, coherent summary."* Contradictions are therefore **silently collapsed at index time**.
5. **Claims / covariates** (optional, VERIFIED `prompts/index/extract_claims.py`; `ExtractClaimsDefaults.enabled = False`):
   - Extracts `(subject, object, claim_type, status TRUE/FALSE/SUSPECTED, start_date, end_date, description, source quotes)`.
   - This is the only place GraphRAG models **time and truth status**, and it is off by default.
6. **Community detection** (VERIFIED, `graphrag/graphs/hierarchical_leiden.py`, `index/operations/cluster_graph.py`):
   - Uses **`graspologic_native.hierarchical_leiden`**, the Rust-native package. It does not use the full `graspologic` Python library and is not its own implementation.
   - Parameters: `max_cluster_size=10` (default), `resolution=1.0`, `randomness=0.001`, `use_modularity=True`, `iterations=1`, and a fixed seed `0xDEADBEEF`.
   - The graph is treated as undirected (edges normalized to min/max and deduped). There is an optional largest-connected-component filter (`stable_lcc`).
   - `pyproject.toml` pins `graspologic-native>=1.2,<1.3` because 1.3 changes the clustering output.
7. **Community reports** (`index/operations/summarize_communities/*`, `prompts/index/community_report.py`): an LLM writes a structured report (title, summary, findings, rating) per community at every level of the hierarchy. (I verified the file names; I skimmed the prompt only by name.)
8. **Embeddings** of entity descriptions, text units and community reports go into the vector store.

**FastGraphRAG** (VERIFIED, `docs/index/methods.md`, `index/operations/build_noun_graph/*`):
- Entities are noun phrases from NLTK, regex or spaCy. Relationships are chunk co-occurrence.
- There is no LLM extraction and no descriptions. An LLM is used only for community reports.
- The docs recommend 50-100 token chunks.

**Query** (VERIFIED, `graphrag/query/structured_search/*`):

- **Local search** (`local_search/mixed_context.py`, `context_builder/entity_extraction.py`, `context_builder/local_context.py`):
  1. Map the query to entities by vector similarity over entity description embeddings: `k = top_k_mapped_entities` (default 10) with 2x oversampling.
  2. Build a token-budgeted context window split by fixed proportions: `community_prop=0.25`, `text_unit_prop=0.5`, and the rest for entities, relationships and covariates. The default is `max_context_tokens=8000`.
  3. Relationship selection prefers **in-network** relationships (between selected entities). It then adds **out-network** relationships ranked by how many selected entities link to the outside entity, then by rank and weight.
  - This is effectively **1-hop expansion** with a shared-neighbor heuristic. There is no multi-hop path search.
  - The answer prompt asks for citations like `[Data: Sources (15,16), Reports (1), Entities (5,7); Relationships (23); Claims (...)]` (VERIFIED, `prompts/query/local_search_system_prompt.py`).
- **Global search** (`global_search/search.py`, `prompts/query/global_search_map_system_prompt.py`):
  - **Map-reduce over community reports.**
  - Map: each batch of reports produces JSON `points` with a 0-100 `score` and `[Data: Reports (ids)]` references.
  - Reduce: points are ranked and synthesized into the answer.
  - Optional **dynamic community selection** (`context_builder/dynamic_community_selection.py`) starts at level-0 communities. An LLM rates each report's relevance (`threshold=1`, `max_level=2`) and the search descends into the children of relevant ones. This is a **query-aware top-down pruning of the hierarchy**.
- **DRIFT search** (`drift_search/primer.py`, `drift_search/search.py`, `docs/query/drift_search.md`):
  1. **Primer**: HyDE-style query expansion (`expand_query`). Embed the expansion, take the top-k community reports, split them into `primer_folds`, and have the LLM answer per fold with an intermediate answer, follow-up queries and a score.
  2. **Follow-up loop**: run `n_depth` epochs. Each epoch takes the top `drift_k_followups` actions ranked by score and runs each with **Local Search**, which yields new follow-ups.
  3. **Reduce**: optional final synthesis.
  - This is the closest thing in GraphRAG to iterative, query-adaptive exploration. It works at the level of questions, not graph edges.
- **Basic search**: plain vector RAG over text units (`basic_search/search.py`).

**Incremental indexing** (VERIFIED, `index/update/incremental_index.py`, `index/update/entities.py`, `index/update/communities.py`, `index/run/run_pipeline.py`, `index/workflows/load_update_documents.py`):
- **It exists** as `--method standard-update` / `fast-update`. The previous output is copied to a backup. The delta is indexed as a separate sub-index and then merged.
- New documents are detected by **document `title`** only (`get_delta_docs`). `deleted_inputs` is computed but **`load_update_documents` returns only `new_inputs`, so deletions are not propagated**.
- Entity merge is by exact `title`. Descriptions are concatenated and **re-summarized by LLM**.
- **Communities are not re-clustered globally.** Delta communities get ids offset by the old max id and are appended (`_update_and_merge_communities`). Over time, community structure drifts from what a full re-index would give. (That conclusion is inferred from the code.)

**Cost profile** (VERIFIED README warning: "GraphRAG indexing can be an expensive operation… start small").
- Indexing makes about 1 extraction call plus gleanings per chunk, 1 summarization call per multi-description entity or relation, 1 report per community per level, and optional claim calls per chunk.
- Global search makes 1 LLM call per report batch plus a reduce call. Dynamic selection adds a rating call per visited report.
- `graphrag-llm` has a `model_cost_registry` and metrics middleware for token accounting (VERIFIED file names only).

### 1.2 Provenance, temporal, contradictions, multi-hop

| Aspect | GraphRAG behaviour |
|---|---|
| Provenance | Entity and Relationship carry `text_unit_ids` (VERIFIED `data_model/relationship.py`). Text units map to documents. Citations are record ids at **chunk granularity**, with no character spans. Descriptions are LLM summaries, so a given sentence in a description cannot be traced to a specific chunk. |
| Temporal | None on entities or relations. Claims (off by default) have `start_date`/`end_date`. `graphrag-vectors/timestamp.py` exists (UNVERIFIED purpose; likely ingest-time metadata). |
| Contradictions | Resolved away by the summarization prompt. Claims carry TRUE/FALSE/SUSPECTED status, but nothing reconciles them. |
| Multi-hop | No explicit path retrieval. Local search is 1-hop plus shared neighbors. Communities give "thematic" reach. DRIFT gives multi-step question decomposition. |

### 1.3 Ideas EAGLE can reuse (as ideas)
- **Token-budget partitioning** of the context by evidence type (communities, entities/relations, raw text). EAGLE should make the proportions *adaptive per query* instead of fixed.
- The **in-network before out-network** edge priority and the shared-neighbor "links" count are cheap, effective heuristics for choosing expansion frontiers.
- **Dynamic community selection**: top-down, LLM- or score-rated pruning of a hierarchy. This maps well to "adaptive expansion with a stop criterion".
- **DRIFT's follow-up loop** with scored actions and bounded depth and breadth (`n_depth`, `k_followups`). This is a template for an iterative "evidence gap → follow-up sub-query" loop.
- Map-step **scored key points with record references**. These are useful as an evidence-attribution format.
- Claim schema with **status and date range plus verbatim source quotes**. This is a good starting design for EAGLE's evidence and fact records.

### 1.4 Limitations / gaps relevant to EAGLE
- No completeness check of any kind. Retrieval stops at token budgets, not at evidence sufficiency.
- Contradictions are destroyed at index time by summarization.
- Exact-string entity resolution leads to duplicates and conflation.
- Incremental update has no deletes and no global re-clustering.
- Provenance stops at chunk ids. Summaries are not attributable.
- No temporal validity on graph facts.

### Sources inspected (GraphRAG)
- `README.md`, `docs/index/methods.md`, `docs/query/drift_search.md`, `docs/blog_posts.md`
- `packages/graphrag/pyproject.toml`
- `packages/graphrag/graphrag/graphs/hierarchical_leiden.py`
- `packages/graphrag/graphrag/index/operations/cluster_graph.py`
- `packages/graphrag/graphrag/prompts/index/extract_graph.py`, `extract_claims.py`, `summarize_descriptions.py`
- `packages/graphrag/graphrag/index/operations/extract_graph/graph_extractor.py`, `extract_graph.py`
- `packages/graphrag/graphrag/data_model/relationship.py`
- `packages/graphrag/graphrag/config/defaults.py`
- `packages/graphrag/graphrag/query/structured_search/local_search/mixed_context.py`
- `packages/graphrag/graphrag/query/context_builder/entity_extraction.py`, `local_context.py`, `dynamic_community_selection.py`
- `packages/graphrag/graphrag/query/structured_search/global_search/search.py`
- `packages/graphrag/graphrag/prompts/query/global_search_map_system_prompt.py`, `local_search_system_prompt.py`
- `packages/graphrag/graphrag/query/structured_search/drift_search/primer.py`, `search.py`
- `packages/graphrag/graphrag/index/update/incremental_index.py`, `entities.py`, `communities.py`
- `packages/graphrag/graphrag/index/workflows/factory.py`, `load_update_documents.py`, `update_entities_relationships.py`, `update_communities.py`
- `packages/graphrag/graphrag/index/run/run_pipeline.py`

---

## 2. LightRAG (HKUDS)

- Repo: https://github.com/HKUDS/LightRAG. License: **MIT** (VERIFIED, GitHub API).
- Paper: "LightRAG: Simple and Fast Retrieval-Augmented Generation", arXiv **2410.05779** (VERIFIED: the README links it).
- Core files: `lightrag/lightrag.py` (~10.7k lines), `lightrag/operate.py` (~8.4k lines), `lightrag/prompt.py`, `lightrag/base.py`.

### 2.1 Architecture summary

**Storage abstraction** (VERIFIED, `lightrag/base.py`):
- `StorageNameSpace`, then `BaseKVStorage`, `BaseVectorStorage`, `BaseGraphStorage` and `DocStatusStorage`.
- `BaseGraphStorage` methods: `has_node/has_edge`, `node_degree/edge_degree`, `get_node/get_edge`, `get_node_edges`, batch variants (`get_nodes_batch`, `node_degrees_batch`, `get_edges_batch`, `get_ranked_edges_batch`), `upsert_node/upsert_edge`, `delete_node`, `remove_nodes/remove_edges`, `get_knowledge_graph(node_label, max_depth=3, max_nodes=1000)` (for visualization), and `search_labels`.
- Implementations (VERIFIED file list `lightrag/kg/`): NetworkX, Neo4j, Memgraph, Postgres (incl. AGE graph per README, UNVERIFIED), MongoDB, Redis, Milvus, **Qdrant**, FAISS, NanoVectorDB, OpenSearch, and JSON KV/doc-status.
- **All three of EAGLE's backends (Neo4j, Qdrant, Postgres) are supported.**

**Indexing** (VERIFIED, `prompt.py`, `operate.py`):
- Extraction prompt (`entity_extraction_system_prompt`):
  - Entities are `(name, type, description)`.
  - Relations are `(source, target, relationship_keywords, description)`. The **keywords** are "high-level" themes.
  - Relations are treated as **undirected**. N-ary statements are decomposed into binary relations.
  - Has record caps (`max_total_records`, `max_entity_records`).
  - There is a JSON-mode variant and a continue-extraction (gleaning) prompt.
- Merge (`_merge_nodes_then_upsert`, `_merge_edges_then_upsert`):
  - Merges on **exact entity name**.
  - Accumulates `source_id` (chunk ids) and `file_path`, joined by `GRAPH_FIELD_SEP`. When a cap is exceeded, a truncated view is kept on the node and the full list in separate `entity_chunks` storage.
  - Descriptions are deduped, then LLM-summarized once they exceed limits (`_handle_entity_relation_summary`).
- Summarization prompt (`summarize_entity_descriptions`) has explicit **Conflict Handling**. It first asks whether the conflict means two distinct same-named entities; if so, they are summarized separately. Otherwise it should "reconcile them or present both viewpoints with noted uncertainty". This is better than GraphRAG, but it is still unstructured text.
- Three vector stores: **entities** (name+description), **relationships** (keywords+description), **chunks**.
- **There are no communities.**

**Query modes** (VERIFIED, `QueryParam.mode` in `base.py`; `operate.py::_perform_kg_search`, `_resolve_kg_search_queries`, `_get_node_data`, `_find_most_related_edges_from_entities`):
- `local`, `global`, `hybrid`, `naive`, `mix` (default) and `bypass`.
- An LLM call (`keywords_extraction` prompt) produces **`low_level_keywords`** (entities, proper nouns) and **`high_level_keywords`** (themes, intent).
- `local`: low-level keywords are searched in the entity vector DB (top_k). The search then pulls the **1-hop edges** of the hit entities, ranked by `(edge degree rank, weight)`.
- `global`: high-level keywords are searched in the relationship vector DB. The search then pulls the endpoint entities.
- `hybrid`: both, with results interleaved round-robin and deduped.
- `mix`: hybrid plus chunk vector search on the raw query.
- `naive`: chunks only.
- If one keyword list is empty, the other stands in for it on the same store.
- Related text chunks are then gathered from entities and relations (`kg_chunk_pick_method` WEIGHT or VECTOR), merged, optionally reranked, and token-truncated under `max_entity_tokens`, `max_relation_tokens` and `max_total_tokens`.
- `include_retrieval_diagnostics` records the chunk ids surviving each stage. This is a useful observability idea.
- Answer prompt (`rag_response`): cite `reference_id`s and produce a `### References` list with at most 5 citations. Citations point to document titles and file paths.

**Incremental insert and delete** (VERIFIED, `lightrag.py::ainsert`, `adelete_by_doc_id`; `operate.py::rebuild_knowledge_from_chunks`):
- Inserts are naturally incremental: new chunks are extracted and merged into existing nodes and edges, with no global recomputation, because there are no communities.
- `adelete_by_doc_id` removes chunks. **Entities and relations that are only partially affected are rebuilt from the cached extraction results of surviving chunks.** Surviving chunks with no cached extraction are re-extracted by LLM.
- Doc status tracking, content-hash dedup (`get_doc_by_content_hash`) and corpus-version keyed answer caches.
- Manual graph editing: `aedit_entity`, `aedit_relation`, `acreate_entity`, `amerge_entities`, `adelete_by_entity`, `ainsert_custom_kg`.

### 2.2 Provenance, temporal, contradictions, multi-hop

| Aspect | LightRAG behaviour |
|---|---|
| Provenance | `source_id` (chunk ids) and `file_path` on every node and edge. The full chunk list is in separate KV. Answer references are at **document level**. No spans. |
| Temporal | An extraction `timestamp` / `created_at` is recorded (VERIFIED in `operate.py`). This is **ingestion time, not fact validity time**. No temporal query support was found. |
| Contradictions | Prompt-level only, inside summarization (see above). Nothing is stored structurally. |
| Multi-hop | **1-hop only** at query time (entities and their incident edges, or edges and their endpoints). `get_knowledge_graph(max_depth=3)` exists but serves the graph UI and is not used in retrieval. |

### 2.3 Ideas EAGLE can reuse
- **Dual-level keyword decomposition**: entity-anchored (low) vs. theme/relation-anchored (high) queries. Each keyword list goes to a different index (entity vectors vs. **relation vectors**). Embedding relationships as first-class retrievable items is valuable for "how are X and Y related" queries.
- **Rebuild-on-delete from cached per-chunk extractions.** Keeping per-chunk extraction results makes deletes and corrections exact. EAGLE should store extraction records per chunk in Postgres for the same reason.
- Separate token budgets per evidence type, plus per-stage retrieval diagnostics.
- The conflict-handling instruction that first separates homonyms and then shows both viewpoints. This is a good prompt-level baseline, but EAGLE should make it structural.

### 2.4 Limitations / gaps
- No path retrieval beyond 1 hop, no adaptive expansion and no sufficiency check.
- Exact-name entity merge.
- No validity time.
- Contradictions live only in free text.
- The quality of keyword extraction gates the whole retrieval (an LLM call on every query).

### Sources inspected (LightRAG)
- `README.md`
- `lightrag/base.py` (`QueryParam`, `BaseGraphStorage`, `BaseVectorStorage`, `BaseKVStorage`, `DocStatusStorage`)
- `lightrag/operate.py` (`_perform_kg_search`, `_resolve_kg_search_queries`, `_kg_keyword_fallback`, `_get_node_data`, `_find_most_related_edges_from_entities`, `_merge_nodes_then_upsert`, function index)
- `lightrag/prompt.py` (`entity_extraction_system_prompt`, `summarize_entity_descriptions`, `keywords_extraction`, `rag_response`)
- `lightrag/lightrag.py` (`adelete_by_doc_id` docstring, API method list)
- Directory tree `lightrag/kg/`

---

## 3. Neo4j GraphRAG for Python (`neo4j-graphrag`)

- Repo: https://github.com/neo4j/neo4j-graphrag-python. License: **Apache-2.0** (VERIFIED: `pyproject.toml` `license = {text = "Apache License, Version 2.0"}` and file headers. The GitHub API reports `NOASSERTION`, and the repo has no top-level LICENSE file at `main`, which returned 404).
- Version 1.24.0.

### 3.1 Architecture summary

**Retrievers** (VERIFIED, `src/neo4j_graphrag/retrievers/*`, `neo4j_queries.py`):
- `VectorRetriever`: Neo4j vector index search.
- `VectorCypherRetriever`: vector search, then a user-supplied **`retrieval_query`** Cypher fragment run with `node` and `score` bound. This is the main graph-expansion hook. **The traversal is hand-written, not adaptive.**
- `HybridRetriever` / `HybridCypherRetriever`: vector index plus **full-text index**, combined via `UNION`. Each side's scores are normalized by its max. Two rankers:
  - `NAIVE`: max of the normalized scores.
  - `LINEAR`: `alpha*vector + (1-alpha)*fulltext`.
  - The Cypher variant appends `retrieval_query`.
- `Text2CypherRetriever`: an LLM generates Cypher from the schema (auto-fetched via `get_schema`) plus optional few-shot `examples`.
- `ToolsRetriever`: an LLM picks among retrievers wrapped as tools. This is agentic routing.
- External vector DB retrievers: **`QdrantNeo4jRetriever`**, Pinecone and Weaviate. A vector hit in Qdrant is joined to a Neo4j node via `id_property_external` → `id_property_neo4j`, with an optional `retrieval_query`. **This is directly EAGLE's Neo4j+Qdrant topology.**

**KG construction** (VERIFIED, `components/*`, `experimental/pipeline/config/template_pipeline/simple_kg_builder.py`):
- `SimpleKGPipeline`: loader (PDF, text), text splitter, `LexicalGraphBuilder`, LLM `EntityRelationExtractor`, schema handling and `GraphPruning`, `Neo4jWriter`, then **resolver**.
- Schema modes: user `schema`, `"FREE"` (none), `"EXTRACTED"` (LLM-derived schema). `GraphPruning` drops items that are `NOT_IN_SCHEMA`, have a `MISSING_REQUIRED_PROPERTY`, an `INVALID_PATTERN`, and so on, and reports `PruningStats`.
- Lexical graph defaults (VERIFIED `components/types.py`): `(:Chunk)-[:FROM_DOCUMENT]->(:Document)`, `(:Chunk)-[:NEXT_CHUNK]->(:Chunk)`, `(entity)-[:FROM_CHUNK]->(:Chunk)`. The `lexical_graph.py` code links **each entity node** to its chunk. I found no chunk link for extracted *relationships*, so **relationship-level provenance is absent** (inferred from `lexical_graph.py`; not exhaustively confirmed).
- `Neo4jWriter` `CREATE`s nodes per run with a temp label `__KGBuilder__`, so duplicates are expected before resolution.
- **Entity resolution** (VERIFIED, `components/resolver.py`):
  - `SinglePropertyExactMatchResolver` merges same-label nodes with the same `name` via `apoc.refactor.mergeNodes`. This is the default (`perform_entity_resolution=True`).
  - `FuzzyMatchResolver` uses rapidfuzz.
  - `SpaCySemanticMatchResolver` uses spaCy vector cosine with `en_core_web_lg`.
  - Both similarity resolvers compute **all pairwise similarities within each label** (O(n²)) above `similarity_threshold=0.8`, consolidate the merge sets, and merge with `properties: 'discard'`. Conflicting property values are dropped, not recorded.
- A newer `src/neo4j_graphrag/pipeline/` package (interpreter, operators, sink, source) also exists (VERIFIED file names only; not analysed).

### 3.2 Provenance, temporal, contradictions, multi-hop

| Aspect | neo4j-graphrag behaviour |
|---|---|
| Provenance | Entity to Chunk to Document via the lexical graph (chunk granularity). Relations are not linked to chunks. |
| Temporal | None built in. Users can add properties via the schema. |
| Contradictions | None. A merge discards conflicting properties. |
| Multi-hop | Only what the user writes in `retrieval_query` Cypher, or what Text2Cypher generates. |

### 3.3 Ideas EAGLE can reuse
- **The Qdrant↔Neo4j id-join pattern** (`id_property_external` → `id_property_neo4j`), with a Cypher expansion after vector hits.
- Hybrid vector + full-text with **max-normalized score fusion** and a choice of ranker.
- Schema-guided extraction with **pruning plus stats**, which gives an auditable quality signal.
- A tiered resolver (exact, then fuzzy, then semantic), run as a post-write graph pass.
- An explicit lexical graph (`NEXT_CHUNK` lets you widen evidence to adjacent chunks).

### 3.4 Limitations / gaps
- Retrieval is static: no query-aware expansion and no completeness checks.
- The O(n²) resolver does not scale.
- No relation provenance, no temporal model, and conflict information is lost on merge.

### Sources inspected (neo4j-graphrag-python)
- `pyproject.toml`
- `src/neo4j_graphrag/retrievers/vector.py`, `hybrid.py`, `text2cypher.py`, `tools_retriever.py`, `external/qdrant/qdrant.py`
- `src/neo4j_graphrag/neo4j_queries.py`
- `src/neo4j_graphrag/components/resolver.py`, `lexical_graph.py`, `types.py`, `graph_pruning.py`, `kg_writer.py`
- `src/neo4j_graphrag/experimental/pipeline/config/template_pipeline/simple_kg_builder.py`
- Repo tree via GitHub API

---

## 4. Secondary systems

### 4.1 LlamaIndex PropertyGraphIndex
- License **MIT** (VERIFIED, API).
- Sub-retrievers (VERIFIED, `llama-index-core/llama_index/core/indices/property_graph/sub_retrievers/`): `VectorContextRetriever` (`similarity_top_k=4`, **`path_depth=1`**, `include_text=True`), `LLMSynonymRetriever` (LLM-expanded synonyms, `path_depth=1`), `TextToCypherRetriever`, `CypherTemplateRetriever`, and `custom`.
- Extractors (VERIFIED file names in `transformations/`): `SimpleLLMPathExtractor`, `SchemaLLMPathExtractor`, `DynamicLLMPathExtractor`, `ImplicitPathExtractor`.
- Provenance: relations carry `triplet_source_id`, and there is a `SOURCE` relation to chunk nodes (VERIFIED `core/graph_stores/types.py`: `TRIPLET_SOURCE_KEY`, `KG_SOURCE_REL`). `get_rel_map(depth=2, limit=30)` does depth-limited expansion.
- No temporal or contradiction handling found.
- Reusable idea: **composable sub-retrievers** with a configurable `path_depth`, and triplet-level source ids.

### 4.2 RAPTOR (parthsarthi03/raptor)
- License **MIT** (VERIFIED, API). The last push was 2024-09; the repo is effectively unmaintained. Paper arXiv **2401.18059** (VERIFIED, README link).
- Recursive tree: chunk embeddings go through **UMAP** reduction and **Gaussian Mixture** soft clustering, with the number of clusters chosen by BIC (VERIFIED `raptor/cluster_utils.py`). Each cluster is summarized and the process recurses.
- Retrieval (VERIFIED `raptor/tree_retriever.py`): either **collapsed tree** (flat top-k over all layers under `max_tokens`) or layer-by-layer traversal. `selection_mode` is `top_k` or `threshold`.
- **No incremental update.** `add_documents` rebuilds the tree and prompts the user before overwriting. `add_to_existing` is commented out (VERIFIED `RetrievalAugmentation.py`).
- There is no entity graph and no provenance beyond tree parent/child.
- Idea: multi-granularity summary layers as an "overview" evidence path, with soft clustering so that a chunk can belong to several clusters.

### 4.3 G-Retriever (XiaoxinHe/G-Retriever)
- License **MIT** (VERIFIED, API). Paper arXiv **2402.07630** (VERIFIED, README link).
- **PCST subgraph retrieval** (VERIFIED `src/dataset/utils/retrieval.py::retrieval_via_pcst`), using the `pcst_fast` library:
  - Node prizes: the top-k nodes by cosine similarity to the query get rank-decaying prizes (k, k-1, …).
  - Edge prizes: top-k edges by similarity.
  - Edge cost `cost_e=0.5`. Edges whose prize exceeds the cost become **virtual nodes**, so that edge relevance can be rewarded.
  - Unrooted, a single cluster, GW pruning.
  - The output is a connected subgraph textualized as node and edge CSV plus a GNN encoding fed into the LLM (soft prompt). Training is required for the full method.
- Research code for fixed benchmark graphs (WebQSP, ExplaGraphs, SceneGraphs). It does no extraction from text and has no incremental update.
- Idea for EAGLE: **PCST as the "connect the evidence" step**. Given seed entities and relations with relevance prizes, find a minimum-cost connected subgraph. This gives principled multi-path connectivity with a size/cost trade-off. It is a strong candidate for AER's expansion objective.

### 4.4 KAG / OpenSPG (OpenSPG/KAG)
- License **Apache-2.0** (VERIFIED, API). Paper arXiv **2409.13731** (VERIFIED, README link).
- Builder (VERIFIED file names `kag/builder/component/extractor/*`): schema-constrained and schema-free extractors, outline, summary, table, "knowledge_unit" and "atomic_query" extractors. Aligners (`kag_aligner`, `spg_aligner`) align extractions to the SPG schema.
- Solver (VERIFIED `kag/solver/planner/*`, `kag/solver/executor/*`): **logical-form planning** (static, iterative and MCP planners) decomposes the question into steps. Executors handle retrieval, deduction, math (Python) and MCP.
- Retrieval flow (VERIFIED `kag_retriever/kag_flow.py`, `kag_component/*`): a configurable flow string chaining components:
  - `kg_cs`: schema-constrained, **exact one-hop** SPO match, recognition threshold 0.9.
  - `kg_fr`: free retrieval using a **PPR (Personalized PageRank) chunk retriever** (`ppr_chunk_retriever`).
  - `rc`: chunk retrieval.
- **Break condition** (VERIFIED `kag_lf_cmponent.py::break_judge`): the flow stops when a component returned **any** SPO triples (`if logical_node.get_fl_node_result().spo: break_flag=True`). This is a crude sufficiency test: "non-empty" is treated as "enough". That is exactly the gap an evidence-completeness checker would fill.
- The heavy OpenSPG server dependency is UNVERIFIED in detail (the README describes the OpenSPG engine).
- Ideas: retrieval cascades from precise to fuzzy with early exit; PPR seeded from query entities for chunk ranking; logical-form decomposition into typed sub-queries.

### 4.5 Cognee (topoteretes/cognee)
- License **Apache-2.0** (VERIFIED, API).
- `SearchType` enum (VERIFIED `cognee/modules/search/types/SearchType.py`) includes `GRAPH_COMPLETION`, `GRAPH_COMPLETION_COT`, `GRAPH_COMPLETION_CONTEXT_EXTENSION`, `GRAPH_COMPLETION_DECOMPOSITION`, `HYBRID_COMPLETION`, `TEMPORAL`, `TRIPLET_COMPLETION`, `CYPHER`, `NATURAL_LANGUAGE`, `CHUNKS`, `CHUNKS_LEXICAL`, `SUMMARIES`, `GRAPH_REPORT`, `BROAD` and `AGENTIC_COMPLETION`, among others.
- **Context extension** (VERIFIED `graph_completion_context_extension_retriever.py`): up to `context_extension_rounds=4` rounds. Each round generates a completion, fetches new triplets, and **stops when no new triplets are found** (convergence = novelty exhaustion).
- **Temporal retrieval** (VERIFIED `modules/retrieval/temporal_hybrid/models.py`): an LLM extracts a `QueryInterval(starts_at, ends_at)` from the question. The `temporal_hybrid/expansion.py` and `matching.py` modules exist (not read in detail).
- **Structured contradiction handling** (VERIFIED `modules/engine/models/FactConflict.py`, `memify_pipelines/review_conflicts_pipeline.py`):
  - A `FactConflict` DataPoint records competing values for one entity attribute, with `kind: time_varying | fixed`, `status: resolved | unresolved`, `selected_fact_id`, `rejected_fact_ids`, `values`, `sources`, `resolution_source: review | user`, `resolved_by/at/reason`.
  - Conflicts are found by an offline "memify" review pipeline. `retrieval/utils/conflict_context.py` (not read) suggests they get surfaced at query time.
  - **This is the most advanced contradiction model among the systems reviewed.**
- Ideas: distinguish *time-varying* from *fixed* attribute conflicts; keep both values with sources; allow human resolution; stop retrieval on novelty exhaustion.

### 4.6 FalkorDB GraphRAG-SDK
- License **Apache-2.0** (VERIFIED, API). Backend: FalkorDB.
- **Multi-path retrieval** (VERIFIED `retrieval/strategies/multi_path.py`, `path_router.py`). Five gateable paths:
  - `relates`: vector search over RELATES **edges** (facts) to get seed entities.
  - `entity_cypher`: exact or CONTAINS name match.
  - `entity_fulltext`.
  - `expansion`: 1-hop/2-hop relationship expansion.
  - `chunks`: full-text + vector + MENTIONED_IN + 2-hop.
  - Results are cosine-reranked. An optional **path router** (one cheap LLM call or a heuristic) selects a subset of paths and **falls back to all paths on empty or error** "so recall is never silently lost". A latency budget is enforced (`LatencyBudgetExceededError`).
- **Span-level evidence** (VERIFIED `ingestion/evidence.py`): each `MENTIONED_IN` edge stores the **character spans** of every mention in the chunk, plus a deterministic sentence-window evidence text (≤400 chars). This is finer than any primary system.
- **LLM-verified entity resolution** (VERIFIED header of `resolution_strategies/llm_verified_resolution.py`):
  - At or above the hard threshold: merge.
  - Between the soft and hard thresholds: an LLM YES/NO check.
  - Below the soft threshold: skip.
  - There are guards against near-identical identifiers such as `GPT-3`/`GPT-4` and `Q1 2024`/`Q2 2024`.
- Also: `storage/dedup_judges/llm_judge.py`, coreference resolvers, and ontology discovery (`discovery/*`).
- The closest overall to EAGLE's multi-path design. It still has **no completeness checking** (none seen) and **no temporal or contradiction model** (none seen in the file list; not exhaustively searched).

### Sources inspected (secondary)
- LlamaIndex: `llama-index-core/llama_index/core/indices/property_graph/sub_retrievers/vector.py`, `llm_synonym.py`, the directory listings of `sub_retrievers/` and `transformations/`, and `core/graph_stores/types.py`
- RAPTOR: `README.md`, `raptor/cluster_utils.py`, `raptor/tree_retriever.py`, `raptor/RetrievalAugmentation.py`
- G-Retriever: `README.md`, `src/dataset/utils/retrieval.py`, repo tree
- KAG: `README.md`, repo tree, `kag/solver/executor/retriever/local_knowledge_base/kag_retriever/kag_flow.py`, `kag_component/flow_component.py`, `kag_component/kag_lf_cmponent.py`, `kag_component/kg_fr/default_kg_fr_retriever.py`, `kag_component/kg_cs/default_kg_cs_retriever.py`
- Cognee: repo tree, `cognee/modules/search/types/SearchType.py`, `cognee/modules/engine/models/FactConflict.py`, `cognee/memify_pipelines/review_conflicts_pipeline.py`, `cognee/modules/retrieval/temporal_hybrid/models.py`, `cognee/modules/retrieval/graph_completion_context_extension_retriever.py`
- FalkorDB GraphRAG-SDK: repo tree, `graphrag_sdk/src/graphrag_sdk/retrieval/strategies/multi_path.py`, `path_router.py`, `relationship_expansion.py`, `ingestion/evidence.py`, `ingestion/resolution_strategies/llm_verified_resolution.py`

---

## 5. Unverified / not checked
- GraphRAG community report prompt contents and rating semantics (only the file name was checked).
- LightRAG Postgres AGE graph support (README claim; `postgres_impl.py` exists but was not read).
- Benchmark numbers in any paper. **None are quoted in this document.**
- Cognee's query-time use of conflicts (`conflict_context.py` not read). The internals of Cognee's temporal matching.
- KAG's OpenSPG engine requirements and the PPR implementation details.
- FalkorDB SDK: no claims about temporal or contradiction support beyond the absence of related files.
- neo4j-graphrag: whether any optional component attaches chunk provenance to relationships.

## References
- Microsoft GraphRAG: https://github.com/microsoft/graphrag. Paper arXiv:2404.16130, https://arxiv.org/abs/2404.16130
- graspologic-native (Leiden): https://github.com/graspologic-org/graspologic-native (referenced as a dependency; repo not inspected)
- LightRAG: https://github.com/HKUDS/LightRAG. Paper arXiv:2410.05779, https://arxiv.org/abs/2410.05779
- neo4j-graphrag-python: https://github.com/neo4j/neo4j-graphrag-python
- LlamaIndex: https://github.com/run-llama/llama_index
- RAPTOR: https://github.com/parthsarthi03/raptor. Paper arXiv:2401.18059, https://arxiv.org/abs/2401.18059
- G-Retriever: https://github.com/XiaoxinHe/G-Retriever. Paper arXiv:2402.07630, https://arxiv.org/abs/2402.07630
- KAG: https://github.com/OpenSPG/KAG. Paper arXiv:2409.13731, https://arxiv.org/abs/2409.13731
- Cognee: https://github.com/topoteretes/cognee
- FalkorDB GraphRAG-SDK: https://github.com/FalkorDB/GraphRAG-SDK
