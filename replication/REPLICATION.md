# ACE replication on Snellius

**Goal (from the TA):** check whether small open models reproduce ACE's gains, and whether the
incremental playbook updates are what produces them. Later: study whether experience transfers
between models and domains.

**Approach:** a thin layer on top of the **unmodified** upstream ACE code (commit in
[`../ACE_COMMIT.txt`](../ACE_COMMIT.txt)). Upstream calls hosted APIs. We serve open models with vLLM on
one Snellius GPU and point the upstream Generator / Reflector / Curator at that server.

---

## 1. Progress so far

| # | Step | Status | Details |
|---|---|---|---|
| 1 | Clone ACE, pin commit | done | `ACE_COMMIT.txt` |
| 2 | Download Qwen3-8B at a pinned revision | done | `QWEN8B_SHA.txt`, 16 GB in `/scratch-shared/$USER/ace/models/qwen3-8b` |
| 3 | Read how upstream implements ACE | done | Findings in section 5 |
| 4 | Run Qwen3-8B with vLLM on Snellius | done | SURF container `vllm-0.19.0.sif`, bf16, `jobs/env.sh` |
| 5 | Connect ACE to the local server without editing upstream | done | `local_llm.py` |
| 6 | Build the four conditions E1-E4 | done | `curators.py`, `run_ace.py` |
| 7 | Dry-run everything against a fake server | done | Found and fixed 3 bugs before using GPU time |
| 8 | Experiment 0, smoke test (6 train / 6 val per method) | **passed** | Job 29160129 on H100, see below |
| 9 | Pilot: 50 train / 50 val, test untouched | **done** | Job 29162559, results below. All runs finished in ~40 min; the job then hung (fixed) |
| 10 | E4 fix: 16k curator output budget, rerun the pilot | **done** | Job 29187334. 49 of 50 rewrites accepted (was 15 of 50) |
| 11 | Full Formula run: 200 train / 300 val / 200 test, seeds 0-2 | **done** | 5 complete runs (H100 seeds 0-2, A100 seeds 0-1; A100 seed 2 timed out). Results below |
| 12 | FiNER, Qwen3-8B: 100 train / 200 val / 441 test, seeds 0-2, H100 | **done** | Jobs 29456919-21. Seed 0 E4 crashed (bug fixed); rerun done, E4 is below base on FiNER. Results below |
| 13 | Qwen3-32B, Llama-3.3-70B | to do | Needs HF access for Llama |
| 14 | Transfer experiments, retrieval | to do | |
| 15 | AppWorld, Qwen3-8B (ReAct baseline, ACE offline with and without GT, online) | **inspection only** | `ace-appworld` submodule pinned at `9f3e921`; code and configs read, nothing installed, no data, no jobs. Findings and open points: [SUMMARY.md](SUMMARY.md) section 11 |
| 16 | AppWorld: install, pipeline, smoke test | **built and tested on a stub; smoke job submitted** | AppWorld installed in `.venv-appworld`, data downloaded, evaluator verified. Runner, configs, logging in `replication/appworld/`. Smoke job 29799741 (H100) was cancelled while pending and resubmitted as **29799931 on A100** (earlier estimated start; H100 queue about 17 h later). No real-model result yet. Every change vs upstream: [DESIGN_CHOICES.md](DESIGN_CHOICES.md) section 9 |

### Smoke test result (plumbing check, accuracies are meaningless at 6 examples)

| Condition | Val acc | Curator failures | Format failures |
|---|---|---|---|
| E1 base | 67% | n/a | 0 |
| E2 append | 67% | n/a | 0 |
| E3 ACE | 83% | 0 | 0 |
| E4 rewrite | 67% | 0 | 0 |

All four conditions ran end to end with no failed LLM calls. Playbooks grew as expected.
Per-step cost was about 11 s (ACE) and 17 s (rewrite) with the server to itself.

### Pilot result (Qwen3-8B, Formula, 50 train / 50 val, seed 0)

