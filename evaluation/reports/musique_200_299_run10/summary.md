# EAGLE retrieval experiment — musique.json

```
{
  "dataset": "data/hipporag2/musique.json",
  "n_queries": 100,
  "offset": 200,
  "eagle_version": "0.1.0",
  "embedder": "openai_compatible:text-embedding-3-small-1536",
  "text_extractors": [
    "pattern@1",
    "mention@1"
  ],
  "models": {
    "embedder": "openai_compatible:text-embedding-3-small-1536",
    "embedding_cache": {
      "hits": 97167,
      "misses": 299
    },
    "embedding_requests": 299,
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
      "hybrid": 0.6,
      "ppr": 0.2,
      "expansion": 0.3,
      "one_hop": 0.2,
      "hop": 0.9,
      "step": 1.5,
      "pick": 3.0,
      "boost": 1.0
    },
    "min_relative_score": 0.35,
    "pinned_min_relative_score": 0.15,
    "max_pinned_chunks": 4,
    "max_pinned_paths": 3,
    "path_entity_max_mentions": 50,
    "hop_start_passages": 1,
    "hop_fanout": 2,
    "hop_max_gap": 80,
    "split_max_steps": 4,
    "split_read_passages": 6,
    "split_read_batches": 2,
    "split_pick": 12,
    "max_rounds": 1,
    "max_query_seconds": 20.0,
    "coverage_threshold": 0.8,
    "min_independent_sources": 1
  },
  "kb_stats": {
    "documents": 11656,
    "chunks": 11656,
    "entities": 63960,
    "facts": 21,
    "claims": 145,
    "evidence": 160,
    "contradictions": 0,
    "merge_proposals": 8271,
    "graph_nodes": 99073,
    "graph_edges": 311207
  },
  "index_seconds": 136.8,
  "python": "3.14.6",
  "platform": "Windows-11-10.0.26300-SP0",
  "timestamp": "2026-12-12T06:33:42.737625+00:00",
  "question_splitting": {
    "cap_inr": 25.0,
    "spent_this_run_inr": 9.139,
    "spent_total_inr": 23.574,
    "llm_calls": 938,
    "cached": 395,
    "fallbacks": 0
  }
}
```

| system | R@2 | R@5 | AR@5 | MRR | nDCG@10 | R@1000fill | R@2000fill | ctx_recall | irrelevant_ratio | tokens_mean | latency_p50_ms | latency_p95_ms | abstain_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E0_vector | 0.3967 | 0.5183 | 0.18 | 0.7594 | 0.571 | 0.565 | 0.6558 | 0.6392 | 0.8876 | 1572.9 | 418.0 | 787.09 | 0.0 |
| E0h_hybrid | 0.3892 | 0.4783 | 0.15 | 0.7325 | 0.5477 | 0.5267 | 0.6533 | 0.6333 | 0.883 | 1486.1 | 13.25 | 32.31 | 0.0 |
| E7_hops | 0.3083 | 0.515 | 0.17 | 0.6932 | 0.5394 | 0.5758 | 0.6858 | 0.6567 | 0.8439 | 1418.3 | 442.38 | 1001.49 | 0.1 |
| E0p_hybrid_llm_pick | 0.5558 | 0.6317 | 0.29 | 0.9204 | 0.699 | 0.6367 | 0.68 | 0.5892 | 0.2516 | 287.2 | 2156.61 | 3656.39 | 0.0 |
| E8_question_splitting | 0.5208 | 0.74 | 0.51 | 0.8493 | 0.7429 | 0.7817 | 0.84 | 0.7417 | 0.5217 | 613.5 | 6611.36 | 11788.81 | 0.11 |
| E9_splitting_final_pick | 0.6325 | 0.7842 | 0.57 | 0.9095 | 0.7957 | 0.79 | 0.84 | 0.7592 | 0.2514 | 347.3 | 2330.98 | 3970.47 | 0.12 |

Paired bootstrap (5k resamples), delta = system − baseline. For irrelevant_ratio and tokens, negative is better (p is the probability the system is NOT higher):

