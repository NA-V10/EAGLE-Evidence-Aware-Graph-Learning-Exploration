# EAGLE retrieval experiment — hotpotqa.json

```
{
  "dataset": "data/hipporag2/hotpotqa.json",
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
      "hits": 88412,
      "misses": 268
    },
    "embedding_requests": 268,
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
    "documents": 9811,
    "chunks": 9811,
    "entities": 62046,
    "facts": 27,
    "claims": 74,
    "evidence": 100,
    "contradictions": 0,
    "merge_proposals": 8854,
    "graph_nodes": 91553,
    "graph_edges": 285205
  },
  "index_seconds": 225.4,
  "python": "3.14.6",
  "platform": "Windows-11-10.0.26300-SP0",
  "timestamp": "2026-12-12T07:19:02.899642+00:00",
  "question_splitting": {
    "budget": "splitting-other-datasets",
    "cap_inr": 20.0,
    "spent_this_run_inr": 7.476,
    "spent_total_inr": 7.476,
    "llm_calls": 1064,
    "cached": 576,
    "fallbacks": 0
  }
}
```

| system | R@2 | R@5 | AR@5 | MRR | nDCG@10 | R@1000fill | R@2000fill | ctx_recall | irrelevant_ratio | tokens_mean | latency_p50_ms | latency_p95_ms | abstain_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E0_vector | 0.65 | 0.82 | 0.64 | 0.9458 | 0.8411 | 0.895 | 0.93 | 0.915 | 0.8852 | 1492.3 | 406.61 | 641.95 | 0.0 |
| E0h_hybrid | 0.61 | 0.84 | 0.69 | 0.9173 | 0.8284 | 0.905 | 0.945 | 0.93 | 0.8786 | 1472.9 | 26.64 | 69.1 | 0.0 |
| E7_hops | 0.555 | 0.825 | 0.67 | 0.8269 | 0.7911 | 0.92 | 0.96 | 0.95 | 0.8689 | 1478.0 | 841.91 | 1665.27 | 0.02 |
| E0p_hybrid_llm_pick | 0.895 | 0.925 | 0.86 | 0.9837 | 0.9419 | 0.95 | 0.96 | 0.87 | 0.0447 | 189.3 | 1364.47 | 3143.84 | 0.0 |
| E8_question_splitting | 0.735 | 0.945 | 0.9 | 0.9225 | 0.9007 | 0.98 | 0.995 | 0.94 | 0.5007 | 435.6 | 5819.84 | 9616.05 | 0.02 |
| E8g_splitting_no_graph | 0.845 | 0.945 | 0.9 | 0.962 | 0.9369 | 0.985 | 0.995 | 0.905 | 0.3668 | 321.9 | 34.92 | 79.97 | 0.0 |
| E9_splitting_final_pick | 0.875 | 0.965 | 0.94 | 0.975 | 0.9552 | 0.985 | 0.995 | 0.95 | 0.1532 | 250.3 | 1874.22 | 2735.82 | 0.02 |

Paired bootstrap (5k resamples), delta = system − baseline. For irrelevant_ratio and tokens, negative is better (p is the probability the system is NOT higher):

