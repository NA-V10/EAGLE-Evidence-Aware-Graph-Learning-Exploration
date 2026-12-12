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
  "index_seconds": 43.4,
  "python": "3.14.6",
  "platform": "Windows-11-10.0.26300-SP0",
  "timestamp": "2026-12-11T16:31:02.178749+00:00"
}
```

| system | R@2 | R@5 | AR@5 | MRR | nDCG@10 | R@1000fill | R@2000fill | ctx_recall | irrelevant_ratio | tokens_mean | latency_p50_ms | latency_p95_ms | abstain_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E0_vector | 0.3438 | 0.4263 | 0.14 | 0.6671 | 0.468 | 0.4763 | 0.5375 | 0.5038 | 0.8881 | 1286.3 | 1.61 | 1.9 | 0.0 |
| E0h_hybrid | 0.4788 | 0.585 | 0.25 | 0.8535 | 0.6324 | 0.6238 | 0.6787 | 0.6512 | 0.8486 | 1247.0 | 7.66 | 13.26 | 0.0 |
| E1_graph_1hop | 0.4688 | 0.5837 | 0.23 | 0.8398 | 0.6262 | 0.6062 | 0.6675 | 0.6462 | 0.8389 | 1350.5 | 678.26 | 1656.11 | 0.0 |
| E2_ppr | 0.5 | 0.6462 | 0.31 | 0.8752 | 0.6757 | 0.6737 | 0.7063 | 0.6663 | 0.6451 | 827.2 | 186.4 | 231.75 | 0.0 |
| E3_query_aware_expansion | 0.5088 | 0.6212 | 0.28 | 0.8778 | 0.6698 | 0.6512 | 0.7075 | 0.6725 | 0.6596 | 884.5 | 374.0 | 675.36 | 0.0 |
| E4_multipath | 0.415 | 0.5988 | 0.27 | 0.7776 | 0.6136 | 0.6475 | 0.7075 | 0.67 | 0.71 | 910.1 | 728.94 | 1480.88 | 0.0 |
| E5_completeness | 0.3762 | 0.5925 | 0.255 | 0.7441 | 0.6016 | 0.6362 | 0.7025 | 0.6963 | 0.8142 | 1459.0 | 932.1 | 3939.76 | 0.0 |
| E6_contradictions | 0.3762 | 0.5925 | 0.255 | 0.7441 | 0.6016 | 0.6362 | 0.7025 | 0.6963 | 0.8142 | 1459.0 | 765.9 | 3462.05 | 0.0 |

Paired bootstrap (5k resamples), delta = system − baseline. For irrelevant_ratio and tokens, negative is better (p is the probability the system is NOT higher):

- E0_vector vs E0h_hybrid (R@5): Δ=-0.1588, 95% CI [-0.1963, -0.1250], p=1.0000
- E0_vector vs E0h_hybrid (R@2000fill): Δ=-0.1412, 95% CI [-0.1750, -0.1087], p=1.0000
- E0_vector vs E0h_hybrid (irrelevant_ratio): Δ=+0.0394, 95% CI [+0.0277, +0.0516], p=0.0000
- E0_vector vs E0h_hybrid (tokens): Δ=+39.3150, 95% CI [-17.5500, +96.4500], p=0.0888
- E1_graph_1hop vs E0h_hybrid (R@5): Δ=-0.0013, 95% CI [-0.0338, +0.0312], p=0.5422
- E1_graph_1hop vs E0h_hybrid (R@2000fill): Δ=-0.0112, 95% CI [-0.0338, +0.0112], p=0.8414
- E1_graph_1hop vs E0h_hybrid (irrelevant_ratio): Δ=-0.0097, 95% CI [-0.0290, +0.0073], p=0.8622
- E1_graph_1hop vs E0h_hybrid (tokens): Δ=+103.5050, 95% CI [+45.0850, +163.2150], p=0.0002
- E2_ppr vs E0h_hybrid (R@5): Δ=+0.0612, 95% CI [+0.0312, +0.0925], p=0.0000
- E2_ppr vs E0h_hybrid (R@2000fill): Δ=+0.0275, 95% CI [+0.0075, +0.0488], p=0.0054
- E2_ppr vs E0h_hybrid (irrelevant_ratio): Δ=-0.2036, 95% CI [-0.2416, -0.1667], p=1.0000
- E2_ppr vs E0h_hybrid (tokens): Δ=-419.7850, 95% CI [-491.3400, -349.1350], p=1.0000
- E3_query_aware_expansion vs E0h_hybrid (R@5): Δ=+0.0362, 95% CI [+0.0063, +0.0663], p=0.0088
- E3_query_aware_expansion vs E0h_hybrid (R@2000fill): Δ=+0.0288, 95% CI [+0.0075, +0.0512], p=0.0054
- E3_query_aware_expansion vs E0h_hybrid (irrelevant_ratio): Δ=-0.1890, 95% CI [-0.2278, -0.1523], p=1.0000
- E3_query_aware_expansion vs E0h_hybrid (tokens): Δ=-362.5450, 95% CI [-439.3500, -288.8400], p=1.0000
- E4_multipath vs E0h_hybrid (R@5): Δ=+0.0138, 95% CI [-0.0200, +0.0500], p=0.2164
- E4_multipath vs E0h_hybrid (R@2000fill): Δ=+0.0288, 95% CI [+0.0050, +0.0537], p=0.0104
- E4_multipath vs E0h_hybrid (irrelevant_ratio): Δ=-0.1386, 95% CI [-0.1693, -0.1103], p=1.0000
- E4_multipath vs E0h_hybrid (tokens): Δ=-336.9200, 95% CI [-408.8600, -268.2150], p=1.0000
- E5_completeness vs E0h_hybrid (R@5): Δ=+0.0075, 95% CI [-0.0288, +0.0450], p=0.3582
- E5_completeness vs E0h_hybrid (R@2000fill): Δ=+0.0238, 95% CI [+0.0013, +0.0475], p=0.0194
- E5_completeness vs E0h_hybrid (irrelevant_ratio): Δ=-0.0345, 95% CI [-0.0566, -0.0142], p=1.0000
- E5_completeness vs E0h_hybrid (tokens): Δ=+212.0000, 95% CI [+106.1500, +320.8850], p=0.0000
- E6_contradictions vs E0h_hybrid (R@5): Δ=+0.0075, 95% CI [-0.0288, +0.0450], p=0.3582
- E6_contradictions vs E0h_hybrid (R@2000fill): Δ=+0.0238, 95% CI [+0.0013, +0.0475], p=0.0194
- E6_contradictions vs E0h_hybrid (irrelevant_ratio): Δ=-0.0345, 95% CI [-0.0566, -0.0142], p=1.0000
- E6_contradictions vs E0h_hybrid (tokens): Δ=+212.0000, 95% CI [+106.1500, +320.8850], p=0.0000
- E0_vector vs E2_ppr (R@5): Δ=-0.2200, 95% CI [-0.2600, -0.1812], p=1.0000
- E0_vector vs E2_ppr (R@2000fill): Δ=-0.1688, 95% CI [-0.2050, -0.1350], p=1.0000
- E0_vector vs E2_ppr (irrelevant_ratio): Δ=+0.2430, 95% CI [+0.2058, +0.2816], p=0.0000
- E0_vector vs E2_ppr (tokens): Δ=+459.1000, 95% CI [+380.8700, +538.9800], p=0.0000
- E0h_hybrid vs E2_ppr (R@5): Δ=-0.0612, 95% CI [-0.0925, -0.0312], p=1.0000
- E0h_hybrid vs E2_ppr (R@2000fill): Δ=-0.0275, 95% CI [-0.0488, -0.0075], p=0.9966
- E0h_hybrid vs E2_ppr (irrelevant_ratio): Δ=+0.2036, 95% CI [+0.1667, +0.2416], p=0.0000
- E0h_hybrid vs E2_ppr (tokens): Δ=+419.7850, 95% CI [+349.1350, +491.3400], p=0.0000
- E1_graph_1hop vs E2_ppr (R@5): Δ=-0.0625, 95% CI [-0.0875, -0.0400], p=1.0000
- E1_graph_1hop vs E2_ppr (R@2000fill): Δ=-0.0387, 95% CI [-0.0575, -0.0200], p=1.0000
- E1_graph_1hop vs E2_ppr (irrelevant_ratio): Δ=+0.1938, 95% CI [+0.1578, +0.2327], p=0.0000
- E1_graph_1hop vs E2_ppr (tokens): Δ=+523.2900, 95% CI [+450.1400, +600.8700], p=0.0000
- E3_query_aware_expansion vs E2_ppr (R@5): Δ=-0.0250, 95% CI [-0.0425, -0.0088], p=0.9992
- E3_query_aware_expansion vs E2_ppr (R@2000fill): Δ=+0.0013, 95% CI [-0.0100, +0.0138], p=0.4718
- E3_query_aware_expansion vs E2_ppr (irrelevant_ratio): Δ=+0.0146, 95% CI [-0.0001, +0.0297], p=0.0256
- E3_query_aware_expansion vs E2_ppr (tokens): Δ=+57.2400, 95% CI [+21.2700, +95.1550], p=0.0014
- E4_multipath vs E2_ppr (R@5): Δ=-0.0475, 95% CI [-0.0712, -0.0262], p=1.0000
- E4_multipath vs E2_ppr (R@2000fill): Δ=+0.0013, 95% CI [-0.0125, +0.0150], p=0.4730
- E4_multipath vs E2_ppr (irrelevant_ratio): Δ=+0.0650, 95% CI [+0.0404, +0.0910], p=0.0000
- E4_multipath vs E2_ppr (tokens): Δ=+82.8650, 95% CI [+46.1050, +121.7100], p=0.0000
- E5_completeness vs E2_ppr (R@5): Δ=-0.0537, 95% CI [-0.0800, -0.0275], p=1.0000
- E5_completeness vs E2_ppr (R@2000fill): Δ=-0.0037, 95% CI [-0.0200, +0.0138], p=0.6926
- E5_completeness vs E2_ppr (irrelevant_ratio): Δ=+0.1691, 95% CI [+0.1315, +0.2081], p=0.0000
- E5_completeness vs E2_ppr (tokens): Δ=+631.7850, 95% CI [+520.4650, +748.6500], p=0.0000
- E6_contradictions vs E2_ppr (R@5): Δ=-0.0537, 95% CI [-0.0800, -0.0275], p=1.0000
- E6_contradictions vs E2_ppr (R@2000fill): Δ=-0.0037, 95% CI [-0.0200, +0.0138], p=0.6926
- E6_contradictions vs E2_ppr (irrelevant_ratio): Δ=+0.1691, 95% CI [+0.1315, +0.2081], p=0.0000
- E6_contradictions vs E2_ppr (tokens): Δ=+631.7850, 95% CI [+520.4650, +748.6500], p=0.0000
