# Architecture Decision Records

Format: context → decision → consequences. Newest first.

## ADR-025 · Neo4j is a working graph backend; LLM extraction stays opt-in (2026-12-19)
**Context:** `EAGLE_GRAPH_BACKEND` existed but was never read, and the Neo4j store had never run against a database. The open question was whether a richer graph, built by an LLM, would improve answers.
**Decision:**
- `factory.build_graph` honours `EAGLE_GRAPH_BACKEND=neo4j`; startup fails without a password. The store expands subgraphs one hop per query, as the in-memory store does (variable-length Cypher paths enumerated every path). Docker Compose gives Neo4j a small memory budget by default.
- LLM extraction reads prose passages only, never table rows, and can have its own rupee cap (`build_kb(extraction_ledger=...)`, `answers --extract-budget-inr`).
- LLM extraction stays off by default.
**Evidence:** both Neo4j integration tests pass on Neo4j 5.26: identical passages and scores, and the same facts and contradictions (fact order can differ, because Neo4j returns neighbours in another order). Run 18: 280 times more facts (7 → 1,962) on 33 private documents changed exact answers by +2 (E7) and −2 (E9), both within noise; the best system does not rank with the graph.
**Consequences:** Neo4j holds the graph only, so it does not yet make the API keep documents across restarts. Writes are one round trip each. Whether a rich graph helps on large corpora or on connection questions remains untested.

## ADR-024 · Table rows carry their column names; one model pick is the main LLM option in the API (2026-12-12)
**Context:** Run 16 (own documents): most splitting errors came from Markdown table rows that reached the model as bare values (`E5 | 0.505 | 0.635`). On the same questions, one model pick over hybrid results answered as well as splitting, at a fraction of the calls.
**Decision:**
- Markdown and HTML table rows keep their exact text for citations (`text`) and get `labelled_text` (`System: E5; R@2: 0.505; ...`), which is what search indexes and models read. HTML tables with merged cells or without a full header row stay unlabelled rather than risk wrong names. HTML tables with headers now also produce claims, like Markdown and CSV.
- API: `"pick_passages": true` (server: `EAGLE_MODEL_PICK`) makes one LLM call that chooses up to 5 of the top 20 hybrid passages; only those are returned. If nothing is picked, the model fails or the cap is reached, normal retrieval answers. `"split_questions"` stays for questions that chain several facts, and wins if both are set.
- Both options share one cap, `EAGLE_API_LLM_BUDGET_INR`. It replaces `EAGLE_QUESTION_SPLITTING_BUDGET_INR`; a server that enables an option without it does not start.
**Evidence:** With a deterministic stand-in for the model, the API pick shows it the same 20 passages and returns the same context as the measured control (`E0p_hybrid_llm_pick`) on 300 of 300 MuSiQue questions. On the own documents, all evidence was in the top 12 of keyword search alone for 10 of 13 table questions, before 4 of 13.
**Consequences:** A re-run on the own documents (run 17) confirms the fix: four of the five affected questions are now answered by splitting. It is not evidence of general quality, because those questions exposed the bug. There, splitting answered 3 of 42 more questions than the pick, too few to change which option is the main one. The pick uses the graph for coverage, facts and contradictions, not for ranking; on 2Wiki-style questions the free default (E7) found more evidence than the pick (R@5 0.865 vs 0.770). LLM extraction still reads bare rows, because its quotes must match the source. Documents must be ingested again to get column names.

## ADR-023 · With question splitting, the graph reports but does not rank; splitting is available in the API (2026-12-12)
**Context:** Runs 11–13: with splitting on, the co-mention graph added no recall on any dataset and significantly worsened top ranking on MuSiQue and HotpotQA. Removing it completely would also remove the coverage check, facts and contradiction reports.
**Decision:**
- Once steps are found, PPR, expansion, paths, Steiner and pins no longer affect ranking (`split_use_graph = False`). Anchors, coverage, facts and contradictions are still computed and returned. Retrieval without splitting (E7) is unchanged, and it is also the fallback when the model fails.
- API: `POST /retrieve` accepts `"split_questions": true`, only if the server sets `EAGLE_QUESTION_SPLITTING=true` with prices and a total rupee cap; otherwise it does not start. After the cap, requests get normal retrieval and the trace says so.
**Evidence:** the new default returns the same top 10 and context size as the measured graph-off system (E9g) on 50 of 50 MuSiQue design questions.
**Consequences:** Splitting gives up about 0.03 context recall for a cleaner context. The cap covers LLM calls only, not query embeddings, and is shared by all API users of a server. The coverage status still comes from the rule-based planner, so for nested questions it can say "insufficient" although every step was answered. To revisit if a graph of LLM-extracted relations is built.

