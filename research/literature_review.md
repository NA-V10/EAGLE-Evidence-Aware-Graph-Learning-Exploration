# EAGLE: Literature Review (graph retrieval, PPR, SA, PCST, paths, adaptive retrieval, ER)

Each entry gives the problem, the method, the key result as reported by the authors, limitations, and relevance to EAGLE.

Tags:
- **[VERIFIED]**: I read the source during this session (2026-12-11): arXiv abstract metadata via export.arxiv.org, the arXiv HTML full text, GitHub source, or official docs.
- **[UNVERIFIED]**: not confirmed from the primary source.

All arXiv IDs below were confirmed by fetching the abs page and matching the title and first authors.

---

## A. Graph-based RAG with PPR

### A1. HippoRAG (Gutiérrez, Shu, Gu, Yasunaga, Su). NeurIPS 2024 (venue per repo README). arXiv 2405.14831 [VERIFIED]
- **Problem**: standard RAG cannot integrate knowledge across passages (multi-hop, "path-finding" questions).
- **Method**: offline, an LLM performs OpenIE to build a schemaless KG of noun-phrase nodes and relation edges. Synonym edges connect phrases with encoder cosine > τ = 0.8. A passage×node count matrix P links nodes back to passages. Online, the LLM extracts query NEs, each NE is linked to its most similar node, and seeds get equal mass × node specificity s_i = |P_i|⁻¹. PPR runs with damping 0.5, and passage score = PPR × P [VERIFIED, paper §2–3].
- **Key result (authors)**: up to 20% better than prior RAG on multi-hop QA. Single-step retrieval is comparable to or better than IRCoT while being 10–30× cheaper and 6–13× faster [VERIFIED, abstract]. Table 2 reports 2Wiki R@5 of 89.5 (Contriever) [VERIFIED, HTML; other table numbers were garbled].
- **Limitations (authors)**: most errors come from NER/OpenIE. There is a concept–context tradeoff (entity-centric retrieval loses context). Scalability is not yet proven [VERIFIED, §4, §7].
- **Relevance**: the origin of the "PPR over entity graph + specificity weighting" recipe that AER's expansion is built on.

### A2. HippoRAG 2: "From RAG to Memory: Non-Parametric Continual Learning for LLMs" (Gutiérrez, Shu, Qi, Zhou, Su). ICML 2025 (per README). arXiv 2502.14802 [VERIFIED]
- **Problem**: structure-augmented RAG (GraphRAG, LightRAG, RAPTOR, HippoRAG) falls *below* plain dense retrieval on simple factual QA.
- **Method**: adds passage nodes linked to their phrases by "context" edges (dense–sparse integration), links the query to *triples* rather than entities, and uses an LLM "recognition memory" filter over the top-5 triples. Phrase seeds come from the filtered triples. *All* passages are seeded with dense score × 0.05. PPR damping is 0.5 (igraph PRPACK) [VERIFIED, paper and code; see `algorithm_research.md` §1.2 for the function-level trace of `src/hipporag/HippoRAG.py`].
- **Key result (authors)**: 7% improvement on associative memory tasks over a state-of-the-art embedding model [VERIFIED, abstract]. Average R@5 of 78.2 vs 73.4 for NV-Embed-v2, and QA F1 of 59.8 vs 57.0 [VERIFIED via HTML, table extraction]. Ablation R@5: full 87.1; no filter 86.4; no passage nodes 81.0; NER-to-node 74.6; query-to-node 59.6 [VERIFIED, HTML Table 4].
- **Limitations**: depends on LLM OpenIE quality and cost at indexing time. Runs global PPR over the whole graph per query. The filter needs an LLM call per query (its benefit is small per the ablation). [Interpretation; not stated as limitations by the authors.]
- **Code / license**: https://github.com/OSU-NLP-Group/HippoRAG, MIT license (Copyright 2025 OSU NLP) [VERIFIED LICENSE file]. Key functions: `retrieve`, `get_fact_scores`, `rerank_facts`, `graph_search_with_fact_entities`, `get_top_k_weights`, `run_ppr`, `add_fact_edges`, `add_passage_edges`, `add_synonymy_edges`. Configs are in `src/hipporag/utils/config_utils.py` (`damping=0.5`, `passage_node_weight=0.05`, `linking_top_k=5`, `synonymy_edge_sim_threshold=0.8`, `synonymy_edge_topk=2047`, `retrieval_top_k=200`, `qa_top_k=5`). The LLM filter is `DSPyFilter` in `src/hipporag/rerank.py` [VERIFIED].
- **Relevance**: the strongest directly reusable design. EAGLE should replicate query-to-fact linking, passage seeding, and specificity weighting, but with local push PPR and storage-agnostic access.

