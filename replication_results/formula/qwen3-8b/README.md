# formula / qwen3-8b

Qwen3-8B on vLLM, 32K window, 200 train / 300 val / 200 test, playbook budget 8000 (enforced for E4 only), 3 rounds. E4 = our rewrite condition (mostly rejected rewrites, see DESIGN_CHOICES.md 10.7). The `_a100` folders are a second hardware run; the seed-2 A100 rewrite run has no summary.

Copied from `replication/reports/<source>`. Each folder has `table.md`, `summary.json` per condition, playbooks and (where kept) checkpoints.

## seed0
source: `replication/reports/formula_qwen3-8b_n200_s0`

| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 66.3 | 61.5 | 0.0 | 0 | 0 | 0 | - | - |
| E2 append | 68.7 (step 100) | 70.5 | 0.0 | 5616 | 99 | 3593529 | 0 | 0 |
| E3 ACE | 74.3 (step 200) | 74.5 | 0.0 | 12706 | 210 | 5504625 | 0 | 0 |
| E4 rewrite | 69.0 (step 200) | 71.0 | 0.0 | 7928 | 175 | 7311075 | 165 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.

## seed1
source: `replication/reports/formula_qwen3-8b_n200_s1`

| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 65.7 | 61.5 | 0.0 | 0 | 0 | 0 | - | - |
| E2 append | 74.7 (step 200) | 74.5 | 0.0 | 11418 | 200 | 3613513 | 0 | 0 |
| E3 ACE | 78.7 (step 200) | 76.5 | 0.0 | 14800 | 233 | 6130388 | 0 | 0 |
| E4 rewrite | 71.7 (step 150) | 69.5 | 0.0 | 6666 | 134 | 8568566 | 158 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.

## seed2
source: `replication/reports/formula_qwen3-8b_n200_s2`

| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 65.7 | 62.5 | 0.0 | 0 | 0 | 0 | - | - |
| E2 append | 70.3 (step 200) | 71.5 | 0.0 | 11281 | 200 | 3636392 | 0 | 0 |
| E3 ACE | 79.0 (step 150) | 78.0 | 0.0 | 10031 | 164 | 5731950 | 0 | 0 |
| E4 rewrite | 69.7 (step 100) | 69.0 | 0.0 | 7980 | 154 | 8425147 | 57 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.

## seed0_a100_rerun
source: `replication/reports/formula_qwen3-8b_n200_s0_a100`

| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 66.0 | 60.0 | 0.0 | 0 | 0 | 0 | - | - |
| E2 append | 74.3 (step 200) | 75.5 | 0.0 | 11200 | 200 | 3562416 | 0 | 0 |
| E3 ACE | 72.3 (step 50) | 73.5 | 0.0 | 3228 | 50 | 5758056 | 0 | 0 |
| E4 rewrite | 70.3 (step 100) | 71.5 | 0.0 | 7733 | 141 | 9083760 | 131 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.

## seed1_a100_rerun
source: `replication/reports/formula_qwen3-8b_n200_s1_a100`

| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 66.3 | 62.0 | 0.0 | 0 | 0 | 0 | - | - |
| E2 append | 77.0 (step 100) | 73.0 | 0.0 | 5565 | 100 | 3680445 | 0 | 0 |
| E3 ACE | 77.7 (step 100) | 77.5 | 0.0 | 7011 | 115 | 6439466 | 0 | 0 |
| E4 rewrite | 73.0 (step 50) | 71.0 | 0.0 | 7844 | 172 | 10474272 | 152 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.

## seed2_a100_rerun_INCOMPLETE
source: `replication/reports/formula_qwen3-8b_n200_s2_a100_INCOMPLETE`

(no table.md in this run)

## pilot_n50_seed0
source: `replication/reports/formula_qwen3-8b_n50_s0`

| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 62.0 | - | 0.0 | 0 | 0 | 0 | - | - |
| E2 append | 64.0 (step 40) | - | 0.0 | 2311 | 40 | 410558 | 0 | 0 |
| E3 ACE | 62.0 (step 30) | - | 0.0 | 1791 | 30 | 556442 | 0 | 0 |
| E4 rewrite | 64.0 (step 30) | - | 0.0 | 3798 | 85 | 1078964 | 35 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.

## pilot_n50_seed0_e4_rerun
source: `replication/reports/formula_qwen3-8b_n50_s0_e4fix`

| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | - | - | - | 0 | 0 | 0 | - | - |
| E4 rewrite | 66.0 (step 10) | - | 0.0 | 2536 | 56 | 1428067 | 1 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.
