# EAGLE retrieval experiment — hotpotqa.json

```
{
  "dataset": "data/hipporag2/hotpotqa.json",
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
      "hits": 27170,
      "misses": 61494
    },
    "embedding_requests": 449,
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
  "index_seconds": 900.4,
  "python": "3.14.6",
  "platform": "Windows-11-10.0.26300-SP0",
  "timestamp": "2026-12-12T04:20:29.304086+00:00"
}
```

| system | R@2 | R@5 | AR@5 | MRR | nDCG@10 | R@1000fill | R@2000fill | ctx_recall | irrelevant_ratio | tokens_mean | latency_p50_ms | latency_p95_ms | abstain_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E0_vector | 0.65 | 0.805 | 0.63 | 0.9062 | 0.8119 | 0.8525 | 0.895 | 0.8825 | 0.8851 | 1517.3 | 408.28 | 643.5 | 0.0 |
| E0h_hybrid | 0.62 | 0.8075 | 0.63 | 0.8945 | 0.8132 | 0.88 | 0.9425 | 0.9275 | 0.8762 | 1499.0 | 28.58 | 80.24 | 0.0 |
| E2_ppr | 0.5175 | 0.7775 | 0.595 | 0.8049 | 0.7542 | 0.87 | 0.9375 | 0.91 | 0.828 | 1253.9 | 731.14 | 958.68 | 0.0 |
| E7_hops | 0.555 | 0.815 | 0.65 | 0.8179 | 0.7784 | 0.885 | 0.94 | 0.93 | 0.8753 | 1490.9 | 920.74 | 2221.71 | 0.01 |
| E0b_hybrid_E7_budget | 0.62 | 0.8075 | 0.63 | 0.8945 | 0.8132 | 0.88 | 0.9425 | 0.9225 | 0.8712 | 1427.1 | 1363.93 | 4564.28 | 0.0 |

Paired bootstrap (5k resamples), delta = system − baseline. For irrelevant_ratio and tokens, negative is better (p is the probability the system is NOT higher):

