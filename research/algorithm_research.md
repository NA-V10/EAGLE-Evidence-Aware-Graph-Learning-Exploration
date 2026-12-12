# EAGLE / AER: Algorithm Research Notes

Scope: the algorithmic building blocks of AER (Adaptive Evidence Retrieval): PPR, spreading activation, best-first/beam path search, PCST subgraph selection, path ranking, sufficiency checking, and entity resolution. All of these are meant to be implemented in EAGLE itself (pure Python + NetworkX, storage-agnostic).

Each claim carries a tag:
- **[VERIFIED]**: I read the source (code, paper HTML/PDF, or official docs) during this research session (2026-12-11).
- **[UNVERIFIED]**: comes from background knowledge or a secondary source, or the source text was garbled. Check it before relying on it.
- **[EAGLE PROPOSAL]**: a design recommendation. It is not a published result and must be validated by experiment.

The paper-by-paper review and the URLs are in `literature_review.md`.

---

## 0. Executive summary of recommendations

| Component | Recommendation | Basis |
|---|---|---|
| PPR damping | Default restart probability 0.5 (NetworkX `alpha=0.5`). Sweep {0.3, 0.5, 0.7, 0.85}. | HippoRAG 1 and 2 both use 0.5 [VERIFIED]. NetworkX default 0.85 is tuned for web ranking, not local retrieval. |
| PPR seeds | Seed both entity nodes and passage/evidence nodes. Entity seed weight = (linking score) / (number of passages containing the entity). Passage seed weight = (normalized dense score) × 0.05. | HippoRAG 2 code [VERIFIED]. The ablation shows that removing passage nodes costs about 6 points R@5 [VERIFIED, paper]. |
| Hub control | (a) Specificity-weighted seeds (above). (b) Optional degree normalization of the output, score(v)/deg(v)^β with β ∈ [0,1]. (c) Hub-degree cap during expansion. | HippoRAG specificity s_i = 1/\|P_i\| [VERIFIED]. ACL sweeps over p/d [VERIFIED]. β is an [EAGLE PROPOSAL]. |
| PPR solver | Local push (Andersen–Chung–Lang) with ε ≈ 1e-4..1e-6 for online expansion. Use full power iteration (`nx.pagerank`) only on small subgraphs or as a reference for tests. | ACL push, work O(1/(εα)) independent of graph size [VERIFIED from proof]. |
| Spreading activation | Query-gated SA: Δa(v) = α·gate(v,q)·Σ_u a(u)·w(u,v)/fanout(u), with α≈0.7, T=3, firing threshold τ≈0.01, fan-out cap. | Makarov & Glybovets 2026 (α=0.7, T=3, τ=0.01) [VERIFIED]. The fan-out normalization comes from PathRAG [VERIFIED]. |
| Path search | Best-first beam search, width 3–8 and max depth 3–4, scored by the AER expansion score. Use Yen k-shortest paths (`nx.shortest_simple_paths`) between anchor pairs over a cost graph with cost = −log(edge relevance). | ToG uses N=3, D=3 [VERIFIED]. NetworkX implements Yen [VERIFIED]. |
| Path ranking | Mean node "resource" (PathRAG-style) plus semantic path–query similarity, minus a length penalty. Order paths in the prompt by ascending reliability (best last). | PathRAG [VERIFIED]. |
| Subgraph selection | PCST with G-Retriever-style rank-based prizes, edge prizes handled via virtual nodes, and uniform edge cost C_e≈0.5. Implement a pure-Python GW-style or greedy-growth approximation; keep `pcst_fast` as an optional accelerator. | G-Retriever code [VERIFIED]. pcst_fast is MIT and gives a GW 2-approximation [VERIFIED]. |
| Sufficiency | A structured checklist first: answer-slot coverage, anchor connectivity, and evidence support per path edge. Call an LLM judge only when the structured check is ambiguous (a CRAG-style three-way decision with upper/lower thresholds). | CRAG thresholds [VERIFIED]. "Sufficient context" autorater [VERIFIED]. The combination is an [EAGLE PROPOSAL]. |
| Entity resolution | Blocking (normalized-name keys + embedding kNN, sim ≥ 0.8), then a pairwise scorer, then LLM verification only for the gray zone. Never merge on embeddings alone. Instead, add `SIMILAR_TO` edges with the similarity score, as HippoRAG does. | HippoRAG synonym edges (threshold 0.8) [VERIFIED]. Peeters et al. on LLM matching [VERIFIED abstract]. |

---

## 1. Personalized PageRank (PPR)

### 1.1 Formulation

For a graph with transition matrix W (row-stochastic, W[u,v] = w(u,v)/Σ_x w(u,x)), personalization vector s (Σs = 1), and teleport (restart) probability α:

```
π = α·s + (1 − α)·π·W                 (stationary PPR vector)
```