## ADR-022 · Question splitting ends with one model pick over the whole question (E9) (2026-12-12)
**Context:** Run 9: splitting finds more evidence than any baseline, but a single model pick over hybrid results orders the first two passages better.
**Decision:** When splitting is on, the model sees the 12 best passages once with the original question and raises those it needs (`split_pick = 12`, component `pick`). It never removes passages; if the call fails, the splitting result stands. Splitting stays opt-in.
**Evidence:** run 10, unseen MuSiQue 200–299: R@5 0.784 vs vector 0.518, control 0.632, splitting alone 0.740; irrelevant share 25% at 347 tokens.
**Consequences:** About 9 s and ₹0.06 per question with this model. Not tested on 2Wiki or HotpotQA. The contribution of the graph within E9 is not measured.

## ADR-021 · LLM question splitting is available but opt-in, with a hard spending cap (E8) (2026-12-12)
**Context:** Run 8 showed that rule-based hop following (E7) does not generalise beyond 2Wiki-style questions. MuSiQue questions are nested and paraphrased, so a fixed vocabulary cannot cover them.
**Decision:**
- `retrieval/split.py`: the LLM splits the question into at most 4 steps, and answers read from retrieved passages fill later steps. Answers only steer search: capped, one line, never stored as facts. Passages are filtered by ACL before the model sees them and are passed as untrusted data. When steps are found they replace the rule-based hop; on model failure plain AER runs.
- `llm/budget.py`: a rupee cap kept on disk. Each uncached call reserves its worst case first and is refused if that could pass the cap.
- Off by default; available through `factory.build_splitter` and the evaluation runner (`--split-budget-inr`), not yet through the API.
- Any LLM-based retrieval claim must also be compared with a control that gives the same model the hybrid results (`E0p_hybrid_llm_pick`).
**Evidence:** run 9, MuSiQue 100–199: R@5 0.710 vs vector 0.556 and control 0.663 (the last difference is not significant); R@2000fill 0.806 vs 0.691 for the control.
**Consequences:** About 7 s and a few paise per question. The control orders the first two results better. If an HTTP call times out and its retry succeeds, only the retry is charged to the ledger, so the cap can be missed by the cost of timed-out attempts.

## ADR-020 · Hop following is the default AER pipeline (E7) (2026-12-12)
**Context:** With real embeddings no graph stage beat hybrid retrieval. The missing evidence was almost entirely the second hop ("where was the *director of X* born?"), which generic graph spread does not target.
**Decision:**
- For a requirement whose question goes on past the role holder (`Requirement.follow`), read the holder from the passage about the named entity (an extracted fact with that relation, or the mentioned entity nearest the role wording), then score the passage about that holder. Hints only: nothing is asserted as a fact, every hop is explained in the passage's reasons, and ACLs apply.
- Default = hybrid + PPR + hops, weights 0.6 / 0.2 / 0.9. Completeness and contradictions are assessed once (`max_rounds = 1`). Query-aware expansion is off. Path search runs only when a question asks how two named things connect.
- Question words the corpus happens to contain as entities ("film", "place of birth") are never query entities or role holders.
- E1–E6 keep their old settings (`runner.LEGACY`). Every evaluation includes hybrid cut to E7's token budget (`E0b`).
**Evidence:** run 7 (dev): R@5 0.699 → 0.885, irrelevant share 0.623 → 0.507 at equal budget.
**Consequences:** One hop only; a chain of three entities relies on the second passage naming the third. Works best when passages open with their subject. Unknown roles fall back to hybrid + PPR behaviour.

