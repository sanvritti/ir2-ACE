"""Glue that lets the unmodified ace-appworld code run against a local vLLM server.

What it does (and why), all without editing any upstream file:
  1. Bypasses `appworld_experiments.code.ace.__init__`, which imports two modules that do not exist at the pinned
     commit (full_code_reflexion, base_full_code_reflexion) and therefore breaks `appworld run`.
  2. Points the upstream OpenAI client at the local server (provider "openai" + OPENAI_BASE_URL).
  3. Wraps `LiteLLMGenerator.generate` with a context guard: upstream has no context check (its check reads the literal key
     "name", so it never triggers) and retries a context overflow 50 times before crashing the whole run.
  4. Records one JSON event per LLM call (role, tokens, latency, trims, failures) for later analysis.
"""
import json
import os
import sys
import time
import types
from pathlib import Path

from freezegun import api as _freezegun


def now():
    """Real wall-clock time. AppWorld freezes `time.time()` and `time.monotonic()` inside each task (freezegun), which
    would make every timestamp and latency recorded during a task meaningless."""
    return _freezegun.real_time()

REPO = Path(__file__).resolve().parents[2]
APPWORLD_REPO = REPO / "ace-appworld"
TOKENIZER_FILE = os.environ.get("QWEN_TOKENIZER", "/scratch-shared/%s/ace/models/qwen3-8b/tokenizer.json" % os.environ.get("USER", ""))

CONTEXT_LEN = int(os.environ.get("MAX_MODEL_LEN", "32768"))
SAFETY_TOKENS = 128        # slack for chat-template tokens our estimate does not see
PER_MESSAGE_TOKENS = 6
MIN_OUTPUT_TOKENS = 256    # below this a call is not made (counted as a context overflow)
class AbortRun(BaseException):
    """Raised to stop a run (BaseException so the per-task crash handler in agents.py cannot swallow it)."""


MAX_CONSECUTIVE_FAILURES = 20


