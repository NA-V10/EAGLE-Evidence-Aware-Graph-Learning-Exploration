# EAGLE retrieval experiment — musique.json

```
{
  "dataset": "data/hipporag2/musique.json",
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
      "hits": 96939,
      "misses": 211
    },
    "embedding_requests": 211,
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
  "index_seconds": 215.7,
  "python": "3.14.6",
  "platform": "Windows-11-10.0.26300-SP0",
  "timestamp": "2026-12-12T06:00:17.521496+00:00",
  "question_splitting": {
    "cap_inr": 25.0,
    "spent_this_run_inr": 7.491,
    "spent_total_inr": 12.109,
    "llm_calls": 476,
    "cached": 13,
    "fallbacks": 0
  }
}
```

| system | R@2 | R@5 | AR@5 | MRR | nDCG@10 | R@1000fill | R@2000fill | ctx_recall | irrelevant_ratio | tokens_mean | latency_p50_ms | latency_p95_ms | abstain_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E0_vector | 0.35 | 0.5558 | 0.22 | 0.7507 | 0.5739 | 0.5858 | 0.6783 | 0.6625 | 0.8747 | 1581.5 | 5.43 | 7.64 | 0.0 |
| E0h_hybrid | 0.4033 | 0.53 | 0.17 | 0.8203 | 0.5897 | 0.57 | 0.6542 | 0.6375 | 0.874 | 1549.7 | 14.33 | 32.95 | 0.0 |
| E7_hops | 0.3933 | 0.5617 | 0.22 | 0.7255 | 0.5663 | 0.6017 | 0.6842 | 0.6625 | 0.8636 | 1470.8 | 403.11 | 1055.88 | 0.03 |
| E0p_hybrid_llm_pick | 0.6042 | 0.6633 | 0.34 | 0.9307 | 0.7155 | 0.6692 | 0.6908 | 0.6267 | 0.2852 | 378.7 | 2067.57 | 4158.12 | 0.0 |
| E8_question_splitting | 0.4542 | 0.71 | 0.42 | 0.7922 | 0.6875 | 0.7383 | 0.8058 | 0.7342 | 0.5668 | 680.1 | 6883.51 | 12503.44 | 0.03 |

Paired bootstrap (5k resamples), delta = system − baseline. For irrelevant_ratio and tokens, negative is better (p is the probability the system is NOT higher):