### A3. GraphRAG: "From Local to Global: A Graph RAG Approach to Query-Focused Summarization" (Edge et al.). arXiv 2404.16130 [VERIFIED title/authors]
- Builds community summaries over an LLM-extracted entity graph for global sensemaking queries [UNVERIFIED detail; abstract not re-read]. Relevance: an alternative "global" mode. It does not target evidence-path retrieval.

### A4. LightRAG (Guo, Xia, Yu, et al.). arXiv 2410.05779 [VERIFIED title/authors]
- Dual-level (low/high-level keyword) graph retrieval [UNVERIFIED detail]. PathRAG builds directly on LightRAG's setup and datasets [VERIFIED via PathRAG].

---

## B. Spreading activation

### B1. Crestani, F. "Application of Spreading Activation Techniques in Information Retrieval." *Artificial Intelligence Review* 11(6):453–482, 1997. DOI 10.1023/A:1006569829653 [VERIFIED bibliographic data; full text not read]
- A survey of pure and constrained SA for associative IR over semantic networks. The constraints it is commonly cited for (distance, fan-out, path, activation threshold) are [UNVERIFIED in exact wording].
- **Relevance**: vocabulary and guard rails for AER's query-aware spreading activation.

### B2. Pavlović, Krész, Hajdu. "Leveraging Spreading Activation for Improved Document Retrieval in Knowledge-Graph-Based RAG Systems" (SA-RAG). arXiv 2512.15922 [VERIFIED]
- **Method**: heterogeneous graph of entities, descriptions, and documents. Seeds from description similarity start at activation 1. Edge weight = cos(query, edge), rescaled max(0, (w−c)/(1−c)). Breadth-first propagation, capped at 1, with firing threshold τ_a = 0.5. Documents of activated entities are filtered by similarity τ_d [VERIFIED, HTML].
- **Result (authors)**: competitive with state-of-the-art graph RAG without LLM-guided traversal [VERIFIED, abstract]. MuSiQue EM ≈ 0.23–0.26, 2Wiki EM ≈ 0.40–0.48 with small open LLMs [VERIFIED, HTML]. Some hyperparameter values in the HTML look garbled [UNVERIFIED].
- **Relevance**: shows the SA + query-gated edge weights pattern works without an LLM in the traversal loop.

### B3. Makarov & Glybovets. "Query-Aware Spreading Activation for Multi-Hop Retrieval over Knowledge Graphs." arXiv 2606.30133 [VERIFIED]
- **Method**: a per-step semantic gate σ(v) = max(cos(e_v, e_q), 0); decay α = 0.7; T = 3 steps; firing threshold τ = 0.01; propagation only from higher- to lower-activated nodes; top-30 entities and top-30 chains (1–4 edges) ranked by mean activation. Implemented as one Cypher query in Neo4j [VERIFIED, HTML].
- **Result (authors)**: MuSiQue EM 32.80 vs QAFD-RAG 33.50; +5.3 EM / +3.4 F1 over HippoRAG. HippoRAG and QAFD-RAG are better on 2Wiki [VERIFIED, abstract]. Accepted in *Cybernetics and Systems Analysis* per the listing [UNVERIFIED].
- **Limitations**: the gate can suppress bridge entities that are dissimilar to the question (inference). Single-database implementation.
- **Relevance**: a concrete, parameterized query-aware SA that AER can adopt almost verbatim.

### B4. KG-Infused RAG (Wu, Yan, Liu, et al.). arXiv 2506.09542 [VERIFIED abstract]
- Spreading activation over *external* large KGs (e.g. Wikidata) to retrieve facts, which then expand queries for corpus retrieval. Reported +3.9% to +17.8% over vanilla RAG on five QA benchmarks.
- **Relevance**: SA as a query-expansion signal, a possible use of AER's graph output to re-query BM25/dense.

