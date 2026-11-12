"""Entry point for our controlled ACE experiments (run from the repository root).

  python -m replication.run_ace train --task formula --method ace --out RUN_DIR ...
  python -m replication.run_ace eval  --task formula --split val  --playbook none|PATH --out RUN_DIR ...

`train` runs the upstream offline ACE loop (generator -> reflector -> curator) with the chosen
curator variant and keeps the playbook that scores best on the validation split.
`eval` scores a frozen playbook (or none) on one split; the test split is only touched here.
Both write RUN_DIR/summary.json with accuracy, token usage, playbook size and failure counts.
"""
import argparse
import glob
import json
import os
import random
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from ace import ACE  # noqa: E402
from eval.finance.data_processor import DataProcessor, load_data  # noqa: E402
from playbook_utils import get_playbook_stats  # noqa: E402
from utils import count_tokens, evaluate_test_set  # noqa: E402

from replication import local_llm  # noqa: E402
from replication.curators import AppendCurator, RewriteCurator  # noqa: E402

DATA_CONFIG = REPO / "eval/finance/data/sample_config.json"
SPLIT_KEYS = {"train": "train_data", "val": "val_data", "test": "test_data"}


def load_split(task, split, n, seed):
    """Seeded random subset of a split (n=None -> whole split, shuffled)."""
    with open(DATA_CONFIG) as f:
        path = REPO / json.load(f)[task][SPLIT_KEYS[split]]
    raw = load_data(str(path))
    rng = random.Random(seed)
    rng.shuffle(raw)
    return DataProcessor(task).process_task_data(raw[:n] if n else raw)


def llm_usage(log_dir):
    """Token and failure accounting over the per-call JSON logs written by upstream llm.py."""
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


def curator_failures(log_dir):
    path = os.path.join(log_dir, "curator_failures.txt")
    if not os.path.exists(path):
        return 0
    with open(path) as f:
        return f.read().count("CURATOR FAILURE LOG")


def playbook_summary(playbook):
    stats = get_playbook_stats(playbook)
    return {"tokens": count_tokens(playbook), "bullets": stats["total_bullets"]}


def write_json(path, obj):
    with open(path, "w") as f:
        json.dump(obj, f, indent=2)


def args_dict(args):
    return {k: v for k, v in vars(args).items() if k != "func"}


def setup(args):
    os.makedirs(args.out, exist_ok=True)
    return local_llm.install(enable_thinking=args.thinking, seed=args.seed)


def build_ace(args, client, initial_playbook=None):
    system = ACE(api_provider="local", generator_model=args.model, reflector_model=args.model,
                 curator_model=args.model, max_tokens=args.max_tokens, initial_playbook=initial_playbook)
    if args.method == "append":
        system.curator = AppendCurator()
    elif args.method == "rewrite":
        system.curator = RewriteCurator(client, args.model, args.max_tokens)
    return system


def read_playbook(path):
    if not path or path == "none":
        return None
    return Path(path).read_text()


