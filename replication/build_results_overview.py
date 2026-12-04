"""Build ~/ir2-ACE/replication_results/: a by-dataset, by-model overview COPIED from replication/reports and replication/appworld/reports.

  python -m replication.build_results_overview            (from the repository root)

Nothing is moved or edited in the sources. The output folder is deleted and rebuilt on every run, so do not hand-edit it: change this
script or the sources and run it again (for example when the Llama or GPT-OSS AppWorld jobs have finished).
Copied: summaries, tables, configs, playbooks, checkpoints, AppWorld reports and AppWorld's official TGC/SGC files.
Not copied: per-call logs and anything over 2 MB; LOGS.md lists where those are (scratch folder, backup archive, checksum).
Headline numbers are read from the summary.json / official_*.json files, not typed in.
"""
import json
import os
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
REPORTS = REPO / "replication" / "reports"
AW_REPORTS = REPO / "replication" / "appworld" / "reports"
OUT = REPO / "replication_results"
SCRATCH = Path(os.environ.get("ACE_SCRATCH", f"/scratch-shared/{os.environ.get('USER', 'user')}/ace"))
BACKUPS = Path.home() / "ace_backups"

SKIP_DIRS = {"events", "detailed_llm_logs", "attempts", "__pycache__"}
SKIP_SUFFIXES = (".log", ".log.gz")
SKIP_NAMES = {"api_usage.jsonl"}
MAX_BYTES = 2_000_000

# (dataset, model, destination name, source folder under REPORTS, scratch results name or None)
FORMULA_QWEN = [("seed0", "formula_qwen3-8b_n200_s0"), ("seed1", "formula_qwen3-8b_n200_s1"), ("seed2", "formula_qwen3-8b_n200_s2"),
                ("seed0_a100_rerun", "formula_qwen3-8b_n200_s0_a100"), ("seed1_a100_rerun", "formula_qwen3-8b_n200_s1_a100"),
                ("seed2_a100_rerun_INCOMPLETE", "formula_qwen3-8b_n200_s2_a100_INCOMPLETE"),
                ("pilot_n50_seed0", "formula_qwen3-8b_n50_s0"), ("pilot_n50_seed0_e4_rerun", "formula_qwen3-8b_n50_s0_e4fix")]
FINER_QWEN = [("seed0", "finer_qwen3-8b_n100_s0"), ("seed0_e4_rerun", "finer_qwen3-8b_n100_s0_e4fix"),
              ("seed1", "finer_qwen3-8b_n100_s1"), ("seed2", "finer_qwen3-8b_n100_s2")]