### B5. QAFD-RAG: "Query-Aware Flow Diffusion for Graph-Based RAG with Retrieval Guarantees" (Zhou, Tarzanagh, et al.). arXiv 2605.18775 [VERIFIED title/abstract]; ICLR 2026 per a citing paper [UNVERIFIED]
- Flow diffusion with query-dependent edge reweighting: w(u,v)·(a + b(sim(u,q)+sim(v,q))), with a = 1, b = 1/4 [formula VERIFIED only via its description in B3].
- **Relevance**: principled query-aware diffusion that comes with guarantees, and a candidate alternative to PPR for AER expansion.

---

## C. PageRank theory and computation

### C1. Andersen, Chung, Lang. "Local Graph Partitioning using PageRank Vectors." FOCS 2006, pp. 475–486 [VERIFIED full PDF from fanchung.ucsd.edu]
- **Method**: push-based ApproximatePR(s, α, ε). It maintains p and residual r and pushes at any u with r(u) ≥ ε·d(u). Running time is O(1/(εα)), independent of graph size. Sweeps over p/d find low-conductance cuts [VERIFIED].
- **Relevance**: the algorithm EAGLE should implement for local, budgeted, storage-agnostic PPR.

### C2. Lofgren, Banerjee, Goel, Seshadhri. "FAST-PPR: Scaling Personalized PageRank Estimation for Large Graphs." arXiv 1404.3181 [VERIFIED title/first authors; content not read]
- Bidirectional (reverse push + random walks) estimation of a single PPR value s→t [UNVERIFIED detail]. **Relevance**: scoring candidate bridges between two anchors.

### C3. NetworkX `pagerank` docs [VERIFIED]
- `alpha=0.85` default (continue probability). `personalization` dict. Dangling nodes are redistributed by personalization by default. Power iteration with `tol` scaled by N.

---

## D. PCST / subgraph retrieval

### D1. G-Retriever (He, Tian, Sun, Chawla, Laurent, LeCun, Bresson, Hooi). arXiv 2402.07630 [VERIFIED title/abstract; first three authors verified, rest UNVERIFIED]
- **Problem**: QA over textual graphs larger than the context window.
- **Method**: k-NN retrieval of nodes and edges, then a PCST subgraph, then a GNN soft prompt plus a textualized graph for the LLM. Prize/cost scheme: rank-based node prizes for the top-k (k…1); top-k_e edge prizes with tie-splitting; uniform edge cost 0.5; virtual nodes for edges whose prize exceeds the cost; `pcst_fast` with GW pruning, unrooted, 1 cluster. WebQSP: topk=3, topk_e=5, cost_e=0.5 [VERIFIED code `src/dataset/utils/retrieval.py`, `src/dataset/webqsp.py`]. Repo license: MIT [VERIFIED].
- **Result (authors)**: outperforms baselines on textual graph tasks, scales to larger graphs, and mitigates hallucination [VERIFIED, abstract; numbers not extracted].
- **Relevance**: the reference prize scheme for AER's compact subgraph selection.

### D2. pcst_fast (Fraenkel lab; Ludwig Schmidt) and Hegde, Indyk, Schmidt, "A Nearly-Linear Time Framework for Graph-Structured Sparsity," ICML 2015 [README VERIFIED]
- GW-scheme PCSF solver: factor-2 approximation, nearly-linear time. Pruning options `none`, `simple`, `gw`, `strong`. MIT license.
- **Relevance**: an optional accelerator for EAGLE. A pure-Python fallback is recommended (NetworkX Mehlhorn Steiner tree + leaf pruning).

### D3. SubgraphRAG: "Simple Is Effective: The Roles of Graphs and LLMs in KG-Based RAG" (Li, Miao, Li). arXiv 2410.20724 [VERIFIED abstract]
- A lightweight MLP scores triples in parallel, using directional structural distance encodings. Subgraph size is adjustable to the LLM's capacity. Evaluated on WebQSP and CWQ.
- **Relevance**: supports a cheap, learned triple scorer (an alternative to PCST) with a size knob. A good baseline for AER's subgraph stage.

---

## E. Multi-hop path retrieval

