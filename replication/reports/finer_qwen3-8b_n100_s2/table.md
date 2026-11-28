| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 47.5 | 50.9 | 0.5 | 0 | 0 | 0 | - | - |
| E2 append | 59.1 (step 100) | 56.3 | 0.5 | 6983 | 100 | 2348226 | 0 | 0 |
| E3 ACE | 58.1 (step 100) | 55.9 | 0.0 | 12264 | 156 | 3833265 | 0 | 0 |
| E4 rewrite | 51.2 (step 100) | 50.1 | 0.0 | 13760 | 300 | 5521638 | 75 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.
