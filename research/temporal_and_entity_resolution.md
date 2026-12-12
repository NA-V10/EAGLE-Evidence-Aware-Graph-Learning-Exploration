# Temporal KGs and Entity Resolution: Graphiti / Zep

Research date: 2026-12-11. Source: `getzep/graphiti` `main` branch, read via raw.githubusercontent.com, and PyPI metadata.

Labels:
- **VERIFIED**: read in source code or official metadata during this session.
- **UNVERIFIED**: from memory or inference, not confirmed in this session.

## 0. Versions and license

| Item | Value | Status |
|---|---|---|
| Package | `graphiti-core` | VERIFIED |
| `main` version (pyproject) | `1.0.0rc1` | VERIFIED |
| Latest stable on PyPI | `0.32.1`. PyPI also lists `1.0.0rc1` as a pre-release. | VERIFIED |
| License | Apache-2.0 (`LICENSE`, `pyproject.toml license = "Apache-2.0"`, and the header of every source file) | VERIFIED |
| Python | `requires-python = ">=3.11,<4"` on main. PyPI stable says `>=3.10`. | VERIFIED |
| Core dependencies | pydantic, neo4j, openai, httpx, tenacity, numpy, python-dotenv, posthog (telemetry), certifi | VERIFIED |
| Graph backends | Neo4j, FalkorDB, Neptune, and a "relate" driver (`graphiti_core/driver/*`) | VERIFIED (directory listing) |

Caveat: the code layout changes between versions. Main has no `prompts/invalidate_edges.py` and no `utils/maintenance/temporal_operations.py`; both returned 404. Older 0.x releases had them (UNVERIFIED, from memory). In current main, contradiction detection is part of the edge dedupe prompt (see section 3). All file paths below refer to main.

Zep paper: "Zep: A Temporal Knowledge Graph Architecture for Agent Memory", arXiv:2501.13956, submitted 2025-01-20. Authors: P. Rasmussen, P. Paliychuk, T. Beauvais, J. Ryan, D. Chalef. Title, authors and date are VERIFIED through the arXiv API. The paper's content is summarised from memory (UNVERIFIED): it describes three tiers (episode subgraph, semantic entity subgraph, community subgraph), a bi-temporal model with timelines T (event time) and T' (transaction/ingestion time), and evaluations on DMR and LongMemEval.

## 1. Node and edge data model

### Nodes (`graphiti_core/nodes.py`, VERIFIED)

`Node` (abstract base) has these fields:
- `uuid`
- `name`
- `group_id`: the graph partition, used as the tenancy and namespace key
- `labels: list[str]`
- `created_at` (UTC now)

`EpisodicNode(Node)` has these fields:
- `source: EpisodeType`. The enum values are `message` ("actor: content"), `json` and `text`.
- `source_description: str`
- `content: str`: the raw episode data, which is stored
- `valid_at: datetime`: "when the original document was created", i.e. the event or reference time
- `entity_edges: list[str]`: uuids of the entity edges this episode references
- `episode_metadata: dict | None`: customer-defined key-value pairs for filtering

`EntityNode(Node)` has these fields:
- `name_embedding`
- `summary`: a "regional summary of surrounding edges"
- `attributes: dict`: depends on labels, which are custom Pydantic entity types

`CommunityNode(Node)` has `name_embedding` and `summary`.

`SagaNode(Node)` is a newer type that groups a sequence of episodes. Its fields are `summary`, `first_episode_uuid`, `last_episode_uuid`, `last_summarized_at`, and others.

### Edges (`graphiti_core/edges.py`, VERIFIED)

`Edge` (base) has these fields:
- `uuid`
- `group_id`
- `source_node_uuid`
- `target_node_uuid`
- `created_at`

`EpisodicEdge`: episode → entity. This is the MENTIONS relation and the provenance link.