Row E4 below is the original run with the 4096-token curator budget; the fixed rerun follows after the notes.

| Condition | Val acc (best step) | Playbook tokens | Adapt tokens | Curator failures | Failed calls |
|---|---|---|---|---|---|
| E1 base | 62% | 0 | 0 | n/a | 0 |
| E2 append | 64% (40) | 2311 | 0.41M | 0 | 0 |
| E3 ACE | 62% (30) | 1791 | 0.56M | 0 | 0 |
| E4 rewrite | 64% (30) | 3798 | 1.08M | 35 of 50 | 0 |

How to read it:
- **No condition clearly beats the base.** With 50 validation questions, 1 question is 2 points, so a
  2-point gap is noise. Val accuracy is also the best checkpoint on the same questions, so it is optimistic.
- **Pipeline is healthy:** no failed calls, no format failures, ACE curator never failed.
- **E4 was mostly not rewriting.** 35 of 50 rewrites were rejected (`rewrite_no_playbook_tags`, the output is
  cut off at 4096 tokens once the playbook is long), so the playbook was frozen from about step 17.
  The pilot E4 is therefore not a clean test of "no incremental updates". Fixed, see the rerun below.
- Training accuracy rose within the run for ACE (54% before, 68% after the update on the same question),
  but that is the model seeing the answer through the reflection, so it is not evidence of learning.
- Many errors are scale and unit mistakes (for example 0.25 instead of 25.0, millions vs units).

### E4 rerun with a 16k curator output budget (job 29187334, same data and seed)

| | Pilot E4 (4k budget) | Rerun E4 (16k budget) |
|---|---|---|
| Rewrites accepted | 15 / 50 | 49 / 50 |
| Playbook at step 50 (tokens / bullets) | 3,798 / 85, frozen from step 17 | 10,636 / 217 |
| Val acc at steps 10 / 20 / 30 / 40 / 50 | 62 / 62 / 64 / 60 / 62 | 66 / 58 / 60 / 62 / 64 |
| Adaptation tokens | 1.08M | 1.43M |

