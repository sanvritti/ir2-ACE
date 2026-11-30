"""Run ACE experiments with a locally served model (run from the repository root).

  python -m replication.run_ace train --method ace|append|rewrite --n_train 50 --n_val 50 --out RUN_DIR
  python -m replication.run_ace eval --split val|test --playbook none|PATH --out RUN_DIR

`train`: upstream offline ACE loop; keeps the playbook that scores best on the val split.
`eval`:  scores one split with a frozen playbook. The test split is only ever touched here.
Both write RUN_DIR/summary.json (see summarize.py).
"""
import argparse
import json
import os
import random
import signal
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from ace import ACE  # noqa: E402
from eval.finance.data_processor import DataProcessor, load_data  # noqa: E402
from utils import evaluate_test_set  # noqa: E402

from replication import local_llm  # noqa: E402
from replication.curators import AppendCurator, RewriteCurator  # noqa: E402
from replication.summarize import llm_usage, playbook_summary, train_summary  # noqa: E402

SPLIT_KEYS = {"train": "train_data", "val": "val_data", "test": "test_data"}


def load_split(task, split, n, seed, shuffle=True):
    """Seeded random subset of a split (n=None: whole split, shuffled). shuffle=False keeps the file order, as upstream."""
    config = json.loads((REPO / "eval/finance/data/sample_config.json").read_text())
    raw = load_data(str(REPO / config[task][SPLIT_KEYS[split]]))
    if shuffle:
        random.Random(seed).shuffle(raw)
    return DataProcessor(task).process_task_data(raw[:n] if n else raw)


def install_client(args):
    """Local vLLM server (default, as in all Qwen runs) or the UvA API (GPT-OSS-120B)."""
    if args.provider == "uva":
        from replication import api_llm
        return api_llm.install(reasoning_effort=args.reasoning_effort, max_tokens_param=args.max_tokens_param,
                               seed=args.seed, usage_file=os.path.join(args.out, "api_usage.jsonl"),
                               max_attempts=args.api_max_attempts, backoff_base=args.api_backoff_base,
                               backoff_cap=args.api_backoff_cap)
    return local_llm.install(enable_thinking=None if args.no_thinking_flag else args.thinking, seed=args.seed)


def build_ace(args, client, playbook_path=None):
    playbook = Path(playbook_path).read_text() if playbook_path and playbook_path != "none" else None
    system = ACE(api_provider="local", generator_model=args.model, reflector_model=args.model,
                 curator_model=args.model, max_tokens=args.max_tokens, initial_playbook=playbook)
    if args.method == "append":
        system.curator = AppendCurator()
    elif args.method == "rewrite":
        system.curator = RewriteCurator(client, args.model, args.curator_max_tokens, enforce_budget=args.enforce_budget)
    return system


def cmd_train(args):
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # Slurm time limit: let the except below save the playbooks
    client = install_client(args)
    if args.n_train % args.eval_steps:
        print(f"WARNING: n_train={args.n_train} is not a multiple of eval_steps={args.eval_steps}; "
              "the last playbook is never validated")
    system = build_ace(args, client, args.init_playbook)
    config = {
        "num_epochs": args.num_epochs, "max_num_rounds": args.max_num_rounds, "curator_frequency": 1,
        "eval_steps": args.eval_steps, "save_steps": args.save_steps or args.eval_steps,
        "playbook_token_budget": args.playbook_token_budget, "task_name": args.task,
        "json_mode": False, "no_ground_truth": args.no_ground_truth, "save_dir": args.out,
        "test_workers": args.workers, "use_bulletpoint_analyzer": False, "api_provider": "local",
    }
    try:
        system.run(mode="offline", train_samples=load_split(args.task, "train", args.n_train, args.seed, not args.file_order),
                   val_samples=load_split(args.task, "val", args.n_val, args.seed), test_samples=[],
                   data_processor=DataProcessor(args.task), config=config)
    except BaseException:
        # Upstream writes best/final playbooks only after the last step. Keep them if a long run dies (e.g. an API
        # context error); intermediate_playbooks/ and train_results.json are already written at every eval step.
        os.makedirs(args.out, exist_ok=True)
        Path(args.out, "partial_best_playbook.txt").write_text(system.best_playbook)
        Path(args.out, "partial_final_playbook.txt").write_text(system.playbook)
        raise
    summary = train_summary(args.out, vars(args))
    print(json.dumps({k: v for k, v in summary.items() if k not in ("args", "llm_usage")}, indent=2))


