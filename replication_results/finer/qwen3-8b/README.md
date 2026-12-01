# finer / qwen3-8b

Qwen3-8B on vLLM, 32K window, 100 train / 200 val (seeded subset) / 441 test, budget 8000 (not enforced). Seed 0 E4 was rerun after a context-overflow fix, so it comes from different code than seeds 1 and 2.

Copied from `replication/reports/<source>`. Each folder has `table.md`, `summary.json` per condition, playbooks and (where kept) checkpoints.

## seed0
source: `replication/reports/finer_qwen3-8b_n100_s0`

| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 46.0 | 50.5 | 1.5 | 0 | 0 | 0 | - | - |
| E2 append | 53.4 (step 75) | 52.8 | 1.0 | 4947 | 74 | 2238430 | 0 | 0 |
| E3 ACE | 61.4 (step 100) | 60.0 | 0.5 | 10256 | 133 | 3454292 | 0 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.

## seed0_e4_rerun
source: `replication/reports/finer_qwen3-8b_n100_s0_e4fix`

| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | - | - | - | 0 | 0 | 0 | - | - |
| E4 rewrite | 43.0 (step 75) | 42.6 | 0.5 | 5616 | 100 | 4091014 | 94 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.

## seed1
source: `replication/reports/finer_qwen3-8b_n100_s1`

| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 50.1 | 51.0 | 0.0 | 0 | 0 | 0 | - | - |
| E2 append | 57.8 (step 100) | 53.6 | 1.0 | 6686 | 98 | 2345498 | 0 | 0 |
| E3 ACE | 67.8 (step 100) | 58.7 | 0.0 | 14494 | 181 | 4286460 | 0 | 0 |
| E4 rewrite | 52.5 (step 75) | 53.3 | 0.5 | 8234 | 132 | 5729536 | 80 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.

## seed2
source: `replication/reports/finer_qwen3-8b_n100_s2`

| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 47.5 | 50.9 | 0.5 | 0 | 0 | 0 | - | - |
| E2 append | 59.1 (step 100) | 56.3 | 0.5 | 6983 | 100 | 2348226 | 0 | 0 |
| E3 ACE | 58.1 (step 100) | 55.9 | 0.0 | 12264 | 156 | 3833265 | 0 | 0 |
| E4 rewrite | 51.2 (step 100) | 50.1 | 0.0 | 13760 | 300 | 5521638 | 75 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.
