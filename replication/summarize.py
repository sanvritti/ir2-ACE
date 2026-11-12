"""Print a markdown comparison table for one experiment folder (replication/reports/<name>).

  python -m replication.summarize replication/reports/formula_qwen3-8b_n50_s0
"""
import json
import sys
from pathlib import Path

CONDITIONS = [("E1 base", None), ("E2 append", "append"), ("E3 ACE", "ace"), ("E4 rewrite", "rewrite")]


def load(path):
    path = Path(path)
    return json.loads(path.read_text()) if path.exists() else None


def tokens(usage, phase):
    rows = [v for k, v in (usage or {}).items() if k.startswith(phase + "/")]
    return sum(r["prompt_tokens"] + r["completion_tokens"] for r in rows)


def pct(x):
    return "-" if x is None else f"{100 * x:.1f}"


def main(folder):
    folder = Path(folder)
    header = ("| Condition | Val acc | Test acc | Format fail (val) % | Playbook tokens | "
              "Bullets | Adapt tokens | Curator failures | Failed calls |")
    lines = [header, "|" + "---|" * 9]
    for label, method in CONDITIONS:
        if method is None:
            val, test = load(folder / "base_val/summary.json"), load(folder / "base_test/summary.json")
            val_acc = val["results"]["accuracy"] if val else None
            fmt = val["results"]["format_failure_rate"] if val else None
            row = [label, pct(val_acc), pct(test["results"]["accuracy"]) if test else "-",
                   pct(fmt), "0", "0", "0", "-", "-"]
        else:
            train, test = load(folder / method / "summary.json"), load(folder / f"{method}_test/summary.json")
            if not train:
                continue
            last = train["val_curve"][-1] if train["val_curve"] else {"no_answer": 0}
            n_val = train["args"]["n_val"]
            failed = sum(v["failed_calls"] for v in train["llm_usage"].values())
            row = [label, pct(train["best_val_acc"]) + f" (step {train['best_step']})",
                   pct(test["results"]["accuracy"]) if test else "-",
                   pct(last["no_answer"] / n_val), str(train["best_playbook"]["tokens"]),
                   str(train["best_playbook"]["bullets"]), str(tokens(train["llm_usage"], "adapt")),
                   str(train["curator_failures"]), str(failed)]
        lines.append("| " + " | ".join(row) + " |")
    print("\n".join(lines))
    print("\nVal acc of E2-E4 is the best checkpoint on that same val set (optimistic); "
          "compare conditions on the test column once it is filled.")


if __name__ == "__main__":
    main(sys.argv[1])
