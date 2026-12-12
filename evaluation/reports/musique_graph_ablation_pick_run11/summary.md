# EAGLE retrieval experiment — musique.json

```
{
  "dataset": "data/hipporag2/musique.json",
  "n_queries": 50,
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
      "hits": 96750,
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
  "index_seconds": 302.8,
  "python": "3.14.6",
  "platform": "Windows-11-10.0.26300-SP0",
  "timestamp": "2026-12-12T06:56:07.963194+00:00",
  "question_splitting": {
    "budget": "question-splitting",
    "cap_inr": 25.0,
    "spent_this_run_inr": 0.953,
    "spent_total_inr": 24.527,
    "llm_calls": 476,
    "cached": 435,
    "fallbacks": 0
  }
}
```

| system | R@2 | R@5 | AR@5 | MRR | nDCG@10 | R@1000fill | R@2000fill | ctx_recall | irrelevant_ratio | tokens_mean | latency_p50_ms | latency_p95_ms | abstain_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E9_splitting_final_pick | 0.625 | 0.7833 | 0.52 | 0.905 | 0.8055 | 0.83 | 0.8617 | 0.7633 | 0.247 | 336.1 | 852.04 | 1571.13 | 0.1 |
| E9g_splitting_final_pick_no_graph | 0.6767 | 0.7983 | 0.58 | 0.9767 | 0.8362 | 0.815 | 0.8617 | 0.7483 | 0.1662 | 277.4 | 2144.03 | 4363.76 | 0.0 |

Paired bootstrap (5k resamples), delta = system − baseline. For irrelevant_ratio and tokens, negative is better (p is the probability the system is NOT higher):

- E9_splitting_final_pick vs E9g_splitting_final_pick_no_graph (R@2): Δ=-0.0517, 95% CI [-0.1167, +0.0100], p=0.9464
- E9_splitting_final_pick vs E9g_splitting_final_pick_no_graph (R@5): Δ=-0.0150, 95% CI [-0.0550, +0.0200], p=0.8216
- E9_splitting_final_pick vs E9g_splitting_final_pick_no_graph (MRR): Δ=-0.0717, 95% CI [-0.1283, -0.0233], p=1.0000
- E9_splitting_final_pick vs E9g_splitting_final_pick_no_graph (R@2000fill): Δ=+0.0000, 95% CI [+0.0000, +0.0000], p=1.0000
- E9_splitting_final_pick vs E9g_splitting_final_pick_no_graph (ctx_recall): Δ=+0.0150, 95% CI [-0.0150, +0.0450], p=0.2202
- E9_splitting_final_pick vs E9g_splitting_final_pick_no_graph (irrelevant_ratio): Δ=+0.0808, 95% CI [+0.0323, +0.1320], p=0.0000
- E9_splitting_final_pick vs E9g_splitting_final_pick_no_graph (tokens): Δ=+58.7600, 95% CI [+31.3800, +88.4000], p=0.0000
