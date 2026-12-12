# EAGLE retrieval experiment — 2wikimultihopqa.json

```
{
  "dataset": "data/hipporag2/2wikimultihopqa.json",
  "n_queries": 200,
  "offset": 0,
  "eagle_version": "0.1.0",
  "embedder": "hashing-384",
  "text_extractors": [
    "pattern@1",
    "mention@1"
  ],
  "config": {
    "candidates_per_retriever": 20,
    "rrf_k": 60,
    "retriever_weights": {
      "dense": 1.0,
      "lexical": 1.0,
      "entity": 1.0
    },
    "ppr_alpha": 0.5,
    "ppr_degree_normalize": true,
    "ppr_max_iter": 100,
    "ppr_tol": 1e-06,
    "expansion": {
      "semantic": 0.4,
      "structural": 0.25,
      "relation": 0.15,
      "evidence": 0.1,
      "redundancy": 0.05,
      "cost": 0.05
    },
    "beam_width": 8,
    "max_expansions": 200,
    "min_expansion_score": 0.05,
    "max_hops": 4,
    "hub_degree_threshold": 50,
    "max_paths": 10,
    "max_path_len": 4,
    "context_token_budget": 3000,
    "max_chunks": 12,
    "score_weights": {
      "hybrid": 0.35,
      "ppr": 0.35,
      "expansion": 0.3,
      "one_hop": 0.2,
      "boost": 1.0
    },
    "min_relative_score": 0.35,
    "max_rounds": 3,
    "max_query_seconds": 20.0,
    "coverage_threshold": 0.8,
    "min_independent_sources": 1
  },
  "kb_stats": {
    "documents": 6119,
    "chunks": 6119,
    "entities": 34460,
    "facts": 2,
    "claims": 55,
    "evidence": 55,
    "contradictions": 0,
    "merge_proposals": 1879,
    "graph_nodes": 52872,
    "graph_edges": 134836
  },
  "index_seconds": 48.8,
  "python": "3.14.6",
  "platform": "Windows-11-10.0.26300-SP0",
  "timestamp": "2026-12-11T16:04:58.871608+00:00"
}
```

| system | R@2 | R@5 | AR@5 | MRR | nDCG@10 | R@1000tok | R@2000tok | irrelevant_ratio | tokens_mean | latency_p50_ms | latency_p95_ms | abstain_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E0_vector | 0.3438 | 0.4263 | 0.14 | 0.6627 | 0.468 | 0.47 | 0.5038 | 0.8881 | 1286.3 | 0.87 | 1.21 | 0.0 |
| E0h_hybrid | 0.4763 | 0.615 | 0.27 | 0.8528 | 0.6533 | 0.655 | 0.6863 | 0.8309 | 1222.3 | 6.78 | 13.66 | 0.0 |
| E1_graph_1hop | 0.4688 | 0.5837 | 0.23 | 0.8398 | 0.6253 | 0.6012 | 0.6438 | 0.8389 | 1350.5 | 707.76 | 2480.77 | 0.0 |
| E2_ppr | 0.4988 | 0.6288 | 0.29 | 0.8742 | 0.6605 | 0.6425 | 0.6637 | 0.6451 | 827.2 | 216.58 | 301.8 | 0.0 |
| E3_query_aware_expansion | 0.5088 | 0.62 | 0.28 | 0.8766 | 0.6616 | 0.635 | 0.67 | 0.6596 | 884.5 | 399.55 | 845.39 | 0.0 |
| E4_multipath | 0.4813 | 0.585 | 0.25 | 0.8642 | 0.6383 | 0.6012 | 0.65 | 0.8135 | 1247.7 | 498.8 | 1502.18 | 0.0 |
| E5_completeness | 0.505 | 0.635 | 0.31 | 0.8553 | 0.6665 | 0.645 | 0.6863 | 0.8258 | 1406.6 | 1235.2 | 5991.75 | 0.0 |
| E6_contradictions | 0.505 | 0.635 | 0.31 | 0.8553 | 0.6665 | 0.645 | 0.6863 | 0.8258 | 1406.6 | 1763.22 | 6002.64 | 0.0 |

Paired bootstrap (10k resamples), delta = system − E2_ppr:

- E0_vector vs E2_ppr (R@2000tok): Δ=-0.1600, 95% CI [-0.1963, -0.1250], p=1.0000
- E0h_hybrid vs E2_ppr (R@2000tok): Δ=+0.0225, 95% CI [+0.0013, +0.0450], p=0.0230
- E1_graph_1hop vs E2_ppr (R@2000tok): Δ=-0.0200, 95% CI [-0.0437, +0.0037], p=0.9535
- E3_query_aware_expansion vs E2_ppr (R@2000tok): Δ=+0.0063, 95% CI [-0.0075, +0.0213], p=0.2131
- E4_multipath vs E2_ppr (R@2000tok): Δ=-0.0138, 95% CI [-0.0325, +0.0050], p=0.9261
- E5_completeness vs E2_ppr (R@2000tok): Δ=+0.0225, 95% CI [+0.0025, +0.0437], p=0.0184
- E6_contradictions vs E2_ppr (R@2000tok): Δ=+0.0225, 95% CI [+0.0025, +0.0437], p=0.0184