Andersen–Chung–Lang (ACL) write it as `pr(α, s) = α s + (1 − α) pr(α, s) W` with W the *lazy* walk ½(I + D⁻¹A) [VERIFIED, ACL paper eq. (5): "pr(s) = αs + (1-α)pr(s)W = αs + (1-α)pr(sW)"].

**Naming trap [VERIFIED from docs and code]:** `networkx.pagerank(alpha=...)` and igraph `personalized_pagerank(damping=...)` both take the *continue* probability. The restart probability is 1 − alpha. NetworkX defaults to `alpha=0.85` [VERIFIED, NetworkX docs]. HippoRAG uses `damping=0.5`, so continue and restart are both 0.5 [VERIFIED, `src/hipporag/utils/config_utils.py`: `damping: float = 0.5`].

### 1.2 How HippoRAG / HippoRAG 2 do it (reference implementation)

Read from `src/hipporag/HippoRAG.py` (repo HEAD commit `d5c8329`, 2026-10-06) [VERIFIED]:

**Graph (undirected igraph `Graph`, `is_directed_graph=False` by default):**
- *Phrase/entity nodes*: the subject and object of each OpenIE triple, with id `compute_mdhash_id(text, prefix="entity-")` (`add_fact_edges`).
- *Fact edges*: entity↔entity for each triple. Weight = number of (chunk) sources that assert the triple (`_fact_edge_source_counts`, merged in `add_new_edges`/`compose_metadata`).
- *Passage (context) edges*: passage → every entity extracted from it, weight 1.0 (`add_passage_edges`).
- *Synonym edges*: kNN over entity embeddings (`add_synonymy_edges`), `synonymy_edge_topk=2047`, `synonymy_edge_sim_threshold=0.8`, at most 100 neighbours per node. Entities with ≤2 alphanumeric characters are skipped. Weight = cosine similarity.
- Combined edge weight: `max(sum(fact_source_counts), 1.0 if passage edge, synonym_score)` (`compose_metadata`).

**Online retrieval (`retrieve` → `get_fact_scores` → `rerank_facts` → `graph_search_with_fact_entities` → `run_ppr`):**
1. **Query-to-triple linking**: dot product between the query embedding (instruction `query_to_fact`) and all fact embeddings, then `min_max_normalize`. Take the top `linking_top_k=5` facts.
2. **Recognition memory**: `DSPyFilter.rerank` (`src/hipporag/rerank.py`) sends the candidate facts to an LLM with a DSPy-optimized few-shot prompt. The LLM returns the subset it keeps, and each returned fact is snapped back to a candidate with `difflib.get_close_matches`. If nothing survives, the system falls back to pure dense passage retrieval.
3. **Entity seed weights**: for each surviving fact with score f, for each of its subject and object:
   ```
   w_entity += f / |chunks containing entity|        # specificity (IDF-like)
   occurrences += 1
   w_entity = w_entity / occurrences                 # average over facts
   ```
   Then only the top `link_top_k` phrases keep a nonzero weight (`get_top_k_weights`).
4. **Passage seed weights**: *every* passage gets `min_max_normalized_dense_score × passage_node_weight`, with `passage_node_weight=0.05`.
5. `reset = w_entity + w_passage`. NaNs and negatives are set to 0. If the sum is ≤ 0, an error is raised.
6. `graph.personalized_pagerank(damping=0.5, directed=False, weights='weight', reset=reset, implementation='prpack')`.
7. The final ranking takes the PPR score at the passage nodes, sorted descending. There is no separate fusion step: the dense signal enters only through the reset vector.

HippoRAG 1 differs [VERIFIED, paper §2.3]: it runs LLM NER on the query and links each entity to its most cosine-similar KG node. Seeds get equal mass multiplied by node specificity s_i = |P_i|⁻¹. The KG has no passage nodes. The passage score is the PPR vector multiplied by the passage×node count matrix P.

Ablation (HippoRAG 2, Table 4, average passage Recall@5) [VERIFIED via paper HTML]: full 87.1; without the LLM filter 86.4; without passage nodes 81.0; with NER-to-node linking 74.6; with query-to-node linking 59.6. **Takeaways: query-to-triple linking and dense passage seeding matter most. The LLM filter adds little (about 0.7) and is therefore a candidate to make optional in EAGLE.**

Passage weight sweep [VERIFIED]: they tested 0.01–0.5; 0.05 was best on MuSiQue and NQ R@5.

### 1.3 Hub dominance

- On an undirected graph, the global (non-personalized) PageRank stationary distribution is proportional to degree [UNVERIFIED but standard random-walk theory]. With small restart α, PPR mass therefore drifts toward hubs: generic entities such as "United States", "company", or a date node.
- ACL rank vertices by **p(v)/d(v)** when doing sweep cuts [VERIFIED, ACL: "A cut … can be found by sorting p/d"]. This is the standard degree normalization.
- HippoRAG counters hubs at the *input* side through specificity 1/|P_i| [VERIFIED]. A large restart probability (0.5) also keeps mass local.

