// Evaluate a FROZEN playbook (PLAYBOOK env var) on a split (DATASET env var) with the ACE ReAct generator. No adaptation.
// Used for the dev-set checkpoint selection and for the final test_normal / test_challenge evaluation.
local lib = import "lib.libsonnet";
{
  type: "ace",
  config: {
    run_type: "ace-evaluation",
    agent: {
      type: "ace_evaluation_react_logged",
      generator_model_config: lib.model(),
      appworld_config: { random_seed: 123 },
      logger_config: lib.logger,
      generator_prompt_file_path: lib.prompts + "/appworld_react_generator_prompt.txt",
      trained_playbook_file_path: std.extVar("PLAYBOOK"),
      ignore_multiple_calls: true,
      max_steps: 40,
      max_cost_overall: 1000,
      max_cost_per_task: 10,
      log_lm_calls: true,
    },
    dataset: std.extVar("DATASET"),
  },
}
