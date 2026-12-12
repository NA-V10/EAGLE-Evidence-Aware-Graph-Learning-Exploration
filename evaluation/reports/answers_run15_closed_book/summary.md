# Answer quality

sets: ['musique:200:100', 'hotpotqa:200:100', '2wikimultihopqa:100:100'], model: gpt-6-luna, spent ₹2.74 (cap ₹3.0), stopped: 2wikimultihopqa closed_book not completed: spending cap for 'answer-quality-closed-book': ₹2.93 used of ₹3.00; the next call could cost ₹0.07

## musique

| system | EM | F1 | no_answer | wrong | all_gold_in_context | F1_when_all_gold | errors |
|---|---|---|---|---|---|---|---|
| closed_book | 0.3 | 0.4287 | 0.1 | 0.37 | 0.0 | None | 2 |


## hotpotqa

| system | EM | F1 | no_answer | wrong | all_gold_in_context | F1_when_all_gold | errors |
|---|---|---|---|---|---|---|---|
| closed_book | 0.41 | 0.5258 | 0.05 | 0.32 | 0.0 | None | 1 |


## 2wikimultihopqa

| system | EM | F1 | no_answer | wrong | all_gold_in_context | F1_when_all_gold | errors |
|---|---|---|---|---|---|---|---|

