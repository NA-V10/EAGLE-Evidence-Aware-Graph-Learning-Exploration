# EAGLE Architecture

EAGLE (Evidence-Aware Graph Learning & Exploration) turns heterogeneous sources into an
evidence-linked knowledge graph. It retrieves context with **AER (Adaptive Evidence Retrieval)**, which
also reports *why* each item was retrieved, *what evidence supports it*, *what is missing*, and
*whether the evidence is sufficient*.

## Data flow

```
 bytes + uri ──► security.validate_payload ──► Adapter (per format) ──► CanonicalDocument (tree + locations)
                                                                              │
                                                               StructuralChunker (never crosses section/table/symbol)
                                                                              │
                ┌──────────────────────────────── Extraction ─────────────────┴───────────────────────┐
                │ StructuralExtractor (deterministic: code symbols/imports/calls/inheritance, table claims, links)
                │ PatternExtractor (offline, low recall)   |   LLMExtractor (schema-validated, quote-verified)
                └──────────────────────────────────────────┬──────────────────────────────────────────┘
                                                           │
             EntityResolver (exact/alias/external-id merges only; fuzzy & type conflicts → MergeProposals)
                                                           │
       KnowledgeBase: canonical stores (chunks, evidence, facts, claims, history)  +  indexes (BM25, vectors)
                      GraphStore (Memory | Neo4j)   +   finalize(): cross-file code refs, gazetteer links,
                                                                     contradiction detection
```

## Graph layout

```
Document ─CONTAINS→ DocumentVersion ─CONTAINS→ Section ─CONTAINS→ Chunk ─MENTIONS→ Entity
Entity ─[predicate: DEPENDS_ON | IMPORTS | CALLS | DEFINES | INHERITS | USES | PART_OF | …]→ Entity
       (fact edge props: fact_id, confidence, verification, evidence_ids, n_sources)
Entity ─HAS_ATTRIBUTE→ Claim ─DERIVED_FROM→ Chunk           Claim ─CONTRADICTS→ Claim
Document ─SUPERSEDES→ (retired) DocumentVersion
```

Full fact and claim records (provenance, validity, extractor, verification status) live in the
canonical stores. The graph carries topology plus the properties that traversal scores on.

## Provenance model

`Evidence` = exact quote + `SourceLocation` (page, line range, sheet/cell range, code path and symbol,
commit, char span) + source id + source version + quality + authority.
Every `Fact` keeps its evidence ids, source ids and versions, extractor, extraction confidence,
`VerificationStatus` (unverified | supported | deterministic | disputed | rejected | human_approved),
validity period, and `superseded_by`. These are separate dimensions on purpose: a confident
extraction is not a verified fact.

## AER stages (`src/eagle/retrieval/aer.py`)

| # | Stage | Implementation |
|---|---|---|
| 1 | Query understanding | `RuleBasedPlanner` → `QueryPlan` with intent, entities and **requirements** (ENTITY / RELATION / ATTRIBUTE / TOPIC). Simple queries get one requirement |
| 2 | Candidate generation | Dense + BM25 over chunks, fused with weighted RRF that keeps per-retriever ranks. Entity BM25/vector, fact BM25 |
| 3 | Anchoring | Exact name/alias → code short-name → fuzzy (≥ 0.85; relaxed 0.6 only in targeted rounds, at lower seed weight) |
| 4 | Graph exploration | Hub-dampened **PPR** on a bounded local subgraph, seeded by rarity-weighted anchors, fact endpoints and passages. Then **best-first expansion** scored by `w·[semantic, structural(PPR), relation, evidence] − w·[redundancy, cost]`. It stops when the best frontier score falls below a threshold or the node budget is spent; hop depth is only a safety bound |
| 5 | Multi-path | Beam search over simple paths between the anchors of each RELATION requirement. Length-normalized, query-conditioned scoring. Document nodes and hubs are down-weighted |
| 6 | Subgraph selection | Greedy PCST over anchors and strong chunks. Then selection under token and count budgets: pinned evidence (paths, facts, claims, Steiner) first, then MMR above a relative-relevance floor |
| 7 | Evidence | Chunk text + citation + reasons. Facts with quotes and locations |
| 8 | Completeness | `CompletenessEngine`: per-requirement satisfied / partial / missing / conflicting, independent-source counting, weighted coverage score |
| 9 | Missing bridges | Intermediate entities shared by both endpoints' neighbourhoods are seeded. Targeted BM25 per unmet requirement. No edge is ever created from similarity |
| 10 | Adaptive loop | Repeats 4–9 until complete, no progress, `max_rounds` or `max_query_seconds` |
| 11 | Assembly | `RetrievalResult` (JSON) and `to_text()`. Status is `answerable`, `partial` or `insufficient_evidence` |

## Security boundaries

- Ingestion: size limits, magic-byte checks, NUL checks for text, path-traversal guard. Nothing is executed (AST only, no macros, no scripts). SSRF guard for URLs (`check_url`) is in place; a URL connector is not built yet.
- Retrieval-time authorization: every index filters by workspace and ACL. Graph traversal skips invisible nodes. Facts and claims are visible only if at least one evidence chunk is visible.
- Prompt injection: document text goes to LLMs inside `<data>` blocks with a system-level instruction to ignore embedded instructions. Grounding is *enforced* by quote verification, not by the prompt.
- Cypher: values are always parameters; labels and relationship types are allowlisted identifiers.

Known limitation: entity *nodes* exist workspace-wide. An entity extracted only from a restricted document is not returned as a chunk or fact to unauthorized callers, but it can still influence PPR and anchoring scores. Fix planned: per-entity visibility derived from evidence (see ROADMAP).

## Module map

```
src/eagle/
  canonical/        CanonicalDocument, Element, SourceLocation
  ingestion/        adapters/ (markdown, tabular, documents[pdf,txt,html], code), chunking, security, base
  knowledge/        models (ontology, Chunk, Evidence, Entity, Fact, Claim), entity_resolution,
                    contradiction, extraction/ (structural, text: LLM/pattern/gazetteer)
  graph/            store (protocol + memory), neo4j_store, algorithms (PPR, SA, beam paths, PCST, communities)
  retrieval/        indexes (BM25, embedders, vector, RRF, Principal), query, coverage, aer
  llm/              provider protocol, StructuredLLM, HTTP providers
  evaluation/       metrics, datasets, runner (E0–E6 ladder)
  api/              FastAPI app
  knowledge_base.py orchestration, idempotency, versioning
  cli.py            `eagle ask`, `eagle eval`
```
