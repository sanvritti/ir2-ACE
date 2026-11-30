"""Summarise one or more AppWorld runs from their event logs (no GPU needed).

  python -m replication.appworld.report RUN_DIR [RUN_DIR ...]      # RUN_DIR = .../experiments/outputs/<name>/run
  python -m replication.appworld.report RUN_DIR --official test_normal --name <experiment_name>   # + AppWorld's own TGC/SGC

Failure taxonomy for unsuccessful tasks (first match wins):
  infrastructure   a generator/reflector/curator call failed or hit the context limit during the task
  out_of_steps     the last attempt used all 40 steps without finishing
  wrong_result     the agent finished but the unit tests failed (a genuine model/task failure)
"format" (generator output without a ```python block, or cut off at the token limit) is counted separately because it can
coincide with any of the above.
"""
import argparse
import collections
import glob
import json
import statistics
import sys
from pathlib import Path

MAX_STEPS = 40


def load(run_dir):
    events = []
    for path in sorted(glob.glob(str(Path(run_dir) / "events" / "events_p*.jsonl"))):
        with open(path) as f:
            events += [json.loads(line) for line in f if line.strip()]
    return sorted(events, key=lambda e: e["t"])


def summarize(run_dir):
    ev = load(run_dir)
    by = collections.defaultdict(list)
    for e in ev:
        by[e["kind"]].append(e)
    llm = by["llm_call"]
    ok = [e for e in llm if e.get("outcome") == "ok"]
    out = {"run": str(run_dir)}

    results = by["task_result"]
    scen = collections.defaultdict(list)
    for r in results:
        scen[r["scenario_id"]].append(bool(r.get("success")))
    out["tasks"] = len(results)
    out["tgc"] = round(100 * sum(bool(r.get("success")) for r in results) / max(len(results), 1), 1)
    out["scenarios"] = len(scen)
    out["sgc"] = round(100 * sum(all(v) for v in scen.values()) / max(len(scen), 1), 1)
    out["rollouts"] = sum(r.get("attempts") or 1 for r in results)

    per_task_calls = collections.defaultdict(list)
    for e in llm:
        per_task_calls[e.get("task_id")].append(e)
    categories = collections.Counter()
    for r in results:
        if r.get("success"):
            categories["success"] += 1
            continue
        calls = per_task_calls[r["task_id"]]
        if r.get("success") is None or r.get("error") or any(c.get("outcome") in ("failed", "context_overflow") for c in calls):
            categories["infrastructure"] += 1
        elif (r.get("last_attempt_steps") or 0) >= MAX_STEPS:
            categories["out_of_steps"] += 1
        else:
            categories["wrong_result"] += 1
    out["task_outcomes"] = dict(categories)

    gen = [e for e in ok if e["role"] == "generator"]
    out["format"] = {"generator_calls": len(gen),
                     "no_code_block": sum(not e.get("has_code_block") for e in gen),
                     "cut_off_at_token_limit": sum(e.get("finish_reason") == "length" for e in ok)}
    out["llm"] = {"calls": len(llm), "failed": sum(e.get("outcome") == "failed" for e in llm),
                  "context_overflow": sum(e.get("outcome") == "context_overflow" for e in llm),
                  "calls_with_trimmed_prompt": sum(bool(e.get("trimmed")) for e in llm)}
    trims = by["context_trim"]
    out["context_trims"] = {"events": len(trims), "by_role": dict(collections.Counter(e["role"] for e in trims)),
                            "observations_elided": sum(e.get("observations_elided", 0) for e in trims),
                            "turns_dropped": sum(e.get("turns_dropped", 0) for e in trims),
                            "middle_truncated": sum(bool(e.get("middle_truncated_tokens_removed")) for e in trims),
                            "tokens_removed": sum(e["tokens_before"] - e.get("tokens_after", e["tokens_before"]) for e in trims)}
    cut = [e for e in ok if e.get("output_cut_off")]
    out["output_caps"] = {"outputs_cut_off": len(cut), "by_max_tokens": sum(e.get("cut_off_by") == "max_tokens" for e in cut),
                          "by_context_room": sum(e.get("cut_off_by") == "context_room" for e in cut),
                          "calls_where_context_lowered_the_cap": sum(bool(e.get("output_capped_by_context")) for e in llm)}
    tokens = {}
    for role in ("generator", "reflector", "curator"):
        rows = [e for e in ok if e["role"] == role]
        tokens[role] = {"calls": len(rows), "prompt": sum(e.get("prompt_tokens") or 0 for e in rows),
                        "completion": sum(e.get("completion_tokens") or 0 for e in rows),
                        "max_prompt": max([e.get("prompt_tokens") or 0 for e in rows], default=0),
                        "median_prompt": int(statistics.median([e.get("prompt_tokens") or 0 for e in rows] or [0]))}
    out["tokens"] = tokens
    pairs = [(e["prompt_tokens_est"], e["prompt_tokens"]) for e in ok if e.get("prompt_tokens") and not e.get("trimmed")]
    if pairs:
        errors = [(est - act) / act for est, act in pairs]
        out["token_estimate_error"] = {"median_pct": round(100 * statistics.median(errors), 1),
                                       "worst_underestimate_pct": round(100 * min(errors), 1), "n": len(pairs)}
    times = [e["t"] for e in ev]
    out["wall_seconds"] = round(max(times) - min(times), 1) if times else 0
    out["steps_per_attempt"] = {"mean": round(statistics.mean([r.get("last_attempt_steps") or 0 for r in results] or [0]), 1)}

    cur = by["curator"]
    out["curator"] = {"calls": len(cur), "outcomes": dict(collections.Counter(
        (e["outcome"] + (":" + e["reason"] if e.get("reason") else "")) for e in cur)),
        "operations_dropped_by_whitelist": sum(len(e.get("dropped_operations") or []) for e in cur)}
    up = by["playbook_update"]
    out["playbook"] = {"updates": len(up), "final_tokens": up[-1]["playbook_tokens"] if up else None,
                       "final_bullets": up[-1]["n_bullets"] if up else None}
    out["reflections"] = dict(collections.Counter(e["purpose"] for e in by["reflection"]))
    return out


