"""Result bookkeeping: per-run summaries (used by run_ace.py) and the E1-E4 comparison table.

  python -m replication.summarize replication/reports/<run>
"""
import glob
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

CONDITIONS = [("E1 base", None), ("E2 append", "append"), ("E3 ACE", "ace"), ("E3b ACE no GT", "ace_nogt"), ("E4 rewrite", "rewrite")]


def llm_usage(log_dir):
    """Token and failed-call counts from the per-call JSON logs written by upstream llm.py."""
    usage = {}
    for path in glob.glob(os.path.join(log_dir, "*.json")):
        with open(path) as f:
            call = json.load(f)
        phase = "adapt" if call["call_id"].startswith("train_") else "eval"
        u = usage.setdefault(f"{phase}/{call['role']}", {
            "calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "failed_calls": 0})
        u["calls"] += 1
        u["prompt_tokens"] += call.get("prompt_num_tokens", 0)
        u["completion_tokens"] += call.get("response_num_tokens", 0)
        u["failed_calls"] += int("error" in call)
    return usage


def playbook_summary(playbook):
    from playbook_utils import get_playbook_stats
    from utils import count_tokens
    return {"tokens": count_tokens(playbook), "bullets": get_playbook_stats(playbook)["total_bullets"]}


def train_summary(out, args):
    """Collect one `train` run (upstream's ace_run_* folder inside `out`) into out/summary.json."""
    run_dir = Path(sorted(glob.glob(os.path.join(out, "ace_run_*")))[-1])
    curve = json.loads((run_dir / "train_results.json").read_text())["results"]
    steps = json.loads((run_dir / "pre_train_post_train_results.json").read_text())
    failures = run_dir / "detailed_llm_logs" / "curator_failures.txt"

    # Same rule as upstream: first checkpoint with strictly higher val accuracy; step 0 = initial playbook.
    best_step, best_acc = 0, 0.0
    for r in curve:
        if r["val_result"]["accuracy"] > best_acc:
            best_step, best_acc = r["step"], r["val_result"]["accuracy"]

    playbooks = {}
    for name in ("best", "final"):
        text = (run_dir / f"{name}_playbook.txt").read_text()
        (Path(out) / f"{name}_playbook.txt").write_text(text)
        playbooks[name] = playbook_summary(text)

    summary = {
        "args": args,
        "val_curve": [{"step": r["step"], "val_acc": r["val_result"]["accuracy"],
                       "playbook_tokens": r["playbook_num_tokens"],
                       "no_answer": r["val_result"].get("no_answer", 0),
                       "scored": r["val_result"].get("total")} for r in curve],
        "best_val_acc": best_acc,
        "best_step": best_step,
        "train_pre_acc": sum(s["pre_train_result"]["is_correct"] for s in steps) / len(steps),
        "train_post_acc": sum(s["post_train_result"]["is_correct"] for s in steps) / len(steps),
        "best_playbook": playbooks["best"],
        "final_playbook": playbooks["final"],
        "curator_failures": failures.read_text().count("CURATOR FAILURE LOG") if failures.exists() else 0,
        "llm_usage": llm_usage(str(run_dir / "detailed_llm_logs")),
    }
    (Path(out) / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary


def _load(path):
    return json.loads(path.read_text()) if path.exists() else None


def _tokens(usage, phase):
    return sum(v["prompt_tokens"] + v["completion_tokens"] for k, v in usage.items() if k.startswith(phase + "/"))


def _pct(x):
    return "-" if x is None else f"{100 * x:.1f}"


def partial_scores(folder, n_val=None):
    """Plain-text warnings for every score that did not cover all requested examples (upstream drops failed calls silently)."""
    folder, notes = Path(folder), []
    for name in ("base_val", "base_test", "ace_test", "append_test", "rewrite_test", "ace_nogt_test", "val_step500"):
        s = _load(folder / name / "summary.json")
        if s and s["results"].get("total", 0) < s["results"].get("requested", s["results"].get("total", 0)):
            notes.append(f"{name}: scored {s['results']['total']} of {s['results']['requested']} examples")
    for method in ("ace", "append", "rewrite", "ace_nogt"):
        s = _load(folder / method / "summary.json")
        n = s and s["args"].get("n_val")
        for point in (s["val_curve"] if s else []):
            if point.get("scored") is not None and n and point["scored"] < n:
                notes.append(f"{method} validation at step {point['step']}: scored {point['scored']} of {n} examples")
    return notes


def table(folder):
    folder = Path(folder)
    lines = ["| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | Bullets | "
             "Adapt tokens | Curator failures | Failed calls |", "|" + "---|" * 9]
    for label, method in CONDITIONS:
        if method is None:
            val, test = _load(folder / "base_val/summary.json"), _load(folder / "base_test/summary.json")
            row = [label, _pct(val and val["results"]["accuracy"]), _pct(test and test["results"]["accuracy"]),
                   _pct(val and val["results"]["format_failure_rate"]), "0", "0", "0", "-", "-"]
        else:
            train, test = _load(folder / method / "summary.json"), _load(folder / f"{method}_test/summary.json")
            if not train:
                continue
            last = train["val_curve"][-1] if train["val_curve"] else {"no_answer": 0}
            row = [label, _pct(train["best_val_acc"]) + f" (step {train['best_step']})",
                   _pct(test and test["results"]["accuracy"]), _pct(last["no_answer"] / train["args"]["n_val"]),
                   str(train["best_playbook"]["tokens"]), str(train["best_playbook"]["bullets"]),
                   str(_tokens(train["llm_usage"], "adapt")), str(train["curator_failures"]),
                   str(sum(v["failed_calls"] for v in train["llm_usage"].values()))]
        lines.append("| " + " | ".join(row) + " |")
    lines.append("\nVal acc of E2-E4 is the best checkpoint on that same val set (optimistic); "
                 "compare conditions on the test column once it is filled.")
    for note in partial_scores(folder):
        lines.append(f"\nWARNING partial score, {note}.")
    return "\n".join(lines)


def aggregate(folders):
    """Test accuracy per condition over run folders. A condition missing from a run (crashed) is skipped for
    that condition only; gain vs E1 is computed on the runs where both exist."""
    import statistics
    cond = [("E1 base", "base_test"), ("E2 append", "append_test"), ("E3 ACE", "ace_test"), ("E4 rewrite", "rewrite_test")]
    runs = {Path(f).name: [_load(Path(f) / t / "summary.json") for _, t in cond] for f in folders}
    lines = [f"Test accuracy (%) per condition; runs: {', '.join(runs)}", "",
             "| Condition | Runs | Mean | SD | Min | Max | Per run | Mean gain vs E1 |", "|---|---|---|---|---|---|---|---|"]
    for i, (label, _) in enumerate(cond):
        have = {k: v[i]["results"]["accuracy"] * 100 for k, v in runs.items() if v[i]}
        a = list(have.values())
        gains = [have[k] - runs[k][0]["results"]["accuracy"] * 100 for k in have if runs[k][0]]
        gain = "-" if i == 0 or not gains else f"{statistics.mean(gains):+.1f}"
        sd = f"{statistics.stdev(a):.1f}" if len(a) > 1 else "-"
        lines.append(f"| {label} | {len(a)}/{len(runs)} | {statistics.mean(a):.1f} | {sd} | {min(a):.1f} | {max(a):.1f} | "
                     f"{', '.join(f'{x:.1f}' for x in a)} | {gain} |")
    return "\n".join(lines)


if __name__ == "__main__":
    if sys.argv[1] == "--aggregate":
        print(aggregate(sys.argv[2:]))
    else:
        print(table(sys.argv[1]))
