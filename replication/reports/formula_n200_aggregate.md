Test accuracy (%) over 5 complete runs: formula_qwen3-8b_n200_s0, formula_qwen3-8b_n200_s0_a100, formula_qwen3-8b_n200_s1, formula_qwen3-8b_n200_s1_a100, formula_qwen3-8b_n200_s2

| Condition | Mean | SD | Min | Max | Per run | Mean gain vs E1 |
|---|---|---|---|---|---|---|
| E1 base | 61.5 | 0.9 | 60.0 | 62.5 | 61.5, 60.0, 61.5, 62.0, 62.5 | - |
| E2 append | 73.0 | 2.1 | 70.5 | 75.5 | 70.5, 75.5, 74.5, 73.0, 71.5 | +11.5 |
| E3 ACE | 76.0 | 1.9 | 73.5 | 78.0 | 74.5, 73.5, 76.5, 77.5, 78.0 | +14.5 |
| E4 rewrite | 70.4 | 1.1 | 69.0 | 71.5 | 71.0, 71.5, 69.5, 71.0, 69.0 | +8.9 |