### E1. Think-on-Graph (Sun, Xu, Tang, et al.). arXiv 2307.07697 [VERIFIED]
- **Method**: an LLM agent beam-searches the KG. Each depth runs relation search + LLM prune, then entity search + LLM prune, then an LLM sufficiency check. N = 3, D_max = 3, ≤ 2ND+D+1 LLM calls. Falls back to parametric knowledge. ToG-R uses relation chains with random entity pruning [VERIFIED, HTML].
- **Result (authors)**: training-free state of the art on 6 of 9 datasets (CWQ, WebQSP, GrailQA, QALD10-en, SimpleQuestions, WebQuestions, T-REx, Zero-Shot RE, Creak) [VERIFIED, abstract/HTML].
- **Limitations**: many sequential LLM calls; relies on curated KGs (Freebase/Wikidata).
- **Relevance**: AER keeps the beam/depth skeleton but replaces LLM pruning with structured expansion scores.

### E2. Think-on-Graph 2.0 (Ma, Xu, Jiang, et al.). arXiv 2407.10805 [VERIFIED title]
- Alternates KG exploration with document retrieval (knowledge-guided RAG) [UNVERIFIED detail]. **Relevance**: interleaving graph paths and evidence passages, the same idea as AER's evidence retrieval stage.

### E3. PathRAG (Chen, Guo, Yang, et al.). arXiv 2502.14902 [VERIFIED: exists; code at github.com/BUPT-GAMMA/PathRAG]
- **Method**: LLM keywords are matched to N = 40 nodes. Flow-based pruning: S(v_i) = Σ α·S(v_j)/|N(v_j,·)| with α = 0.7, early stop when S/|N| < θ. Path reliability = (1/|E_P|)·Σ_{v∈P} S(v). Top-K = 15 paths go into the prompt in ascending reliability [VERIFIED, HTML].
- **Result (authors)**: outperforms baselines on six datasets and five dimensions [VERIFIED, abstract]. Evaluation uses GPT-4o-mini pairwise win rates on comprehensiveness, diversity, logicality, relevance, and coherence [VERIFIED, HTML].
- **Limitations**: LLM-judged win rates, no exact-match QA metrics on the main datasets; θ default not reported [VERIFIED absence].
- **Relevance**: a path scoring formula and a prompt-ordering heuristic for AER's path ranking.

### E4. StructRAG (Li, Chen, Yu, et al.). arXiv 2410.08815 [VERIFIED]
- **Method**: a DPO-trained router (Qwen2-7B, about 900 synthetic preference pairs) picks one of table, graph, algorithm, catalogue, or chunk. An LLM (Qwen2-72B) restructures the documents, then decomposes the question and answers. Evaluated on Loong and Podcast Transcripts [VERIFIED, HTML].
- **Result (authors)**: state of the art, especially in hard settings [VERIFIED, abstract].
- **Limitations**: costly 72B structurizer; lossy restructuring (EM drops) [VERIFIED, HTML].
- **Relevance**: query-understanding output in AER could similarly select an "evidence shape" (path vs table vs set).

### E5. Reasoning on Graphs (RoG) (Luo, Li, Haffari, Pan). arXiv 2310.01061 [VERIFIED title/first authors]
- Plans relation paths with a fine-tuned LLM, then retrieves KG instances of those paths [UNVERIFIED detail]. **Relevance**: relation-path templates as a prior for `rel_relevance` in the AER expansion score.

### E6. GNN-RAG (Mavromatis, Karypis). arXiv 2405.20139 [VERIFIED abstract]
- A GNN retrieves answer candidates. *Shortest paths* from question entities to candidates are verbalized for the LLM. State of the art on WebQSP/CWQ; +8.9–15.5 F1 points on multi-hop/multi-entity questions [VERIFIED, abstract].
- **Relevance**: validates the k-shortest-path extraction between anchors and candidate answers.

### E7. Yen, J. Y. "Finding the K Shortest Loopless Paths in a Network." *Management Science* 17(11):712–716, 1971 [VERIFIED via NetworkX citation]
- Implemented as `networkx.shortest_simple_paths`, documented at O(KN³) for the first K paths [VERIFIED].

---

## F. Adaptive retrieval / evidence sufficiency

