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
| 9 | Pilot: 50 train / 50 val, test untouched | **submitted** | Job 29162559, results pending |
| 10 | Scale up, seeds, test split, FiNER | to do | |
| 11 | Qwen3-32B, Llama-3.3-70B | to do | Needs HF access for Llama |
| 12 | Transfer experiments, retrieval | to do | |

### Smoke test result (plumbing check, accuracies are meaningless at 6 examples)

| Condition | Val acc | Curator failures | Format failures |
|---|---|---|---|
| E1 base | 67% | n/a | 0 |
| E2 append | 67% | n/a | 0 |
| E3 ACE | 83% | 0 | 0 |
| E4 rewrite | 67% | 0 | 0 |

All four conditions ran end to end with no failed LLM calls. Playbooks grew as expected.
Per-step cost was about 11 s (ACE) and 17 s (rewrite) with the server to itself.

---

## 2. What the four conditions are

The loop (generate, reflect, curate, regenerate) is identical. Only the curator changes.

| | Condition | What happens to the playbook |
|---|---|---|
| E1 | Base | Empty playbook (section headers only), no adaptation |
| E2 | Append | Every reflection's `key_insight` is appended as-is. No LLM curator, no filtering |
| E3 | Full ACE | Upstream curator emits `ADD` delta operations |
| E4 | Rewrite | The curator LLM re-outputs the whole playbook every step |

E4 uses the same reflector, bullet format and token budget as E3. A rewrite that is truncated or drops
sections is rejected and counted as a curator failure.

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
| `sbatch jobs/formula.job` | Pilot: 50 train / 50 val, test split untouched |
| `sbatch --export=ALL,N_TRAIN=500,N_VAL=300,SEED=1,RUN_TEST=1 --time=12:00:00 jobs/formula.job` | Full-size run, evaluates on the test split once |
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

1. Read the pilot results, check for pipeline problems.
2. Scale Formula to 500 train / 300 val with 3 seeds and `RUN_TEST=1`. Then FiNER (`--task finer`, already supported).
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
| `run_ace.py` | `train` and `eval` commands |
| `summarize.py` | Builds the comparison table |
| `jobs/env.sh` | Paths, pinned settings, vLLM start/stop helpers |
| `jobs/smoke.job`, `jobs/formula.job`, `jobs/serve.job` | The Slurm jobs |
| `reports/` | Small outputs kept in home (summaries, playbooks, tables) |

Big outputs (per-call LLM logs) go to `/scratch-shared/$USER/ace/results/`, which is deleted after 14 days.
