# Answer quality

sets: ['2wikimultihopqa:100:100'], model: gpt-6-luna, spent ₹1.10 (cap ₹3.0), stopped: None

## 2wikimultihopqa

| system | EM | F1 | no_answer | wrong | all_gold_in_context | F1_when_all_gold | errors |
|---|---|---|---|---|---|---|---|
| closed_book | 0.55 | 0.6333 | 0.02 | 0.28 | 0.0 | None | 0 |
| E0h_hybrid | 0.42 | 0.4761 | 0.42 | 0.06 | 0.48 | 0.9128 | 0 |
| E0p_hybrid_llm_pick | 0.41 | 0.4554 | 0.43 | 0.08 | 0.48 | 0.8924 | 2 |
| E9g_splitting_final_pick_no_graph | 0.69 | 0.7605 | 0.11 | 0.08 | 0.9 | 0.845 | 0 |

- splitting vs E0h_hybrid (em): +0.270 [+0.180, +0.370]
- splitting vs E0h_hybrid (f1): +0.284 [+0.191, +0.383]
- splitting vs E0p_hybrid_llm_pick (em): +0.280 [+0.190, +0.370]
- splitting vs E0p_hybrid_llm_pick (f1): +0.305 [+0.216, +0.396]
- splitting vs closed_book (em): +0.140 [+0.040, +0.240]
- splitting vs closed_book (f1): +0.127 [+0.033, +0.222]