`EntityEdge`: entity → entity, i.e. the "fact". Its fields:
- `name`: the relation type, e.g. `WORKS_AT`
- `fact`: a natural-language sentence
- `fact_embedding`
- `episodes: list[str]`: **the uuids of every episode that asserted this fact. This is the provenance.**
- `valid_at`: "when the fact became true". For future-tense plans or promises it is the episode reference time, not the future date.
- `invalid_at`: "when the fact stopped being true. Soft deadlines are not invalid_at."
- `expired_at`: "when Graphiti marked the edge as invalidated (transaction time)"
- `reference_time`: the timestamp of the episode that produced the edge
- `attributes: dict`: typed edge attributes
- `created_at`: from the base class; the transaction time when the edge was ingested

Other edge types: `CommunityEdge` (community → member), `HasEpisodeEdge` and `NextEpisodeEdge` (saga → episode, and episode chaining).

### Bi-temporal model (VERIFIED from the field docstrings)

| Axis | Fields | Meaning |
|---|---|---|
| Valid time (event timeline) | `valid_at`, `invalid_at` | When the fact was true in the world |
| Transaction time (system timeline) | `created_at`, `expired_at` | When the system learned the fact, and when the system retired it |

Edges are never deleted on contradiction. They are expired: `expired_at` is set, and `invalid_at` is usually set as well. Historical queries therefore remain possible.

## 2. Ingestion pipeline: `Graphiti.add_episode` (`graphiti_core/graphiti.py`)

Signature (VERIFIED):

```python
add_episode(name, episode_body, source_description, reference_time,
            source=EpisodeType.message, uuid=None, entity_types=None,
            excluded_entity_types=None, previous_episode_uuids=None,
            edge_types=None, edge_type_map=None, ...)
```

The flow below is partly VERIFIED from the function names and imports:
1. Retrieve previous episodes as context (`retrieve_previous_episodes_bulk`, `EPISODE_WINDOW_LEN`).
2. Extract nodes with the LLM (`prompts/extract_nodes.py`). There is also a combined node+edge extractor, `utils/maintenance/combined_extraction.py`, and an optional GLiNER2 client, `llm_client/gliner2_client.py`.
3. Resolve nodes against the graph (section 4).
4. Extract edges with `valid_at` and `invalid_at` (`prompts/extract_edges.py`). The prompt receives `REFERENCE_TIME` to resolve relative dates. It contains explicit rules: future plans get `valid_at` = the episode time, and soft deadlines are never `invalid_at`. VERIFIED.
5. Post-process the timestamps (`utils/maintenance/temporal_edge_utils.py::normalize_future_temporal_bounds`). It detects future-tense facts with regex (`expects to|scheduled to|...|'ll`) and deadline phrases. VERIFIED.
6. Resolve edges, detecting duplicates and contradictions (section 3).
7. Extract or update entity attributes and summaries (`extract_attributes_from_nodes`).
8. Save the episode, the MENTIONS edges, the nodes and the edges.

There is also `add_episode_bulk` (it skips some invalidation work; UNVERIFIED in detail), `add_triplet`, `remove_episode` and `build_communities`.

## 3. Edge dedup and invalidation (contradiction)

File: `graphiti_core/utils/maintenance/edge_operations.py` (VERIFIED).

**Candidate gathering** (`gather_edge_candidates`) runs two searches per extracted edge. Both use `EDGE_HYBRID_SEARCH_RRF`, i.e. BM25 + cosine, fused with RRF.
- **Duplicate candidates** ("related edges"): the search is restricted with `pair_search_filter` to edges between the same two endpoints, in either direction. `same_pair_edges` then drops self-loops.
- **Invalidation candidates**: the same hybrid search with no endpoint filter, minus anything already in the related set. These are semantically similar facts anywhere in the group.

**Cheap pre-check**: `find_exact_duplicate_edge` matches on `(source, target, normalize_string_exact(fact))`. It also matches the reverse direction when the relation `name` is the same.

**LLM decision** (`decide_edge_against_candidates` → prompt `prompts/dedupe_edges.py::resolve_edge`):
- Output schema: `EdgeDuplicate{duplicate_facts: list[int], contradicted_facts: list[int]}`.
- The idx numbering is continuous across EXISTING FACTS (duplicate candidates) and FACT INVALIDATION CANDIDATES.
- Duplicates may only come from the first list. Contradictions may come from either list.
- Out-of-range indices are logged and dropped (VERIFIED).