- E0h_hybrid vs E0_vector (R@2): Δ=-0.0400, 95% CI [-0.1000, +0.0200], p=0.9246
- E0h_hybrid vs E0_vector (R@5): Δ=+0.0200, 95% CI [-0.0200, +0.0600], p=0.2050
- E0h_hybrid vs E0_vector (MRR): Δ=-0.0285, 95% CI [-0.0722, +0.0125], p=0.9154
- E0h_hybrid vs E0_vector (R@2000fill): Δ=+0.0150, 95% CI [-0.0150, +0.0450], p=0.1874
- E0h_hybrid vs E0_vector (ctx_recall): Δ=+0.0150, 95% CI [-0.0150, +0.0500], p=0.2100
- E0h_hybrid vs E0_vector (irrelevant_ratio): Δ=-0.0066, 95% CI [-0.0136, -0.0001], p=0.9774
- E0h_hybrid vs E0_vector (tokens): Δ=-19.4100, 95% CI [-70.3900, +31.8100], p=0.7640
- E7_hops vs E0_vector (R@2): Δ=-0.0950, 95% CI [-0.1700, -0.0200], p=0.9938
- E7_hops vs E0_vector (R@5): Δ=+0.0050, 95% CI [-0.0450, +0.0550], p=0.4678
- E7_hops vs E0_vector (MRR): Δ=-0.1189, 95% CI [-0.1831, -0.0543], p=0.9998
- E7_hops vs E0_vector (R@2000fill): Δ=+0.0300, 95% CI [+0.0100, +0.0550], p=0.0022
- E7_hops vs E0_vector (ctx_recall): Δ=+0.0350, 95% CI [+0.0100, +0.0650], p=0.0080
- E7_hops vs E0_vector (irrelevant_ratio): Δ=-0.0164, 95% CI [-0.0382, -0.0026], p=0.9974
- E7_hops vs E0_vector (tokens): Δ=-14.3400, 95% CI [-62.4500, +33.2900], p=0.7148
- E0p_hybrid_llm_pick vs E0_vector (R@2): Δ=+0.2450, 95% CI [+0.1850, +0.3050], p=0.0000
- E0p_hybrid_llm_pick vs E0_vector (R@5): Δ=+0.1050, 95% CI [+0.0600, +0.1550], p=0.0000
- E0p_hybrid_llm_pick vs E0_vector (MRR): Δ=+0.0378, 95% CI [+0.0095, +0.0712], p=0.0024
- E0p_hybrid_llm_pick vs E0_vector (R@2000fill): Δ=+0.0300, 95% CI [+0.0050, +0.0600], p=0.0150
- E0p_hybrid_llm_pick vs E0_vector (ctx_recall): Δ=-0.0450, 95% CI [-0.0950, +0.0050], p=0.9732
- E0p_hybrid_llm_pick vs E0_vector (irrelevant_ratio): Δ=-0.8406, 95% CI [-0.8707, -0.8035], p=1.0000
- E0p_hybrid_llm_pick vs E0_vector (tokens): Δ=-1303.0300, 95% CI [-1376.1000, -1230.7300], p=1.0000
- E8_question_splitting vs E0_vector (R@2): Δ=+0.0850, 95% CI [+0.0100, +0.1600], p=0.0136
- E8_question_splitting vs E0_vector (R@5): Δ=+0.1250, 95% CI [+0.0750, +0.1750], p=0.0000
- E8_question_splitting vs E0_vector (MRR): Δ=-0.0233, 95% CI [-0.0708, +0.0233], p=0.8334
- E8_question_splitting vs E0_vector (R@2000fill): Δ=+0.0650, 95% CI [+0.0350, +0.1000], p=0.0000
- E8_question_splitting vs E0_vector (ctx_recall): Δ=+0.0250, 95% CI [-0.0200, +0.0700], p=0.1646
- E8_question_splitting vs E0_vector (irrelevant_ratio): Δ=-0.3846, 95% CI [-0.4309, -0.3390], p=1.0000
- E8_question_splitting vs E0_vector (tokens): Δ=-1056.8000, 95% CI [-1132.5800, -983.1300], p=1.0000
- E8g_splitting_no_graph vs E0_vector (R@2): Δ=+0.1950, 95% CI [+0.1300, +0.2600], p=0.0000
- E8g_splitting_no_graph vs E0_vector (R@5): Δ=+0.1250, 95% CI [+0.0750, +0.1750], p=0.0000
- E8g_splitting_no_graph vs E0_vector (MRR): Δ=+0.0162, 95% CI [-0.0215, +0.0562], p=0.2004
- E8g_splitting_no_graph vs E0_vector (R@2000fill): Δ=+0.0650, 95% CI [+0.0350, +0.1000], p=0.0000
- E8g_splitting_no_graph vs E0_vector (ctx_recall): Δ=-0.0100, 95% CI [-0.0600, +0.0450], p=0.6706
- E8g_splitting_no_graph vs E0_vector (irrelevant_ratio): Δ=-0.5184, 95% CI [-0.5688, -0.4673], p=1.0000
- E8g_splitting_no_graph vs E0_vector (tokens): Δ=-1170.4300, 95% CI [-1246.1300, -1097.1500], p=1.0000
- E9_splitting_final_pick vs E0_vector (R@2): Δ=+0.2250, 95% CI [+0.1600, +0.2900], p=0.0000
- E9_splitting_final_pick vs E0_vector (R@5): Δ=+0.1450, 95% CI [+0.1000, +0.1900], p=0.0000
- E9_splitting_final_pick vs E0_vector (MRR): Δ=+0.0292, 95% CI [-0.0025, +0.0642], p=0.0360
- E9_splitting_final_pick vs E0_vector (R@2000fill): Δ=+0.0650, 95% CI [+0.0350, +0.1000], p=0.0000
- E9_splitting_final_pick vs E0_vector (ctx_recall): Δ=+0.0350, 95% CI [-0.0100, +0.0800], p=0.0790
- E9_splitting_final_pick vs E0_vector (irrelevant_ratio): Δ=-0.7320, 95% CI [-0.7772, -0.6827], p=1.0000
- E9_splitting_final_pick vs E0_vector (tokens): Δ=-1242.0600, 95% CI [-1311.6800, -1174.3200], p=1.0000
- E0_vector vs E0p_hybrid_llm_pick (R@2): Δ=-0.2450, 95% CI [-0.3050, -0.1850], p=1.0000
- E0_vector vs E0p_hybrid_llm_pick (R@5): Δ=-0.1050, 95% CI [-0.1550, -0.0600], p=1.0000
- E0_vector vs E0p_hybrid_llm_pick (MRR): Δ=-0.0378, 95% CI [-0.0712, -0.0095], p=0.9978
- E0_vector vs E0p_hybrid_llm_pick (R@2000fill): Δ=-0.0300, 95% CI [-0.0600, -0.0050], p=0.9948
- E0_vector vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.0450, 95% CI [-0.0050, +0.0950], p=0.0430
- E0_vector vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.8406, 95% CI [+0.8035, +0.8707], p=0.0000
- E0_vector vs E0p_hybrid_llm_pick (tokens): Δ=+1303.0300, 95% CI [+1230.7300, +1376.1000], p=0.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (R@2): Δ=-0.2850, 95% CI [-0.3400, -0.2300], p=1.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (R@5): Δ=-0.0850, 95% CI [-0.1250, -0.0500], p=1.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (MRR): Δ=-0.0663, 95% CI [-0.1068, -0.0317], p=1.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (R@2000fill): Δ=-0.0150, 95% CI [-0.0350, +0.0000], p=1.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.0600, 95% CI [+0.0200, +0.1050], p=0.0036
- E0h_hybrid vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.8339, 95% CI [+0.7965, +0.8654], p=0.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (tokens): Δ=+1283.6200, 95% CI [+1207.0600, +1362.1900], p=0.0000
- E7_hops vs E0p_hybrid_llm_pick (R@2): Δ=-0.3400, 95% CI [-0.4150, -0.2650], p=1.0000
- E7_hops vs E0p_hybrid_llm_pick (R@5): Δ=-0.1000, 95% CI [-0.1500, -0.0550], p=1.0000
- E7_hops vs E0p_hybrid_llm_pick (MRR): Δ=-0.1568, 95% CI [-0.2168, -0.0987], p=1.0000
- E7_hops vs E0p_hybrid_llm_pick (R@2000fill): Δ=+0.0000, 95% CI [-0.0200, +0.0200], p=0.6012
- E7_hops vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.0800, 95% CI [+0.0400, +0.1250], p=0.0000
- E7_hops vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.8242, 95% CI [+0.7838, +0.8583], p=0.0000
- E7_hops vs E0p_hybrid_llm_pick (tokens): Δ=+1288.6900, 95% CI [+1208.8800, +1369.8900], p=0.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (R@2): Δ=-0.1600, 95% CI [-0.2200, -0.1000], p=1.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (R@5): Δ=+0.0200, 95% CI [-0.0150, +0.0550], p=0.1560
- E8_question_splitting vs E0p_hybrid_llm_pick (MRR): Δ=-0.0612, 95% CI [-0.1000, -0.0270], p=1.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (R@2000fill): Δ=+0.0350, 95% CI [+0.0150, +0.0600], p=0.0008
- E8_question_splitting vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.0700, 95% CI [+0.0250, +0.1150], p=0.0016
- E8_question_splitting vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.4560, 95% CI [+0.4017, +0.5075], p=0.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (tokens): Δ=+246.2300, 95% CI [+199.0000, +296.3600], p=0.0000
- E8g_splitting_no_graph vs E0p_hybrid_llm_pick (R@2): Δ=-0.0500, 95% CI [-0.1000, +0.0000], p=0.9818
- E8g_splitting_no_graph vs E0p_hybrid_llm_pick (R@5): Δ=+0.0200, 95% CI [-0.0100, +0.0500], p=0.1280
- E8g_splitting_no_graph vs E0p_hybrid_llm_pick (MRR): Δ=-0.0217, 95% CI [-0.0433, -0.0050], p=1.0000
- E8g_splitting_no_graph vs E0p_hybrid_llm_pick (R@2000fill): Δ=+0.0350, 95% CI [+0.0150, +0.0600], p=0.0008
- E8g_splitting_no_graph vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.0350, 95% CI [-0.0150, +0.0850], p=0.0958
- E8g_splitting_no_graph vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.3221, 95% CI [+0.2686, +0.3752], p=0.0000
- E8g_splitting_no_graph vs E0p_hybrid_llm_pick (tokens): Δ=+132.6000, 95% CI [+94.2600, +175.5400], p=0.0000
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (R@2): Δ=-0.0200, 95% CI [-0.0600, +0.0200], p=0.8630
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (R@5): Δ=+0.0400, 95% CI [+0.0100, +0.0750], p=0.0030
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (MRR): Δ=-0.0087, 95% CI [-0.0250, +0.0030], p=0.9152
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (R@2000fill): Δ=+0.0350, 95% CI [+0.0150, +0.0600], p=0.0008
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.0800, 95% CI [+0.0400, +0.1200], p=0.0000
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.1085, 95% CI [+0.0594, +0.1576], p=0.0000
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (tokens): Δ=+60.9700, 95% CI [+30.1200, +95.3300], p=0.0004
- E0_vector vs E8_question_splitting (R@2): Δ=-0.0850, 95% CI [-0.1600, -0.0100], p=0.9908
- E0_vector vs E8_question_splitting (R@5): Δ=-0.1250, 95% CI [-0.1750, -0.0750], p=1.0000
- E0_vector vs E8_question_splitting (MRR): Δ=+0.0233, 95% CI [-0.0233, +0.0708], p=0.1672
- E0_vector vs E8_question_splitting (R@2000fill): Δ=-0.0650, 95% CI [-0.1000, -0.0350], p=1.0000
- E0_vector vs E8_question_splitting (ctx_recall): Δ=-0.0250, 95% CI [-0.0700, +0.0200], p=0.8816
- E0_vector vs E8_question_splitting (irrelevant_ratio): Δ=+0.3846, 95% CI [+0.3390, +0.4309], p=0.0000
- E0_vector vs E8_question_splitting (tokens): Δ=+1056.8000, 95% CI [+983.1300, +1132.5800], p=0.0000
- E0h_hybrid vs E8_question_splitting (R@2): Δ=-0.1250, 95% CI [-0.1950, -0.0550], p=0.9994
- E0h_hybrid vs E8_question_splitting (R@5): Δ=-0.1050, 95% CI [-0.1550, -0.0600], p=1.0000
- E0h_hybrid vs E8_question_splitting (MRR): Δ=-0.0052, 95% CI [-0.0600, +0.0473], p=0.5836
- E0h_hybrid vs E8_question_splitting (R@2000fill): Δ=-0.0500, 95% CI [-0.0800, -0.0250], p=1.0000
- E0h_hybrid vs E8_question_splitting (ctx_recall): Δ=-0.0100, 95% CI [-0.0550, +0.0350], p=0.7016
- E0h_hybrid vs E8_question_splitting (irrelevant_ratio): Δ=+0.3779, 95% CI [+0.3318, +0.4241], p=0.0000
- E0h_hybrid vs E8_question_splitting (tokens): Δ=+1037.3900, 95% CI [+966.9500, +1113.5500], p=0.0000
- E7_hops vs E8_question_splitting (R@2): Δ=-0.1800, 95% CI [-0.2450, -0.1150], p=1.0000
- E7_hops vs E8_question_splitting (R@5): Δ=-0.1200, 95% CI [-0.1700, -0.0750], p=1.0000
- E7_hops vs E8_question_splitting (MRR): Δ=-0.0956, 95% CI [-0.1458, -0.0476], p=1.0000
- E7_hops vs E8_question_splitting (R@2000fill): Δ=-0.0350, 95% CI [-0.0650, -0.0150], p=1.0000
- E7_hops vs E8_question_splitting (ctx_recall): Δ=+0.0100, 95% CI [-0.0350, +0.0500], p=0.3674
- E7_hops vs E8_question_splitting (irrelevant_ratio): Δ=+0.3682, 95% CI [+0.3241, +0.4149], p=0.0000
- E7_hops vs E8_question_splitting (tokens): Δ=+1042.4600, 95% CI [+968.1800, +1118.0600], p=0.0000
- E0p_hybrid_llm_pick vs E8_question_splitting (R@2): Δ=+0.1600, 95% CI [+0.1000, +0.2200], p=0.0000
- E0p_hybrid_llm_pick vs E8_question_splitting (R@5): Δ=-0.0200, 95% CI [-0.0550, +0.0150], p=0.9044
- E0p_hybrid_llm_pick vs E8_question_splitting (MRR): Δ=+0.0612, 95% CI [+0.0270, +0.1000], p=0.0000
- E0p_hybrid_llm_pick vs E8_question_splitting (R@2000fill): Δ=-0.0350, 95% CI [-0.0600, -0.0150], p=1.0000
- E0p_hybrid_llm_pick vs E8_question_splitting (ctx_recall): Δ=-0.0700, 95% CI [-0.1150, -0.0250], p=0.9992
- E0p_hybrid_llm_pick vs E8_question_splitting (irrelevant_ratio): Δ=-0.4560, 95% CI [-0.5075, -0.4017], p=1.0000
- E0p_hybrid_llm_pick vs E8_question_splitting (tokens): Δ=-246.2300, 95% CI [-296.3600, -199.0000], p=1.0000
- E8g_splitting_no_graph vs E8_question_splitting (R@2): Δ=+0.1100, 95% CI [+0.0600, +0.1650], p=0.0000
- E8g_splitting_no_graph vs E8_question_splitting (R@5): Δ=+0.0000, 95% CI [-0.0200, +0.0200], p=0.6018
- E8g_splitting_no_graph vs E8_question_splitting (MRR): Δ=+0.0395, 95% CI [+0.0075, +0.0748], p=0.0060
- E8g_splitting_no_graph vs E8_question_splitting (R@2000fill): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E8g_splitting_no_graph vs E8_question_splitting (ctx_recall): Δ=-0.0350, 95% CI [-0.0600, -0.0150], p=1.0000
- E8g_splitting_no_graph vs E8_question_splitting (irrelevant_ratio): Δ=-0.1339, 95% CI [-0.1767, -0.0911], p=1.0000
- E8g_splitting_no_graph vs E8_question_splitting (tokens): Δ=-113.6300, 95% CI [-145.5400, -83.6200], p=1.0000
- E9_splitting_final_pick vs E8_question_splitting (R@2): Δ=+0.1400, 95% CI [+0.0950, +0.1900], p=0.0000
- E9_splitting_final_pick vs E8_question_splitting (R@5): Δ=+0.0200, 95% CI [+0.0050, +0.0400], p=0.0176
- E9_splitting_final_pick vs E8_question_splitting (MRR): Δ=+0.0525, 95% CI [+0.0233, +0.0867], p=0.0000
- E9_splitting_final_pick vs E8_question_splitting (R@2000fill): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E9_splitting_final_pick vs E8_question_splitting (ctx_recall): Δ=+0.0100, 95% CI [-0.0150, +0.0350], p=0.2608
- E9_splitting_final_pick vs E8_question_splitting (irrelevant_ratio): Δ=-0.3475, 95% CI [-0.4000, -0.2937], p=1.0000
- E9_splitting_final_pick vs E8_question_splitting (tokens): Δ=-185.2600, 95% CI [-225.8900, -147.4600], p=1.0000
- E0_vector vs E8g_splitting_no_graph (R@2): Δ=-0.1950, 95% CI [-0.2600, -0.1300], p=1.0000
- E0_vector vs E8g_splitting_no_graph (R@5): Δ=-0.1250, 95% CI [-0.1750, -0.0750], p=1.0000
- E0_vector vs E8g_splitting_no_graph (MRR): Δ=-0.0162, 95% CI [-0.0562, +0.0215], p=0.8024
- E0_vector vs E8g_splitting_no_graph (R@2000fill): Δ=-0.0650, 95% CI [-0.1000, -0.0350], p=1.0000
- E0_vector vs E8g_splitting_no_graph (ctx_recall): Δ=+0.0100, 95% CI [-0.0450, +0.0600], p=0.3960
- E0_vector vs E8g_splitting_no_graph (irrelevant_ratio): Δ=+0.5184, 95% CI [+0.4673, +0.5688], p=0.0000
- E0_vector vs E8g_splitting_no_graph (tokens): Δ=+1170.4300, 95% CI [+1097.1500, +1246.1300], p=0.0000
- E0h_hybrid vs E8g_splitting_no_graph (R@2): Δ=-0.2350, 95% CI [-0.2900, -0.1800], p=1.0000
- E0h_hybrid vs E8g_splitting_no_graph (R@5): Δ=-0.1050, 95% CI [-0.1500, -0.0600], p=1.0000
- E0h_hybrid vs E8g_splitting_no_graph (MRR): Δ=-0.0447, 95% CI [-0.0888, -0.0050], p=0.9874
- E0h_hybrid vs E8g_splitting_no_graph (R@2000fill): Δ=-0.0500, 95% CI [-0.0800, -0.0250], p=1.0000
- E0h_hybrid vs E8g_splitting_no_graph (ctx_recall): Δ=+0.0250, 95% CI [-0.0250, +0.0750], p=0.1976
- E0h_hybrid vs E8g_splitting_no_graph (irrelevant_ratio): Δ=+0.5118, 95% CI [+0.4610, +0.5611], p=0.0000
- E0h_hybrid vs E8g_splitting_no_graph (tokens): Δ=+1151.0200, 95% CI [+1076.8600, +1230.6900], p=0.0000
- E7_hops vs E8g_splitting_no_graph (R@2): Δ=-0.2900, 95% CI [-0.3650, -0.2100], p=1.0000
- E7_hops vs E8g_splitting_no_graph (R@5): Δ=-0.1200, 95% CI [-0.1750, -0.0700], p=1.0000
- E7_hops vs E8g_splitting_no_graph (MRR): Δ=-0.1351, 95% CI [-0.1957, -0.0746], p=1.0000
- E7_hops vs E8g_splitting_no_graph (R@2000fill): Δ=-0.0350, 95% CI [-0.0650, -0.0150], p=1.0000
- E7_hops vs E8g_splitting_no_graph (ctx_recall): Δ=+0.0450, 95% CI [-0.0050, +0.0900], p=0.0392
- E7_hops vs E8g_splitting_no_graph (irrelevant_ratio): Δ=+0.5021, 95% CI [+0.4518, +0.5530], p=0.0000
- E7_hops vs E8g_splitting_no_graph (tokens): Δ=+1156.0900, 95% CI [+1078.9000, +1235.2100], p=0.0000
- E0p_hybrid_llm_pick vs E8g_splitting_no_graph (R@2): Δ=+0.0500, 95% CI [+0.0000, +0.1000], p=0.0310
- E0p_hybrid_llm_pick vs E8g_splitting_no_graph (R@5): Δ=-0.0200, 95% CI [-0.0500, +0.0100], p=0.9328
- E0p_hybrid_llm_pick vs E8g_splitting_no_graph (MRR): Δ=+0.0217, 95% CI [+0.0050, +0.0433], p=0.0178
- E0p_hybrid_llm_pick vs E8g_splitting_no_graph (R@2000fill): Δ=-0.0350, 95% CI [-0.0600, -0.0150], p=1.0000
- E0p_hybrid_llm_pick vs E8g_splitting_no_graph (ctx_recall): Δ=-0.0350, 95% CI [-0.0850, +0.0150], p=0.9388
- E0p_hybrid_llm_pick vs E8g_splitting_no_graph (irrelevant_ratio): Δ=-0.3221, 95% CI [-0.3752, -0.2686], p=1.0000
- E0p_hybrid_llm_pick vs E8g_splitting_no_graph (tokens): Δ=-132.6000, 95% CI [-175.5400, -94.2600], p=1.0000
- E8_question_splitting vs E8g_splitting_no_graph (R@2): Δ=-0.1100, 95% CI [-0.1650, -0.0600], p=1.0000
- E8_question_splitting vs E8g_splitting_no_graph (R@5): Δ=+0.0000, 95% CI [-0.0200, +0.0200], p=0.6064
- E8_question_splitting vs E8g_splitting_no_graph (MRR): Δ=-0.0395, 95% CI [-0.0748, -0.0075], p=0.9942
- E8_question_splitting vs E8g_splitting_no_graph (R@2000fill): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E8_question_splitting vs E8g_splitting_no_graph (ctx_recall): Δ=+0.0350, 95% CI [+0.0150, +0.0600], p=0.0002
- E8_question_splitting vs E8g_splitting_no_graph (irrelevant_ratio): Δ=+0.1339, 95% CI [+0.0911, +0.1767], p=0.0000
- E8_question_splitting vs E8g_splitting_no_graph (tokens): Δ=+113.6300, 95% CI [+83.6200, +145.5400], p=0.0000
- E9_splitting_final_pick vs E8g_splitting_no_graph (R@2): Δ=+0.0300, 95% CI [-0.0200, +0.0800], p=0.1522
- E9_splitting_final_pick vs E8g_splitting_no_graph (R@5): Δ=+0.0200, 95% CI [+0.0000, +0.0450], p=0.0670
- E9_splitting_final_pick vs E8g_splitting_no_graph (MRR): Δ=+0.0130, 95% CI [-0.0120, +0.0383], p=0.1706
- E9_splitting_final_pick vs E8g_splitting_no_graph (R@2000fill): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E9_splitting_final_pick vs E8g_splitting_no_graph (ctx_recall): Δ=+0.0450, 95% CI [+0.0100, +0.0800], p=0.0044
- E9_splitting_final_pick vs E8g_splitting_no_graph (irrelevant_ratio): Δ=-0.2136, 95% CI [-0.2619, -0.1626], p=1.0000
- E9_splitting_final_pick vs E8g_splitting_no_graph (tokens): Δ=-71.6300, 95% CI [-110.8700, -34.5500], p=1.0000
- E0_vector vs E0h_hybrid (R@2): Δ=+0.0400, 95% CI [-0.0200, +0.1000], p=0.1036
- E0_vector vs E0h_hybrid (R@5): Δ=-0.0200, 95% CI [-0.0600, +0.0200], p=0.8564
- E0_vector vs E0h_hybrid (MRR): Δ=+0.0285, 95% CI [-0.0125, +0.0722], p=0.0848
- E0_vector vs E0h_hybrid (R@2000fill): Δ=-0.0150, 95% CI [-0.0450, +0.0150], p=0.8886
- E0_vector vs E0h_hybrid (ctx_recall): Δ=-0.0150, 95% CI [-0.0500, +0.0150], p=0.8678
- E0_vector vs E0h_hybrid (irrelevant_ratio): Δ=+0.0066, 95% CI [+0.0001, +0.0136], p=0.0226
- E0_vector vs E0h_hybrid (tokens): Δ=+19.4100, 95% CI [-31.8100, +70.3900], p=0.2362
- E7_hops vs E0h_hybrid (R@2): Δ=-0.0550, 95% CI [-0.1300, +0.0150], p=0.9382
- E7_hops vs E0h_hybrid (R@5): Δ=-0.0150, 95% CI [-0.0600, +0.0250], p=0.7948
- E7_hops vs E0h_hybrid (MRR): Δ=-0.0904, 95% CI [-0.1605, -0.0188], p=0.9928
- E7_hops vs E0h_hybrid (R@2000fill): Δ=+0.0150, 95% CI [-0.0050, +0.0400], p=0.1286
- E7_hops vs E0h_hybrid (ctx_recall): Δ=+0.0200, 95% CI [+0.0050, +0.0400], p=0.0186
- E7_hops vs E0h_hybrid (irrelevant_ratio): Δ=-0.0097, 95% CI [-0.0302, +0.0027], p=0.8746
- E7_hops vs E0h_hybrid (tokens): Δ=+5.0700, 95% CI [-35.0900, +45.2100], p=0.4060
- E0p_hybrid_llm_pick vs E0h_hybrid (R@2): Δ=+0.2850, 95% CI [+0.2300, +0.3400], p=0.0000
- E0p_hybrid_llm_pick vs E0h_hybrid (R@5): Δ=+0.0850, 95% CI [+0.0500, +0.1250], p=0.0000
- E0p_hybrid_llm_pick vs E0h_hybrid (MRR): Δ=+0.0663, 95% CI [+0.0317, +0.1068], p=0.0000
- E0p_hybrid_llm_pick vs E0h_hybrid (R@2000fill): Δ=+0.0150, 95% CI [+0.0000, +0.0350], p=0.0486
- E0p_hybrid_llm_pick vs E0h_hybrid (ctx_recall): Δ=-0.0600, 95% CI [-0.1050, -0.0200], p=0.9980
- E0p_hybrid_llm_pick vs E0h_hybrid (irrelevant_ratio): Δ=-0.8339, 95% CI [-0.8654, -0.7965], p=1.0000
- E0p_hybrid_llm_pick vs E0h_hybrid (tokens): Δ=-1283.6200, 95% CI [-1362.1900, -1207.0600], p=1.0000
- E8_question_splitting vs E0h_hybrid (R@2): Δ=+0.1250, 95% CI [+0.0550, +0.1950], p=0.0006
- E8_question_splitting vs E0h_hybrid (R@5): Δ=+0.1050, 95% CI [+0.0600, +0.1550], p=0.0000
- E8_question_splitting vs E0h_hybrid (MRR): Δ=+0.0052, 95% CI [-0.0473, +0.0600], p=0.4166
- E8_question_splitting vs E0h_hybrid (R@2000fill): Δ=+0.0500, 95% CI [+0.0250, +0.0800], p=0.0000
- E8_question_splitting vs E0h_hybrid (ctx_recall): Δ=+0.0100, 95% CI [-0.0350, +0.0550], p=0.3782
- E8_question_splitting vs E0h_hybrid (irrelevant_ratio): Δ=-0.3779, 95% CI [-0.4241, -0.3318], p=1.0000
- E8_question_splitting vs E0h_hybrid (tokens): Δ=-1037.3900, 95% CI [-1113.5500, -966.9500], p=1.0000
- E8g_splitting_no_graph vs E0h_hybrid (R@2): Δ=+0.2350, 95% CI [+0.1800, +0.2900], p=0.0000
- E8g_splitting_no_graph vs E0h_hybrid (R@5): Δ=+0.1050, 95% CI [+0.0600, +0.1500], p=0.0000
- E8g_splitting_no_graph vs E0h_hybrid (MRR): Δ=+0.0447, 95% CI [+0.0050, +0.0888], p=0.0138
- E8g_splitting_no_graph vs E0h_hybrid (R@2000fill): Δ=+0.0500, 95% CI [+0.0250, +0.0800], p=0.0000
- E8g_splitting_no_graph vs E0h_hybrid (ctx_recall): Δ=-0.0250, 95% CI [-0.0750, +0.0250], p=0.8460
- E8g_splitting_no_graph vs E0h_hybrid (irrelevant_ratio): Δ=-0.5118, 95% CI [-0.5611, -0.4610], p=1.0000
- E8g_splitting_no_graph vs E0h_hybrid (tokens): Δ=-1151.0200, 95% CI [-1230.6900, -1076.8600], p=1.0000
- E9_splitting_final_pick vs E0h_hybrid (R@2): Δ=+0.2650, 95% CI [+0.2050, +0.3250], p=0.0000
- E9_splitting_final_pick vs E0h_hybrid (R@5): Δ=+0.1250, 95% CI [+0.0800, +0.1700], p=0.0000
- E9_splitting_final_pick vs E0h_hybrid (MRR): Δ=+0.0577, 95% CI [+0.0190, +0.1010], p=0.0014
- E9_splitting_final_pick vs E0h_hybrid (R@2000fill): Δ=+0.0500, 95% CI [+0.0250, +0.0800], p=0.0000
- E9_splitting_final_pick vs E0h_hybrid (ctx_recall): Δ=+0.0200, 95% CI [-0.0250, +0.0650], p=0.2136
- E9_splitting_final_pick vs E0h_hybrid (irrelevant_ratio): Δ=-0.7254, 95% CI [-0.7707, -0.6760], p=1.0000
- E9_splitting_final_pick vs E0h_hybrid (tokens): Δ=-1222.6500, 95% CI [-1298.5200, -1152.4000], p=1.0000
