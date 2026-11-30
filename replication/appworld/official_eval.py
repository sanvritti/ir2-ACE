"""AppWorld's own TGC/SGC for one finished experiment (the same computation as `appworld evaluate <name> <dataset>`).

  python -m replication.appworld.official_eval --root ROOT --name EXPERIMENT --dataset test_normal

Writes ROOT/experiments/outputs/EXPERIMENT/run/official_<dataset>.json and prints it. TGC/SGC are percentages.
Every task of the dataset must have outputs. A task that never produced any (the agent crashed on it, or the run was cut short)
is filled in with an empty run, which AppWorld scores as a failed task, and the number of such tasks is recorded in the result.
--partial (rehearsals only) instead evaluates just the tasks that exist.
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--dataset", required=True)
    p.add_argument("--partial", action="store_true", help="rehearsals only: evaluate just the tasks that have outputs")
    args = p.parse_args()

    from replication.appworld import runtime
    runtime.configure_environment(args.root)
    import appworld_experiments.code  # noqa: F401
    from appworld import AppWorld
    from appworld.evaluator import evaluate_dataset, evaluate_tasks
    from appworld.task import load_task_ids

    ids = load_task_ids(args.dataset)
    tasks_dir = Path(args.root) / "experiments" / "outputs" / args.name / "tasks"
    missing = [t for t in ids if not (tasks_dir / t / "dbs").exists()]
    if args.partial:
        aggregate = evaluate_tasks(task_ids=[t for t in ids if t not in missing], experiment_name=args.name)["aggregate"]
    else:
        # a task with no output (agent crashed on it, run cut short) is filled with an empty run = scored as failed
        for task_id in missing:
            with AppWorld(task_id=task_id, experiment_name=args.name, random_seed=123):
                pass
        # aggregate_only=True returns the bare aggregate, which the evaluator then fails to format (KeyError 'aggregate')
        aggregate = evaluate_dataset(args.name, args.dataset, print_report=False)["aggregate"]
    result = {"experiment": args.name, "dataset": args.dataset, "tasks": len(ids), "partial": args.partial,
              "tasks_without_output_scored_as_failed": 0 if args.partial else len(missing),
              "tgc": aggregate["task_goal_completion"], "sgc": aggregate["scenario_goal_completion"]}
    out = Path(args.root) / "experiments" / "outputs" / args.name / "run" / f"official_{args.dataset}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2))
    print(json.dumps(result))


if __name__ == "__main__":
    main()