### F1. Self-RAG (Asai, Wu, Wang, Sil, Hajishirzi). arXiv 2310.11511 [VERIFIED]
- Reflection tokens: Retrieve {yes, no, continue}, IsRel, IsSup {fully, partially, no}, IsUse {1–5}. Retrieves when the normalized P(Retrieve=yes) > threshold (0.2 by default; 0 for ALCE). Segment beam (width 2) scored by LM probability plus weighted critique (IsRel 1.0, IsSup 1.0, IsUse 0.5). The critic is Llama-2-7B trained on GPT-4 labels [VERIFIED, HTML].
- **Result (authors)**: Self-RAG 7B/13B beat ChatGPT and retrieval-augmented Llama2-chat on open-domain QA, reasoning, and fact verification [VERIFIED, abstract].
- **Limitations**: requires fine-tuning the generator, so it is not plug-and-play with arbitrary LLMs.
- **Relevance**: the IsSup-style "is each claim supported" signal maps to AER's per-edge evidence support.

### F2. CRAG: Corrective RAG (Yan, Gu, Zhu, Ling). arXiv 2401.15884 [VERIFIED]
- A T5-large evaluator scores (q, doc) in [−1, 1]. Correct / Incorrect / Ambiguous are decided by upper and lower thresholds that vary by dataset (PopQA 0.59 / −0.99). Decompose-then-recompose filters strips (threshold −0.5, top-k 5). Web search is the fallback [VERIFIED, HTML].
- **Result (authors)**: significantly improves RAG on four datasets [VERIFIED, abstract].
- **Limitations**: thresholds are tuned per dataset; positive labels are noisy; depends on web search.
- **Relevance**: the three-way thresholded decision is the template for AER's structured-then-LLM sufficiency gate.

### F3. Adaptive-RAG (Jeong, Baek, Cho, Hwang, Park). arXiv 2403.14403 [VERIFIED]
- A T5-large complexity classifier (A: no retrieval, B: single-step, C: multi-step). Labels come from which strategy succeeds (simplest wins), with a dataset-bias fallback. Accuracy 54.52% [VERIFIED].
- **Relevance**: AER's query-understanding step should predict hop count/complexity to set initial budgets. The low classifier accuracy argues for in-loop sufficiency checks rather than one-shot routing.

### F4. IRCoT (Trivedi, Balasubramanian, Khot, Sabharwal). arXiv 2212.10509 [VERIFIED]
- Interleaves CoT sentences with BM25 retrieval, using the last CoT sentence as the query. K ∈ {2,4,6,8}. Stops at "answer is:" or 8 steps, with at most 15 paragraphs [VERIFIED].
- **Result (authors)**: up to +21 retrieval and +15 QA points [VERIFIED, abstract].
- **Relevance**: the baseline AER must beat on cost. HippoRAG shows that graph single-step retrieval can match IRCoT more cheaply.

### F5. FLARE (Jiang, Xu, Gao, et al.). arXiv 2305.06983 [VERIFIED]
- Drafts the next sentence and retrieves if any token prob < θ (0.4–0.8 depending on dataset). The query masks tokens with prob < β = 0.4, or uses generated questions [VERIFIED].
- **Relevance**: confidence-triggered retrieval during generation. It is complementary to AER (generation-time), not part of the graph stage.

### F6. Sufficient Context (Joren, Zhang, Ferng, Juan, Taly, Rashtchian; Google, with UCSD/Duke interns). arXiv 2411.06037 [VERIFIED]
- **Definition**: the context is sufficient iff a plausible answer can be derived from it (no ground truth needed). The autorater is Gemini 1.5 Pro 1-shot: F1 0.935 / accuracy 0.930 on 115 human-labelled instances. FLAMe reaches F1 0.892. TRUE-NLI and "contains GT" need ground truth. Selective generation uses logistic regression over (sufficiency label, self-rated confidence) [VERIFIED, HTML].
- **Result (authors)**: large models answer wrongly instead of abstaining when the context is insufficient. Selective generation improves the correct-answer fraction by 2–10% [VERIFIED, abstract]. Venue: the arXiv page does not state it; ICLR 2025 is [UNVERIFIED].
- **Relevance**: the LLM-judge prompt style for AER's ambiguous cases, plus offline labels for training the structured sufficiency scorer.

---

## G. Entity resolution

### G1. Papadakis et al. "A Survey of Blocking and Filtering Techniques for Entity Resolution." arXiv 1905.06167 [VERIFIED abstract]
- Taxonomy of blocking, filtering, and hybrid methods; schema-agnostic blocking plus block processing. **Relevance**: candidate-pair generation for EAGLE's entity resolution.

