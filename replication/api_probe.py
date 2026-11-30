"""Probe the UvA API before any experiment: what it accepts, how it counts tokens, its limits.

  python -m replication.api_probe                      # cheap checks (a handful of tiny requests)
  python -m replication.api_probe --context            # also find the context limit (about 300k input tokens in total)
  python -m replication.api_probe --rate               # also probe the rate limit with bursts of tiny requests

Reads ~/.config/ace/uva.env (see api_llm.py); prints and saves no secrets. Result: replication/reports/api_probe.json.
"""
import argparse
import concurrent.futures as futures
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import openai  # noqa: E402

from replication import api_llm  # noqa: E402

QUESTION = [{"role": "user", "content": "What is 17 * 23? Answer with just the number."}]


def call(client, raw=False, **kwargs):
    """One request. Returns (response, headers, error)."""
    start = time.time()
    try:
        if raw:
            r = client._client.chat.completions.with_raw_response.create(**kwargs)
            return r.parse(), dict(r.headers), None, round(time.time() - start, 2)
        return client._client.chat.completions.create(**kwargs), {}, None, round(time.time() - start, 2)
    except Exception as e:
        return None, getattr(getattr(e, "response", None), "headers", {}) or {}, \
            {"type": type(e).__name__, "status": getattr(e, "status_code", None), "message": client.scrub(e)[:300]}, \
            round(time.time() - start, 2)


def summarize_usage(r):
    u = r.usage
    d = getattr(u, "completion_tokens_details", None)
    m = r.choices[0].message
    return {"prompt_tokens": u.prompt_tokens, "completion_tokens": u.completion_tokens,
            "reasoning_tokens": getattr(d, "reasoning_tokens", None) if d else None,
            "finish_reason": r.choices[0].finish_reason, "content": (m.content or "")[:60],
            "has_reasoning_field": bool(getattr(m, "reasoning_content", None) or getattr(m, "reasoning", None))}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--context", action="store_true")
    p.add_argument("--rate", action="store_true")
    p.add_argument("--out", default=str(REPO / "replication/reports/api_probe.json"))
    args = p.parse_args()

    settings = api_llm.load_settings()
    client = api_llm.make_client()
    model = settings.get("UVA_MODEL")
    result = {"base_url": client.base_url, "model": model}

    # 1. which models exist and what they say about their own limits
    try:
        listed = client._client.models.list()
        entries = [m.model_dump() for m in listed.data]
        result["models"] = [e.get("id") for e in entries]
        mine = next((e for e in entries if e.get("id") == model), None)
        result["model_entry"] = {k: v for k, v in (mine or {}).items() if k in
                                 ("id", "owned_by", "max_model_len", "context_length", "context_window", "max_context_length")}
        if not model and entries:
            model = entries[0]["id"]
    except Exception as e:
        result["models_error"] = client.scrub(e)[:200]
    if not model:
        sys.exit("set UVA_MODEL in the settings file (or the models list above is empty)")
    result["model"] = model
    print("model:", model, "| listed models:", result.get("models"))

    # 2. basic call: usage fields, reasoning field, rate-limit headers, temperature 0, both output-limit parameter names
    r, headers, err, secs = call(client, raw=True, model=model, messages=QUESTION, temperature=0, max_tokens=512)
    result["basic"] = {"seconds": secs, "error": err, **(summarize_usage(r) if r else {})}
    result["rate_limit_headers"] = {k: v for k, v in headers.items()
                                    if any(s in k.lower() for s in ("ratelimit", "rate-limit", "retry-after", "limit"))}
    r2, _, err2, _ = call(client, model=model, messages=QUESTION, max_completion_tokens=512)
    result["max_completion_tokens_accepted"] = r2 is not None
    result["max_completion_tokens_error"] = err2

    # 3. reasoning controls: reasoning_effort parameter and a system-prompt hint; compare tokens spent
    effort = {}
    for level in (None, "low", "medium", "high"):
        kw = {"reasoning_effort": level} if level else {}
        r, _, err, secs = call(client, model=model, messages=QUESTION, max_tokens=2048, **kw)
        effort[str(level)] = ({"error": err} if err else summarize_usage(r))
    for level in ("low", "high"):
        msgs = [{"role": "system", "content": f"Reasoning: {level}"}] + QUESTION
        r, _, err, _ = call(client, model=model, messages=msgs, max_tokens=2048)
        effort[f"system_prompt_{level}"] = ({"error": err} if err else summarize_usage(r))
    result["reasoning"] = effort
    # does a small output limit leave the reasoning without an answer? (ACE reads message.content only)
    r, _, err, _ = call(client, model=model, messages=QUESTION, max_tokens=16)
    result["tiny_output_limit"] = {"error": err} if err else summarize_usage(r)

    # 4. context limit (opt-in): growing prompts of repeated filler text
    if args.context:
        filler = "The quick brown fox jumps over the lazy dog. "      # about 10 tokens
        steps = []
        for target in (2_000, 8_000, 16_000, 32_000, 64_000, 100_000, 120_000, 131_000):
            msgs = [{"role": "user", "content": filler * (target // 10) + "\nReply with OK."}]
            r, _, err, secs = call(client, model=model, messages=msgs, max_tokens=8)
            steps.append({"target": target, "seconds": secs, "error": err,
                          "prompt_tokens": r.usage.prompt_tokens if r else None})
            print("context", target, "ok" if r else err["message"][:120])
            if err:
                break
        result["context_probe"] = steps

    # 5. rate limit (opt-in): bursts of tiny requests
    if args.rate:
        bursts = []
        for n in (4, 8, 16, 32):
            start = time.time()
            with futures.ThreadPoolExecutor(n) as pool:
                outs = list(pool.map(lambda _: call(client, raw=True, model=model, messages=QUESTION, max_tokens=64), range(n)))
            statuses = [o[2]["status"] if o[2] else 200 for o in outs]
            bursts.append({"concurrent": n, "wall_seconds": round(time.time() - start, 1),
                           "statuses": {str(s): statuses.count(s) for s in set(statuses)},
                           "retry_after": next((o[1].get("retry-after") for o in outs if o[2] and o[1]), None)})
            print("burst", bursts[-1])
            if 429 in statuses:
                break
        result["rate_probe"] = bursts

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(result, indent=2, default=str))
    print(json.dumps(result, indent=2, default=str)[:3500])


if __name__ == "__main__":
    main()