## ADR-019 · Planner understands roles, properties and choice questions (rules@2) (2026-12-12)
**Context:** The planner knew only software relations. On 200 2Wiki dev questions it recognised a relation in 0, split or truncated many names (apostrophes, accents, "(Film)"), and for "A or B?" questions required a connection between A and B that normally does not exist, so E4/E5 searched for bridges without cause.
**Decision:**
- Role vocabulary (director, father, spouse, owner…) and property vocabulary (born, country, released…), each with the wordings used in facts and text. The role *next to* the named entity is its first hop.
- Choice and "same/both" questions are comparisons: each option needs its own evidence, with no path between them.
- Names keep accents, inner apostrophes, numbers, initials, subtitles and noble titles. Disambiguators such as "(1982 film)" are dropped. Words inside names are masked before question words are read.
**Evidence (dev only; designed on 0–99, checked on 100–199):** names extracted whole 104 → 142 of 152; relation recognised 0 → 96 of 100; A–B path demanded 74 → 6 of 100. Retrieval effect not yet measured.
**Consequences:** Entity extraction feeds graph seeds, so E1–E6 all change; results before and after rules@2 are not comparable. Only the first hop becomes a requirement: for "birthplace of the director of X", finding the director's own page is still left to graph propagation. Vocabulary is English and finite. "(1982 film)" is discarded, not used to separate namesakes.

## ADR-018 · Extracted relations are normalized in code; values are claims; namesakes are not conflicts (2026-12-12)
**Context:** On the 300-passage pilot, the LLM produced 554 distinct predicates for 1,604 facts, with inverse pairs (DIRECTED / DIRECTED_BY) stored as unrelated facts. Some objects were values ("46 films", "1989"). All 4 reported conflicts were false: 3 were namesakes merged into one entity and 1 was a person with two titles.
**Decision:**
- `knowledge/predicates.py`: an explicit table plus one passive rule (`XED_BY` → `XED`, swapped). Look-alikes stay apart (DIRECTOR_OF ≠ DIRECTED, in-laws, half-siblings). Runs after extraction, so cached LLM replies stay valid.
- The original wording is kept in `Fact.attributes["raw_predicates"]` and used for query matching (`relation_text`), because PARENT_OF loses "daughter".
- Dates, quantities and lowercase descriptions become `multi_valued` claims on the subject, keeping quote and evidence.
- New contradiction kinds: `multi_valued` and `namesake` (birth/death/release years ≥ 10 years apart, across sources). Both are still reported but do not count as conflicts.
**Consequences:** Pilot (cache only): 271 facts rewritten, 7 merged from several wordings, 28 values moved to claims, 506 distinct predicates, 0 false conflicts. The long tail of one-off predicates remains. Namesakes are *detected, not split*: entity ids derive from the name, so facts of different people with one name still share a node. The 10-year threshold is a heuristic and can mislabel a large genuine date disagreement.

## ADR-017 · Providers are built from Settings in one factory; remote calls are batched, cached and opt-in for evaluation (2026-12-11)
**Context:** `.env` now configures OpenAI `text-embedding-3-small` (1536-d) and `gpt-6-luna`. Before this, no code read the provider settings. Index-time embedding was one call per entity (~34k calls on 2Wiki). LLM extraction was sequential (hours for 6k passages). An HTTP 400/401 crashed or was swallowed inconsistently. Newer OpenAI models reject `max_tokens` and `temperature=0`.
**Decision:**
- `eagle.factory` is the only place where settings become objects (embedder, LLM provider, extractors, KB). The API, the CLI and the evaluation tools all use it. Placeholder or empty keys fail fast (`check_settings` at API startup). Keys never appear in logs or run metadata; `describe()` is key-free.
- `VectorIndex` defers and batches embedding: items are queued and embedded on first read or every 4,096 items. Remote requests are batched (≤256 inputs, ≤400k chars) with 429/5xx backoff and a dimension check.
- Disk caches under `<data_dir>/cache/`: embeddings by (model, sha256(text)) and completions by sha256(model, prompts). Reruns and tuning are free after the first pass.
- LLM extraction is *deferred*: chunks are queued at ingestion and extracted concurrently in `finalize()` (thread pool). Results are applied in ingestion order, so the graph is deterministic. `max_deferred_chunks` is a deterministic cost cap, and the call budget is thread-safe.
- Error policy: 401/403/404 and a model-not-found error raise `ProviderConfigError`, which aborts the run. Bad output and exhausted retries raise `LLMError`, recorded as a per-chunk warning. The OpenAI provider adapts the token parameter and temperature from the 400 error's `param`, judged against what *that* request sent (a concurrency race was found and fixed live).
- With a remote embedder, AER does not embed unindexed nodes ad hoc (that would be one HTTP call per node); the query vector is computed once.
- Evaluation tools default to `--models offline` (free, reproducible). Real models require `--models env`, and LLM extraction additionally requires `--llm-extract [--max-llm-chunks N]`. The tests force offline providers via env vars, so they never read the developer's `.env`.
**Consequences:** Dense retrieval now uses a real semantic model, so offline runs 1–3 are not comparable with env runs; they are separate baselines. With `gpt-6-luna`, temperature cannot be 0, so extraction is not bit-for-bit reproducible across cache misses; the completion cache makes reruns reproducible.

