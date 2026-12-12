# Answer quality

sets: ['musique:200:100', 'hotpotqa:200:100'], model: gpt-6-luna, spent ₹1.09 (cap ₹15.0), stopped: None

## musique

| system | EM | F1 | no_answer | wrong | all_gold_in_context | F1_when_all_gold | errors |
|---|---|---|---|---|---|---|---|
| E0h_hybrid | 0.32 | 0.409 | 0.35 | 0.17 | 0.3 | 0.6409 | 5 |
| E0p_hybrid_llm_pick | 0.34 | 0.42 | 0.38 | 0.14 | 0.21 | 0.8727 | 4 |
| E9g_splitting_final_pick_no_graph | 0.41 | 0.5184 | 0.26 | 0.13 | 0.54 | 0.7162 | 3 |

- splitting vs E0h_hybrid (em): +0.090 [-0.010, +0.190]
- splitting vs E0h_hybrid (f1): +0.109 [+0.021, +0.198]
- splitting vs E0p_hybrid_llm_pick (em): +0.070 [-0.020, +0.160]
- splitting vs E0p_hybrid_llm_pick (f1): +0.098 [+0.015, +0.182]

## hotpotqa

| system | EM | F1 | no_answer | wrong | all_gold_in_context | F1_when_all_gold | errors |
|---|---|---|---|---|---|---|---|
| E0h_hybrid | 0.55 | 0.6846 | 0.05 | 0.17 | 0.86 | 0.7554 | 1 |
| E0p_hybrid_llm_pick | 0.6 | 0.7151 | 0.06 | 0.14 | 0.75 | 0.7713 | 2 |
| E9g_splitting_final_pick_no_graph | 0.61 | 0.7271 | 0.03 | 0.16 | 0.84 | 0.771 | 2 |

- splitting vs E0h_hybrid (em): +0.060 [-0.010, +0.130]
- splitting vs E0h_hybrid (f1): +0.043 [-0.016, +0.105]
- splitting vs E0p_hybrid_llm_pick (em): +0.010 [-0.030, +0.050]
- splitting vs E0p_hybrid_llm_pick (f1): +0.012 [-0.033, +0.058]