Key prompt rules (VERIFIED, quoted in substance):
- "NEVER mark facts as contradicted unless the new fact explicitly makes the old fact false."
- Do not treat facts as duplicates when they differ in numeric values, dates or key qualifiers.
- Do not infer a contradiction from recency, episode dates, weekly snapshots, or "updates" headings.
- Activity or progress facts do not contradict role, ownership or assignment facts.
- Examples: "software engineer" → "senior engineer" is a contradiction, not a duplicate. "Ran 5 miles Tuesday" vs "ran 3 miles Wednesday" is neither.

**Merging duplicates**: when an edge resolves to an existing edge, the new episode uuid is appended to `resolved_edge.episodes`. VERIFIED around line ~1102. Provenance accumulates on a single fact.

**Temporal resolution** (pure code, no LLM): `apply_temporal_invalidation` + `resolve_edge_contradictions`. VERIFIED.
1. If the new edge already has `invalid_at` → set `expired_at = now`. It is historical on arrival.
2. If a contradicted candidate has a **later** `valid_at` than the new edge → the new edge is the stale one. Set new `invalid_at = candidate.valid_at` and `expired_at = now`. This handles out-of-order ingestion.
3. For each contradicted candidate:
   - Skip it if the intervals do not overlap. That is, skip when `old.invalid_at <= new.valid_at`, or when `new.invalid_at <= old.valid_at`.
   - Otherwise, if `old.valid_at < new.valid_at`, set `old.invalid_at = new.valid_at` and set `old.expired_at = now`, keeping any existing value.
4. The invalidated edges are re-embedded and saved. The function returns `(resolved_edges, invalidated_edges, new_edges)`, with an optional `invalidated_by` map (old uuid → new uuids). Use that map for an audit trail.

Notes:
- The LLM decides *whether* two facts contradict. Code decides *which one loses*, based on valid-time ordering.
- Contradicted edges are kept with their timestamps. The newer fact's `valid_at` becomes the old fact's `invalid_at`.

## 4. Entity resolution (node dedup)

Files: `utils/maintenance/node_operations.py` and `utils/maintenance/dedup_helpers.py`. All VERIFIED.

### Candidate collection (`collect_candidate_nodes`)

Three sources are merged per extracted node:
1. **Identity-property lookup**. This is optional: `identity_properties: dict[type_label, list[attr]]`. Exact attribute-value match through `entity_node_ops.get_by_attribute_values`. Example: entity type `Person` with identity on `email`.
2. **Exact-name lookup**. `get_by_names`, keyed by `(group_id, normalize_string_exact(name))`. Normalisation lowercases and collapses whitespace.
3. **Semantic search**. Cosine over `name_embedding` through `node_similarity_search`. Limit `NODE_DEDUP_CANDIDATE_LIMIT = 15` (`nodes.py`). Minimum score `NODE_DEDUP_COSINE_MIN_SCORE = 0.6`. No reranking.

### Resolution cascade (`resolve_nodes_with_candidates`)

Each step runs for each extracted node, in this order:
1. **Identity rule** (`_resolve_with_identity_properties`): if the identity key matches, take the oldest candidate. Ties are broken by `(created_at, uuid)`.
2. **Similarity rule** (`_resolve_with_similarity`):
   - **Exact normalised name**. Exactly one hit → merge. More than one hit → ambiguous, so send it to the LLM.
   - **Entropy gate**. Fuzzy matching is skipped when the name is short or low-information. The thresholds are `_MIN_NAME_LENGTH = 6`, `_MIN_TOKEN_COUNT = 2` and a Shannon character-entropy threshold `_NAME_ENTROPY_THRESHOLD = 1.5`.
   - **MinHash/LSH fuzzy match**:
     - 3-gram character shingles with spaces removed
     - 32 permutations, using blake2b with a seed
     - bands of size 4
     - candidates are collected from LSH buckets, then the exact Jaccard similarity is computed
     - merge when `>= FUZZY_JACCARD_THRESHOLD = 0.9`
