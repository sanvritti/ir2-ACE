| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 62.0 | - | 0.0 | 0 | 0 | 0 | - | - |
| E2 append | 64.0 (step 40) | - | 0.0 | 2311 | 40 | 410558 | 0 | 0 |
| E3 ACE | 62.0 (step 30) | - | 0.0 | 1791 | 30 | 556442 | 0 | 0 |
| E4 rewrite | 64.0 (step 30) | - | 0.0 | 3798 | 85 | 1078964 | 35 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.
