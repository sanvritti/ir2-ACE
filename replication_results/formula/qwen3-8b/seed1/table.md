| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 65.7 | 61.5 | 0.0 | 0 | 0 | 0 | - | - |
| E2 append | 74.7 (step 200) | 74.5 | 0.0 | 11418 | 200 | 3613513 | 0 | 0 |
| E3 ACE | 78.7 (step 200) | 76.5 | 0.0 | 14800 | 233 | 6130388 | 0 | 0 |
| E4 rewrite | 71.7 (step 150) | 69.5 | 0.0 | 6666 | 134 | 8568566 | 158 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.
