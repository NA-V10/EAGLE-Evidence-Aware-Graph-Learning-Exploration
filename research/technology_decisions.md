# Technology Decisions

Status as of 2026-12-11. Each decision lists alternatives, the trade-off, and what would make us revisit it.
Evidence for claims about other systems lives in `competitor_analysis.md`, `ingestion_research.md`,
`temporal_and_entity_resolution.md` and `algorithm_research.md`. Those files mark each claim VERIFIED or UNVERIFIED.

## Minimum viable stack (what actually runs today)

| Concern | Choice | Why | Revisit when |
|---|---|---|---|
| Language/runtime | Python ≥3.12 (developed on 3.14) | Brief requirement; ecosystem | — |
| Models/validation | Pydantic v2 | Schema validation for LLM output and API | — |
| Graph algorithms | NetworkX + SciPy sparse (own PPR) | Storage-independent and testable. PPR is validated against `nx.pagerank` | Graph > ~1M edges in the hot path → local push PPR (Andersen–Chung–Lang) |
| Graph store (dev/tests) | In-memory NetworkX `MemoryGraphStore` | Zero-ops, deterministic tests | Always kept for tests |
| Graph store (prod) | Neo4j via `Neo4jGraphStore` (implemented, **not yet integration-tested**) | Brief requirement. Parameterized Cypher with allowlisted labels | — |
| Lexical search | Own BM25 (identifier-aware tokenizer) | Small, transparent, splits CamelCase/snake_case for code | Corpus > ~1M chunks → Qdrant sparse vectors or OpenSearch |
| Dense search | `Embedder` protocol: `HashingEmbedder` (offline **lexical proxy**), `OpenAICompatibleEmbedder` | No provider lock-in | Required before any benchmark number is called "dense" |
| Vector store | In-memory numpy exact search. Qdrant planned | Exact search makes ablations deterministic | > ~200k vectors |
| Metadata store | In-memory dicts. PostgreSQL planned | Reach algorithm validation first | Persistence milestone |
| LLM | `LLMProvider` protocol over raw HTTP (OpenAI-compatible, Anthropic) + `StructuredLLM` (schema validation, retries, call budget) | No SDK lock-in. Same validation for every provider | — |
| API | FastAPI | Brief requirement | — |

## Parsers (per `ingestion_research.md` §7)

| Format | Parser now | Planned | Notes |
|---|---|---|---|
| Markdown | markdown-it-py (`token.map` → exact line ranges) | — | MIT |
| CSV | stdlib `csv` + Sniffer | — | |
| XLSX | openpyxl (values + formulas, two passes, no macros) | Docling XLSX (whether it keeps formulas is UNVERIFIED) | Files written by openpyxl have no cached formula values. EAGLE reports this as a warning |
| PDF | pypdf (page + paragraph, no layout) | Docling full pipeline (opt-in, CPU, heavy torch dependency) | Docling with Python 3.14 on Windows is not fully verified |
| HTML | stdlib `html.parser` (scripts skipped, never executed) | Docling HTML via `docling-slim` | |
| Python code | stdlib `ast` | — | Never executed |
| Other code | line windows | tree-sitter + tree-sitter-language-pack (Windows 3.14 wheels reported to exist) | |
| DOCX/PPTX | not yet | `docling-slim` format extras (no torch) | |
| Fallback | — | MarkItDown (file-level provenance only) | |

**Rejected for now:** Unstructured. Its PDF layout model reportedly does not install on Windows with Python ≥3.13, and its dependency footprint is heavy.

## Algorithmic decisions (adopted from research, each tunable)

1. **PPR restart probability 0.5**, as in HippoRAG (`run_ppr`, damping 0.5). Our `alpha` is the *restart* probability. NetworkX's `alpha` is the *continue* probability; a unit test pins the conversion.
2. **Passage nodes are PPR seeds** with weight 0.05 × normalized fused score. HippoRAG 2 reports a drop from 87.1 to 81.0 average Recall@5 when passage nodes are removed. That number is quoted from their paper; we have not reproduced it.
3. **Entity seeds are rarity-weighted**: `1 / (1 + log(1 + #mentions))`. HippoRAG divides by passage count.
4. **Hub dampening:** edges entering v are scaled by deg(v)^-β with β = 0.5, and expansion does not pass through nodes above `hub_degree_threshold`.
5. **Fusion:** weighted RRF with k = 60 as the starting value. Graphiti uses k = 1. k is a tuning knob, chosen on the dev split.
6. **Compact subgraph:** a greedy PCST heuristic in pure Python with leaf pruning. G-Retriever uses `pcst_fast` with GW pruning; `pcst_fast` (MIT) is a planned optional extra for comparison.
7. **Sufficiency:** structured requirement checks in `retrieval/coverage.py`. An LLM judge may later be added *only* for the middle band, in the style of CRAG / "sufficient context". An LLM never declares completeness on its own.
8. **Contradictions:** detection and classification are deterministic (unit-normalized values, qualifiers, versions). EAGLE never picks a winning source. This follows Graphiti's split between LLM detection and code-based decision. In EAGLE the decision is "expose", not "invalidate".
9. **Entity resolution:** only exact id, external-id or name/alias matches with compatible types are merged automatically. Fuzzy matches, ambiguous matches and type conflicts become `MergeProposal`s for human review. Graphiti merges automatically at fuzzy similarity ≥ 0.9; EAGLE is deliberately more conservative.

## Licenses of systems we borrow *ideas* from (no code copied)

GraphRAG MIT · LightRAG MIT · HippoRAG MIT · Graphiti Apache-2.0 · neo4j-graphrag Apache-2.0 (per pyproject) · G-Retriever: see `competitor_analysis.md` · pcst_fast MIT · Docling MIT (model-weight licenses UNVERIFIED).