- E0h_hybrid vs E0_vector (R@2): Δ=+0.0533, 95% CI [+0.0125, +0.0967], p=0.0046
- E0h_hybrid vs E0_vector (R@5): Δ=-0.0258, 95% CI [-0.0742, +0.0208], p=0.8500
- E0h_hybrid vs E0_vector (MRR): Δ=+0.0695, 95% CI [+0.0117, +0.1267], p=0.0070
- E0h_hybrid vs E0_vector (R@2000fill): Δ=-0.0242, 95% CI [-0.0675, +0.0150], p=0.8788
- E0h_hybrid vs E0_vector (ctx_recall): Δ=-0.0250, 95% CI [-0.0750, +0.0242], p=0.8454
- E0h_hybrid vs E0_vector (irrelevant_ratio): Δ=-0.0007, 95% CI [-0.0110, +0.0097], p=0.5384
- E0h_hybrid vs E0_vector (tokens): Δ=-31.8500, 95% CI [-73.6300, +10.3900], p=0.9264
- E7_hops vs E0_vector (R@2): Δ=+0.0433, 95% CI [-0.0125, +0.1008], p=0.0680
- E7_hops vs E0_vector (R@5): Δ=+0.0058, 95% CI [-0.0458, +0.0558], p=0.4022
- E7_hops vs E0_vector (MRR): Δ=-0.0252, 95% CI [-0.1072, +0.0595], p=0.7114
- E7_hops vs E0_vector (R@2000fill): Δ=+0.0058, 95% CI [-0.0300, +0.0408], p=0.3718
- E7_hops vs E0_vector (ctx_recall): Δ=+0.0000, 95% CI [-0.0442, +0.0442], p=0.5028
- E7_hops vs E0_vector (irrelevant_ratio): Δ=-0.0111, 95% CI [-0.0240, +0.0015], p=0.9572
- E7_hops vs E0_vector (tokens): Δ=-110.7100, 95% CI [-160.1200, -65.3300], p=1.0000
- E0p_hybrid_llm_pick vs E0_vector (R@2): Δ=+0.2542, 95% CI [+0.2000, +0.3108], p=0.0000
- E0p_hybrid_llm_pick vs E0_vector (R@5): Δ=+0.1075, 95% CI [+0.0550, +0.1617], p=0.0000
- E0p_hybrid_llm_pick vs E0_vector (MRR): Δ=+0.1800, 95% CI [+0.1102, +0.2534], p=0.0000
- E0p_hybrid_llm_pick vs E0_vector (R@2000fill): Δ=+0.0125, 95% CI [-0.0375, +0.0608], p=0.3144
- E0p_hybrid_llm_pick vs E0_vector (ctx_recall): Δ=-0.0358, 95% CI [-0.1000, +0.0242], p=0.8720
- E0p_hybrid_llm_pick vs E0_vector (irrelevant_ratio): Δ=-0.5895, 95% CI [-0.6595, -0.5126], p=1.0000
- E0p_hybrid_llm_pick vs E0_vector (tokens): Δ=-1202.8300, 95% CI [-1305.6600, -1098.1000], p=1.0000
- E8_question_splitting vs E0_vector (R@2): Δ=+0.1042, 95% CI [+0.0467, +0.1617], p=0.0000
- E8_question_splitting vs E0_vector (R@5): Δ=+0.1542, 95% CI [+0.0958, +0.2117], p=0.0000
- E8_question_splitting vs E0_vector (MRR): Δ=+0.0414, 95% CI [-0.0337, +0.1182], p=0.1426
- E8_question_splitting vs E0_vector (R@2000fill): Δ=+0.1275, 95% CI [+0.0792, +0.1758], p=0.0000
- E8_question_splitting vs E0_vector (ctx_recall): Δ=+0.0717, 95% CI [+0.0133, +0.1300], p=0.0090
- E8_question_splitting vs E0_vector (irrelevant_ratio): Δ=-0.3079, 95% CI [-0.3629, -0.2538], p=1.0000
- E8_question_splitting vs E0_vector (tokens): Δ=-901.4300, 95% CI [-979.6600, -820.7000], p=1.0000
- E0_vector vs E0p_hybrid_llm_pick (R@2): Δ=-0.2542, 95% CI [-0.3108, -0.2000], p=1.0000
- E0_vector vs E0p_hybrid_llm_pick (R@5): Δ=-0.1075, 95% CI [-0.1617, -0.0550], p=1.0000
- E0_vector vs E0p_hybrid_llm_pick (MRR): Δ=-0.1800, 95% CI [-0.2534, -0.1102], p=1.0000
- E0_vector vs E0p_hybrid_llm_pick (R@2000fill): Δ=-0.0125, 95% CI [-0.0608, +0.0375], p=0.6886
- E0_vector vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.0358, 95% CI [-0.0242, +0.1000], p=0.1280
- E0_vector vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.5895, 95% CI [+0.5126, +0.6595], p=0.0000
- E0_vector vs E0p_hybrid_llm_pick (tokens): Δ=+1202.8300, 95% CI [+1098.1000, +1305.6600], p=0.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (R@2): Δ=-0.2008, 95% CI [-0.2583, -0.1467], p=1.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (R@5): Δ=-0.1333, 95% CI [-0.1800, -0.0900], p=1.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (MRR): Δ=-0.1105, 95% CI [-0.1774, -0.0467], p=0.9998
- E0h_hybrid vs E0p_hybrid_llm_pick (R@2000fill): Δ=-0.0367, 95% CI [-0.0600, -0.0158], p=1.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.0108, 95% CI [-0.0225, +0.0458], p=0.2704
- E0h_hybrid vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.5888, 95% CI [+0.5159, +0.6560], p=0.0000
- E0h_hybrid vs E0p_hybrid_llm_pick (tokens): Δ=+1170.9800, 95% CI [+1067.8300, +1271.1700], p=0.0000
- E7_hops vs E0p_hybrid_llm_pick (R@2): Δ=-0.2108, 95% CI [-0.2692, -0.1558], p=1.0000
- E7_hops vs E0p_hybrid_llm_pick (R@5): Δ=-0.1017, 95% CI [-0.1508, -0.0558], p=1.0000
- E7_hops vs E0p_hybrid_llm_pick (MRR): Δ=-0.2052, 95% CI [-0.2773, -0.1361], p=1.0000
- E7_hops vs E0p_hybrid_llm_pick (R@2000fill): Δ=-0.0067, 95% CI [-0.0467, +0.0358], p=0.6250
- E7_hops vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.0358, 95% CI [-0.0050, +0.0817], p=0.0454
- E7_hops vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.5784, 95% CI [+0.5042, +0.6462], p=0.0000
- E7_hops vs E0p_hybrid_llm_pick (tokens): Δ=+1092.1200, 95% CI [+984.9000, +1193.7400], p=0.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (R@2): Δ=-0.1500, 95% CI [-0.2183, -0.0833], p=1.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (R@5): Δ=+0.0467, 95% CI [-0.0092, +0.1025], p=0.0544
- E8_question_splitting vs E0p_hybrid_llm_pick (MRR): Δ=-0.1386, 95% CI [-0.2013, -0.0760], p=1.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (R@2000fill): Δ=+0.1150, 95% CI [+0.0642, +0.1675], p=0.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (ctx_recall): Δ=+0.1075, 95% CI [+0.0450, +0.1733], p=0.0002
- E8_question_splitting vs E0p_hybrid_llm_pick (irrelevant_ratio): Δ=+0.2816, 95% CI [+0.1900, +0.3677], p=0.0000
- E8_question_splitting vs E0p_hybrid_llm_pick (tokens): Δ=+301.4000, 95% CI [+194.0000, +409.1000], p=0.0000
- E0_vector vs E0h_hybrid (R@2): Δ=-0.0533, 95% CI [-0.0967, -0.0125], p=0.9954
- E0_vector vs E0h_hybrid (R@5): Δ=+0.0258, 95% CI [-0.0208, +0.0742], p=0.1514
- E0_vector vs E0h_hybrid (MRR): Δ=-0.0695, 95% CI [-0.1267, -0.0117], p=0.9930
- E0_vector vs E0h_hybrid (R@2000fill): Δ=+0.0242, 95% CI [-0.0150, +0.0675], p=0.1214
- E0_vector vs E0h_hybrid (ctx_recall): Δ=+0.0250, 95% CI [-0.0242, +0.0750], p=0.1562
- E0_vector vs E0h_hybrid (irrelevant_ratio): Δ=+0.0007, 95% CI [-0.0097, +0.0110], p=0.4616
- E0_vector vs E0h_hybrid (tokens): Δ=+31.8500, 95% CI [-10.3900, +73.6300], p=0.0738
- E7_hops vs E0h_hybrid (R@2): Δ=-0.0100, 95% CI [-0.0558, +0.0383], p=0.6660
- E7_hops vs E0h_hybrid (R@5): Δ=+0.0317, 95% CI [+0.0008, +0.0650], p=0.0230
- E7_hops vs E0h_hybrid (MRR): Δ=-0.0947, 95% CI [-0.1604, -0.0278], p=0.9960
- E7_hops vs E0h_hybrid (R@2000fill): Δ=+0.0300, 95% CI [-0.0050, +0.0667], p=0.0474
- E7_hops vs E0h_hybrid (ctx_recall): Δ=+0.0250, 95% CI [-0.0108, +0.0625], p=0.0876
- E7_hops vs E0h_hybrid (irrelevant_ratio): Δ=-0.0104, 95% CI [-0.0233, +0.0017], p=0.9532
- E7_hops vs E0h_hybrid (tokens): Δ=-78.8600, 95% CI [-121.4700, -39.5000], p=1.0000
- E0p_hybrid_llm_pick vs E0h_hybrid (R@2): Δ=+0.2008, 95% CI [+0.1467, +0.2583], p=0.0000
- E0p_hybrid_llm_pick vs E0h_hybrid (R@5): Δ=+0.1333, 95% CI [+0.0900, +0.1800], p=0.0000
- E0p_hybrid_llm_pick vs E0h_hybrid (MRR): Δ=+0.1105, 95% CI [+0.0467, +0.1774], p=0.0002
- E0p_hybrid_llm_pick vs E0h_hybrid (R@2000fill): Δ=+0.0367, 95% CI [+0.0158, +0.0600], p=0.0000
- E0p_hybrid_llm_pick vs E0h_hybrid (ctx_recall): Δ=-0.0108, 95% CI [-0.0458, +0.0225], p=0.7312
- E0p_hybrid_llm_pick vs E0h_hybrid (irrelevant_ratio): Δ=-0.5888, 95% CI [-0.6560, -0.5159], p=1.0000
- E0p_hybrid_llm_pick vs E0h_hybrid (tokens): Δ=-1170.9800, 95% CI [-1271.1700, -1067.8300], p=1.0000
- E8_question_splitting vs E0h_hybrid (R@2): Δ=+0.0508, 95% CI [-0.0033, +0.1067], p=0.0362
- E8_question_splitting vs E0h_hybrid (R@5): Δ=+0.1800, 95% CI [+0.1283, +0.2317], p=0.0000
- E8_question_splitting vs E0h_hybrid (MRR): Δ=-0.0281, 95% CI [-0.0895, +0.0343], p=0.8072
- E8_question_splitting vs E0h_hybrid (R@2000fill): Δ=+0.1517, 95% CI [+0.1067, +0.1992], p=0.0000
- E8_question_splitting vs E0h_hybrid (ctx_recall): Δ=+0.0967, 95% CI [+0.0458, +0.1492], p=0.0000
- E8_question_splitting vs E0h_hybrid (irrelevant_ratio): Δ=-0.3072, 95% CI [-0.3634, -0.2531], p=1.0000
- E8_question_splitting vs E0h_hybrid (tokens): Δ=-869.5800, 95% CI [-948.9200, -790.6600], p=1.0000
