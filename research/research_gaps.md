# Research Gaps EAGLE Targets

Derived from `competitor_analysis.md` and `architecture_comparison.md`, where the source reading is recorded. Each gap is paired with how EAGLE tests it. "Tested" means a measurable experiment exists or is planned; it does not mean the gap is closed.

| # | Gap observed in existing systems | Evidence (see competitor files) | EAGLE mechanism | How we will know |
|---|---|---|---|---|
| G1 | **No explicit evidence-completeness check.** Retrieval stops at top-k, a token budget, fixed depth, "no new triplets" (Cognee) or "any triple found" (KAG `break_judge`) | competitor_analysis §1–4 | `QueryPlan.requirements` + `CompletenessEngine` + adaptive loop | Abstention F1 on MuSiQue-Full. Recall@T, E5 vs E4 |
| G2 | **Graph expansion is mostly one hop** (GraphRAG local, LightRAG `_get_node_data`). FalkorDB reaches two hops | architecture_comparison §3 | PPR + query-aware best-first expansion + beam paths between anchors | Recall@T, all-recall@5 on 2Wiki/MuSiQue, E2→E4 |
| G3 | **Contradictions are summarized away** (GraphRAG summarization prompt) or merged with `discard` (Neo4j) | competitor_analysis §1.2, §3.2 | Claims with qualifiers + deterministic classification (conflict / qualified / superseded), surfaced in output | Contradiction-detection recall on the custom benchmark (needs human-labelled pairs) |
| G4 | **Provenance stops at the chunk or episode.** No system keeps statement-level provenance after summarization | architecture_comparison §4 | Evidence = exact quote + location (page/line/cell/symbol/char span). LLM relations without a verbatim quote are dropped | Citation precision/recall (ALCE-style) |
| G5 | **Little temporal modelling.** LightRAG timestamps record ingestion time; GraphRAG claim dates are off by default | architecture_comparison §6 | Source versioning with claim/fact history (`valid_until`, `superseded_by`). World-time validity is still TODO | Temporal question subset (custom benchmark) |
| G6 | **Weak incremental updates.** GraphRAG never applies deletions and appends communities without re-clustering | competitor_analysis §1.4 | Version retirement removes chunks, evidence links and facts that lose all their evidence | Re-ingest tests (exist). Graph-health checks (planned) |
| G7 | **Retrieval does not explain itself** | — | Every chunk carries `reasons`. The trace lists stages, coverage per round and stop reason | Qualitative review. A user study is out of scope |
| G8 | **Code is not first-class** in general-purpose GraphRAG systems | competitor_analysis | AST symbols, imports, calls, inheritance as deterministic facts. Gazetteer links prose to code | Cross-format questions in the custom benchmark |

## Open research questions (not answered yet)

1. Does structured requirement coverage predict answerability better than an LLM sufficiency judge, and at what cost? (Planned comparison: rules vs LLM judge vs both, on MuSiQue-Full.)
2. At a matched token budget, does PCST selection beat MMR top-k for multi-hop evidence recall?
3. How sensitive is AER to entity-extraction quality? Compare the pattern extractor and an LLM extractor on the same corpus.
4. Can expansion weights be learned (learning-to-retrieve) from dev-split traces without overfitting?
