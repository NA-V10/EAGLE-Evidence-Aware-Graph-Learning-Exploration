# EAGLE retrieval experiment — 2wikimultihopqa.json

```
{
  "dataset": "data/hipporag2/2wikimultihopqa.json",
  "n_queries": 200,
  "offset": 0,
  "eagle_version": "0.1.0",
  "embedder": "hashing-384",
  "text_extractors": [
    "pattern@1"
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
    "min_relative_score": 0.35,
    "max_rounds": 3,
    "max_query_seconds": 20.0,
    "coverage_threshold": 0.8,
    "min_independent_sources": 1
  },
  "kb_stats": {
    "documents": 6119,
    "chunks": 6119,
    "entities": 68,
    "facts": 2,
    "claims": 55,
    "evidence": 55,
    "contradictions": 0,
    "merge_proposals": 0,
    "graph_nodes": 18480,
    "graph_edges": 13462
  },
  "index_seconds": 23.3,
  "python": "3.14.6",
  "platform": "Windows-11-10.0.26300-SP0",
  "timestamp": "2026-12-11T15:10:49.443341+00:00"
}
```

| system | R@2 | R@5 | AR@5 | MRR | nDCG@10 | R@1000tok | R@2000tok | irrelevant_ratio | tokens_mean | latency_p50_ms | latency_p95_ms | abstain_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E0_vector | 0.3438 | 0.4263 | 0.14 | 0.6627 | 0.468 | 0.47 | 0.5038 | 0.8881 | 1286.3 | 0.86 | 1.11 | 0.0 |
| E0h_hybrid | 0.4763 | 0.615 | 0.27 | 0.8528 | 0.6533 | 0.655 | 0.6863 | 0.8309 | 1222.3 | 6.91 | 12.42 | 0.0 |
| E1_graph_1hop | 0.4688 | 0.5825 | 0.23 | 0.8374 | 0.6291 | 0.6275 | 0.6512 | 0.8477 | 1284.0 | 71.61 | 202.13 | 0.0 |
| E2_ppr | 0.465 | 0.59 | 0.23 | 0.8316 | 0.6313 | 0.6312 | 0.6687 | 0.8387 | 1244.9 | 66.67 | 134.19 | 0.0 |
| E3_query_aware_expansion | 0.4725 | 0.5988 | 0.24 | 0.8403 | 0.6403 | 0.6438 | 0.6813 | 0.8354 | 1243.5 | 80.72 | 188.33 | 0.0 |
| E4_multipath | 0.4725 | 0.5988 | 0.24 | 0.8403 | 0.6403 | 0.6438 | 0.6813 | 0.8354 | 1243.5 | 74.18 | 129.05 | 0.0 |
| E5_completeness | 0.4662 | 0.5988 | 0.245 | 0.8364 | 0.6373 | 0.6438 | 0.6775 | 0.8355 | 1247.9 | 151.91 | 287.7 | 1.0 |
| E6_contradictions | 0.4662 | 0.5988 | 0.245 | 0.8364 | 0.6373 | 0.6438 | 0.6775 | 0.8355 | 1247.9 | 166.91 | 407.49 | 1.0 |

Paired bootstrap (10k resamples), delta = system − E2_ppr:

- E0_vector vs E2_ppr (R@2000tok): Δ=-0.1650, 95% CI [-0.2013, -0.1300], p=1.0000
- E0h_hybrid vs E2_ppr (R@2000tok): Δ=+0.0175, 95% CI [+0.0063, +0.0312], p=0.0001
- E1_graph_1hop vs E2_ppr (R@2000tok): Δ=-0.0175, 95% CI [-0.0338, -0.0037], p=0.9937
- E3_query_aware_expansion vs E2_ppr (R@2000tok): Δ=+0.0125, 95% CI [+0.0025, +0.0250], p=0.0050
- E4_multipath vs E2_ppr (R@2000tok): Δ=+0.0125, 95% CI [+0.0025, +0.0250], p=0.0050
- E5_completeness vs E2_ppr (R@2000tok): Δ=+0.0088, 95% CI [+0.0000, +0.0200], p=0.0391
- E6_contradictions vs E2_ppr (R@2000tok): Δ=+0.0088, 95% CI [+0.0000, +0.0200], p=0.0391