**EAGLE design [EAGLE PROPOSAL]:**
```
seed(e)   = link_score(e) / n_passages(e)^γ          # γ=1 reproduces HippoRAG
score(v)  = ppr(v) / deg_w(v)^β                       # β=0 none, β=1 ACL-style; default β=0.5
hub_mask  : during local push, nodes with deg > H_max (e.g. 99th pct) absorb mass
            but do not push further ("sink" hubs), or push only to their top-M neighbors by query sim.
```
Keep evidence/passage nodes out of β normalization. Their degree is the number of mentions, which is a quality signal.

### 1.4 Local push PPR (Andersen–Chung–Lang 2006)

[VERIFIED from the full paper PDF, Section 3, `push_u` and `ApproximatePR`]:
```
ApproximatePR(s, α, ε):
  p ← 0 ; r ← s
  queue ← {u : r(u) ≥ ε·d(u)}
  while queue non-empty:
     u ← pop
     p(u) += α·r(u)
     mass  = (1-α)·r(u)
     r(u)  = mass/2                          # lazy walk keeps half
     for v in N(u): r(v) += mass/(2·d(u))    # weighted: mass/2 · w(u,v)/d_w(u)
        if r(v) ≥ ε·d(v) and v ∉ queue: push v
     if r(u) ≥ ε·d(u): re-enqueue u
  return p, r
```
- Invariant: p = pr(s − r). On termination r(u) < ε·d(u) for every u [VERIFIED].
- Work: each push on u costs O(d(u)) and removes ≥ αεd(u) of residual mass, so Σ d_i ≤ 1/(εα). Total running time O(1/(εα)), **independent of graph size** [VERIFIED from the proof; the Greek symbols were lost in PDF extraction, but the structure is clear]. Support volume is bounded by ≈ 2/((1−α)ε) [UNVERIFIED exact constant].
- A FIFO queue avoids the log n overhead of priority-queue variants (Jeh–Widom, Berkhin) [VERIFIED, ACL text].
- A non-lazy variant (p += α r; spread (1−α) r) is common in practice and converges to the non-lazy PPR. Its α must then be reinterpreted: lazy PPR with α equals non-lazy PPR with α' = 2α/(1+α) [UNVERIFIED; derive and unit-test against `nx.pagerank` before relying on it].

**EAGLE implementation [EAGLE PROPOSAL]:** implement the non-lazy weighted push directly over a NetworkX adjacency view (or a storage-adapter `neighbors(u)` callback, so that only touched nodes are fetched). Inputs: seed dict, α_restart, ε, `max_pushes` budget, optional `edge_weight_fn(u, v, data, query)` that makes PPR query-aware, and an optional hub cap. Test: on random graphs, ‖push − nx.pagerank(personalization=seeds, alpha=1−α_restart)‖₁ ≤ Σ_v ε·d(v).

**Cost comparison:**
| Method | Cost | Use in EAGLE |
|---|---|---|
| Power iteration (`nx.pagerank`) | O(iters·\|E\|); iters ≈ log(tol)/log(1−α) | Tests and small candidate subgraphs (< ~50k edges) |
| igraph PRPACK (HippoRAG) | Direct/Gauss-Seidel solver on the whole graph per query [UNVERIFIED internals] | Not used (EAGLE must stay storage-agnostic) |
| ACL push | O(1/(εα)), local | Default online expansion |
| FAST-PPR / bidirectional (Lofgren et al.) | Pairwise PPR estimation s→t | Optional, for scoring a specific bridge s→t [title VERIFIED; complexity UNVERIFIED] |

### 1.5 Query-aware PPR (edge reweighting)

