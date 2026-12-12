# EAGLE retrieval experiment — 2wikimultihopqa.json

```
{
  "dataset": "data/hipporag2/2wikimultihopqa.json",
  "n_queries": 100,
  "offset": 100,
  "eagle_version": "0.1.0",
  "embedder": "openai_compatible:text-embedding-3-small-1536",
  "text_extractors": [
    "pattern@1",
    "mention@1"
  ],
  "models": {
    "embedder": "openai_compatible:text-embedding-3-small-1536",
    "embedding_cache": {
      "hits": 48443,
      "misses": 234
    },
    "embedding_requests": 234,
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
  "index_seconds": 64.1,
  "python": "3.14.6",
  "platform": "Windows-11-10.0.26300-SP0",
  "timestamp": "2026-12-12T07:37:32.006866+00:00",
  "question_splitting": {
    "budget": "splitting-other-datasets",
    "cap_inr": 20.0,
    "spent_this_run_inr": 7.846,
    "spent_total_inr": 15.321,
    "llm_calls": 1271,
    "cached": 714,
    "fallbacks": 0
  }
}
```

| system | R@2 | R@5 | AR@5 | MRR | nDCG@10 | R@1000fill | R@2000fill | ctx_recall | irrelevant_ratio | tokens_mean | latency_p50_ms | latency_p95_ms | abstain_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E0_vector | 0.6175 | 0.695 | 0.39 | 0.9633 | 0.7617 | 0.71 | 0.7425 | 0.76 | 0.8335 | 1539.4 | 5.13 | 7.38 | 0.0 |
| E0h_hybrid | 0.65 | 0.71 | 0.41 | 0.9467 | 0.7662 | 0.7075 | 0.765 | 0.7525 | 0.8208 | 1408.6 | 14.93 | 26.55 | 0.0 |
| E7_hops | 0.6825 | 0.865 | 0.71 | 0.9623 | 0.8772 | 0.86 | 0.905 | 0.875 | 0.5518 | 850.7 | 196.77 | 379.6 | 0.0 |
| E0p_hybrid_llm_pick | 0.73 | 0.77 | 0.51 | 0.9783 | 0.8184 | 0.77 | 0.775 | 0.7475 | 0.1539 | 462.3 | 1783.96 | 2975.38 | 0.0 |
| E8_question_splitting | 0.8175 | 0.94 | 0.86 | 0.992 | 0.959 | 0.95 | 0.97 | 0.935 | 0.2464 | 458.7 | 5460.02 | 8810.63 | 0.0 |
| E8g_splitting_no_graph | 0.8325 | 0.95 | 0.88 | 1.0 | 0.9671 | 0.955 | 0.97 | 0.935 | 0.248 | 437.2 | 44.37 | 92.81 | 0.0 |
| E9_splitting_final_pick | 0.8325 | 0.95 | 0.89 | 1.0 | 0.9676 | 0.95 | 0.97 | 0.9525 | 0.0393 | 344.9 | 1689.91 | 3081.69 | 0.0 |

Paired bootstrap (5k resamples), delta = system − baseline. For irrelevant_ratio and tokens, negative is better (p is the probability the system is NOT higher):

