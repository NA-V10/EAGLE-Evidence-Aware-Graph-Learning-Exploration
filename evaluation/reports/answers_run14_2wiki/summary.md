# Answer quality

sets: ['2wikimultihopqa:100:50'], model: gpt-6-luna, spent ₹0.47 (cap ₹15.0), stopped: None

## 2wikimultihopqa

| system | EM | F1 | no_answer | wrong | all_gold_in_context | F1_when_all_gold | errors |
|---|---|---|---|---|---|---|---|
| E0h_hybrid | 0.4 | 0.4508 | 0.5 | 0.02 | 0.46 | 0.893 | 1 |
| E0p_hybrid_llm_pick | 0.38 | 0.4308 | 0.46 | 0.08 | 0.46 | 0.8768 | 1 |
| E9g_splitting_final_pick_no_graph | 0.6 | 0.7008 | 0.16 | 0.08 | 0.86 | 0.8148 | 0 |

- splitting vs E0h_hybrid (em): +0.200 [+0.060, +0.340]
- splitting vs E0h_hybrid (f1): +0.250 [+0.123, +0.387]
- splitting vs E0p_hybrid_llm_pick (em): +0.220 [+0.120, +0.340]
- splitting vs E0p_hybrid_llm_pick (f1): +0.270 [+0.160, +0.390]
