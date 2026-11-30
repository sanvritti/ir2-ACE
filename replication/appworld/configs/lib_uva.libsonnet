// Shared model settings for the GPT-OSS-120B (UvA API) AppWorld experiments. Counterpart of lib.libsonnet, which is not touched.
// Environment variables (set by run_appworld_uva.py or the job) become ext vars automatically.
local seed = std.parseInt(std.extVar("RUN_SEED"));
{
  seed:: seed,
  prompts:: std.extVar("APPWORLD_PROJECT_PATH") + "/experiments/prompts",
  playbooks:: std.extVar("APPWORLD_PROJECT_PATH") + "/experiments/playbooks",

  // Differences from lib.libsonnet (Qwen3-8B on vLLM): no chat_template_kwargs (Qwen only); reasoning_effort is sent in
  // extra_body because upstream's non_cached_chat_completion does not forward it as a parameter; max_tokens is larger because
  // reasoning tokens count toward it; the stop list is the authors' own; retries are bounded with a longer wait because the
  // hosted API has transient 5xx errors (upstream sleeps a fixed time and retries every error up to max_retries).
  model():: {
    name: std.extVar("SERVED_MODEL_NAME"),
    provider: "openai",
    temperature: 0,
    seed: seed,
    stop: ["<|endoftext|>", "<|eot_id|>", "<|start_header_id|>"],
    max_tokens: std.parseInt(std.extVar("GEN_MAX_TOKENS")),
    extra_body: { reasoning_effort: std.extVar("REASONING_EFFORT"), seed: seed },
    retry_after_n_seconds: std.parseInt(std.extVar("API_RETRY_SECONDS")),
    use_cache: false,
    max_retries: std.parseInt(std.extVar("API_MAX_RETRIES")),
  },

  logger:: { color: false, verbose: false },
}
