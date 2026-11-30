// E1: ReAct without a playbook. The authors ship base_react and react.txt (the standard AppWorld ReAct prompt, no playbook
// slot) but no config using them, so this config is ours. Same task loop, steps and model as the ACE runs.
local lib = import "lib.libsonnet";
{
  type: "ace",
  config: {
    run_type: "non-ace-evaluation",
    agent: {
      type: "base_react_logged",
      generator_model_config: lib.model(),
      appworld_config: { random_seed: 123 },
      logger_config: lib.logger,
      generator_prompt_file_path: lib.prompts + "/react.txt",
      ignore_multiple_calls: true,
      max_steps: 40,
      max_cost_overall: 1000,
      max_cost_per_task: 10,
      log_lm_calls: true,
    },
    dataset: std.extVar("DATASET"),
  },
}
