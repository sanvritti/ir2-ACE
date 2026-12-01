| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 50.1 | 51.0 | 0.0 | 0 | 0 | 0 | - | - |
| E2 append | 57.8 (step 100) | 53.6 | 1.0 | 6686 | 98 | 2345498 | 0 | 0 |
| E3 ACE | 67.8 (step 100) | 58.7 | 0.0 | 14494 | 181 | 4286460 | 0 | 0 |
| E4 rewrite | 52.5 (step 75) | 53.3 | 0.5 | 8234 | 132 | 5729536 | 80 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.
