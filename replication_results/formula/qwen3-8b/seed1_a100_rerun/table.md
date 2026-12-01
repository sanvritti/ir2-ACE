| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|---|---|---|
| E1 base | 66.3 | 62.0 | 0.0 | 0 | 0 | 0 | - | - |
| E2 append | 77.0 (step 100) | 73.0 | 0.0 | 5565 | 100 | 3680445 | 0 | 0 |
| E3 ACE | 77.7 (step 100) | 77.5 | 0.0 | 7011 | 115 | 6439466 | 0 | 0 |
| E4 rewrite | 73.0 (step 50) | 71.0 | 0.0 | 7844 | 172 | 10474272 | 152 | 0 |

Val acc of E2-E4 is the best checkpoint on that same val set (optimistic); compare conditions on the test column once it is filled.