- E0_vector vs E0h_hybrid (R@5): Δ=-0.0025, 95% CI [-0.0325, +0.0275], p=0.5962
- E0_vector vs E0h_hybrid (R@2000fill): Δ=-0.0475, 95% CI [-0.0725, -0.0225], p=1.0000
- E0_vector vs E0h_hybrid (ctx_recall): Δ=-0.0450, 95% CI [-0.0700, -0.0225], p=1.0000
- E0_vector vs E0h_hybrid (irrelevant_ratio): Δ=+0.0089, 95% CI [+0.0038, +0.0142], p=0.0002
- E0_vector vs E0h_hybrid (tokens): Δ=+18.3100, 95% CI [-10.5200, +47.5100], p=0.1096
- E2_ppr vs E0h_hybrid (R@5): Δ=-0.0300, 95% CI [-0.0650, +0.0050], p=0.9616
- E2_ppr vs E0h_hybrid (R@2000fill): Δ=-0.0050, 95% CI [-0.0225, +0.0125], p=0.7540
- E2_ppr vs E0h_hybrid (ctx_recall): Δ=-0.0175, 95% CI [-0.0375, +0.0025], p=0.9698
- E2_ppr vs E0h_hybrid (irrelevant_ratio): Δ=-0.0482, 95% CI [-0.0663, -0.0324], p=1.0000
- E2_ppr vs E0h_hybrid (tokens): Δ=-245.0450, 95% CI [-302.9800, -188.4050], p=1.0000
- E7_hops vs E0h_hybrid (R@5): Δ=+0.0075, 95% CI [-0.0275, +0.0400], p=0.3594
- E7_hops vs E0h_hybrid (R@2000fill): Δ=-0.0025, 95% CI [-0.0200, +0.0150], p=0.6618
- E7_hops vs E0h_hybrid (ctx_recall): Δ=+0.0025, 95% CI [-0.0150, +0.0225], p=0.4446
- E7_hops vs E0h_hybrid (irrelevant_ratio): Δ=-0.0009, 95% CI [-0.0052, +0.0031], p=0.6700
- E7_hops vs E0h_hybrid (tokens): Δ=-8.1100, 95% CI [-35.6500, +16.8500], p=0.7228
- E0b_hybrid_E7_budget vs E0h_hybrid (R@5): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E0b_hybrid_E7_budget vs E0h_hybrid (R@2000fill): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E0b_hybrid_E7_budget vs E0h_hybrid (ctx_recall): Δ=-0.0050, 95% CI [-0.0150, +0.0050], p=0.9018
- E0b_hybrid_E7_budget vs E0h_hybrid (irrelevant_ratio): Δ=-0.0051, 95% CI [-0.0082, -0.0019], p=0.9984
- E0b_hybrid_E7_budget vs E0h_hybrid (tokens): Δ=-71.8700, 95% CI [-100.5250, -45.5750], p=1.0000
- E0_vector vs E2_ppr (R@5): Δ=+0.0275, 95% CI [-0.0125, +0.0700], p=0.0992
- E0_vector vs E2_ppr (R@2000fill): Δ=-0.0425, 95% CI [-0.0675, -0.0200], p=0.9998
- E0_vector vs E2_ppr (ctx_recall): Δ=-0.0275, 95% CI [-0.0525, -0.0050], p=0.9916
- E0_vector vs E2_ppr (irrelevant_ratio): Δ=+0.0571, 95% CI [+0.0410, +0.0752], p=0.0000
- E0_vector vs E2_ppr (tokens): Δ=+263.3550, 95% CI [+206.1950, +323.3400], p=0.0000
- E0h_hybrid vs E2_ppr (R@5): Δ=+0.0300, 95% CI [-0.0050, +0.0650], p=0.0496
- E0h_hybrid vs E2_ppr (R@2000fill): Δ=+0.0050, 95% CI [-0.0125, +0.0225], p=0.3362
- E0h_hybrid vs E2_ppr (ctx_recall): Δ=+0.0175, 95% CI [-0.0025, +0.0375], p=0.0568
- E0h_hybrid vs E2_ppr (irrelevant_ratio): Δ=+0.0482, 95% CI [+0.0324, +0.0663], p=0.0000
- E0h_hybrid vs E2_ppr (tokens): Δ=+245.0450, 95% CI [+188.4050, +302.9800], p=0.0000
- E7_hops vs E2_ppr (R@5): Δ=+0.0375, 95% CI [+0.0125, +0.0650], p=0.0038
- E7_hops vs E2_ppr (R@2000fill): Δ=+0.0025, 95% CI [-0.0050, +0.0125], p=0.3956
- E7_hops vs E2_ppr (ctx_recall): Δ=+0.0200, 95% CI [+0.0050, +0.0375], p=0.0052
- E7_hops vs E2_ppr (irrelevant_ratio): Δ=+0.0473, 95% CI [+0.0315, +0.0651], p=0.0000
- E7_hops vs E2_ppr (tokens): Δ=+236.9350, 95% CI [+180.8850, +293.8150], p=0.0000
- E0b_hybrid_E7_budget vs E2_ppr (R@5): Δ=+0.0300, 95% CI [-0.0050, +0.0650], p=0.0496
- E0b_hybrid_E7_budget vs E2_ppr (R@2000fill): Δ=+0.0050, 95% CI [-0.0125, +0.0225], p=0.3362
- E0b_hybrid_E7_budget vs E2_ppr (ctx_recall): Δ=+0.0125, 95% CI [-0.0075, +0.0325], p=0.1364
- E0b_hybrid_E7_budget vs E2_ppr (irrelevant_ratio): Δ=+0.0431, 95% CI [+0.0275, +0.0610], p=0.0000
- E0b_hybrid_E7_budget vs E2_ppr (tokens): Δ=+173.1750, 95% CI [+117.2750, +230.1850], p=0.0000
- E0_vector vs E0b_hybrid_E7_budget (R@5): Δ=-0.0025, 95% CI [-0.0325, +0.0275], p=0.5962
- E0_vector vs E0b_hybrid_E7_budget (R@2000fill): Δ=-0.0475, 95% CI [-0.0725, -0.0225], p=1.0000
- E0_vector vs E0b_hybrid_E7_budget (ctx_recall): Δ=-0.0400, 95% CI [-0.0650, -0.0175], p=0.9998
- E0_vector vs E0b_hybrid_E7_budget (irrelevant_ratio): Δ=+0.0140, 95% CI [+0.0089, +0.0195], p=0.0000
- E0_vector vs E0b_hybrid_E7_budget (tokens): Δ=+90.1800, 95% CI [+58.5900, +123.1350], p=0.0000
- E0h_hybrid vs E0b_hybrid_E7_budget (R@5): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E0h_hybrid vs E0b_hybrid_E7_budget (R@2000fill): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E0h_hybrid vs E0b_hybrid_E7_budget (ctx_recall): Δ=+0.0050, 95% CI [-0.0050, +0.0150], p=0.2254
- E0h_hybrid vs E0b_hybrid_E7_budget (irrelevant_ratio): Δ=+0.0051, 95% CI [+0.0019, +0.0082], p=0.0016
- E0h_hybrid vs E0b_hybrid_E7_budget (tokens): Δ=+71.8700, 95% CI [+45.5750, +100.5250], p=0.0000
- E2_ppr vs E0b_hybrid_E7_budget (R@5): Δ=-0.0300, 95% CI [-0.0650, +0.0050], p=0.9616
- E2_ppr vs E0b_hybrid_E7_budget (R@2000fill): Δ=-0.0050, 95% CI [-0.0225, +0.0125], p=0.7540
- E2_ppr vs E0b_hybrid_E7_budget (ctx_recall): Δ=-0.0125, 95% CI [-0.0325, +0.0075], p=0.9072
- E2_ppr vs E0b_hybrid_E7_budget (irrelevant_ratio): Δ=-0.0431, 95% CI [-0.0610, -0.0275], p=1.0000
- E2_ppr vs E0b_hybrid_E7_budget (tokens): Δ=-173.1750, 95% CI [-230.1850, -117.2750], p=1.0000
- E7_hops vs E0b_hybrid_E7_budget (R@5): Δ=+0.0075, 95% CI [-0.0275, +0.0400], p=0.3594
- E7_hops vs E0b_hybrid_E7_budget (R@2000fill): Δ=-0.0025, 95% CI [-0.0200, +0.0150], p=0.6618
- E7_hops vs E0b_hybrid_E7_budget (ctx_recall): Δ=+0.0075, 95% CI [-0.0100, +0.0250], p=0.2368
- E7_hops vs E0b_hybrid_E7_budget (irrelevant_ratio): Δ=+0.0041, 95% CI [+0.0008, +0.0072], p=0.0104
- E7_hops vs E0b_hybrid_E7_budget (tokens): Δ=+63.7600, 95% CI [+55.0750, +72.6200], p=0.0000