### G2. Ditto: "Deep Entity Matching with Pre-Trained Language Models" (Li, Li, Suhara, Doan, Tan). arXiv 2004.00584 [VERIFIED title/first authors]
- Pairwise matching by fine-tuned LMs over serialized records [UNVERIFIED detail].

### G3. Peeters, Steiner, Bizer. "Entity Matching using Large Language Models." arXiv 2310.11244 [VERIFIED abstract]
- Evaluates hosted and open LLMs zero-shot and with training data, as more robust alternatives to PLM matchers. **Relevance**: supports LLM verification for gray-zone pairs.

### G4. Zep / Graphiti (Rasmussen et al.). arXiv 2501.13956 [VERIFIED title/abstract]
- A temporal KG for agent memory. Covered by another agent.

### G5. HippoRAG synonym edges [VERIFIED code]
- kNN with cos ≥ 0.8 → soft synonym edges instead of merges (see A2).

---

## H. Surveys
- Peng, Zhu, Liu, et al. "Graph Retrieval-Augmented Generation: A Survey." arXiv 2408.08921 [VERIFIED title/authors; content not read].

---

## References (URLs verified to resolve during this session)

- HippoRAG paper: https://arxiv.org/abs/2405.14831
- HippoRAG 2 paper: https://arxiv.org/abs/2502.14802
- HippoRAG code (MIT): https://github.com/OSU-NLP-Group/HippoRAG. Files read: `src/hipporag/HippoRAG.py`, `src/hipporag/rerank.py`, `src/hipporag/utils/config_utils.py`, `LICENSE`, `README.md` (HEAD `d5c8329`, 2026-10-06)
- G-Retriever paper: https://arxiv.org/abs/2402.07630
- G-Retriever code (MIT): https://github.com/XiaoxinHe/G-Retriever (`src/dataset/utils/retrieval.py`, `src/dataset/webqsp.py`)
- pcst_fast (MIT): https://github.com/fraenkel-lab/pcst_fast
- Think-on-Graph: https://arxiv.org/abs/2307.07697
- Think-on-Graph 2.0: https://arxiv.org/abs/2407.10805
- PathRAG: https://arxiv.org/abs/2502.14902 ; code https://github.com/BUPT-GAMMA/PathRAG
- StructRAG: https://arxiv.org/abs/2410.08815
- Reasoning on Graphs: https://arxiv.org/abs/2310.01061
- GNN-RAG: https://arxiv.org/abs/2405.20139
- SubgraphRAG: https://arxiv.org/abs/2410.20724
- GraphRAG (Edge et al.): https://arxiv.org/abs/2404.16130
- LightRAG: https://arxiv.org/abs/2410.05779
- Graph RAG survey: https://arxiv.org/abs/2408.08921
- Self-RAG: https://arxiv.org/abs/2310.11511
- CRAG: https://arxiv.org/abs/2401.15884
- Adaptive-RAG: https://arxiv.org/abs/2403.14403
- IRCoT: https://arxiv.org/abs/2212.10509
- FLARE: https://arxiv.org/abs/2305.06983
- Sufficient Context: https://arxiv.org/abs/2411.06037
- SA-RAG: https://arxiv.org/abs/2512.15922
- Query-Aware Spreading Activation: https://arxiv.org/abs/2606.30133
- KG-Infused RAG: https://arxiv.org/abs/2506.09542
- QAFD-RAG: https://arxiv.org/abs/2605.18775
- Andersen–Chung–Lang (full version PDF): https://fanchung.ucsd.edu/wp/localpartfull.pdf
- FAST-PPR: https://arxiv.org/abs/1404.3181
- Crestani 1997 (DOI): https://doi.org/10.1023/A:1006569829653
- Blocking/filtering ER survey: https://arxiv.org/abs/1905.06167
- Ditto: https://arxiv.org/abs/2004.00584
- Entity Matching using LLMs: https://arxiv.org/abs/2310.11244
- Zep/Graphiti: https://arxiv.org/abs/2501.13956
- NetworkX pagerank: https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.link_analysis.pagerank_alg.pagerank.html
- NetworkX shortest_simple_paths (Yen): https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.simple_paths.shortest_simple_paths.html
- NetworkX steiner_tree: https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.approximation.steinertree.steiner_tree.html

Not included (could not verify, or not needed): exact RRF constant source (Cormack et al. 2009, UNVERIFIED); Hegde–Indyk–Schmidt exact complexity bound; Crestani full text.
