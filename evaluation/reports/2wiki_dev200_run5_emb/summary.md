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
      "hits": 29789,
      "misses": 19115
    },
    "embedding_requests": 277,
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
    "entities": 34460,
    "facts": 2,
    "claims": 55,
    "evidence": 55,
    "contradictions": 0,
    "merge_proposals": 1879,
    "graph_nodes": 52872,
    "graph_edges": 134836
  },
  "index_seconds": 396.7,
  "python": "3.14.6",
  "platform": "Windows-11-10.0.26300-SP0",
  "timestamp": "2026-12-12T02:43:19.415791+00:00"
}
```

| system | R@2 | R@5 | AR@5 | MRR | nDCG@10 | R@1000fill | R@2000fill | ctx_recall | irrelevant_ratio | tokens_mean | latency_p50_ms | latency_p95_ms | abstain_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E0_vector | 0.6038 | 0.6913 | 0.385 | 0.9596 | 0.7494 | 0.695 | 0.7262 | 0.735 | 0.8506 | 1606.9 | 423.71 | 632.73 | 0.0 |
| E0h_hybrid | 0.6338 | 0.6987 | 0.39 | 0.95 | 0.7534 | 0.7037 | 0.7488 | 0.7325 | 0.8338 | 1396.4 | 23.0 | 62.67 | 0.0 |
| E1_graph_1hop | 0.5687 | 0.6412 | 0.295 | 0.9262 | 0.7041 | 0.6475 | 0.7113 | 0.6887 | 0.8254 | 1483.4 | 2257.73 | 6795.72 | 0.0 |
| E2_ppr | 0.555 | 0.68 | 0.36 | 0.9003 | 0.7159 | 0.6987 | 0.7425 | 0.7163 | 0.6304 | 801.3 | 156.34 | 368.79 | 0.0 |
| E3_query_aware_expansion | 0.5575 | 0.6887 | 0.375 | 0.9032 | 0.722 | 0.7125 | 0.7462 | 0.7288 | 0.6706 | 945.4 | 325.11 | 979.51 | 0.0 |
| E4_multipath | 0.47 | 0.6813 | 0.37 | 0.8029 | 0.6677 | 0.7025 | 0.7438 | 0.7312 | 0.6961 | 977.2 | 822.48 | 2756.7 | 0.0 |
| E5_completeness | 0.3987 | 0.6288 | 0.31 | 0.7522 | 0.6215 | 0.6512 | 0.7175 | 0.7225 | 0.8049 | 1591.2 | 794.55 | 3498.03 | 0.0 |
| E6_contradictions | 0.3987 | 0.6288 | 0.31 | 0.7522 | 0.6215 | 0.6512 | 0.7175 | 0.7225 | 0.8049 | 1591.2 | 857.96 | 2752.78 | 0.0 |

Paired bootstrap (5k resamples), delta = system − baseline. For irrelevant_ratio and tokens, negative is better (p is the probability the system is NOT higher):

- E0_vector vs E0h_hybrid (R@5): Δ=-0.0075, 95% CI [-0.0262, +0.0112], p=0.7928
- E0_vector vs E0h_hybrid (R@2000fill): Δ=-0.0225, 95% CI [-0.0437, -0.0025], p=0.9888
- E0_vector vs E0h_hybrid (irrelevant_ratio): Δ=+0.0168, 95% CI [+0.0090, +0.0244], p=0.0000
- E0_vector vs E0h_hybrid (tokens): Δ=+210.5700, 95% CI [+142.8100, +276.8950], p=0.0000
- E1_graph_1hop vs E0h_hybrid (R@5): Δ=-0.0575, 95% CI [-0.0838, -0.0325], p=1.0000
- E1_graph_1hop vs E0h_hybrid (R@2000fill): Δ=-0.0375, 95% CI [-0.0587, -0.0175], p=0.9998
- E1_graph_1hop vs E0h_hybrid (irrelevant_ratio): Δ=-0.0083, 95% CI [-0.0328, +0.0142], p=0.7472
- E1_graph_1hop vs E0h_hybrid (tokens): Δ=+87.0550, 95% CI [+9.5200, +167.6200], p=0.0150
- E2_ppr vs E0h_hybrid (R@5): Δ=-0.0187, 95% CI [-0.0362, -0.0025], p=0.9906
- E2_ppr vs E0h_hybrid (R@2000fill): Δ=-0.0063, 95% CI [-0.0250, +0.0112], p=0.7740
- E2_ppr vs E0h_hybrid (irrelevant_ratio): Δ=-0.2034, 95% CI [-0.2407, -0.1683], p=1.0000
- E2_ppr vs E0h_hybrid (tokens): Δ=-595.0350, 95% CI [-674.4250, -514.5550], p=1.0000
- E3_query_aware_expansion vs E0h_hybrid (R@5): Δ=-0.0100, 95% CI [-0.0275, +0.0063], p=0.8908
- E3_query_aware_expansion vs E0h_hybrid (R@2000fill): Δ=-0.0025, 95% CI [-0.0200, +0.0150], p=0.6470
- E3_query_aware_expansion vs E0h_hybrid (irrelevant_ratio): Δ=-0.1632, 95% CI [-0.1985, -0.1306], p=1.0000
- E3_query_aware_expansion vs E0h_hybrid (tokens): Δ=-451.0000, 95% CI [-535.6900, -366.2500], p=1.0000
- E4_multipath vs E0h_hybrid (R@5): Δ=-0.0175, 95% CI [-0.0400, +0.0050], p=0.9494
- E4_multipath vs E0h_hybrid (R@2000fill): Δ=-0.0050, 95% CI [-0.0238, +0.0138], p=0.7284
- E4_multipath vs E0h_hybrid (irrelevant_ratio): Δ=-0.1377, 95% CI [-0.1693, -0.1086], p=1.0000
- E4_multipath vs E0h_hybrid (tokens): Δ=-419.1250, 95% CI [-500.0250, -338.2450], p=1.0000
- E5_completeness vs E0h_hybrid (R@5): Δ=-0.0700, 95% CI [-0.1000, -0.0413], p=1.0000
- E5_completeness vs E0h_hybrid (R@2000fill): Δ=-0.0312, 95% CI [-0.0537, -0.0100], p=0.9986
- E5_completeness vs E0h_hybrid (irrelevant_ratio): Δ=-0.0289, 95% CI [-0.0558, -0.0040], p=0.9872
- E5_completeness vs E0h_hybrid (tokens): Δ=+194.8150, 95% CI [+77.6050, +310.3750], p=0.0012
- E6_contradictions vs E0h_hybrid (R@5): Δ=-0.0700, 95% CI [-0.1000, -0.0413], p=1.0000
- E6_contradictions vs E0h_hybrid (R@2000fill): Δ=-0.0312, 95% CI [-0.0537, -0.0100], p=0.9986
- E6_contradictions vs E0h_hybrid (irrelevant_ratio): Δ=-0.0289, 95% CI [-0.0558, -0.0040], p=0.9872
- E6_contradictions vs E0h_hybrid (tokens): Δ=+194.8150, 95% CI [+77.6050, +310.3750], p=0.0012
- E0_vector vs E2_ppr (R@5): Δ=+0.0112, 95% CI [-0.0088, +0.0325], p=0.1444
- E0_vector vs E2_ppr (R@2000fill): Δ=-0.0163, 95% CI [-0.0312, -0.0025], p=0.9898
- E0_vector vs E2_ppr (irrelevant_ratio): Δ=+0.2202, 95% CI [+0.1859, +0.2570], p=0.0000
- E0_vector vs E2_ppr (tokens): Δ=+805.6050, 95% CI [+712.4350, +893.1100], p=0.0000
- E0h_hybrid vs E2_ppr (R@5): Δ=+0.0187, 95% CI [+0.0025, +0.0362], p=0.0156
- E0h_hybrid vs E2_ppr (R@2000fill): Δ=+0.0063, 95% CI [-0.0112, +0.0250], p=0.2660
- E0h_hybrid vs E2_ppr (irrelevant_ratio): Δ=+0.2034, 95% CI [+0.1683, +0.2407], p=0.0000
- E0h_hybrid vs E2_ppr (tokens): Δ=+595.0350, 95% CI [+514.5550, +674.4250], p=0.0000
- E1_graph_1hop vs E2_ppr (R@5): Δ=-0.0387, 95% CI [-0.0612, -0.0163], p=0.9998
- E1_graph_1hop vs E2_ppr (R@2000fill): Δ=-0.0312, 95% CI [-0.0500, -0.0150], p=1.0000
- E1_graph_1hop vs E2_ppr (irrelevant_ratio): Δ=+0.1951, 95% CI [+0.1639, +0.2291], p=0.0000
- E1_graph_1hop vs E2_ppr (tokens): Δ=+682.0900, 95% CI [+600.8150, +769.3100], p=0.0000
- E3_query_aware_expansion vs E2_ppr (R@5): Δ=+0.0088, 95% CI [-0.0013, +0.0213], p=0.0690
- E3_query_aware_expansion vs E2_ppr (R@2000fill): Δ=+0.0037, 95% CI [-0.0063, +0.0150], p=0.2874
- E3_query_aware_expansion vs E2_ppr (irrelevant_ratio): Δ=+0.0402, 95% CI [+0.0241, +0.0597], p=0.0000
- E3_query_aware_expansion vs E2_ppr (tokens): Δ=+144.0350, 95% CI [+99.3700, +196.6800], p=0.0000
- E4_multipath vs E2_ppr (R@5): Δ=+0.0013, 95% CI [-0.0138, +0.0175], p=0.4720
- E4_multipath vs E2_ppr (R@2000fill): Δ=+0.0013, 95% CI [-0.0100, +0.0125], p=0.4656
- E4_multipath vs E2_ppr (irrelevant_ratio): Δ=+0.0657, 95% CI [+0.0457, +0.0880], p=0.0000
- E4_multipath vs E2_ppr (tokens): Δ=+175.9100, 95% CI [+131.2700, +228.2700], p=0.0000
- E5_completeness vs E2_ppr (R@5): Δ=-0.0512, 95% CI [-0.0762, -0.0262], p=1.0000
- E5_completeness vs E2_ppr (R@2000fill): Δ=-0.0250, 95% CI [-0.0437, -0.0063], p=0.9976
- E5_completeness vs E2_ppr (irrelevant_ratio): Δ=+0.1745, 95% CI [+0.1421, +0.2095], p=0.0000
- E5_completeness vs E2_ppr (tokens): Δ=+789.8500, 95% CI [+669.0350, +908.7950], p=0.0000
- E6_contradictions vs E2_ppr (R@5): Δ=-0.0512, 95% CI [-0.0762, -0.0262], p=1.0000
- E6_contradictions vs E2_ppr (R@2000fill): Δ=-0.0250, 95% CI [-0.0437, -0.0063], p=0.9976
- E6_contradictions vs E2_ppr (irrelevant_ratio): Δ=+0.1745, 95% CI [+0.1421, +0.2095], p=0.0000
- E6_contradictions vs E2_ppr (tokens): Δ=+789.8500, 95% CI [+669.0350, +908.7950], p=0.0000
