# EAGLE retrieval experiment — 2wikimultihopqa.json

```
{
  "dataset": "data/hipporag2/2wikimultihopqa.json",
  "n_queries": 200,
  "offset": 0,
  "eagle_version": "0.1.0",
  "embedder": "openai_compatible:text-embedding-3-small-1536",
  "text_extractors": [
    "pattern@1",
    "mention@1"
  ],
  "models": {
    "embedder": "openai_compatible:text-embedding-3-small-1536",
    "embedding_cache": {
      "hits": 38252,
      "misses": 10620
    },
    "embedding_requests": 50,
    "extraction": {
      "deferred_extracted": 0,
      "deferred_skipped_cap": 0,
      "deferred_failed": 0,
      "deferred_warnings": 0
    }
  },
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
    "pinned_min_relative_score": 0.15,
    "max_pinned_chunks": 4,
    "max_pinned_paths": 3,
    "path_entity_max_mentions": 50,
    "max_rounds": 3,
    "max_query_seconds": 20.0,
    "coverage_threshold": 0.8,
    "min_independent_sources": 1
  },
  "kb_stats": {
    "documents": 6119,
    "chunks": 6119,
    "entities": 35131,
    "facts": 2,
    "claims": 55,
    "evidence": 55,
    "contradictions": 0,
    "merge_proposals": 4003,
    "graph_nodes": 53543,
    "graph_edges": 119534
  },
  "index_seconds": 153.5,
  "python": "3.14.6",
  "platform": "Windows-11-10.0.26300-SP0",
  "timestamp": "2026-12-12T02:53:54.617317+00:00"
}
```

| system | R@2 | R@5 | AR@5 | MRR | nDCG@10 | R@1000fill | R@2000fill | ctx_recall | irrelevant_ratio | tokens_mean | latency_p50_ms | latency_p95_ms | abstain_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E0_vector | 0.6038 | 0.6913 | 0.385 | 0.9596 | 0.7494 | 0.695 | 0.7262 | 0.735 | 0.8506 | 1606.9 | 3.37 | 4.91 | 0.0 |
| E0h_hybrid | 0.6338 | 0.6987 | 0.39 | 0.95 | 0.7534 | 0.7037 | 0.7488 | 0.7325 | 0.8338 | 1396.4 | 11.32 | 18.87 | 0.0 |
| E1_graph_1hop | 0.565 | 0.6512 | 0.315 | 0.9274 | 0.7108 | 0.6675 | 0.715 | 0.7 | 0.7155 | 1165.6 | 61.8 | 1115.46 | 0.0 |
| E2_ppr | 0.5713 | 0.6863 | 0.37 | 0.9141 | 0.7251 | 0.6963 | 0.7425 | 0.7163 | 0.6237 | 794.2 | 211.41 | 271.25 | 0.0 |
| E3_query_aware_expansion | 0.5663 | 0.6913 | 0.385 | 0.9133 | 0.7319 | 0.7037 | 0.7525 | 0.7288 | 0.6471 | 884.8 | 210.2 | 477.79 | 0.0 |
| E4_multipath | 0.51 | 0.6863 | 0.375 | 0.8335 | 0.6932 | 0.7087 | 0.7475 | 0.7338 | 0.6601 | 910.0 | 290.1 | 950.96 | 0.0 |
| E5_completeness | 0.49 | 0.6713 | 0.365 | 0.8189 | 0.6775 | 0.6987 | 0.735 | 0.7238 | 0.7036 | 1059.3 | 307.86 | 2209.99 | 0.005 |
| E6_contradictions | 0.49 | 0.6713 | 0.365 | 0.8189 | 0.6775 | 0.6987 | 0.735 | 0.7238 | 0.7036 | 1059.3 | 248.72 | 2033.85 | 0.005 |

Paired bootstrap (5k resamples), delta = system − baseline. For irrelevant_ratio and tokens, negative is better (p is the probability the system is NOT higher):

