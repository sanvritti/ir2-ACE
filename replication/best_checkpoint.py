"""Best-on-validation playbook of a (possibly unfinished) offline ACE run, from the files upstream writes at every eval step.

  python -m replication.best_checkpoint RUN_DIR [--copy_to FILE]

RUN_DIR is the `train` output folder (contains ace_run_*/). Uses train_results.json (val accuracy per checkpoint) and
intermediate_playbooks/. The rule is upstream's: a later checkpoint replaces the best only if its val accuracy is strictly higher.
Needed because upstream writes best_playbook.txt only after the last step, so a run stopped by the time limit has none.
"""
import argparse
import glob
import json
import os
import shutil
import sys


def best_checkpoint(run_dir):
    ace_run = sorted(glob.glob(os.path.join(run_dir, "ace_run_*")))[-1]
    results = json.load(open(os.path.join(ace_run, "train_results.json")))["results"]
    best = None
    for r in results:
        acc = r["val_result"].get("accuracy")
        if acc is not None and (best is None or acc > best["val_acc"]):
            best = {"epoch": r["epoch"], "step": r["step"], "val_acc": acc, "playbook_tokens": r["playbook_num_tokens"]}
    if best is None:
        raise SystemExit("no validated checkpoint")
    best["path"] = os.path.join(ace_run, "intermediate_playbooks", f"epoch_{best['epoch']}_step_{best['step']}_playbook.txt")
    best["all_checkpoints"] = [(r["step"], r["val_result"].get("accuracy")) for r in results]
    return best


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run_dir")
    p.add_argument("--copy_to", default=None)
    a = p.parse_args()
    b = best_checkpoint(a.run_dir)
    if not os.path.exists(b["path"]):
        sys.exit(f"missing {b['path']}")
    if a.copy_to:
        shutil.copy(b["path"], a.copy_to)
    print(json.dumps(b))