RUNS = (
    [("formula", "qwen3-8b", d, s) for d, s in FORMULA_QWEN]
    + [("finer", "qwen3-8b", d, s) for d, s in FINER_QWEN]
    + [("formula", "gpt-oss-120b", "seed0_full_500_train", "formula_gpt-oss-120b_n500_s0"),
       ("formula", "gpt-oss-120b", "compat_check_5_train", "formula_gpt-oss-120b_n5_s0_check"),
       ("finer", "gpt-oss-120b", "seed0_stopped_at_step_526", "finer_gpt-oss-120b_n1000_s0"),
       ("finer", "gpt-oss-120b", "compat_check_5_train", "finer_gpt-oss-120b_n5_s0_check"),
       ("finer", "llama-3.3-70b", "seed0_64k_300_train", "finer_llama-3.3-70b_n300_s0")]
)
APPWORLD = [  # (model, destination, folder in appworld/reports, scratch root holding the official TGC/SGC files)
    ("qwen3-8b", "baseline_react", "baseline", "appworld_baseline"),
    ("qwen3-8b", "ace_with_gt_seed0", "full_s0", "appworld_full_s0"),
    ("qwen3-8b", "smoke_test_a100", "smoke_29799931", None),
    ("qwen3-8b", "ace_p90_adapted_eval", "p90_eval", "appworld_p90_eval"),
    ("gpt-oss-120b", "smoke_test_cpu", "uva_smoke_29895232", None),
    ("gpt-oss-120b", "baseline_react", "uva_baseline", "appworld_uva_baseline"),
    ("gpt-oss-120b", "ace_with_gt_seed0", "uva_full_s0", "appworld_uva_full_s0"),
]
PAPER = {  # numbers read from the paper's tables (column identification inferred, see DESIGN_CHOICES.md 12.4)
    ("finer", "gpt-oss-120b"): "base 66.6, ACE offline with GT 73.8",
    ("formula", "gpt-oss-120b"): "base 71.5, ACE offline with GT 88.5",
    ("finer", "llama-3.3-70b"): "base 62.5, ACE offline with GT 64.9",
}
NOTES = {
    ("formula", "qwen3-8b"): "Qwen3-8B on vLLM, 32K window, 200 train / 300 val / 200 test, playbook budget 8000 (enforced for E4 only), 3 rounds. E4 = our rewrite condition (mostly rejected rewrites, see DESIGN_CHOICES.md 10.7). The `_a100` folders are a second hardware run; the seed-2 A100 rewrite run has no summary.",
    ("finer", "qwen3-8b"): "Qwen3-8B on vLLM, 32K window, 100 train / 200 val (seeded subset) / 441 test, budget 8000 (not enforced). Seed 0 E4 was rerun after a context-overflow fix, so it comes from different code than seeds 1 and 2.",
    ("formula", "gpt-oss-120b"): "UvA API, reasoning effort medium, 8192 output tokens, 500 train in file order / 300 val / 200 test, 5 rounds, budget 80000 (prompt hint only). The baseline is about 7 points below the paper's; cause unknown.",
    ("finer", "llama-3.3-70b"): "Llama-3.3-70B-Instruct on 2 x H100, BF16, tensor parallel 2, 64K window (the 128K window does not start on 2 H100), 300 train in file order / 500 val / 441 test, 5 rounds, playbook checkpoint every 10 steps, budget 80000 (hint only), temperature 0, max_tokens 4096. The ACE playbook (step 300, about 50k tokens, 795 bullets) is the last checkpoint, so the playbook was still growing; the authors' budget is 1000 steps.",
    ("finer", "gpt-oss-120b"): "UvA API, same settings. Training was stopped by us at step 526 of 1000 after a 17 h API error storm; checkpoints 100 to 500 are in `ace_run_files/intermediate_playbooks/`. The best checkpoint by full 500-example validation is step 300 (the step-500 original validation scored only 458 of 500 and was re-run in `val_step500/`). Test: `base_test/` and `ace_test/`.",
}


def copy_tree(src, dst, skipped):
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        rel = Path(root).relative_to(src)
        for name in files:
            p = Path(root) / name
            if name.endswith(SKIP_SUFFIXES) or name in SKIP_NAMES or p.stat().st_size > MAX_BYTES:
                skipped.append((str(p), p.stat().st_size))
                continue
            target = dst / rel / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, target)


def load(path):
    try:
        return json.loads(Path(path).read_text())
    except Exception:
        return None


def pct(x):
    return "-" if x is None else f"{100 * x:.1f}"


def test_acc(run_dir, name):
    s = load(Path(run_dir) / name / "summary.json")
    return None if not s else s["results"]["accuracy"]


def headline(run_dir):
    return [pct(test_acc(run_dir, n)) for n in ("base_test", "append_test", "ace_test", "rewrite_test")]


def playbook_label(experiment):
    """Which playbook an AppWorld experiment used, from its name (so baseline, seed and adapted results stay separate)."""
    e = experiment
    if "_base_" in e:
        return "none (ReAct baseline)"
    if e.endswith(("_dev_seed",)):
        return "seed playbook (8 bullets)"
    if e in ("aw_gt_s0_test_normal", "aw_gt_s0_test_challenge"):
        return "seed playbook (8 bullets), the dev-selected one"
    if e.startswith("aw_uva_gt_s0_test"):
        return "adapted, after 90 tasks (dev-selected p90)"
    if "_p90_test" in e:
        return "adapted, after 90 tasks (p90)"
    for tag, label in (("_dev_p30", "adapted, after 30 tasks"), ("_dev_p60", "adapted, after 60 tasks"), ("_dev_p90", "adapted, after 90 tasks")):
        if e.endswith(tag):
            return label
    return "-"