def cmd_train(args):
    client = setup(args)
    if args.n_train % args.eval_steps:
        print(f"WARNING: n_train={args.n_train} is not a multiple of eval_steps={args.eval_steps}; "
              "the last playbook is never validated")
    train = load_split(args.task, "train", args.n_train, args.seed)
    val = load_split(args.task, "val", args.n_val, args.seed)
    system = build_ace(args, client, read_playbook(args.init_playbook))
    config = {
        "num_epochs": 1, "max_num_rounds": args.max_num_rounds, "curator_frequency": 1,
        "eval_steps": args.eval_steps, "save_steps": args.eval_steps,
        "playbook_token_budget": args.playbook_token_budget, "task_name": args.task,
        "json_mode": False, "no_ground_truth": False, "save_dir": args.out,
        "test_workers": args.workers, "use_bulletpoint_analyzer": False, "api_provider": "local",
    }
    system.run(mode="offline", train_samples=train, val_samples=val, test_samples=[],
               data_processor=DataProcessor(args.task), config=config)

    run_dir = sorted(glob.glob(os.path.join(args.out, "ace_run_*")))[-1]
    log_dir = os.path.join(run_dir, "detailed_llm_logs")
    with open(os.path.join(run_dir, "train_results.json")) as f:
        curve = json.load(f)["results"]
    with open(os.path.join(run_dir, "pre_train_post_train_results.json")) as f:
        steps = json.load(f)
    # Same rule as upstream: first checkpoint with strictly higher val accuracy; 0 = initial playbook.
    best_step, best_acc = 0, 0.0
    for r in curve:
        if r["val_result"]["accuracy"] > best_acc:
            best_step, best_acc = r["step"], r["val_result"]["accuracy"]

    for name in ("best_playbook.txt", "final_playbook.txt"):
        Path(args.out, name).write_text(Path(run_dir, name).read_text())
    summary = {
        "args": args_dict(args),
        "val_curve": [{"step": r["step"], "val_acc": r["val_result"]["accuracy"],
                       "playbook_tokens": r["playbook_num_tokens"],
                       "no_answer": r["val_result"].get("no_answer", 0)} for r in curve],
        "best_val_acc": best_acc,
        "best_step": best_step,
        "train_pre_acc": sum(s["pre_train_result"]["is_correct"] for s in steps) / len(steps),
        "train_post_acc": sum(s["post_train_result"]["is_correct"] for s in steps) / len(steps),
        "best_playbook": playbook_summary(Path(args.out, "best_playbook.txt").read_text()),
        "final_playbook": playbook_summary(Path(args.out, "final_playbook.txt").read_text()),
        "curator_failures": curator_failures(log_dir),
        "llm_usage": llm_usage(log_dir),
    }
    write_json(os.path.join(args.out, "summary.json"), summary)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("args", "llm_usage")}, indent=2))


def cmd_eval(args):
    client = setup(args)
    samples = load_split(args.task, args.split, args.n, args.seed)
    system = build_ace(args, client, read_playbook(args.playbook))
    log_dir = os.path.join(args.out, "detailed_llm_logs")
    results, error_log = evaluate_test_set(DataProcessor(args.task), system.generator, system.playbook,
                                           samples, args.max_tokens, log_dir, max_workers=args.workers)
    results["requested"] = len(samples)
    results["format_failure_rate"] = results["no_answer"] / max(results["total"], 1)
    summary = {"args": args_dict(args), "results": results, "playbook": playbook_summary(system.playbook),
               "llm_usage": llm_usage(log_dir)}
    write_json(os.path.join(args.out, "summary.json"), summary)
    write_json(os.path.join(args.out, "errors.json"), error_log)
    print(json.dumps(summary["results"], indent=2))


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--task", default="formula", choices=["formula", "finer"])
    common.add_argument("--model", default="qwen3-8b", help="served model name of the vLLM server")
    common.add_argument("--out", required=True)
    common.add_argument("--seed", type=int, default=0, help="seeds data subsets, order and sampling")
    common.add_argument("--max_tokens", type=int, default=4096)
    common.add_argument("--workers", type=int, default=16, help="parallel requests during evaluation")
    common.add_argument("--thinking", action="store_true", help="enable Qwen3 thinking mode (default off)")

    t = sub.add_parser("train", parents=[common])
    t.add_argument("--method", choices=["ace", "append", "rewrite"], default="ace")
    t.add_argument("--n_train", type=int, required=True)
    t.add_argument("--n_val", type=int, required=True)
    t.add_argument("--eval_steps", type=int, default=10)
    t.add_argument("--max_num_rounds", type=int, default=3)
    t.add_argument("--playbook_token_budget", type=int, default=8000)
    t.add_argument("--init_playbook", default=None)
    t.set_defaults(func=cmd_train)

    e = sub.add_parser("eval", parents=[common])
    e.add_argument("--split", choices=["train", "val", "test"], required=True)
    e.add_argument("--n", type=int, default=None, help="subset size (default: whole split)")
    e.add_argument("--playbook", default="none", help="path to a frozen playbook, or 'none'")
    e.set_defaults(func=cmd_eval, method="ace")
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()
    args.func(args)
