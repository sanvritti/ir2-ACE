# finer / llama-3.3-70b

Llama-3.3-70B-Instruct on 2 x H100, BF16, tensor parallel 2, 64K window (the 128K window does not start on 2 H100), 300 train in file order / 500 val / 441 test, 5 rounds, playbook checkpoint every 10 steps, budget 80000 (hint only), temperature 0, max_tokens 4096. The ACE playbook (step 300, about 50k tokens, 795 bullets) is the last checkpoint, so the playbook was still growing; the authors' budget is 1000 steps.

Paper reference (same model, DeepSeek-V3.1 is not comparable): base 62.5, ACE offline with GT 64.9.

Copied from `replication/reports/<source>`. Each folder has `table.md`, `summary.json` per condition, playbooks and (where kept) checkpoints.

## seed0_64k_300_train
source: `replication/reports/finer_llama-3.3-70b_n300_s0`

| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 64.5 | 62.9 | 0.0 | 0 | 0 | 0 | - | - |
| E3 ACE | 69.3 (step 300) | 66.3 | 0.2 | 49859 | 795 | 34419789 | 0 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.
