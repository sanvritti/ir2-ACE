"""Run an AppWorld experiment with GPT-OSS-120B through the UvA API instead of a local vLLM server.

  python -m replication.appworld.run_appworld_uva <exactly the arguments of run_appworld> --model gpt-oss-120b

This is a thin wrapper: it prepares the environment and then calls the unchanged `run_appworld.main()`. No existing file is edited.
  * The API key is read here, inside Python, from ~/.config/ace/uva.env (refused if other users can read it) or from the
    UVA_API_KEY environment variable, and is put into OPENAI_API_KEY of this process only. Never `source` that file in the shell
    that submits a job: Slurm would copy the key into the job environment and its logs.
  * runtime.configure_environment reads the server address from LOCAL_VLLM_URL, so that variable carries the UvA URL.
  * Model, reasoning effort, output limit, retry settings and context size come from the environment variables below (defaults
    are our choices, recorded in DESIGN_CHOICES.md section 13). The jsonnet configs `uva_*.jsonnet` read them as ext vars.
Worker processes started by `--num-processes` inherit this environment.
"""
import os
import stat
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

SETTINGS_FILE = Path(os.environ.get("ACE_UVA_ENV", "~/.config/ace/uva.env")).expanduser()
DEFAULT_URL = "https://llmproxy.uva.nl/v1"
DEFAULTS = {
    "REASONING_EFFORT": "medium",      # low | medium | high; the paper does not state it. User choice 2026-11-30: medium, as in the Formula/FiNER runs
    "GEN_MAX_TOKENS": "8192",          # reasoning tokens count toward it
    "API_MAX_RETRIES": "8",            # upstream's retry loop (fixed sleep, retries every error)
    "API_RETRY_SECONDS": "30",
    "MAX_MODEL_LEN": "120000",         # API window is 131,072; the token estimate uses Qwen's tokenizer, hence a margin
}


def read_settings():
    values = {}
    if SETTINGS_FILE.exists():
        mode = stat.S_IMODE(SETTINGS_FILE.stat().st_mode)
        if mode & 0o077:
            sys.exit(f"{SETTINGS_FILE} is readable by other users (mode {oct(mode)}); run: chmod 600 {SETTINGS_FILE}")
        for line in SETTINGS_FILE.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip("'\"")
    for name in ("UVA_API_KEY", "UVA_API_BASE_URL"):
        if os.environ.get(name):
            values[name] = os.environ[name]
    return values


def prepare_environment():
    settings = read_settings()
    if not settings.get("UVA_API_KEY"):
        sys.exit(f"no UVA_API_KEY in {SETTINGS_FILE} or the environment")
    os.environ["OPENAI_API_KEY"] = settings["UVA_API_KEY"]
    os.environ["LOCAL_VLLM_URL"] = settings.get("UVA_API_BASE_URL", DEFAULT_URL)
    os.environ.pop("OPENAI_BASE_URL", None)
    for name, value in DEFAULTS.items():
        os.environ.setdefault(name, value)
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")


if __name__ == "__main__":
    prepare_environment()
    from replication.appworld import run_appworld
    run_appworld.main()
