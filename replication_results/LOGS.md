# Where the raw logs are

Per-call logs, vLLM logs and API usage logs are large and are **not** copied here.

Scratch (deleted after 14 days): `/scratch-shared/scur0941/ace/results/<run name>/` and `/scratch-shared/scur0941/ace/appworld_*/`.

Backups: `/home/scur0941/ace_backups/` (outside git). SHA-256 values below come from the checksum files written by the backup jobs (blank = not recorded).

| Archive | Contains | SHA-256 |
|---|---|---|
| `appworld_repo_reports_untracked_20261130.tar.gz` | AppWorld report folders from the repository including event logs | `` |
| `appworld_scratch_20261130.tar.gz` | AppWorld full seed 0 and baseline outputs (per-task logs) on scratch | `` |
| `gpt-oss_results_20261130.tar.gz` | first GPT-OSS archive, taken while files were changing: superseded | `` |
| `gpt-oss_results_20261201.tar.gz` | GPT-OSS Formula and FiNER, Llama benchmark, UvA API checks, GPT-OSS AppWorld smoke test | `7aa9347c5804b2b059a1720f59a0fe718ec091eb986959c1dc056a9cdc8b3a3a` |
| `llama_gptoss-appworld_qwen-appworld_20261202.tar.gz` |  | `051c396f698133173a929289fc74547380fe3f8fba242083516631d01e63bad7` |
| `qwen3-8b_results_20261130.tar.gz` | Qwen3-8B Formula and FiNER results incl. per-call logs, Qwen smoke test | `de36a1257b9f839f942270eed4806515a8579185603e294eea540416a822381c` |

## Scratch result folders

| Run | Exists now |
|---|---|
| `finer_gpt-oss-120b_n1000_s0` | yes |
| `finer_gpt-oss-120b_n5_s0_check` | yes |
| `finer_llama-3.3-70b_n300_s0` | yes |
| `finer_qwen3-8b_n100_s0` | yes |
| `finer_qwen3-8b_n100_s0_e4fix` | yes |
| `finer_qwen3-8b_n100_s1` | yes |
| `finer_qwen3-8b_n100_s2` | yes |
| `formula_gpt-oss-120b_n500_s0` | yes |
| `formula_gpt-oss-120b_n5_s0_check` | yes |
| `formula_qwen3-8b_n200_s0` | yes |
| `formula_qwen3-8b_n200_s0_a100` | yes |
| `formula_qwen3-8b_n200_s1` | yes |
| `formula_qwen3-8b_n200_s1_a100` | yes |
| `formula_qwen3-8b_n200_s2` | yes |
| `formula_qwen3-8b_n200_s2_a100` | yes |
| `formula_qwen3-8b_n50_s0` | yes |
| `formula_qwen3-8b_n50_s0_e4fix` | yes |
| `llama_bench_29805805` | yes |
| `smoke_29160129` | yes |
| `uva_smoke` | yes |

## Files left out of the copy (per-call logs, over 2 MB, or raw usage logs)

121 files, 61 MB in the repository's report folders:

