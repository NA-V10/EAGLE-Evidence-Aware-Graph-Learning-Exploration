# Experiment Log

Rules: every run records dataset, split, code state, embedder, extractors and config (full metadata is in each
report's `results.json`). Tuning uses the **dev split only** (2Wiki queries 0–199). Queries 200–999 are reserved
for a single final test run. Negative results are recorded the same way as positive ones.

---

## Run 0 — fixture smoke test (2026-12-11)

- Data: `evaluation/datasets/orion_custom.json`. 10 questions over 6 fixture files (md, csv, py). Questions and gold
  were written by the AI assistant and are **not human-reviewed** (`reviewed: false`).
- Report: `evaluation/reports/orion_custom/`
- Result: every system reaches R@5 = 1.0 (the corpus is too small to separate them). Graph variants cut mean context
  from about 160 to about 95 tokens and the irrelevant-context ratio from 0.60 to 0.50. E5+ abstention F1 = 0.67;
  E0–E4 cannot abstain. PPR variants have lower MRR than hybrid (0.75 vs 0.875).
- Conclusion: pipeline smoke test only. **Not evidence for or against the hypothesis.**

## Run 1 — 2WikiMultiHopQA dev 0–199, offline defaults (2026-12-11)

- Data: HF `osunlp/HippoRAG_2` → `2wikimultihopqa_corpus.json` (6,119 passages) and `2wikimultihopqa.json`, queries 0–199.
- Embedder: `hashing-384` (lexical proxy, **not semantic**). Extractors: structural + pattern. No LLM.
- KB: 6,119 chunks, **68 entities**. Index time 23 s. Report: `evaluation/reports/2wiki_dev200_baseline/`

| system | R@2 | R@5 | AR@5 | MRR | R@2000tok | irrelevant | tokens | p95 ms | abstain |
|---|---|---|---|---|---|---|---|---|---|
| E0 vector | 0.344 | 0.426 | 0.14 | 0.663 | 0.504 | 0.888 | 1286 | 1 | 0 |
| **E0h hybrid** | **0.476** | **0.615** | **0.27** | **0.853** | **0.686** | **0.831** | 1222 | 12 | 0 |
| E1 graph 1-hop | 0.469 | 0.583 | 0.23 | 0.837 | 0.651 | 0.848 | 1284 | 202 | 0 |
| E2 PPR | 0.465 | 0.590 | 0.23 | 0.832 | 0.669 | 0.839 | 1245 | 134 | 0 |
| E3 +expansion | 0.473 | 0.599 | 0.24 | 0.840 | 0.681 | 0.835 | 1244 | 188 | 0 |
| E4 +multipath | 0.473 | 0.599 | 0.24 | 0.840 | 0.681 | 0.835 | 1244 | 129 | 0 |
| E5 +completeness | 0.466 | 0.599 | 0.245 | 0.836 | 0.678 | 0.836 | 1248 | 288 | **1.0** |
| E6 +contradictions | 0.466 | 0.599 | 0.245 | 0.836 | 0.678 | 0.836 | 1248 | 407 | **1.0** |

Paired bootstrap on R@2000tok, relative to E2: hybrid +0.0175 [+0.006, +0.031]; E3 +0.0125 [+0.0025, +0.025];
E1 −0.0175 [−0.034, −0.004].

**Findings**
1. **The hypothesis is not supported in this configuration.** Hybrid lexical+proxy-dense retrieval beats every graph
   variant. Query-aware expansion (E3) beats plain PPR (E2) by a small but significant margin, and still trails hybrid.
2. **Root cause (likely): the graph is almost empty** (68 entities for 6,119 passages). The pattern extractor finds
   almost no relations in Wikipedia prose, so graph signals mostly add noise to the hybrid candidates. Published
   graph-RAG systems rely on LLM OpenIE. This run cannot say whether AER helps once a real graph exists.
3. **Design flaw found: E5/E6 abstained on 100% of answerable questions.** ENTITY requirements could only be met
   through graph anchors, so entities missing from the sparse graph were reported as "unknown" even when retrieved
   passages named them verbatim.
4. E4 equals E3 because no RELATION requirement had both endpoints anchored, so path search never fired.
5. Latency: AER p95 is 130–410 ms in pure Python, against 12 ms for hybrid.

**Changes made on the dev split in response** (generic mechanisms, not dataset-specific)
- Completeness: verbatim text-mention fallback for ENTITY, RELATION and ATTRIBUTE requirements, scored lower
  than graph-anchored evidence (regression test `test_textual_mention_satisfies_entity_without_graph_entity`).
- Offline `MentionExtractor` (proper-noun and identifier mentions → chunk–entity MENTIONS edges, a HippoRAG-style
  passage–phrase graph without triples) added to the default extractors.
- (After run 2 started) open-relation requirements ("what does X depend on") in planner and coverage.

## Run 2 — same dev split, after fixes (2026-12-11)

- Code changes since run 1 (all general, see DECISIONS ADR-012…014): `MentionExtractor`, verbatim-mention fallback in
  coverage, open-relation requirements, n-gram gazetteer, whole-graph PPR on a CSR cache, and a **scoring bug fix**:
  graph score components used to *accumulate* across adaptive rounds, which inflated E5/E6 graph scores. They are
  now recomputed per round and combined with `score_weights`.
- KB: 6,119 chunks, **34,460 entities**, 52,872 nodes, 134,836 edges, 2 facts, 1,879 pending merge proposals.
- Report: `evaluation/reports/2wiki_dev200_run2/` (27.6 min wall time).

| system | R@2 | R@5 | AR@5 | MRR | R@2000tok | irrelevant | tokens | p95 ms |
|---|---|---|---|---|---|---|---|---|
| E0 vector | 0.344 | 0.426 | 0.14 | 0.663 | 0.504 | 0.888 | 1286 | 1 |
| E0h hybrid | 0.476 | 0.615 | 0.27 | 0.853 | 0.686 | 0.831 | 1222 | 14 |
| E1 graph 1-hop | 0.469 | 0.584 | 0.23 | 0.840 | 0.644 | 0.839 | 1351 | 2481 |
| E2 PPR | 0.499 | 0.629 | 0.29 | 0.874 | 0.664 | 0.645 | 827 | 302 |
| E3 +expansion | 0.509 | 0.620 | 0.28 | 0.877 | 0.670 | 0.660 | 885 | 845 |
| E4 +multipath | 0.481 | 0.585 | 0.25 | 0.864 | 0.650 | 0.814 | 1248 | 1502 |
| E5 +completeness | 0.505 | 0.635 | 0.31 | 0.855 | 0.686 | 0.826 | 1407 | 5992 |
| E6 +contradictions | 0.505 | 0.635 | 0.31 | 0.855 | 0.686 | 0.826 | 1407 | 6003 |

Paired bootstrap vs **E0h hybrid** (5k resamples; 95% CI):
- E2: irrelevant ratio **−0.186** [−0.226, −0.149]; tokens **−395** [−465, −327]; R@5 +0.014 [−0.013, +0.041] (n.s.);
  R@2000tok −0.023 [−0.045, −0.001].
- E3: R@2 **+0.033** [+0.001, +0.064]; irrelevant −0.171; tokens −338; R@5 +0.005 (n.s.).
- E5: R@5 +0.020 [−0.011, +0.053] (n.s.); AR@5 +0.040 [−0.015, +0.095] (n.s.); tokens **+184** [+96, +276].

**Findings**
1. **"Reduces irrelevant context": supported on dev.** PPR cuts context by 32% and the irrelevant share by 19 points
   with no significant loss in rank recall.
2. **"Improves multi-hop evidence recall": not supported yet.** The only significant gain is E3 R@2 (+3.3 pts, CI
   barely above 0). E5's R@5/AR@5 gains are not significant and come with *more* context.
3. **Methodology flaw found:** R@T is "recall within a cap", and systems return different amounts of context
   (hybrid always 12 chunks; PPR stops at the relevance floor). It is therefore not a matched-budget comparison.
   Fix: every system exposes a full ranking and the evaluator fills exactly T tokens from it (R@T-filled).
4. **E4 multipath hurts** (irrelevant 0.65 → 0.81, R@5 −0.04 vs E3). Pinned path and Steiner chunks bypass the
   relevance floor, and in a mention-only graph the paths run through generic entities.
5. **E5/E6 latency p95 ≈ 6 s** (up to 3 rounds). Not acceptable. Needs incremental rounds (reuse PPR/expansion;
   only targeted work per round) and an early stop when another round cannot change coverage.
6. **E6 = E5**: 2Wiki has no detectable contradictions (0). E6 must be measured on the custom benchmark.
7. Abstention is 0% on all-answerable 2Wiki (run 1: 100%). Abstention *quality* needs MuSiQue-Full.

Caveats: offline lexical-proxy embedder, no LLM extraction, a single 200-query dev split that has also informed
development decisions (overfitting risk). Claims require the single test-split run (queries 200–999).

## Run 3 — same dev split, fair metrics + E4/E5 fixes (2026-12-11)

Code: ADR-015 (full rankings, R@T-filled), ADR-016 (pin gating/caps, generic-entity skipping, incremental rounds,
early stops). Rank metrics (R@k, MRR, nDCG) are now computed on each system's full ranking, so they are **not
directly comparable to runs 1–2** (hybrid R@5 0.615 → 0.585 is a metric change, not a regression).
Report: `evaluation/reports/2wiki_dev200_run3/`. Index 43 s; 52,872 nodes / 134,836 edges.

| system | R@2 | R@5 | AR@5 | MRR | R@2000fill | ctx_recall | irrelevant | tokens | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|---|---|---|
| E0 vector | 0.344 | 0.426 | 0.14 | 0.667 | 0.538 | 0.504 | 0.888 | 1286 | 2 | 2 |
| E0h hybrid | 0.479 | 0.585 | 0.25 | 0.854 | 0.679 | 0.651 | 0.849 | 1247 | 8 | 13 |
| E1 1-hop | 0.469 | 0.584 | 0.23 | 0.840 | 0.668 | 0.646 | 0.839 | 1351 | 678 | 1656 |
| **E2 PPR** | 0.500 | **0.646** | **0.31** | 0.875 | 0.706 | 0.666 | **0.645** | **827** | 186 | 232 |
| E3 expansion | 0.509 | 0.621 | 0.28 | 0.878 | 0.708 | 0.673 | 0.660 | 885 | 374 | 675 |
| E4 multipath | 0.415 | 0.599 | 0.27 | 0.778 | 0.708 | 0.670 | 0.710 | 910 | 729 | 1481 |
| E5 completeness | 0.376 | 0.593 | 0.255 | 0.744 | 0.703 | 0.696 | 0.814 | 1459 | 932 | 3940 |
| E6 contradictions | = E5 | | | | | | | | 766 | 3462 |

Paired bootstrap (5k), 95% CI:
- **E2 vs hybrid:** R@5 **+0.061** [+0.031, +0.093]; R@2000fill **+0.028** [+0.008, +0.049]; irrelevant
  **−0.204** [−0.242, −0.167]; tokens **−420** [−491, −349]. All significant.
- E3 vs hybrid: R@5 +0.036 [+0.006, +0.066]; R@2000fill +0.029 [+0.008, +0.051]. E3 vs E2: R@5 **−0.025**
  [−0.043, −0.009]; R@2000fill +0.001 (n.s.); tokens +57.
- E4 vs E2: R@5 −0.048 [−0.071, −0.026]; R@2000fill +0.001 (n.s.); irrelevant +0.065; tokens +83.
- E5 vs E2: R@5 −0.054 [−0.080, −0.028]; R@2000fill −0.004 (n.s.); irrelevant +0.169; tokens +632.
  E5 ctx_recall 0.696 is the highest of all systems, but bought with +632 tokens.

**Findings**
1. **Under the fair matched-budget metric, PPR beats hybrid on recall and context at once** (R@5 +6.1 pts,
   R@2000fill +2.8 pts, −34% tokens, −20 pts irrelevant). This is the first dev evidence for the recall half
   of the hypothesis. It is a PPR (E2) result, not a result of the later AER stages.
2. **Stages after E2 do not help on 2Wiki with this graph.** E3/E4/E5 tie E2 on R@2000fill and lose on R@5,
   MRR and context size. Their extra evidence is real (ctx_recall rises to 0.696) but ranked/selected worse.
3. **E4 fix partially worked:** irrelevant 0.81 (run 2) → 0.71, R@5 now above hybrid; still worse than E2/E3.
   Pinned path chunks still displace better-ranked chunks at the top (R@2 0.415 vs 0.509 for E3).
4. **E5 latency improved but not enough:** p95 6.0 s → 3.9 s; p50 0.93 s. Still above an interactive target.
5. Caveats unchanged: hashing embedder, mention-only graph (2 facts, 55 claims), dev split used for
   development decisions. Test split (200–999) not run.

## Run 4 — dev tuning grid, full AER (E6 flags), queries 0–99 (2026-12-11)

Offline defaults, code as in run 3. Report: `evaluation/reports/tune_2wiki_dev100/`. Latency is not comparable
across rows: the 300-passage LLM pilot ran concurrently for part of the grid.

| variant | R@5 | R@2000fill | irrelevant | tokens |
|---|---|---|---|---|
| default | 0.605 | **0.703** | 0.832 | 1403 |
| hybrid_heavy | 0.615 | 0.695 | 0.833 | 1307 |
| graph_heavy | 0.540 | 0.650 | 0.816 | 1475 |
| no_expansion_score | 0.615 | 0.690 | 0.843 | 1451 |
| floor_0.2 | 0.603 | **0.703** | 0.863 | 1491 |
| floor_0.5 | 0.605 | **0.703** | **0.767** | **1208** |
| ppr_alpha_0.3 | 0.600 | 0.695 | 0.829 | 1413 |
| ppr_alpha_0.7 | 0.608 | 0.695 | 0.851 | 1444 |
| rrf_k_10 | 0.610 | 0.688 | 0.828 | 1481 |

**Findings**
1. No variant beats the default on matched-budget recall. With 100 queries, differences under ~0.02 are noise.
2. `graph_heavy` clearly hurts (−0.05 R@2000fill). More graph weight is not the fix while the graph is
   mention-only. This is consistent with run 3, where E2 beats the later stages.
3. `min_relative_score = 0.5` is the only Pareto move: same recall, −6.5 pts irrelevant, −195 tokens.
   Candidate default change, to be confirmed on queries 100–199 before adoption (not yet adopted).
4. Weighting and PPR-α are not the bottleneck. The evidence points at graph quality (2 facts in 6k passages)
   and the hashing embedder, which the real-model runs now test.

## Pilot — LLM extraction, first 300 2Wiki passages, gpt-6-luna (2026-12-11)

Report: `evaluation/reports/pilot_llm300/pilot.json`.
- **First attempts failed and were fixed (ADR-017 addendum).** Thread-unsafe SQLite cache crashed the run. With
  the first prompt the model wrote ~1,300 output tokens per passage, and 117 replies were empty (output cap spent on
  hidden reasoning); the empty replies were also cached. Fixes: concise prompt (shortest verbatim quote, ≤8-word
  descriptions; extractor `llm@2`), `reasoning_effort=low`, 4,000-token cap, empty reply = retryable error and
  never cached, locks on both caches. Estimated cost of the failed attempts: ~₹15–25 (not metered).
- **Final pilot:** 300 passages, 308 calls (8 retries), **0 failures**, 212 s at 8 workers. 822 input / 670 output
  tokens per call. **Spent $0.129 (≈₹11).** Projection for all 6,119 passages: 5.2M input / 4.2M output tokens,
  **≈$2.6 (≈₹231)** at the published $0.10 / $0.50 per 1M tokens.
- **Yield:** 1,604 facts and 1,378 claims from 300 passages (≈5.3 facts/passage; the offline extractors produced
  2 facts for the whole 6,119-passage corpus). Quote verification dropped 70 relations and 5 claims (≈4%).
  Sampled facts are correct and verbatim-grounded, e.g. Teutberga –DAUGHTER_OF→ Boso the Elder ("a daughter of
  Bosonid Boso the Elder").
- **Quality issues to address before or after the full run:** (1) predicates are not normalized: inverse and
  duplicate forms (DIRECTED / DIRECTED_BY, SON_OF / DAUGHTER_OF) fragment relation matching; (2) some
  objects are phrases, not entities ("Tuscany and the familial possession of Lucca to Boso"); (3) 5 contradictions
  detected, not yet reviewed; (4) some entities are not verbatim ("United States"), kept as unverified.

## Run 5 — real embeddings, old planner, offline extractors, dev 0–199 (2026-12-12)

`text-embedding-3-small` (1536-d), planner rules@1, no LLM extraction. Code: working tree just before commit e3c775f.
Report: `evaluation/reports/2wiki_dev200_run5_emb/`. Latency is NOT usable: low free memory, tests running
concurrently, and E0 vector includes the query-embedding API call (later systems hit the cache).

| system | R@2 | R@5 | MRR | R@1000fill | R@2000fill | ctx_recall | irrelevant | tokens |
|---|---|---|---|---|---|---|---|---|
| E0 vector | 0.604 | 0.691 | 0.960 | 0.695 | 0.726 | 0.735 | 0.851 | 1607 |
| **E0h hybrid** | **0.634** | **0.699** | 0.950 | 0.704 | **0.749** | 0.733 | 0.834 | 1396 |
| E1 1-hop | 0.569 | 0.641 | 0.926 | 0.648 | 0.711 | 0.689 | 0.825 | 1483 |
| E2 PPR | 0.555 | 0.680 | 0.900 | 0.699 | 0.743 | 0.716 | **0.630** | **801** |
| E3 expansion | 0.558 | 0.689 | 0.903 | **0.713** | 0.746 | 0.729 | 0.671 | 945 |
| E4 multipath | 0.470 | 0.681 | 0.803 | 0.703 | 0.744 | 0.731 | 0.696 | 977 |
| E5 = E6 | 0.399 | 0.629 | 0.752 | 0.651 | 0.718 | 0.723 | 0.805 | 1591 |

Paired bootstrap vs hybrid (95% CI): E2 R@5 −0.019 [−0.036, −0.003]; E2 R@2000fill −0.006 [−0.025, +0.011] (n.s.);
E2 irrelevant −0.203 [−0.241, −0.168], tokens −595. E3 R@5 −0.010 (n.s.), R@2000fill −0.003 (n.s.).
E5 R@5 −0.070 [−0.100, −0.041], R@2000fill −0.031 [−0.054, −0.010].

**Findings**
1. **The recall advantage of PPR (run 3) does not survive a real embedder.** At a matched 2,000-token budget
   E2–E4 tie hybrid; on R@5 E2 is slightly but significantly worse. The recall half of the hypothesis is
   currently NOT supported.
2. **The context advantage is confounded.** E2 returns 43% fewer tokens, but hybrid always returns 12 chunks and
   has no relevance cutoff. Hybrid cut at 1,000 tokens reaches recall 0.704, against E2's context recall 0.716 at
   801 tokens: most of the benefit may come from stopping early, not from the graph. Needed control: hybrid
   with the same relevance floor. This caveat also applies to the "irrelevant context" claims in runs 2 and 3.
3. E5/E6 are significantly worse than hybrid and than E2. Planner rules@1 fed them wrong requirements (ADR-019).
   Run 6 repeats this run with rules@2 to isolate that.

## Run 6 — planner rules@2, otherwise as run 5 (2026-12-12)

Report: `evaluation/reports/2wiki_dev200_run6_planner2/`. E5/E6 R@5 0.629 → 0.671, irrelevant 0.805 → 0.704,
tokens 1591 → 1059; E2–E4 change by ≤ 0.01. No stage beats hybrid (0.699). The planner was part of E5's problem.
The fix was also partly undone in AER: the corpus contains entities named "Film" and "Place of birth", and the
entity lexicon passed them to the planner as query entities. Fixed before run 7.

## Run 7 — hop following (E7), real embeddings, no LLM calls, dev 0–199 (2026-12-12)

Diagnosis from run 5 by question type: hybrid R@5 was 1.00 on comparison but 0.60 on compositional and 0.54 on
bridge comparison. The missing passage is the second hop, whose entity the question never names. E7 reads the role
holder from the first passage and fetches the passage about that entity (ADR-020).

**Selection protocol:** about 15 variants tried on queries 0–99; one frozen, then run once on 100–199:
R@5 0.865 vs hybrid 0.710, +0.155 [+0.102, +0.205]. Afterwards one bug fix (question words such as "Film" cannot
be role holders) and path search gated to connection questions; run 7 measures that final code on all 200.

| system | R@2 | R@5 | AR@5 | MRR | R@2000fill | ctx_recall | irrelevant | tokens | p50 / p95 ms |
|---|---|---|---|---|---|---|---|---|---|
| E0h hybrid | 0.634 | 0.699 | 0.39 | 0.950 | 0.749 | 0.733 | 0.834 | 1396 | 12 / 24 |
| E0b hybrid, E7's budget | 0.634 | 0.699 | 0.39 | 0.950 | 0.749 | 0.696 | 0.623 | 724 | – |
| E2 PPR | 0.571 | 0.694 | 0.385 | 0.917 | 0.743 | 0.716 | 0.613 | 776 | 178 / 263 |
| E6 (old full AER) | 0.564 | 0.699 | 0.40 | 0.905 | 0.754 | 0.726 | 0.630 | 806 | 258 / 372 |
| **E7 hops (default)** | **0.710** | **0.885** | **0.75** | **0.967** | **0.910** | **0.888** | **0.507** | 789 | 196 / 274 |

Paired bootstrap: E7 vs hybrid R@5 +0.186 [+0.151, +0.223], R@2000fill +0.161 [+0.128, +0.194]. E7 vs hybrid at E7's
budget: ctx_recall +0.191 [+0.159, +0.225], irrelevant −0.116 [−0.149, −0.084]. (The control stops before exceeding
the budget, so it uses 65 tokens fewer on average.)

**Findings**
1. Explicit hop following gives large, significant gains in recall and precision, without LLM extraction.
2. **E2's "cleaner context" was an artefact of stopping early:** at equal tokens hybrid matches it (dev 0–99: context
   recall 0.695 vs 0.700, irrelevant 0.583 vs 0.590). The related claims in runs 2, 3 and 5 are withdrawn.
3. Expansion, multi-path, Steiner and extra completeness rounds add nothing measurable on top of E7 (dev 0–99).

**Limits:** one dataset. 2Wiki questions are template-like, the role vocabulary was written after reading dev
questions, and its passages open with their title, which the method uses. Expect smaller gains elsewhere. Retrieval
only; answer quality is not measured. The test split (200–999) has not been run. Needs HotpotQA/MuSiQue.

## Run 8 — frozen E7 on two new datasets, first 200 questions each, real embeddings (2026-12-12)

No design change and no question text read beforehand. MuSiQue gold is the exact passage (many passages share a
title). Reports: `evaluation/reports/{musique,hotpotqa}_first200_run8`. Latencies are unusable: another benchmark was
running on the machine.

| dataset | system | R@2 | R@5 | R@2000fill | ctx_recall | MRR |
|---|---|---|---|---|---|---|
| MuSiQue | vector | 0.371 | **0.555** | 0.683 | 0.666 | 0.768 |
| | hybrid | 0.388 | 0.520 | 0.645 | 0.631 | 0.804 |
| | E2 PPR | 0.395 | 0.531 | 0.678 | 0.604 | 0.815 |
| | E7 hops | 0.333 | 0.533 | 0.683 | 0.661 | 0.686 |
| HotpotQA | vector | **0.650** | 0.805 | 0.895 | 0.883 | **0.906** |
| | hybrid | 0.620 | 0.808 | **0.943** | 0.928 | 0.895 |
| | E2 PPR | 0.518 | 0.778 | 0.938 | 0.910 | 0.805 |
| | E7 hops | 0.555 | **0.815** | 0.940 | **0.930** | 0.818 |

**Finding: E7's large 2Wiki gain does not generalise.** R@5 vs hybrid is +0.013 [−0.013, +0.040] on MuSiQue and +0.008
[−0.028, +0.040] on HotpotQA. Top ranks are significantly *worse* than hybrid on both (MRR −0.118 and −0.077; R@2 −0.055
and −0.065). The fixed role vocabulary fits 2Wiki's templates, not paraphrased or nested questions.

## Run 9 — LLM question splitting (E8), MuSiQue (2026-12-12)

`gpt-6-luna` splits the question into at most 4 steps. Each step is searched (hybrid), the model reads a short answer from
6 passages (6 more if unanswered), and the answer fills the next step. **Control `E0p`:** the same model picks up to 5 of
the top 20 hybrid passages in one call, without splitting.

**Selection protocol:** designed on questions 0–99, where 1, 2 and 3 reads per step gave R@5 0.708 / 0.717 / 0.722; 2 was
chosen. Prompts and weights were not tuned. Then run once on 100–199 (table). Aggregate E7 and baseline scores over 0–199
had been seen in run 8. The control's prompt was not tuned either, and it was not run on 0–99.

| system (100–199) | R@2 | R@5 | AR@5 | MRR | R@2000fill | ctx_recall | irrelevant | tokens | p50 / p95 s |
|---|---|---|---|---|---|---|---|---|---|
| vector | 0.350 | 0.556 | 0.22 | 0.751 | 0.678 | 0.663 | 0.875 | 1582 | 0.01 / 0.01 |
| hybrid | 0.403 | 0.530 | 0.17 | 0.820 | 0.654 | 0.638 | 0.874 | 1550 | 0.01 / 0.03 |
| E7 hops | 0.393 | 0.562 | 0.22 | 0.726 | 0.684 | 0.663 | 0.864 | 1471 | 0.40 / 1.06 |
| E0p control, LLM picks | **0.604** | 0.663 | 0.34 | **0.931** | 0.691 | 0.627 | **0.285** | 379 | 2.1 / 4.2 |
| **E8 splitting** | 0.454 | **0.710** | **0.42** | 0.792 | **0.806** | **0.734** | 0.567 | 680 | 6.9 / 12.5 |

Paired bootstrap:
- E8 vs vector: R@5 +0.154 [+0.096, +0.212], R@2000fill +0.128 [+0.079, +0.176], MRR +0.041 (n.s.).
- E8 vs control: R@5 +0.047 [−0.009, +0.103] (**not significant**), R@2000fill +0.115 [+0.064, +0.168], ctx_recall +0.108
  [+0.045, +0.173], but R@2 −0.150 [−0.218, −0.083] and MRR −0.139 [−0.201, −0.076].

**Findings**
1. Splitting beats every system without an LLM on recall, and the design result held on the check questions.
2. Much of the R@5 gain comes from an LLM reading passages at all: the one-call control gets about two thirds of it. What
   splitting adds is finding passages that the original question does not retrieve (R@2000fill, context recall).
3. The control ranks the very top better. Combining the two (split to find, then one pick to order) is untested.
4. 24 of 100 chains stopped at an unanswered step. No call failed.

**Cost (token counts at assumed prices $0.10 / $0.50 per 1M, ₹88/$; not a bill):** ₹0.033 for the control, ₹0.041 for E8, per
question. Total spend on question splitting so far ₹12.11 of the ₹25 cap (query embeddings are outside the ledger).

**Limits:** one dataset, 100 check questions, one model. Retrieval only; answers are not scored.

## Run 10 — question splitting + final pick (E9), MuSiQue (2026-12-12)

E9 = E8, then the model sees the 12 best passages once with the original question and puts the needed ones first.
Passages it does not pick keep their score. **Selection protocol:** two forms tried on design questions 0–49 (without /
with the step answers shown: R@5 0.783 / 0.762, MRR 0.905 / 0.891); the simpler one was frozen and run once on
200–299, which no earlier run had used. Report: `evaluation/reports/musique_200_299_run10`.

| system (200–299) | R@2 | R@5 | AR@5 | MRR | R@2000fill | ctx_recall | irrelevant | tokens |
|---|---|---|---|---|---|---|---|---|
| vector | 0.397 | 0.518 | 0.18 | 0.759 | 0.656 | 0.639 | 0.888 | 1573 |
| hybrid | 0.389 | 0.478 | 0.15 | 0.733 | 0.653 | 0.633 | 0.883 | 1486 |
| E7 hops | 0.308 | 0.515 | 0.17 | 0.693 | 0.686 | 0.657 | 0.844 | 1418 |
| E0p control, LLM picks | 0.556 | 0.632 | 0.29 | **0.920** | 0.680 | 0.589 | 0.252 | 287 |
| E8 splitting | 0.521 | 0.740 | 0.51 | 0.849 | **0.840** | 0.742 | 0.522 | 614 |
| **E9 splitting + pick** | **0.633** | **0.784** | **0.57** | 0.910 | **0.840** | **0.759** | **0.251** | 347 |

Paired bootstrap, E9 minus baseline:
- vs vector: R@5 +0.266 [+0.213, +0.321], MRR +0.150 [+0.089, +0.213], irrelevant −0.636 [−0.697, −0.573].
- vs control: R@5 +0.153 [+0.101, +0.207], R@2 +0.077 [+0.023, +0.130], AR@5 +0.28 [+0.19, +0.38], R@2000fill +0.160
  [+0.109, +0.212]; MRR −0.011 and irrelevant share 0.000 (no difference).
- vs E8: R@5 +0.044 [+0.018, +0.074], R@2 +0.112 [+0.070, +0.155], MRR +0.060 [+0.027, +0.098].

R@5 by steps, vector / control / E9: 2-hop (58) 0.612 / 0.681 / 0.862; 3-hop (29) 0.425 / 0.609 / 0.678; 4-hop (13)
0.308 / 0.462 / 0.673.

**Findings:** this supports the central hypothesis on MuSiQue for recall and irrelevant context: adaptive retrieval
guided step by step beats vector, hybrid and a same-model control. It does *not* show that the graph helps: steps are
searched with hybrid retrieval, and graph parts were not ablated here. 25 of 100 chains stopped at an unanswered step;
no call failed.

**Cost and latency (estimates from token counts):** control ₹0.033, E8 ₹0.036, E9 ₹0.059 per question. Total
₹23.57 of the ₹25 cap. E9 reused E8's cached steps, so its reported 2.3 s is too low: uncached it is about 9 s
(6.6 + 2.3).

**Limits:** one dataset, 100 check questions, one model. E9 makes several model calls per question against the
control's one, so it buys its gain with more compute. Retrieval only; answers are not scored.

## Run 11 — graph ablation of question splitting, MuSiQue (2026-12-12)

Same systems with every graph component off (`NO_GRAPH`: no anchors, PPR, paths, pins or completeness). The steps never
use the graph, so E8 could be compared on all 300 questions from cached replies (₹0); E9 on design questions 0–49.

| system | n | R@2 | R@5 | MRR | R@2000fill | ctx_recall | irrelevant |
|---|---|---|---|---|---|---|---|
| E8 graph on | 300 | 0.486 | 0.722 | 0.812 | 0.828 | **0.731** | 0.535 |
| E8g graph off | 300 | **0.609** | 0.728 | **0.907** | 0.830 | 0.707 | **0.462** |
| E9 graph on | 50 | 0.625 | 0.783 | 0.905 | 0.862 | 0.763 | 0.247 |
| E9g graph off | 50 | 0.677 | 0.798 | **0.977** | 0.862 | 0.748 | **0.166** |

Graph on minus off, E8: R@2 −0.124 [−0.152, −0.095], MRR −0.095 [−0.127, −0.065], R@5 −0.006 (n.s.), ctx_recall +0.025
[+0.014, +0.037].

## Runs 12–13 — E8/E9 on HotpotQA and 2Wiki, 100 questions each (2026-12-12)

Design frozen on MuSiQue; nothing tuned here. HotpotQA 200–299 was unused before. 2Wiki 100–199 is dev data on which E7
had been checked, so it favours E7. E9g (run 13) was added after seeing run 12, with no settings changed.

| dataset | system | R@2 | R@5 | AR@5 | MRR | ctx_recall | irrelevant | tokens |
|---|---|---|---|---|---|---|---|---|
| HotpotQA | vector | 0.650 | 0.820 | 0.64 | 0.946 | 0.915 | 0.885 | 1492 |
| | hybrid | 0.610 | 0.840 | 0.69 | 0.917 | 0.930 | 0.879 | 1473 |
| | E7 hops | 0.555 | 0.825 | 0.67 | 0.827 | **0.950** | 0.869 | 1478 |
| | E0p control | 0.895 | 0.925 | 0.86 | **0.984** | 0.870 | 0.045 | 189 |
| | E8 / E8g | 0.735 / 0.845 | 0.945 / 0.945 | 0.90 / 0.90 | 0.923 / 0.962 | 0.940 / 0.905 | 0.501 / 0.367 | 436 / 322 |
| | E9 | 0.875 | **0.965** | **0.94** | 0.975 | **0.950** | 0.153 | 250 |
| | **E9g** | **0.930** | **0.965** | **0.94** | 0.979 | 0.915 | **0.043** | 192 |
| 2Wiki | vector | 0.618 | 0.695 | 0.39 | 0.963 | 0.760 | 0.834 | 1539 |
| | hybrid | 0.650 | 0.710 | 0.41 | 0.947 | 0.753 | 0.821 | 1409 |
| | E7 hops | 0.683 | 0.865 | 0.71 | 0.962 | 0.875 | 0.552 | 851 |
| | E0p control | 0.730 | 0.770 | 0.51 | 0.978 | 0.748 | 0.154 | 462 |
| | E8 / E8g | 0.818 / 0.833 | 0.940 / 0.950 | 0.86 / 0.88 | 0.992 / 1.000 | 0.935 / 0.935 | 0.246 / 0.248 | 459 / 437 |
| | E9 | 0.833 | 0.950 | 0.89 | **1.000** | **0.953** | 0.039 | 345 |
| | **E9g** | **0.843** | **0.960** | **0.91** | 0.995 | **0.953** | **0.029** | 332 |

Paired bootstrap, R@5: E9 vs control +0.040 [+0.010, +0.075] (HotpotQA), +0.180 [+0.135, +0.228] (2Wiki); E9 vs E7 +0.140
[+0.095, +0.190] and +0.085 [+0.040, +0.133]. E9g vs E9 on HotpotQA: R@2 +0.055 [+0.020, +0.090], irrelevant −0.110 [−0.150,
−0.074], R@5 0.000, ctx_recall −0.035 [−0.065, −0.010]; on 2Wiki no significant difference.

**Findings (runs 10–13)**
1. Step-by-step adaptive retrieval with a final pick has the best R@5 on all three datasets and beats a same-model control
   on each. The margin is small on HotpotQA, where one pick over hybrid results is nearly enough.
2. **The central hypothesis holds for "query-aware, adaptive" but not for "graph".** With splitting on, the co-mention graph
   gives no recall gain anywhere and hurts top ranking on MuSiQue and HotpotQA. Its only gain is slightly more gold in the
   selected context (about +0.03 on MuSiQue and HotpotQA), paid for with more irrelevant text.
3. This concerns the cheap graph (pattern extraction and co-mentions). A graph of LLM-extracted relations is untested.

**Cost:** ₹17.93 of a separate ₹20 cap (estimate from token counts); ₹24.53 of the earlier ₹25.
**Limits:** 100 questions per dataset, one model, public datasets the model may have seen in training. Retrieval only.
E9 latencies reported in runs 12–13 reuse cached steps; uncached is roughly 7–9 s.

## Run 14 — answer quality, same questions as runs 10, 12 and 13 (2026-12-12)

The same model (`gpt-6-luna`) answers from the passages each system selected; same prompt for all. Scores are
deterministic: SQuAD-style exact match (EM) and token F1 against the gold answer and aliases. "Wrong" = answered with no
word in common with the gold answer. Splitting = E9g, the default ranking since ADR-023.
Reports: `evaluation/reports/answers_run14`, `answers_run14_2wiki`.

| dataset | system | EM | F1 | no answer | wrong | all gold in context | F1 when all gold |
|---|---|---|---|---|---|---|---|
| MuSiQue 200–299 | hybrid | 0.32 | 0.409 | 0.35 | 0.17 | 0.30 | 0.641 |
| | control (model picks) | 0.34 | 0.420 | 0.38 | 0.14 | 0.21 | 0.873 |
| | **splitting + pick** | **0.41** | **0.518** | 0.26 | 0.13 | 0.54 | 0.716 |
| HotpotQA 200–299 | hybrid | 0.55 | 0.685 | 0.05 | 0.17 | 0.86 | 0.755 |
| | control | 0.60 | 0.715 | 0.06 | 0.14 | 0.75 | 0.771 |
| | **splitting + pick** | **0.61** | **0.727** | 0.03 | 0.16 | 0.84 | 0.771 |
| 2Wiki 100–149 | hybrid | 0.40 | 0.451 | 0.50 | 0.02 | 0.46 | 0.893 |
| | control | 0.38 | 0.431 | 0.46 | 0.08 | 0.46 | 0.877 |
| | **splitting + pick** | **0.60** | **0.701** | 0.16 | 0.08 | 0.86 | 0.815 |

F1, splitting minus baseline (paired bootstrap): MuSiQue +0.109 [+0.021, +0.198] vs hybrid, +0.098 [+0.015, +0.182] vs
control; HotpotQA +0.043 [−0.016, +0.105] and +0.012 [−0.033, +0.058] (**n.s.**); 2Wiki +0.250 [+0.123, +0.387] and +0.270
[+0.160, +0.390]. Pooled over the 250 questions: +0.111 [+0.060, +0.163] vs hybrid (0.528 → 0.638), +0.098 [+0.051, +0.146]
vs control; EM +0.100 [+0.044, +0.156] and +0.076 [+0.028, +0.124]. EM gains on MuSiQue alone are not significant.

**Findings**
1. Better evidence gives better answers where hybrid misses passages (MuSiQue, 2Wiki), mostly by turning "no answer" into
   answers. On HotpotQA hybrid already finds the evidence and there is no measurable gain.
2. Retrieval is no longer the only limit: with every gold passage in context F1 is still 0.72–0.82 for splitting. These
   columns cover different questions per system, so they must not be compared between systems.

**Deviations and limits**
- The first run was stopped: the model often replied with the bare answer instead of JSON, which the code retried and
  sometimes scored as unanswered. Bare answers are now accepted, and the cached first replies were re-scored with one rule
  for all systems. The wasted retries are why 2Wiki has 50 questions, not 100 (the first 50, chosen before seeing scores).
- **The closed-book comparison (no passages) was planned but not run**: the cap was nearly used up. In a 10-question 2Wiki
  trial the model got 4 right from memory, so absolute scores include some memorised answers.
- Strict string scoring rejects some acceptable answers ("Japan" vs "Japanese"). One model; no human check.

**Cost:** ₹14.38 of a ₹15 cap, including ₹1.23 for the trial and ₹0.32 held for four interrupted calls.

## Run 15 — closed-book control: how much does the model know without passages? (2026-12-12)

The same model answers from its own knowledge, on the questions of run 14. **Incomplete:** MuSiQue and HotpotQA are done;
the ₹3 cap stopped 2Wiki partway (closed-book answers used about 240 output tokens each, against about 40 with passages,
so the ₹2 estimate was too low). 2Wiki is therefore not scored, and its questions 150–199 are still missing from run 14.
Report: `evaluation/reports/answers_run15_closed_book` (`answers_run15_2wiki` holds only the selected passages).

| system | MuSiQue EM / F1 | HotpotQA EM / F1 | both: EM / F1 | no answer | wrong |
|---|---|---|---|---|---|
| closed-book | 0.30 / 0.429 | 0.41 / 0.526 | 0.355 / 0.477 | 0.075 | 0.345 |
| hybrid | 0.32 / 0.409 | 0.55 / 0.685 | 0.435 / 0.547 | 0.200 | 0.170 |
| control (model picks) | 0.34 / 0.420 | 0.60 / 0.715 | 0.470 / 0.568 | 0.220 | 0.140 |
| splitting + pick | 0.41 / 0.518 | 0.61 / 0.727 | 0.510 / 0.623 | 0.145 | 0.145 |

F1 minus closed-book: splitting +0.146 [+0.079, +0.212] over both (MuSiQue alone +0.090 [−0.015, +0.194], n.s.; HotpotQA
+0.201 [+0.120, +0.287]); hybrid +0.070 [−0.002, +0.138] over both.

Questions the model cannot answer from memory (closed-book F1 = 0; 47 MuSiQue + 37 HotpotQA; subset chosen after seeing
the data): hybrid 0.384, control 0.398, splitting 0.432. Splitting vs hybrid +0.047 [−0.030, +0.128], **n.s.**

**Findings**
1. The model already knows much of these public datasets. On MuSiQue hybrid passages give no better F1 than no passages.
2. Passages more than halve confidently wrong answers (0.345 → 0.145) with splitting.
3. The answer gain of splitting is **not established for questions the model does not already know**. The subset is small
   and hard, and it lacks 2Wiki, where the gain in run 14 was largest. Testing on private or recent documents would settle
   it. The retrieval results (runs 9–13) score passages, not answers, but the model's knowledge may help it there too.

**Cost:** ₹2.76 of a ₹3 cap.

### Run 15, completed — 2Wiki 100–199 and all 300 questions (2026-12-12)

Replaces the incomplete 2Wiki part above and the 50-question 2Wiki rows of run 14. Report:
`evaluation/reports/answers_run15_2wiki`.

| system | 2Wiki EM / F1 | all 300: EM / F1 | no answer | wrong | F1, 114 questions unknown from memory |
|---|---|---|---|---|---|
| closed-book | 0.55 / 0.633 | 0.42 / 0.529 | 0.057 | 0.323 | 0 by definition |
| hybrid | 0.42 / 0.476 | 0.43 / 0.523 | 0.273 | 0.133 | 0.390 |
| control (model picks) | 0.41 / 0.455 | 0.45 / 0.530 | 0.290 | 0.120 | 0.378 |
| **splitting + pick** | **0.69 / 0.761** | **0.57 / 0.669** | 0.133 | 0.123 | **0.460** |

- All 300, F1: splitting vs hybrid +0.145 [+0.096, +0.195], vs control +0.139 [+0.092, +0.186], vs closed-book +0.139
  [+0.086, +0.194]. Hybrid vs closed-book −0.006 [−0.069, +0.058].
- Unknown from memory (closed-book F1 = 0: 47 MuSiQue, 37 HotpotQA, 30 2Wiki): splitting vs control +0.082 [+0.011,
  +0.156]; vs hybrid +0.070 [−0.001, +0.145], just short of significance. EM differences are not significant.

**Findings (replacing finding 3 above):** on questions the model does not know, the gain is positive but small and
borderline: evidence for it, not proof. Splitting is the only system whose passages beat the model's own memory overall.
Hybrid passages do not, partly because the prompt forbids answering from memory and hybrid leaves 27% unanswered.
**Cost:** ₹1.10 of a ₹3 cap.

## Run 16 — own project documents the model has not seen (2026-12-12)

33 Markdown documents from two private projects, 858 chunks; 50 questions (22 several facts, 20 single fact,
8 unanswerable). Questions were written by the AI assistant, which also wrote many of the documents; every source quote
was machine-checked and the user approved the set. Documents, questions and outputs stay in `data/` (not in git).
Before the run, and before any score was seen, one defect was fixed for all systems: models now read each passage with
its file name and headings (`Chunk.reading_text`). Plain-text passages are unchanged, so runs 9–15 are unaffected.

| system | EM | F1 | no answer | wrong | all evidence in context | unanswerable: declined |
|---|---|---|---|---|---|---|
| closed-book | 0.12 | 0.126 | 0.55 | 0.31 | – | 7 of 8 |
| hybrid | 0.74 | 0.801 | 0.14 | 0.02 | **0.69** | 8 of 8 |
| control (model picks) | **0.86** | **0.867** | 0.05 | 0.07 | 0.62 | 8 of 8 |
| splitting + pick | 0.81 | 0.831 | 0.07 | 0.07 | 0.64 | 8 of 8 |

F1, 42 answerable questions: splitting vs hybrid +0.030 [−0.077, +0.143], vs control −0.036 [−0.140, +0.062]; control vs
hybrid +0.066 [−0.056, +0.190]. **No difference between the three is significant.** Several-fact questions only (22): EM
0.68 / 0.82 / 0.82 for hybrid / control / splitting.

**Findings**
1. Retrieval is clearly useful on unseen documents: 0.80–0.87 F1 against 0.13 from memory, and nothing was invented for
   the 8 unanswerable questions.
2. **The advantage of question splitting on MuSiQue and 2Wiki was not reproduced here.** The corpus is small and hybrid
   already finds most of the evidence, as on HotpotQA. One model pick does at least as well for less money.
3. Most remaining errors of splitting involve facts in table rows (wrong column, or row not found).

**Limits:** 42 answerable questions detect only large differences (intervals are about ±0.11). Not independent: one author
for questions and many documents. Strict scoring rejects a few correct answers in each system.
**Cost:** ₹7.10 of a ₹12 cap.

## Run 17 — own documents again, after the table fix (2026-12-12)

Same documents, questions, systems and model as run 16; code `e2e4c58` (ADR-024: table rows carry column names). This is
a **regression check, not new evidence of quality**: these questions exposed the bug.

| system | EM 16 → 17 | F1 16 → 17 | F1, 13 table questions | F1, 29 others | all evidence in context |
|---|---|---|---|---|---|
| closed-book | 0.12 → 0.12 | 0.126 → 0.138 | 0.253 → 0.291 | 0.069 → 0.069 | – |
| hybrid | 0.74 → 0.79 | 0.801 → 0.840 | 0.654 → 0.778 | 0.867 → 0.868 | 0.69 → 0.69 |
| control (model picks) | 0.86 → 0.88 | 0.867 → 0.902 | 0.569 → 0.762 | 1.000 → 0.966 | 0.62 → 0.64 |
| splitting + pick | 0.81 → **0.95** | 0.831 → **0.952** | 0.608 → 0.846 | 0.931 → 1.000 | 0.64 → 0.69 |

All three retrieval systems again declined all 8 unanswerable questions.

F1 change from run 16: hybrid +0.039 [−0.072, +0.161], control +0.036 [−0.060, +0.143], splitting +0.121 [0.000, +0.252].
Within run 17: splitting vs hybrid +0.112 [+0.009, +0.223] (p 0.017), vs control +0.050 [0.000, +0.114] (p 0.043; not
corrected for several comparisons).

**Findings**
1. The fix works: of the five questions where splitting failed on unlabelled rows (p12, p17, p19, p28, p39), four are now
   right. p12 still fails: its row is not among the passages picked.
2. One question got worse for splitting: p08. A table row that is now readable gives a plausible but wrong answer, and the passage
   with the right one was no longer picked.
3. Splitting is ahead of the single pick by 3 of 42 exact answers. Two of splitting's gains (p10, p41) have nothing to do
   with tables, and the control lost p41 in the same way, so part of the change is run-to-run variation of the model.

**Limits:** as in run 16, plus: one run per system, and the questions are no longer unseen.
**Cost:** ₹4.70 of a ₹10 cap.

## Run 18 — does a richer graph help? LLM fact extraction on the own documents (2026-12-19)

Same 33 documents and 50 questions. The model (`gpt-6-luna`, extractor `llm@2`, quote-verified) read the 338 prose passages;
table rows were skipped because they already give exact claims. Two runs, identical except for extraction:

| graph | facts | claims | entities | contradictions | edges |
|---|---|---|---|---|---|
| offline extractors only | 7 | 1,435 | 3,136 | 403 | 17,406 |
| plus LLM extraction | **1,962** | 3,678 | 5,807 | 468 | 26,906 |

Exact answers of 42 (F1 change, paired bootstrap 95% CI):

| system | uses the graph to rank | before | after | F1 change |
|---|---|---|---|---|
| hybrid, one-call pick, splitting without graph | no | 34 / 37 / 40 | 34 / 37 / 40 | none (same passages) |
| default AER (E7) | yes | 33 | 35 | +0.044 [−0.048, +0.149] |
| splitting with graph (E9) | yes | 38 | 36 | −0.046 [−0.119, +0.010] |

**Findings**
1. **A graph with 280 times more facts did not measurably improve answers.** The two systems that rank with the graph moved
   in opposite directions, both within noise; all evidence was in context for 32 vs 31 (E7) and 33 vs 33 (E9) questions.
2. The best system is still splitting with the graph off (40 of 42), which the richer graph cannot affect.
3. One unanswerable question was answered by E7 in each run (a different one each time); all other systems declined all 8.

**What this does not show:** these documents are small and hybrid search already finds most evidence; a graph may matter more
for large corpora, for questions about connections between named things, or when facts are shown to the answer model
(only passages are shown here). Not tested on public benchmarks, where extraction for 6,119 passages would cost about ₹300.
**Cost:** extraction ₹16.49 (₹0.049 per passage, more than the ₹0.036 estimated from the 2Wiki pilot, because these passages
are longer); answers ₹4.88; total ₹21.37 of an approved ₹27.