3. **LLM dedupe** (`_resolve_with_llm`, prompt `prompts/dedupe_nodes.py::nodes`):
   - Runs once per episode, batching all unresolved nodes against the merged candidate set.
   - Context: previous episodes, the current episode, the extracted entities, and the existing entities with their `candidate_id`, name, entity types and summary.
   - Output: `NodeResolutions{entity_resolutions: [{id, name, duplicate_candidate_id (-1 = new)}]}`.
   - The prompt requires exactly N resolutions. It forbids merging "related but distinct" entities and gives examples:
     - NYC = New York City
     - Java (language) ≠ Java (island)
     - Marco's car = Marco's vehicle
   - The `name` field lets the LLM upgrade to "the most complete name".
4. Anything still unresolved becomes a new node.

On a merge, `promote_resolved_node` moves labels toward the more specific entity type (`entity_type_hierarchy.py`). `_merge_non_empty_attributes` copies the non-empty extracted attributes. The `uuid_map` and `duplicate_pairs` are returned, and the caller rewrites edge endpoints with them.

**Takeaway for EAGLE**: use cheap deterministic tiers first (identity key → exact normalised name → entropy-gated MinHash Jaccard ≥ 0.9). Send only the ambiguous or low-entropy residue to the LLM, with candidates pre-filtered by blocking (exact + cosine ≥ 0.6, top 15). This bounds LLM cost and makes most merges reproducible.

## 5. Hybrid search

Files: `search/search.py`, `search/search_config.py`, `search/search_utils.py`, `search/search_config_recipes.py`. VERIFIED.

**Scopes**: `edges`, `nodes`, `episodes`, `communities`.

**Methods**: `bm25` (fulltext index), `cosine_similarity`, `breadth_first_search`. BFS starts from `bfs_origin_node_uuids`, up to `bfs_max_depth` (default `MAX_SEARCH_DEPTH = 3`).

**Rerankers**:

| Reranker | What it does |
|---|---|
| `rrf` | `score += 1/(rank + k)` with **k = 1** by default. This is not the usual 60. |
| `mmr` | `λ·sim(q,d) + (λ−1)·max_sim(d, others)`, default λ = 0.5. The max_sim term is computed against all other candidates, not against the already-selected set, which is a simplification. |
| `node_distance` | Ranks by graph distance from `center_node_uuid`. In the fallback, direct neighbours rank first. Score = 1/distance. |
| `episode_mentions` | RRF, then sort by the number of MENTIONS edges, so frequently mentioned facts and entities rank higher. |
| `cross_encoder` | OpenAI, Gemini or BGE reranker clients in `cross_encoder/`. |

**Defaults**:
- `DEFAULT_SEARCH_LIMIT = 10`
- `DEFAULT_MIN_SCORE = 0.6` (cosine)
- `DEFAULT_MMR_LAMBDA = 0.5`
- `reranker_min_score = 0`

**Recipes**: `EDGE_HYBRID_SEARCH_RRF`, `_MMR`, `_NODE_DISTANCE`, `_EPISODE_MENTIONS`, `_CROSS_ENCODER` (BM25 + cosine + BFS), the same set for nodes and communities, and `COMBINED_HYBRID_SEARCH_*`.

`SearchFilters` (in `search_filters.py`) supports filtering on edge endpoints, node labels and dates. The date filters on valid/invalid/created/expired are UNVERIFIED in detail; I did not read that file.

## 6. Communities (`utils/maintenance/community_operations.py`, `driver/operations/graph_utils.py`)

