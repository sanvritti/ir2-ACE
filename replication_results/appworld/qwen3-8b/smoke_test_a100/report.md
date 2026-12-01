### /scratch-shared/scur0941/ace/appworld_smoke_29799931/experiments/outputs/smoke_base_dev/run
- tasks 3 (scenarios 3), rollouts 3: TGC 0.0%, SGC 0.0%
- outcomes: {'out_of_steps': 2, 'wrong_result': 1}
- format: {'generator_calls': 99, 'no_code_block': 0, 'cut_off_at_token_limit': 0}
- llm: {'calls': 99, 'failed': 0, 'context_overflow': 0, 'calls_with_trimmed_prompt': 0}
- context trims: {'events': 0, 'by_role': {}, 'observations_elided': 0, 'turns_dropped': 0, 'middle_truncated': 0, 'tokens_removed': 0}
- output caps: {'outputs_cut_off': 0, 'by_max_tokens': 0, 'by_context_room': 0, 'calls_where_context_lowered_the_cap': 0}
- tokens: generator: 99 calls, prompt 1,120,864 / completion 18,351, prompt median 12,072 max 18,518
- token estimate vs vLLM (untrimmed prompts): {'median_pct': 0.5, 'worst_underestimate_pct': 0.3, 'n': 99}
- curator: {'calls': 0, 'outcomes': {}, 'operations_dropped_by_whitelist': 0}
- playbook: {'updates': 0, 'final_tokens': None, 'final_bullets': None}
- reflections: {}
- wall time 444.4s, mean steps in last attempt 33

### /scratch-shared/scur0941/ace/appworld_smoke_29799931/experiments/outputs/smoke_base_train/run
- tasks 3 (scenarios 3), rollouts 3: TGC 33.3%, SGC 33.3%
- outcomes: {'out_of_steps': 2, 'success': 1}
- format: {'generator_calls': 94, 'no_code_block': 0, 'cut_off_at_token_limit': 0}
- llm: {'calls': 94, 'failed': 0, 'context_overflow': 0, 'calls_with_trimmed_prompt': 0}
- context trims: {'events': 0, 'by_role': {}, 'observations_elided': 0, 'turns_dropped': 0, 'middle_truncated': 0, 'tokens_removed': 0}
- output caps: {'outputs_cut_off': 0, 'by_max_tokens': 0, 'by_context_room': 0, 'calls_where_context_lowered_the_cap': 0}
- tokens: generator: 94 calls, prompt 927,780 / completion 14,524, prompt median 11,223 max 15,000
- token estimate vs vLLM (untrimmed prompts): {'median_pct': 0.6, 'worst_underestimate_pct': 0.4, 'n': 94}
- curator: {'calls': 0, 'outcomes': {}, 'operations_dropped_by_whitelist': 0}
- playbook: {'updates': 0, 'final_tokens': None, 'final_bullets': None}
- reflections: {}
- wall time 340.7s, mean steps in last attempt 31.3

### /scratch-shared/scur0941/ace/appworld_smoke_29799931/experiments/outputs/smoke_eval_gtplaybook/run
- tasks 3 (scenarios 3), rollouts 3: TGC 0.0%, SGC 0.0%
- outcomes: {'wrong_result': 2, 'out_of_steps': 1}
- format: {'generator_calls': 56, 'no_code_block': 0, 'cut_off_at_token_limit': 0}
- llm: {'calls': 56, 'failed': 0, 'context_overflow': 0, 'calls_with_trimmed_prompt': 0}
- context trims: {'events': 0, 'by_role': {}, 'observations_elided': 0, 'turns_dropped': 0, 'middle_truncated': 0, 'tokens_removed': 0}
- output caps: {'outputs_cut_off': 0, 'by_max_tokens': 0, 'by_context_room': 0, 'calls_where_context_lowered_the_cap': 0}
- tokens: generator: 56 calls, prompt 761,156 / completion 9,409, prompt median 13,361 max 21,501
- token estimate vs vLLM (untrimmed prompts): {'median_pct': 0.7, 'worst_underestimate_pct': 0.7, 'n': 56}
- curator: {'calls': 0, 'outcomes': {}, 'operations_dropped_by_whitelist': 0}
- playbook: {'updates': 0, 'final_tokens': None, 'final_bullets': None}
- reflections: {}
- wall time 229.7s, mean steps in last attempt 18.7