- `replication/reports/finer_gpt-oss-120b_n1000_s0/ace.log` (13.6 MB)
- `replication/reports/finer_gpt-oss-120b_n1000_s0/ace.log.gz` (0.4 MB)
- `replication/reports/finer_gpt-oss-120b_n1000_s0/ace/api_usage.jsonl` (12.9 MB)
- `replication/reports/finer_gpt-oss-120b_n1000_s0/ace_run_files/api_usage.jsonl` (12.9 MB)
- `replication/reports/finer_gpt-oss-120b_n1000_s0/ace_test.log` (0.1 MB)
- `replication/reports/finer_gpt-oss-120b_n1000_s0/ace_test/api_usage.jsonl` (0.1 MB)
- `replication/reports/finer_gpt-oss-120b_n1000_s0/base_test.log` (0.1 MB)
- `replication/reports/finer_gpt-oss-120b_n1000_s0/base_test/api_usage.jsonl` (0.1 MB)
- `replication/reports/finer_gpt-oss-120b_n1000_s0/base_val.log` (0.1 MB)
- `replication/reports/finer_gpt-oss-120b_n1000_s0/base_val.log.gz` (0.0 MB)
- `replication/reports/finer_gpt-oss-120b_n1000_s0/base_val/api_usage.jsonl` (0.1 MB)
- `replication/reports/finer_gpt-oss-120b_n1000_s0/val_step500.log` (0.2 MB)
- `replication/reports/finer_gpt-oss-120b_n1000_s0/val_step500/api_usage.jsonl` (0.2 MB)
- `replication/reports/finer_gpt-oss-120b_n5_s0_check/ace.log` (0.0 MB)
- `replication/reports/finer_gpt-oss-120b_n5_s0_check/ace/api_usage.jsonl` (0.0 MB)
- `replication/reports/finer_gpt-oss-120b_n5_s0_check/base_val.log` (0.0 MB)
- `replication/reports/finer_gpt-oss-120b_n5_s0_check/base_val/api_usage.jsonl` (0.0 MB)
- `replication/reports/finer_llama-3.3-70b_n300_s0/ace.log` (0.7 MB)
- `replication/reports/finer_llama-3.3-70b_n300_s0/ace_test.log` (0.1 MB)
- `replication/reports/finer_llama-3.3-70b_n300_s0/base_test.log` (0.1 MB)
- `replication/reports/finer_llama-3.3-70b_n300_s0/base_val.log` (0.1 MB)
- `replication/reports/finer_llama-3.3-70b_n300_s0/vllm.log` (0.6 MB)
- `replication/reports/finer_qwen3-8b_n100_s0/ace.log` (0.3 MB)
- `replication/reports/finer_qwen3-8b_n100_s0/ace_test.log` (0.1 MB)
- `replication/reports/finer_qwen3-8b_n100_s0/append.log` (0.3 MB)
- `replication/reports/finer_qwen3-8b_n100_s0/append_test.log` (0.1 MB)
- `replication/reports/finer_qwen3-8b_n100_s0/base_test.log` (0.1 MB)
- `replication/reports/finer_qwen3-8b_n100_s0/base_val.log` (0.0 MB)
- `replication/reports/finer_qwen3-8b_n100_s0/rewrite.log` (0.2 MB)
- `replication/reports/finer_qwen3-8b_n100_s0/rewrite_test.log` (0.0 MB)
- `replication/reports/finer_qwen3-8b_n100_s0/vllm.log` (0.2 MB)
- `replication/reports/finer_qwen3-8b_n100_s0_e4fix/rewrite.log` (0.3 MB)
- `replication/reports/finer_qwen3-8b_n100_s0_e4fix/rewrite_test.log` (0.1 MB)
- `replication/reports/finer_qwen3-8b_n100_s0_e4fix/vllm.log` (0.2 MB)
- `replication/reports/finer_qwen3-8b_n100_s1/ace.log` (0.3 MB)
- `replication/reports/finer_qwen3-8b_n100_s1/ace_test.log` (0.1 MB)
- `replication/reports/finer_qwen3-8b_n100_s1/append.log` (0.3 MB)
- `replication/reports/finer_qwen3-8b_n100_s1/append_test.log` (0.1 MB)
- `replication/reports/finer_qwen3-8b_n100_s1/base_test.log` (0.1 MB)
- `replication/reports/finer_qwen3-8b_n100_s1/base_val.log` (0.0 MB)
- `replication/reports/finer_qwen3-8b_n100_s1/rewrite.log` (0.3 MB)
- `replication/reports/finer_qwen3-8b_n100_s1/rewrite_test.log` (0.1 MB)
- `replication/reports/finer_qwen3-8b_n100_s1/vllm.log` (0.4 MB)
- `replication/reports/finer_qwen3-8b_n100_s2/ace.log` (0.3 MB)
- `replication/reports/finer_qwen3-8b_n100_s2/ace_test.log` (0.1 MB)
- `replication/reports/finer_qwen3-8b_n100_s2/append.log` (0.3 MB)
- `replication/reports/finer_qwen3-8b_n100_s2/append_test.log` (0.1 MB)
- `replication/reports/finer_qwen3-8b_n100_s2/base_test.log` (0.1 MB)
- `replication/reports/finer_qwen3-8b_n100_s2/base_val.log` (0.0 MB)
- `replication/reports/finer_qwen3-8b_n100_s2/rewrite.log` (0.3 MB)
- `replication/reports/finer_qwen3-8b_n100_s2/rewrite_test.log` (0.1 MB)
- `replication/reports/finer_qwen3-8b_n100_s2/vllm.log` (0.3 MB)
- `replication/reports/formula_gpt-oss-120b_n500_s0/ace.log` (1.0 MB)
- `replication/reports/formula_gpt-oss-120b_n500_s0/ace/api_usage.jsonl` (0.7 MB)
- `replication/reports/formula_gpt-oss-120b_n500_s0/ace_test.log` (0.0 MB)
- `replication/reports/formula_gpt-oss-120b_n500_s0/ace_test/api_usage.jsonl` (0.0 MB)
- `replication/reports/formula_gpt-oss-120b_n500_s0/base_test.log` (0.0 MB)
- `replication/reports/formula_gpt-oss-120b_n500_s0/base_test/api_usage.jsonl` (0.0 MB)
- `replication/reports/formula_gpt-oss-120b_n500_s0/base_val.log` (0.1 MB)
- `replication/reports/formula_gpt-oss-120b_n500_s0/base_val/api_usage.jsonl` (0.1 MB)
