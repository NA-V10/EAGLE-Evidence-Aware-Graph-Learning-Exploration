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
      "hits": 48672,
      "misses": 0
    },
    "embedding_requests": 0,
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
  "index_seconds": 62.8,
  "python": "3.14.6",
  "platform": "Windows-11-10.0.26300-SP0",
  "timestamp": "2026-12-12T03:03:40.241470+00:00"
}
```

| system | R@2 | R@5 | AR@5 | MRR | nDCG@10 | R@1000fill | R@2000fill | ctx_recall | irrelevant_ratio | tokens_mean | latency_p50_ms | latency_p95_ms | abstain_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E0_vector | 0.6038 | 0.6913 | 0.385 | 0.9596 | 0.7494 | 0.695 | 0.7262 | 0.735 | 0.8506 | 1606.9 | 3.03 | 5.28 | 0.0 |
| E0h_hybrid | 0.6338 | 0.6987 | 0.39 | 0.95 | 0.7534 | 0.7037 | 0.7488 | 0.7325 | 0.8338 | 1396.4 | 11.67 | 23.76 | 0.0 |
| E2_ppr | 0.5713 | 0.6937 | 0.385 | 0.9166 | 0.7279 | 0.6963 | 0.7425 | 0.7163 | 0.613 | 776.0 | 178.27 | 263.04 | 0.0 |
| E6_contradictions | 0.5637 | 0.6987 | 0.4 | 0.9051 | 0.7304 | 0.7125 | 0.7538 | 0.7262 | 0.6301 | 806.4 | 257.71 | 372.46 | 0.0 |
| E7_hops | 0.71 | 0.885 | 0.75 | 0.967 | 0.8916 | 0.88 | 0.91 | 0.8875 | 0.5065 | 788.9 | 196.12 | 273.54 | 0.0 |
| E0b_hybrid_E7_budget | 0.6338 | 0.6987 | 0.39 | 0.95 | 0.7534 | 0.7037 | 0.7488 | 0.6963 | 0.6226 | 723.8 | 213.19 | 343.66 | 0.0 |

Paired bootstrap (5k resamples), delta = system − baseline. For irrelevant_ratio and tokens, negative is better (p is the probability the system is NOT higher):

- E0_vector vs E0h_hybrid (R@5): Δ=-0.0075, 95% CI [-0.0262, +0.0112], p=0.7928
- E0_vector vs E0h_hybrid (R@2000fill): Δ=-0.0225, 95% CI [-0.0437, -0.0025], p=0.9888
- E0_vector vs E0h_hybrid (ctx_recall): Δ=+0.0025, 95% CI [-0.0150, +0.0200], p=0.4330
- E0_vector vs E0h_hybrid (irrelevant_ratio): Δ=+0.0168, 95% CI [+0.0090, +0.0244], p=0.0000
- E0_vector vs E0h_hybrid (tokens): Δ=+210.5700, 95% CI [+142.8100, +276.8950], p=0.0000
- E2_ppr vs E0h_hybrid (R@5): Δ=-0.0050, 95% CI [-0.0213, +0.0112], p=0.7516
- E2_ppr vs E0h_hybrid (R@2000fill): Δ=-0.0063, 95% CI [-0.0250, +0.0112], p=0.7740
- E2_ppr vs E0h_hybrid (ctx_recall): Δ=-0.0163, 95% CI [-0.0338, +0.0000], p=0.9790
- E2_ppr vs E0h_hybrid (irrelevant_ratio): Δ=-0.2208, 95% CI [-0.2599, -0.1854], p=1.0000
- E2_ppr vs E0h_hybrid (tokens): Δ=-620.3900, 95% CI [-701.8500, -540.8900], p=1.0000
- E6_contradictions vs E0h_hybrid (R@5): Δ=+0.0000, 95% CI [-0.0175, +0.0175], p=0.5212
- E6_contradictions vs E0h_hybrid (R@2000fill): Δ=+0.0050, 95% CI [-0.0125, +0.0225], p=0.3304
- E6_contradictions vs E0h_hybrid (ctx_recall): Δ=-0.0063, 95% CI [-0.0225, +0.0100], p=0.7782
- E6_contradictions vs E0h_hybrid (irrelevant_ratio): Δ=-0.2037, 95% CI [-0.2392, -0.1693], p=1.0000
- E6_contradictions vs E0h_hybrid (tokens): Δ=-590.0050, 95% CI [-669.9500, -510.4750], p=1.0000
- E7_hops vs E0h_hybrid (R@5): Δ=+0.1862, 95% CI [+0.1512, +0.2225], p=0.0000
- E7_hops vs E0h_hybrid (R@2000fill): Δ=+0.1613, 95% CI [+0.1275, +0.1938], p=0.0000
- E7_hops vs E0h_hybrid (ctx_recall): Δ=+0.1550, 95% CI [+0.1187, +0.1913], p=0.0000
- E7_hops vs E0h_hybrid (irrelevant_ratio): Δ=-0.3273, 95% CI [-0.3743, -0.2823], p=1.0000
- E7_hops vs E0h_hybrid (tokens): Δ=-607.4850, 95% CI [-687.5850, -524.9900], p=1.0000
- E0b_hybrid_E7_budget vs E0h_hybrid (R@5): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E0b_hybrid_E7_budget vs E0h_hybrid (R@2000fill): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E0b_hybrid_E7_budget vs E0h_hybrid (ctx_recall): Δ=-0.0362, 95% CI [-0.0537, -0.0213], p=1.0000
- E0b_hybrid_E7_budget vs E0h_hybrid (irrelevant_ratio): Δ=-0.2112, 95% CI [-0.2495, -0.1747], p=1.0000
- E0b_hybrid_E7_budget vs E0h_hybrid (tokens): Δ=-672.5950, 95% CI [-752.5700, -589.9350], p=1.0000
- E0_vector vs E2_ppr (R@5): Δ=-0.0025, 95% CI [-0.0213, +0.0163], p=0.6214
- E0_vector vs E2_ppr (R@2000fill): Δ=-0.0163, 95% CI [-0.0312, -0.0025], p=0.9898
- E0_vector vs E2_ppr (ctx_recall): Δ=+0.0187, 95% CI [+0.0000, +0.0375], p=0.0252
- E0_vector vs E2_ppr (irrelevant_ratio): Δ=+0.2376, 95% CI [+0.2026, +0.2763], p=0.0000
- E0_vector vs E2_ppr (tokens): Δ=+830.9600, 95% CI [+744.2800, +919.5750], p=0.0000
- E0h_hybrid vs E2_ppr (R@5): Δ=+0.0050, 95% CI [-0.0112, +0.0213], p=0.2978
- E0h_hybrid vs E2_ppr (R@2000fill): Δ=+0.0063, 95% CI [-0.0112, +0.0250], p=0.2660
- E0h_hybrid vs E2_ppr (ctx_recall): Δ=+0.0163, 95% CI [+0.0000, +0.0338], p=0.0326
- E0h_hybrid vs E2_ppr (irrelevant_ratio): Δ=+0.2208, 95% CI [+0.1854, +0.2599], p=0.0000
- E0h_hybrid vs E2_ppr (tokens): Δ=+620.3900, 95% CI [+540.8900, +701.8500], p=0.0000
- E6_contradictions vs E2_ppr (R@5): Δ=+0.0050, 95% CI [-0.0075, +0.0200], p=0.2600
- E6_contradictions vs E2_ppr (R@2000fill): Δ=+0.0112, 95% CI [+0.0013, +0.0225], p=0.0152
- E6_contradictions vs E2_ppr (ctx_recall): Δ=+0.0100, 95% CI [+0.0025, +0.0200], p=0.0154
- E6_contradictions vs E2_ppr (irrelevant_ratio): Δ=+0.0172, 95% CI [-0.0027, +0.0383], p=0.0476
- E6_contradictions vs E2_ppr (tokens): Δ=+30.3850, 95% CI [+1.5100, +59.7850], p=0.0210
- E7_hops vs E2_ppr (R@5): Δ=+0.1913, 95% CI [+0.1550, +0.2275], p=0.0000
- E7_hops vs E2_ppr (R@2000fill): Δ=+0.1675, 95% CI [+0.1363, +0.2000], p=0.0000
- E7_hops vs E2_ppr (ctx_recall): Δ=+0.1713, 95% CI [+0.1375, +0.2050], p=0.0000
- E7_hops vs E2_ppr (irrelevant_ratio): Δ=-0.1065, 95% CI [-0.1572, -0.0569], p=1.0000
- E7_hops vs E2_ppr (tokens): Δ=+12.9050, 95% CI [-63.1850, +86.3250], p=0.3672
- E0b_hybrid_E7_budget vs E2_ppr (R@5): Δ=+0.0050, 95% CI [-0.0112, +0.0213], p=0.2978
- E0b_hybrid_E7_budget vs E2_ppr (R@2000fill): Δ=+0.0063, 95% CI [-0.0112, +0.0250], p=0.2660
- E0b_hybrid_E7_budget vs E2_ppr (ctx_recall): Δ=-0.0200, 95% CI [-0.0350, -0.0063], p=0.9988
- E0b_hybrid_E7_budget vs E2_ppr (irrelevant_ratio): Δ=+0.0096, 95% CI [-0.0353, +0.0550], p=0.3434
- E0b_hybrid_E7_budget vs E2_ppr (tokens): Δ=-52.2050, 95% CI [-126.5850, +20.0300], p=0.9188
- E0_vector vs E0b_hybrid_E7_budget (R@5): Δ=-0.0075, 95% CI [-0.0262, +0.0112], p=0.7928
- E0_vector vs E0b_hybrid_E7_budget (R@2000fill): Δ=-0.0225, 95% CI [-0.0437, -0.0025], p=0.9888
- E0_vector vs E0b_hybrid_E7_budget (ctx_recall): Δ=+0.0387, 95% CI [+0.0200, +0.0575], p=0.0000
- E0_vector vs E0b_hybrid_E7_budget (irrelevant_ratio): Δ=+0.2279, 95% CI [+0.1909, +0.2661], p=0.0000
- E0_vector vs E0b_hybrid_E7_budget (tokens): Δ=+883.1650, 95% CI [+783.3550, +981.4300], p=0.0000
- E0h_hybrid vs E0b_hybrid_E7_budget (R@5): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E0h_hybrid vs E0b_hybrid_E7_budget (R@2000fill): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E0h_hybrid vs E0b_hybrid_E7_budget (ctx_recall): Δ=+0.0362, 95% CI [+0.0213, +0.0537], p=0.0000
- E0h_hybrid vs E0b_hybrid_E7_budget (irrelevant_ratio): Δ=+0.2112, 95% CI [+0.1747, +0.2495], p=0.0000
- E0h_hybrid vs E0b_hybrid_E7_budget (tokens): Δ=+672.5950, 95% CI [+589.9350, +752.5700], p=0.0000
- E2_ppr vs E0b_hybrid_E7_budget (R@5): Δ=-0.0050, 95% CI [-0.0213, +0.0112], p=0.7516
- E2_ppr vs E0b_hybrid_E7_budget (R@2000fill): Δ=-0.0063, 95% CI [-0.0250, +0.0112], p=0.7740
- E2_ppr vs E0b_hybrid_E7_budget (ctx_recall): Δ=+0.0200, 95% CI [+0.0063, +0.0350], p=0.0018
- E2_ppr vs E0b_hybrid_E7_budget (irrelevant_ratio): Δ=-0.0096, 95% CI [-0.0550, +0.0353], p=0.6566
- E2_ppr vs E0b_hybrid_E7_budget (tokens): Δ=+52.2050, 95% CI [-20.0300, +126.5850], p=0.0814
- E6_contradictions vs E0b_hybrid_E7_budget (R@5): Δ=+0.0000, 95% CI [-0.0175, +0.0175], p=0.5212
- E6_contradictions vs E0b_hybrid_E7_budget (R@2000fill): Δ=+0.0050, 95% CI [-0.0125, +0.0225], p=0.3304
- E6_contradictions vs E0b_hybrid_E7_budget (ctx_recall): Δ=+0.0300, 95% CI [+0.0138, +0.0475], p=0.0000
- E6_contradictions vs E0b_hybrid_E7_budget (irrelevant_ratio): Δ=+0.0075, 95% CI [-0.0348, +0.0519], p=0.3650
- E6_contradictions vs E0b_hybrid_E7_budget (tokens): Δ=+82.5900, 95% CI [+12.0950, +154.5850], p=0.0116
- E7_hops vs E0b_hybrid_E7_budget (R@5): Δ=+0.1862, 95% CI [+0.1512, +0.2225], p=0.0000
- E7_hops vs E0b_hybrid_E7_budget (R@2000fill): Δ=+0.1613, 95% CI [+0.1275, +0.1938], p=0.0000
- E7_hops vs E0b_hybrid_E7_budget (ctx_recall): Δ=+0.1913, 95% CI [+0.1588, +0.2250], p=0.0000
- E7_hops vs E0b_hybrid_E7_budget (irrelevant_ratio): Δ=-0.1161, 95% CI [-0.1489, -0.0838], p=1.0000
- E7_hops vs E0b_hybrid_E7_budget (tokens): Δ=+65.1100, 95% CI [+54.8000, +76.1950], p=0.0000