- E0h_hybrid vs E0_vector (R@2): Δ=-0.0075, 95% CI [-0.0575, +0.0425], p=0.6044
- E0h_hybrid vs E0_vector (R@5): Δ=-0.0400, 95% CI [-0.0842, +0.0042], p=0.9622
- E0h_hybrid vs E0_vector (MRR): Δ=-0.0269, 95% CI [-0.0861, +0.0308], p=0.8194
- E0h_hybrid vs E0_vector (R@2000fill): Δ=-0.0025, 95% CI [-0.0533, +0.0450], p=0.5358
- E0h_hybrid vs E0_vector (ctx_recall): Δ=-0.0058, 95% CI [-0.0567, +0.0408], p=0.5828
- E0h_hybrid vs E0_vector (irrelevant_ratio): Δ=-0.0046, 95% CI [-0.0146, +0.0058], p=0.8046
- E0h_hybrid vs E0_vector (tokens): Δ=-86.7900, 95% CI [-134.1600, -37.1500], p=1.0000
- E7_hops vs E0_vector (R@2): Δ=-0.0883, 95% CI [-0.1508, -0.0258], p=0.9976
- E7_hops vs E0_vector (R@5): Δ=-0.0033, 95% CI [-0.0467, +0.0408], p=0.5650
- E7_hops vs E0_vector (MRR): Δ=-0.0662, 95% CI [-0.1445, +0.0124], p=0.9470
- E7_hops vs E0_vector (R@2000fill): Δ=+0.0300, 95% CI [-0.0083, +0.0692], p=0.0652
- E7_hops vs E0_vector (ctx_recall): Δ=+0.0175, 95% CI [-0.0225, +0.0575], p=0.1892
- E7_hops vs E0_vector (irrelevant_ratio): Δ=-0.0437, 95% CI [-0.0745, -0.0171], p=1.0000
- E7_hops vs E0_vector (tokens): Δ=-154.5300, 95% CI [-220.3200, -89.6800], p=1.0000
- E0p_hybrid_llm_pick vs E0_vector (R@2): Δ=+0.1592, 95% CI [+0.1050, +0.2150], p=0.0000
- E0p_hybrid_llm_pick vs E0_vector (R@5): Δ=+0.1133, 95% CI [+0.0592, +0.1692], p=0.0000
- E0p_hybrid_llm_pick vs E0_vector (MRR): Δ=+0.1610, 95% CI [+0.0927, +0.2296], p=0.0000
- E0p_hybrid_llm_pick vs E0_vector (R@2000fill): Δ=+0.0242, 95% CI [-0.0292, +0.0742], p=0.1842
- E0p_hybrid_llm_pick vs E0_vector (ctx_recall): Δ=-0.0500, 95% CI [-0.1058, +0.0067], p=0.9578
- E0p_hybrid_llm_pick vs E0_vector (irrelevant_ratio): Δ=-0.6360, 95% CI [-0.6994, -0.5684], p=1.0000
- E0p_hybrid_llm_pick vs E0_vector (tokens): Δ=-1285.6100, 95% CI [-1367.2800, -1197.8900], p=1.0000
- E8_question_splitting vs E0_vector (R@2): Δ=+0.1242, 95% CI [+0.0525, +0.1967], p=0.0002
- E8_question_splitting vs E0_vector (R@5): Δ=+0.2217, 95% CI [+0.1658, +0.2775], p=0.0000
- E8_question_splitting vs E0_vector (MRR): Δ=+0.0899, 95% CI [+0.0221, +0.1611], p=0.0034
- E8_question_splitting vs E0_vector (R@2000fill): Δ=+0.1842, 95% CI [+0.1342, +0.2342], p=0.0000
- E8_question_splitting vs E0_vector (ctx_recall): Δ=+0.1025, 95% CI [+0.0408, +0.1608], p=0.0002
- E8_question_splitting vs E0_vector (irrelevant_ratio): Δ=-0.3659, 95% CI [-0.4245, -0.3092], p=1.0000
- E8_question_splitting vs E0_vector (tokens): Δ=-959.3200, 95% CI [-1042.4800, -870.4600], p=1.0000
- E9_splitting_final_pick vs E0_vector (R@2): Δ=+0.2358, 95% CI [+0.1817, +0.2933], p=0.0000
- E9_splitting_final_pick vs E0_vector (R@5): Δ=+0.2658, 95% CI [+0.2125, +0.3208], p=0.0000
- E9_splitting_final_pick vs E0_vector (MRR): Δ=+0.1501, 95% CI [+0.0890, +0.2127], p=0.0000
- E9_splitting_final_pick vs E0_vector (R@2000fill): Δ=+0.1842, 95% CI [+0.1342, +0.2342], p=0.0000
- E9_splitting_final_pick vs E0_vector (ctx_recall): Δ=+0.1200, 95% CI [+0.0575, +0.1800], p=0.0000
- E9_splitting_final_pick vs E0_vector (irrelevant_ratio): Δ=-0.6362, 95% CI [-0.6968, -0.5725], p=1.0000
- E9_splitting_final_pick vs E0_vector (tokens): Δ=-1225.5900, 95% CI [-1293.6400, -1155.0400], p=1.0000
- E0_vector vs E0p_hybrid_llm_pick (R@2): Δ=-0.1592, 95% CI [-0.2150, -0.1050], p=1.0000
- E0_vector vs E0p_hybrid_llm_pick (R@5): Δ=-0.1133, 95% CI [-0.1692, -0.0592], p=1.0000
- E0_vector vs E0p_hybrid_llm_pick (MRR): Δ=-0.1610, 95% CI [-0.2296, -0.0927], p=1.0000
- E0_vector vs E0p_hybrid_llm_pick (R@2000fill): Δ=-0.0242, 95% CI [-0.0742, +0.0292], p=0.8164
- E0_vector vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.0500, 95% CI [-0.0067, +0.1058], p=0.0424
- E0_vector vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.6360, 95% CI [+0.5684, +0.6994], p=0.0000
- E0_vector vs E0p_hybrid_llm_pick (tokens): Δ=+1285.6100, 95% CI [+1197.8900, +1367.2800], p=0.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (R@2): Δ=-0.1667, 95% CI [-0.2200, -0.1125], p=1.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (R@5): Δ=-0.1533, 95% CI [-0.1992, -0.1100], p=1.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (MRR): Δ=-0.1879, 95% CI [-0.2548, -0.1239], p=1.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (R@2000fill): Δ=-0.0267, 95% CI [-0.0500, -0.0067], p=1.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.0442, 95% CI [+0.0000, +0.0883], p=0.0242
- E0h_hybrid vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.6314, 95% CI [+0.5662, +0.6937], p=0.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (tokens): Δ=+1198.8200, 95% CI [+1115.5800, +1277.4100], p=0.0000
- E7_hops vs E0p_hybrid_llm_pick (R@2): Δ=-0.2475, 95% CI [-0.3067, -0.1900], p=1.0000
- E7_hops vs E0p_hybrid_llm_pick (R@5): Δ=-0.1167, 95% CI [-0.1650, -0.0700], p=1.0000
- E7_hops vs E0p_hybrid_llm_pick (MRR): Δ=-0.2271, 95% CI [-0.3015, -0.1537], p=1.0000
- E7_hops vs E0p_hybrid_llm_pick (R@2000fill): Δ=+0.0058, 95% CI [-0.0325, +0.0442], p=0.3804
- E7_hops vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.0675, 95% CI [+0.0225, +0.1142], p=0.0018
- E7_hops vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.5923, 95% CI [+0.5199, +0.6626], p=0.0000
- E7_hops vs E0p_hybrid_llm_pick (tokens): Δ=+1131.0800, 95% CI [+1028.9200, +1228.9300], p=0.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (R@2): Δ=-0.0350, 95% CI [-0.0967, +0.0292], p=0.8558
- E8_question_splitting vs E0p_hybrid_llm_pick (R@5): Δ=+0.1083, 95% CI [+0.0517, +0.1642], p=0.0002
- E8_question_splitting vs E0p_hybrid_llm_pick (MRR): Δ=-0.0711, 95% CI [-0.1309, -0.0163], p=0.9940
- E8_question_splitting vs E0p_hybrid_llm_pick (R@2000fill): Δ=+0.1600, 95% CI [+0.1092, +0.2117], p=0.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.1525, 95% CI [+0.0917, +0.2108], p=0.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.2701, 95% CI [+0.1919, +0.3480], p=0.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (tokens): Δ=+326.2900, 95% CI [+235.1600, +421.7400], p=0.0000
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (R@2): Δ=+0.0767, 95% CI [+0.0225, +0.1300], p=0.0026
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (R@5): Δ=+0.1525, 95% CI [+0.1008, +0.2067], p=0.0000
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (MRR): Δ=-0.0109, 95% CI [-0.0607, +0.0378], p=0.6576
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (R@2000fill): Δ=+0.1600, 95% CI [+0.1092, +0.2117], p=0.0000
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.1700, 95% CI [+0.1175, +0.2250], p=0.0000
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=-0.0002, 95% CI [-0.0690, +0.0668], p=0.5042
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (tokens): Δ=+60.0200, 95% CI [+4.7900, +116.7900], p=0.0148
- E0_vector vs E8_question_splitting (R@2): Δ=-0.1242, 95% CI [-0.1967, -0.0525], p=0.9998
- E0_vector vs E8_question_splitting (R@5): Δ=-0.2217, 95% CI [-0.2775, -0.1658], p=1.0000
- E0_vector vs E8_question_splitting (MRR): Δ=-0.0899, 95% CI [-0.1611, -0.0221], p=0.9966
- E0_vector vs E8_question_splitting (R@2000fill): Δ=-0.1842, 95% CI [-0.2342, -0.1342], p=1.0000
- E0_vector vs E8_question_splitting (ctx_recall): Δ=-0.1025, 95% CI [-0.1608, -0.0408], p=0.9998
- E0_vector vs E8_question_splitting (irrelevant_ratio): Δ=+0.3659, 95% CI [+0.3092, +0.4245], p=0.0000
- E0_vector vs E8_question_splitting (tokens): Δ=+959.3200, 95% CI [+870.4600, +1042.4800], p=0.0000
- E0h_hybrid vs E8_question_splitting (R@2): Δ=-0.1317, 95% CI [-0.1942, -0.0725], p=1.0000
- E0h_hybrid vs E8_question_splitting (R@5): Δ=-0.2617, 95% CI [-0.3167, -0.2075], p=1.0000
- E0h_hybrid vs E8_question_splitting (MRR): Δ=-0.1168, 95% CI [-0.1824, -0.0522], p=0.9998
- E0h_hybrid vs E8_question_splitting (R@2000fill): Δ=-0.1867, 95% CI [-0.2350, -0.1392], p=1.0000
- E0h_hybrid vs E8_question_splitting (ctx_recall): Δ=-0.1083, 95% CI [-0.1658, -0.0517], p=1.0000
- E0h_hybrid vs E8_question_splitting (irrelevant_ratio): Δ=+0.3613, 95% CI [+0.3045, +0.4198], p=0.0000
- E0h_hybrid vs E8_question_splitting (tokens): Δ=+872.5300, 95% CI [+801.0600, +941.7000], p=0.0000
- E7_hops vs E8_question_splitting (R@2): Δ=-0.2125, 95% CI [-0.2650, -0.1625], p=1.0000
- E7_hops vs E8_question_splitting (R@5): Δ=-0.2250, 95% CI [-0.2742, -0.1742], p=1.0000
- E7_hops vs E8_question_splitting (MRR): Δ=-0.1560, 95% CI [-0.2098, -0.1031], p=1.0000
- E7_hops vs E8_question_splitting (R@2000fill): Δ=-0.1542, 95% CI [-0.1967, -0.1117], p=1.0000
- E7_hops vs E8_question_splitting (ctx_recall): Δ=-0.0850, 95% CI [-0.1392, -0.0292], p=0.9986
- E7_hops vs E8_question_splitting (irrelevant_ratio): Δ=+0.3222, 95% CI [+0.2672, +0.3796], p=0.0000
- E7_hops vs E8_question_splitting (tokens): Δ=+804.7900, 95% CI [+722.2300, +885.3200], p=0.0000
- E0p_hybrid_llm_pick vs E8_question_splitting (R@2): Δ=+0.0350, 95% CI [-0.0292, +0.0967], p=0.1444
- E0p_hybrid_llm_pick vs E8_question_splitting (R@5): Δ=-0.1083, 95% CI [-0.1642, -0.0517], p=0.9998
- E0p_hybrid_llm_pick vs E8_question_splitting (MRR): Δ=+0.0711, 95% CI [+0.0163, +0.1309], p=0.0060
- E0p_hybrid_llm_pick vs E8_question_splitting (R@2000fill): Δ=-0.1600, 95% CI [-0.2117, -0.1092], p=1.0000
- E0p_hybrid_llm_pick vs E8_question_splitting (ctx_recall): Δ=-0.1525, 95% CI [-0.2108, -0.0917], p=1.0000
- E0p_hybrid_llm_pick vs E8_question_splitting (irrelevant_ratio): Δ=-0.2701, 95% CI [-0.3480, -0.1919], p=1.0000
- E0p_hybrid_llm_pick vs E8_question_splitting (tokens): Δ=-326.2900, 95% CI [-421.7400, -235.1600], p=1.0000
- E9_splitting_final_pick vs E8_question_splitting (R@2): Δ=+0.1117, 95% CI [+0.0700, +0.1550], p=0.0000
- E9_splitting_final_pick vs E8_question_splitting (R@5): Δ=+0.0442, 95% CI [+0.0183, +0.0742], p=0.0002
- E9_splitting_final_pick vs E8_question_splitting (MRR): Δ=+0.0602, 95% CI [+0.0272, +0.0981], p=0.0000
- E9_splitting_final_pick vs E8_question_splitting (R@2000fill): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E9_splitting_final_pick vs E8_question_splitting (ctx_recall): Δ=+0.0175, 95% CI [-0.0150, +0.0517], p=0.1446
- E9_splitting_final_pick vs E8_question_splitting (irrelevant_ratio): Δ=-0.2703, 95% CI [-0.3307, -0.2118], p=1.0000
- E9_splitting_final_pick vs E8_question_splitting (tokens): Δ=-266.2700, 95% CI [-341.7300, -197.7100], p=1.0000
- E0_vector vs E0h_hybrid (R@2): Δ=+0.0075, 95% CI [-0.0425, +0.0575], p=0.4024
- E0_vector vs E0h_hybrid (R@5): Δ=+0.0400, 95% CI [-0.0042, +0.0842], p=0.0380
- E0_vector vs E0h_hybrid (MRR): Δ=+0.0269, 95% CI [-0.0308, +0.0861], p=0.1806
- E0_vector vs E0h_hybrid (R@2000fill): Δ=+0.0025, 95% CI [-0.0450, +0.0533], p=0.4666
- E0_vector vs E0h_hybrid (ctx_recall): Δ=+0.0058, 95% CI [-0.0408, +0.0567], p=0.4202
- E0_vector vs E0h_hybrid (irrelevant_ratio): Δ=+0.0046, 95% CI [-0.0058, +0.0146], p=0.1954
- E0_vector vs E0h_hybrid (tokens): Δ=+86.7900, 95% CI [+37.1500, +134.1600], p=0.0000
- E7_hops vs E0h_hybrid (R@2): Δ=-0.0808, 95% CI [-0.1317, -0.0300], p=0.9996
- E7_hops vs E0h_hybrid (R@5): Δ=+0.0367, 95% CI [+0.0083, +0.0692], p=0.0050
- E7_hops vs E0h_hybrid (MRR): Δ=-0.0392, 95% CI [-0.1059, +0.0254], p=0.8794
- E7_hops vs E0h_hybrid (R@2000fill): Δ=+0.0325, 95% CI [-0.0017, +0.0683], p=0.0338
- E7_hops vs E0h_hybrid (ctx_recall): Δ=+0.0233, 95% CI [-0.0125, +0.0592], p=0.0902
- E7_hops vs E0h_hybrid (irrelevant_ratio): Δ=-0.0391, 95% CI [-0.0706, -0.0125], p=0.9996
- E7_hops vs E0h_hybrid (tokens): Δ=-67.7400, 95% CI [-128.4900, -9.8500], p=0.9906
- E0p_hybrid_llm_pick vs E0h_hybrid (R@2): Δ=+0.1667, 95% CI [+0.1125, +0.2200], p=0.0000
- E0p_hybrid_llm_pick vs E0h_hybrid (R@5): Δ=+0.1533, 95% CI [+0.1100, +0.1992], p=0.0000
- E0p_hybrid_llm_pick vs E0h_hybrid (MRR): Δ=+0.1879, 95% CI [+0.1239, +0.2548], p=0.0000
- E0p_hybrid_llm_pick vs E0h_hybrid (R@2000fill): Δ=+0.0267, 95% CI [+0.0067, +0.0500], p=0.0026
- E0p_hybrid_llm_pick vs E0h_hybrid (ctx_recall): Δ=-0.0442, 95% CI [-0.0883, -0.0000], p=0.9764
- E0p_hybrid_llm_pick vs E0h_hybrid (irrelevant_ratio): Δ=-0.6314, 95% CI [-0.6937, -0.5662], p=1.0000
- E0p_hybrid_llm_pick vs E0h_hybrid (tokens): Δ=-1198.8200, 95% CI [-1277.4100, -1115.5800], p=1.0000
- E8_question_splitting vs E0h_hybrid (R@2): Δ=+0.1317, 95% CI [+0.0725, +0.1942], p=0.0000
- E8_question_splitting vs E0h_hybrid (R@5): Δ=+0.2617, 95% CI [+0.2075, +0.3167], p=0.0000
- E8_question_splitting vs E0h_hybrid (MRR): Δ=+0.1168, 95% CI [+0.0522, +0.1824], p=0.0002
- E8_question_splitting vs E0h_hybrid (R@2000fill): Δ=+0.1867, 95% CI [+0.1392, +0.2350], p=0.0000
- E8_question_splitting vs E0h_hybrid (ctx_recall): Δ=+0.1083, 95% CI [+0.0517, +0.1658], p=0.0000
- E8_question_splitting vs E0h_hybrid (irrelevant_ratio): Δ=-0.3613, 95% CI [-0.4198, -0.3045], p=1.0000
- E8_question_splitting vs E0h_hybrid (tokens): Δ=-872.5300, 95% CI [-941.7000, -801.0600], p=1.0000
- E9_splitting_final_pick vs E0h_hybrid (R@2): Δ=+0.2433, 95% CI [+0.1883, +0.3000], p=0.0000
- E9_splitting_final_pick vs E0h_hybrid (R@5): Δ=+0.3058, 95% CI [+0.2517, +0.3600], p=0.0000
- E9_splitting_final_pick vs E0h_hybrid (MRR): Δ=+0.1770, 95% CI [+0.1153, +0.2409], p=0.0000
- E9_splitting_final_pick vs E0h_hybrid (R@2000fill): Δ=+0.1867, 95% CI [+0.1392, +0.2350], p=0.0000
- E9_splitting_final_pick vs E0h_hybrid (ctx_recall): Δ=+0.1258, 95% CI [+0.0683, +0.1833], p=0.0000
- E9_splitting_final_pick vs E0h_hybrid (irrelevant_ratio): Δ=-0.6316, 95% CI [-0.6910, -0.5680], p=1.0000
- E9_splitting_final_pick vs E0h_hybrid (tokens): Δ=-1138.8000, 95% CI [-1202.0800, -1075.6600], p=1.0000
