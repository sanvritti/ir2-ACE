# finer / gpt-oss-120b

UvA API, same settings. Training was stopped by us at step 526 of 1000 after a 17 h API error storm; checkpoints 100 to 500 are in `ace_run_files/intermediate_playbooks/`. The best checkpoint by full 500-example validation is step 300 (the step-500 original validation scored only 458 of 500 and was re-run in `val_step500/`). Test: `base_test/` and `ace_test/`.

Paper reference (same model, DeepSeek-V3.1 is not comparable): base 66.6, ACE offline with GT 73.8.

Copied from `replication/reports/<source>`. Each folder has `table.md`, `summary.json` per condition, playbooks and (where kept) checkpoints.

## seed0_stopped_at_step_526
source: `replication/reports/finer_gpt-oss-120b_n1000_s0`

| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 62.6 | 58.2 | 0.0 | 0 | 0 | 0 | - | - |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.

## compat_check_5_train
source: `replication/reports/finer_gpt-oss-120b_n5_s0_check`

| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 55.0 | - | 0.0 | 0 | 0 | 0 | - | - |
| E3 ACE | 55.0 (step 5) | - | 0.0 | 1306 | 17 | 107889 | 0 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.
