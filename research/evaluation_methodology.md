# EAGLE Evaluation Methodology

**Hypothesis under test.** Query-aware, evidence-constrained adaptive graph retrieval (EAGLE) improves **multi-hop evidence recall** and reduces **irrelevant context**, compared with conventional graph traversal, at acceptable **latency and cost**.

**Verification legend.**
- **[V]** VERIFIED: checked against the primary source (dataset card, paper, repo code, or the data file itself) during this research session (2026-12-11).
- **[V-derived]** Computed from verified figures.
- **[U]** UNVERIFIED: from memory, or the source was ambiguous. Check before you cite it.

---

## 1. Datasets

### 1.1 Summary table

| Dataset | Size (verified) | License | Download | Gold evidence format | Use for EAGLE |
|---|---|---|---|---|---|
| **HotpotQA** (Yang et al. 2018) | HF `hotpotqa/hotpot_qa`. Configs `distractor` (train 90,447 / validation 7,405) and `fullwiki` (train 90,447 / validation 7,405 / test 7,405) [V] | CC BY-SA 4.0 [V] | HF `hotpotqa/hotpot_qa` [V] | `supporting_facts` = sentence-level (title, sent_id) pairs. The HF version stores two parallel lists `{title:[...], sent_id:[...]}`; the original JSON stores a list of `[title, sent_id]` [V]. `context` = 10 paragraphs (2 gold + 8 distractors) in `distractor` [V: MuSiQue paper says HotpotQA/2Wiki use 10] | Sentence-level supporting-fact F1, passage recall, bridge vs comparison breakdown (`type` field) |
| **2WikiMultiHopQA** (Ho et al. 2020) | train 167,454 (train-medium 154,878 + train-hard 12,576), dev 12,576, test 12,576; total 192,606 [V, paper Table 1] | Repo is Apache-2.0 [V]. A separate data license was not found [U] | Dropbox `data.zip` linked from `github.com/Alab-NII/2wikimultihop` [V] | `supporting_facts` [title, sent_id] **plus** `evidences` = list of `[subject, relation, object]` triples giving the reasoning path. Test split has neither field [V] | **Best fit for path/bridge recall**: the triples act as a gold reasoning path. Types: comparison, inference, compositional, bridge-comparison [V] |
| **MuSiQue** (Trivedi et al. 2022) | MuSiQue-Ans: train 19,938 / dev 2,417 / test 2,459 = 24,814 (2-, 3- and 4-hop) [V, paper Table 2]. MuSiQue-Full pairs each answerable instance with an unanswerable contrast instance, roughly doubling the counts. HF mirror `bdsaglam/musique`: `default` train 39.9k / validation 4.83k, `answerable` 22.4k rows [V viewer; counts rounded] | CC BY 4.0 [V] | `github.com/StonyBrookNLP/musique` (`download_data.sh` / Google Drive) [V]. Unofficial HF mirror `bdsaglam/musique` [V, no license on card] | 20 paragraphs per question, each with `is_supporting`. `question_decomposition[*].paragraph_support_idx` maps each hop to its paragraph. `answerable` bool [V] | **Abstention** (Full). Per-hop recall via the decomposition. Hardest multi-hop set. Avoid the single-hop IDs listed in `dev_test_singlehop_questions_v1.0.json` (leakage) [V] |
| **LongMemEval** (Wu et al., arXiv 2410.10813) | 500 questions per file. Variants `longmemeval_s` (~115k tokens, ~40 sessions), `longmemeval_m` (~500 sessions), `longmemeval_oracle` [V]. 30 abstention questions (`question_id` ends in `_abs`) [V] | MIT (HF card and repo) [V] | HF `xiaowu0162/longmemeval-cleaned`, which replaces the original with noisy sessions removed. The M file is ~2.74 GB [V] | `answer_session_ids` (session-level) and `has_answer` on turns (turn-level) [V] | Conversational or temporal memory. Has abstention and knowledge-update cases. Secondary benchmark. Its QA is GPT-4o-judged [V] |
| **GraphRAG-Bench (A)** "When to use Graphs in RAG" (Xiang et al., arXiv **2506.05690**, ICLR 2026) | HF `GraphRAG-Bench/GraphRAG-Bench`: `novel` ~2.01k and `medical` ~2.06k questions, 4,072 total [V viewer] | MIT badge in repo/card [V]. Card license metadata not shown [U] | HF `GraphRAG-Bench/GraphRAG-Bench`: `Datasets/Corpus/{novel,medical}.json`, `Datasets/Questions/*_questions.json`. GitHub `GraphRAG-Bench/GraphRAG-Benchmark` [V] | Each question has `evidence` (list of free-text evidence sentences, **not** IDs), `evidence_triple` (list of "(s, r, o)" strings), `question_type` (Fact Retrieval / Complex Reasoning / Contextual Summarization / Creative Generation), and `source` [V, inspected file] | Head-to-head comparison with GraphRAG, LightRAG and HippoRAG 2 (the repo ships runners for these). Its retrieval metrics (`context_recall`, `context_relevance`) are **LLM-judged** [V, code] |
| **GraphRAG-Bench (B)** "Challenging Domain-Specific Reasoning" (Xiao et al., arXiv **2506.02404**) | 1,018 questions, 5 types (fill-in-blank, multiple-choice, multi-select, true/false, open-ended), 16 disciplines, ~7M-word corpus from 20 CS textbooks [V abstract] | **Academic research only, non-commercial; no redistribution or modification** [V HF card excerpt] | GitHub `jeremycp3/GraphRAG-Bench`. HF `jeremycp3/GraphRAG-Bench` redirects to `Awesome-GraphRAG/GraphRAG-Bench` [V] | Free-text `Rationale` plus `Answer`. **No passage-level gold evidence pointers** [V repo page] | Reasoning-quality evaluation only. Not suited to evidence recall. Check the license before using it |

