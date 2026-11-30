"""Prefill/decode benchmark of a vLLM OpenAI server at several prompt lengths (used by jobs/llama_bench.job).

Prompts are built from real FiNER training texts (unique per request, so prefix caching cannot help) and sized
exactly with the server's /tokenize endpoint. Output length is forced with ignore_eos, so decode speed is comparable.
  single:  one request at a time -> time to first token (prefill) and decode tokens/s
  batch:   N concurrent requests -> aggregate throughput, as in the evaluation phase (16 workers)
"""
import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "eval/finance/data/finer_train_batched_1000_samples.jsonl"


def corpus():
    return [json.loads(line)["context"] for line in DATA.read_text().splitlines() if line.strip()]


def count_tokens(base, model, text):
    r = requests.post(f"{base}/tokenize", json={"model": model, "prompt": text}, timeout=600)
    r.raise_for_status()
    return r.json()["count"]


def make_prompt(base, model, texts, target, salt):
    """Text of exactly about `target` tokens (within 1%), starting at a request-specific offset."""
    ratio = 3.5  # chars per token, refined by measurement
    text = ""
    for _ in range(4):
        n_chars = int(target * ratio)
        out, i = [], salt * 37
        while sum(map(len, out)) < n_chars:
            out.append(texts[i % len(texts)])
            i += 1
        text = f"Request {salt}-{time.time_ns()}\n\n" + "\n\n".join(out)[:n_chars]  # unique head: no prefix-cache hits
        n = count_tokens(base, model, text)
        if abs(n - target) <= max(8, target // 100):
            break
        ratio = n_chars / max(n, 1)
    return text


def stream_request(base, model, prompt, out_tokens):
    t0 = time.time()
    r = requests.post(f"{base}/v1/completions", stream=True, timeout=3600, json={
        "model": model, "prompt": prompt, "max_tokens": out_tokens, "temperature": 0.0, "ignore_eos": True,
        "stream": True, "stream_options": {"include_usage": True}})
    r.raise_for_status()
    first, usage = None, {}
    for raw in r.iter_lines():
        if not raw or not raw.startswith(b"data: "):
            continue
        payload = raw[6:]
        if payload == b"[DONE]":
            break
        chunk = json.loads(payload)
        if chunk.get("usage"):
            usage = chunk["usage"]
        if first is None and chunk.get("choices") and chunk["choices"][0].get("text"):
            first = time.time()
    end = time.time()
    first = first or end
    n_out = usage.get("completion_tokens", 0)
    return {"prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": n_out,
            "ttft_s": round(first - t0, 3), "total_s": round(end - t0, 3),
            "decode_tok_s": round((n_out - 1) / (end - first), 2) if end > first and n_out > 1 else None}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", required=True, help="server base URL without /v1, e.g. http://localhost:20000")
    p.add_argument("--model", required=True)
    p.add_argument("--max_len", type=int, required=True, help="server --max-model-len; the largest prompt is max_len - out_tokens - 64")
    p.add_argument("--lengths", default="1024,4096,8192,16384,32768,65536,98304")
    p.add_argument("--out_tokens", type=int, default=256)
    p.add_argument("--batch", type=int, default=16, help="concurrent requests in the batch test")
    p.add_argument("--batch_lengths", default="8192,32768")
    p.add_argument("--out", required=True)
    a = p.parse_args()

    texts = corpus()
    biggest = a.max_len - a.out_tokens - 64
    lengths = sorted({min(int(x), biggest) for x in a.lengths.split(",")} | {biggest})
    result = {"model": a.model, "max_len": a.max_len, "out_tokens": a.out_tokens, "single": [], "batch": []}

    stream_request(a.url, a.model, make_prompt(a.url, a.model, texts, 512, 999), 16)  # warm-up (graphs, kernels)
    for k, n in enumerate(lengths):
        row = {"target_prompt_tokens": n, **stream_request(a.url, a.model, make_prompt(a.url, a.model, texts, n, k + 1), a.out_tokens)}
        if row["prompt_tokens"] and row["ttft_s"] > 0:
            row["prefill_tok_s"] = round(row["prompt_tokens"] / row["ttft_s"])
        result["single"].append(row)
        print(json.dumps(row), flush=True)

    for n in [int(x) for x in a.batch_lengths.split(",") if int(x) <= biggest]:
        prompts = [make_prompt(a.url, a.model, texts, n, 100 + i) for i in range(a.batch)]
        t0 = time.time()
        with ThreadPoolExecutor(a.batch) as ex:
            rows = list(ex.map(lambda t: stream_request(a.url, a.model, t, a.out_tokens), prompts))
        wall = time.time() - t0
        row = {"concurrent": a.batch, "prompt_tokens_each": n, "wall_s": round(wall, 2),
               "output_tok_s_total": round(sum(r["completion_tokens"] for r in rows) / wall, 1),
               "prompt_tok_s_total": round(sum(r["prompt_tokens"] or 0 for r in rows) / wall),
               "latency_s_mean": round(sum(r["total_s"] for r in rows) / len(rows), 2),
               "latency_s_max": max(r["total_s"] for r in rows)}
        result["batch"].append(row)
        print(json.dumps(row), flush=True)

    Path(a.out).write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
