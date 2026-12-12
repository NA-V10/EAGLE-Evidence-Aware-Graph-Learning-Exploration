# EAGLE retrieval experiment — orion_custom.json

```
{
  "dataset": "evaluation/datasets/orion_custom.json",
  "n_queries": 10,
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
    "min_relative_score": 0.35,
    "max_rounds": 3,
    "max_query_seconds": 20.0,
    "coverage_threshold": 0.8,
    "min_independent_sources": 1
  },
  "kb_stats": {
    "documents": 6,
    "chunks": 18,
    "entities": 22,
    "facts": 16,
    "claims": 7,
    "evidence": 28,
    "contradictions": 1,
    "merge_proposals": 2,
    "graph_nodes": 69,
    "graph_edges": 96
  },
  "index_seconds": 0.0,
  "python": "3.14.6",
  "platform": "Windows-11-10.0.26300-SP0",
  "timestamp": "2026-12-11T15:18:19.944772+00:00"
}
```

| system | R@2 | R@5 | AR@5 | MRR | nDCG@10 | R@1000tok | R@2000tok | irrelevant_ratio | tokens_mean | latency_p50_ms | latency_p95_ms | abstain_f1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E0_vector | 0.75 | 1.0 | 1.0 | 0.7917 | 0.8252 | 1.0 | 1.0 | 0.615 | 156 | 0.09 | 0.3 | 0.0 |
| E0h_hybrid | 0.9375 | 1.0 | 1.0 | 0.875 | 0.8977 | 1.0 | 1.0 | 0.6037 | 161.9 | 0.14 | 0.25 | 0.0 |
| E1_graph_1hop | 0.9375 | 1.0 | 1.0 | 0.875 | 0.8977 | 1.0 | 1.0 | 0.5193 | 91.2 | 1.86 | 3.95 | 0.0 |
| E2_ppr | 0.875 | 1.0 | 1.0 | 0.8125 | 0.8772 | 1.0 | 1.0 | 0.4842 | 98.5 | 5.09 | 7.75 | 0.0 |
| E3_query_aware_expansion | 0.875 | 1.0 | 1.0 | 0.8125 | 0.8772 | 1.0 | 1.0 | 0.4995 | 112 | 10.5 | 13.06 | 0.0 |
| E4_multipath | 0.875 | 1.0 | 1.0 | 0.8125 | 0.8772 | 1.0 | 1.0 | 0.4995 | 112 | 9.87 | 16.02 | 0.0 |
| E5_completeness | 0.875 | 1.0 | 1.0 | 0.8125 | 0.8772 | 1.0 | 1.0 | 0.4995 | 106.4 | 12.06 | 29.64 | 0.6667 |
| E6_contradictions | 0.875 | 1.0 | 1.0 | 0.8125 | 0.8772 | 1.0 | 1.0 | 0.4995 | 106.4 | 15.02 | 24.2 | 0.6667 |

Paired bootstrap (10k resamples), delta = system − E2_ppr:

- E0_vector vs E2_ppr (R@2000tok): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E0h_hybrid vs E2_ppr (R@2000tok): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E1_graph_1hop vs E2_ppr (R@2000tok): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E3_query_aware_expansion vs E2_ppr (R@2000tok): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E4_multipath vs E2_ppr (R@2000tok): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E5_completeness vs E2_ppr (R@2000tok): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E6_contradictions vs E2_ppr (R@2000tok): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
