"""Run the official AppWorld CLI (`appworld run ...`) with the UvA API key supplied through the environment.

  python replication/official_react/launcher.py run <experiment> --root ~/appworld_official --num-processes 8 ...

Reads ~/.config/ace/uva.env (refused if other users can read it) inside Python, sets OPENAI_API_KEY for this process and its workers only,
then hands over to the official typer app. Must run with the official environment (~/appworld_official/.venv). The key is never in a config
file, a command line or a log: the official config option `api_key_env_name` is deliberately not used because it copies the key into the
request arguments that the official code writes to the per-call logs.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from replication.appworld import run_appworld_uva as uva  # noqa: E402  (only its settings reader is used)

if __name__ == "__main__":
    settings = uva.read_settings()
    if not settings.get("UVA_API_KEY"):
        sys.exit("no UVA_API_KEY in ~/.config/ace/uva.env or the environment")
    os.environ["OPENAI_API_KEY"] = settings["UVA_API_KEY"]
    os.environ.pop("OPENAI_BASE_URL", None)
    from appworld.cli import app
    sys.argv = ["appworld", *sys.argv[1:]]
    app()