class EventLog:
    """Append-only JSONL event log; one file per process so parallel workers never interleave."""

    def __init__(self):
        self.path = None
        self.context = {}      # current role-independent context: task_id, attempt, step, phase

    def open(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def emit(self, kind, **fields):
        if self.path is None:
            return
        record = {"t": round(now(), 3), "kind": kind, **self.context, **fields}
        with open(self.path, "a") as f:
            f.write(json.dumps(record, default=str) + "\n")


EVENTS = EventLog()
_tokenizer = None
_consecutive_failures = 0


def count_tokens(text):
    global _tokenizer
    if _tokenizer is None:
        from tokenizers import Tokenizer
        _tokenizer = Tokenizer.from_file(TOKENIZER_FILE)
    return len(_tokenizer.encode(text).ids)


def messages_tokens(messages):
    return sum(count_tokens(m.get("content") or "") + PER_MESSAGE_TOKENS for m in messages) + 8


def install_package_stub():
    """Register `appworld_experiments.code.ace` as a bare package so its broken __init__ never runs."""
    import appworld_experiments.code as code_pkg
    name = "appworld_experiments.code.ace"
    if name in sys.modules:
        return
    stub = types.ModuleType(name)
    stub.__path__ = [str(Path(code_pkg.__path__[0]) / "ace")]
    sys.modules[name] = stub
    setattr(code_pkg, "ace", stub)


def configure_environment(appworld_root, cache_dir=None):
    os.environ["APPWORLD_PROJECT_PATH"] = str(APPWORLD_REPO)
    os.environ["APPWORLD_ROOT"] = str(appworld_root)
    if cache_dir:
        os.environ["APPWORLD_CACHE"] = str(cache_dir)
    os.environ.setdefault("OPENAI_API_KEY", "local")          # local server ignores the key; never a real credential
    os.environ["OPENAI_BASE_URL"] = os.environ.get("LOCAL_VLLM_URL", "http://localhost:8000/v1")


# ---------------------------------------------------------------------------------------------------------------
# Context guard

def _observation_blocks(messages, protected):
    return [i for i, m in enumerate(messages)
            if i >= protected and m["role"] == "user" and (m.get("content") or "").startswith("Output:")]


def fit_messages(messages, limit):
    """Shrink `messages` until the estimated prompt fits in `limit` tokens.

    Returns (messages, detail). `detail` is empty when nothing was changed; otherwise it says exactly what was removed
    (it is written to the event log, so no trimming is ever silent). The untrimmed conversation is always still available
    in logs/environment_io.md of the attempt archive."""
    messages = [dict(m) for m in messages]
    n = messages_tokens(messages)
    if n <= limit:
        return messages, {}
    detail = {"tokens_before": n, "observations_elided": 0, "observation_tokens_removed": 0, "turns_dropped": 0,
              "middle_truncated_tokens_removed": 0}

    if len(messages) > 1:
        # Multi-turn ReAct prompt: keep the instruction/demo prefix (up to the message holding "Task: "), then
        # replace old observations (never the last 5 messages) as upstream's own trimmer does, then drop oldest turns.
        protected = next((i for i, m in enumerate(messages) if "Task: " in (m.get("content") or "")), 0) + 1
        for i in _observation_blocks(messages, protected):
            if i >= len(messages) - 5 or n <= limit:
                break
            before = count_tokens(messages[i]["content"])
            messages[i]["content"] = "Output:\n```\n[NOT SHOWN FOR BREVITY]```\n\n"
            detail["observations_elided"] += 1
            detail["observation_tokens_removed"] += before - count_tokens(messages[i]["content"])
            n = messages_tokens(messages)
        while n > limit and len(messages) - protected > 5:
            del messages[protected:protected + 2]
            detail["turns_dropped"] += 2
            n = messages_tokens(messages)
        if n <= limit:
            detail["tokens_after"] = n
            return messages, detail

    # Single long message (reflector/curator prompts, or nothing left to drop): cut the middle of the longest one.
    longest = max(range(len(messages)), key=lambda i: len(messages[i].get("content") or ""))
    content = messages[longest]["content"]
    excess = n - limit + 64
    ids = _tokenizer.encode(content).ids
    keep = max(len(ids) - excess, 512)
    head, tail = int(keep * 0.4), keep - int(keep * 0.4)
    marker = "\n\n[... MIDDLE OF THE TEXT TRUNCATED TO FIT THE CONTEXT WINDOW ...]\n\n"
    messages[longest]["content"] = (_tokenizer.decode(ids[:head]) + marker + _tokenizer.decode(ids[-tail:]))
    detail["middle_truncated_tokens_removed"] = len(ids) - keep
    detail["tokens_after"] = messages_tokens(messages)
    return messages, detail


def install_generator_guard():
    from appworld_experiments.code.ace import lite_llm_generator as llg
    if getattr(llg.LiteLLMGenerator, "_guarded", False):
        return
    original_generate = llg.LiteLLMGenerator.generate
    original_log = llg.LiteLLMGenerator.may_log_call

    def may_log_call(self, arguments, response):
        self._last_response = response
        return original_log(self, arguments, response)

    def generate(self, messages, tools=None, **kwargs):
        global _consecutive_failures
        role = getattr(self, "role", "unknown")
        requested = kwargs.get("max_tokens") or self.generation_kwargs.get("max_tokens") or 4096
        estimate = messages_tokens(messages)
        limit = CONTEXT_LEN - MIN_OUTPUT_TOKENS - SAFETY_TOKENS
        messages, trim = fit_messages(messages, limit)
        prompt_estimate = trim.get("tokens_after", estimate)
        room = CONTEXT_LEN - prompt_estimate - SAFETY_TOKENS
        used = min(requested, room)
        event = {"role": role, "prompt_tokens_est": prompt_estimate, "prompt_tokens_untrimmed_est": estimate,
                 "trimmed": bool(trim), "max_tokens_requested": requested, "max_tokens_used": used,
                 "output_capped_by_context": room < requested}
        if trim:
            EVENTS.emit("context_trim", role=role, **trim)     # what was removed from this prompt, never silent
        if room < MIN_OUTPUT_TOKENS:
            EVENTS.emit("llm_call", **event, outcome="context_overflow")
            return {"content": "", "tool_calls": [], "cost": 0, "context_overflow": True}
        start = now()
        try:
            self._last_response = None
            output = original_generate(self, messages, tools=tools, **{**kwargs, "max_tokens": used})
            _consecutive_failures = 0
        except Exception as exception:  # upstream raises after exhausting its retries
            _consecutive_failures += 1
            EVENTS.emit("llm_call", **event, outcome="failed", error=str(exception)[:300],
                        seconds=round(now() - start, 2))
            if _consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                raise AbortRun(f"{_consecutive_failures} consecutive LLM failures; aborting the run") from exception
            return {"content": "", "tool_calls": [], "cost": 0, "llm_failed": True}
        response = getattr(self, "_last_response", None) or {}
        usage = response.get("usage") or {}
        choice = (response.get("choices") or [{}])[0]
        content = output.get("content") or ""
        finish = choice.get("finish_reason")
        EVENTS.emit("llm_call", **event, outcome="ok", seconds=round(now() - start, 2),
                    prompt_tokens=usage.get("prompt_tokens"), completion_tokens=usage.get("completion_tokens"),
                    finish_reason=finish, has_code_block="```python" in content, output_empty=not content.strip(),
                    output_cut_off=(finish == "length"),
                    cut_off_by=(None if finish != "length" else ("context_room" if room < requested else "max_tokens")))
        return output

    llg.LiteLLMGenerator.generate = generate
    llg.LiteLLMGenerator.may_log_call = may_log_call
    llg.LiteLLMGenerator._guarded = True


def prepare(appworld_root, cache_dir=None):
    """One call that makes upstream importable and guarded. Returns the loaded upstream module namespace."""
    configure_environment(appworld_root, cache_dir)
    import appworld_experiments.code  # noqa: F401
    install_package_stub()
    count_tokens("warm up the tokenizer")
    install_generator_guard()
