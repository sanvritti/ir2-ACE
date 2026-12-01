| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 66.3 | 61.5 | 0.0 | 0 | 0 | 0 | - | - |
| E2 append | 68.7 (step 100) | 70.5 | 0.0 | 5616 | 99 | 3593529 | 0 | 0 |
| E3 ACE | 74.3 (step 200) | 74.5 | 0.0 | 12706 | 210 | 5504625 | 0 | 0 |
| E4 rewrite | 69.0 (step 200) | 71.0 | 0.0 | 7928 | 175 | 7311075 | 165 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.
