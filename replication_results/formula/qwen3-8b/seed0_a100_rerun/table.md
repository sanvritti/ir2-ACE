| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 66.0 | 60.0 | 0.0 | 0 | 0 | 0 | - | - |
| E2 append | 74.3 (step 200) | 75.5 | 0.0 | 11200 | 200 | 3562416 | 0 | 0 |
| E3 ACE | 72.3 (step 50) | 73.5 | 0.0 | 3228 | 50 | 5758056 | 0 | 0 |
| E4 rewrite | 70.3 (step 100) | 71.5 | 0.0 | 7733 | 141 | 9083760 | 131 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.