## ADR-016 · Pinned evidence is gated and capped; generic entities excluded from paths; incremental rounds (2026-12-11)
**Context:** In run 2, E4 multipath raised the irrelevant-context ratio from 0.65 to 0.81. Pinned path and Steiner
chunks bypassed the relevance floor, and paths ran through entities like "American" that are mentioned everywhere.
E5/E6 took about 6 s at p95 because every round redid PPR, expansion, paths and Steiner.
**Decision:**
- Pins need ≥ `pinned_min_relative_score` (0.15) × the top score and are capped at `max_pinned_chunks` (4), in priority
  order: requirement evidence, then path-fact evidence, then path chunks, then Steiner connectors. Only the top
  `max_pinned_paths` (3) paths pin chunks.
- Entities with degree > `path_entity_max_mentions` (50) are skipped as intermediate path and Steiner nodes (anchors exempt).
- Rounds after the first redo graph work only if targeted analysis changed seeds or anchors. New stops: coverage
  unchanged since the last round, and "only cited conflicts remain" (retrieval cannot resolve a contradiction).
**Consequences:** All thresholds are tuning knobs (dev only). The fixture conflict query now stops after round 1.

## ADR-015 · Matched-budget recall is *filled* from each system's full ranking (2026-12-11)
**Context:** `R@Ttok` measured recall within each system's *own* selected context, capped at T. Hybrid always returns
12 chunks; AER stops at its relevance floor. Lower recall at "matched budget" therefore partly reflected AER choosing
to send *less* context. That is a confound, not a like-for-like comparison.
**Decision:** Every system returns its full ranking (AER: selected context, then remaining candidates by score, up to 100).
`R@Tfill` fills exactly T tokens from that ranking. Context quality is reported separately as `ctx_recall`,
`irrelevant_ratio` and `tokens`. Rank metrics (R@k, MRR, nDCG) use the full ranking. Significance is tested
against both E0h_hybrid and E2_ppr on R@5, R@2000fill, irrelevant_ratio and tokens.
**Consequences:** Runs 1–2 report `R@2000tok` (old definition) and are not directly comparable with run 3+ on that column.

## ADR-014 · Whole-graph PPR on a versioned CSR cache; ACL as a node mask (2026-12-11)
**Context:** Once the mention extractor produced a real graph (52.9k nodes and 134.8k edges on 2Wiki), per-query
`local_subgraph(...).copy()` used about 85% of AER time (3.5 s/query on a 1.5k-passage subset).
**Decision:** `MemoryGraphStore` keeps a mutation `version`. `SparseGraphCache` rebuilds a symmetric weighted CSR
only when the version changes, and PPR runs over the whole graph (as HippoRAG does). Authorization is applied
exactly as A′ = M·A·M with a cached per-principal visibility mask. Path search walks `GraphStore.neighbors()`
directly (`beam_paths_fn`). Degrees and chunk token sets are cached.
**Consequences:** About 1.1 s/query on the full 2Wiki corpus, down from roughly 3.5 s on a quarter of it. Stores without
`version`/`g` (Neo4j) still use the local-subgraph path. Whole-graph PPR changes scores relative to 4-hop local PPR,
so run 2 is not directly comparable to run 1 on the PPR component alone.

## ADR-013 · Gazetteer by n-gram dictionary, not regex alternation (2026-12-11)
**Context:** A single regex alternation over all entity names cost O(chars × entities). With 30k+ entities, indexing
stalled for over 15 minutes.
**Decision:** Probe a dictionary of casefolded word n-grams (n ≤ 6) at each token, longest match first.
O(tokens × 6). A regression test bounds the time at 20k entities.

## ADR-012 · Offline mention extraction + verbatim-mention fallback in coverage (2026-12-11)
**Context:** 2Wiki run 1 had 68 entities for 6,119 passages, and E5 abstained on 100% of answerable questions.
**Decision:** Add `MentionExtractor` (proper nouns and identifiers → MENTIONS edges, no relations) to the defaults.
The `CompletenessEngine` accepts verbatim mentions in selected passages when no graph entity exists, scored
below graph-anchored evidence.
**Trade-off:** Many more (noisier) entities and 1,879 merge proposals on 2Wiki, all pending review and not auto-merged.

