| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 65.7 | 62.5 | 0.0 | 0 | 0 | 0 | - | - |
| E2 append | 70.3 (step 200) | 71.5 | 0.0 | 11281 | 200 | 3636392 | 0 | 0 |
| E3 ACE | 79.0 (step 150) | 78.0 | 0.0 | 10031 | 164 | 5731950 | 0 | 0 |
| E4 rewrite | 69.7 (step 100) | 69.0 | 0.0 | 7980 | 154 | 8425147 | 57 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.