- E0h_hybrid vs E0_vector (R@2): Δ=+0.0325, 95% CI [+0.0000, +0.0675], p=0.0294
- E0h_hybrid vs E0_vector (R@5): Δ=+0.0150, 95% CI [-0.0075, +0.0400], p=0.1310
- E0h_hybrid vs E0_vector (MRR): Δ=-0.0167, 95% CI [-0.0483, +0.0150], p=0.8556
- E0h_hybrid vs E0_vector (R@2000fill): Δ=+0.0225, 95% CI [-0.0075, +0.0550], p=0.0928
- E0h_hybrid vs E0_vector (ctx_recall): Δ=-0.0075, 95% CI [-0.0325, +0.0200], p=0.7550
- E0h_hybrid vs E0_vector (irrelevant_ratio): Δ=-0.0127, 95% CI [-0.0247, -0.0015], p=0.9872
- E0h_hybrid vs E0_vector (tokens): Δ=-130.7800, 95% CI [-222.0000, -43.8700], p=0.9984
- E7_hops vs E0_vector (R@2): Δ=+0.0650, 95% CI [+0.0125, +0.1175], p=0.0080
- E7_hops vs E0_vector (R@5): Δ=+0.1700, 95% CI [+0.1150, +0.2225], p=0.0000
- E7_hops vs E0_vector (MRR): Δ=-0.0010, 95% CI [-0.0400, +0.0367], p=0.5090
- E7_hops vs E0_vector (R@2000fill): Δ=+0.1625, 95% CI [+0.1150, +0.2075], p=0.0000
- E7_hops vs E0_vector (ctx_recall): Δ=+0.1150, 95% CI [+0.0600, +0.1675], p=0.0000
- E7_hops vs E0_vector (irrelevant_ratio): Δ=-0.2818, 95% CI [-0.3476, -0.2225], p=1.0000
- E7_hops vs E0_vector (tokens): Δ=-688.7400, 95% CI [-828.6900, -557.9400], p=1.0000
- E0p_hybrid_llm_pick vs E0_vector (R@2): Δ=+0.1125, 95% CI [+0.0725, +0.1575], p=0.0000
- E0p_hybrid_llm_pick vs E0_vector (R@5): Δ=+0.0750, 95% CI [+0.0450, +0.1100], p=0.0000
- E0p_hybrid_llm_pick vs E0_vector (MRR): Δ=+0.0150, 95% CI [-0.0167, +0.0483], p=0.1944
- E0p_hybrid_llm_pick vs E0_vector (R@2000fill): Δ=+0.0325, 95% CI [+0.0075, +0.0625], p=0.0068
- E0p_hybrid_llm_pick vs E0_vector (ctx_recall): Δ=-0.0125, 95% CI [-0.0500, +0.0250], p=0.7666
- E0p_hybrid_llm_pick vs E0_vector (irrelevant_ratio): Δ=-0.6797, 95% CI [-0.7412, -0.6111], p=1.0000
- E0p_hybrid_llm_pick vs E0_vector (tokens): Δ=-1077.0700, 95% CI [-1206.6900, -944.0700], p=1.0000
- E8_question_splitting vs E0_vector (R@2): Δ=+0.2000, 95% CI [+0.1500, +0.2525], p=0.0000
- E8_question_splitting vs E0_vector (R@5): Δ=+0.2450, 95% CI [+0.1975, +0.2950], p=0.0000
- E8_question_splitting vs E0_vector (MRR): Δ=+0.0287, 95% CI [-0.0020, +0.0603], p=0.0352
- E8_question_splitting vs E0_vector (R@2000fill): Δ=+0.2275, 95% CI [+0.1800, +0.2750], p=0.0000
- E8_question_splitting vs E0_vector (ctx_recall): Δ=+0.1750, 95% CI [+0.1300, +0.2225], p=0.0000
- E8_question_splitting vs E0_vector (irrelevant_ratio): Δ=-0.5871, 95% CI [-0.6384, -0.5369], p=1.0000
- E8_question_splitting vs E0_vector (tokens): Δ=-1080.6700, 95% CI [-1176.8400, -986.2300], p=1.0000
- E8g_splitting_no_graph vs E0_vector (R@2): Δ=+0.2150, 95% CI [+0.1675, +0.2650], p=0.0000
- E8g_splitting_no_graph vs E0_vector (R@5): Δ=+0.2550, 95% CI [+0.2075, +0.3025], p=0.0000
- E8g_splitting_no_graph vs E0_vector (MRR): Δ=+0.0367, 95% CI [+0.0117, +0.0650], p=0.0000
- E8g_splitting_no_graph vs E0_vector (R@2000fill): Δ=+0.2275, 95% CI [+0.1800, +0.2750], p=0.0000
- E8g_splitting_no_graph vs E0_vector (ctx_recall): Δ=+0.1750, 95% CI [+0.1300, +0.2225], p=0.0000
- E8g_splitting_no_graph vs E0_vector (irrelevant_ratio): Δ=-0.5855, 95% CI [-0.6312, -0.5403], p=1.0000
- E8g_splitting_no_graph vs E0_vector (tokens): Δ=-1102.2100, 95% CI [-1198.4000, -1011.0400], p=1.0000
- E9_splitting_final_pick vs E0_vector (R@2): Δ=+0.2150, 95% CI [+0.1650, +0.2650], p=0.0000
- E9_splitting_final_pick vs E0_vector (R@5): Δ=+0.2550, 95% CI [+0.2050, +0.3050], p=0.0000
- E9_splitting_final_pick vs E0_vector (MRR): Δ=+0.0367, 95% CI [+0.0117, +0.0650], p=0.0000
- E9_splitting_final_pick vs E0_vector (R@2000fill): Δ=+0.2275, 95% CI [+0.1800, +0.2750], p=0.0000
- E9_splitting_final_pick vs E0_vector (ctx_recall): Δ=+0.1925, 95% CI [+0.1475, +0.2400], p=0.0000
- E9_splitting_final_pick vs E0_vector (irrelevant_ratio): Δ=-0.7942, 95% CI [-0.8280, -0.7569], p=1.0000
- E9_splitting_final_pick vs E0_vector (tokens): Δ=-1194.5300, 95% CI [-1291.9100, -1101.3800], p=1.0000
- E0_vector vs E0p_hybrid_llm_pick (R@2): Δ=-0.1125, 95% CI [-0.1575, -0.0725], p=1.0000
- E0_vector vs E0p_hybrid_llm_pick (R@5): Δ=-0.0750, 95% CI [-0.1100, -0.0450], p=1.0000
- E0_vector vs E0p_hybrid_llm_pick (MRR): Δ=-0.0150, 95% CI [-0.0483, +0.0167], p=0.8334
- E0_vector vs E0p_hybrid_llm_pick (R@2000fill): Δ=-0.0325, 95% CI [-0.0625, -0.0075], p=0.9958
- E0_vector vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.0125, 95% CI [-0.0250, +0.0500], p=0.2742
- E0_vector vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.6797, 95% CI [+0.6111, +0.7412], p=0.0000
- E0_vector vs E0p_hybrid_llm_pick (tokens): Δ=+1077.0700, 95% CI [+944.0700, +1206.6900], p=0.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (R@2): Δ=-0.0800, 95% CI [-0.1175, -0.0450], p=1.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (R@5): Δ=-0.0600, 95% CI [-0.0925, -0.0325], p=1.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (MRR): Δ=-0.0317, 95% CI [-0.0617, -0.0050], p=0.9936
- E0h_hybrid vs E0p_hybrid_llm_pick (R@2000fill): Δ=-0.0100, 95% CI [-0.0250, +0.0000], p=1.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.0050, 95% CI [-0.0200, +0.0300], p=0.3776
- E0h_hybrid vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.6669, 95% CI [+0.6003, +0.7267], p=0.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (tokens): Δ=+946.2900, 95% CI [+830.0000, +1062.5100], p=0.0000
- E7_hops vs E0p_hybrid_llm_pick (R@2): Δ=-0.0475, 95% CI [-0.1025, +0.0075], p=0.9578
- E7_hops vs E0p_hybrid_llm_pick (R@5): Δ=+0.0950, 95% CI [+0.0375, +0.1500], p=0.0012
- E7_hops vs E0p_hybrid_llm_pick (MRR): Δ=-0.0160, 95% CI [-0.0543, +0.0200], p=0.7986
- E7_hops vs E0p_hybrid_llm_pick (R@2000fill): Δ=+0.1300, 95% CI [+0.0800, +0.1800], p=0.0000
- E7_hops vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.1275, 95% CI [+0.0675, +0.1825], p=0.0002
- E7_hops vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.3979, 95% CI [+0.2985, +0.4899], p=0.0000
- E7_hops vs E0p_hybrid_llm_pick (tokens): Δ=+388.3300, 95% CI [+238.0800, +530.1700], p=0.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (R@2): Δ=+0.0875, 95% CI [+0.0450, +0.1325], p=0.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (R@5): Δ=+0.1700, 95% CI [+0.1275, +0.2150], p=0.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (MRR): Δ=+0.0137, 95% CI [-0.0123, +0.0403], p=0.1492
- E8_question_splitting vs E0p_hybrid_llm_pick (R@2000fill): Δ=+0.1950, 95% CI [+0.1500, +0.2425], p=0.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.1875, 95% CI [+0.1400, +0.2350], p=0.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.0925, 95% CI [+0.0052, +0.1733], p=0.0176
- E8_question_splitting vs E0p_hybrid_llm_pick (tokens): Δ=-3.6000, 95% CI [-116.2800, +103.0500], p=0.5186
- E8g_splitting_no_graph vs E0p_hybrid_llm_pick (R@2): Δ=+0.1025, 95% CI [+0.0650, +0.1425], p=0.0000
- E8g_splitting_no_graph vs E0p_hybrid_llm_pick (R@5): Δ=+0.1800, 95% CI [+0.1350, +0.2275], p=0.0000
- E8g_splitting_no_graph vs E0p_hybrid_llm_pick (MRR): Δ=+0.0217, 95% CI [+0.0050, +0.0450], p=0.0164
- E8g_splitting_no_graph vs E0p_hybrid_llm_pick (R@2000fill): Δ=+0.1950, 95% CI [+0.1500, +0.2425], p=0.0000
- E8g_splitting_no_graph vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.1875, 95% CI [+0.1400, +0.2350], p=0.0000
- E8g_splitting_no_graph vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.0941, 95% CI [+0.0165, +0.1661], p=0.0088
- E8g_splitting_no_graph vs E0p_hybrid_llm_pick (tokens): Δ=-25.1400, 95% CI [-127.3600, +66.3400], p=0.6832
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (R@2): Δ=+0.1025, 95% CI [+0.0625, +0.1450], p=0.0000
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (R@5): Δ=+0.1800, 95% CI [+0.1350, +0.2275], p=0.0000
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (MRR): Δ=+0.0217, 95% CI [+0.0050, +0.0450], p=0.0164
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (R@2000fill): Δ=+0.1950, 95% CI [+0.1500, +0.2425], p=0.0000
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.2050, 95% CI [+0.1600, +0.2550], p=0.0000
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=-0.1146, 95% CI [-0.1806, -0.0545], p=1.0000
- E9_splitting_final_pick vs E0p_hybrid_llm_pick (tokens): Δ=-117.4600, 95% CI [-214.9600, -30.6200], p=0.9976
- E0_vector vs E8_question_splitting (R@2): Δ=-0.2000, 95% CI [-0.2525, -0.1500], p=1.0000
- E0_vector vs E8_question_splitting (R@5): Δ=-0.2450, 95% CI [-0.2950, -0.1975], p=1.0000
- E0_vector vs E8_question_splitting (MRR): Δ=-0.0287, 95% CI [-0.0603, +0.0020], p=0.9648
- E0_vector vs E8_question_splitting (R@2000fill): Δ=-0.2275, 95% CI [-0.2750, -0.1800], p=1.0000
- E0_vector vs E8_question_splitting (ctx_recall): Δ=-0.1750, 95% CI [-0.2225, -0.1300], p=1.0000
- E0_vector vs E8_question_splitting (irrelevant_ratio): Δ=+0.5871, 95% CI [+0.5369, +0.6384], p=0.0000
- E0_vector vs E8_question_splitting (tokens): Δ=+1080.6700, 95% CI [+986.2300, +1176.8400], p=0.0000
- E0h_hybrid vs E8_question_splitting (R@2): Δ=-0.1675, 95% CI [-0.2200, -0.1200], p=1.0000
- E0h_hybrid vs E8_question_splitting (R@5): Δ=-0.2300, 95% CI [-0.2800, -0.1850], p=1.0000
- E0h_hybrid vs E8_question_splitting (MRR): Δ=-0.0453, 95% CI [-0.0833, -0.0107], p=0.9950
- E0h_hybrid vs E8_question_splitting (R@2000fill): Δ=-0.2050, 95% CI [-0.2525, -0.1600], p=1.0000
- E0h_hybrid vs E8_question_splitting (ctx_recall): Δ=-0.1825, 95% CI [-0.2300, -0.1350], p=1.0000
- E0h_hybrid vs E8_question_splitting (irrelevant_ratio): Δ=+0.5744, 95% CI [+0.5252, +0.6247], p=0.0000
- E0h_hybrid vs E8_question_splitting (tokens): Δ=+949.8900, 95% CI [+869.8300, +1032.8800], p=0.0000
- E7_hops vs E8_question_splitting (R@2): Δ=-0.1350, 95% CI [-0.1850, -0.0800], p=1.0000
- E7_hops vs E8_question_splitting (R@5): Δ=-0.0750, 95% CI [-0.1250, -0.0300], p=0.9998
- E7_hops vs E8_question_splitting (MRR): Δ=-0.0297, 95% CI [-0.0587, -0.0067], p=1.0000
- E7_hops vs E8_question_splitting (R@2000fill): Δ=-0.0650, 95% CI [-0.1025, -0.0300], p=1.0000
- E7_hops vs E8_question_splitting (ctx_recall): Δ=-0.0600, 95% CI [-0.1075, -0.0150], p=0.9972
- E7_hops vs E8_question_splitting (irrelevant_ratio): Δ=+0.3054, 95% CI [+0.2519, +0.3587], p=0.0000
- E7_hops vs E8_question_splitting (tokens): Δ=+391.9300, 95% CI [+304.4700, +484.1500], p=0.0000
- E0p_hybrid_llm_pick vs E8_question_splitting (R@2): Δ=-0.0875, 95% CI [-0.1325, -0.0450], p=1.0000
- E0p_hybrid_llm_pick vs E8_question_splitting (R@5): Δ=-0.1700, 95% CI [-0.2150, -0.1275], p=1.0000
- E0p_hybrid_llm_pick vs E8_question_splitting (MRR): Δ=-0.0137, 95% CI [-0.0403, +0.0123], p=0.8556
- E0p_hybrid_llm_pick vs E8_question_splitting (R@2000fill): Δ=-0.1950, 95% CI [-0.2425, -0.1500], p=1.0000
- E0p_hybrid_llm_pick vs E8_question_splitting (ctx_recall): Δ=-0.1875, 95% CI [-0.2350, -0.1400], p=1.0000
- E0p_hybrid_llm_pick vs E8_question_splitting (irrelevant_ratio): Δ=-0.0925, 95% CI [-0.1733, -0.0052], p=0.9824
- E0p_hybrid_llm_pick vs E8_question_splitting (tokens): Δ=+3.6000, 95% CI [-103.0500, +116.2800], p=0.4814
- E8g_splitting_no_graph vs E8_question_splitting (R@2): Δ=+0.0150, 95% CI [+0.0000, +0.0350], p=0.0480
- E8g_splitting_no_graph vs E8_question_splitting (R@5): Δ=+0.0100, 95% CI [+0.0000, +0.0250], p=0.1348
- E8g_splitting_no_graph vs E8_question_splitting (MRR): Δ=+0.0080, 95% CI [+0.0000, +0.0240], p=0.3718
- E8g_splitting_no_graph vs E8_question_splitting (R@2000fill): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E8g_splitting_no_graph vs E8_question_splitting (ctx_recall): Δ=+0.0000, 95% CI [-0.0150, +0.0150], p=0.6498
- E8g_splitting_no_graph vs E8_question_splitting (irrelevant_ratio): Δ=+0.0016, 95% CI [-0.0327, +0.0355], p=0.4660
- E8g_splitting_no_graph vs E8_question_splitting (tokens): Δ=-21.5400, 95% CI [-65.3000, +14.7900], p=0.8578
- E9_splitting_final_pick vs E8_question_splitting (R@2): Δ=+0.0150, 95% CI [+0.0000, +0.0350], p=0.0476
- E9_splitting_final_pick vs E8_question_splitting (R@5): Δ=+0.0100, 95% CI [+0.0000, +0.0250], p=0.0416
- E9_splitting_final_pick vs E8_question_splitting (MRR): Δ=+0.0080, 95% CI [+0.0000, +0.0240], p=0.3718
- E9_splitting_final_pick vs E8_question_splitting (R@2000fill): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E9_splitting_final_pick vs E8_question_splitting (ctx_recall): Δ=+0.0175, 95% CI [+0.0025, +0.0375], p=0.0228
- E9_splitting_final_pick vs E8_question_splitting (irrelevant_ratio): Δ=-0.2071, 95% CI [-0.2533, -0.1606], p=1.0000
- E9_splitting_final_pick vs E8_question_splitting (tokens): Δ=-113.8600, 95% CI [-165.3300, -72.4800], p=1.0000
- E0_vector vs E8g_splitting_no_graph (R@2): Δ=-0.2150, 95% CI [-0.2650, -0.1675], p=1.0000
- E0_vector vs E8g_splitting_no_graph (R@5): Δ=-0.2550, 95% CI [-0.3025, -0.2075], p=1.0000
- E0_vector vs E8g_splitting_no_graph (MRR): Δ=-0.0367, 95% CI [-0.0650, -0.0117], p=1.0000
- E0_vector vs E8g_splitting_no_graph (R@2000fill): Δ=-0.2275, 95% CI [-0.2750, -0.1800], p=1.0000
- E0_vector vs E8g_splitting_no_graph (ctx_recall): Δ=-0.1750, 95% CI [-0.2225, -0.1300], p=1.0000
- E0_vector vs E8g_splitting_no_graph (irrelevant_ratio): Δ=+0.5855, 95% CI [+0.5403, +0.6312], p=0.0000
- E0_vector vs E8g_splitting_no_graph (tokens): Δ=+1102.2100, 95% CI [+1011.0400, +1198.4000], p=0.0000
- E0h_hybrid vs E8g_splitting_no_graph (R@2): Δ=-0.1825, 95% CI [-0.2325, -0.1375], p=1.0000
- E0h_hybrid vs E8g_splitting_no_graph (R@5): Δ=-0.2400, 95% CI [-0.2875, -0.1950], p=1.0000
- E0h_hybrid vs E8g_splitting_no_graph (MRR): Δ=-0.0533, 95% CI [-0.0883, -0.0250], p=1.0000
- E0h_hybrid vs E8g_splitting_no_graph (R@2000fill): Δ=-0.2050, 95% CI [-0.2525, -0.1600], p=1.0000
- E0h_hybrid vs E8g_splitting_no_graph (ctx_recall): Δ=-0.1825, 95% CI [-0.2300, -0.1350], p=1.0000
- E0h_hybrid vs E8g_splitting_no_graph (irrelevant_ratio): Δ=+0.5728, 95% CI [+0.5284, +0.6177], p=0.0000
- E0h_hybrid vs E8g_splitting_no_graph (tokens): Δ=+971.4300, 95% CI [+894.2400, +1049.0600], p=0.0000
- E7_hops vs E8g_splitting_no_graph (R@2): Δ=-0.1500, 95% CI [-0.2050, -0.0950], p=1.0000
- E7_hops vs E8g_splitting_no_graph (R@5): Δ=-0.0850, 95% CI [-0.1350, -0.0375], p=1.0000
- E7_hops vs E8g_splitting_no_graph (MRR): Δ=-0.0377, 95% CI [-0.0703, -0.0117], p=1.0000
- E7_hops vs E8g_splitting_no_graph (R@2000fill): Δ=-0.0650, 95% CI [-0.1025, -0.0300], p=1.0000
- E7_hops vs E8g_splitting_no_graph (ctx_recall): Δ=-0.0600, 95% CI [-0.1075, -0.0150], p=0.9974
- E7_hops vs E8g_splitting_no_graph (irrelevant_ratio): Δ=+0.3037, 95% CI [+0.2421, +0.3655], p=0.0000
- E7_hops vs E8g_splitting_no_graph (tokens): Δ=+413.4700, 95% CI [+319.1500, +510.8900], p=0.0000
- E0p_hybrid_llm_pick vs E8g_splitting_no_graph (R@2): Δ=-0.1025, 95% CI [-0.1425, -0.0650], p=1.0000
- E0p_hybrid_llm_pick vs E8g_splitting_no_graph (R@5): Δ=-0.1800, 95% CI [-0.2275, -0.1350], p=1.0000
- E0p_hybrid_llm_pick vs E8g_splitting_no_graph (MRR): Δ=-0.0217, 95% CI [-0.0450, -0.0050], p=1.0000
- E0p_hybrid_llm_pick vs E8g_splitting_no_graph (R@2000fill): Δ=-0.1950, 95% CI [-0.2425, -0.1500], p=1.0000
- E0p_hybrid_llm_pick vs E8g_splitting_no_graph (ctx_recall): Δ=-0.1875, 95% CI [-0.2350, -0.1400], p=1.0000
- E0p_hybrid_llm_pick vs E8g_splitting_no_graph (irrelevant_ratio): Δ=-0.0941, 95% CI [-0.1661, -0.0165], p=0.9912
- E0p_hybrid_llm_pick vs E8g_splitting_no_graph (tokens): Δ=+25.1400, 95% CI [-66.3400, +127.3600], p=0.3168
- E8_question_splitting vs E8g_splitting_no_graph (R@2): Δ=-0.0150, 95% CI [-0.0350, +0.0000], p=1.0000
- E8_question_splitting vs E8g_splitting_no_graph (R@5): Δ=-0.0100, 95% CI [-0.0250, +0.0000], p=1.0000
- E8_question_splitting vs E8g_splitting_no_graph (MRR): Δ=-0.0080, 95% CI [-0.0240, +0.0000], p=1.0000
- E8_question_splitting vs E8g_splitting_no_graph (R@2000fill): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E8_question_splitting vs E8g_splitting_no_graph (ctx_recall): Δ=+0.0000, 95% CI [-0.0150, +0.0150], p=0.6620
- E8_question_splitting vs E8g_splitting_no_graph (irrelevant_ratio): Δ=-0.0016, 95% CI [-0.0355, +0.0327], p=0.5340
- E8_question_splitting vs E8g_splitting_no_graph (tokens): Δ=+21.5400, 95% CI [-14.7900, +65.3000], p=0.1422
- E9_splitting_final_pick vs E8g_splitting_no_graph (R@2): Δ=+0.0000, 95% CI [-0.0150, +0.0150], p=0.6502
- E9_splitting_final_pick vs E8g_splitting_no_graph (R@5): Δ=+0.0000, 95% CI [-0.0200, +0.0175], p=0.5460
- E9_splitting_final_pick vs E8g_splitting_no_graph (MRR): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E9_splitting_final_pick vs E8g_splitting_no_graph (R@2000fill): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E9_splitting_final_pick vs E8g_splitting_no_graph (ctx_recall): Δ=+0.0175, 95% CI [+0.0025, +0.0375], p=0.0248
- E9_splitting_final_pick vs E8g_splitting_no_graph (irrelevant_ratio): Δ=-0.2087, 95% CI [-0.2513, -0.1682], p=1.0000
- E9_splitting_final_pick vs E8g_splitting_no_graph (tokens): Δ=-92.3200, 95% CI [-125.9600, -60.6600], p=1.0000
- E0_vector vs E0h_hybrid (R@2): Δ=-0.0325, 95% CI [-0.0675, +0.0000], p=0.9824
- E0_vector vs E0h_hybrid (R@5): Δ=-0.0150, 95% CI [-0.0400, +0.0075], p=0.9116
- E0_vector vs E0h_hybrid (MRR): Δ=+0.0167, 95% CI [-0.0150, +0.0483], p=0.1510
- E0_vector vs E0h_hybrid (R@2000fill): Δ=-0.0225, 95% CI [-0.0550, +0.0075], p=0.9316
- E0_vector vs E0h_hybrid (ctx_recall): Δ=+0.0075, 95% CI [-0.0200, +0.0325], p=0.3156
- E0_vector vs E0h_hybrid (irrelevant_ratio): Δ=+0.0127, 95% CI [+0.0015, +0.0247], p=0.0128
- E0_vector vs E0h_hybrid (tokens): Δ=+130.7800, 95% CI [+43.8700, +222.0000], p=0.0016
- E7_hops vs E0h_hybrid (R@2): Δ=+0.0325, 95% CI [-0.0175, +0.0825], p=0.1018
- E7_hops vs E0h_hybrid (R@5): Δ=+0.1550, 95% CI [+0.1025, +0.2050], p=0.0000
- E7_hops vs E0h_hybrid (MRR): Δ=+0.0157, 95% CI [-0.0253, +0.0570], p=0.2204
- E7_hops vs E0h_hybrid (R@2000fill): Δ=+0.1400, 95% CI [+0.0925, +0.1875], p=0.0000
- E7_hops vs E0h_hybrid (ctx_recall): Δ=+0.1225, 95% CI [+0.0725, +0.1725], p=0.0000
- E7_hops vs E0h_hybrid (irrelevant_ratio): Δ=-0.2690, 95% CI [-0.3329, -0.2104], p=1.0000
- E7_hops vs E0h_hybrid (tokens): Δ=-557.9600, 95% CI [-671.3700, -448.7600], p=1.0000
- E0p_hybrid_llm_pick vs E0h_hybrid (R@2): Δ=+0.0800, 95% CI [+0.0450, +0.1175], p=0.0000
- E0p_hybrid_llm_pick vs E0h_hybrid (R@5): Δ=+0.0600, 95% CI [+0.0325, +0.0925], p=0.0000
- E0p_hybrid_llm_pick vs E0h_hybrid (MRR): Δ=+0.0317, 95% CI [+0.0050, +0.0617], p=0.0148
- E0p_hybrid_llm_pick vs E0h_hybrid (R@2000fill): Δ=+0.0100, 95% CI [+0.0000, +0.0250], p=0.1320
- E0p_hybrid_llm_pick vs E0h_hybrid (ctx_recall): Δ=-0.0050, 95% CI [-0.0300, +0.0200], p=0.6916
- E0p_hybrid_llm_pick vs E0h_hybrid (irrelevant_ratio): Δ=-0.6669, 95% CI [-0.7267, -0.6003], p=1.0000
- E0p_hybrid_llm_pick vs E0h_hybrid (tokens): Δ=-946.2900, 95% CI [-1062.5100, -830.0000], p=1.0000
- E8_question_splitting vs E0h_hybrid (R@2): Δ=+0.1675, 95% CI [+0.1200, +0.2200], p=0.0000
- E8_question_splitting vs E0h_hybrid (R@5): Δ=+0.2300, 95% CI [+0.1850, +0.2800], p=0.0000
- E8_question_splitting vs E0h_hybrid (MRR): Δ=+0.0453, 95% CI [+0.0107, +0.0833], p=0.0050
- E8_question_splitting vs E0h_hybrid (R@2000fill): Δ=+0.2050, 95% CI [+0.1600, +0.2525], p=0.0000
- E8_question_splitting vs E0h_hybrid (ctx_recall): Δ=+0.1825, 95% CI [+0.1350, +0.2300], p=0.0000
- E8_question_splitting vs E0h_hybrid (irrelevant_ratio): Δ=-0.5744, 95% CI [-0.6247, -0.5252], p=1.0000
- E8_question_splitting vs E0h_hybrid (tokens): Δ=-949.8900, 95% CI [-1032.8800, -869.8300], p=1.0000
- E8g_splitting_no_graph vs E0h_hybrid (R@2): Δ=+0.1825, 95% CI [+0.1375, +0.2325], p=0.0000
- E8g_splitting_no_graph vs E0h_hybrid (R@5): Δ=+0.2400, 95% CI [+0.1950, +0.2875], p=0.0000
- E8g_splitting_no_graph vs E0h_hybrid (MRR): Δ=+0.0533, 95% CI [+0.0250, +0.0883], p=0.0000
- E8g_splitting_no_graph vs E0h_hybrid (R@2000fill): Δ=+0.2050, 95% CI [+0.1600, +0.2525], p=0.0000
- E8g_splitting_no_graph vs E0h_hybrid (ctx_recall): Δ=+0.1825, 95% CI [+0.1350, +0.2300], p=0.0000
- E8g_splitting_no_graph vs E0h_hybrid (irrelevant_ratio): Δ=-0.5728, 95% CI [-0.6177, -0.5284], p=1.0000
- E8g_splitting_no_graph vs E0h_hybrid (tokens): Δ=-971.4300, 95% CI [-1049.0600, -894.2400], p=1.0000
- E9_splitting_final_pick vs E0h_hybrid (R@2): Δ=+0.1825, 95% CI [+0.1375, +0.2300], p=0.0000
- E9_splitting_final_pick vs E0h_hybrid (R@5): Δ=+0.2400, 95% CI [+0.1925, +0.2900], p=0.0000
- E9_splitting_final_pick vs E0h_hybrid (MRR): Δ=+0.0533, 95% CI [+0.0250, +0.0883], p=0.0000
- E9_splitting_final_pick vs E0h_hybrid (R@2000fill): Δ=+0.2050, 95% CI [+0.1600, +0.2525], p=0.0000
- E9_splitting_final_pick vs E0h_hybrid (ctx_recall): Δ=+0.2000, 95% CI [+0.1550, +0.2475], p=0.0000
- E9_splitting_final_pick vs E0h_hybrid (irrelevant_ratio): Δ=-0.7815, 95% CI [-0.8159, -0.7426], p=1.0000
- E9_splitting_final_pick vs E0h_hybrid (tokens): Δ=-1063.7500, 95% CI [-1148.3000, -981.3900], p=1.0000
