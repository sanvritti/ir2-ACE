"""Route the upstream ACE code to a local vLLM server without editing upstream files.

Upstream builds its OpenAI clients in `utils.initialize_clients` and hard-codes
temperature=0.0 in `llm.timed_llm_call`. We replace the clients with a thin wrapper
that adds the Qwen3 chat-template switch (thinking on/off) and a fixed sampling seed.
"""
import os
import types

import openai

import ace.ace as ace_module


class LocalClient:
    """Exposes `.chat.completions.create(...)` like openai.OpenAI, with fixed extras."""

    def __init__(self, base_url, enable_thinking=False, seed=0):
        self._client = openai.OpenAI(base_url=base_url, api_key="local", timeout=900, max_retries=0)
        self._extra_body = {"chat_template_kwargs": {"enable_thinking": enable_thinking}} if enable_thinking is not None else {}
        self._seed = seed
        self.chat = types.SimpleNamespace(completions=self)

    def create(self, **kwargs):
        kwargs.setdefault("seed", self._seed)
        kwargs["extra_body"] = self._extra_body
        return self._client.chat.completions.create(**kwargs)


def make_client(enable_thinking=False, seed=0):
    base_url = os.environ.get("LOCAL_VLLM_URL", "http://localhost:8000/v1")
    return LocalClient(base_url, enable_thinking=enable_thinking, seed=seed)


def install(enable_thinking=False, seed=0):
    """Make `ACE(api_provider="local", ...)` use the local server. Returns the shared client."""
    client = make_client(enable_thinking, seed)
    ace_module.initialize_clients = lambda provider: (client, client, client)
    return client
