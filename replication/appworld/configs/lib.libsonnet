// Shared model settings for every AppWorld experiment: Qwen3-8B served by vLLM, same as the Formula/FiNER runs.
// Environment variables (set by run_appworld.py) become ext vars automatically.
local seed = std.parseInt(std.extVar("RUN_SEED"));
{
  seed:: seed,
  prompts:: std.extVar("APPWORLD_PROJECT_PATH") + "/experiments/prompts",
  playbooks:: std.extVar("APPWORLD_PROJECT_PATH") + "/experiments/playbooks",

  // Differences from the authors' config (DeepSeek-V3.1 via SambaNova): local "openai" provider, Qwen3 thinking off,
  // cache off (a cache would hide real compute and make seeds identical), fewer retries (the context guard prevents the
  // overflow errors that upstream retried 50 times), max_tokens set because the local model has no provider default.
  model(max_tokens=4096):: {
    name: std.extVar("SERVED_MODEL_NAME"),
    provider: "openai",
    temperature: 0,
    seed: seed,
    stop: ["<|endoftext|>", "<|eot_id|>", "<|start_header_id|>"],
    max_tokens: max_tokens,
    extra_body: { chat_template_kwargs: { enable_thinking: false }, seed: seed },
    retry_after_n_seconds: 5,
    use_cache: false,
    max_retries: 3,
  },

  logger:: { color: false, verbose: false },
}
