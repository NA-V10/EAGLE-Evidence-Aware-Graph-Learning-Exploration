# EAGLE retrieval experiment — musique.json

```
{
  "dataset": "data/hipporag2/musique.json",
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
      "hits": 27065,
      "misses": 70563
    },
    "embedding_requests": 487,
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
  "index_seconds": 1430.6,
  "python": "3.14.6",
  "platform": "Windows-11-10.0.26300-SP0",
  "timestamp": "2026-12-12T03:50:00.461279+00:00"
}
```

| system | R@2 | R@5 | AR@5 | MRR | nDCG@10 | R@1000fill | R@2000fill | ctx_recall | irrelevant_ratio | tokens_mean | latency_p50_ms | latency_p95_ms | abstain_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E0_vector | 0.3712 | 0.555 | 0.205 | 0.7677 | 0.5837 | 0.5842 | 0.6825 | 0.6663 | 0.8715 | 1566.2 | 425.01 | 487.73 | 0.0 |
| E0h_hybrid | 0.3879 | 0.5196 | 0.15 | 0.8038 | 0.5734 | 0.5496 | 0.6454 | 0.6308 | 0.8726 | 1498.3 | 39.18 | 103.62 | 0.0 |
| E2_ppr | 0.3954 | 0.5312 | 0.155 | 0.8153 | 0.5868 | 0.58 | 0.6775 | 0.6042 | 0.7858 | 1129.9 | 728.06 | 1118.0 | 0.0 |
| E7_hops | 0.3325 | 0.5325 | 0.16 | 0.6863 | 0.5427 | 0.5854 | 0.6829 | 0.6608 | 0.8513 | 1439.1 | 1269.21 | 2748.39 | 0.045 |
| E0b_hybrid_E7_budget | 0.3879 | 0.5196 | 0.15 | 0.8038 | 0.5734 | 0.5496 | 0.6454 | 0.6154 | 0.8561 | 1362.7 | 1328.81 | 2659.84 | 0.0 |

Paired bootstrap (5k resamples), delta = system − baseline. For irrelevant_ratio and tokens, negative is better (p is the probability the system is NOT higher):