## ADR-011 · Relative relevance floor in chunk selection (2026-12-11)
**Context:** The first AER version filled all 12 context slots even when only 2 chunks were relevant. That inflated irrelevant context, which the core hypothesis says AER should reduce.
**Decision:** Non-pinned chunks must score ≥ `min_relative_score` (0.35) × the best chunk's score. Requirement and path evidence stays pinned.
**Consequences:** On the fixture corpus, the multi-hop query went from 12 chunks to 5 with full coverage kept. The floor is a tuning knob, set on the dev split only.

## ADR-010 · Seed priorities normalized in best-first expansion (2026-12-11)
**Context:** Bug: every seed entered the frontier at priority 1.0, so weak passage seeds got maximal expansion credit and all chunk scores came out flat.
**Decision:** Seed priority = seed weight / max seed weight.

## ADR-009 · Conservative entity resolution (2026-12-11)
**Decision:** Merge automatically only on identical id, identical external id, or a single exact name/alias match with compatible types. Fuzzy matches, ambiguous exact matches and type-incompatible exact matches (e.g. component "Query Engine" vs class `QueryEngine`) become `MergeProposal`s that require approval.
**Trade-off:** Lower recall of merges, which can split evidence, in exchange for never silently fusing distinct things. Graphiti auto-merges at fuzzy similarity ≥ 0.9; we chose to be stricter.

## ADR-008 · Completeness is structured, not LLM-declared (2026-12-11)
**Decision:** Requirements come from the planner; the `CompletenessEngine` checks them with deterministic rules. An LLM judge may later add a separate signal in the uncertain middle band only.
**Consequences:** Behaviour is reproducible and testable. Rule-based planning limits recall on paraphrased or implicit questions, so an LLM planner is on the roadmap.

## ADR-007 · LLM relations must quote their source verbatim (2026-12-11)
**Decision:** `LLMExtractor` drops any relation or claim whose quote is not found in the chunk (whitespace- and case-insensitive). Kept relations stay `UNVERIFIED`: the quote proves the span exists, not that it entails the relation.

## ADR-006 · Contradictions are classified and exposed, never resolved silently (2026-12-11)
**Decision:** Claims are grouped by (subject, attribute). Values are unit-normalized (e.g. `0.12 s` = `120 ms`). Differences are classified as `superseded` (same source, different versions), `qualified` (different qualifiers) or `conflict`. Retrieval returns all of them with citations; no source authority is applied to drop claims.

## ADR-005 · Deterministic ids everywhere (2026-12-11)
**Decision:** source_id = H(workspace, uri). doc_id = H(source_id, content hash). Element, chunk, evidence, fact and claim ids derive from structure and content.
**Consequences:** Re-ingesting identical content is a no-op, and a crashed ingest can be retried safely. A new content hash creates a new version and retires the old one.

## ADR-004 · Algorithms run on NetworkX snapshots behind a `GraphStore` protocol (2026-12-11)
**Decision:** AER uses `neighbors`, `degree` and `local_subgraph`. PPR, beam search and PCST run in Python on the bounded subgraph.
**Trade-off:** Portable across stores and testable offline, but each query pays for subgraph export. At scale: local push PPR, or pushdown to Neo4j GDS behind the same interface.

## ADR-003 · Offline-first defaults (2026-12-11)
**Decision:** The default embedder is `HashingEmbedder` (a deterministic lexical proxy) and the default text extractor is the `PatternExtractor`. The system and its tests run without network access, API keys or GPU.
**Consequences:** **Benchmark numbers produced with these defaults are not comparable to published dense-retrieval systems.** Reports record the embedder and extractor in their metadata.

## ADR-002 · Lightweight parsers first, Docling opt-in (2026-12-11)
**Context:** The dev machine runs Windows with Python 3.14 and no GPU. Docling's full PDF pipeline pulls in torch, and a full install on 3.14 with Windows is unverified.
**Decision:** Use markdown-it-py, openpyxl, pypdf, stdlib html/ast/csv now. Docling becomes an optional adapter mapped into the same canonical model.

## ADR-001 · `src/` layout, single package `eagle` (2026-12-11)
**Decision:** The brief's top-level folders (ingestion/, knowledge/, graph/, retrieval/…) live as subpackages of `src/eagle/`, so the code installs and imports cleanly. Evaluation datasets and reports live at the top level under `evaluation/`.
