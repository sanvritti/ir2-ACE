# Design choices and assumptions

Every choice I made that was not dictated by the TA, with what the original was. "Original" means one of:
**upstream** (the ACE repository code and its defaults at commit `82709de`), **TA** (the TA's replication plan),
**chat agent** (the earlier plan the user pasted). I did **not** re-read the ACE paper for this document, so
"paper" is used only where stated, and otherwise the paper's setting is marked *not checked*.

Status: **A** = assumption I never confirmed, **C** = deliberate change from the original, **S** = same as the original,
**F** = forced by hardware/software limits.

## 1. Model and inference

| # | Item | Original | What we did | Why | Status |
|---|---|---|---|---|---|
| 1 | Which model | TA: "Qwen 8B", "Qwen 32B", "Llama-3.3-70B-Instruct"; upstream default DeepSeek-V3.1 via API | `Qwen/Qwen3-8B` (revision in `QWEN8B_SHA.txt`) | The TA wrote "Qwen 8B". I took it to mean Qwen3-8B because the chat agent did. Not confirmed with the TA (could be Qwen2.5-7B/8B-class or Qwen3-8B-Base) | **A** |
| 2 | Same model for 3 roles | TA: same model for Generator, Reflector, Curator in stage 1 | Same | As asked | S |
| 3 | Serving | upstream: hosted API (sambanova, together, openai, commonstack) | local vLLM 0.19.0 (SURF container), OpenAI-compatible endpoint | No API keys; chat agent also proposed this | C |
| 4 | Integration | chat agent: edit upstream `utils.py`, `run.py`, `llm.py` | No upstream file edited; `local_llm.py` replaces the client factory at runtime | Keep our changes separate and auditable | C |
| 5 | Precision | TA: fix it; chat agent: bf16 | bf16 | | S |
| 6 | Context length | chat agent: 8192 initially; TA: fix it | 32768 | 8192 is too small for 10k+ token playbooks plus FiNER prompts | C |
| 7 | GPU memory fraction | chat agent 0.85 | 0.90 | vLLM default-like, more KV cache | C |
| 8 | Sampling | upstream: temperature 0.0 hard-coded in `llm.py`; Qwen recommends 0.7 / top-p 0.8 / top-k 20 for non-thinking mode; chat agent: 0.7 | temperature 0 (upstream's), and vLLM started with `--generation-config vllm` so the checkpoint's own sampling defaults (0.6 / 0.95 / 20) are not applied | Reproducibility and fidelity to upstream. Not Qwen's recommendation | C |
| 9 | Thinking mode | TA: fix inference mode; upstream: n/a (DeepSeek) | Qwen3 thinking **off** (`enable_thinking=false` via chat template kwargs) | Cost and simpler output parsing. Thinking mode may score differently | A |
| 10 | Output budget | upstream default `max_tokens` 4096 | 4096 for Generator and Reflector. E4 curator 16384 (see 4.4) | | S / C |
| 11 | Seeds | upstream: none | request `seed` = run seed; vLLM server `--seed 0` | At temperature 0 this is nearly moot. vLLM is not bitwise deterministic: the base model's test accuracy varied 60.0 to 62.5 across runs | A |
| 12 | Client retries | openai-python default: timeout 600 s, 2 retries | timeout 900 s, 0 client retries (upstream `llm.py` has its own retry loop) | Avoid double retrying | C |
| 13 | Token counting | upstream: `tiktoken cl100k_base` for playbook size | same; so "playbook tokens" are cl100k counts, not Qwen tokens. Prompt/completion token usage comes from vLLM and is real | cl100k undercounts Qwen tokens by roughly 10 to 15% (my estimate) | S |

## 2. Data and sample sizes

| # | Item | Original | What we did | Why | Status |
|---|---|---|---|---|---|
| 14 | Datasets | TA: Formula, then FiNER, then AppWorld | Formula and FiNER done. AppWorld not started | TA's order | S |
| 15 | Train size, Formula | upstream: whole file, 500 train, offline | pilot 50; full run **200** | 500 steps would overflow the 32k context near step 470 (ACE/append playbooks grow ~61 tokens/step). Chosen from measured growth in the pilot | C |
| 16 | Train size, FiNER | upstream: 1000 train | **100** | FiNER playbooks grow ~130 tokens/step; 200 steps would overflow. I first justified it by "prompts are 4x longer", before measuring | C |
| 17 | Val size | upstream: whole val file (Formula 300, FiNER 500) | Formula 300 (all); FiNER **200** (random subset); pilot 50 | Cost. Small val sets make the best-checkpoint pick noisy | C |
| 18 | Test set | upstream: `formula_test.jsonl` (200), `finer_test_subset_006_seed42.jsonl` (441) | Same files, whole split | The files are the repo's own subsets; FiNER's is already a subset of the full test set | S |
| 19 | Subset choice | upstream: file order | `random.Random(seed).shuffle` then first n | Seeds change the subset and order | C |
| 20 | Formula train/val/test overlap | not stated | Checked: 0 identical questions across splits, but all 50 formulas appear in all three splits | In-distribution test: playbooks can learn formula-specific tips. FiNER overlap was **not checked** | A |
| 21 | Held-out test use | TA: select on val, test with fixed playbook; upstream offline mode tests on the full test set before and after training | `train` is called with no test split. Each condition's best-on-val playbook and the empty playbook are evaluated **once** on test, by a separate `eval` call | Upstream's mode would also run a pre-training test every time | C |
| 22 | Metrics | upstream | Formula: float equality after removing commas (strict, so 12.34 vs 12.3 is wrong). FiNER: fraction of individual labels correct, not exact match of the whole list | Used unchanged | S |

## 3. ACE loop settings

| # | Item | Original | What we did | Status |
|---|---|---|---|---|
| 23 | Epochs, reflection rounds, curator frequency | upstream defaults 1, 3, 1 | 1, 3, 1 | S |
| 24 | Validation frequency | upstream `eval_steps` 100 | 10 (pilot), 50 (Formula full), 25 (FiNER). Chosen so there are 4 to 5 checkpoints per run | C |
| 25 | Parallel eval workers | upstream 20 | 16 | C |
| 26 | Playbook token budget given to the curator | upstream default **80000**, only a hint, never enforced | **8000** as a hint; enforced only for E4 on Formula (4.5) | C |
| 27 | Best-checkpoint rule | upstream: first checkpoint with strictly higher val accuracy; the initial playbook is never validated | Same rule, re-implemented in `summarize.py` and checked against upstream on logs | S |
| 28 | Initial playbook | upstream: empty section headers | Same | S |
| 29 | Bullet-point analyzer (dedup/merge) | upstream default off | Off | S |
| 30 | Batched ACE (`ACEBatch`) | upstream `batch_size` 1 | Not used | S |
| 31 | Online mode and "fixed vs online from the same initial playbook" | TA: compare after offline | **Not done** | - |

## 4. The four conditions

| # | Item | Original | What we did | Status |
|---|---|---|---|---|
| 4.1 | E1 base | TA: base model without a playbook | Empty playbook, evaluated with the same prompt template (which still has the playbook slot) | S |
| 4.2 | E2 "simple appending" | TA: simple appending of experience | **My definition:** the Reflector's `key_insight` is appended verbatim as a bullet; no LLM curator, no dedup. The TA did not define it. Other readings are possible (for example appending raw trajectories or past Q&A) | **A** |
| 4.3 | E3 full ACE | upstream curator | Unmodified upstream curator. Upstream only implements `ADD`; UPDATE/MERGE/DELETE are TODOs. So "incremental updates" = append-only deltas + helpful/harmful counters, not the paper's full grow-and-refine (I have not checked how much the paper relies on the refine step) | S, with limit |
| 4.4 | E4 "ACE without incremental updates" | TA / chat agent: replace delta edits with full-playbook rewriting, keep Reflector and Curator | **My prompt and parser.** Curator re-emits the whole playbook between `<playbook>` tags. Rejected if no tags (usually truncated), or if a section header is dropped. Curator output budget 16384 (other roles 4096) because the pilot's 4096 truncated 35 of 50 rewrites | **A** / C |
| 4.5 | E4 playbook cap | none | Full Formula run: hard cap of 8000 tokens, one "compress" retry, then reject (`rewrite_over_budget`). FiNER: no cap. E2 and E3 are never capped | C. Makes Formula E3 vs E4 differ in two ways |
| 4.6 | E4 context guard | none | After the FiNER seed 0 crash: output tokens capped at context minus prompt (with a 1.15 margin); skip the rewrite if under 2048 tokens remain; a 400 error counts as a rejected rewrite. Earlier runs used the version without this guard | C |
| 4.6b | E4 validation | none | A rewrite is rejected if any original section header is missing. On FiNER seed 0 this rejected 84 of 100 rewrites (the model collapsed the playbook to one section). Strict by my choice; no retry | A |
| 4.7 | Matched budgets | TA: match experience-construction and input token budgets | **Not matched.** E3 used ~1.6x E2's adaptation tokens, E4 up to 2x; playbooks differ in size, so inference prompts differ | Open |

## 5. Experiment protocol

| # | Item | Original | What we did | Status |
|---|---|---|---|---|
| 32 | Pilot size | chat agent: ~50 train / 50 val | 50 / 50, one seed | S |
| 33 | Seeds | chat agent: repeat across seeds | 3 seeds (0, 1, 2) | S |
| 34 | Duplicate runs on A100 and H100 | none | Formula full run was submitted to both GPU types to get the earlier start; I intended to cancel the loser but both ran. **The Formula aggregate pools 3 H100 + 2 A100 runs (seeds 0 and 1 appear twice) as if they were 5 replicates.** That treats hardware as noise and shares seeds between pairs, so the effective independent sample is smaller than 5. A100 seed 2 timed out and is excluded | **A** |
| 35 | FiNER on H100 only | | Yes, 3 seeds, no mixing | |
| 36 | Failure accounting | TA: separate pipeline failure from "experience did not help" | Report format failures, failed calls, curator failures next to every accuracy; E4's high rejection rate is reported as a weakness | S |
| 37 | Statistics | | Mean, sd, per-run values, paired per-question fixed/broke counts. No significance tests | |
| 38 | Reflector gets ground truth | upstream default (`no_ground_truth` false) | Same. Training accuracy "after update" is therefore not evidence of learning | S |

## 6. Plan items from the TA / chat agent not done yet

AppWorld; Qwen3-32B; Llama-3.3-70B (needs gated access); online adaptation; cross-model transfer, cross-domain transfer,
multi-source transfer; no-experience vs own vs source-model vs retrieved-subset comparisons; BM25/dense retrieval; entry-level
positive/negative-transfer analysis; quantization record (none used so far; bf16 throughout).

## 7. The choices most likely to change a conclusion

1. **E2 and E4 definitions (4.2, 4.4, 4.5, 4.6)**: any claim about "incremental updates" depends on them.
2. **Temperature 0 and thinking off (8, 9)**: absolute accuracies could change.
3. **Few training steps (15, 16)**: probably understates gains; not tested.
4. **In-distribution test (20)** and **pooled H100/A100 replicates (34)**: affect how far the Formula numbers generalise and how much to trust the spread.
5. **Qwen3-8B (1)**: should be confirmed with the TA.

## 8. AppWorld (added 2026-11-28, planned, nothing implemented or run yet)

Choices taken from the task instructions, with the original (authors' repo `ace-agent/ace-appworld`, commit `9f3e921`) and open points.
Details of what the authors did: [SUMMARY.md](SUMMARY.md) section 11.

| # | Item | Original | Planned for us | Status |
|---|---|---|---|---|
| 39 | Model | DeepSeek-V3.1 via SambaNova API, temperature 0, seed 100, cache on | Qwen3-8B (same revision), bf16, temperature 0, thinking off, same model for the three roles, local vLLM | planned |
| 40 | GPU | API | H100 only, so no hardware mixing across seeds | planned |
| 41 | Context window | DeepSeek-V3.1 (larger window; not checked) | 32,768 initially, to be measured in the smoke test and changed only if needed, with a documented reason | **A**: unmeasured |
| 42 | Integration | edit of provider code would be needed for a local server | no upstream edit; configs and a thin wrapper in `replication/`, using `provider: openai` with `OPENAI_BASE_URL` | **A**: untested |
| 43 | LLM cache | `use_cache: true` | off, so runs reflect real compute and seeds can differ | planned |
| 44 | Validation selection | none: adaptation on `train`, evaluation on test splits | add a `dev` evaluation per checkpoint and freeze the best playbook before testing, as asked | C (deviation) |
| 45 | "ReAct without playbook" | no config shipped | needs a new config; which agent/prompt counts as the original baseline is undecided | open |
| 46 | Number of tasks and epochs | train split, 1 epoch (no-GT config sets `num_epochs` 1; with-GT config leaves the default 1); with-GT retries up to 5 per task | keep, unless the smoke test shows it is infeasible; any reduction to be justified with measured cost | planned |
| 47 | Seeds | config `seed` is not forwarded to the API; AppWorld `random_seed` 123 | define what a seed changes before running three | open |
| 48 | Hard-coded credential string in upstream `lite_llm_generator.py` | present | never used or copied | S |

## 9. AppWorld: every change relative to the authors' code (added 2026-11-28)

Principle: reproduce the authors' pipeline; change only what is needed for compatibility, the local model, logging, or to
stop runs from crashing. **No upstream file is edited** (`ace-appworld` stays at `9f3e921`, clean). All our code lives in
`replication/appworld/`. Reproduction fixes are kept strictly separate from future research extensions, which are not started.
This section supersedes the planned rows 39-47 above where they differ (for example 45: the baseline is now decided).

"Result impact": **none** = cannot change what the agent sees or does; **possible** = may change task outcomes, measured in the smoke test.

### 9.1 Compatibility (environment and import)

| # | File / function | Original | Our change | Why | Result impact |
|---|---|---|---|---|---|
| C1 | `.venv-appworld` (own venv); pins | No lock file; floating dependencies | pydantic 2.10.6, litellm 1.74.9, openai 1.97.1, click 8.1.8, joblib (undeclared upstream) | Newest versions fail: pydantic 2.14 breaks `appworld` import, litellm 1.111 needs newer pydantic, click >= 8.2 breaks the CLI | none |
| C2 | `appworld install --repo`, `git-lfs` binary in `~/.local/bin` | Assumes `git lfs install` works | User-level git-lfs, `git lfs install --local` in the submodule | The bundles were LFS pointer files; no root | none |
| C3 | `APPWORLD_ROOT` | Repo directory holds `data/` and `experiments/outputs/` | Root on scratch, `data` symlink to `~/appworld_root/data` (74 MB, home) | Keep the submodule clean; outputs are big | none |
| C4 | `runtime.install_package_stub` | `experiments/code/ace/__init__.py` imports `full_code_reflexion` and `base_full_code_reflexion`, which do not exist at this commit, so `appworld run` fails with ModuleNotFoundError (confirmed) | Register `appworld_experiments.code.ace` as a bare package before importing its submodules | The documented command does not work | none |
| C5 | `run_appworld.py` | `appworld run` (cli.py) loads the jsonnet, calls `run_experiment` | Same steps re-implemented: jsonnet load, `load_task_ids`, epochs, `from_dict`, `solve_tasks`, same `num_processes`/`process_index` chunking via upstream `chunk_and_return` | The CLI cannot be used (C4) and we register logged agents | none |

### 9.2 Model integration (configs in `replication/appworld/configs/`)

| # | File / setting | Original | Our change | Why | Result impact |
|---|---|---|---|---|---|
| M1 | `provider` | `sambanova` (client reads SambaNova key) | `openai` provider with `OPENAI_BASE_URL` = local vLLM, dummy key `local` | Reuse our Qwen3-8B server; no API key | model change (intended) |
| M2 | model | DeepSeek-V3.1, temperature 0 | Qwen3-8B (same revision), temperature 0 | The assignment | model change (intended) |
| M3 | thinking | DeepSeek-V3.1 non-thinking mode (paper) | `extra_body.chat_template_kwargs.enable_thinking=false` (verified to reach the request body) | Same as Formula/FiNER | none beyond M2 |
| M4 | `seed` | 100 in the config, but upstream never forwards it | Run seed, forwarded in `extra_body` | Consistency with our other runs | none at temperature 0 |
| M5 | `max_tokens` | Not set (upstream's lookup uses the literal key `"name"`, so it is always None); provider default applies | **4096 for Generator, Reflector and Curator** | A local model without a cap can run to the end of the window on one runaway answer, costing minutes of GPU time; 4096 matches our other experiments | **possible**: a longer answer is cut off. Every cut-off is logged (`output_cut_off`, `cut_off_by`) and counted in the report |
| M6 | `use_cache` | true (joblib cache on disk) | false | A cache returns old answers (hides real compute and runtime, makes seeds identical) | none on content at temperature 0 |
| M7 | `max_retries`, `retry_after_n_seconds` | 50, 10 | 3, 5 | A context overflow was retried 50 times before crashing; overflow is now prevented (G1) | only affects transient errors |
| M8 | `logger_config` | verbose and colour on | both off | Slurm log size | none |
| M9 | `trained_playbook_file_path` | `experiments/playbooks/...` inside the repo | `<run dir>/playbook.txt` (snapshots every 30 tasks land next to it, as upstream does) | Do not write into upstream | none |
| M10 | `stop`, `max_steps` 40, `max_cost_*`, `ignore_multiple_calls`, `random_seed` 123, `use_gt_code`, prompts, initial playbook | as given | unchanged | Fidelity | none |

### 9.3 Context window and failures (`replication/appworld/runtime.py`)

| # | Function | Original | Our change | Why | Result impact |
|---|---|---|---|---|---|
| G1 | `fit_messages`, wrapper of `LiteLLMGenerator.generate` | No token-aware check (its context test is dead code, see M5). History is trimmed only by characters, inside the agent: `max_output_length` is 400,000 characters for the ACE agents (effectively never) and 50,000 (history) / 100,000 (prompt) for `base_react` | Upstream's own trimming is left running. On top of it, when the estimated prompt exceeds window minus 384 tokens we (1) replace old observations by `Output: [NOT SHOWN FOR BREVITY]` oldest first, never the demo prefix or the last 5 messages, as upstream's trimmer does; (2) drop the oldest assistant/user pairs; (3) cut the middle of the longest message (this is what happens to the single-message Reflector and Curator prompts). Token counts use Qwen's tokenizer plus 6 per message | Our window is 32,768 tokens; the authors used a larger model window (not verified) so their history was effectively never trimmed. Without this the run would crash | **possible**, and the most important deviation. Every trim is written as a `context_trim` event (observations elided and tokens removed, turns dropped, middle tokens removed, tokens before/after). Nothing is lost: the full conversation is in `logs/environment_io.md` of the attempt archive and in `lm_calls.jsonl` we store the trimmed prompt actually sent |
| G2 | same wrapper | Output budget = whatever the server allows | `max_tokens = min(4096, window - prompt - 128)`; logged as `output_capped_by_context` and, if the answer is cut off, `cut_off_by` = `context_room` or `max_tokens` | Prevent a 400 error when the prompt is close to the window | possible, logged |
| G3 | same wrapper | An over-long prompt gets a 400 error, retried 50 times, then the run crashes | If fewer than 256 tokens remain, the call is not made, an empty answer is returned and `outcome=context_overflow` is logged | Do not lose a whole run to one task | possible (that step is lost), logged and counted as an infrastructure failure |
| G4 | same wrapper | After the retries the run raises and crashes | The failure is logged (`outcome=failed`), an empty answer is returned, and the run aborts only after 20 consecutive failures | Same | possible, logged. An unreachable server cannot go unnoticed (abort) |
| G5 | `runtime.now` | n/a (upstream does not time calls) | Our timestamps use `freezegun.api.real_time()` | AppWorld freezes `time.time()` and `time.monotonic()` inside each task, so every timestamp and latency we first recorded was wrong. Found by testing; fixed before any real run | none (logging only) |

### 9.4 Logging and bookkeeping (`replication/appworld/agents.py`, `report.py`); behaviour-neutral by construction

| # | What | Original | Our change | Result impact |
|---|---|---|---|---|
| L1 | Agents registered as `base_react_logged`, `ace_evaluation_react_logged`, `ace_adaptation_react_logged` | the upstream classes | Subclasses whose overrides call the upstream method and only record | none (tested on a stub: same calls, same playbook updates) |
| L2 | Per-attempt archive | AppWorld overwrites a task's output folder on each retry, so only the last attempt survives | Copy `logs/` (code, printed outputs, API requests, LM calls) after every attempt to `attempts/<task>/a<N>` | none |
| L3 | Curator spy | upstream skips invalid curator output silently (prints only) | Wrap the curator's `generate` and `apply_curator_operations` with pass-throughs; log raw response, proposed operations, dropped operations (disallowed section) and a rejection reason | none |
| L4 | Playbook snapshots | one file overwritten after each curator call, extra snapshot every 30 tasks | Additionally `playbooks/vNNNN.txt` after every change, with added bullet ids, section, text and source (task, attempt) | none |
| L5 | Reflector output | printed only | Stored with the parsed `bullet_tags`. Note: the AppWorld pipeline never applies these tags (no helpful/harmful counters), so counts stay at their initial values | none |
| L6 | One extra `evaluate_task` call at the end of each task for the eval and baseline agents | evaluation is done later by `appworld evaluate` | Same function, same data; costs about a second per task and gives a per-task result in the event log | none |
| L7 | Failure classes in `report.py` | n/a | success / infrastructure / out_of_steps / wrong_result, plus format (no code block, cut-off) counted separately | none |

### 9.5 Experiment definition choices (reproduction-related)

| # | Item | Original (repo and paper) | Our choice | Status |
|---|---|---|---|---|
| X1 | Baseline "ReAct without playbook" | Paper: "the official ReAct implementation released by the benchmark authors". The repo has `base_react` + `react.txt` (standard AppWorld ReAct, no playbook slot) but no config using them | New config `react_baseline` using exactly those, same 40 steps and model | Decided. Matches the paper's description; `react.txt` being the authors' exact baseline prompt is not verifiable from the repo |
| X2 | Adaptation epochs | **Paper: maximum 5 epochs** and 5 reflector refinement rounds. **Shipped configs: 1 epoch** (`num_epochs` 1 in the no-GT config, default 1 in the with-GT config), 5 attempts per task (`num_retries` 5) | Start with 1 (the shipped config); `--epochs` allows 5 | **Open**: the two sources disagree; 5 epochs would cost about 5x. Decision needed |
| X3 | Training order | File order of `datasets/train.txt`, no shuffle, batch size 1 | Seed 0 = file order. Seeds above 0 = seeded shuffle of the train order (our addition, since temperature 0 gives no other variation) | Seed 1 and 2 are not part of the original |
| X4 | Validation use | Paper: "all datasets follow the original train/validation/test splits"; the shipped AppWorld configs use no dev split and no checkpoint selection | Planned: evaluate checkpoints (initial seed playbook, after 30, 60 and 90 tasks) on dev, freeze the best before testing, as the task description asks | Deviation, not built yet |
| X5 | Parallel evaluation | `--num-processes N` runs N subprocesses, each takes a contiguous chunk via `chunk_and_return` | Identical function and chunking (checked: 10 items over 3 processes gives [0..2], [3..5], [6..9]); one event file per process | Same |
| X6 | Online adaptation | Paper: evaluated sequentially on a shuffled test split, same shuffle for all methods | Not built (conditions 1 and 2 first) | Not started |
| X7 | Initial playbook | `appworld_initial_playbook.txt` (8 hand-written bullets, 385 Qwen tokens) | Same | Same |
| X8 | Reference numbers (paper, DeepSeek-V3.1, not our model) | ReAct 63.7/42.9 (test-normal TGC/SGC), 41.5/21.6 (test-challenge); ReAct+ACE with GT 76.2/64.3, 57.3/39.6; without GT 75.0/64.3, 54.4/35.2; online 69.6/53.6, 66.0/48.9 | For orientation only. Our absolute numbers with an 8B model are expected to be far lower | Reference |
| X9 | GPU for the smoke test | n/a | The task asks for H100 to avoid mixing hardware across seeds. The smoke test runs on an **A100** (job 29799931) because the H100 queue was about 17 h longer. Smoke results are pipeline checks only and are not pooled with any result; timings are scaled for the estimate. All real experiments stay on H100 | Deviation for the smoke test only |

## 10. Context window, playbook budget and pruning in the Qwen3-8B Formula/FiNER runs (audit added 2026-11-29; read-only, nothing modified or rerun)

Sources: `run_config.json` and `summary.json` (`args`, `val_curve`, `final_playbook`) of every run in `/scratch-shared/scur0941/ace/results/{formula,finer}_qwen3-8b_*`, `vllm.log` (`non-default args`), and `prompt_num_tokens` in every per-call log (server-reported, Qwen tokenizer). Playbook sizes come from `utils.count_tokens` (tiktoken `cl100k_base`), a **different tokenizer**: the two token counts are not interchangeable (for the largest runs, prompt minus empty-playbook prompt is about 1.04x the tiktoken playbook size on FiNER and about 1.28x on Formula; derived by subtraction, not measured directly).

### 10.1 Settings (measured from the saved configs)

| Setting | Our runs (all conditions, both tasks) | Pinned upstream (`ACE_COMMIT.txt` 82709de) |
|---|---|---|
| Model context window | 32,768 (`--max-model-len`, every `vllm.log`) | none; the authors use a hosted API (DeepSeek-V3.1) |
| `playbook_token_budget` | 8,000 | `eval/finance/run.py` default 80,000 |
| `max_num_rounds` / `num_epochs` | 3 / 1 | 3 / 1 |
| `use_bulletpoint_analyzer` (dedup/merge) | off | off (default); when on it runs after every curator step |
| Generator/Reflector `max_tokens` | 4,096 | 4,096 |
| Rewrite (E4) curator output | 16,384 (ours; capped at context minus prompt after the FiNER seed-0 crash) | n/a (E4 is ours) |
| Train / val | Formula 200 / 300 (eval every 50); FiNER 100 / 200 (every 25) | Formula 500 / 300, FiNER 1000 / 500 per the authors |

### 10.2 Is the budget enforced, and is anything pruned?

| Condition | Budget enforced? | Pruning or dedup |
|---|---|---|
| E1 base | n/a, empty playbook | n/a |
| E2 append | No, budget unused (no Curator call) | none, verbatim append |
| E3 ACE (pinned code, unchanged) | **No.** `token_budget` is only formatted into the Curator prompt (`ace/core/curator.py`, `ace/prompts/curator.py`); no other use in `ace/`. | none: only `ADD` is implemented in `playbook_utils.apply_curator_operations` (UPDATE/MERGE/DELETE are TODOs); analyzer off |
| E4 rewrite, Formula | **Yes** (`--enforce_budget`: one compression retry, then reject; our code) | the model rewrites the whole playbook |
| E4 rewrite, FiNER | **No** (`enforce_budget` false); budget was a prompt hint only | same |

Consequence: the budget of 8,000 is **exceeded by ACE and append on Formula and by ACE and rewrite on FiNER**. It is below the upstream default of 80,000, so it never acted as a limit in the pinned algorithm. Only Formula E4 was capped, which makes E4 on Formula and E4 on FiNER differ in this respect (E4 is our own condition, not an upstream one).

### 10.3 Maximum playbook size at the end of training (tiktoken tokens; seeds 0 / 1 / 2)

| Task | Condition | Final playbook | Max over seeds | vs 8,000 |
|---|---|---|---|---|
| Formula (H100) | E2 append | 11,014 / 11,418 / 11,281 | 11,418 | 1.4x |
| Formula (H100) | E3 ACE | 12,706 / 14,800 / 13,628 | 14,800 | 1.9x |
| Formula (H100) | E4 rewrite (enforced) | 7,928 / 6,666 / 7,984 | 7,984 | within |
| Formula (A100 rerun) | E2 append | 11,200 / 11,283 / 11,417 | 11,417 | 1.4x |
| Formula (A100 rerun) | E3 ACE | 14,072 / 15,752 / 15,998 | 15,998 | 2.0x |
| Formula (A100 rerun) | E4 rewrite (enforced) | 7,588 / 7,983 / no summary | 7,983 | within |
| FiNER | E2 append | 6,624 / 6,686 / 6,983 | 6,983 | within |
| FiNER | E3 ACE | 10,256 / 14,494 / 12,264 | 14,494 | 1.8x |
| FiNER | E4 rewrite (not enforced) | 5,616 (rerun) / 11,079 / 13,760 | 13,760 | 1.7x |

The Formula A100 seed-2 rewrite run has no `summary.json`. Best-on-val playbooks are sometimes smaller than the final one (for example A100 ACE seed 0 selected 3,228 tokens at step 50).

### 10.4 Maximum complete prompt (Qwen tokens, server-reported, max over seeds and all calls of the role, train + validation)

| Task | Condition | Generator | Reflector | Curator | Largest / 32,768 |
|---|---|---|---|---|---|
| Formula | E1 base | 500 | n/a | n/a | 2% |
| Formula | E2 append | 12,798 | 1,221 | n/a | 39% |
| Formula | E3 ACE | 20,679 | 4,782 | 20,936 | **64%** |
| Formula | E4 rewrite | 9,674 (pilot rerun 11,750) | 1,371 (pilot rerun 4,780) | 14,768 | 45% |
| FiNER | E1 base | 4,024 | n/a | n/a | 12% |
| FiNER | E2 append | 11,249 | 3,555 | n/a | 34% |
| FiNER | E3 ACE | 19,085 | 6,477 | 16,134 | 58% |
| FiNER | E4 rewrite | 18,624 | 6,603 | 16,250 | 57% |

Frozen test-time prompts (best-on-val playbook, test split): Formula append 12,511, ACE 16,085, rewrite 8,927, base 494; FiNER append 10,135, ACE 17,971, rewrite 17,510, base 2,910.

Reading: no successful call used more than 64% of the window and ACE/append never had to be truncated. The prompt maximum is not the binding quantity for E4: the rewrite curator asks for up to 16,384 output tokens, so a prompt above about 16.4k tokens cannot be served. That is what crashed FiNER E4 seed 0 at step 67 (SUMMARY.md 5.7.1, fixed). The failed call is not in the per-call logs, so the table understates the real maximum for that run. Counts exclude failed calls.

### 10.5 Comparison with the original implementation

1. We lowered `playbook_token_budget` from 80,000 to 8,000 so that the Curator prompt matches the 32k window. In upstream this value is only prompt text, so it changes Curator wording, not algorithm behaviour. It was **not** enforced in E3 in either implementation.
2. The ACE playbook is ADD-only and un-deduplicated, in the pinned code and in ours. Growth is therefore linear in steps (measured 71 tokens/step on Formula, 123 on FiNER).
3. Because 8,000 was exceeded 1.4 to 2.0x in E2/E3 with no failures, the effect of the lower budget on the Curator's behaviour (it may add fewer or shorter bullets knowing it is "over budget") is **unmeasured**; no run used 80,000.
4. Different from upstream and relevant to fairness between conditions: Formula E4 is capped and FiNER E4 is not (10.2).
5. Training length is 4 to 10 times shorter than upstream's data sizes (10.1); the 32k window was not what forced this: the observed maximum is 64% of the window.
6. Not measured: projections beyond 200 Formula / 100 FiNER steps. A growth extrapolation exceeds 32k at about 500 Formula ACE steps, but that is extrapolation.

### 10.6 Reproducibility limitation: the paper gives no model-specific context configuration

For the appendix models (GPT-OSS-120B, Llama-3.3-70B) the paper says the algorithm is unchanged and the other settings follow the main-text configuration (batch size 1, up to 5 reflector rounds, up to 5 offline epochs). In the parts of the paper we read it does not state, for any model: the context window used, the playbook token budget, the output-token limit, temperature, GPT-OSS reasoning effort, or the serving provider/stack. The pinned repository has no GPT-OSS or Llama configuration either; its defaults are playbook budget 80,000, 3 rounds, 1 epoch, `max_tokens` 4096 and temperature 0.0 hard-coded in `llm.py`. Consequence: our GPT-OSS and Llama runs can match the **algorithm and the upstream defaults**, but not a documented authors' configuration. Every value we had to choose is listed in 11.2 and 11.3 and none is claimed to equal the authors'. Differences from the paper's numbers cannot be attributed to the model alone.

### 10.7 Limitations of E4 (rewrite curator); documented only, not fixed or rerun

E4 is our own condition (the Curator re-emits the whole playbook each step); neither the paper nor the pinned code has it.

| Limitation | Evidence |
|---|---|
| Most rewrites were rejected, so E4 rarely updated its playbook | `curator_failures` of the training steps: Formula 165 / 158 / 57 of 200 (H100) and 131 / 152 (A100); FiNER 94 (seed-0 rerun) / 80 / 75 of 100. FiNER seed-0 rerun validated the same 5,616-token playbook at all four checkpoints |
| Budget handled differently on the two tasks | Formula: enforced (compression retry, then reject). FiNER: not enforced (10.2). The two E4 rows are not the same procedure |
| Prompt plus the 16,384-token output request must fit the window, so prompts above about 16.4k tokens fail | FiNER seed 0 crashed at step 67 (SUMMARY.md 5.7.1). Seeds 1 and 2 ran **before** that fix and their largest Curator prompts were 16,077 and 15,652 tokens, i.e. 300 to 700 tokens below the same failure; they were unaffected by margin, not by design. Seed 0 was rerun with the fix (`..._s0_e4fix`) |
| Seed 0 FiNER E4 therefore comes from different code than seeds 1 and 2 | same as above; the difference only affects calls that would have overflowed |
| Rewrites are lossy by construction and depend on a small model re-emitting up to 16k tokens | observed rejections for missing playbook tags or over-budget output (SUMMARY.md 5.3, 5.5) |
| The A100 Formula seed-2 rewrite run has no summary | missing `summary.json` in `formula_qwen3-8b_n200_s2_a100/rewrite` |

Conclusions about E4 should be stated as "E4 as implemented by us, mostly rejected rewrites", not as evidence about rewriting in general.

## 11. GPT-OSS-120B (UvA API) and Llama-3.3-70B preparation (added 2026-11-29; nothing expensive launched)

### 11.1 Code and job changes since commit 3f24ea9 (all outside upstream files; `ace/`, `llm.py`, `utils.py` untouched)

| File | Change | Why | Effect on existing runs |
|---|---|---|---|
| `replication/api_llm.py` (new) | Client for `https://llmproxy.uva.nl/v1`, model `gpt-oss-120b`. Key read from `~/.config/ace/uva.env` (refused if readable by others); never printed or logged. Maps `max_tokens` to `max_completion_tokens`, sends `reasoning_effort`, logs per-call usage incl. reasoning tokens to `api_usage.jsonl` | the paper's GPT-OSS experiments need an API | none, only used with `--provider uva` |
| `replication/api_probe.py`, `reports/api_probe.json` (new) | Probes context limit, reasoning effort, token accounting, rate limits | verify API properties before use | none |
| `replication/run_ace.py` | new flags: `--provider {local,uva}`, `--reasoning_effort`, `--max_tokens_param`, `--no_thinking_flag` (Llama has no thinking switch), train-only `--num_epochs` (default 1), `--no_ground_truth` (upstream option), `--file_order` (train split in file order as upstream; our default is a seeded shuffle). New: if a train run dies or gets SIGTERM (Slurm time limit), `partial_best_playbook.txt` and `partial_final_playbook.txt` are written before exiting | long runs should not lose their playbooks; upstream writes best/final only after the last step | all defaults unchanged |
| `replication/local_llm.py` | `enable_thinking=None` omits `chat_template_kwargs` | Llama chat template | default unchanged |
| `replication/summarize.py` | condition `ace_nogt` (E3b) | no-ground-truth runs | none |
| `replication/jobs/compare.job` | optional env hooks `SERVE_ARGS`, `RUN_ARGS`, `TRAIN_ARGS`, default empty | `--tensor-parallel-size 2` for Llama | unchanged when unset |
| `replication/jobs/api.job` (new) | CPU `genoa` job for GPT-OSS (11.2) | | none |
| `replication/llama_bench.py`, `jobs/llama_bench.job` (new) | vLLM memory profile and speed benchmark for Llama on 2 H100 (11.3) | | none |
| `LLAMA33_SHA.txt` (new) | pinned Llama revision | reproducibility | none |

Not touched: `replication/jobs/env.sh` (unchanged since 2026-11-17, sourced by the queued AppWorld jobs), `replication/appworld/*` and `ace-appworld/` (newest file 00:15, before the 00:23 job submissions).

Verification (2026-11-29, after the last edit): the committed `run_ace.py` (git HEAD) and the current one gave **identical** `summary.json`, `best_playbook.txt` and `final_playbook.txt` on a deterministic stub server for Formula and FiNER, methods ace / append / rewrite, plus a frozen `eval` (7 runs, 0 differences). SIGTERM during a train run wrote both partial playbooks and the intermediate ones; `--file_order` equals the raw file order and the default differs from it. This shows the new options do not change existing behaviour; it is a stub, not a real-model rerun.

### 11.2 GPT-OSS-120B: final configuration (`jobs/api.job`, not submitted)

| Setting | Value | Source |
|---|---|---|
| Endpoint / model | `https://llmproxy.uva.nl/v1`, `gpt-oss-120b`; Generator = Reflector = Curator | paper says the same model for all roles |
| Context window | 131,072 tokens in total (measured: 130,072-token prompt works, 131,072 gives HTTP 422). With `max_tokens` 8192 the largest usable prompt is about 122,880 tokens | measured |
| Playbook budget | 80,000 (Curator prompt text only; not enforced, as upstream) | upstream default |
| Data | Formula 500 train / 300 val / 200 test; FiNER 1000 / 500 / 441, train in file order | upstream files, upstream order |
| Epochs / reflector rounds | 1 / 5 | 1 = upstream default (paper: up to 5); 5 = paper (upstream default 3). Qwen runs used 3 |
| Eval interval and checkpoints | every 100 steps (upstream default); `intermediate_playbooks/` and `train_results.json` written at each | upstream |
| Reasoning effort | `medium`, sent explicitly | **our choice**, paper does not say |
| Output limit | `max_tokens` 8192 for every call | **our choice**; upstream 4096. Reasoning tokens count toward it (measured about 70% of completion tokens; 16 tokens gave an empty reply) |
| Temperature | 0.0 (hard-coded upstream) | upstream |
| Priority | E1 base val/test and E3 ACE with ground truth. E3b (no ground truth) only with `RUN_NOGT=1` | requested |
| Check of the final job (5 train / 5 val, both tasks) | 0 failed calls, 0 curator failures, 0 length-truncated outputs, 73% reasoning tokens, 7.8 s per call, saved args confirm the table above | measured |

Estimates (projections from the check above and Qwen growth rates, not measurements at full size):

| | Formula | FiNER |
|---|---|---|
| Sequential calls per training step | about 6 (from the check; fewer when the answer is right) | about 6 |
| Training wall time | about 6.5 h at 7.8 s per call, more as the prompt grows | 13 h at small context, 25 to 30 h if latency grows with a 100k prompt |
| Validation | 5 evals of 300 | 10 evals of 500 |
| Suggested `--time` | 12 h | 48 h (partition limit 5 days) |
| API input tokens | about 70M | about 500M |
| Cost | CPU only (4 cores), negligible SBU | same |

Risks to decide before submitting: (a) **FiNER context**: Qwen's measured ACE growth (123 tokens per step) would reach about 123k tokens at step 1000, above the 122,880 prompt limit, so the run would end with an HTTP 422 near step 950. The crash handler keeps the last playbook and the last validated checkpoint, but the run would be incomplete. GPT-OSS growth is unknown; it may be lower. Options that need your decision: accept, lower `ROUNDS`/reasoning, shorter FiNER train subset, or a pruning step (not added; see 10). (b) **Token quota**: the UvA API's usage limits are unknown; about 500M input tokens for FiNER is large. (c) A run that dies cannot be resumed; it can only be evaluated from the saved playbooks.

### 11.3 Llama-3.3-70B-Instruct on FiNER

| Item | Value | Status |
|---|---|---|
| Checkpoint | `/scratch-shared/scur0941/ace/models/llama-3.3-70b`, revision `6f6073b423013f6a7d4d9f39144961bfbfbc386b`, 30 safetensors shards, 131.4 GiB, sizes match the Hub; bf16 | verified |
| Scratch lifetime | `/scratch-shared` deletes files after 14 days; the download is from 2026-11-29 | note |
| Native context | 131,072 positions | config |
| KV cache per token | 0.3125 MiB (80 layers, 8 KV heads, head dim 128, bf16) | from config |
| Benchmark job | `jobs/llama_bench.job`, **submitted as 29805805**, 2 H100, BF16, tensor parallel 2, 1.5 h limit (at most 576 SBU). Starts vLLM at 131,072 and on failure retries with the length vLLM reports as possible; records memory profile; prompt-length speed test up to the maximum; 16 concurrent requests; 12-step FiNER ACE run. Estimated start about 2026-12-01 03:27 | **pending, no result yet** |

Why 32K was used for the first plan: it was the window of the Qwen runs and was assumed to fit two H100s with margin; it was not measured for Llama. Theoretical comparison (all numbers below are **estimates from assumptions, not measurements**; assumptions: usable memory 93.6 GiB per H100 times 0.90, 4 to 6 GiB per GPU overhead, prefill 6,000 tokens/s, single-stream decode 30 tokens/s, 4.5 calls per step, ACE playbook growth 123 tokens per step taken from Qwen FiNER, prompt overhead about 5k tokens plus a 4,096 output reserve):

| | 32K | 64K | 128K |
|---|---|---|---|
| KV pool, 2 H100 at 0.90 | about 82 to 95k tokens (25 to 29 GiB) | same | same |
| One full-length sequence fits (2 H100, 0.90) | yes | yes | **no** (needs about 41 GiB) |
| 2 H100 at 0.95 | | | 113 to 126k tokens: borderline, unverified |
| H100s needed | 2 | 2, but few concurrent 64k requests | 4 (KV pool about 600k tokens) |
| Max playbook before the prompt no longer fits | about 23.7k tokens | about 56k | about 122k |
| FiNER ACE steps accommodated (123 tokens/step) | about 190 | about 460 | about 990 (basically the full 1000) |
| Estimated hours per seed (2 H100; train + val evals + final evals) | about 4 | about 14 | about 43 |
| SBU per seed / 3 seeds at 384 SBU/h | about 1.7k / 5.1k | about 5.3k / 16k | about 16.5k / 50k, and on 4 H100 (768 SBU/h) twice the rate for a shorter time |

The reproduction of the authors' full FiNER adaptation (1000 steps) therefore requires the 128K window, which in turn needs either 4 H100 or an unverified 2 H100 at 0.95 utilisation. 32K cannot do it without a pruning or deduplication step, which we have not added. The figures will be replaced by the measured KV pool, speed and step time once job 29805805 has run; the configuration is not final until then. Roughly 55k SBU of the shared account is the scale of a 128K three-seed run (account had about 655k on 28 Nov).

Llama settings carried over from the Qwen setup unless the benchmark shows a reason: `--no_thinking_flag`, temperature 0.0, `max_tokens` 4096, 1 epoch, rounds 3 (upstream default; the paper says up to 5), budget 80,000 for the Curator prompt text (upstream default; not enforced), no pruning. Submit command (after the benchmark; variables with spaces are set in the shell and inherited, because `sbatch --export=` mishandles values containing spaces or commas; no secrets are involved): `SERVE_ARGS="--tensor-parallel-size 2" RUN_ARGS="--no_thinking_flag" TRAIN_ARGS="--file_order --playbook_token_budget 80000" MAX_MODEL_LEN=<measured> TASK=finer MODEL_NAME=llama-3.3-70b MODEL_DIR=/scratch-shared/$USER/ace/models/llama-3.3-70b N_TRAIN=1000 N_VAL=500 EVAL_STEPS=100 METHODS=ace RUN_TEST=1 SEED=0 sbatch --export=ALL --gpus=2 --cpus-per-task=32 --time=HH:MM:SS jobs/compare.job` (use `--gpus=4 --cpus-per-task=64` and `--tensor-parallel-size 4` if 4 H100 are chosen). `compare.job` passes neither `--file_order` nor the 80,000 budget by itself, hence `TRAIN_ARGS`.

### 11.4 AppWorld: first full-run attempt (2026-11-29), failure and fix

| Job | Outcome |
|---|---|
| Smoke 29799931 (A100) | completed, exit 0, 13.6 min (its `report.md` was not re-read in this session) |
| Full seed 0, 29802109 (H100) | canary 1.8 min, **adaptation 6 h 24 min** (03:35 to 09:59), `dev_seed` evaluation 10.5 min, then **failed in `dev_seed_official`** after 6 h 38 min (about 1.3k SBU) |
| Baseline 29802111 (H100) | canary, `base_test_normal` (168 tasks, 25 min), then **failed in `base_test_normal_official`** |

**Cause (our bug, not the agents').** `replication/appworld/official_eval.py` called `evaluate_dataset(..., aggregate_only=True)`. In this AppWorld version that returns the bare aggregate dict, which the evaluator then passes to `Metric.build_report`, raising `KeyError: 'aggregate'`. The JSON report had already been written before the crash. The path was not exercised by the stub rehearsals (they used `--partial`, which takes the other branch).
**Fix.** Call `evaluate_dataset(name, dataset, print_report=False)["aggregate"]` (what `appworld evaluate` does). One line, in `official_eval.py` only.
**Test, CPU only, no smoke job:** the fixed wrapper on the real outputs gave baseline test-normal **TGC 19.6 / SGC 5.4** (168 tasks, equal to the JSON the evaluator wrote during the failed job) and the seed playbook on dev (`aw_gt_s0_dev_seed`) **TGC 35.1 / SGC 10.5** (57 tasks). `select_playbook` was rehearsed on the real p30/p60/p90 playbooks with synthetic dev scores (tie keeps the earlier checkpoint, higher score wins): selected the intended checkpoint. Dataset sizes resolve: dev 57, test-normal 168, test-challenge 417. The job scripts were not changed; finished stages are skipped through `.done` markers (canary, adapt, dev_seed; baseline: canary, base_test_normal), so **adaptation is not repeated**. Resume commands (time limits are our estimate: remaining work is 3 dev evaluations, test-normal and test-challenge for the full job, about 3 to 5 h; test-challenge and dev for the baseline, about 1.5 to 2 h): `sbatch --time=08:00:00 --export=ALL,SEED=0 appworld/jobs/full_seed.job` and `sbatch --time=04:00:00 appworld/jobs/baseline.job` (from `replication/`). Not verified by a run: the later stages (checkpoint evals, select, test splits) have only been rehearsed on stubs plus the pieces above.
The two measurements above are Qwen3-8B with our runner; the paper's AppWorld numbers use DeepSeek-V3.1 and are not comparable. Adapted playbook sizes after 30/60/90 training tasks: 26 KB, 43 KB, 56 KB (bytes, not tokens).

### 11.5 GPT-OSS-120B results and the FiNER stall (measured 2026-11-29 and 2026-11-30)

**Formula, 500 train / 300 val / 200 test, 1 epoch, 5 rounds, reasoning `medium`, 8192 output tokens (job 29806223, 9 h 13 min, completed).** Results are preserved in `replication/reports/formula_gpt-oss-120b_n500_s0/` (including `ace_run_files/` with every checkpoint).

| | Ours | Paper (GPT-OSS-120B, Formula) | Difference |
|---|---|---|---|
| Base (empty playbook), test, 200 examples | 64.5 (val 65.3) | 71.5 | **-7.0 points** |
| ACE offline with ground truth, test | 88.0 (best val 91.7 at step 300) | 88.5 | -0.5 |
Final playbook 39,831 tokens / 501 bullets, 56.6M adaptation tokens, 0 curator failures, 8 failed calls. The standard error of a 200-example accuracy is about 3.4 points, so the baseline gap is about two standard errors and the ACE gap is within noise. **Why our baseline is lower is unknown.** Untested candidates: the paper does not state GPT-OSS reasoning effort (we used `medium`), output limit (ours 8192), temperature (0.0 hard-coded), serving stack, or the exact prompt/answer extraction used for the baseline. The ACE gain over the baseline in our run (+23.5) is therefore larger than the paper's (+17.0) because of the lower baseline. No claim is made that either baseline is "wrong".

**FiNER, 1000 train / 500 val / 441 test (job 29806224, cancelled by us at step 526 of 1000 after 34 h 11 min, about 820 SBU of CPU time).**
Base (empty playbook), val: 62.6 (500 examples; paper base 66.6 on test). ACE validation by checkpoint: step 100: 71.1, 200: 74.3, 300: 77.5, 400: 75.7, 500: 77.6 with playbook sizes 17.9k, 34.8k, 50.2k, 64.3k, 78.6k tokens (about 157 tokens/step). **The step-500 validation scored only 458 of 500 examples**, because upstream `evaluate_test_set` silently skips an example whose evaluation raised an error (`if error: print(error); continue`), so its 77.6 is not comparable to the others.
**API retry storm.** 36,314 of the 36,844 server errors (HTTP 500: 33,790; 502: 2,420; 504: 678) occurred during that one validation: about 1,950 errors per hour for 17 hours (17:01 on 29 Nov to 10:36 on 30 Nov, starting 17 minutes after the step-500 playbook was written), with single calls retrying for up to 8,595 s. Earlier validations had 34 to 144 errors and training steps 11 to 28 per 100 steps. Findings: (a) the HTTP 500 body is the proxy's "litellm.InternalServerError ... model group 'gpt-oss-120b' failed" and returns after a median of 5.7 s; (b) HTTP 504 always arrives at 90 s, and no successful call took longer than about 90 s, so the gateway has a hard 90 s limit and a generation that needs longer can never succeed; (c) upstream retries up to 1000 times with 15 to 30 s sleeps and no backoff cap or alert; (d) a direct probe afterwards (20k, 60k, 85k-token prompts, one request each) all succeeded, so it was not a permanent limit. **Cause not established**: it began with the largest prompts so far (about 82k tokens, 16 parallel requests) but a backend outage cannot be ruled out. No behavioural fix was applied.
**Why we stopped.** Full 1000 steps was unreachable (the prompt limit of 122,880 tokens is hit near step 740 at this growth and the time limit was 14 h away); validation had plateaued near 77% since step 300; the next validation would use about 95k-token prompts with the same risk of a stall; and a time-limit kill skips the job's own test stage. Everything validated (checkpoints 100 to 500, `train_results.json`, `val_results.json`, base validation) is backed up in `reports/finer_gpt-oss-120b_n1000_s0/`. Lost: the in-memory playbook after step 500 (steps 501 to 526), none of it validated.
**Failure of our crash handler.** `scancel` did not produce `partial_best_playbook.txt` / `partial_final_playbook.txt` (no traceback in the log). The handler had only been tested with a manual `timeout -s TERM` on a stub; under Slurm cancellation it did not run. Earlier statements that it covers Slurm cancellation and time limits were not verified and should not be relied on. Mitigation (added, see below): `--save_steps`.
**Decision taken (by the user, 2026-11-30): re-validate step 500 on all 500 examples, then choose the best checkpoint by upstream's rule (strictly higher val accuracy wins), then run the test evaluations separately.** This differs from upstream, which would keep the step-500 score as computed. Jobs submitted: 29868309 (full validation of the step-500 playbook, 8 workers) and 29868312 (base test, 441 examples). Best-playbook test is run after the validation result is read, so the checkpoint choice does not depend on the test score.

### 11.6 Llama-3.3-70B on 2 H100: benchmark measurements (job 29805805, 2026-11-29)

Setup: BF16, tensor parallel 2, `--gpu-memory-utilization 0.90`, vLLM 0.19.0 container. Job used its whole 1.5 h limit (about 576 SBU).

| Measured | Value |
|---|---|
| `--max-model-len 131072` | **vLLM refused to start** (not enough KV cache); it reported 103,392 tokens as the maximum |
| Weights | 65.74 GiB per GPU, load 28 s |
| KV cache | 15.78 GiB per GPU, **103,392 tokens**, concurrency 1.00x for one 103k-token request |
| Server start | 140 s |
| Decode, single request | 29.0 tok/s (1k prompt), 27.2 (33k), 25.6 (66k), 24.2 (98k) |
| Prefill | 6.6k tok/s (1k prompt), 6.4k (8k), 6.1k (33k), 5.0k (66k), 4.3k (98k) |
| Largest prompt test (about 103k tokens) | **failed**: read timeout, so the concurrent-request test never ran; cause not investigated (the benchmark client's request timeout is 3600 s, so about an hour of the job was probably spent waiting on that request; unverified) |
| Mini FiNER ACE run (12 steps, 30 val, 1 job sharing the server with a base val run) | 1,012 s wall for both; 0 failed calls; playbook 1,620 tokens after 12 steps (about 135 tokens/step, from 12 steps only); 39 generator, 18 reflector, 12 curator calls with about 310 to 400 output tokens each |
| Accuracy of the mini run | base 72.5 and ACE 70.0 / 65.0 at steps 6 and 12 on 30 val examples; meaningless at this size |

These replace the theoretical estimates in 11.3 (KV pool was estimated at 82 to 95k tokens; measured 103k). **The theoretical hours in 11.3 are too low**: they assumed 120 output tokens per call and a 4.5 call step; the measured calls produce 310 to 400 tokens at about 28 tok/s, giving about 65 s per training step at small context (derived from the mini run's wall time, approximate).

### 11.7 Llama FiNER at 64K: configuration chosen (not submitted)

User choices (2026-11-30): **N_TRAIN 300, reflector rounds 5, validation every 100 steps, full 441-example test set.**

| Setting | Value | Source |
|---|---|---|
| Resources | 2 H100, BF16, `--tensor-parallel-size 2`, `--max-model-len 65536`, utilisation 0.90 | KV pool 103k tokens measured, so one 64k request always fits |
| Prompt limit | about 61k tokens (65,536 minus the 4,096 output limit); the playbook plus about 5k of other text must fit, so the playbook may reach about 55k tokens (about 400 steps at 135/step, about 340 at 160/step) | arithmetic; growth rate uncertain |
| Data | FiNER 300 train steps (file order, first 300 of 1000), 500 val, 441 test; base validation and base test run too | N_TRAIN chosen to leave a margin; the authors use 1000 |
| ACE settings | 1 epoch, 5 rounds (paper; Qwen runs used 3), playbook budget 80,000 as Curator-prompt text only (upstream default; not enforced), temperature 0, `max_tokens` 4096, no pruning, no deduplication | as GPT-OSS |
| Intermediate progress | `--save_steps 10` (playbook saved every 10 steps) | see below |
| Estimated cost (projection, not measured, about ±50%) | about 10 h per seed, about 3.8k SBU at 384 SBU/h | step time 65 s plus prefill growth, plus 4 validations and the test evaluations |
| Queue | `sbatch --test-only` estimated start 2026-12-02 19:23 | dry run |
Submit (from `replication/`; do not use `--export=` for values with spaces):
`SERVE_ARGS="--tensor-parallel-size 2" RUN_ARGS="--no_thinking_flag" TRAIN_ARGS="--file_order --playbook_token_budget 80000 --max_num_rounds 5 --save_steps 10" MAX_MODEL_LEN=65536 TASK=finer MODEL_NAME=llama-3.3-70b MODEL_DIR=/scratch-shared/$USER/ace/models/llama-3.3-70b N_TRAIN=300 N_VAL=500 EVAL_STEPS=100 METHODS=ace RUN_TEST=1 SEED=0 sbatch --export=ALL --gpus=2 --cpus-per-task=32 --time=18:00:00 jobs/compare.job`
The playbook-size risk is real: if growth is above about 160 tokens per step the run could reach the prompt limit before step 300 and stop with an error. The 12-step growth estimate is weak.

### 11.8 Further code and tooling changes (2026-11-30)

| File | Change | Why / effect |
|---|---|---|
| `replication/appworld/official_eval.py` | the one-line fix in 11.4 | queued-job logic otherwise unchanged; no effect on any result already written |
| `replication/run_ace.py` | new `--save_steps` (default: same as `--eval_steps`, i.e. unchanged); the playbook is written every N steps, costing no API calls | the exit handler failed under `scancel` (11.5); a killed run loses at most N steps. **Using 10 in the Llama command is a choice proposed to the user** |
| `replication/best_checkpoint.py` (new) | best-on-val playbook from `train_results.json` and `intermediate_playbooks/`, with upstream's strict-improvement rule | upstream writes `best_playbook.txt` only after the last step |
| `replication/jobs/api_eval.job` (new) | CPU job: test evaluation of the empty playbook and/or the best checkpoint of an existing run; `WHAT=valstep STEP=N` re-validates one checkpoint on the full val split | used for the stopped FiNER run |
| `replication/jobs/compare.job` | after `keep_results`, the small checkpoint files of each method (`ace_run_*` without per-call logs) are copied to `reports/<run>/<method>_ace_run_files/` | `keep_results` excludes `ace_run_*`, so checkpoints lived only on scratch (deleted after 14 days) |
| `replication/jobs/env.sh` | not touched | |

### 11.9 Bounded API retries, partial-score flags, backups (2026-11-30, afternoon)

**Bounded retries (user decisions: 8 attempts, raise and flag).** `replication/api_llm.py`: transient errors (HTTP 5xx, 429, timeouts, connection errors) are retried inside our client with exponential backoff 10, 20, 40, 80, 120, 120, 120 s (cap 120 s, jitter 0.75 to 1.25, a numeric `Retry-After` is honoured up to the cap), at most 8 attempts per call (about 8.5 minutes of waiting). Other 4xx (400/401/422) are raised immediately and unchanged. When attempts run out the client raises `ApiUnavailable`, whose text avoids every phrase upstream `llm.py` retries on, so upstream raises it instead of running its own 1000-retry loop. Upstream files are not edited. New flags (UvA provider only): `--api_max_attempts 8`, `--api_backoff_base 10`, `--api_backoff_cap 120`. Every failed attempt is logged to `api_usage.jsonl` (with `attempt`), a final `gave_up` row on exhaustion, successes record `attempts`.
Consequence to keep in mind: **in training an exhausted call stops the run** (checkpoints are written every `--save_steps`); **in a validation or test evaluation upstream drops the example from the score**. This is why scores are now flagged:
- `run_ace eval` prints a warning and stores `unscored` (requested minus scored) in `summary.json`.
- `summarize.py`: `val_curve` entries carry `scored`, and the results table prints `WARNING partial score, ...` for any validation or test score that did not cover all requested examples. (Not applicable to the stopped FiNER run's training validation, which has no `summary.json`; its 458-of-500 is documented in 11.5.)
Tested against a local stub server with a fake key (never the real API): 2 transient failures then success (waits 8.5 s and 24.7 s); a dead API gives up after exactly 8 attempts (541 s of waiting with jitter) with a message that upstream does not retry; HTTP 422 raised immediately with no retry; upstream `timed_llm_call` raised `ApiUnavailable` in 0.01 s instead of looping; the fake key does not appear in the log; an end-to-end `eval` with unrecoverable failures printed the warning and wrote `unscored` and the table warning. **Not tested against the real API** (the UvA outage that motivated this cannot be reproduced on demand). The running FiNER re-validation job started before this change and still uses upstream's 1000-retry loop.
**Local runs unchanged:** old (`3f24ea9`) versus new `run_ace` on a deterministic stub, Formula ACE, FiNER append, Formula rewrite and a frozen eval: 4 runs, summaries and playbooks identical apart from the two additive keys (`unscored`, `scored`).
**Hypothesis, not tested:** during the re-validation of step 500 the log shows many HTTP 504s (118 of the first 345 failed attempts), which arrive at the gateway's 90 s limit. A generation that needs longer than 90 s can never succeed on that attempt, and the retry produces a new generation, so examples with long reasoning may be systematically retried until a shorter one succeeds. If true, scores at very large prompts are biased towards examples and answers that finish quickly. This needs a check of reasoning-token counts against latency before the large-playbook scores are interpreted.

**GPT-OSS FiNER evaluations (job 29868312 completed; 29868309 running at the time of writing).** Base (empty playbook), **test, all 441 examples scored: 58.2%** (paper base 66.6; 8.4 points lower, the same direction and size as Formula's 7.0 points). Base val was 62.6. The step-500 full re-validation was at 150 of 500 after about 55 minutes with 8 workers; the best-checkpoint decision and the best-playbook test wait for it (upstream rule, strictly higher val accuracy wins; step 300 scored 77.45 on all 500, step 500 scored 77.62 on 458).

**Llama 64K job.** Submitted by the user as 29869459 (`sbatch --export=ALL --gpus=2 --cpus-per-task=32 --time=18:00:00 jobs/compare.job`), pending on `gpu_h100`. By `compare.job` design with the 11.7 environment variables it runs: base (empty playbook) validation on 500 and test on all 441; ACE training 300 steps with validation every 100 steps (5 rounds, file order, playbook checkpoint every 10 steps); the best-on-validation playbook on all 441 test examples; small files and checkpoints copied to `reports/`. The environment variables are not visible to us before the job starts, so the saved `run_config.json` and `summary.json` `args` of the finished run are the authority for what it used.

**Backups (`~/ace_backups/`, not in git).** Job 29868978 (first attempt) failed: `tar` exited 1 with "file changed as we read it" because the evaluation jobs were still writing into the folder, and `set -e` aborted the remaining archives; its GPT-OSS archive (347 MB) was taken while files were changing and **must be redone after the FiNER evaluation jobs finish**. Qwen archive 29869559 (Formula and FiNER Qwen3-8B results and the smoke test) and AppWorld archive 29871274 were running or submitted at the time of writing; integrity checks (`gzip -t`) and checksums are part of those jobs and are verified before anything is called complete. Lesson recorded: archive scripts must tolerate tar's exit status 1 and exclude folders that jobs are still writing.

### 11.10 GPT-OSS FiNER: corrected validation and checkpoint choice (2026-11-30, evening)

Job 29868309 (re-validation of the step-500 playbook on all 500 validation examples, 8 workers, old 1000-retry loop) completed in 2 h 00 min: **76.65% (500 of 500 scored, 0 without answer)**, against the 77.62% originally recorded on 458 of 500. 364 failed attempts (HTTP 504: 262, 502: 102) were retried before all 500 succeeded.

| Checkpoint | Validation accuracy (all 500 scored) | Playbook tokens |
|---|---|---|
| step 100 | 71.10 | 17.9k |
| step 200 | 74.30 | 34.8k |
| step 300 | **77.45** | 50.2k |
| step 400 | 75.65 | 64.3k |
| step 500 (re-validated) | 76.65 | 78.6k |

Upstream's rule (strictly higher validation accuracy wins) therefore selects **step 300**. Using the original step-500 number would have selected step 500, which is why `best_checkpoint.py` alone must not be used for this run. `jobs/api_eval.job` gained `CHECKPOINT_STEP=<n>` (test that checkpoint explicitly; records the choice in `best_checkpoint.json`). The choice was made from validation scores only, before any test score of the ACE playbook exists. Differences between steps 300, 400 and 500 (about 1 point) are smaller than the noise of 500 examples (standard error about 1.9 points), so "step 300 is best" is a rule outcome, not evidence that it is truly better.
**Result (job 29893975, completed in 46 min, 441 of 441 scored, `unscored` 0): the step-300 playbook scores 72.51% on the FiNER test (entity level), 166 of 441 examples fully correct (37.6%)**, against 58.22% (103 of 441, 23.4%) for the empty playbook, i.e. +14.3 points. This was the first real-API run with the bounded retries: 123 failed attempts (HTTP 502: 97, 504: 26) were retried and **all recovered; none was given up**; one call took 1,028 s counting its retries; the largest prompt was 52k tokens. The paper's GPT-OSS FiNER numbers (read earlier from the table text, column identification inferred): base 66.6, ACE offline with ground truth 73.8; ours is 1.3 points below the ACE figure, with a baseline 8.4 points lower. One run, one seed; the standard error is about 1.2 points, so the ACE gap is within noise. The playbook was selected before any test score existed (validation scores only). The step-300 playbook has about 50k tokens, i.e. it was never allowed to reach the 1000 training steps the authors used (we trained 300 effective steps for this checkpoint), so this is not the authors' full adaptation budget.

Backups checked: the Qwen (339 MB) and AppWorld (144 MB and 5 MB) archives completed with `tar` exit 0 and `gzip -t` passing. The GPT-OSS archive from the first attempt is incomplete by construction and will be redone after the step-300 test finishes.

## 12. Verification of the test sets and the scoring procedure (2026-11-30, evening; read-only audit, nothing rerun)

Sources: the data files and `sample_config.json`, `eval/finance/data_processor.py`, `utils.py`, `ace/ace.py`, `eval/finance/run.py` (pinned upstream), every saved `summary.json` in `replication/reports/`, and the paper's HTML text (arXiv 2510.04618, fetched 2026-11-30).

### 12.1 What the test sets are (measured)

| Task | Split file (from upstream `sample_config.json`) | Rows | Unique contexts | Overlap with train / val |
|---|---|---|---|---|
| FiNER | `finer_test_subset_006_seed42.jsonl` | **441** | 441 | none / none |
| FiNER | `finer_train_batched_1000_samples.jsonl` | 1000 | 995 (5 duplicate rows) | 1 context shared with val |
| FiNER | `finer_val_batched_500_samples.jsonl` | 500 | 499 | |
| Formula | `formula_test.jsonl` | 200 | 200 | none / none |
| Formula | `formula_train_subset_500.jsonl` / `formula_val_subset_300.jsonl` | 500 / 300 | all unique | none |

Every FiNER row asks for exactly **4 entities** (1764 in the test set). The 441 is simply the number of lines in the authors' file; we did not choose or subsample it. We always evaluate the whole file (`--n` unset); `load_split` shuffles the rows by seed, which cannot change an accuracy at temperature 0. No train/test leakage was found. The one duplicate context across train and val is negligible.

### 12.2 Where the 441 (and the other splits) were used

| Evaluation | Split and size actually used |
|---|---|
| Qwen3-8B FiNER, E1 to E4, seeds 0 to 2: final score | **test, all 441**, every condition and seed (including the E4 rerun of seed 0) |
| Qwen3-8B FiNER: baseline and checkpoint selection | validation: a **seeded random 200 of the 500** (different subset per seed); training used 100 of 1000 (seeded shuffle) |
| Qwen3-8B Formula, seeds 0 to 2 (H100 and A100 reruns) | test, all 200; validation, all 300; training, a seeded 200 of 500 |
| GPT-OSS-120B FiNER | baseline test **all 441** (done); validation **all 500**; training in file order, planned 1000, stopped at step 526; the step-300 ACE test (441) is not run yet |
| GPT-OSS-120B Formula | test all 200; validation all 300; training all 500 in file order |
| Llama-3.3-70B benchmark (mini run) | validation, first 30 of a seeded shuffle of 500; 12 training steps. Not a result |
| Llama FiNER 64K (queued) | by design: validation 500, **test all 441**, 300 training steps in file order |
| Smoke tests and the 5/5 API checks | 5 to 6 validation examples. Not results |

So the same 441 examples were used for every FiNER test score, and the same 200 for every Formula test score. FiNER validation sets differ between our Qwen runs (200, per seed) and our GPT-OSS runs (500), so validation numbers are not comparable across those two models.

### 12.3 How scoring works (read from the code), and a point that matters

- Both tasks use upstream's `DataProcessor` through upstream's `evaluate_test_set`. Our runner calls these unchanged; we added no scoring code. The generator prompt, answer extraction (`extract_answer`: JSON `final_answer`, else `Finish[...]`, else regex) and temperature 0.0 are upstream's.
- **Formula:** correct if `float(prediction) == float(target)` after removing commas (exact equality, no tolerance); otherwise string equality. Accuracy = correct / scored examples.
- **FiNER has two different numbers.** The `accuracy` we (and upstream's logs) report is **per entity**: correct entities / total entities over all scored examples. The `correct`/`total` fields count examples whose 4 entities are **all** right. On our results: GPT-OSS FiNER base test is **58.2% by entity but only 103 of 441 = 23.4% by example**; Qwen3-8B FiNER base test (seed 0) is 50.5% by entity and 17.7% by example. All FiNER figures in our tables and in the paper comparison are the entity-level number.
- `eval()` is applied to the model's text and the target when scoring FiNER entities (upstream behaviour); an answer that cannot be parsed simply does not match.
- Examples whose model call raised an error are skipped by upstream's loop, not counted as wrong, so a score can cover fewer examples than requested. Since 2026-11-30 our runner records `unscored` and warns (11.9). All 441 and 200 test scores in this report cover every requested example (`requested` equals `total` in every test `summary.json` checked).

### 12.4 Does our evaluation exactly match the authors'? What is unverified

| Item | Status |
|---|---|
| Test file and scoring code | **Identical to the pinned upstream repository** (same files, same functions). Whether the paper's tables were produced from these exact files is **not verified** |
| How the 441-example FiNER test file was made | **Unknown.** The file name suggests a seeded subset (seed 42) of a larger test set; neither the repository nor the paper (which says only "all datasets follow the original train/validation/test splits") describes it. The paper does not state a FiNER test size |
| Metric | The paper says accuracy is "the proportion of predicted answers that exactly match the ground truth". For FiNER the repository computes it per entity; the paper's scale (base 62 to 74) fits the entity-level number, not our 17 to 23% example-level one, so entity-level is probably right, but the paper does not say so explicitly |
| Base-model prompt | The paper says the base LLM is evaluated "using the default prompts provided by dataset authors". Our base is upstream's ACE Generator prompt with an empty playbook. If the authors' base used a different prompt, **this could explain part of our 7 to 8 point baseline gap** on GPT-OSS (Formula 64.5 vs 71.5, FiNER 58.2 vs 66.6). Untested |
| Deduplication | The paper has a deduplication-threshold ablation on FiNER, so some authors' FiNER runs may have used the bulletpoint analyzer. Upstream's default is off and ours is off. Whether the main-table FiNER numbers used it is unknown |
| Paper table identification | Which paper column is FiNER vs Formula was inferred earlier from the column order in Table 2; the GPT-OSS and GPT-5.1 table text also lists FiNER before Formula, consistent with that |
| Offline protocol | Upstream (and the paper) pick the best playbook on validation and test it once; we do the same with a separate frozen `eval` instead of upstream's in-run test. Same selection rule (strictly higher validation accuracy), same temperature 0; no known difference |
| Validation sets | Authors' `*_val_*` files as given, but our Qwen runs used a seeded 200 of the 500 FiNER validation examples |
| Test size vs noise | A 441-example FiNER test has 1764 entities (standard error about 1.2 points if entities were independent, which they are not within an example); a 200-example Formula test has a standard error of about 2.3 to 3.4 points. Differences of one or two points are not meaningful |

Conclusion: our evaluation matches the **repository** exactly, and therefore the authors' code path, but we cannot show that it matches the **paper's tables**: the origin of the 441-example subset, the base-model prompt and possible deduplication are undocumented.

## 13. GPT-OSS-120B on AppWorld through the UvA API (prepared 2026-11-30; smoke test not yet run, nothing submitted)

Scope: baseline (official ReAct, no playbook) and offline ACE with ground truth. No online adaptation, no no-GT variant. Reuses the AppWorld pipeline of section 9 unchanged; the model is the hosted API instead of a local vLLM server.

### 13.1 What was added (new files only; nothing the queued Qwen jobs read was edited)

| File | Purpose |
|---|---|
| `replication/appworld/run_appworld_uva.py` | Wrapper: reads the key inside Python (`~/.config/ace/uva.env`, refused if other users can read it, or `UVA_API_KEY`), sets `OPENAI_API_KEY` for this process only and `LOCAL_VLLM_URL` to the API address (the name `runtime.configure_environment` already reads), sets defaults for the variables below, then calls the unchanged `run_appworld.main()`. Worker processes inherit the environment. |
| `configs/lib_uva.libsonnet`, `uva_react_baseline.jsonnet`, `uva_ace_adapt_gt.jsonnet`, `uva_ace_eval.jsonnet` | Copies of the Qwen configs; checked to differ only in the imported library (and one comment). |
| `api_stats.py` | Per run: calls, failures, latency (mean, p95, max, calls over 80 s), prompt/completion/reasoning tokens, cut-offs, empty replies, trims; `--scan-key` counts output files containing the key (in memory, never printed). |
| `jobs/uva_common.sh`, `uva_smoke.job`, `uva_baseline.job`, `uva_full_seed.job` | CPU jobs (`genoa`, 8 to 12 cores, no GPU) mirroring the Qwen jobs, including finished-stage markers, `--resume` and the 15-minute TERM warning. `common.sh` is sourced, not changed. |

Not changed and still used as is: `run_appworld.py`, `runtime.py` (context guard, event log), `agents.py`, `report.py`, `official_eval.py`, `select_playbook.py`. Verified unchanged against the commit for all of them, `common.sh`, `full_seed.job`, `baseline.job`, `lib.libsonnet`, the three Qwen configs and `jobs/env.sh`.
Latent issue noticed and left alone (the queued jobs read that file): `report.py --official` still passes `aggregate_only=True`, the same bug fixed in `official_eval.py`. No job uses `--official`.

### 13.2 Settings (user decisions 2026-11-30; the paper states none of them for AppWorld with GPT-OSS)

| Setting | Value | Notes |
|---|---|---|
| Model / endpoint | `gpt-oss-120b`, `https://llmproxy.uva.nl/v1`; Generator = Reflector = Curator | as the other GPT-OSS runs |
| Reasoning effort | **medium** | chosen for consistency with the Formula and FiNER runs (an earlier answer, low, was withdrawn); sent as `extra_body.reasoning_effort` because upstream `non_cached_chat_completion` does not forward `reasoning_effort` as a parameter |
| Output limit | 8192 tokens per call | reasoning tokens count toward it; the Qwen runs used 4096 |
| Temperature, stop list, steps | 0, the authors' stop list, `max_steps` 40 | unchanged |
| Context limit used by our guard | 120,000 tokens | API window 131,072; our token estimate uses Qwen's tokenizer, so about 8% margin. Real prompt sizes are recorded from the API's `usage` |
| Retries | 8 retries, 30 s apart, then the step counts as failed | upstream's loop has a fixed sleep and retries every error, including a context 422; the existing guard aborts a run after 20 consecutive failed calls. Differs from the bounded exponential backoff of `api_llm.py` (FiNER/Formula), because upstream's AppWorld generator is not edited |
| Parallel tasks in evaluation | 8 | Qwen used 16 on one GPU; adaptation is always one task at a time |
| Cache | off | as the Qwen runs |
| Seeds | 0 | file order for seed 0 |

Differences from the Qwen runs that affect comparisons: Qwen had a 32K window and its guard trimmed 779 of about 8,000 adaptation calls (measured); at 120K trimming should be rare, so adaptation prompts will be longer and unrelated to the Qwen trimming behaviour. Qwen thinking was off; GPT-OSS always reasons. Whether the authors used these settings, or any reasoning effort, is unknown (section 10.6).

### 13.3 Checks done (no real AppWorld run with the API yet)

- **Real API, 4 calls through the pipeline's own `LiteLLMGenerator`:** the config block loads, the stop list and `extra_body.reasoning_effort` are accepted, replies have a Python code block and a separate `reasoning_content`, `usage` reports reasoning tokens. A trivial prompt took 2.3 s (low) and 3.0 s (medium). litellm has no price data for the model (cosmetic: cost stays 0). Only the assistant `content` is appended to the conversation, so reasoning text is never sent back.
- **Plumbing on the stub server with a fake key:** adaptation, baseline and 2-process evaluation all exited 0; `run_config.json` shows medium, 8192, 8 retries of 30 s, context 120000 and the model name; `report --gate` passed; the key scan found 0 of 166 files; a planted key was found (positive control). Not covered: real model behaviour, the 90 s gateway limit, real prompt sizes, real runtimes.

### 13.4 Estimates before the smoke test (projections, not measurements; replace them with the smoke numbers)

Inputs measured on the Qwen3-8B runs (event logs): adaptation, 90 tasks: 8,000 calls, 170M prompt tokens, 1.8M completion tokens, 2.3 s per call; baseline test-normal, 168 tasks: 26.3 calls per task, 8.9k prompt tokens per call, 39.5M prompt tokens in total; ACE evaluation, dev, 57 tasks: 18.5 calls per task, 13.0k prompt tokens per call. GPT-OSS latency assumption: 6 to 25 s per call, central 12 s (our FiNER runs: median 8.8 s below 20k prompt tokens, 24 s at 20 to 40k; AppWorld prompts average 9k to 21k).

| Work | Calls | Prompt tokens | Wall time (8 parallel for evaluation) | CPU cost |
|---|---|---|---|---|
| Baseline: test-normal 168 + test-challenge 417 + dev 57 tasks | about 17k | about 150M | about 7 h (4 to 12) | about 0.2k SBU |
| ACE adaptation, 90 train tasks, one at a time | about 8k | about 170M (more if trimming disappears) | about 27 h (13 to 55) | about 0.7k SBU |
| ACE dev checkpoints (4 x 57 tasks) + test-normal + test-challenge | about 15k | about 200 to 250M | about 6 h (3.5 to 10) | about 0.2k SBU |
| **Total, one seed** | **about 40k** | **about 520 to 570M** | **baseline about 7 h; ACE job about 35 to 45 h** | **about 1.1k SBU (0.6 to 2.5k)** |

CPU billing: the `genoa` weight is 1 SBU per core-hour (measured: 24 cores billed 24); a request for 12 cores and 48 GB is billed by the larger of cores and memory, about 12 to 27 SBU per hour, to be confirmed from the smoke job's `sacct`. Completion tokens are the largest unknown: Qwen produced 115 to 225 per call, GPT-OSS with medium reasoning produced about 900 per call on FiNER, so perhaps 30 to 40M in total. The UvA API's usage quota is unknown; about 550M prompt tokens plus about 35M completion tokens would be the largest use so far.
Risks: the API gateway cuts calls at 90 s (a 504 retry produces a new generation, so scores may be biased towards fast-finishing steps; untested); a 5xx outage costs up to 4 minutes per failed call and stops the run after 20 consecutive failures; a failed or empty generator call wastes a step and is counted in the report, not hidden. Adaptation cannot be parallelised (one shared playbook), so it sets the wall time; `uva_full_seed.job` has a 96 h limit (partition maximum 5 days) and resumes after a time-out.

### 13.5 Commands (nothing submitted yet)

Smoke test (CPU, 2.5 h limit, 3 train + 3 dev tasks, about 500 API calls and at most 45 SBU): `cd ~/ir2-ACE/replication && sbatch appworld/jobs/uva_smoke.job`. Its results go to `replication/appworld/reports/uva_smoke_<jobid>/` (`report.md`, `api_stats.txt` with the key scan, `sacct.txt`). **Then** (after the smoke numbers are read and the time limits checked): `sbatch appworld/jobs/uva_baseline.job` and `sbatch --export=ALL,SEED=0 appworld/jobs/uva_full_seed.job`. Both can run at the same time (8 + 8 parallel API calls).

### 13.6 Smoke test result (job 29895232, 2026-11-30, CPU, 8 min 22 s) and a bug found in it

3 train + 3 dev tasks, 5 runs, all finished, **0 failed calls, 0 context overflows, 0 trims, 0 replies cut off at the token limit, 0 empty replies, 0 calls over 80 s**. Key scan: **0 of 415 files contain the key**. Billing: 24 SBU per hour (24 cores billed for a request of 8 cores and 32 GB; memory drives it), so the test cost about 3.3 SBU.

| Run | Tasks | Success (not an accuracy estimate, 3 tasks) | Calls per task | Latency mean / p95 / max (s) | Prompt tokens mean / max | Reasoning share of completion tokens | Seconds per task |
|---|---|---|---|---|---|---|---|
| Baseline, train | 3 | 2 | 13.7 | 4.6 / 8.6 / 38 | 5.5k / 8.4k | 43% | 68 |
| Baseline, dev | 3 | 1 | 13.7 | 4.3 / 8.8 / 36 | 6.0k / 8.1k | 58% | 66 |
| ACE eval, seed playbook, dev | 3 | 3 | 12.0 | 4.2 / 7.9 / 35 | 10.7k / 12.5k | 47% | 56 |
| ACE eval, adapted playbook (after 3 tasks), dev | 3 | 1 | 11.3 | 4.5 / 6.8 / 36 | 11.2k / 13.8k | 40% | 57 |
| ACE adaptation with GT, train | 3 | 3 | 13.7 (plus 3 reflector, 3 curator) | 6.2 / 19 / 25 | 10.5k / 15.1k | 50% | 88 |

Playbook after 3 adaptation tasks: 21 bullets, 1,095 tokens, 3 of 3 curator updates applied. Our token estimate (Qwen tokenizer) was within about 2% of the API's `usage` (worst case 2.2%), so the 120K guard leaves a large margin.
**Bug found:** the smoke log says `context=32768`, not the documented 120,000. `env.sh` (sourced by `common.sh`) already exports `MAX_MODEL_LEN=32768` for the Qwen jobs, and my `${MAX_MODEL_LEN:-120000}` kept it. Prompts never exceeded 15k tokens, so no trim was possible and the smoke results are unaffected, but the full jobs would have used a 32K guard. **Fixed** in `uva_common.sh` (now `export MAX_MODEL_LEN=${UVA_MAX_MODEL_LEN:-120000}`; verified by sourcing it: 120000). The smoke test did not exercise the 120K setting itself.
**Interpretation limits:** only 3 tasks per run, chosen by stride; the success counts say nothing about accuracy. Latency was measured with 4 runs in parallel. The 90 s gateway limit was never approached (max 38 s), but FiNER's problem appeared only at 80k-token prompts, which AppWorld at this stage does not reach.

**Revised projection for one seed (replaces the 13.4 numbers; still not measured at full size).** Per task: baseline about 66 s, evaluation with playbook about 57 s, adaptation about 88 s for a task solved at the first attempt (harder tasks need up to 5 attempts, each with a reflector and a curator call; Qwen needed 291 attempts for 90 tasks). Playbooks grow, so later prompts will be larger than the smoke test's 11k.

| Work | Tasks | Wall time | Notes |
|---|---|---|---|
| Baseline: test-normal 168 + test-challenge 417 + dev 57 | 642, 8 in parallel | about 1.5 to 3 h | at 66 s per task; allow for slower or longer tasks |
| ACE adaptation, one at a time | 90 | about 2.5 to 8 h | 88 s per task if solved at once; up to about 3x with retries and larger prompts |
| ACE dev checkpoints 4 x 57 + test-normal 168 + test-challenge 417 | 813, 8 in parallel | about 2 to 4 h | |
| Prompt tokens, one seed, all stages | | about 150 to 300M | below the earlier 520 to 570M, because GPT-OSS needed about 14 calls per task against Qwen's 26 |
| CPU cost | | about 0.3 to 0.8k SBU | at 24 SBU per hour; the baseline job and the ACE job together run about 10 to 16 h in total |

The job limits already written (baseline 24 h, ACE 96 h) are far above this; they could be reduced to about 8 h and 24 h without risk, but longer limits cost nothing unless used.

### 13.7 Second settings bug, first launch cancelled and restarted (2026-12-01)

The first launch of the full GPT-OSS jobs (29948167 baseline, 29948168 ACE, submitted by the user at about 15:55) logged `context=120000` (the 13.6 fix worked) but **`nproc=16`, not the chosen 8**: `common.sh` already sets `NPROC=${NPROC:-16}` for the Qwen jobs and my `${NPROC:-8}` kept it. Same cause as the context bug. Fixed in `uva_common.sh` (`export NPROC=${UVA_NPROC:-8}`); sourcing it now prints NPROC=8, MAX_MODEL_LEN=120000, REASONING_EFFORT=medium, GEN_MAX_TOKENS=8192, API_MAX_RETRIES=8, API_RETRY_SECONDS=30 (all verified). User decision: restart both with 8. The two jobs were cancelled after 11 min (only the canary had finished, with 16 parallel tasks in the baseline's first stage and one-at-a-time adaptation in the other; no stage marker beyond `canary`), and resubmitted as **29948629 (baseline) and 29948634 (ACE with GT, seed 0)**. Because the work folders are shared and `--resume` skips finished tasks, tasks the first launch had already completed in `test_normal` (baseline) and the first adaptation tasks (ACE) are kept; those were produced under 16-way parallelism for the baseline and are unaffected in content (parallelism does not change a task's prompts), but their latencies are not comparable. Lesson: every setting my wrapper forces must be checked by printing it after sourcing `common.sh`; this is now done for all six.
Billing correction: the jobs are billed **48 SBU per hour each** (memory request of 48 GB drives it; AllocTRES billing=48), not 24, so the two jobs together run at 96 SBU per hour. Projected total for one seed (baseline about 1.5 to 3 h, ACE job about 7 to 15 h): about 0.5 to 1k SBU. A smaller `--mem` would lower it; not changed.

### 13.8 Results of the full GPT-OSS-120B AppWorld runs and what is wrong with them (2026-12-02)

Jobs 29948629 (baseline, 4 h 26 min) and 29948634 (ACE with ground truth, seed 0, 13 h 37 min) completed with exit 0; billing 48 SBU per hour each, so about 0.21k + 0.65k = **0.87k SBU**. Official AppWorld TGC / SGC (percent). The paper's DeepSeek-V3.1 numbers are given for orientation only (a different model; ReAct 63.7, ReAct+ACE 76.2 TGC on test-normal).

| Split | Tasks | GPT-OSS baseline | GPT-OSS ACE+GT (selected p90) | Qwen3-8B baseline | Qwen3-8B ACE+GT (selected = seed playbook) |
|---|---|---|---|---|---|
| test-normal | 168 | **26.8 / 8.9** (16 tasks never run, see below) | **57.1 / 44.6** | 19.6 / 5.4 | 26.8 / 10.7 |
| test-challenge | 417 | 16.3 / 5.8 | **41.5 / 20.9** | 10.1 / 3.6 | 11.3 / 3.6 |
| dev | 57 | 31.6 / 21.1 | seed 66.7, p30 66.7, p60 71.9, **p90 75.4** | 24.6 / 5.3 | seed 35.1, p30 24.6, p60 24.6, p90 29.8 |

Checkpoint selection (highest dev TGC, ties keep the earlier): GPT-OSS selected **p90** (75.4 on dev), after 90 adaptation tasks; Qwen selected the **initial seed playbook**. Selection used dev only, before any test result existed.

**Problem 1: 16 GPT-OSS baseline test-normal tasks were never run (the number above is a lower bound).** Cause, found from the event files: the first launch ran the baseline with 16 processes and was cancelled after 11 minutes; the restart (13.7) used 8 processes. `--resume` counts finished tasks per process file (`events_p<i>.jsonl`) and skips that many of the *new* chunk's first tasks, which is only correct if the chunking is unchanged. With 16 then 8 processes it skipped tasks that had not been run, and the 31 tasks finished by processes 8 to 15 were not skipped (52 tasks have more than one recorded run). 147 of the 168 tasks have a recorded result; `official_eval` filled 16 tasks with empty runs (scored as failed, recorded in the result file: `tasks_without_output_scored_as_failed 16`); the difference to 21 tasks without an event record (5) is unexplained. test-challenge and dev were started fresh and are unaffected; the ACE job's adaptation ran with one process in both launches, its evaluations only started after the restart, and all its results have 0 filled tasks. **This was caused by my restart decision and is not an API or AppWorld problem.** Proposed remedy (not done, needs a decision): run only the 16 missing tasks in a new experiment folder and report the corrected score; the original number is kept.

**Problem 2: Qwen3-8B ACE did not improve over the seed playbook on dev**, so the selected playbook is the 8-bullet seed playbook, and its test rows measure the seed playbook with the ACE prompt (26.8 vs baseline 19.6), not adaptation. All three adapted Qwen checkpoints scored below the seed on dev.

**API health (from `api_stats.txt`; key scan: 0 files containing the key in 16,701 and 23,941 files).** 0 failed calls, 0 context overflows, **0 prompts trimmed** by the 120K guard in all runs. Largest prompt 80.7k tokens (adaptation), 61k (test-challenge with the p90 playbook). Latency: mean 5.8 to 7.4 s with no playbook, 11 to 13 s with the adapted playbook; slowest calls 193 s to 523 s including upstream's retries (169 calls over 80 s in test-challenge); the 90 s gateway limit therefore did bite, and upstream's retry loop recovered every call (no call was given up). **Empty replies:** 94 of 7,633 calls in ACE test-challenge, 49 of 2,173 in test-normal, 15 of 580 in dev-p90 (about 1 to 3%, rising with playbook size), against 0 to 1 without a playbook; cut off at the token limit 8 to 15 per run. An empty reply wastes a step; the cause (reasoning eating the 8192 budget, or a gateway cut) was not investigated.
Adaptation (90 tasks, one at a time): 1,759 generator calls (19.5 per task), 51.7M prompt tokens, 1.29M completion tokens; the playbook after 90 tasks is larger than Qwen's (see `uva_full_s0` reports). Total prompt tokens, one seed, all stages: about 550M for ACE and about 100M for the baseline, within the earlier estimate (150 to 300M was too low for the ACE job because the adapted playbook makes every later prompt 3 to 4 times longer: 11k tokens with the seed playbook, 43k with p90). The GPT-OSS adapted playbook after 90 tasks is 34.1k tokens / 485 bullets (126 of 127 curator updates applied, 38 reflections needed a retry); Qwen's was 12.1k tokens / 240 bullets (155 applied, 6 rejected as invalid JSON).

**Reading these numbers.** One seed, one run each, no confidence intervals; the standard error of a 168-task TGC is about 3.5 points and of a 417-task TGC about 2.4. GPT-OSS ACE is far above the GPT-OSS baseline on both test splits (+30 and +25 TGC), a much larger gain than the paper reports for DeepSeek (+12.5 on test-normal); the baseline is lower than the paper's ReAct number (63.7, different model). We do not claim a reason for either difference.

### 13.8a Repair of the GPT-OSS baseline test-normal (decisions by the user, 2026-12-02; job 30019851 submitted, result pending)

Scope grew from 16 to **21 tasks**: besides the 16 that never started (no model-call log, no event), 5 tasks (`042a9fc_2`, `0de03ea_2`, `2d9f728_2`, `83a7951_2`, `d194965_1`) had 4 to 20 model calls and none reached `complete_task`; they were cut off when the first launch was cancelled and the resume skipped them. The user chose "run all 21". `jobs/uva_baseline_fix21.job` (ids in `jobs/uva_baseline_missing21_ids.txt`): runs exactly those 21 tasks in a new experiment folder `aw_uva_base_test_normal_rerun21` with the same settings (log shows `effort=medium max_tokens=8192 retries=8x30s context=120000 nproc=8`), then builds `aw_uva_base_test_normal_corrected` = the 147 clean original task folders + the 21 reruns (copies; the originals and their `official_test_normal.json` are untouched) and runs AppWorld's official evaluation on it. Method check before submitting: a copied folder of Qwen dev outputs evaluates to the identical score (24.6 / 5.3). **Both numbers will be reported: original (26.8 / 8.9, 21 tasks effectively failed) and corrected.** The 147 clean tasks ran under the 16-process or 8-process launch; parallelism does not change a task's prompts, so mixing them is not expected to matter, but their latencies differ. The corrected number is not independent evidence of better behaviour; it only removes an execution error.

### 13.8b Repair result (job 30019851, 2026-12-02, 23 min, completed exit 0, about 9 SBU)

The 21 tasks were rerun with the identical settings: 406 calls, **0 failed, 0 context overflows, 0 trims, 0 empty replies, 0 cut off**, largest prompt 13.3k tokens, 2 calls over 80 s (max 97 s); 4 of the 21 tasks succeeded. Key scan: 0 of 20,958 files contain the key. The corrected folder (147 clean originals + 21 reruns, 168 tasks, 0 filled) scores **TGC 29.2 / SGC 10.7** under AppWorld's official evaluation, against the original **26.8 / 8.9**. The original files are unchanged. Corrected GPT-OSS baseline test-normal: 29.2 / 10.7; GPT-OSS ACE (p90): 57.1 / 44.6, so the test-normal gain is +27.9 TGC, not +30.3. Test-challenge, dev and all ACE numbers were not affected.

### 13.9 Llama-3.3-70B FiNER, 64K, 2 x H100: results (job 29869459, 2026-12-01/02, 6 h 46 min, about 2.6k SBU at 384 SBU/h; completed exit 0)

Saved config confirms: `--max-model-len 65536`, `--tensor-parallel-size 2`, 300 train steps in file order, 500 val, 441 test, 5 rounds, playbook budget 80000 (hint), `save_steps 10`, `eval_steps 100`, `--no_thinking_flag`. All scores cover every requested example (500/500, 441/441), 0 failed calls, 0 curator failures.

| | Ours | Paper (Llama-3.3-70B, FiNER) |
|---|---|---|
| Base, val / test (entity level) | 64.5 / **62.9** | 62.5 |
| ACE with ground truth, test (best on val = step 300) | **66.3** (123 of 441 examples fully correct, base 116) | 64.9 |
| Validation by checkpoint | step 100: 66.9, step 200: 66.2, step 300: **69.35** | |

The ACE test gain is +3.4 points (standard error about 1.2), the paper's +2.4; the baseline matches the paper's within 0.4, unlike the two GPT-OSS baselines. Playbook of the selected checkpoint: 49,859 tokens, 795 bullets (about 166 tokens per step); training accuracy before/after the Curator: 34.7% / 43.0%. Tokens: adaptation generator 926 calls, 25.0M prompt tokens; evaluation 1,500 calls, 52.5M; reflector 430 calls; curator 300 calls. **Not the authors' budget:** 300 of 1000 steps; the last checkpoint was the best (validation 66.9, 66.2, 69.35, not monotone). The 64K window was not reached: measured largest prompts were 52.6k tokens (test evaluation) and 50.9k (Curator), which fit under the 61k prompt limit with about 8k to spare, so about 50 more steps of growth would have been the end of the margin; 1000 steps would not fit at 64K (growth measured at 166 tokens per step, above the 135 estimated in 11.7). Runtime 6 h 46 min against the projected 10 h; SBU 2.6k against the projected 3.8k. One seed.

## 14. Qwen3-8B AppWorld: evaluation of the adapted (p90) playbook on the test splits (requested 2026-12-04; job submitted, result pending)

**Why.** Dev selection picked the 8-bullet seed playbook, so the existing Qwen "ACE" test rows (26.8 / 10.7 on test-normal, 11.3 / 3.6 on test-challenge) measure the seed playbook with the ACE prompt, not learned adaptation. The question asked: does the playbook adapted on 90 training tasks (p90) improve or worsen test performance relative to the seed playbook? No retraining; no online adaptation; no adaptation without ground truth.

**What runs.** `appworld/jobs/p90_eval.job` (job **30146362**, 1 H100, 16 CPUs, limit 6 h, Slurm's start estimate 2026-12-06 about 14:25): evaluates `aw_gt_s0/run/playbook.txt` (55,614 bytes; identical to `playbook90.txt`, and the file `dev_p90` was evaluated with) once on test-normal (168 tasks) and test-challenge (417 tasks). Settings identical to the seed-playbook evaluations of `full_seed.job` (verified from their saved `run_config.json`: config `ace_eval`, seed 0, 16 processes, Qwen3-8B on vLLM, context 32,768; the same `common.sh` is sourced, which sets those values; the sourced values were printed: NPROC=16, MAX_MODEL_LEN=32768). It runs no canary (the pipeline was validated by the earlier full runs; this saves GPU time). Results go to a new root `appworld_p90_eval` with new experiment names `aw_gt_s0_p90_test_normal` and `aw_gt_s0_p90_test_challenge`; the baseline and seed-playbook results are not written to. Expected cost, from the seed-playbook runs (31 min and 95 min on one H100) scaled up for the larger playbook: about 2 to 3 h, i.e. about 400 to 600 SBU (192 SBU per hour); at most 1,150 SBU at the time limit. Not done by this job: any training.

**Three results kept separate** (the overview table has a "Playbook used" column): ReAct baseline (no playbook; `aw_base_*`), seed playbook with the ACE prompt (`aw_gt_s0_test_*`), adapted p90 playbook (`aw_gt_s0_p90_test_*`).

**Comparison tool.** `appworld/compare_runs.py` recomputes TGC and SGC from each run's per-task results (checked: it reproduces AppWorld's official 19.6 / 5.4 and 26.8 / 10.7 on test-normal and 10.1 / 3.6 and 11.3 / 3.6 on test-challenge exactly) and gives, for each pair of runs, tasks gained and lost, an exact McNemar test and a 95% bootstrap interval of the TGC and SGC differences that resamples whole scenarios (3 tasks per scenario are not independent). `build_results_overview.py` fills the paired tables into `replication_results/README.md` once the evaluation has finished; until then it prints "not finished".

**Context already available (existing results, paired).** Seed vs baseline, test-normal: TGC +7.1 (95% -1.2 to +15.5), SGC +5.4 (-3.6 to +14.3), 23 tasks gained and 11 lost, McNemar p = 0.058; test-challenge: TGC +1.2 (-2.9 to +5.3), SGC +0.0, 27 gained and 22 lost, p = 0.568. So even the seed-playbook gain over the baseline is not clearly distinguishable from noise on these single runs. On dev (57 tasks) the adapted checkpoints scored TGC 24.6 (p30), 24.6 (p60), 29.8 (p90) against 35.1 for the seed playbook, which is why it was selected. Dev has only 57 tasks (about 4 points per task), so those differences are also within noise.

**How the result will be read.** One seed, one adaptation run. The verdict (improves, worsens, no clear difference) will be stated from the paired intervals, not from the point estimate alone. The prompt guard (32K) may trim observations in the long adapted-playbook prompts (the p90 playbook is about 12k tokens); the number of trimmed calls will be reported from the run's event log, since heavy trimming would be a confound.

### 14.1 Update 2026-12-07: first p90 submission failed (our omission), resubmitted by the user

Job 30146362 failed after 58 min: 2 of 16 workers crashed at start with `FileExistsError` creating the `data` symlink in the new root (all 16 workers raced; the canary, which normally creates the folder first, had been skipped). 14 workers finished, so 148 of 168 test-normal tasks have outputs; official evaluation and test-challenge never started. No existing result was affected. The user resubmitted the same job (the symlink now exists, the process count is unchanged, so resume only runs the missing tasks); its result is not yet read.

### 14.2 Result of the p90 evaluation (job 30323220, resubmission, 2026-12-08, 4 h 07 min on one H100, about 0.8k SBU; completed exit 0, 0 unscored tasks)

Three separate runs per split (same tasks, one seed each; AppWorld's official TGC / SGC, recomputed identically by `compare_runs.py`):

| Split | ReAct baseline (no playbook) | Seed playbook (ACE prompt) | Adapted p90 playbook |
|---|---|---|---|
| test-normal (168) | 19.6 / 5.4 | 26.8 / 10.7 | **28.0 / 8.9** |
| test-challenge (417) | 10.1 / 3.6 | 11.3 / 3.6 | **10.1 / 4.3** |

Paired differences (95% scenario-bootstrap; McNemar):

| Comparison | test-normal TGC | test-normal SGC | test-challenge TGC | test-challenge SGC |
|---|---|---|---|---|
| p90 vs seed | +1.2 (-5.4 to +7.7), +16/-14, p=0.86 | -1.8 (-10.7 to +7.1) | -1.2 (-5.5 to +3.4), +28/-33, p=0.61 | +0.7 (-3.6 to +5.0) |
| p90 vs baseline | +8.3 (0.0 to +16.7), +27/-13, p=0.038 | +3.6 (-5.4 to +14.3) | +0.0 (-4.1 to +4.3), +26/-26, p=1.0 | +0.7 (-3.6 to +5.0) |

**Verdict: learned adaptation does not measurably improve Qwen3-8B on AppWorld in our runs.** The adapted playbook is indistinguishable from the 8-bullet seed playbook on both splits (all intervals include zero; the point estimates are +1.2 and -1.2 TGC). Its apparent gain over the baseline on test-normal (+8.3, borderline) is the same size as the seed playbook's (+7.1), so it comes from the ACE prompt and demonstrations, not from adaptation; on test-challenge neither playbook differs from the baseline. This agrees with the dev selection (seed 35.1 vs p30 24.6, p60 24.6, p90 29.8).
**Confound to keep in view:** the 32K context guard trimmed prompts in **12.5%** of test-normal calls (446 of 3,567) and **20.5%** of test-challenge calls (2,572 of 12,522; largest prompt 32.3k tokens, 85 and 347 replies cut off at the token limit, 0 failed calls, 0 overflows). The 12k-token playbook plus a long history therefore regularly pushed the Qwen3-8B window to its limit, so some of the playbook's potential benefit may have been lost to trimming; with the seed playbook trimming was far rarer in earlier runs. We have not tested a larger window for Qwen. One seed, one adaptation run; standard errors about 3.5 (test-normal) and 1.5 (test-challenge) TGC points.

### 14.3 Status of the official-ReAct dev job (section 15): not submitted as of 2026-12-14

No job, log or output folder exists for `official_react_dev.job`; nothing has been run on the official agent.

## 15. GPT-OSS-120B on AppWorld dev with the OFFICIAL AppWorld ReAct agent (requested 2026-12-07; prepared, not yet run)

**Question.** Our ReAct baseline (GPT-OSS, test: 29.2 / 10.7 and 16.3 / 5.8; average 15.5) is far below the paper's (54.8 / 33.9 and 34.5 / 15.1; average 34.6), while our ACE row (41.0) matches the paper's (40.5). Does the baseline implementation explain this? Test: run the benchmark authors' official ReAct agent on the 57 dev tasks and compare TGC/SGC with our existing dev baseline (31.6 / 21.1). If it improves substantially, consider both test splits. No ACE retraining, nothing else rerun, existing results untouched.

### 15.1 Findings of the read-only comparison (confirmed from files and fetched sources; 2026-12-07)

| Item | Our baseline (`react.txt`, ACE repo agent `base_react`) | Our ACE condition (`appworld_react_generator_prompt.txt`, `ace_evaluation_react`) | Official ReAct (benchmark repo `react_code_agent/instructions.txt`, `simplified_react_code_agent`) |
|---|---|---|---|
| Prompt size / demos | 7.7 KB, 1 demo ending in `complete_task(answer=...)` | 27 KB, 3 demos, third ends in a plain `complete_task()` with a note that no answer is needed; playbook slot | 11.4 KB, 1 demo (ends in `complete_task(answer=...)`), no playbook slot |
| Demo wording | refers to a "cheatsheet" the baseline does not have | "playbook" | its own wording |
| History trimming | `max_output_length` 50,000 characters | 400,000 (effectively none), plus outputs cut at 20,000 characters | none (null) |
| API / reasoning handling | chat completions, reply text only | same | official GPT-OSS config: Responses API via OpenRouter, reasoning passed back (`drop_reasoning_content` false) |
| Steps / seed / retries | 40 / 123 / 8 x 30 s | same | 50 / 100 / 100 x 15 s |
| Stop list | the ACE authors' list | same | none |
Model, `reasoning_effort` medium, 8192 tokens, temperature 0 and the 40-step limit are identical in our baseline and ACE configs (diffed). The seed playbook's 8 bullets equal the 8 "Key instructions" of the baseline prompt, so playbook content adds nothing at the seed.
**Measured pattern (answer check):** GPT-OSS baseline failures where an answer was returned for a task expecting none: test-challenge 182 of 349 failed tasks, test-normal 43 of 119; ACE (p90): 26 of 244 and 2 of 72. Upper bound if the baseline tasks failing only that check had passed: 44.6 on test-normal and 30.7 on test-challenge (paper 54.8, 34.5). On dev the seed playbook with the ACE prompt scores 66.7 against 31.6 for the baseline before any adaptation. Qwen3-8B does not show the effect (1 to 6 such "only" failures).
**Hypotheses, untested:** the three demos (one without an answer) are what teach the no-answer behaviour; the paper's baseline came from the official setup. **Not found:** the public AppWorld leaderboard has no GPT-OSS-120B ReAct entry, so the origin of the paper's baseline numbers is unconfirmed.

### 15.2 Setup (user decisions 2026-12-07)

| Setting | Value | Note |
|---|---|---|
| Agent and prompt | official `simplified_react_code_agent`, `react_code_agent/instructions.txt`, benchmark repo commit `42b5bcf` (AppWorld 0.2.0.dev0), cloned to `~/appworld_official`; own uv environment `~/appworld_official/.venv` | `.venv-appworld` (0.1.4.dev0 fork, pins pydantic 2.10.6, litellm 1.74.9, openai 1.97.1) is untouched; the official code needs pydantic >= 2.12 and a different package layout |
| Data | AppWorld **data 0.2.0** (downloaded to `~/appworld_official/data`); our existing results used 0.1.0 | task IDs and order of dev/test_normal/test_challenge/train are identical; instructions and ground-truth answers identical for all dev tasks; per-task `evaluation.py` differ by import paths in all tasks and in logic for 3 dev (and 3 test-normal, 3 test-challenge) tasks, which matches the data changelog ("fixed a reported issue in a dev task scenario"); comparison against the old baseline is therefore valid for 54 of 57 dev tasks and slightly uncertain for those 3 (one scenario) |
| API | `chat_completions` (user choice) | the UvA proxy returns **404 on `/responses`** (tested), so the official GPT-OSS config's Responses API cannot be used |
| Reasoning pass-back | `drop_reasoning_content` false (user choice, official) | **ineffective on this proxy (measured):** `reasoning_content` in earlier assistant messages is accepted but dropped (prompt tokens identical with none, short and a 3,000-word field, 119 each). The request does contain it (19 of 29 assistant messages in the test task). The official Responses-API behaviour is therefore not reproduced |
| Model settings | medium reasoning (`reasoning_effort`), `max_tokens` 8192, temperature 0, no stop list, 40 steps, retries 8 x 30 s, AppWorld `random_seed` 123, no model seed | same as our baseline where possible; deviations from the official GPT-OSS config: 40 vs 50 steps, 8192 token limit vs none, 8 vs 100 retries, seed 123 vs 100, chat completions vs Responses, no ACE stop list |
| Length limits | none (`max_prompt_length`, `max_output_length` null; official); our 120K context guard is not part of the official code | prompts expected well below the 131K window |
| Parallelism | 8 processes | as our other GPT-OSS evaluations |
| Key handling | read inside Python by `official_react/launcher.py`; the official `api_key_env_name` option is not used because it would copy the key into the per-call logs | key scan of all output files is part of the job |
Files: `replication/official_react/gptoss_uva_official_react_dev.jsonnet` (copied by the job into the clone's `experiments/configs/`; the clone's tracked files are otherwise unmodified), `replication/official_react/launcher.py`, `replication/appworld/jobs/official_react_dev.job`. Results go to a new root `/scratch-shared/scur0941/ace/appworld_official_react_dev` and `replication/appworld/reports/official_react_dev/`.
**Checks done:** official package imports (after pinning dependencies to the repo's snapshot date, because the newest pydantic broke it); a dev task loads and executes in the official environment; a one-task end-to-end run (task `530b157_1`, 20 model calls, 69 s, about $0.01 at the config's price) used the official prompt (demo task present, no playbook), the intended parameters (medium, 8192, temperature 0, no stop, UvA URL), and no output file contained the key. The check folder was deleted. `sbatch --test-only` accepted the job. **Expected cost** (from our earlier dev baseline, 14 min with 8 processes): about 15 to 30 min, 24 SBU per hour on CPU, i.e. under 15 SBU.
**How the result will be read.** One run, 57 tasks (standard error about 6 TGC points), so only a large change is informative; the paired comparison on the same tasks (gained/lost, scenario bootstrap) uses `compare_runs.py`. The 3 changed dev tasks are listed separately. Even a large improvement would show the implementation matters, not that the paper's exact setup is reproduced (Responses API, reasoning pass-back, 50 steps, OpenRouter differ).
