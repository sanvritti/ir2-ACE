"""API-side statistics of finished AppWorld runs, and a check that no output file contains the API key.

  python -m replication.appworld.api_stats ROOT [--scan-key]      # ROOT = an AppWorld root with experiments/outputs/*/run

Per run: LLM calls and failures, latency (mean, p95, max; the UvA gateway cuts calls at 90 s), prompt tokens (mean, max, sum),
completion tokens (sum; for GPT-OSS this includes reasoning tokens, whose sum is read from the per-task lm_calls.jsonl),
replies cut off at the token limit, empty replies, and calls trimmed by the context guard. Also tasks per run and seconds per task.
--scan-key reads the key through the same code the runner uses and reports, per top-level folder, how many files contain it
(the key itself is never printed).
"""
import argparse
import glob
import json
import os
import statistics as st
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))


def events(run):
    for f in glob.glob(str(run / "events" / "events_p*.jsonl")):
        for line in open(f):
            if line.strip():
                yield json.loads(line)


def reasoning_tokens(run):
    total = n = 0
    for f in glob.glob(str(run.parent / "tasks" / "*" / "logs" / "lm_calls.jsonl")):
        for line in open(f):
            try:
                usage = (json.loads(line).get("output") or {}).get("usage") or {}
            except Exception:
                continue
            total += (usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
            n += 1
    return total, n


def summarize(run):
    ev = list(events(run))
    calls = [e for e in ev if e["kind"] == "llm_call"]
    ok = [e for e in calls if e.get("outcome") == "ok"]
    tasks = [e for e in ev if e["kind"] == "task_result"]
    sec = sorted(e["seconds"] for e in ok if e.get("seconds") is not None)
    pt = [e.get("prompt_tokens") or 0 for e in ok]
    ct = [e.get("completion_tokens") or 0 for e in ok]
    rt, _ = reasoning_tokens(run)
    return {
        "tasks": len(tasks), "task_seconds_mean": round(st.mean(t["seconds"] for t in tasks), 1) if tasks else None,
        "calls": len(calls), "ok": len(ok), "failed": sum(e.get("outcome") == "failed" for e in calls),
        "context_overflow": sum(e.get("outcome") == "context_overflow" for e in calls),
        "trimmed": sum(bool(e.get("trimmed")) for e in calls),
        "cut_off_at_token_limit": sum(e.get("finish_reason") == "length" for e in ok),
        "empty_replies": sum(bool(e.get("output_empty")) for e in ok),
        "latency_mean_s": round(st.mean(sec), 1) if sec else None,
        "latency_p95_s": round(sec[int(0.95 * len(sec)) - 1], 1) if sec else None, "latency_max_s": max(sec) if sec else None,
        "calls_over_80s": sum(s > 80 for s in sec),
        "prompt_tokens_mean": round(st.mean(pt)) if pt else None, "prompt_tokens_max": max(pt) if pt else None,
        "prompt_tokens_sum": sum(pt), "completion_tokens_sum": sum(ct), "reasoning_tokens_sum": rt,
        "calls_per_task": round(len(ok) / len(tasks), 1) if tasks else None,
        "task_success": sum(bool(t.get("success")) for t in tasks),
    }


def scan_key(root):
    from replication.appworld import run_appworld_uva as w
    key = w.read_settings().get("UVA_API_KEY")
    if not key:
        return {"error": "no key available to scan for"}
    needle = key.encode()
    hits, files = {}, 0
    for dirpath, _, names in os.walk(root):
        for n in names:
            files += 1
            p = os.path.join(dirpath, n)
            try:
                with open(p, "rb") as f:
                    found = needle in f.read()
            except OSError:
                continue
            if found:
                top = os.path.relpath(p, root).split(os.sep)[0:4]
                hits["/".join(top)] = hits.get("/".join(top), 0) + 1
    return {"files_scanned": files, "files_containing_key": sum(hits.values()), "where": hits}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("root")
    p.add_argument("--scan-key", action="store_true")
    a = p.parse_args()
    out = {}
    for run in sorted(Path(a.root).glob("experiments/outputs/*/run")):
        out[run.parent.name] = summarize(run)
    print(json.dumps(out, indent=1))
    if a.scan_key:
        print("KEY SCAN:", json.dumps(scan_key(a.root)))


if __name__ == "__main__":
    main()
