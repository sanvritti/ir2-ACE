// E1 for GPT-OSS-120B (UvA API): ReAct without a playbook. Identical to react_baseline.jsonnet except that it imports lib_uva.
local lib = import "lib_uva.libsonnet";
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
