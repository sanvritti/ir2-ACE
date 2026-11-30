// ACE offline adaptation WITHOUT ground-truth feedback (authors' ACE_offline_no_GT_adaptation, retargeted to the local model).
// One attempt per task; the Reflector still sees the unit-test report but no ground-truth code.
local lib = import "lib.libsonnet";
{
  type: "ace",
  config: {
    run_type: "ace-adaptation",
    agent: {
      type: "ace_adaptation_react_logged",
      generator_model_config: lib.model(),
      reflector_model_config: lib.model(),
      curator_model_config: lib.model(),
      appworld_config: { random_seed: 123 },
      logger_config: lib.logger,
      generator_prompt_file_path: lib.prompts + "/appworld_react_generator_prompt.txt",
      reflector_prompt_file_path: lib.prompts + "/appworld_react_reflector_no_gt_prompt.txt",
      curator_prompt_file_path: lib.prompts + "/appworld_react_curator_prompt.txt",
      initial_playbook_file_path: lib.playbooks + "/appworld_initial_playbook.txt",
      trained_playbook_file_path: std.extVar("RUN_DIR") + "/playbook.txt",
      ignore_multiple_calls: true,
      max_steps: 40,
      max_cost_overall: 1000,
      max_cost_per_task: 10,
      log_lm_calls: true,
      use_gt_code: false,
    },
    dataset: "train",
    num_epochs: 1,
  },
}