QAFD-RAG reweights each edge (u,v) as H_sim(u,v)·(a + b·(H_sim(u,q) + H_sim(v,q))) with a=1, b=1/4 [VERIFIED second-hand via Makarov & Glybovets' description of QAFD-RAG; the QAFD-RAG paper itself (arXiv 2605.18775) was only verified at abstract level].

**EAGLE [EAGLE PROPOSAL]:**
`w_q(u,v) = w(u,v) · (a + b·(sim(u,q)+sim(v,q))/2) · rel_type_prior(type(u,v) | query_intent)`, with a=1, b∈{0, 0.25, 0.5, 1}. Compute this lazily inside push, caching node similarities.

### 1.6 Failure modes
- Hub drift (see 1.3).
- Seed noise: a wrong entity link puts restart mass on an irrelevant region. HippoRAG reports that most errors come from NER/OpenIE [VERIFIED, HippoRAG 1 §7]. Mitigation: seed from several candidate entities with soft weights. Do not seed from a hard top-1.
- Disconnected seeds: PPR cannot bridge components. This is where missing-bridge discovery (§7) is needed.
- Passage-seed dominance: if `passage_node_weight` is too large, PPR degenerates into dense retrieval. If it is too small, recall on single-hop queries suffers. Sweep it.
- Dangling nodes: in NetworkX they redistribute according to the personalization vector by default [VERIFIED, docs].

### 1.7 Tune experimentally
α_restart ∈ {0.3, 0.5, 0.7}; passage weight ∈ {0.01, 0.05, 0.1, 0.2}; γ (specificity exponent) ∈ {0, 0.5, 1}; β (output degree normalization) ∈ {0, 0.5, 1}; ε ∈ {1e-4, 1e-5, 1e-6} (measure recall against exact PPR, and latency); b (query edge gate) ∈ {0, 0.25, 1}; number of seed entities (HippoRAG uses 5).

---

## 2. Spreading activation (SA)

### 2.1 Classic model (Crestani 1997 survey)
Crestani's survey, *Artificial Intelligence Review* 11(6):453–482 [bibliographic data VERIFIED; I did not read the full text]. The canonical pure SA model is summarized below [UNVERIFIED in detail, standard formulation]:
```
I_j(t)  = Σ_i O_i(t-1) · w_ij                 # input
A_j(t)  = f(I_j(t))                           # activation (often threshold/sigmoid)
O_j(t)  = A_j(t) if A_j(t) ≥ firing_threshold else 0
```
Standard constraints [UNVERIFIED in exact wording]:
- **distance constraint**: stop after k hops;
- **fan-out constraint**: do not fire, or attenuate firing, from nodes with very high out-degree (hubs);
- **path constraint**: propagate only along preferred edge types;
- **activation constraint**: firing thresholds;
- **decay/attenuation** per hop.

### 2.2 Recent query-aware variants

**Makarov & Glybovets 2026, "Query-Aware Spreading Activation for Multi-Hop Retrieval over Knowledge Graphs"** [VERIFIED, arXiv HTML]:
```
r0(v)  = s_v / max_u∈S s_u   for seeds (s_v = 1 exact match, else cos(desc_v, q))
σ(v)   = max(cos(e_v, e_q), 0)                     # semantic gate
A_t(v) = {u : (u,v)∈E, r_{t-1}(u) > τ, r_{t-1}(u) > r_{t-1}(v)}   # fire only "downhill"
Δr_t(v)= α · σ(v) · Σ_{u∈A_t(v)} r_{t-1}(u)
r_t(v) = r_{t-1}(v) + Δr_t(v)   if Δr_t(v) > τ  else r_{t-1}(v)
defaults: α=0.7 (swept 0.3–1.0), T=3 (1–4), τ=0.01, top-K_e=30 entities,
          top-K_c=30 chains (1–4 edges) ranked by mean activation; edges undirected.
```
Reported: on MuSiQue, EM 32.80 vs QAFD-RAG 33.50, and +5.3 EM / +3.4 F1 over HippoRAG. On 2WikiMultiHopQA, HippoRAG and QAFD-RAG keep an advantage [VERIFIED, abstract].

**SA-RAG (Pavlović, Krész, Hajdu, 2025)** [VERIFIED, arXiv HTML]: heterogeneous graph of entities, descriptions, and documents. Seeds start at activation 1. Edge weight = cos(query, edge embedding), rescaled w' = max(0, (w−c)/(1−c)). Propagation is breadth-first, a_target += a_src·w', capped at 1, with each node processed once. Firing threshold τ_a = 0.5. Documents are pruned when doc–query similarity < τ_d (0.25–0.3). The reported k/n hyperparameter values look garbled in the HTML [UNVERIFIED].

**PathRAG flow-based pruning** is a resource-allocation SA variant [VERIFIED]: S(v_i) = Σ_{v_j∈N(·,v_i)} α·S(v_j)/|N(v_j,·)|, with α=0.7. Propagation from a node stops early when S(v_i)/|N(v_i,·)| < θ. Dividing by out-degree is a built-in **fan-out normalization**.

### 2.3 Recommended EAGLE SA (query-aware, budgeted) [EAGLE PROPOSAL]
```
def spread(seeds, q, T=3, alpha=0.7, tau=0.01, fanout_cap=50, hub_deg=H):
    a = {v: s/max(seeds.values()) for v, s in seeds.items()}
    frontier = set(a)
    for t in range(T):
        delta = defaultdict(float)
        for u in frontier:
            if a[u] < tau: continue
            nbrs = top_m_by(lambda v: gate(v,q)*w(u,v), neighbors(u), fanout_cap)
            out  = a[u] / (len(nbrs) if deg(u) < hub_deg else deg(u))   # hub penalty
            for v in nbrs:
                if a.get(v, 0) >= a[u]: continue                          # downhill only
                delta[v] += alpha * gate(v,q) * rel_prior(u,v,q) * w(u,v) * out
        frontier = {v for v, d in delta.items() if d > tau}
        for v in frontier: a[v] = min(1.0, a.get(v,0) + delta[v])
        if not frontier or budget_exhausted(): break
    return a
```
gate(v,q) = max(0, cos(emb(v), emb(q))), optionally rescaled as in SA-RAG with c ≈ 0.3–0.5.

**SA vs PPR in EAGLE:** use PPR (push) as the default ranker because it is better grounded and its hub behaviour is controllable. Use SA as a cheap, query-gated *frontier generator* for best-first search, and as a fallback when the graph lives in a database (the Makarov paper expresses SA as a single Cypher query [VERIFIED]).

Failure modes: semantic gate false negatives. A bridge entity is often dissimilar to the question, which is the classic multi-hop failure. Mitigation: floor the gate at g_min (for example 0.1), or gate with the sub-question/hop-specific query instead of the full question. Also: activation saturation (the cap at 1) and threshold sensitivity.

Tune: α, T, τ, gate floor g_min, fanout_cap, and the rescale constant c.

---

## 3. Query-aware graph expansion: best-first / beam search

### 3.1 Think-on-Graph reference [VERIFIED]
- The LLM extracts topic entities, up to N of them.
- Each depth runs relation search, then LLM prune to top-N relations, then entity search, then LLM prune to top-N entities, then an LLM sufficiency judgment.
- Defaults: N=3, D_max=3. At most 2ND+D+1 LLM calls per question.
- If depth is exhausted, the answer comes from parametric knowledge.
- ToG-R explores relation chains and prunes entities *randomly* (at most ND+D+1 calls).

EAGLE should replace the LLM prune calls with the structured expansion score, and keep an LLM only as an optional reranker of the final beam.

### 3.2 AER expansion score [EAGLE PROPOSAL]
For extending path P = (v_0 … v_k) by edge (v_k → u, relation r):
```
score(P+u) = w_sem · cos(emb(u), emb(q_hop))
           + w_str · norm_ppr(u)                    # from §1, degree-normalized
           + w_rel · rel_relevance(r, q)             # cos(emb(r), emb(q)) or intent→relation prior
           + w_evd · evidence_quality(u)             # #supporting passages, source reliability, extraction confidence
           - w_red · max_{x∈selected} sim(u, x)      # MMR-style redundancy
           - w_cost· (hop_cost + log(1+deg(u))/log(1+D_max))
path_score(P) = mean or (geometric) product of step scores, with length penalty λ^k
```
Start with w_sem=1, w_str=0.5, w_rel=0.5, w_evd=0.3, w_red=0.3, w_cost=0.2, λ=0.85. Then fit the weights on a dev set by grid search or coordinate ascent; with gold supporting facts, a logistic regression on step features also works.

### 3.3 Pseudo-code
```
def beam_expand(anchors, q, B=5, D=3, per_node_k=20, max_nodes=2000):
    beam = [Path([a], score=link_score(a)) for a in anchors]
    done = []
    for depth in range(D):
        cand = []
        for P in beam:
            nbrs = top_k(edges(P.tail), per_node_k, key=quick_score)  # prefilter
            for (u, r, data) in nbrs:
                if u in P.nodes: continue                         # simple paths
                cand.append(P.extend(u, r, step_score(P, u, r, q)))
        beam = diverse_top_k(cand, B, key=path_score)             # dedupe by (tail, rel-seq)
        done.extend(p for p in beam if reaches_answer_type(p, q) or hits_other_anchor(p))
        if budget.exceeded() or sufficiency_hint(done): break
    return rank(done + beam)
```
Use a priority queue (`heapq`) for true best-first search with a node budget. Use beam for bounded per-depth width. Both need a `visited` best-score map so that a node is re-expanded only when it is reached by a better path.

### 3.4 k-shortest paths between anchor pairs (multi-entity questions)
- `nx.shortest_simple_paths(G, s, t, weight=...)` implements Yen's algorithm and yields simple paths in order of increasing cost. The docs state that finding the first K paths requires O(KN³) [VERIFIED, NetworkX docs; Yen, *Management Science* 17(11):712–716, 1971].
- Set cost(u,v) = −log(clip(p_rel(u,v|q), 1e-6, 1)) so that the shortest path is the max-probability path. Run it on the *candidate subgraph* (after PPR/SA), never on the full graph. Cap the generator with `itertools.islice(…, K)` and a max path length.
- GNN-RAG similarly extracts **shortest paths** between question entities and candidate answers, and verbalizes them for the LLM [VERIFIED, abstract].

### 3.5 Path ranking
- PathRAG reliability: S(P) = (1/|E_P|)·Σ_{v∈P} S(v), i.e. the average resource per edge. Keep the best paths per node pair, then the global top-K (K=15) [VERIFIED].
- Prompt order: ascending reliability, so the most reliable path is last, which exploits the "golden memory region" at the ends of the prompt [VERIFIED].
- Makarov: chains of 1–4 edges, ranked by mean activation [VERIFIED].
- **EAGLE [EAGLE PROPOSAL]:** path_rank = 0.5·mean_node_ppr_norm + 0.3·cos(verbalized_path, q) + 0.2·min_edge_evidence − λ_len·(len−1). Min-edge evidence makes a path only as strong as its weakest supported hop. Dedupe paths that share ≥ 80% of their edges.

Failure modes: path explosion around hubs (fix with a hub cap and per-node k); semantically drifting paths (fix by gating with hop-specific sub-queries); bias toward short paths (2-hop "shortcuts" via generic nodes). Tune: B, D, per_node_k, λ, the weights, and K.

---

## 4. Compact subgraph selection: Prize-Collecting Steiner Tree (PCST)

### 4.1 Problem
Given G=(V,E), node prizes p(v) ≥ 0, and edge costs c(e) ≥ 0, find a connected subgraph (tree) T that maximizes Σ_{v∈T} p(v) − Σ_{e∈T} c(e). The unrooted variant is used here. It is NP-hard (standard) [UNVERIFIED citation]. The Goemans–Williamson primal-dual algorithm gives a 2-approximation (for the minimization form) [VERIFIED via pcst_fast README: "factor-2 approximation guarantee", "nearly-linear time"].

### 4.2 G-Retriever exactly as implemented
`src/dataset/utils/retrieval.py::retrieval_via_pcst` in XiaoxinHe/G-Retriever (MIT) [VERIFIED code]:
- **Node prizes**: cosine(q, node_emb). The top-k nodes get prizes k, k−1, …, 1; all other nodes get 0 (rank-based, not raw similarity). WebQSP uses `topk=3`, `topk_e=5`, `cost_e=0.5` [VERIFIED, `src/dataset/webqsp.py`].
- **Edge prizes**: cosine(q, edge_attr_emb). Take the top-k_e *unique* values. Edges tied at the k-th value share a prize: value_k = min((k_e − k)/count_tied, last·(1−c)), with c = 0.01, so prizes strictly decrease.
- **Edge cost**: uniform `cost_e`, lowered to `min(cost_e, max_edge_prize·(1−c/2))` so that at least one edge is selectable.
- **Edge-prize trick**: if prize_e ≤ cost_e, the edge keeps cost cost_e − prize_e. Otherwise the edge is replaced by a **virtual node** with prize (prize_e − cost_e), joined to both endpoints by zero-cost edges.
- Solver: `pcst_fast(edges, prizes, costs, root=-1, num_clusters=1, pruning='gw', verbosity=0)`. Afterwards, selected virtual nodes are mapped back to the original edges, and the endpoints of selected edges are added to the node set.
- Output: the subgraph is textualized as CSV-like node and edge lists for the LLM, plus GNN soft prompting.

pcst_fast [VERIFIED README]: a C++ library with a Python wrapper, MIT license. Pruning options are `none`/`simple` (no guarantee), `gw`, and `strong` (from Johnson–Minkoff–Phillips 2000; "at least as good as GW pruning" for PCSF). Based on Hegde, Indyk, Schmidt, *ICML 2015*. Complexity: "nearly-linear time" per the README. The precise bound is O(α·|E|·log|V|) per the ICML paper [UNVERIFIED exact form].

### 4.3 Pure-Python options (EAGLE must not require a C++ build)
1. **Greedy prize-growth heuristic [EAGLE PROPOSAL]**, O((|T|+|∂T|)·log|E|):
   ```
   T = {argmax prize}
   heap of frontier edges (u∈T, v∉T) keyed by gain(v) = p(v) + p_e(u,v) - c(u,v)
   also consider 2-hop "bridge" gains: p(w) - c(u,v) - c(v,w) for v with p(v)=0
   pop max; add while gain > 0 and |T| < node_budget and tokens(T) < token_budget
   finally: strong-prune leaves with p(leaf)+p_e < c_e (repeat)
   ```
2. **Steiner tree over terminals, then pruning**: choose terminals = nodes with prize ≥ θ, then run `nx.algorithms.approximation.steiner_tree(G, terminals, weight, method="mehlhorn")`. Mehlhorn runs in O(|E| + |V| log |V|); Kou runs in O(|S||V|²). Both are within 2 − 2/l of the optimum [VERIFIED, NetworkX docs]. Then apply leaf pruning (drop leaf v while p(v) < c(edge to v)) to make the result "prize-collecting".
3. **Full GW primal-dual in Python**: a moat-growing event queue with a union-find of clusters. This is roughly 300 LOC. Worth implementing only if (1) and (2) underperform; validate against `pcst_fast` on random instances.

Recommendation: implement (2) plus leaf pruning as the default (deterministic, has a guarantee on the Steiner part, and is in NetworkX already), implement (1) as the fast path, and keep `pcst_fast` as an optional extra (`eagle[pcst]`).

### 4.4 EAGLE prize scheme [EAGLE PROPOSAL]
```
p(v) = λ1·rank_prize(ppr_norm(v)) + λ2·cos(v,q) + λ3·[v is anchor]·BIG + λ4·evidence_quality(v)
p(e) = μ1·cos(rel_text(e), q) + μ2·support_count(e)/(1+support_count(e))
c(e) = c0 + c1·(1 − edge_confidence(e)) + c2·log(1+deg(hub endpoint))   # hub edges cost more
```
- Make anchors (resolved query entities) near-mandatory with a large prize, or use the rooted variant when there is a single anchor.
- Use rank-based prizes (G-Retriever) rather than raw scores. They make c0 interpretable: an edge is worth including if it connects to at least a rank-c0 node.
- Use c0 to set compactness. Sweep c0 ∈ {0.25, 0.5, 1.0} together with the token budget.

Failure modes: rank prizes discard score magnitude; a bridge node with prize 0 is included only if it lies on a cheap path; a uniform cost lets hubs act as cheap connectors (hence the hub cost term); unrooted PCST with one cluster may drop a second answer region entirely (use num_clusters > 1 or run once per anchor pair).

---

## 5. Hybrid candidate generation (context for the graph stages)

- **RRF**: score(d) = Σ_r 1/(k + rank_r(d)), with k = 60 as in the original Cormack et al. 2009 paper [UNVERIFIED; not re-read here].
- HippoRAG 2 shows that **query-to-triple** (fact embedding) linking beats NER-to-node by about 12.5 R@5 points [VERIFIED]. EAGLE should index *facts/edges as text* ("subj pred obj") with embeddings and BM25 alongside entities and passages, and seed graph search from matched facts.

---

## 6. Evidence sufficiency and the adaptive loop

### 6.1 How published systems decide to retrieve more
| System | Decision signal | LLM-judgment vs structured |
|---|---|---|
| Self-RAG | Trained reflection token `Retrieve`. Retrieve when P(Retrieve=yes), normalized, exceeds δ (0.2 by default; 0 for ALCE). Segment beam search score adds weighted critique probabilities (IsRel 1.0, IsSup 1.0, IsUse 0.5). Beam width 2 [VERIFIED] | Learned LM tokens |
| CRAG | T5-large evaluator scores each (q, doc) in [−1, 1]. **Correct** if any doc > upper; **Incorrect** if all < lower; else **Ambiguous**. Thresholds are per dataset, e.g. PopQA (0.59, −0.99). Strip filter threshold −0.5, top-k 5 [VERIFIED] | Small learned classifier with thresholds |
| Adaptive-RAG | T5-large classifier predicts query complexity A/B/C, i.e. no/single/multi-step retrieval. Labels come from which strategy succeeds (simplest wins), with a dataset-bias fallback. Accuracy 54.52% overall [VERIFIED] | Learned classifier, pre-retrieval |
| IRCoT | Retrieve after every CoT sentence, using that sentence as the query. Stop at the string "answer is:" or after 8 steps. K ∈ {2,4,6,8}, at most 15 paragraphs, BM25 [VERIFIED] | LLM generation drives it; stopping is a string match |
| FLARE | Draft the next sentence; retrieve if any token has prob < θ (0.4–0.8). Query = sentence with tokens of prob < β=0.4 masked, or generated questions [VERIFIED] | Token-probability confidence |
| ToG | After each depth, the LLM judges whether the paths suffice [VERIFIED] | LLM judgment |
| Sufficient Context (Joren et al.) | Autorater: Gemini 1.5 Pro 1-shot (F1 0.935 vs 115 human labels); FLAMe is cheaper (F1 0.892). Selective generation = logistic regression over [sufficiency label, self-rated confidence], with a threshold that trades accuracy against coverage [VERIFIED] | LLM autorater plus calibrated combination |

### 6.2 EAGLE sufficiency check [EAGLE PROPOSAL]
Use a structured check first and the LLM only for ambiguous cases. This mirrors CRAG's three-way decision:
```
def sufficiency(q_plan, subgraph, evidence):
    # q_plan from query understanding: anchors, required slots/answer type, hops, constraints (time, qty)
    f = {
      "anchor_coverage":   frac(anchors resolved & present in subgraph),
      "slot_coverage":     frac(required slots with ≥1 candidate node of the right type),
      "connectivity":      1 if all anchors in one component of subgraph (or paths exist) else 0,
      "support":           mean over selected path edges of [edge has ≥1 evidence passage with entail/sim ≥ τ_s],
      "weakest_link":      min edge support score on best path,
      "constraint_check":  frac(temporal/numeric constraints satisfiable by evidence attrs),
      "marginal_gain":     Δ(top-path score) since last iteration,
    }
    s = logistic(θ·f)                       # fit θ on dev set; initial hand weights
    if s ≥ U: return SUFFICIENT
    if s ≤ L: return INSUFFICIENT(missing = diagnose(f))   # → which slot/anchor/bridge is missing
    return llm_judge(q, verbalized_paths, evidence)        # "sufficient context" style prompt; returns label + missing info
```
- Calibrate U and L so that the LLM judge is called on at most X% of queries.
- `diagnose` returns *typed gaps*: an unresolved anchor, an empty slot, or disconnected anchors. Each gap maps to an action: re-link the entity with a lower threshold, run a typed expansion from the slot's neighbourhood, or run missing-bridge discovery (§7).
- Stop rules: SUFFICIENT; or budget exhausted (iterations ≤ 3, LLM calls, tokens, latency); or marginal_gain < δ for 2 iterations (plateau). The plateau rule matches IRCoT's max-step cap and Adaptive-RAG's "don't over-retrieve" motivation.
- For the final answer, adopt selective generation from Sufficient Context: abstain or hedge when the sufficiency score is low and model confidence is low.

### 6.3 Tune
U, L, θ (logistic weights), τ_s (support threshold), max iterations, and the LLM-judge rate. Use the *sufficient context* autorater only offline, as a label source for fitting θ (cheap structured signals, trained against expensive labels).

---

## 7. Missing-bridge discovery [EAGLE PROPOSAL, grounded in the above]
When anchors A and B are disconnected or only weakly connected in the candidate subgraph:
1. **Bidirectional local PPR**: run push from A and from B. Candidate bridges = top nodes by ppr_A(v)·ppr_B(v), the product of the two PPR scores [the idea follows from PPR theory; formula UNVERIFIED in the literature].
2. **Bridge query generation**: form "A ⟶ ? ⟶ B" text queries from the relation types the question implies, and run hybrid retrieval over facts and passages (the HippoRAG-style query-to-triple index).
3. **Synonym/alias edges**: check for unmerged duplicates of A or B (entity-resolution near-misses; HippoRAG synonym edges, threshold 0.8).
4. **Passage co-occurrence**: passages that mention entities from both neighbourhoods. These are HippoRAG passage nodes acting as bridges; their importance shows in the 6-point ablation drop.
5. **Yen k-shortest** on the expanded subgraph, with an increased hop limit.

---

## 8. Entity resolution for KG construction (brief)
- **Blocking** cuts pairwise comparisons from quadratic. Approaches include schema-agnostic token blocking, sorted neighbourhood, and embedding-based nearest-neighbour blocking, followed by block processing and filtering [VERIFIED at abstract level: Papadakis et al. survey].
- **HippoRAG's approach** [VERIFIED code]: do not merge. Add *synonym edges* when cos ≥ 0.8 (kNN, at most 100 neighbours, skipping strings with ≤2 alphanumeric characters), and let PPR flow across them. This is robust: a wrong link only leaks some PPR mass instead of corrupting a node.
- **Pairwise matching**: Ditto fine-tunes pretrained LMs on serialized entity pairs [VERIFIED, title/abstract]. Peeters et al. evaluate generative LLMs zero-shot and few-shot as matchers, motivated by the need for less training data and better out-of-distribution robustness [VERIFIED, abstract].
- **EAGLE pipeline [EAGLE PROPOSAL]**:
  ```
  block:  normalized-name key (casefold, strip punctuation/honorifics, unidecode) ∪ embedding kNN (k=20, cos≥0.8) ∪ shared-alias key
  score:  s = w1·name_sim (Jaro-Winkler/token-set) + w2·cos(desc emb) + w3·type_compat + w4·neighbor_overlap (Jaccard)
  decide: s ≥ 0.92 → merge;  0.75 ≤ s < 0.92 → LLM verify (pair + 1-hop context, JSON yes/no/unsure);  else → keep separate,
          but add SIMILAR_TO edge with weight=cos if cos ≥ 0.8 (HippoRAG-style soft link)
  merge:  union-find with provenance; never merge across incompatible types; keep alias list; reversible
  ```
  Tune the thresholds on a labelled sample of pairs; report precision and recall separately, because false merges hurt more than misses.

---

## 9. Budgets and complexity summary (per query)
| Stage | Complexity | Default budget [EAGLE PROPOSAL] |
|---|---|---|
| Hybrid candidates | ANN O(log N) + BM25 | top 50 per channel, RRF → 30 |
| Local PPR push | O(1/(εα)) | ε = 1e-5, max_pushes = 20k |
| SA | O(T · Σ fanout) | T=3, fanout_cap=50 |
| Beam search | O(D·B·k) step scores | B=5, D=3, k=20 |
| Yen k-shortest | O(K·N³) worst case on the subgraph [VERIFIED docs] | K=5, subgraph ≤ 2k nodes |
| PCST (Mehlhorn + prune) | O(\|E\| + \|V\| log\|V\|) | node budget 50, token budget |
| Sufficiency | O(\|paths\|) structured + ≤1 LLM call | LLM-judge on ≤ 30% of queries |
| Loop | ≤ 3 iterations | stop on plateau |
