Test accuracy (%) per condition; runs: finer_qwen3-8b_n100_s0, finer_qwen3-8b_n100_s1, finer_qwen3-8b_n100_s2

| Condition | Runs | Mean | SD | Min | Max | Per run | Mean gain vs E1 |
|---|---|---|---|---|---|---|---|
| E1 base | 3/3 | 50.8 | 0.3 | 50.5 | 51.0 | 50.5, 51.0, 50.9 | - |
| E2 append | 3/3 | 54.2 | 1.8 | 52.8 | 56.3 | 52.8, 53.6, 56.3 | +3.5 |
| E3 ACE | 3/3 | 58.2 | 2.1 | 55.9 | 60.0 | 60.0, 58.7, 55.9 | +7.4 |
| E4 rewrite | 2/3 | 51.7 | 2.3 | 50.1 | 53.3 | 53.3, 50.1 | +0.8 |
