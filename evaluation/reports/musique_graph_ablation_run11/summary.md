# EAGLE retrieval experiment — musique.json

```
{
  "dataset": "data/hipporag2/musique.json",
  "n_queries": 300,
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
      "hits": 98370,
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
  "index_seconds": 262.3,
  "python": "3.14.6",
  "platform": "Windows-11-10.0.26300-SP0",
  "timestamp": "2026-12-12T06:48:20.602572+00:00",
  "question_splitting": {
    "budget": "question-splitting",
    "cap_inr": 25.0,
    "spent_this_run_inr": 0.0,
    "spent_total_inr": 23.574,
    "llm_calls": 2256,
    "cached": 2256,
    "fallbacks": 0
  }
}
```

| system | R@2 | R@5 | AR@5 | MRR | nDCG@10 | R@1000fill | R@2000fill | ctx_recall | irrelevant_ratio | tokens_mean | latency_p50_ms | latency_p95_ms | abstain_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E8_question_splitting | 0.4856 | 0.7219 | 0.4467 | 0.8118 | 0.7132 | 0.7592 | 0.8281 | 0.7314 | 0.5354 | 620.2 | 866.3 | 1650.88 | 0.0667 |
| E8g_splitting_no_graph | 0.6092 | 0.7281 | 0.46 | 0.9067 | 0.7695 | 0.7539 | 0.8297 | 0.7067 | 0.4621 | 492.1 | 80.61 | 172.72 | 0.0 |

Paired bootstrap (5k resamples), delta = system − baseline. For irrelevant_ratio and tokens, negative is better (p is the probability the system is NOT higher):

- E8g_splitting_no_graph vs E8_question_splitting (R@2): Δ=+0.1236, 95% CI [+0.0950, +0.1525], p=0.0000
- E8g_splitting_no_graph vs E8_question_splitting (R@5): Δ=+0.0061, 95% CI [-0.0069, +0.0194], p=0.1794
- E8g_splitting_no_graph vs E8_question_splitting (MRR): Δ=+0.0950, 95% CI [+0.0646, +0.1266], p=0.0000
- E8g_splitting_no_graph vs E8_question_splitting (R@2000fill): Δ=+0.0017, 95% CI [-0.0058, +0.0089], p=0.3212
- E8g_splitting_no_graph vs E8_question_splitting (ctx_recall): Δ=-0.0247, 95% CI [-0.0375, -0.0136], p=1.0000
- E8g_splitting_no_graph vs E8_question_splitting (irrelevant_ratio): Δ=-0.0733, 95% CI [-0.0960, -0.0510], p=1.0000
- E8g_splitting_no_graph vs E8_question_splitting (tokens): Δ=-128.1633, 95% CI [-150.5600, -105.3600], p=1.0000
- E8_question_splitting vs E8g_splitting_no_graph (R@2): Δ=-0.1236, 95% CI [-0.1525, -0.0950], p=1.0000
- E8_question_splitting vs E8g_splitting_no_graph (R@5): Δ=-0.0061, 95% CI [-0.0194, +0.0069], p=0.8232
- E8_question_splitting vs E8g_splitting_no_graph (MRR): Δ=-0.0950, 95% CI [-0.1266, -0.0646], p=1.0000
- E8_question_splitting vs E8g_splitting_no_graph (R@2000fill): Δ=-0.0017, 95% CI [-0.0089, +0.0058], p=0.6890
- E8_question_splitting vs E8g_splitting_no_graph (ctx_recall): Δ=+0.0247, 95% CI [+0.0136, +0.0375], p=0.0000
- E8_question_splitting vs E8g_splitting_no_graph (irrelevant_ratio): Δ=+0.0733, 95% CI [+0.0510, +0.0960], p=0.0000
- E8_question_splitting vs E8g_splitting_no_graph (tokens): Δ=+128.1633, 95% CI [+105.3600, +150.5600], p=0.0000
