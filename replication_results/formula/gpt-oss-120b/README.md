# formula / gpt-oss-120b

UvA API, reasoning effort medium, 8192 output tokens, 500 train in file order / 300 val / 200 test, 5 rounds, budget 80000 (prompt hint only). The baseline is about 7 points below the paper's; cause unknown.

Paper reference (same model, DeepSeek-V3.1 is not comparable): base 71.5, ACE offline with GT 88.5.

Copied from `replication/reports/<source>`. Each folder has `table.md`, `summary.json` per condition, playbooks and (where kept) checkpoints.

## seed0_full_500_train
source: `replication/reports/formula_gpt-oss-120b_n500_s0`

| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 65.3 | 64.5 | 0.0 | 0 | 0 | 0 | - | - |
| E3 ACE | 91.7 (step 300) | 88.0 | 0.0 | 39831 | 501 | 56629231 | 0 | 8 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.

## compat_check_5_train
source: `replication/reports/formula_gpt-oss-120b_n5_s0_check`

| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 80.0 | - | 0.0 | 0 | 0 | 0 | - | - |
| E3 ACE | 60.0 (step 5) | - | 0.0 | 795 | 13 | 60610 | 0 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.
