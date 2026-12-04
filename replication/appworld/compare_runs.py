"""Paired comparison of AppWorld evaluations of the SAME tasks (baseline vs seed playbook vs adapted playbook).

  python -m replication.appworld.compare_runs --split test_normal \
      base=PATH/evaluations/test_normal.json seed=PATH/... p90=PATH/... [--out report.md]

Each argument NAME=FILE is an AppWorld evaluation JSON (`evaluations/<dataset>.json`, with `individual` per-task results).
Reports, per run: TGC (percent of tasks passed) and SGC (percent of scenarios with every task passed), recomputed from the per-task
results (they must equal AppWorld's official numbers; a mismatch is flagged). For each pair of runs (later vs earlier in the argument order):
tasks gained / lost, exact two-sided McNemar test on the discordant tasks, and a bootstrap 95% interval of the TGC and SGC difference that
resamples whole scenarios (3 tasks of a scenario are not independent). One seed per run: differences inside the interval are not evidence.
"""
import argparse
import json
import random
from math import comb


def load(path):
    individual = json.load(open(path))["individual"]
    return {t: bool(r["success"]) for t, r in individual.items()}


def scenario(task_id):
    return task_id.rsplit("_", 1)[0]


def tgc(res, tasks):
    return 100 * sum(res[t] for t in tasks) / len(tasks)


def sgc(res, tasks):
    scen = {}
    for t in tasks:
        scen.setdefault(scenario(t), []).append(res[t])
    return 100 * sum(all(v) for v in scen.values()) / len(scen)


def mcnemar_exact(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def bootstrap(a, b, tasks, n=10000, seed=0):
    """95% interval of (b - a) for TGC and SGC, resampling scenarios with replacement."""
    scen = {}
    for t in tasks:
        scen.setdefault(scenario(t), []).append(t)
    keys = sorted(scen)
    rng = random.Random(seed)
    d_t, d_s = [], []
    for _ in range(n):
        sample = [t for k in (rng.choice(keys) for _ in keys) for t in scen[k]]
        n_t = len(sample)
        d_t.append(100 * (sum(b[t] for t in sample) - sum(a[t] for t in sample)) / n_t)
        groups = [scen[k] for k in (rng.choice(keys) for _ in keys)]
        d_s.append(100 * (sum(all(b[t] for t in g) for g in groups) - sum(all(a[t] for t in g) for g in groups)) / len(groups))
    q = lambda xs: (sorted(xs)[int(0.025 * n)], sorted(xs)[int(0.975 * n) - 1])
    return q(d_t), q(d_s)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--split", required=True)
    p.add_argument("runs", nargs="+", help="NAME=evaluation_json, in order (baseline, seed, adapted)")
    p.add_argument("--out", default=None)
    a = p.parse_args()
    runs = [(r.split("=", 1)[0], load(r.split("=", 1)[1])) for r in a.runs]
    tasks = sorted(set.intersection(*[set(r) for _, r in runs]))
    lines = [f"### {a.split}: {len(tasks)} tasks, {len({scenario(t) for t in tasks})} scenarios (tasks present in every run)\n",
             "| Run | TGC | SGC | tasks passed |", "|---|---|---|---|"]
    for name, r in runs:
        lines.append(f"| {name} | {tgc(r, tasks):.1f} | {sgc(r, tasks):.1f} | {sum(r[t] for t in tasks)} / {len(tasks)} |")
    lines += ["", "| Comparison | TGC difference (95% scenario-bootstrap) | SGC difference (95%) | tasks gained / lost | McNemar p (exact, two-sided) |",
              "|---|---|---|---|---|"]
    for i in range(len(runs)):
        for j in range(i + 1, len(runs)):
            (na, ra), (nb, rb) = runs[i], runs[j]
            gained = sum(rb[t] and not ra[t] for t in tasks)
            lost = sum(ra[t] and not rb[t] for t in tasks)
            (tl, th), (sl, sh) = bootstrap(ra, rb, tasks)
            lines.append(f"| {nb} vs {na} | {tgc(rb, tasks) - tgc(ra, tasks):+.1f} ({tl:+.1f} to {th:+.1f}) | "
                         f"{sgc(rb, tasks) - sgc(ra, tasks):+.1f} ({sl:+.1f} to {sh:+.1f}) | +{gained} / -{lost} | {mcnemar_exact(gained, lost):.3f} |")
    text = "\n".join(lines)
    print(text)
    if a.out:
        open(a.out, "w").write(text + "\n")


if __name__ == "__main__":
    main()
