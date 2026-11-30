"""OpenAI-compatible client for the UvA-hosted API (GPT-OSS-120B), usable by the unchanged ACE code.

Credentials are never in the repository: ~/.config/ace/uva.env (chmod 600) holds
    UVA_API_KEY=...       secret
    UVA_API_BASE_URL=...  e.g. https://host/v1
    UVA_MODEL=...         served model name
Environment variables of the same names override the file. The key is only ever passed to the HTTP client; it is not printed,
logged or stored in any result file, and error text is scrubbed before it is logged.

Like local_llm.py it replaces `initialize_clients` at run time, so no upstream file is edited.
"""
import json
import os
import stat
import threading
import time
import types
from pathlib import Path

import openai

import ace.ace as ace_module

SETTINGS_FILE = Path(os.environ.get("ACE_UVA_ENV", "~/.config/ace/uva.env")).expanduser()
NAMES = ("UVA_API_KEY", "UVA_API_BASE_URL", "UVA_MODEL")
# Not secret, so they live in the code; the settings file or environment can override them.
DEFAULTS = {"UVA_API_BASE_URL": "https://llmproxy.uva.nl/v1", "UVA_MODEL": "gpt-oss-120b"}


def load_settings(path=SETTINGS_FILE):
    """KEY=VALUE lines from the settings file; environment variables win. Refuses a file others can read."""
    values = dict(DEFAULTS)
    if path.exists():
        mode = stat.S_IMODE(path.stat().st_mode)
        if mode & 0o077:
            raise PermissionError(f"{path} is readable by other users (mode {oct(mode)}); run: chmod 600 {path}")
        for line in path.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip("'\"")
    for name in NAMES:
        if os.environ.get(name):
            values[name] = os.environ[name]
    return values


class ApiClient:
    """Exposes `.chat.completions.create(...)` like openai.OpenAI, with fixed extras and per-call token accounting."""

    def __init__(self, settings, reasoning_effort=None, max_tokens_param="max_tokens", seed=None, usage_file=None):
        missing = [n for n in ("UVA_API_KEY", "UVA_API_BASE_URL") if not settings.get(n)]
        if missing:
            raise ValueError(f"missing {missing}; see the header of replication/api_llm.py")
        self._key = settings["UVA_API_KEY"]
        self.base_url = settings["UVA_API_BASE_URL"]
        self._client = openai.OpenAI(base_url=self.base_url, api_key=self._key, timeout=900, max_retries=0)
        self.reasoning_effort, self.max_tokens_param, self.seed = reasoning_effort, max_tokens_param, seed
        self.usage_file = usage_file
        self._lock = threading.Lock()
        self.chat = types.SimpleNamespace(completions=self)

    def scrub(self, text):
        return str(text).replace(self._key, "***")

    def _record(self, **fields):
        if not self.usage_file:
            return
        with self._lock, open(self.usage_file, "a") as f:
            f.write(json.dumps({"t": round(time.time(), 2), **fields}) + "\n")

    def create(self, **kwargs):
        if self.max_tokens_param != "max_tokens" and "max_tokens" in kwargs:
            kwargs[self.max_tokens_param] = kwargs.pop("max_tokens")     # some servers only accept max_completion_tokens
        if self.reasoning_effort:
            kwargs["reasoning_effort"] = self.reasoning_effort
        if self.seed is not None:
            kwargs.setdefault("seed", self.seed)
        start = time.time()
        try:
            response = self._client.chat.completions.create(**kwargs)
        except Exception as exception:     # logged without the key, re-raised unchanged for upstream's retry logic
            self._record(model=kwargs.get("model"), error=type(exception).__name__,
                         status=getattr(exception, "status_code", None), seconds=round(time.time() - start, 2),
                         message=self.scrub(exception)[:200])
            raise
        usage = response.usage
        details = getattr(usage, "completion_tokens_details", None)
        self._record(model=kwargs.get("model"), prompt_tokens=getattr(usage, "prompt_tokens", None),
                     completion_tokens=getattr(usage, "completion_tokens", None),
                     reasoning_tokens=getattr(details, "reasoning_tokens", None) if details else None,
                     finish_reason=response.choices[0].finish_reason if response.choices else None,
                     seconds=round(time.time() - start, 2))
        return response


def make_client(reasoning_effort=None, max_tokens_param="max_tokens", seed=None, usage_file=None):
    return ApiClient(load_settings(), reasoning_effort, max_tokens_param, seed, usage_file)


def install(**kwargs):
    """Make `ACE(api_provider=<anything>, ...)` use the UvA API. Returns the shared client."""
    client = make_client(**kwargs)
    ace_module.initialize_clients = lambda provider: (client, client, client)
    return client
