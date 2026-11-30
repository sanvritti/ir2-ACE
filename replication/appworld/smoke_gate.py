"""Pass/fail check of the AppWorld smoke test. Exit code 0 only if the smoke test really worked, not merely finished.

  python -m replication.appworld.smoke_gate ROOT        # ROOT = the smoke job's appworld root

Requires, for all six smoke runs: every task finished; no failed LLM calls or context overflows; no task crashed; at least half of
the generator replies contain a code block. And for the two adaptation runs: the Curator produced at least one applied playbook update.
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from replication.appworld.report import summarize  # noqa: E402

EXPECTED_TASKS = {"smoke_gt": 3, "smoke_nogt": 3, "smoke_base_train": 3, "smoke_base_dev": 3,
                  "smoke_eval_seedplaybook": 3, "smoke_eval_gtplaybook": 3}


def main(root):
    problems = []
    for name, n in EXPECTED_TASKS.items():
        run = Path(root) / "experiments" / "outputs" / name / "run"
        if not (run / "events").exists():
            problems.append(f"{name}: did not run")
            continue
        s = summarize(run)
        if s["tasks"] != n:
            problems.append(f"{name}: {s['tasks']}/{n} tasks finished")
        if s["llm"]["failed"] or s["llm"]["context_overflow"]:
            problems.append(f"{name}: {s['llm']['failed']} failed LLM calls, {s['llm']['context_overflow']} context overflows")
        if s["task_outcomes"].get("infrastructure"):
            problems.append(f"{name}: {s['task_outcomes']['infrastructure']} tasks hit infrastructure errors")
        f = s["format"]
        if f["generator_calls"] and f["no_code_block"] / f["generator_calls"] > 0.5:
            problems.append(f"{name}: {f['no_code_block']}/{f['generator_calls']} generator replies without a code block")
        if name in ("smoke_gt", "smoke_nogt") and s["playbook"]["updates"] < 1:
            problems.append(f"{name}: the Curator made no playbook update ({s['curator']['outcomes']})")
    print("SMOKE GATE:", "FAILED - " + "; ".join(problems) if problems else "passed")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
