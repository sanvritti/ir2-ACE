// Official AppWorld ReAct code agent (simplified_react_code_agent, StonyBrookNLP/appworld main) with GPT-OSS-120B through the UvA API.
// Based on experiments/configs/simplified_react_code_agent/openai/gpt-oss-120b-medium-reasoning_openrouter/test_normal.jsonnet.
// The canonical copy lives in the ir2-ACE repository (replication/official_react/); jobs copy it into the official clone's configs folder.
// Deviations from the official GPT-OSS config (all listed in replication/DESIGN_CHOICES.md section 15):
//   client_name openai / api_type chat_completions / base_url UvA   (official: litellm, Responses API, OpenRouter; the UvA proxy returns 404 on /responses)
//   reasoning_effort "medium" as a chat-completions parameter       (official: reasoning {"effort": "medium"} for the Responses API)
//   max_tokens 8192                                                (official: none; kept equal to our other GPT-OSS runs)
//   max_steps 40                                                   (official: 50; kept equal to our existing baseline)
//   retry 8 x 30 s                                                 (official: 100 x 15 s; kept equal to our other AppWorld GPT-OSS runs)
//   random_seed 123, no model seed                                 (official: 100; 123 is what our existing runs use)
//   no api key in this file: the OpenAI client reads OPENAI_API_KEY from the environment (set by launcher.py)
// Unchanged from official: instructions.txt prompt, drop_reasoning_content false, no prompt/output length limits, temperature 0.0,
//   no stop list, ignore_multiple_calls, usage tracker limits, cost_per_token.
local experiment_prompts_path = std.extVar("APPWORLD_EXPERIMENT_PROMPTS_PATH");
{
    "type": "simplified",
    "config": {
        "agent": {
            "type": "simplified_react_code_agent",
            "model_config": {
                "client_name": "openai",
                "api_type": "chat_completions",
                "base_url": "https://llmproxy.uva.nl/v1",
                "name": "gpt-oss-120b",
                "reasoning_effort": "medium",
                "max_tokens": 8192,
                "temperature": 0.0,
                "drop_reasoning_content": false,
                "cost_per_token": {"input_cache_hit": 5e-08, "input_cache_miss": 5e-08, "input_cache_write": 0.0, "output": 2.5e-07},
                "retry_after_n_seconds": 30,
                "use_cache": false,
                "max_retries": 8,
            },
            "appworld_config": {
                "random_seed": 123,
                "raise_on_extra_parameters": true,
            },
            "logger_config": {
                "color": false,
                "verbose": false,
            },
            "usage_tracker_config": {
                "max_cost_overall": 1000,
                "max_cost_per_task": 10,
                "max_output_tokens_per_task": 100000,
            },
            "prompt_file_path": experiment_prompts_path + "/react_code_agent/instructions.txt",
            "ignore_multiple_calls": true,
            "max_prompt_length": null,
            "max_output_length": null,
            "max_steps": 40,
            "log_lm_calls": true,
            "skip_if_finished": true,
        },
        "dataset": "dev",
    },
    "metadata": {
        "model": {"file_name": "gpt-oss-120b-uva", "humanized_name": "GPT-OSS-120B (UvA API)", "precise_name": "gpt-oss-120b", "creator": "openai", "provider": "uva"},
        "agent": {"file_name": "simplified_react_code_agent", "humanized_name": "ReAct Code Agent"},
    },
}