E4 is now a valid rewrite condition. The model ignores the 8000-token budget in the prompt, so rewriting
did not keep the playbook small (10.6k tokens, 3.5x ACE's). Accuracy is still within noise of the base (62%).
Full details: [SUMMARY.md](SUMMARY.md) section 5.5.

### Full Formula run result (test split, 200 questions, mean of 5 runs)

| Condition | Test acc (%) | SD | Gain vs E1 |
|---|---|---|---|
| E1 base | 61.5 | 0.9 | - |
| E2 append | 73.0 | 2.1 | +11.5 |
| E3 ACE | 76.0 | 1.9 | +14.5 |
| E4 rewrite | 70.4 | 1.1 | +8.9 |

- All three adaptation methods beat the base in every run. ACE (E3) is best on average and beat E4 in 5 of 5 runs and E2 in 4 of 5.
- 0 format failures and 0 failed calls everywhere. E4's curator rejected its rewrite on 28% to 83% of steps (so E4 is a weakened baseline).
- Caveats: test formulas all also appear in training (in-distribution test); the same seed on H100 vs A100 differs by up to 5 points.
- Details and per-run numbers: [SUMMARY.md](SUMMARY.md) 5.6 and `reports/formula_n200_aggregate.md`.

### Where the results are

| What | File |
|---|---|
| Every assumption and design choice, with the original setting | [DESIGN_CHOICES.md](DESIGN_CHOICES.md) |
| Interpreted results, caveats, all numbers | [SUMMARY.md](SUMMARY.md) section 5 |
| Full-run Formula aggregate (mean, sd, per run) | `reports/formula_n200_aggregate.md` |
| One table per run (val, test, playbook size, tokens, failures) | `reports/<run>/table.md` |
| Raw per-condition numbers (val curve, token usage per role) | `reports/<run>/<ace\|append\|rewrite>/summary.json`, `reports/<run>/{base,*_test}/summary.json` |
| Learned playbooks | `reports/<run>/<method>/best_playbook.txt`, `final_playbook.txt` |
| Wrong answers per condition | `reports/<run>/*_test/errors.json` |
| Per-call prompts and responses (big, deleted after 14 days) | `/scratch-shared/scur0941/ace/results/<run>/` |

Runs: `formula_qwen3-8b_n50_s0` (pilot), `..._n50_s0_e4fix`, `formula_qwen3-8b_n200_s{0,1,2}` (H100) and `..._s{0,1}_a100`.

### FiNER result (test split, 441 questions, label-level accuracy, 3 seeds)

| Condition | Test acc (%) | Gain vs E1 |
|---|---|---|
| E1 base | 50.8 | - |
| E2 append | 54.2 | +3.5 |
| E3 ACE | 58.2 | +7.4 |
| E4 rewrite | 48.7 (seed 0 from the fixed-curator rerun) | -2.1 |

E3 beat the base in 3 of 3 seeds and append in 2 of 3. E4 is about at base level and mostly failed to rewrite (75 to 80% of steps rejected).
Seed 0 E4 crashed on a context overflow in my rewrite curator; the bug is fixed and the rerun scored 42.6 (below base 50.5), with 94 of 100 rewrites rejected. Details: [SUMMARY.md](SUMMARY.md) 5.7.
Aggregate: `reports/finer_n100_aggregate.md`.

---

## 2. What the four conditions are

The loop (generate, reflect, curate, regenerate) is identical. Only the curator changes.

| | Condition | What happens to the playbook |
|---|---|---|
| E1 | Base | Empty playbook (section headers only), no adaptation |
| E2 | Append | Every reflection's `key_insight` is appended as-is. No LLM curator, no filtering |
| E3 | Full ACE | Upstream curator emits `ADD` delta operations |
| E4 | Rewrite | The curator LLM re-outputs the whole playbook every step |

E4 uses the same reflector and bullet format as E3. A rewrite that is truncated or drops sections is rejected
and counted as a curator failure. E4's curator has a 16384-token output budget (other roles 4096). In the full
run E4 additionally has an enforced 8000-token playbook cap (`--enforce_budget`): an over-budget rewrite gets one
compression retry and is rejected if still too long. E2 and E3 are not capped, as in upstream.

---

## 3. Fixed settings

| Setting | Value |
|---|---|
| Model | Qwen3-8B (revision in `QWEN8B_SHA.txt`), same model for Generator, Reflector and Curator |
| Precision / context | bf16, 32768 tokens |
| Output budget | `max_tokens` 4096 |
| Sampling | temperature 0 (hard-coded upstream), seed from `--seed` |
| Thinking mode | off |
| vLLM | `--generation-config vllm`, listens on `127.0.0.1` only |
| Playbook budget told to curator | 8000 tokens |
| GPU | one H100 (`gpu_h100`) |

---

## 4. How to run

### One-time setup (login node, compute nodes have no internet)

```bash
cd ~/ir2-ACE && uv sync
mkdir -p ~/.cache/ace-tiktoken
TIKTOKEN_CACHE_DIR=~/.cache/ace-tiktoken .venv/bin/python -c "import tiktoken; tiktoken.get_encoding('cl100k_base')"
```

### Jobs (run from `replication/`)

| Command | What it does |
|---|---|
| `sbatch jobs/smoke.job` | Experiment 0, about 8 minutes |
| `sbatch jobs/compare.job` | Pilot: 50 train / 50 val, test split untouched, about 40 minutes |
| `sbatch --export=ALL,N_TRAIN=200,N_VAL=300,EVAL_STEPS=50,SEED=0,RUN_TEST=1,ENFORCE_BUDGET=1 --time=08:00:00 jobs/compare.job` | Full run for one seed (we submit seeds 0, 1, 2 as three jobs), evaluates on the test split once |
| `sbatch --export=ALL,METHODS=rewrite,RUN_BASE=0,TAG=_e4fix jobs/compare.job` | Rerun a single condition into its own folder (`TAG`) |
| `sbatch --time=12:00:00 --export=ALL,TASK=formula,RUN_TEST=1 jobs/api.job` | GPT-OSS-120B through the UvA API on a CPU node: full Formula (500/300/200), 1 epoch, base + ACE with ground truth. FiNER: `TASK=finer --time=48:00:00`. Add `RUN_NOGT=1` for ACE without ground truth. Key from `~/.config/ace/uva.env`; do not source it. Estimates and risks: DESIGN_CHOICES.md 11.2 |
| `sbatch jobs/llama_bench.job` | Llama-3.3-70B benchmark on 2 H100 (vLLM memory profile, speed, 12-step FiNER ACE), max 1.5 h. Ran as 29805805 (results: DESIGN_CHOICES.md 11.6) |
| `sbatch --export=ALL,TASK=finer,RUN_NAME=<run>,WHAT=base\|ace\|both jobs/api_eval.job` | Test evaluation of an existing GPT-OSS run on a CPU node (empty playbook and/or best-on-val checkpoint from `best_checkpoint.py`). `WHAT=valstep,STEP=500,WORKERS=8` re-validates one checkpoint on the whole val split |
| `sbatch --time=08:00:00 --export=ALL,SEED=0 appworld/jobs/full_seed.job` and `sbatch --time=04:00:00 appworld/jobs/baseline.job` | Resume the AppWorld runs after the evaluation-wrapper fix; finished stages are skipped, adaptation is not repeated |
| Llama FiNER 64K | full command in DESIGN_CHOICES.md 11.7 (`compare.job` with `SERVE_ARGS`, `RUN_ARGS`, `TRAIN_ARGS` set as environment variables) |
| `sbatch appworld/jobs/uva_smoke.job`, then `uva_baseline.job` and `sbatch --export=ALL,SEED=0 appworld/jobs/uva_full_seed.job` | AppWorld with GPT-OSS-120B through the UvA API on CPU nodes (smoke first; the two full jobs only after its numbers are read). Settings and estimates: DESIGN_CHOICES.md section 13 |
| `sbatch jobs/serve.job` | Hosts Qwen3-8B for 1 hour so you can test it by hand with curl |

`RUN_TEST=1` evaluates E1 and each condition's best-on-val playbook on the test split exactly once.
Seeds change the data subset and ordering, so repeat with `SEED=0,1,2` for variance.

### Testing the server with curl

The server only listens on the compute node. Reach it through `srun`:

```bash
srun --jobid=<jobid> --overlap curl -s localhost:<port>/v1/models
```

The job log prints the exact port and the `scancel` command.

---

## 5. Things we learned about the upstream code

- The curator only implements `ADD`. `UPDATE`, `MERGE` and `DELETE` are TODOs in `playbook_utils.py`.
  So "incremental updates" means append-only deltas plus helpful/harmful counters.
- Offline mode picks the best playbook on the validation set and only then tests, so the test split is not
  used for selection. We still keep it untouched until the final run.
- Temperature is hard-coded to 0 in `llm.py`. Qwen recommends 0.7 for non-thinking mode.
  We kept 0 for reproducibility. It can be changed in `local_llm.py`.
- `utils.py` loads a tiktoken encoding at import time, which needs internet on first use. Hence the cache step.

---

## 6. Reading the results

Each run writes `reports/<run>/table.md` with accuracy, format-failure rate, playbook size, adaptation
token cost, curator failures and failed calls.

To separate "the pipeline broke" from "the experience did not help", check failed calls, curator failures
and format failures first. Compare accuracies only if those are small.

Val accuracy of E2-E4 is the best checkpoint on that same val set, so it is optimistic.
Use the test column for the fair comparison.

---

## 7. Next steps

1. Decide what to do with E4 (see [SUMMARY.md](SUMMARY.md) section 9).
2. FiNER (`--task finer`, already supported), or move to the transfer questions, which need a held-out formula split.
3. Qwen3-32B and Llama-3.3-70B: set `MODEL_DIR` and `MODEL_NAME`, request more GPUs, and pass
   `--tensor-parallel-size` via the extra arguments of `serve_vllm`. Record any quantization.
   Request Hugging Face access to `meta-llama/Llama-3.3-70B-Instruct` early.
4. Transfer: `run_ace eval --playbook <source playbook>` already runs a frozen playbook with any served model.
   Retrieval (BM25 or dense) would filter the playbook before it is passed to `eval`.

---

## 8. Files

| File | Purpose |
|---|---|
| `local_llm.py` | Swaps upstream's API clients for the local vLLM server |
| `curators.py` | `AppendCurator` (E2) and `RewriteCurator` (E4) |
| `run_ace.py` | `train` and `eval` commands (thin wiring around upstream) |
| `summarize.py` | Per-run summaries and the comparison table |
| `jobs/env.sh` | Paths, pinned settings, vLLM start/stop helpers |
| `jobs/smoke.job`, `jobs/compare.job`, `jobs/serve.job` | The Slurm jobs |
| `reports/` | Small outputs kept in home (summaries, playbooks, tables) |

Big outputs (per-call LLM logs) go to `/scratch-shared/$USER/ace/results/`, which is deleted after 14 days.

## AppWorld (added 2026-11-28)

How to run (all inside `.venv-appworld`, from the repository root; the model server must be up, see `appworld/jobs/smoke.job`):

    python -m replication.appworld.run_appworld --config react_baseline --name <exp> --dataset dev --stride 19
    python -m replication.appworld.run_appworld --config ace_adapt_gt   --name <exp>            # train split, ground-truth feedback
    python -m replication.appworld.run_appworld --config ace_adapt_nogt --name <exp>
    python -m replication.appworld.run_appworld --config ace_eval --name <exp> --dataset test_normal --playbook <frozen playbook> --num-processes 8
    python -m replication.appworld.report <outputs>/<exp>/run                                    # summary from the event log
    sbatch appworld/jobs/smoke.job                                                              # from replication/

| File (`replication/appworld/`) | Purpose |
|---|---|
| `runtime.py` | Import workaround, context guard, per-call event logging |
| `agents.py` | Logged subclasses of the upstream agents (snapshots, rejected updates, attempt archive) |
| `run_appworld.py` | Runner replacing the broken upstream `appworld run` |
| `configs/*.jsonnet` | `react_baseline`, `ace_adapt_gt`, `ace_adapt_nogt`, `ace_eval` (Qwen3-8B, temperature 0, thinking off, cache off) |
| `report.py` | TGC/SGC from events, token and context usage, failure taxonomy |
| `stub_server.py` | Scripted fake model, only for testing the plumbing on a CPU node |
| `jobs/smoke.job` | H100 smoke test: 3 train and 3 dev tasks across baseline, GT adaptation, no-GT adaptation, frozen-playbook evaluation |

Status: environment installed and verified (ground-truth solutions pass, wrong answers fail); pipeline tested end to end on a stub
including rejected curator updates, parallel evaluation and the new trim logging; clock bug fixed (AppWorld freezes `time.time()`).
Pending: the real-model smoke test (job 29799931, A100; the first submission 29799741 on H100 was cancelled while pending to start sooner). Splits: train 90 tasks / 30 scenarios, dev 57 / 19, test_normal 168 / 56,
test_challenge 417 / 139. Paper reference (DeepSeek-V3.1): ReAct 63.7 TGC on test-normal, ReAct+ACE with GT 76.2.
Open decision: adaptation epochs (paper text says up to 5, shipped configs use 1), see [DESIGN_CHOICES.md](DESIGN_CHOICES.md) 9.5 X2.