- E0_vector vs E0h_hybrid (R@5): Δ=+0.0354, 95% CI [+0.0054, +0.0663], p=0.0108
- E0_vector vs E0h_hybrid (R@2000fill): Δ=+0.0371, 95% CI [+0.0046, +0.0700], p=0.0122
- E0_vector vs E0h_hybrid (ctx_recall): Δ=+0.0354, 95% CI [-0.0004, +0.0725], p=0.0280
- E0_vector vs E0h_hybrid (irrelevant_ratio): Δ=-0.0010, 95% CI [-0.0090, +0.0068], p=0.5954
- E0_vector vs E0h_hybrid (tokens): Δ=+67.8400, 95% CI [+34.4900, +102.0000], p=0.0000
- E2_ppr vs E0h_hybrid (R@5): Δ=+0.0117, 95% CI [-0.0117, +0.0354], p=0.1632
- E2_ppr vs E0h_hybrid (R@2000fill): Δ=+0.0321, 95% CI [+0.0063, +0.0587], p=0.0062
- E2_ppr vs E0h_hybrid (ctx_recall): Δ=-0.0267, 95% CI [-0.0575, +0.0054], p=0.9514
- E2_ppr vs E0h_hybrid (irrelevant_ratio): Δ=-0.0867, 95% CI [-0.1130, -0.0617], p=1.0000
- E2_ppr vs E0h_hybrid (tokens): Δ=-368.3700, 95% CI [-429.1450, -309.6750], p=1.0000
- E7_hops vs E0h_hybrid (R@5): Δ=+0.0129, 95% CI [-0.0125, +0.0396], p=0.1700
- E7_hops vs E0h_hybrid (R@2000fill): Δ=+0.0375, 95% CI [+0.0117, +0.0646], p=0.0024
- E7_hops vs E0h_hybrid (ctx_recall): Δ=+0.0300, 95% CI [+0.0025, +0.0587], p=0.0166
- E7_hops vs E0h_hybrid (irrelevant_ratio): Δ=-0.0213, 95% CI [-0.0381, -0.0077], p=0.9986
- E7_hops vs E0h_hybrid (tokens): Δ=-59.1900, 95% CI [-96.6650, -25.0250], p=0.9998
- E0b_hybrid_E7_budget vs E0h_hybrid (R@5): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E0b_hybrid_E7_budget vs E0h_hybrid (R@2000fill): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E0b_hybrid_E7_budget vs E0h_hybrid (ctx_recall): Δ=-0.0154, 95% CI [-0.0292, -0.0029], p=0.9934
- E0b_hybrid_E7_budget vs E0h_hybrid (irrelevant_ratio): Δ=-0.0164, 95% CI [-0.0273, -0.0078], p=1.0000
- E0b_hybrid_E7_budget vs E0h_hybrid (tokens): Δ=-135.5750, 95% CI [-173.6650, -100.5150], p=1.0000
- E0_vector vs E2_ppr (R@5): Δ=+0.0238, 95% CI [-0.0117, +0.0587], p=0.0936
- E0_vector vs E2_ppr (R@2000fill): Δ=+0.0050, 95% CI [-0.0217, +0.0308], p=0.3526
- E0_vector vs E2_ppr (ctx_recall): Δ=+0.0621, 95% CI [+0.0283, +0.0963], p=0.0000
- E0_vector vs E2_ppr (irrelevant_ratio): Δ=+0.0857, 95% CI [+0.0606, +0.1121], p=0.0000
- E0_vector vs E2_ppr (tokens): Δ=+436.2100, 95% CI [+375.7750, +498.7200], p=0.0000
- E0h_hybrid vs E2_ppr (R@5): Δ=-0.0117, 95% CI [-0.0354, +0.0117], p=0.8380
- E0h_hybrid vs E2_ppr (R@2000fill): Δ=-0.0321, 95% CI [-0.0587, -0.0063], p=0.9938
- E0h_hybrid vs E2_ppr (ctx_recall): Δ=+0.0267, 95% CI [-0.0054, +0.0575], p=0.0492
- E0h_hybrid vs E2_ppr (irrelevant_ratio): Δ=+0.0867, 95% CI [+0.0617, +0.1130], p=0.0000
- E0h_hybrid vs E2_ppr (tokens): Δ=+368.3700, 95% CI [+309.6750, +429.1450], p=0.0000
- E7_hops vs E2_ppr (R@5): Δ=+0.0013, 95% CI [-0.0200, +0.0233], p=0.4572
- E7_hops vs E2_ppr (R@2000fill): Δ=+0.0054, 95% CI [-0.0058, +0.0175], p=0.1880
- E7_hops vs E2_ppr (ctx_recall): Δ=+0.0567, 95% CI [+0.0362, +0.0788], p=0.0000
- E7_hops vs E2_ppr (irrelevant_ratio): Δ=+0.0654, 95% CI [+0.0380, +0.0931], p=0.0000
- E7_hops vs E2_ppr (tokens): Δ=+309.1800, 95% CI [+250.1900, +369.6950], p=0.0000
- E0b_hybrid_E7_budget vs E2_ppr (R@5): Δ=-0.0117, 95% CI [-0.0354, +0.0117], p=0.8380
- E0b_hybrid_E7_budget vs E2_ppr (R@2000fill): Δ=-0.0321, 95% CI [-0.0587, -0.0063], p=0.9938
- E0b_hybrid_E7_budget vs E2_ppr (ctx_recall): Δ=+0.0113, 95% CI [-0.0217, +0.0429], p=0.2470
- E0b_hybrid_E7_budget vs E2_ppr (irrelevant_ratio): Δ=+0.0703, 95% CI [+0.0452, +0.0972], p=0.0000
- E0b_hybrid_E7_budget vs E2_ppr (tokens): Δ=+232.7950, 95% CI [+172.8250, +294.7750], p=0.0000
- E0_vector vs E0b_hybrid_E7_budget (R@5): Δ=+0.0354, 95% CI [+0.0054, +0.0663], p=0.0108
- E0_vector vs E0b_hybrid_E7_budget (R@2000fill): Δ=+0.0371, 95% CI [+0.0046, +0.0700], p=0.0122
- E0_vector vs E0b_hybrid_E7_budget (ctx_recall): Δ=+0.0508, 95% CI [+0.0163, +0.0867], p=0.0020
- E0_vector vs E0b_hybrid_E7_budget (irrelevant_ratio): Δ=+0.0154, 95% CI [+0.0038, +0.0285], p=0.0030
- E0_vector vs E0b_hybrid_E7_budget (tokens): Δ=+203.4150, 95% CI [+163.4350, +246.6700], p=0.0000
- E0h_hybrid vs E0b_hybrid_E7_budget (R@5): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E0h_hybrid vs E0b_hybrid_E7_budget (R@2000fill): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E0h_hybrid vs E0b_hybrid_E7_budget (ctx_recall): Δ=+0.0154, 95% CI [+0.0029, +0.0292], p=0.0072
- E0h_hybrid vs E0b_hybrid_E7_budget (irrelevant_ratio): Δ=+0.0164, 95% CI [+0.0078, +0.0273], p=0.0000
- E0h_hybrid vs E0b_hybrid_E7_budget (tokens): Δ=+135.5750, 95% CI [+100.5150, +173.6650], p=0.0000
- E2_ppr vs E0b_hybrid_E7_budget (R@5): Δ=+0.0117, 95% CI [-0.0117, +0.0354], p=0.1632
- E2_ppr vs E0b_hybrid_E7_budget (R@2000fill): Δ=+0.0321, 95% CI [+0.0063, +0.0587], p=0.0062
- E2_ppr vs E0b_hybrid_E7_budget (ctx_recall): Δ=-0.0113, 95% CI [-0.0429, +0.0217], p=0.7538
- E2_ppr vs E0b_hybrid_E7_budget (irrelevant_ratio): Δ=-0.0703, 95% CI [-0.0972, -0.0452], p=1.0000
- E2_ppr vs E0b_hybrid_E7_budget (tokens): Δ=-232.7950, 95% CI [-294.7750, -172.8250], p=1.0000
- E7_hops vs E0b_hybrid_E7_budget (R@5): Δ=+0.0129, 95% CI [-0.0125, +0.0396], p=0.1700
- E7_hops vs E0b_hybrid_E7_budget (R@2000fill): Δ=+0.0375, 95% CI [+0.0117, +0.0646], p=0.0024
- E7_hops vs E0b_hybrid_E7_budget (ctx_recall): Δ=+0.0454, 95% CI [+0.0183, +0.0737], p=0.0002
- E7_hops vs E0b_hybrid_E7_budget (irrelevant_ratio): Δ=-0.0049, 95% CI [-0.0152, +0.0040], p=0.8378
- E7_hops vs E0b_hybrid_E7_budget (tokens): Δ=+76.3850, 95% CI [+67.6150, +85.0300], p=0.0000