def cmd_eval(args):
    client = install_client(args)
    samples = load_split(args.task, args.split, args.n, args.seed)
    system = build_ace(args, client, args.playbook)
    log_dir = os.path.join(args.out, "detailed_llm_logs")
    results, error_log = evaluate_test_set(DataProcessor(args.task), system.generator, system.playbook,
                                           samples, args.max_tokens, log_dir, max_workers=args.workers)
    results["requested"] = len(samples)
    results["unscored"] = len(samples) - results["total"]     # upstream silently skips an example whose call raised
    if results["unscored"]:
        print(f"WARNING: only {results['total']} of {len(samples)} examples were scored; the accuracy is a partial score")
    results["format_failure_rate"] = results["no_answer"] / max(results["total"], 1)
    summary = {"args": vars(args), "results": results, "playbook": playbook_summary(system.playbook),
               "llm_usage": llm_usage(log_dir)}
    for name, obj in (("summary", summary), ("errors", error_log)):
        Path(args.out, f"{name}.json").write_text(json.dumps(obj, indent=2))
    print(json.dumps(results, indent=2))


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
    common.add_argument("--no_thinking_flag", action="store_true",
                        help="local only: do not send chat_template_kwargs (models without a thinking switch, e.g. Llama)")
    common.add_argument("--provider", choices=["local", "uva"], default="local",
                        help="local = vLLM server (default); uva = UvA API, credentials from ~/.config/ace/uva.env")
    common.add_argument("--reasoning_effort", default=None, help="uva only: low|medium|high, sent as reasoning_effort")
    common.add_argument("--max_tokens_param", default="max_tokens", choices=["max_tokens", "max_completion_tokens"],
                        help="uva only: name of the output-limit parameter the server accepts")
    common.add_argument("--api_max_attempts", type=int, default=8,
                        help="uva only: attempts per call for 5xx/429/timeouts before ApiUnavailable is raised (upstream: 1000)")
    common.add_argument("--api_backoff_base", type=float, default=10.0, help="uva only: first retry wait in seconds (doubles each time)")
    common.add_argument("--api_backoff_cap", type=float, default=120.0, help="uva only: longest single retry wait in seconds")

    t = sub.add_parser("train", parents=[common])
    t.add_argument("--method", choices=["ace", "append", "rewrite"], default="ace")
    t.add_argument("--n_train", type=int, required=True)
    t.add_argument("--n_val", type=int, required=True)
    t.add_argument("--eval_steps", type=int, default=10)
    t.add_argument("--max_num_rounds", type=int, default=3)
    t.add_argument("--num_epochs", type=int, default=1, help="upstream default 1; the paper says up to 5")
    t.add_argument("--no_ground_truth", action="store_true",
                   help="the Reflector does not see the ground-truth answer (upstream option; default off = with ground truth)")
    t.add_argument("--save_steps", type=int, default=None,
                   help="write the playbook every N steps (default: same as --eval_steps, as before). A smaller value costs no API "
                        "calls and limits what a killed run loses; the exit handler did not fire under scancel (see DESIGN_CHOICES.md 11.5)")
    t.add_argument("--file_order", action="store_true",
                   help="train split in file order, no seeded shuffle (upstream behaviour; needed for the full-dataset runs)")
    t.add_argument("--playbook_token_budget", type=int, default=8000)
    t.add_argument("--init_playbook", default=None)
    t.add_argument("--enforce_budget", action="store_true",
                   help="E4 only: reject (after one compression retry) rewrites over --playbook_token_budget")
    t.add_argument("--curator_max_tokens", type=int, default=16384,
                   help="output budget of the rewrite curator only; it must re-emit the whole playbook")
    t.set_defaults(func=cmd_train)

    e = sub.add_parser("eval", parents=[common])
    e.add_argument("--split", choices=["train", "val", "test"], required=True)
    e.add_argument("--n", type=int, default=None, help="subset size (default: whole split)")
    e.add_argument("--playbook", default="none", help="path to a frozen playbook, or 'none'")
    e.set_defaults(func=cmd_eval, method="ace")
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()
    func = vars(args).pop("func")
    os.makedirs(args.out, exist_ok=True)
    func(args)