def render(s):
    t = s["tokens"]
    lines = [f"### {s['run']}",
             f"- tasks {s['tasks']} (scenarios {s['scenarios']}), rollouts {s['rollouts']}: TGC {s['tgc']}%, SGC {s['sgc']}%",
             f"- outcomes: {s['task_outcomes']}",
             f"- format: {s['format']}",
             f"- llm: {s['llm']}", f"- context trims: {s['context_trims']}", f"- output caps: {s['output_caps']}",
             f"- tokens: " + "; ".join(f"{r}: {v['calls']} calls, prompt {v['prompt']:,} / completion {v['completion']:,}, "
                                         f"prompt median {v['median_prompt']:,} max {v['max_prompt']:,}" for r, v in t.items() if v["calls"]),
             f"- token estimate vs vLLM (untrimmed prompts): {s.get('token_estimate_error')}",
             f"- curator: {s['curator']}", f"- playbook: {s['playbook']}", f"- reflections: {s['reflections']}",
             f"- wall time {s['wall_seconds']}s, mean steps in last attempt {s['steps_per_attempt']['mean']}"]
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("runs", nargs="+")
    p.add_argument("--official", default=None, help="also run AppWorld's evaluate for this dataset (needs --name)")
    p.add_argument("--name", default=None)
    p.add_argument("--gate", action="store_true",
                   help="exit non-zero on infrastructure problems (failed calls, context overflow, no tasks, mostly no code block)")
    args = p.parse_args()
    problems = []
    for run in args.runs:
        s = summarize(run)
        (Path(run) / "summary.json").write_text(json.dumps(s, indent=2))
        print(render(s) + "\n")
        if s["tasks"] == 0:
            problems.append(f"{run}: no task finished")
        if s["llm"]["failed"] or s["llm"]["context_overflow"]:
            problems.append(f"{run}: {s['llm']['failed']} failed calls, {s['llm']['context_overflow']} context overflows")
        f = s["format"]
        if f["generator_calls"] and f["no_code_block"] / f["generator_calls"] > 0.5:
            problems.append(f"{run}: {f['no_code_block']}/{f['generator_calls']} generator replies without a code block")
    if args.official:
        from appworld.evaluator import evaluate_dataset
        evaluate_dataset(args.name, args.official, aggregate_only=True, print_report=True)
    if args.gate:
        print("GATE:", "FAILED " + "; ".join(problems) if problems else "passed")
        return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