**Name collision.** Two different benchmarks are called "GraphRAG-Bench". Always cite them by arXiv ID: 2506.05690 (Xiang et al., novel/medical) or 2506.02404 (Xiao et al., CS textbooks).

### 1.2 How the reference systems used these datasets

| System | Datasets and sample sizes | Corpus construction | Metrics |
|---|---|---|---|
| **HippoRAG** (arXiv 2405.14831, NeurIPS'24) | MuSiQue (answerable), 2Wiki, HotpotQA. **1,000 questions from each validation set** [V] | Following IRCoT: all candidate passages (supporting + distractor) of the 1,000 questions are pooled into one corpus per dataset. Passages: MuSiQue 11,656; 2Wiki 6,119; HotpotQA 9,221 [V, Table 1] | R@2, R@5, AR@2/AR@5 (all-recall: % of queries with *all* gold passages retrieved), and QA EM/F1 [V] |
| **HippoRAG 2** (arXiv 2502.14802, ICML'25) | NQ 1,000; PopQA 1,000; MuSiQue 1,000; 2Wiki 1,000; HotpotQA 1,000; LV-Eval 124; NarrativeQA 293 [V, Table 1] | Same random sampling as HippoRAG. Passages: MuSiQue 11,656; 2Wiki 6,119; **HotpotQA 9,811** (differs from HippoRAG's 9,221); NQ 9,633; PopQA 8,676; LV-Eval 22,849; NarrativeQA 4,111 [V] | Passage recall@5 is the main metric, recall@2 is in the appendix. QA token-F1 (MuSiQue-style) and EM in the appendix. Models: Llama-3.3-70B-Instruct (OpenIE + reader) and NV-Embed-v2 retriever [V] |
| **HippoRAG 2 processed data** | HF `osunlp/HippoRAG_2` files: `musique.json`/`musique_corpus.json`, `2wikimultihopqa.json`/`_corpus.json`, `hotpotqa.json`/`_corpus.json`, `nq_rear*`, `popqa*`, `lveval*`, `narrativeqa_dev_10_doc*`, `case_study_university*`, `sample*` [V, HF API]. Corpus entries are `{title, text}`. Query files keep the native gold format (MuSiQue `paragraphs[].is_supporting`; 2Wiki/HotpotQA `supporting_facts` + `context`) [V, inspected] | n/a | No license field on the HF card [V]. Code repo is MIT [V] |
| **LightRAG** (arXiv 2410.05779) | UltraDomain (Qian et al. 2024): Agriculture (12 docs, 2,017,886 tokens), CS (10; 2,306,535), Legal (94; 5,081,069), Mix (61; 619,009). 125 generated questions per dataset [V] | Whole documents | **Only LLM-judged pairwise win rates** (GPT-4o-mini) on comprehensiveness, diversity, empowerment and overall. No recall or EM [V] |
| **GraphRAG** (Edge et al., arXiv 2404.16130) | Podcast transcripts (1,669 chunks of 600 tokens, ~1M tokens) and news (3,197 chunks, ~1.7M tokens). 125 global sensemaking questions each [V] | 600-token chunks with 100-token overlap [V] | LLM-judge head-to-head (comprehensiveness, diversity, empowerment, with directness as a control), 5 replicates. Claim-based validation (Claimify, 47,075 claims). Reports p-values [V]. Exact test in Appendix G [U] |

**Implication.** LightRAG and GraphRAG report no deterministic evidence metrics. Compare EAGLE with them on recall-based benchmarks: the HippoRAG-style pooled corpora, and GraphRAG-Bench (A), whose repo ships LightRAG, fast-graphrag and HippoRAG 2 runners [V file list].

### 1.3 What can be reproduced cheaply

1. **Cheapest and strongest: the HippoRAG 2 pooled corpora from HF `osunlp/HippoRAG_2`** (MuSiQue, 2Wiki, HotpotQA; 1,000 queries each; ~6k–12k passages). No corpus construction is needed, and the numbers are directly comparable with published HippoRAG/HippoRAG 2 R@2/R@5. Gold passages are derived by HippoRAG's own `get_gold_docs()` [V, `main.py`]: the gold doc is `title + "\n" + text` for supporting titles/paragraphs.
2. Graph construction (OpenIE over ~6k–12k passages) is the dominant one-time cost. Cache it once per dataset and reuse it across E1–E7.
3. **MuSiQue-Full dev** (answerable + unanswerable pairs) for abstention: use the native 20-paragraph contexts per question (the "distractor" setting). No global corpus is needed.
4. GraphRAG-Bench (A) is moderately cheap, but its metrics need an LLM judge. Budget for judge calls.
5. LongMemEval_s: 500 questions, but ~115k tokens of history *per question*, so indexing cost scales per question. Run it later.

---

## 2. Metric definitions

Notation for query *q*: ranked list $R_q = (r_1,\dots,r_n)$, gold evidence set $G_q$, binary relevance $\mathrm{rel}(r_i)\in\{0,1\}$, query set $Q$. Corpus-level scores are macro-averages over $Q$ unless stated otherwise.

### 2.1 Ranked retrieval (deterministic)

- **Recall@K**: $\mathrm{R@K}(q) = \dfrac{|\{r_1..r_K\} \cap G_q|}{|G_q|}$. This is exactly HippoRAG's implementation: set intersection of the top-k with the gold docs, divided by $|set(G_q)|$, averaged over queries; queries with empty gold score 0 [V, `retrieval_eval.py`]. **Exclude queries with empty $G_q$** (for example, unanswerable ones) from the average instead of scoring them 0, and report the convention.
- **All-Recall@K (AR@K)**: $\mathbb{1}[G_q \subseteq \{r_1..r_K\}]$. Use it for "complete evidence chains" [V, HippoRAG].
- **Precision@K**: $\mathrm{P@K}(q) = \dfrac{|\{r_1..r_K\} \cap G_q|}{K}$.
- **MRR**: $\dfrac{1}{|Q|}\sum_q \dfrac{1}{\mathrm{rank}_q}$, where $\mathrm{rank}_q$ is the position of the first relevant item (term = 0 if none is retrieved).
- **nDCG@K** (Järvelin & Kekäläinen 2002) [U citation details]: $\mathrm{DCG@K} = \sum_{i=1}^{K} \dfrac{2^{g_i}-1}{\log_2(i+1)}$ (with binary gains, $g_i=\mathrm{rel}(r_i)$). $\mathrm{nDCG@K} = \mathrm{DCG@K}/\mathrm{IDCG@K}$, where IDCG is the DCG of the ideal ordering of $G_q$ truncated at K.
- **Average Precision / Ragas-style Context Precision@K**: $\dfrac{\sum_{k=1}^{K} \mathrm{P@k}\cdot v_k}{\#\text{relevant in top-}K}$ [V, Ragas docs]. Ragas' `IDBasedContextPrecision` = (retrieved IDs ∈ reference)/(total retrieved IDs), which is P@K over the whole list [V].

### 2.2 Context-budget metrics (central to "reduces irrelevant context")

EAGLE returns variable-size evidence sets, so also measure the **final context** $C_q$ sent to the generator:

- **Evidence Recall** $= |C_q \cap G_q| / |G_q|$; **Evidence Precision** $= |C_q \cap G_q|/|C_q|$; **Evidence F1** is their harmonic mean.
- **Irrelevant-context ratio** $= 1 - \text{token-weighted precision} = \dfrac{\sum_{c\in C_q\setminus G_q}\mathrm{tok}(c)}{\sum_{c\in C_q}\mathrm{tok}(c)}$.
- **Recall@T tokens**: evidence recall when $C_q$ is truncated to a token budget T (for example 1k, 2k, 4k). This is the **primary matched-budget metric** (see §4.2).

### 2.3 Supporting-fact metrics (HotpotQA official script) [V, `hotpot_evaluate_v1.py`]

Treat the predicted and gold supporting facts as sets of (title, sent_id) tuples. TP, FP and FN are set counts.
- $P_{sp}=\frac{TP}{TP+FP}$, $R_{sp}=\frac{TP}{TP+FN}$, $F1_{sp}=\frac{2P_{sp}R_{sp}}{P_{sp}+R_{sp}}$, $EM_{sp}=\mathbb{1}[FP=FN=0]$.
- **Joint**: $P_{joint}=P_{ans}\cdot P_{sp}$, $R_{joint}=R_{ans}\cdot R_{sp}$, $F1_{joint}=\frac{2P_{joint}R_{joint}}{P_{joint}+R_{joint}}$, $EM_{joint}=EM_{ans}\cdot EM_{sp}$.
- MuSiQue's `support_f1` is the paragraph-level analogue over `is_supporting` paragraph indices [V metric names; exact code not re-read, U].

### 2.4 Answer metrics (SQuAD/HotpotQA convention) [V]

- `normalize`: lowercase, strip punctuation, remove articles (a/an/the), collapse whitespace.
- **EM** $=\mathbb{1}[\mathrm{norm}(\hat a)=\mathrm{norm}(a)]$, taking the max over gold aliases.
- **Token F1**: overlap = multiset intersection of tokens. $P=\frac{|overlap|}{|\hat a|}$, $R=\frac{|overlap|}{|a|}$, $F1=\frac{2PR}{P+R}$. In HotpotQA, if either string is yes/no/noanswer and they differ, the score is 0. Take the max over aliases.

### 2.5 Citation metrics (ALCE, Gao et al. 2023, arXiv 2305.14627) [V]

The output is split into statements $s_i$, each with citations $C_i$. The NLI judge $\phi$ (premise, hypothesis) → {0,1} is TRUE (T5-11B) in ALCE.
- **Citation recall** (per statement) $= \mathbb{1}[|C_i|>0 \wedge \phi(\mathrm{concat}(C_i), s_i)=1]$, averaged over statements.
- **Citation precision** (per citation $c_{i,j}$) $=1$ iff statement $i$ has recall 1 **and** $c_{i,j}$ is not *irrelevant*. A citation is irrelevant iff $\phi(c_{i,j},s_i)=0$ **and** $\phi(C_i\setminus\{c_{i,j}\}, s_i)=1$. Averaged over citations.
- This is model-judged (an NLI model) but deterministic given a fixed model. Prefer a fixed open NLI model over a chat LLM for reproducibility.

### 2.6 Abstention metrics

Gold label $u_q\in\{\text{answerable},\text{unanswerable}\}$; the system abstains when $\hat u_q = $ unanswerable.
- **Abstention precision** $=\frac{|\text{abstained} \wedge \text{unanswerable}|}{|\text{abstained}|}$, **Abstention recall** $=\frac{|\text{abstained} \wedge \text{unanswerable}|}{|\text{unanswerable}|}$, **Abstention F1**.
- **Over-abstention rate** = fraction of answerable questions abstained on.
- **Coverage** = fraction answered. **Selective accuracy** = accuracy on answered questions. **Risk–coverage AUC**: sweep the abstention threshold and plot error rate against coverage.
- **MuSiQue-Full grouped metrics** [V, paper §S8]: for each (answerable, unanswerable) pair, **An+Sf** = 0 if sufficiency is mispredicted on *either* instance, else answer F1 on the answerable one. **Sp+Sf** is the same with support F1. Scores are averaged over pairs. The official script names them `group_answer_sufficiency_f1` and `group_support_sufficiency_f1` [V].
- **LongMemEval**: the 30 `_abs` questions are scored for correct refusal by the GPT-4o judge [V that they exist and are excluded from retrieval eval; judge prompt not inspected, U].

### 2.7 Path / bridge metrics (proposed for EAGLE; standard names but no single canonical source)

- **Hop recall** (MuSiQue): for hop $h$ with gold paragraph $p_h$ (`question_decomposition[h].paragraph_support_idx`), $\mathrm{HopR}_h=\mathbb{1}[p_h\in C_q]$. Report it per hop index. Later hops test traversal.
- **Bridge recall** (HotpotQA bridge, 2Wiki compositional/inference): recall of the gold passage that is **not** lexically reachable from the question. Operationally, it is the gold passage with the lower BM25 score against the question, or, in 2Wiki, the passage containing the *object* of the first evidence triple. Report R@K restricted to bridge passages.
- **Path recall / Chain completeness** = AR@K over the ordered gold chain (all hops present).
- **Triple (evidence) recall** (2Wiki): $\frac{|\{t\in E_q : t \text{ supported by } C_q\}|}{|E_q|}$, where $E_q$ = `evidences` triples. Use string match of subject and object within one retrieved passage (deterministic), or an NLI judge (model-judged).
- **Path precision**: fraction of graph edges or nodes traversed by EAGLE that lie on some gold path (a diagnostic for "conventional traversal wanders").

### 2.8 Efficiency

Latency p50/p95/p99 (wall-clock, per stage: query analysis, seed retrieval, traversal, verification, generation); **LLM calls per query**; input/output **tokens per query**; $ cost per 1k queries at published API prices (record the date); index build time, cost and size; peak memory.

### 2.9 Deterministic vs model-judged

| Deterministic | NLI / small-model judged | LLM-judged |
|---|---|---|
| R@K, AR@K, P@K, MRR, nDCG, Evidence P/R/F1, Recall@T, sp-F1, EM, token-F1, An+Sf/Sp+Sf, hop/path recall (ID-based), Ragas `IDBasedContextRecall` / `IDBasedContextPrecision` / `NonLLMContextRecall`, latency, tokens | ALCE citation P/R (TRUE T5-11B), Ragas `FaithfulnesswithHHEM` (HHEM verification, but claim extraction stays LLM-based) | Ragas `LLMContextRecall`, `ContextPrecision` (LLM variants), `Faithfulness`; DeepEval Contextual Precision/Recall/Relevancy, Faithfulness, Answer Relevancy, G-Eval; GraphRAG-Bench (A) context_recall/relevance, accuracy, coverage; LongMemEval QA; LightRAG/GraphRAG win rates |

**Rule:** primary claims about the hypothesis use only **deterministic, ID-based** metrics. LLM-judged metrics are secondary. Fix the judge model and version, temperature 0, and the prompt hash, and validate the judge against ≥100 human labels (report agreement).

---

## 3. Tooling

### Ragas (`github.com/explodinggradients/ragas`, Apache-2.0 [V])
- `LLMContextRecall` = (#reference claims attributable to the retrieved context) / (#reference claims). **LLM** [V].
- `NonLLMContextRecall` = |relevant retrieved contexts| / |reference contexts|, using string similarity. **No LLM** [V].
- `IDBasedContextRecall` = |reference IDs ∩ retrieved IDs| / |reference IDs|. `IDBasedContextPrecision` = |retrieved IDs ∈ reference| / |retrieved IDs|. **No LLM**. Use these [V].
- `ContextPrecision@K` = Σ(P@k·v_k)/#relevant in top-K. v_k is judged by an LLM (with or without a reference), or by string similarity in `NonLLMContextPrecisionWithReference` [V].
- `Faithfulness` = supported claims / total claims in the response. An LLM extracts and verifies the claims. In the `FaithfulnesswithHHEM` variant, Vectara HHEM-2.1-Open does the verification [V].
- The legacy `SingleTurnSample` API is deprecated in 0.4 and will be removed in 1.0. Pin the version [V].

### DeepEval (`github.com/confident-ai/deepeval`, Apache-2.0 [V])
- Contextual Precision = $\frac{1}{\#rel}\sum_k \frac{\#rel\ up\ to\ k}{k}\, r_k$, with $r_k$ **LLM-judged** against `input` and `expected_output` [V].
- Contextual Recall = attributable statements of `expected_output` / total statements. **LLM-judged** by default [V].
- Also Contextual Relevancy, Faithfulness, Answer Relevancy, G-Eval and DAG (all LLM-based). Pytest integration (`deepeval test run`, `assert_test`) [V].
- Role: CI regression gates. Not used for primary scientific claims.

### Langfuse (`github.com/langfuse/langfuse`)
- License: MIT except the `ee` folders. Some add-ons need a license key: Organization Creators, Instance Management API, UI Customization [V].
- **Self-hostable**: Docker Compose (single VM), Kubernetes Helm (the recommended production setup), Terraform for AWS/Azure/GCP [V].
- Infrastructure: PostgreSQL, ClickHouse (traces/observations/scores), Redis/Valkey, S3/blob storage, plus Web and Worker containers [V, docs currently describe v4].
- OpenTelemetry-native (OTLP endpoint). Has Datasets and Experiments, LLM-as-judge and code evaluators, and manual annotation [V].
- Role: per-stage spans (seed, expand, PPR, verify, generate), with token and cost capture, experiment run comparison, and a human annotation queue for the custom benchmark.

### Other
- **ir_measures / pytrec_eval / ranx**: standard TREC-style computation of R@K, nDCG and MRR, with significance tests built into ranx [U, not re-verified this session]. Prefer them over hand-written code, and cross-check one run against the HippoRAG `RetrievalRecall` implementation.
- Official scripts: `hotpot_evaluate_v1.py` [V], MuSiQue `evaluate_v1.0.py` [V], LongMemEval `evaluate_qa.py` / `print_retrieval_metrics.py` [V], GraphRAG-Bench (A) `Evaluation/retrieval_eval.py` / `generation_eval.py` [V].

---

## 4. Experimental protocol

### 4.1 Ablation ladder (each step adds one component to the previous one)

| ID | System | Isolates | Key expected deltas |
|---|---|---|---|
| **E0** | Dense vector top-K (same embedding model throughout) | baseline | — |
| **E1** | E0 + KG built from OpenIE; plain BFS/k-hop expansion from seed entities | value of graph structure | R@5 ↑ on bridge questions; irrelevant-context ↑ (expected) |
| **E2** | E1 + Personalized PageRank from query-linked seeds (HippoRAG-style) | principled propagation vs BFS | AR@5 ↑; matches published HippoRAG numbers (**sanity check**) |
| **E3** | E2 + query-aware expansion (edge/relation scoring conditioned on the query; adaptive depth) | query-awareness | Evidence precision ↑ at equal recall; tokens ↓ |
| **E4** | E3 + multi-path (keep k diverse paths rather than a single score ranking) | path diversity | AR@K, hop-recall on 3–4 hop MuSiQue ↑ |
| **E5** | E4 + evidence completeness check (stop or continue when the chain is judged complete; abstain if it is not) | evidence constraint | Recall@T ↑; abstention F1 / An+Sf ↑ on MuSiQue-Full |
| **E6** | E5 + contradiction handling (detect conflicting evidence; keep both or resolve) | robustness | LongMemEval knowledge-update accuracy ↑; faithfulness ↑ |
| **E7** | Full EAGLE (all of the above plus any remaining tuning) | full system | Primary comparison against E2 ("conventional graph traversal") and E0 |

Also include **leave-one-out ablations** of E7 (E7−query-aware, E7−multi-path, E7−completeness, E7−contradiction), because the additive ladder confounds order effects. **External baselines**: HippoRAG 2 (official code), LightRAG and GraphRAG local search (via the GraphRAG-Bench (A) runners), and BM25.

**Primary hypothesis test:** E7 vs E2 (and E7 vs E1), on Recall@T and irrelevant-context ratio at matched token budget T, with latency and cost reported alongside.

### 4.2 Controlled variables (matched budgets)

- **Same** embedding model, chunking, OpenIE/KG, reader LLM, prompts, and temperature 0 across E0–E7. Build the KG **once** per dataset and share it.
- **Matched context budget**: every system fills the same token budget T ∈ {512, 1k, 2k, 4k} (count with one tokenizer). Rank-based metrics also at fixed K ∈ {2, 5, 10}. A system that returns fewer tokens is **not padded**; report its actual tokens. Plot recall vs tokens (Pareto curve) as the main figure.
- Report the **number of LLM calls** separately, since E3–E6 may add LLM calls in the retrieval loop. Report "accuracy per $" and latency p95.

### 4.3 Splits and avoiding test-set tuning

- **Dev/tune**: a disjoint 200–300 question sample from each dataset's *train* split (MuSiQue and 2Wiki have plenty). For HotpotQA, draw it from validation questions outside the 1,000-query HippoRAG sample.
- **Test**: the fixed 1,000-query HippoRAG 2 samples (MuSiQue, 2Wiki, HotpotQA) and MuSiQue-Full dev pairs. Freeze all hyperparameters (PPR damping, depth caps, thresholds) before the **single** test run. Log the config hash in Langfuse.
- Pre-register the primary metric (Recall@2k-tokens), primary comparison (E7 vs E2), and α before running the test.

### 4.4 Significance testing

- All comparisons are **paired per query** (same queries, same corpus).
- **Paired randomization (permutation) test**: under the null, swap system labels per query with p=0.5. Use 10,000 permutations; two-sided p = fraction of permuted |mean diff| ≥ observed. Smucker, Allan & Carterette (CIKM 2007) found that randomization, bootstrap and t-tests largely agree for IR and that Wilcoxon and sign tests are weaker [V].
- **Paired bootstrap** (Koehn 2004 [U citation]) for **95% CIs** of the mean difference: resample queries with replacement, B = 10,000, percentile CI.
- **Multiple comparisons**: the ladder has 7 adjacent comparisons plus leave-one-out tests. Apply Holm–Bonferroni across the pre-registered family.
- Report **effect sizes** (mean Δ with CI), not only p-values. With n=1,000, tiny deltas will be "significant", so pre-declare a minimum meaningful Δ (for example ≥2 points R@5).

### 4.5 Seeds and nondeterminism

- Retrieval with fixed indexes is deterministic, so one run is enough. Verify this by running twice and diffing the rankings.
- Stochastic components (LLM OpenIE, LLM query analysis, LLM judges, ANN index builds) need **3 seeds** (or 3 repeated runs at T=0, given API nondeterminism). Report mean ± std across seeds, and run significance tests per seed or on the seed-averaged per-query scores.
- Cache every LLM call (prompt hash → response) so reruns are cheap and exact.

### 4.6 Cost and latency measurement

- Warm-cache and cold-cache runs, single-query (no batching) latency on fixed hardware (record CPU/GPU, RAM), and a separate throughput run.
- Per-stage timers as OpenTelemetry spans to Langfuse. Report p50/p95.
- Token counts come from the provider's usage fields, not estimates. Cost = tokens × the provider price list on a stated date.
- Report index build cost (OpenIE tokens, time) separately from per-query cost. Amortize it over the expected query volume in a sensitivity table.

### 4.7 Reporting checklist

Per dataset × system: R@2, R@5, AR@5, nDCG@10, MRR, Recall@T for each T, evidence precision, irrelevant-context ratio, sp-F1 (HotpotQA), triple recall (2Wiki), hop recall (MuSiQue), EM/F1, An+Sf/Sp+Sf, abstention F1, ALCE citation P/R, latency p50/p95, tokens/query, LLM calls/query, $/1k queries. Break results down by question type (bridge/comparison; 2/3/4-hop). Release per-query outputs.

---

## 5. Custom heterogeneous benchmark (PDF + Excel + Markdown + code)

### 5.1 Design principles

1. **Stable evidence IDs anchored to source spans**, not to chunks. Chunking differs per system, so map retrieved chunks to gold spans by **overlap** (a chunk counts as hitting a span if it covers ≥50% of the span's characters, or the span covers ≥50% of the chunk). Report the matching rule.
2. Locators are modality-specific: PDF (page + bbox + char offsets in the extracted text), Excel (sheet + A1 range), Markdown (heading path + line range), code (repo path + commit SHA + line range + symbol).
3. Gold evidence is a **set of minimal sufficient sets** (alternative chains are allowed), with per-hop ordering for path metrics.
4. Include **unanswerable** (~15–20%), **contradictory** (stale vs current documents; for E6), and **distractor-heavy** questions.
5. **Two annotators per item plus an adjudicator.** Report Cohen's κ on answerability and span-level F1 agreement on evidence. Annotation tool: the Langfuse annotation queue or Label Studio [U on Label Studio features].
6. Freeze versions: content hash per document; the benchmark is versioned (semver).
7. Split dev/test by **document cluster**, not by question, to avoid leakage.

### 5.2 Annotation schema (JSON example)

```json
{
  "schema_version": "1.0.0",
  "qid": "eagle-q-000137",
  "question": "Which config flag introduced in the v2.3 design doc controls the retry limit, and what value does the Q3 capacity sheet assume for it?",
  "question_type": "bridge",
  "hops": 2,
  "modalities": ["markdown", "code", "excel"],
  "answerable": true,
  "answer": {
    "text": "MAX_RETRIES; assumed value 5",
    "aliases": ["max_retries = 5"],
    "answer_type": "span+value"
  },
  "documents": [
    {"doc_id": "D-design-v2.3", "type": "markdown", "path": "docs/design/v2.3.md", "sha256": "…"},
    {"doc_id": "D-retry-py",   "type": "code",     "path": "src/net/retry.py", "repo_commit": "a1b2c3d", "sha256": "…"},
    {"doc_id": "D-capacity-q3","type": "excel",    "path": "plans/capacity_Q3.xlsx", "sha256": "…"}
  ],
  "evidence": [
    {
      "eid": "E1", "doc_id": "D-design-v2.3", "hop": 1, "role": "bridge",
      "locator": {"heading_path": ["Reliability", "Retries"], "line_start": 42, "line_end": 47,
                  "char_start": 1830, "char_end": 2104},
      "quote": "Retries are governed by the new MAX_RETRIES flag …",
      "supports": "flag name"
    },
    {
      "eid": "E2", "doc_id": "D-retry-py", "hop": 1, "role": "corroborating",
      "locator": {"line_start": 12, "line_end": 14, "symbol": "MAX_RETRIES"},
      "quote": "MAX_RETRIES = int(os.getenv(\"MAX_RETRIES\", 3))",
      "supports": "flag definition; default 3"
    },
    {
      "eid": "E3", "doc_id": "D-capacity-q3", "hop": 2, "role": "answer",
      "locator": {"sheet": "Assumptions", "range": "B7:C7"},
      "quote": "MAX_RETRIES | 5",
      "supports": "assumed value"
    }
  ],
  "sufficient_sets": [["E1", "E3"], ["E2", "E3"]],
  "gold_path": [
    {"from": "question:retry limit", "relation": "controlled_by", "to": "MAX_RETRIES", "eid": "E1"},
    {"from": "MAX_RETRIES", "relation": "assumed_value_in_Q3", "to": "5", "eid": "E3"}
  ],
  "contradictions": [
    {"eids": ["E2", "E3"], "kind": "value_mismatch",
     "note": "code default 3 vs planning assumption 5; question asks for the sheet's assumption",
     "resolution": "prefer E3 per question scope"}
  ],
  "distractors": [
    {"doc_id": "D-design-v2.2", "reason": "older doc mentions RETRY_COUNT (deprecated)"}
  ],
  "annotation": {
    "annotators": ["ann_A", "ann_B"],
    "adjudicator": "adj_1",
    "agreement": {"answerable": true, "evidence_span_f1": 0.86},
    "status": "adjudicated",
    "created": "2026-12-11",
    "notes": ""
  },
  "split": "test",
  "doc_cluster": "net-reliability"
}
```

Unanswerable items set `"answerable": false`, `"answer": null`, `"sufficient_sets": []`. They add `"missing_evidence": "<what would be needed>"` and **may still list `partial evidence`** so that partial-recall behaviour can be analysed.

### 5.3 Metrics on the custom benchmark

Evidence recall/precision is computed against the **best-matching sufficient set**: $\max_{S\in\mathcal S_q} |C_q\cap S|/|S|$. AR@K is 1 if any sufficient set is fully covered. Hop recall uses `hop`, path recall uses `gold_path`, and contradiction detection P/R uses `contradictions`. All other metrics are as in §2.

### 5.4 Size guidance

Start with 150–300 adjudicated questions (enough for paired tests to detect ~5-point recall differences; check by bootstrap power on pilot data [U, rule of thumb]). Stratify by modality combination and hop count.

---

## 6. Recommended first run (cheap)

1. **Data**: `osunlp/HippoRAG_2` → `2wikimultihopqa.json` + `_corpus.json` (1,000 q / 6,119 passages, the smallest corpus), then `musique.json` (1,000 q / 11,656 passages).
2. **Pilot**: a 200-query dev slice (not from the test 1,000; see §4.3) to tune E3–E5. Then the frozen test run on the 1,000.
3. **Metrics**: R@2, R@5, AR@5 (comparable with HippoRAG/HippoRAG 2), Recall@{1k, 2k} tokens, irrelevant-context ratio, 2Wiki triple recall, latency p95, tokens/query. EM/F1 only once retrieval is stable.
4. **Sanity gate**: E2 must land in the neighbourhood of published HippoRAG R@5 before E3–E7 results are trusted. Embedding/LLM differences will shift absolute numbers.
5. **Then**: MuSiQue-Full dev pairs for E5 abstention (An+Sf, abstention F1), and GraphRAG-Bench (A) for comparison with LightRAG/GraphRAG.

---

## 7. Unverified items (check before publication)

- 2Wiki *data* license beyond the repo's Apache-2.0. HotpotQA distractor test availability (HF shows no distractor test split).
- MuSiQue-Full exact split sizes (only roughly double is verified; the HF mirror shows 39.9k / 4.83k rounded). MuSiQue `support_f1` exact code.
- GraphRAG-Bench (A) per-type question counts and dataset license beyond the MIT badge. GraphRAG-Bench (B) exact file field names (repo tree comments for OE/TF conflict).
- Whether the LongMemEval paper reports Recall@k/NDCG@k by name. LongMemEval judge prompt details.
- GraphRAG paper's exact significance test (Appendix G not read).
- Citation details for Järvelin & Kekäläinen 2002 and Koehn 2004. ranx/ir_measures/Label Studio feature claims.
- Annotation size and power heuristic (§5.4).

---

## References

- Yang et al. 2018. HotpotQA. HF `hotpotqa/hotpot_qa`; eval script `github.com/hotpotqa/hotpot/blob/master/hotpot_evaluate_v1.py` [V]
- Ho et al. 2020. Constructing A Multi-hop QA Dataset for Comprehensive Evaluation of Reasoning Steps (2WikiMultiHopQA). arXiv 2011.01060; `github.com/Alab-NII/2wikimultihop` [V]
- Trivedi et al. 2022. MuSiQue: Multihop Questions via Single-hop Question Composition. TACL. arXiv 2108.00573; `github.com/StonyBrookNLP/musique` [V]
- Wu et al. 2024. LongMemEval. arXiv 2410.10813; `github.com/xiaowu0162/LongMemEval`; HF `xiaowu0162/longmemeval-cleaned` [V]
- Xiang et al. 2025. When to use Graphs in RAG (GraphRAG-Bench). arXiv 2506.05690 (ICLR 2026); `github.com/GraphRAG-Bench/GraphRAG-Benchmark`; HF `GraphRAG-Bench/GraphRAG-Bench` [V]
- Xiao et al. 2025. GraphRAG-Bench: Challenging Domain-Specific Reasoning for Evaluating Graph RAG. arXiv 2506.02404; `github.com/jeremycp3/GraphRAG-Bench`; HF `Awesome-GraphRAG/GraphRAG-Bench` [V]
- Gutiérrez et al. 2024. HippoRAG. arXiv 2405.14831 (NeurIPS 2024) [V]
- Gutiérrez et al. 2025. From RAG to Memory (HippoRAG 2). arXiv 2502.14802 (ICML 2025); `github.com/OSU-NLP-Group/HippoRAG` (MIT); HF `osunlp/HippoRAG_2` [V]
- Guo et al. 2024. LightRAG. arXiv 2410.05779 [V]
- Edge et al. 2024. From Local to Global: A Graph RAG Approach to Query-Focused Summarization. arXiv 2404.16130 [V]
- Gao et al. 2023. Enabling LLMs to Generate Text with Citations (ALCE). arXiv 2305.14627 [V]
- Ragas docs: `docs.ragas.io/en/stable/concepts/metrics/available_metrics/` (context_recall, context_precision, faithfulness) [V]
- DeepEval docs: `deepeval.com/docs/metrics-contextual-precision`, `…-contextual-recall` [V]
- Langfuse: `github.com/langfuse/langfuse`; `langfuse.com/self-hosting` [V]
- Smucker, Allan, Carterette 2007. A Comparison of Statistical Significance Tests for IR Evaluation. CIKM, pp. 623–632, DOI 10.1145/1321440.1321528 [V]
- Koehn 2004. Statistical Significance Tests for Machine Translation Evaluation. EMNLP [U]
- Järvelin & Kekäläinen 2002. Cumulated Gain-based Evaluation of IR Techniques. ACM TOIS [U]
- Trivedi et al. 2023. IRCoT (corpus-pooling protocol followed by HippoRAG) [U, arXiv ID not re-verified]