def aw_official(src, scratch_root):
    """AppWorld's own TGC/SGC from official_*.json (copied into the report folder or read from scratch)."""
    found = {}
    if scratch_root:
        for f in (SCRATCH / scratch_root / "experiments" / "outputs").glob("*/run/official_*.json"):
            d = load(f)
            if d:
                found[f"{d['experiment']} on {d['dataset']}"] = (d["tgc"], d["sgc"], d["tasks"], f)
    return found


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    skipped, rows, model_sections = [], [], {}

    for dataset, model, dest, src_name in RUNS:
        src = REPORTS / src_name
        if not src.exists():
            continue
        copy_tree(src, OUT / dataset / model / dest, skipped)
        table = (src / "table.md")
        sec = model_sections.setdefault((dataset, model), [])
        sec.append((dest, src_name, table.read_text() if table.exists() else "(no table.md in this run)"))
        if "compat_check" not in dest and "pilot" not in dest:
            b, a2, a3, a4 = headline(src)
            rows.append((dataset, model, dest, b, a2, a3, a4))
    for aggregate in ("formula_n200_aggregate.md", "finer_n100_aggregate.md"):
        if (REPORTS / aggregate).exists():
            shutil.copy2(REPORTS / aggregate, OUT / aggregate.split("_")[0] / "qwen3-8b" / aggregate)

    # per (dataset, model) README
    for (dataset, model), items in model_sections.items():
        text = [f"# {dataset} / {model}\n", NOTES.get((dataset, model), ""), ""]
        if (dataset, model) in PAPER:
            text.append(f"Paper reference (same model, DeepSeek-V3.1 is not comparable): {PAPER[(dataset, model)]}.\n")
        text.append("Copied from `replication/reports/<source>`. Each folder has `table.md`, `summary.json` per condition, playbooks and (where kept) checkpoints.\n")
        for dest, src_name, table in items:
            text += [f"## {dest}", f"source: `replication/reports/{src_name}`\n", table.strip(), ""]
        write(OUT / dataset / model / "README.md", "\n".join(text))

    # AppWorld
    aw_rows = []
    for model, dest, folder, scratch_root in APPWORLD:
        src = AW_REPORTS / folder
        if not src.exists():
            continue
        copy_tree(src, OUT / "appworld" / model / dest, skipped)
        official = aw_official(src, scratch_root)
        for key, (tgc, sgc, n, f) in sorted(official.items()):
            target = OUT / "appworld" / model / dest / f.name.replace("official_", f"official_{f.parent.parent.name}_")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, target)
            aw_rows.append((model, dest, key, f"TGC {tgc} / SGC {sgc}", f"{n} tasks"))
        if not official:
            aw_rows.append((model, dest, "pipeline check" if "smoke" in dest else "-", "see its report.md / api_stats.txt" if "smoke" in dest else "-", "3 + 3 tasks" if "smoke" in dest else "-"))

    # infrastructure
    for src_name, dest in (("llama_bench_29805805", "llama_benchmark_2xH100"), ("smoke_29160129", "qwen_smoke_test_formula")):
        if (REPORTS / src_name).exists():
            copy_tree(REPORTS / src_name, OUT / "infrastructure" / dest, skipped)
    if (REPORTS / "api_probe.json").exists():
        shutil.copy2(REPORTS / "api_probe.json", OUT / "infrastructure" / "uva_api_probe.json")

    # placeholders for runs that are not finished
    # main README
    lines = ["# Replication results overview\n",
             "Generated by `python -m replication.build_results_overview`; copies only, the originals are untouched in `replication/reports/` and "
             "`replication/appworld/reports/`. Do not hand-edit; re-run the script when jobs finish. Explanations: `replication/SUMMARY.md` (results), "
             "`replication/DESIGN_CHOICES.md` (every setting, deviation and measurement), `replication/REPLICATION.md` (commands). Raw logs: `LOGS.md`.\n",
             "## Formula and FiNER: test accuracy (%)\n",
             "FiNER accuracy is per entity (4 entities per example); Formula is exact numeric match. Test set: FiNER 441 examples, Formula 200. "
             "E1 base = empty playbook, E2 append, E3 ACE with ground truth, E4 rewrite (our own condition). Qwen validation sets differ from GPT-OSS ones "
             "(DESIGN_CHOICES.md 12.2).\n",
             "| Dataset | Model | Run | E1 base | E2 append | E3 ACE | E4 rewrite | Status |", "|---|---|---|---|---|---|---|---|"]
    status = {"seed0_stopped_at_step_526": "ACE stopped at step 526 (test is the step-300 checkpoint)", "seed2_a100_rerun_INCOMPLETE": "incomplete"}
    for dataset, model, dest, b, a2, a3, a4 in rows:
        lines.append(f"| {dataset} | {model} | {dest} | {b} | {a2} | {a3} | {a4} | {status.get(dest, 'done')} |")
    lines += ["", "Paper references (other base models, different serving; our numbers are not expected to match exactly): "
              + "; ".join(f"{d}/{m}: {t}" for (d, m), t in PAPER.items()) + ".\n", "## AppWorld (TGC / SGC, percent)\n",
              "| Model | Run | Evaluation | Playbook used | Result | Size |", "|---|---|---|---|---|---|"]
    for model, dest, key, res, size in aw_rows:
        lines.append(f"| {model} | {dest} | {key} | {playbook_label(key.split(' ')[0])} | {res} | {size} |")
    lines.append("\nNotes: (1) Qwen3-8B ACE: dev selection picked the **initial seed playbook** (dev TGC 35.1 vs 24.6, 24.6, 29.8 for the adapted checkpoints), so its test rows measure the seed playbook with the ACE prompt, not an adapted playbook. "
                 "(2) GPT-OSS baseline test-normal: the original 26.8 / 8.9 had 21 of 168 tasks not properly run (restart changed the process count, DESIGN_CHOICES.md 13.8); after rerunning exactly those 21 the **corrected score is 29.2 / 10.7** (`aw_uva_base_test_normal_corrected`, 0 unscored). "
                 "Paper (DeepSeek-V3.1, not comparable): ReAct 63.7 / ReAct+ACE 76.2 TGC on test-normal.")
    lines += ["", "## Qwen3-8B AppWorld: baseline vs seed playbook vs adapted playbook (paired, same tasks)\n",
              "Recomputed from the per-task results by `replication/appworld/compare_runs.py`. Three separate runs per split: ReAct baseline (no playbook), "
              "the seed playbook with the ACE prompt (what dev selection picked), and the playbook adapted on 90 training tasks (p90). One seed each.\n"]
    from replication.appworld import compare_runs
    for split in ("test_normal", "test_challenge"):
        paths = [("baseline", SCRATCH / "appworld_baseline" / "experiments" / "outputs" / f"aw_base_{split}" / "evaluations" / f"{split}.json"),
                 ("seed", SCRATCH / "appworld_full_s0" / "experiments" / "outputs" / f"aw_gt_s0_{split}" / "evaluations" / f"{split}.json"),
                 ("p90", SCRATCH / "appworld_p90_eval" / "experiments" / "outputs" / f"aw_gt_s0_p90_{split}" / "evaluations" / f"{split}.json")]
        if not paths[2][1].exists():
            lines.append(f"**{split}: the adapted-playbook (p90) evaluation has not finished; no comparison yet.**\n")
            continue
        runs = [(n, compare_runs.load(p)) for n, p in paths]
        tasks = sorted(set.intersection(*[set(r) for _, r in runs]))
        lines.append(f"### {split}: {len(tasks)} tasks\n\n| Run | TGC | SGC | tasks passed |\n|---|---|---|---|")
        for n, r in runs:
            lines.append(f"| {n} | {compare_runs.tgc(r, tasks):.1f} | {compare_runs.sgc(r, tasks):.1f} | {sum(r[t] for t in tasks)} / {len(tasks)} |")
        lines.append("\n| Comparison | TGC diff (95% scenario bootstrap) | SGC diff (95%) | tasks gained / lost | McNemar p |\n|---|---|---|---|---|")
        for i in range(3):
            for j in range(i + 1, 3):
                (na, ra), (nb, rb) = runs[i], runs[j]
                g = sum(rb[t] and not ra[t] for t in tasks); l = sum(ra[t] and not rb[t] for t in tasks)
                (tl, th), (sl, sh) = compare_runs.bootstrap(ra, rb, tasks, n=4000)
                lines.append(f"| {nb} vs {na} | {compare_runs.tgc(rb, tasks) - compare_runs.tgc(ra, tasks):+.1f} ({tl:+.1f} to {th:+.1f}) | "
                             f"{compare_runs.sgc(rb, tasks) - compare_runs.sgc(ra, tasks):+.1f} ({sl:+.1f} to {sh:+.1f}) | +{g} / -{l} | {compare_runs.mcnemar_exact(g, l):.3f} |")
        lines.append("")
    lines += ["", "## Folder layout\n", "```", "replication_results/", "  formula/<model>/<run>/      table.md, summary.json per condition, playbooks",
              "  finer/<model>/<run>/        same; the GPT-OSS run also has checkpoints and the step-500 re-check", "  appworld/<model>/<run>/     reports, run configs, official TGC/SGC",
              "  infrastructure/             Llama benchmark, API probe, smoke tests", "  LOGS.md                     where the raw logs and backups are", "```", ""]
    write(OUT / "README.md", "\n".join(lines))

    # LOGS.md
    sums = {}
    for f in BACKUPS.glob("SHA256SUMS_*.txt"):
        for line in f.read_text().splitlines():
            if line.strip():
                h, name = line.split(None, 1)
                sums[Path(name.strip()).name] = h
    log = ["# Where the raw logs are\n", "Per-call logs, vLLM logs and API usage logs are large and are **not** copied here.\n",
           f"Scratch (deleted after 14 days): `{SCRATCH}/results/<run name>/` and `{SCRATCH}/appworld_*/`.\n",
           f"Backups: `{BACKUPS}/` (outside git). SHA-256 values below come from the checksum files written by the backup jobs (blank = not recorded).\n",
           "| Archive | Contains | SHA-256 |", "|---|---|---|"]
    contents = {"qwen3-8b_results_20261130.tar.gz": "Qwen3-8B Formula and FiNER results incl. per-call logs, Qwen smoke test",
                "gpt-oss_results_20261130.tar.gz": "first GPT-OSS archive, taken while files were changing: superseded",
                "gpt-oss_results_20261201.tar.gz": "GPT-OSS Formula and FiNER, Llama benchmark, UvA API checks, GPT-OSS AppWorld smoke test",
                "appworld_scratch_20261130.tar.gz": "AppWorld full seed 0 and baseline outputs (per-task logs) on scratch",
                "appworld_repo_reports_untracked_20261130.tar.gz": "AppWorld report folders from the repository including event logs"}
    for a in sorted(BACKUPS.glob("*.tar.gz")):
        log.append(f"| `{a.name}` | {contents.get(a.name, '')} | `{sums.get(a.name, '')}` |")
    log += ["", "## Scratch result folders\n", "| Run | Exists now |", "|---|---|"]
    for p in sorted((SCRATCH / "results").glob("*")):
        log.append(f"| `{p.name}` | yes |")
    log += ["", "## Files left out of the copy (per-call logs, over 2 MB, or raw usage logs)\n", f"{len(skipped)} files, {sum(s for _, s in skipped) / 1e6:.0f} MB in the repository's report folders:\n"]
    log += [f"- `{Path(p).relative_to(REPO)}` ({s / 1e6:.1f} MB)" for p, s in sorted(skipped)[:60]]
    write(OUT / "LOGS.md", "\n".join(log) + "\n")
    print(f"built {OUT}: {sum(1 for _ in OUT.rglob('*') if _.is_file())} files, {sum(f.stat().st_size for f in OUT.rglob('*') if f.is_file()) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
