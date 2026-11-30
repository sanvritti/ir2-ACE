"""Run one AppWorld experiment against the local vLLM server (run from the repository root, in .venv-appworld).

  python -m replication.appworld.run_appworld --config ace_adapt_gt --name ace_gt_s0 --seed 0
  python -m replication.appworld.run_appworld --config ace_eval --name ace_gt_s0_test_normal --dataset test_normal \
      --playbook RUN_DIR/playbook.txt --num-processes 8

Mirrors upstream `appworld run` (same config loading, epochs, task chunking) but registers our logged agents, bypasses the broken
upstream package __init__, guards the context window and writes structured events. Adaptation must use one process; evaluation
of a frozen playbook can use many.
"""
import argparse
import json
import os
import random
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

USER = os.environ.get("USER", "user")
SCRATCH = Path(os.environ.get("ACE_SCRATCH", f"/scratch-shared/{USER}/ace"))
DATA_HOME = Path(os.environ.get("APPWORLD_DATA_HOME", Path.home() / "appworld_root"))
CONFIG_DIR = Path(__file__).resolve().parent / "configs"


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", required=True, help="name of a file in replication/appworld/configs (without .jsonnet)")
    p.add_argument("--name", required=True, help="experiment name = AppWorld output folder name")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--model", default="qwen3-8b", help="served model name of the vLLM server")
    p.add_argument("--dataset", default=None, help="train|dev|test_normal|test_challenge (overrides the config)")
    p.add_argument("--playbook", default=None, help="frozen playbook for ace_eval")
    p.add_argument("--task-ids", nargs="*", default=None, help="explicit task ids (smoke tests)")
    p.add_argument("--resume", action="store_true", help="continue an interrupted run of the same --name")
    p.add_argument("--epochs", type=int, default=None, help="adaptation epochs (config default 1; the paper text says up to 5)")
    p.add_argument("--stride", type=int, default=None, help="take every N-th task (spreads smoke tests over scenarios)")
    p.add_argument("--sample-size", type=int, default=None, help="first N tasks of the dataset")
    p.add_argument("--num-processes", type=int, default=1)
    p.add_argument("--process-index", type=int, default=None)
    p.add_argument("--root", default=str(SCRATCH / "appworld_root"), help="AppWorld root (outputs land here)")
    return p.parse_args()


def ensure_root(root):
    root = Path(root)
    (root / "experiments" / "outputs").mkdir(parents=True, exist_ok=True)
    data = root / "data"
    if not data.exists():
        data.symlink_to(DATA_HOME / "data")      # downloaded once into the home directory
    return root


def spawn_workers(args):
    """Same idea as `appworld run --num-processes`: one subprocess per chunk of tasks."""
    argv = [a for a in sys.argv[1:]]
    procs = [subprocess.Popen([sys.executable, "-m", "replication.appworld.run_appworld", *argv,
                               "--process-index", str(i)]) for i in range(args.num_processes)]
    codes = [p.wait() for p in procs]
    if any(codes):
        sys.exit(f"worker exit codes: {codes}")


def main():
    args = parse_args()
    if args.num_processes > 1 and args.process_index is None:
        return spawn_workers(args)

    root = ensure_root(args.root)
    run_dir = Path(root) / "experiments" / "outputs" / args.name / "run"
    run_dir.mkdir(parents=True, exist_ok=True)
    os.environ.update(RUN_SEED=str(args.seed), SERVED_MODEL_NAME=args.model, RUN_DIR=str(run_dir),
                      DATASET=args.dataset or "train", PLAYBOOK=args.playbook or "")

    from replication.appworld import runtime
    runtime.prepare(root, cache_dir=SCRATCH / "appworld_cache")
    index = args.process_index or 0
    runtime.EVENTS.open(run_dir / "events" / f"events_p{index}.jsonl")

    from appworld.common.utils import jsonnet_load
    from appworld.task import Task, load_task_ids
    from replication.appworld import agents  # noqa: F401  (registers the *_logged agents)
    from appworld_experiments.code.ace.adaptation_agent import StarAgent
    from appworld_experiments.code.ace.base_agent import BaseAgent
    from appworld_experiments.code.ace.evaluation_agent import Agent

    cfg = jsonnet_load(str(CONFIG_DIR / f"{args.config}.jsonnet"))
    runner = cfg["config"]
    run_type, agent_cfg = runner["run_type"], runner["agent"]
    dataset = args.dataset or runner.get("dataset")
    if args.config == "ace_eval" and not args.playbook:
        sys.exit("--playbook is required for ace_eval")
    if run_type == "ace-adaptation" and args.num_processes > 1:
        sys.exit("adaptation is sequential (one shared playbook); use --num-processes 1")

    task_ids = args.task_ids or load_task_ids(dataset)
    if run_type == "ace-adaptation" and args.seed > 0 and not args.task_ids:
        # at temperature 0 a seed would otherwise change nothing: seed 0 = original order, seed>0 = seeded shuffle
        random.Random(args.seed).shuffle(task_ids)
    if args.stride:
        task_ids = task_ids[::args.stride]
    if args.sample_size:
        task_ids = task_ids[:args.sample_size]
    for task_id in task_ids:
        Task.load(task_id=task_id)                       # fail early on a bad id
    task_ids = task_ids * (args.epochs or runner.get("num_epochs", 1))

    base = {"ace-adaptation": StarAgent, "ace-evaluation": Agent, "non-ace-evaluation": BaseAgent}[run_type]
    agent = base.from_dict(agent_cfg)
    agent.run_dir = str(run_dir)

    if args.resume:
        # continue a run that stopped (time limit): skip tasks this process already finished, reload the playbook
        events_file = run_dir / "events" / f"events_p{index}.jsonl"
        done = 0
        if events_file.exists():
            done = sum(1 for line in open(events_file) if line.strip()
                       and json.loads(line)["kind"] == "task_result" and "attempts" in json.loads(line))
        playbook_file = run_dir / "playbook.txt"
        if run_type == "ace-adaptation" and done and playbook_file.exists():
            from appworld_experiments.code.ace.playbook import get_next_global_id
            agent.playbook = playbook_file.read_text()
            agent.next_global_id = get_next_global_id(agent.playbook)
            agent._update_count = len(list((run_dir / "playbooks").glob("v*.txt")))
        agent.skip_first = done
        runtime.EVENTS.emit("run_resume", skipped_tasks=done)

    if index == 0:
        (run_dir / "run_config.json").write_text(json.dumps({
            "args": vars(args), "config": cfg, "dataset": dataset, "n_tasks": len(task_ids),
            "context_len": runtime.CONTEXT_LEN, "upstream_commit": os.popen(
                f"git -C {runtime.APPWORLD_REPO} rev-parse HEAD").read().strip()}, indent=2, default=str))
    runtime.EVENTS.emit("run_start", config=args.config, name=args.name, dataset=dataset, n_tasks=len(task_ids),
                        process_index=index, num_processes=args.num_processes)
    agent.solve_tasks(task_ids=task_ids, experiment_name=args.name, num_processes=args.num_processes,
                      process_index=index)
    runtime.EVENTS.emit("run_end")


if __name__ == "__main__":
    main()