### /scratch-shared/scur0941/ace/appworld_smoke_29799931/experiments/outputs/smoke_eval_seedplaybook/run
- tasks 3 (scenarios 3), rollouts 3: TGC 0.0%, SGC 0.0%
- outcomes: {'wrong_result': 2, 'out_of_steps': 1}
- format: {'generator_calls': 59, 'no_code_block': 0, 'cut_off_at_token_limit': 0}
- llm: {'calls': 59, 'failed': 0, 'context_overflow': 0, 'calls_with_trimmed_prompt': 0}
- context trims: {'events': 0, 'by_role': {}, 'observations_elided': 0, 'turns_dropped': 0, 'middle_truncated': 0, 'tokens_removed': 0}
- output caps: {'outputs_cut_off': 0, 'by_max_tokens': 0, 'by_context_room': 0, 'calls_where_context_lowered_the_cap': 0}
- tokens: generator: 59 calls, prompt 796,495 / completion 10,183, prompt median 12,975 max 21,547
- token estimate vs vLLM (untrimmed prompts): {'median_pct': 0.7, 'worst_underestimate_pct': 0.7, 'n': 59}
- curator: {'calls': 0, 'outcomes': {}, 'operations_dropped_by_whitelist': 0}
- playbook: {'updates': 0, 'final_tokens': None, 'final_bullets': None}
- reflections: {}
- wall time 251.4s, mean steps in last attempt 19.7

### /scratch-shared/scur0941/ace/appworld_smoke_29799931/experiments/outputs/smoke_gt/run
- tasks 3 (scenarios 3), rollouts 4: TGC 100.0%, SGC 100.0%
- outcomes: {'success': 3}
- format: {'generator_calls': 81, 'no_code_block': 0, 'cut_off_at_token_limit': 1}
- llm: {'calls': 87, 'failed': 0, 'context_overflow': 0, 'calls_with_trimmed_prompt': 0}
- context trims: {'events': 0, 'by_role': {}, 'observations_elided': 0, 'turns_dropped': 0, 'middle_truncated': 0, 'tokens_removed': 0}
- output caps: {'outputs_cut_off': 1, 'by_max_tokens': 1, 'by_context_room': 0, 'calls_where_context_lowered_the_cap': 0}
- tokens: generator: 81 calls, prompt 814,471 / completion 12,805, prompt median 9,722 max 15,384; reflector: 3 calls, prompt 42,725 / completion 1,134, prompt median 14,147 max 17,915; curator: 3 calls, prompt 41,825 / completion 520, prompt median 13,811 max 17,450
- token estimate vs vLLM (untrimmed prompts): {'median_pct': 1.0, 'worst_underestimate_pct': 0.0, 'n': 87}
- curator: {'calls': 3, 'outcomes': {'applied': 3}, 'operations_dropped_by_whitelist': 0}
- playbook: {'updates': 3, 'final_tokens': 507, 'final_bullets': 11}
- reflections: {'for_curator': 3}
- wall time 244.0s, mean steps in last attempt 13.7

### /scratch-shared/scur0941/ace/appworld_smoke_29799931/experiments/outputs/smoke_nogt/run
- tasks 3 (scenarios 3), rollouts 3: TGC 33.3%, SGC 33.3%
- outcomes: {'success': 1, 'out_of_steps': 2}
- format: {'generator_calls': 87, 'no_code_block': 0, 'cut_off_at_token_limit': 1}
- llm: {'calls': 89, 'failed': 0, 'context_overflow': 0, 'calls_with_trimmed_prompt': 0}
- context trims: {'events': 0, 'by_role': {}, 'observations_elided': 0, 'turns_dropped': 0, 'middle_truncated': 0, 'tokens_removed': 0}
- output caps: {'outputs_cut_off': 1, 'by_max_tokens': 1, 'by_context_room': 0, 'calls_where_context_lowered_the_cap': 0}
- tokens: generator: 87 calls, prompt 944,895 / completion 15,883, prompt median 10,829 max 15,197; reflector: 1 calls, prompt 10,390 / completion 253, prompt median 10,390 max 10,390; curator: 1 calls, prompt 10,340 / completion 202, prompt median 10,340 max 10,340
- token estimate vs vLLM (untrimmed prompts): {'median_pct': 1.0, 'worst_underestimate_pct': 0.0, 'n': 89}
- curator: {'calls': 1, 'outcomes': {'applied': 1}, 'operations_dropped_by_whitelist': 0}
- playbook: {'updates': 1, 'final_tokens': 420, 'final_bullets': 9}
- reflections: {'for_curator': 1}
- wall time 363.1s, mean steps in last attempt 29