VERIFIED:
- **Clustering**: `label_propagation` over the entity projection, with neighbour weights = edge counts. Ties go to the highest community index. Default sweep limit = `max(100, n)`. The paper mentions Leiden being replaced by label propagation for dynamic extension (UNVERIFIED, from memory).
- **Summaries**: map-reduce pairwise. `summarize_pair` merges two member summaries repeatedly until one is left. `generate_summary_description` then produces the community `name`. A `CommunityNode` is created, plus a `CommunityEdge` to each member.
- `build_communities` rebuilds them in bulk. `remove_communities` clears them. Incremental community updates on `add_episode` (an `update_communities` flag) are UNVERIFIED on main.

## 7. Implications for EAGLE

1. **Bi-temporal claims**:
   - Store `valid_from` and `valid_to` (world time).
   - Store `recorded_at` and `retracted_at` (system time) on every claim or edge.
   - Never hard-delete on contradiction.
   - Keep an explicit `superseded_by` / `invalidated_by` link. Graphiti only returns this map transiently, so EAGLE should persist it as evidence.
2. **Provenance granularity**: Graphiti's provenance is the *episode uuid list* on an edge. That is coarse: the whole episode, not a span. EAGLE should cite `(document_version_id, block_id, char_start, char_end)` per evidence record. Claims then link to many evidence records, each with stance (supports / contradicts) and extraction confidence.
3. **Contradiction**:
   - Use Graphiti's split: the LLM judges logical incompatibility, and deterministic code orders the intervals. Copy its conservative prompt rules (no recency inference; activity does not contradict a role).
   - Add an EAGLE-specific state, "conflicting / unresolved", for cases where the valid-time ordering is unknown (`valid_at` null). In that case Graphiti silently does nothing.
4. **Entity resolution**:
   - Adopt the tiered cascade: identity keys → exact normalised → entropy-gated MinHash (Jaccard ≥ 0.9) → LLM over blocked candidates (cosine ≥ 0.6, k = 15).
   - Persist every merge decision (method, score, candidate set, model/prompt version) as an auditable `ResolutionDecision` so merges can be undone. Graphiti has a `ResolutionTrace` object, but merges are not reversible in the stored graph (UNVERIFIED).
5. **Retrieval**: BM25 (Postgres FTS) + Qdrant cosine + Neo4j BFS → RRF. Use k ≈ 60 unless evaluation favours Graphiti's k = 1; k = 1 heavily weights the top ranks. Then apply optional MMR or cross-encoder. Add a temporal filter "as of time t" on both axes.
6. **License**: Apache-2.0. Ideas and code can be reused with attribution and the NOTICE file. It is compatible with an MIT or Apache project.

## References

1. Graphiti repository: https://github.com/getzep/graphiti (main branch, read 2026-12-11)
2. Source files read (all at `https://raw.githubusercontent.com/getzep/graphiti/main/`):
   - `graphiti_core/nodes.py`
   - `graphiti_core/edges.py`
   - `graphiti_core/graphiti.py`
   - `graphiti_core/utils/maintenance/edge_operations.py`
   - `graphiti_core/utils/maintenance/node_operations.py`
   - `graphiti_core/utils/maintenance/dedup_helpers.py`
   - `graphiti_core/utils/maintenance/temporal_edge_utils.py`
   - `graphiti_core/utils/maintenance/community_operations.py`
   - `graphiti_core/driver/operations/graph_utils.py`
   - `graphiti_core/prompts/dedupe_nodes.py`
   - `graphiti_core/prompts/dedupe_edges.py`
   - `graphiti_core/prompts/extract_edges.py`
   - `graphiti_core/search/search.py`
   - `graphiti_core/search/search_config.py`
   - `graphiti_core/search/search_config_recipes.py`
   - `graphiti_core/search/search_utils.py`
   - `graphiti_core/search/search_utils_helpers.py`
   - `pyproject.toml`
   - `LICENSE`
3. PyPI metadata: https://pypi.org/pypi/graphiti-core/json
4. Rasmussen et al., "Zep: A Temporal Knowledge Graph Architecture for Agent Memory", arXiv:2501.13956 (2025): https://arxiv.org/abs/2501.13956
5. Graphiti docs: https://help.getzep.com/graphiti/graphiti/overview (linked from pyproject; not read in this session)