- E0_vector vs E0h_hybrid (R@5): Δ=-0.0075, 95% CI [-0.0262, +0.0112], p=0.7928
- E0_vector vs E0h_hybrid (R@2000fill): Δ=-0.0225, 95% CI [-0.0437, -0.0025], p=0.9888
- E0_vector vs E0h_hybrid (irrelevant_ratio): Δ=+0.0168, 95% CI [+0.0090, +0.0244], p=0.0000
- E0_vector vs E0h_hybrid (tokens): Δ=+210.5700, 95% CI [+142.8100, +276.8950], p=0.0000
- E1_graph_1hop vs E0h_hybrid (R@5): Δ=-0.0475, 95% CI [-0.0737, -0.0225], p=1.0000
- E1_graph_1hop vs E0h_hybrid (R@2000fill): Δ=-0.0338, 95% CI [-0.0550, -0.0138], p=0.9998
- E1_graph_1hop vs E0h_hybrid (irrelevant_ratio): Δ=-0.1182, 95% CI [-0.1549, -0.0846], p=1.0000
- E1_graph_1hop vs E0h_hybrid (tokens): Δ=-230.7900, 95% CI [-327.1450, -135.8450], p=1.0000
- E2_ppr vs E0h_hybrid (R@5): Δ=-0.0125, 95% CI [-0.0288, +0.0025], p=0.9624
- E2_ppr vs E0h_hybrid (R@2000fill): Δ=-0.0063, 95% CI [-0.0250, +0.0112], p=0.7740
- E2_ppr vs E0h_hybrid (irrelevant_ratio): Δ=-0.2100, 95% CI [-0.2481, -0.1755], p=1.0000
- E2_ppr vs E0h_hybrid (tokens): Δ=-602.1250, 95% CI [-684.0050, -521.8250], p=1.0000
- E3_query_aware_expansion vs E0h_hybrid (R@5): Δ=-0.0075, 95% CI [-0.0262, +0.0125], p=0.7938
- E3_query_aware_expansion vs E0h_hybrid (R@2000fill): Δ=+0.0037, 95% CI [-0.0138, +0.0225], p=0.3834
- E3_query_aware_expansion vs E0h_hybrid (irrelevant_ratio): Δ=-0.1866, 95% CI [-0.2226, -0.1535], p=1.0000
- E3_query_aware_expansion vs E0h_hybrid (tokens): Δ=-511.5850, 95% CI [-594.6950, -427.3000], p=1.0000
- E4_multipath vs E0h_hybrid (R@5): Δ=-0.0125, 95% CI [-0.0325, +0.0075], p=0.9032
- E4_multipath vs E0h_hybrid (R@2000fill): Δ=-0.0013, 95% CI [-0.0213, +0.0187], p=0.5756
- E4_multipath vs E0h_hybrid (irrelevant_ratio): Δ=-0.1737, 95% CI [-0.2086, -0.1409], p=1.0000
- E4_multipath vs E0h_hybrid (tokens): Δ=-486.3600, 95% CI [-567.0550, -406.4250], p=1.0000
- E5_completeness vs E0h_hybrid (R@5): Δ=-0.0275, 95% CI [-0.0500, -0.0050], p=0.9938
- E5_completeness vs E0h_hybrid (R@2000fill): Δ=-0.0138, 95% CI [-0.0362, +0.0088], p=0.8976
- E5_completeness vs E0h_hybrid (irrelevant_ratio): Δ=-0.1302, 95% CI [-0.1621, -0.1003], p=1.0000
- E5_completeness vs E0h_hybrid (tokens): Δ=-337.0850, 95% CI [-425.8750, -246.4000], p=1.0000
- E6_contradictions vs E0h_hybrid (R@5): Δ=-0.0275, 95% CI [-0.0500, -0.0050], p=0.9938
- E6_contradictions vs E0h_hybrid (R@2000fill): Δ=-0.0138, 95% CI [-0.0362, +0.0088], p=0.8976
- E6_contradictions vs E0h_hybrid (irrelevant_ratio): Δ=-0.1302, 95% CI [-0.1621, -0.1003], p=1.0000
- E6_contradictions vs E0h_hybrid (tokens): Δ=-337.0850, 95% CI [-425.8750, -246.4000], p=1.0000
- E0_vector vs E2_ppr (R@5): Δ=+0.0050, 95% CI [-0.0138, +0.0250], p=0.3302
- E0_vector vs E2_ppr (R@2000fill): Δ=-0.0163, 95% CI [-0.0312, -0.0025], p=0.9898
- E0_vector vs E2_ppr (irrelevant_ratio): Δ=+0.2268, 95% CI [+0.1923, +0.2644], p=0.0000
- E0_vector vs E2_ppr (tokens): Δ=+812.6950, 95% CI [+722.0500, +903.0550], p=0.0000
- E0h_hybrid vs E2_ppr (R@5): Δ=+0.0125, 95% CI [-0.0025, +0.0288], p=0.0590
- E0h_hybrid vs E2_ppr (R@2000fill): Δ=+0.0063, 95% CI [-0.0112, +0.0250], p=0.2660
- E0h_hybrid vs E2_ppr (irrelevant_ratio): Δ=+0.2100, 95% CI [+0.1755, +0.2481], p=0.0000
- E0h_hybrid vs E2_ppr (tokens): Δ=+602.1250, 95% CI [+521.8250, +684.0050], p=0.0000
- E1_graph_1hop vs E2_ppr (R@5): Δ=-0.0350, 95% CI [-0.0587, -0.0125], p=0.9988
- E1_graph_1hop vs E2_ppr (R@2000fill): Δ=-0.0275, 95% CI [-0.0450, -0.0112], p=0.9998
- E1_graph_1hop vs E2_ppr (irrelevant_ratio): Δ=+0.0918, 95% CI [+0.0682, +0.1181], p=0.0000
- E1_graph_1hop vs E2_ppr (tokens): Δ=+371.3350, 95% CI [+296.7400, +453.7800], p=0.0000
- E3_query_aware_expansion vs E2_ppr (R@5): Δ=+0.0050, 95% CI [-0.0075, +0.0187], p=0.2582
- E3_query_aware_expansion vs E2_ppr (R@2000fill): Δ=+0.0100, 95% CI [+0.0000, +0.0225], p=0.0364
- E3_query_aware_expansion vs E2_ppr (irrelevant_ratio): Δ=+0.0234, 95% CI [+0.0113, +0.0381], p=0.0000
- E3_query_aware_expansion vs E2_ppr (tokens): Δ=+90.5400, 95% CI [+57.0600, +130.4050], p=0.0000
- E4_multipath vs E2_ppr (R@5): Δ=+0.0000, 95% CI [-0.0175, +0.0175], p=0.5258
- E4_multipath vs E2_ppr (R@2000fill): Δ=+0.0050, 95% CI [-0.0063, +0.0163], p=0.2214
- E4_multipath vs E2_ppr (irrelevant_ratio): Δ=+0.0363, 95% CI [+0.0213, +0.0538], p=0.0000
- E4_multipath vs E2_ppr (tokens): Δ=+115.7650, 95% CI [+78.2750, +158.0300], p=0.0000
- E5_completeness vs E2_ppr (R@5): Δ=-0.0150, 95% CI [-0.0362, +0.0075], p=0.9226
- E5_completeness vs E2_ppr (R@2000fill): Δ=-0.0075, 95% CI [-0.0238, +0.0075], p=0.8440
- E5_completeness vs E2_ppr (irrelevant_ratio): Δ=+0.0798, 95% CI [+0.0554, +0.1064], p=0.0000
- E5_completeness vs E2_ppr (tokens): Δ=+265.0400, 95% CI [+188.4900, +345.0000], p=0.0000
- E6_contradictions vs E2_ppr (R@5): Δ=-0.0150, 95% CI [-0.0362, +0.0075], p=0.9226
- E6_contradictions vs E2_ppr (R@2000fill): Δ=-0.0075, 95% CI [-0.0238, +0.0075], p=0.8440
- E6_contradictions vs E2_ppr (irrelevant_ratio): Δ=+0.0798, 95% CI [+0.0554, +0.1064], p=0.0000
- E6_contradictions vs E2_ppr (tokens): Δ=+265.0400, 95% CI [+188.4900, +345.0000], p=0.0000
