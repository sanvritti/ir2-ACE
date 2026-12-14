# Replication summary for review

Status as of 2026-11-19 (evening). Written for a reviewer: it states what was done, what the data shows, what it does
**not** show, and what is still open. Companion docs: [REPLICATION.md](REPLICATION.md) (how to run, progress table), [DESIGN_CHOICES.md](DESIGN_CHOICES.md) (every assumption and design choice, with the original setting).

## 1. Task and scope

TA's question: can small open models reproduce ACE's gains, and do the *incremental* playbook updates matter?
First round of controlled comparisons: base model, simple appending, full ACE, ACE without incremental updates.
Same model for Generator, Reflector and Curator. Offline adaptation. Record accuracy, token usage, playbook
length, format failures and typical errors; separate "pipeline broken" from "experience did not help".

**Done:** Qwen3-8B on Formula: smoke test, a 50/50 pilot (one seed), and a rerun of E4 after fixing its output budget.
**Done, results in 5.6:** the full Formula run, 200 train / 300 val / 200 test, 5 complete runs (seeds 0-2 on H100, seeds 0-1 on A100).
**Not done:** FiNER, AppWorld, Qwen3-32B, Llama-3.3-70B, any transfer experiment.

## 2. Setup

| Item | Value |
|---|---|
| Upstream | ACE at commit `82709de` (`ACE_COMMIT.txt`), no upstream file edited |
| Model | Qwen/Qwen3-8B, revision `b968826d...` (`QWEN8B_SHA.txt`), same model for all three roles |
| Serving | vLLM 0.19.0 in SURF container `vllm-0.19.0.sif`, 1x H100, bf16, context 32768, listens on 127.0.0.1 |
| Sampling | temperature 0 (hard-coded upstream), thinking off, `--generation-config vllm`, seed 0 |
| Output budget | `max_tokens` 4096 for every role. Pilot E4 curator used 4096 too (this broke E4, 5.3); fixed E4 curator and later runs use 16384 |
| Data | Formula (`eval/finance/data/formula_*`), seeded random subsets: 50 train, 50 val, test untouched |
| Playbook budget told to curator | 8000 tokens. A hint only for E2/E3 (upstream never enforces it). Enforced for E4 in the full run (5.5) |
| Adaptation | 1 epoch, curator every step, up to 3 reflection rounds on a wrong answer, validation every 10 steps |

Our code lives only in `replication/`. How it connects to upstream: `local_llm.py` replaces upstream's client
factory at runtime (adds the Qwen3 thinking switch and the seed); `curators.py` supplies the E2 and E4 curators;
`run_ace.py` calls upstream's `ACE`, `DataProcessor` and `evaluate_test_set`; `summarize.py` writes summaries and tables.

## 3. The four conditions

The adaptation loop is identical; only the curator differs.

| | Condition | Playbook update |
|---|---|---|
| E1 | Base | Empty playbook, no adaptation |
| E2 | Append | Reflector's `key_insight` appended verbatim, no LLM curator, no filtering (my construction) |
| E3 | Full ACE | Unmodified upstream curator, emits `ADD` operations |
| E4 | Rewrite | Curator LLM re-emits the whole playbook each step (my construction); invalid rewrites rejected |

Caveat on E3: upstream implements only `ADD`. `UPDATE`, `MERGE`, `DELETE` are TODOs in `playbook_utils.py`.
So "incremental updates" here means append-only deltas plus helpful/harmful counters. It does not include
the refine/prune step the paper describes. The bullet-point analyzer (dedup/merge) exists but is off by default
and was left off.

## 4. Jobs run

| Job | Purpose | Outcome |
|---|---|---|
| 29159880 (A100) | smoke test | cancelled while pending, user asked for H100 |
| 29160129 (H100) | smoke test, 6 train / 6 val per condition | completed in 8 min |
| 29162559 (H100) | pilot, 50 train / 50 val | all runs done in about 40 min, then hung until the 3 h limit (bug, fixed) |
| 29187334 (H100) | E4 rerun with 16k curator output budget, 50/50, seed 0 | completed in 52 min (pending in queue about 15 h first) |
| 29205452 (A100) | same E4 rerun as a backup | cancelled while pending (not by the agent), never ran |
| 29365450 / 51 / 52 (H100) | **full Formula run**, seeds 0 / 1 / 2: 200 train, 300 val, test 200, `EVAL_STEPS=50`, E4 budget enforced, `--time=08:00:00` | all completed (6.0 / 7.9 / 6.0 h) |
| 29365741 / 43 / 44 (A100) | duplicate of the above on A100, `--time=14:00:00`, folders `*_a100` | seeds 0 and 1 completed (11.8 / 13.6 h); **seed 2 timed out** at 14 h during E4 step 196, no test evaluation, only ACE/append training summaries kept (`..._s2_a100_INCOMPLETE`) |

The A100 copies were meant to be cancelled once the H100 job of the same seed started. They started within hours of
each other, before any cancellation, so every seed ran on both GPU types (about 2,000 SBU extra). This is useful: see 5.6.
| 29473997 (H100) | FiNER E4 seed 0 rerun: rewrite only, same settings, fixed curator | completed 2026-11-20 (2.7 h). Result in 5.7.2 |
| 29456919 / 20 / 21 (H100) | **FiNER**, seeds 0 / 1 / 2: 100 train, 200 val, test 441 (whole split), `EVAL_STEPS=25`, E4 cap off, `--time=10:00:00`, H100 only | all completed (2.0 / 4.1 / 3.8 h). **Seed 0 E4 crashed at step 67** (context overflow, 5.7); E1-E3 of seed 0 are fine |
| serve.job | hosting for manual curl testing | written, never submitted |

## 5. Results

### 5.1 Smoke test (job 29160129)

6 train / 6 val. This verified plumbing only; accuracy is meaningless at n=6.

| | Val acc | Curator failures | Format failures | Failed calls |
|---|---|---|---|---|
| E1 base | 4/6 | n/a | 0 | 0 |
| E2 append | 4/6 | n/a | 0 | 0 |
| E3 ACE | 5/6 | 0 | 0 | 0 |
| E4 rewrite | 4/6 | 0 | 0 | 0 |

### 5.2 Pilot (job 29162559), Qwen3-8B, Formula, 50 train / 50 val, seed 0

Source: `reports/formula_qwen3-8b_n50_s0/` (`table.md`, per-condition `summary.json`).

| | E1 base | E2 append | E3 ACE | E4 rewrite |
|---|---|---|---|---|
| Val acc at step 10 / 20 / 30 / 40 / 50 | 62% (flat) | 58 / 58 / 62 / 64 / 64 | 58 / 60 / 62 / 60 / 60 | 62 / 62 / 64 / 60 / 62 |
| Best val (step) | 62% | 64% (40) | 62% (30) | 64% (30) |
| Train acc, first attempt / after update | n/a | 54 / 62% | 54 / 68% | 60 / 66% |
| Playbook at step 50: tokens / bullets | 0 / 0 | 2,880 / 50 | 3,079 / 51 | 3,798 / 85 |
| Prompt tokens per val question | about 450 | about 2,240 | about 2,330 | about 4,340 |
| Adaptation tokens (all roles, train calls) | 0 | 0.41M | 0.56M | 1.08M |
| Curator failures | n/a | n/a | 0 of 50 | 35 of 50 |
| Format failures (val) | 0 | 0 | 0 | 0 |
| Failed LLM calls | 0 | 0 | 0 | 0 |

Per-role token counts and call counts are in each `summary.json` under `llm_usage`.
ACE made 65 reflector calls over 50 steps (extra rounds on wrong answers).

### 5.3 E4 failure diagnosis (from the per-call logs)

- All 35 rejected rewrites hit the 4,096-token cap and were cut off before `</playbook>`. None had another cause.
- Pattern over the 50 steps (o = accepted, x = rejected): `oooooooooooo x ooo` then every rewrite from step 17 to 50 (34 in a row) was rejected.
  Successful rewrites used 1,397 to 4,074 completion tokens, the largest right at the cap.
- After about step 16 the E4 playbook stopped changing (3,798 tokens). Its validation numbers for steps 20 to 50
  come from a playbook that no longer evolves; small differences between them are counter updates and run-to-run noise.
- Interpretation: **E4 as run is not a valid test of "no incremental updates"**. As a side finding, whole-playbook
  rewriting stops working once the playbook outgrows the output budget.

### 5.4 Error types (E1 base, 19 wrong of 50)

9 of 19 are pure power-of-ten errors (for example 0.25 vs 25.0, 0.06 vs 5.71 style slips in scale or percent vs
decimal). The other 10 are other arithmetic or formula errors. Full list: `reports/.../base_val/errors.json`.
Errors of E2 to E4 were not analysed.

### 5.5 E4 rerun with a 16k curator output budget (job 29187334)

Same data, seed and settings as the pilot; only the E4 curator's output budget changed (4096 to 16384).
Source: `reports/formula_qwen3-8b_n50_s0_e4fix/`.

| | Pilot E4 (4k) | Rerun E4 (16k) |
|---|---|---|
| Rewrites accepted | 15 / 50 | 49 / 50 |
| Playbook at step 50: tokens / bullets | 3,798 (frozen from step 17) / 85 | 10,636 / 217 |
| Val acc at step 10 / 20 / 30 / 40 / 50 | 62 / 62 / 64 / 60 / 62 | 66 / 58 / 60 / 62 / 64 |
| Train acc, first attempt / after update | 60 / 66% | 52 / 62% |
| Adaptation tokens | 1.08M | 1.43M |
| Prompt tokens per val question | about 4,340 | about 6,350 |
| Failed calls, format failures | 0, 0 | 0, 0 |

- The one rejected rewrite (step 34) hit the 16,384 cap with a playbook of about 6k tokens. Even 16k is marginal.
- E4 is now a valid rewrite condition: the playbook changes every step. Whole-playbook rewriting did **not** keep
  the playbook compact: 10.6k tokens at step 50, 3.5x the ACE playbook (3,079), because the model ignores the
  8000-token budget in the prompt.
- E4 grew about 400 tokens per step between steps 40 and 50 (6,476 to 10,636). At that rate the playbook passes 16k
  tokens around step 63, where a rewrite can no longer be re-emitted. Hence the enforced budget in the full run.
- Accuracy: 66% best-on-val (optimistic), 58 to 64% over the last four checkpoints, against 62% for the base model.
  At n=50 this is noise.

### 5.6 Full Formula run: Qwen3-8B, 200 train / 300 val / 200 test

Setup: seeds 0, 1, 2, validation every 50 steps, best-on-val playbook of each condition and the empty playbook each
evaluated once on the whole 200-question test split. 5 complete runs: seeds 0, 1, 2 on H100 and seeds 0, 1 on A100
(A100 seed 2 timed out). Sources: `reports/formula_qwen3-8b_n200_s*/` and `reports/formula_n200_aggregate.md`.
Hardware confirmed from the job logs: H100 95,830 MiB, A100-SXM4-40GB 40,960 MiB; A100 KV cache 142k tokens, no preemption.

**Pipeline health:** format failures 0 and failed LLM calls 0 in every condition of every run; E2 and E3 curator failures 0.
**E4 is the exception (below).**

Test accuracy (%), mean of 5 runs, with sd and per-run values:

| Condition | Mean | SD | Min | Max | Per run | Mean gain vs E1 |
|---|---|---|---|---|---|---|
| E1 base | 61.5 | 0.9 | 60.0 | 62.5 | 61.5, 60.0, 61.5, 62.0, 62.5 | - |
| E2 append | 73.0 | 2.1 | 70.5 | 75.5 | 70.5, 75.5, 74.5, 73.0, 71.5 | +11.5 |
| E3 ACE | 76.0 | 1.9 | 73.5 | 78.0 | 74.5, 73.5, 76.5, 77.5, 78.0 | +14.5 |
| E4 rewrite | 70.4 | 1.1 | 69.0 | 71.5 | 71.0, 71.5, 69.5, 71.0, 69.0 | +8.9 |

(Run order: s0 H100, s0 A100, s1 H100, s1 A100, s2 H100.)

Paired per-question flips against E1, pooled over the 5 runs (1,000 question evaluations per condition):

| | Fixed (base wrong, method right) | Broke (base right, method wrong) | Net |
|---|---|---|---|
| E2 append | 161 | 46 | +115 |
| E3 ACE | 181 | 36 | +145 |
| E4 rewrite | 134 | 45 | +89 |

Per-run differences: E3 minus E2 is +4.0, -2.0 (A100 s0), +2.0, +4.5, +6.5, mean +3.0; E3 minus E4 is positive in all 5 runs
(mean +5.6, range +2.0 to +9.0).

Playbook at the best checkpoint (tokens): E2 5.6k to 11.4k, E3 3.2k to 14.8k, E4 6.7k to 8.0k. Adaptation tokens (all roles):
E2 about 3.6M, E3 5.5 to 6.4M, E4 7.3 to 10.5M.

**E4 failures (rewrite curator rejections, of 200 steps):** 165, 158, 57 (H100 s0, s1, s2); 131, 152 (A100 s0, s1).
Types in the 5 runs: `rewrite_over_budget` 292, `rewrite_no_playbook_tags` 238, `rewrite_dropped_sections` 132. So even with the
16k output budget and the compression retry, E4's playbook was left unchanged on 28% to 83% of steps. E4 is therefore a
weakened rewrite condition, not a clean one: part of its result reflects the pipeline failing to apply rewrites, not only
the rewrite strategy. The enforced 8000-token cap is the main cause (over-budget rewrites that stayed over after one retry),
and the model also drops section headers or runs out of output on long playbooks.

**Hardware effect (same seed, same data):** H100 and A100 differ at temperature 0 because vLLM kernels are not bitwise
identical across GPUs, and the adaptation trajectories then diverge. Test accuracy differences between the two GPUs for the same
seed and condition: E1 0.5 to 1.5, E2 5.0 (s0: 70.5 vs 75.5) and 1.5, E3 1.0 and 1.0, E4 0.5 and 1.5. So run-to-run noise from
hardware alone is up to 5 points for a single condition. E2 and E3 playbooks ended at very different sizes on the two GPUs
(s0 E3: 12.7k vs 3.2k tokens), because the best-on-val checkpoint differed.

**What this supports:**
- With Qwen3-8B on Formula, all three adaptation methods beat the empty playbook on the held-out test split in every run
  (gain +6.5 to +15.5 points). The gain is far outside the base's own spread (sd 0.9, range 2.5).
- Full ACE (E3) is the best condition on average (+14.5) and beat the rewrite variant in 5 of 5 runs.
- E3 beat plain append (E2) in 4 of 5 runs, by +3.0 on average. This is within one seed-and-hardware spread of E2
  (sd 2.1), so with 5 runs it is suggestive, not established.
- This is in line with the paper's direction (ACE improves over the base, and over naive approaches), and the
  size of the gain is similar to what the paper reports for Formula, which I have not re-checked here.

**What it does not support:**
- **Generalisation.** All 200 test questions use formulas that also appear in the training set (50 distinct formulas shared by
  train, val and test; checked). The playbooks can hold formula-specific advice for exactly these formulas. This is an
  in-distribution test. It says nothing about unseen formulas or other domains, which the transfer questions need.
- **"Incremental updates are what matters".** E3 vs E4 mixes rewrite vs delta with capped vs uncapped playbook and with a high
  rate of failed rewrites. Treat the E3 > E4 result as consistent with the paper, not as a clean ablation.
- **Cost-matched comparison.** E3 uses about 1.6x the adaptation tokens of E2, and playbooks differ in size across conditions,
  which also changes the inference prompt length.
- **Statistical claims:** 200 test questions (one run's standard error is about 3 points) and 5 runs, of which pairs share a
  seed. No significance test was run beyond the paired flip counts above.

### 5.7 FiNER: Qwen3-8B, 100 train / 200 val / 441 test

Sources: `reports/finer_qwen3-8b_n100_s{0,1,2}/`, `reports/finer_n100_aggregate.md`. Metric (upstream): fraction of the
individual XBRL labels predicted correctly (not whole-answer exact match), so numbers are not comparable with Formula's.
H100 only, 3 seeds, no GPU mixing. E4 playbook cap off (unlike Formula).

Test accuracy (%), 441 questions:

| Condition | Runs | Mean | SD | Per run (s0, s1, s2) | Mean gain vs E1 |
|---|---|---|---|---|---|
| E1 base | 3/3 | 50.8 | 0.3 | 50.5, 51.0, 50.9 | - |
| E2 append | 3/3 | 54.2 | 1.8 | 52.8, 53.6, 56.3 | +3.5 |
| E3 ACE | 3/3 | 58.2 | 2.1 | 60.0, 58.7, 55.9 | +7.4 |
| E4 rewrite | 2/3 (3/3 with rerun, see 5.7.2) | 51.7 | 2.3 | n/a, 53.3, 50.1 | +0.8 |

- Pipeline health: failed LLM calls 0 everywhere; format failures (no parseable answer) 0 to 3 of 441 per condition. The real-model
  answer parsing that the dry run could not test works.
- E3 beat E1 in 3 of 3 seeds (+9.5, +7.8, +5.0) and E2 in 2 of 3 (+7.1, +5.2, -0.4). E2 beat E1 in 3 of 3 (+2.4, +2.6, +5.4).
- E4 is about at the base level (+0.8 on 2 runs), the weakest condition.
- Playbooks at the best checkpoint: E2 4.9k to 7.0k tokens, E3 10.3k to 14.5k, E4 8.2k to 13.8k.
- Unlike Formula, FiNER is a labelling task over a fixed tag vocabulary; the same tags recur across questions, so playbook entries
  can carry tag-specific knowledge. I did not check train/test overlap of tags or questions for FiNER (the Formula check was done).

### 5.7.1 E4 on FiNER: rewrite failures and a crash

- Rejected rewrites out of 100 steps: s1 80 (dropped_sections 15, no_playbook_tags 65), s2 75 (29, 46); s0 17 before the crash (10, 7).
  So E4's playbook was left unchanged on about 75% to 80% of steps even with the cap off. No over-budget failures (cap off).
- **Seed 0 E4 crashed at step 67** with an HTTP 400: prompt over 16,385 tokens plus the requested 16,384 output tokens exceeds the 32,768
  context. My `RewriteCurator` always requests the full 16,384 output tokens and does not shrink it when the prompt is long.
  This is a bug in my code, not in upstream. Consequence: seed 0 has no E4 train summary or test result, and the best E4 playbook
  was never saved. The rest of seed 0 (E1 to E3) is unaffected.
- Comparability of the rerun: runs that completed used the old curator. Prompts over about 14k tokens occurred in 47 old FiNER rewrite calls (10, 1, 36 in seeds 0, 1, 2) and in 3 Formula calls (s2, H100). The fixed curator shrinks the output budget there, so it can reject rewrites that the old code allowed. The rerun's E4 therefore differs slightly from seeds 1 and 2; Formula E4 results are not affected in a material way (3 calls).
- E4 therefore remains a weak, partly failing baseline on FiNER too. Rewriting a playbook of 8k to 14k tokens mostly does not complete.

### 5.7.2 FiNER E4 seed 0 rerun (fixed curator), job 29473997

Source: `reports/finer_qwen3-8b_n100_s0_e4fix/`. Completed without a crash.

| | Rerun s0 | Old E4 s1 | Old E4 s2 |
|---|---|---|---|
| Test acc (%) | **42.6** | 53.3 | 50.1 |
| Base E1 for the same seed | 50.5 | 51.0 | 50.9 |
| Rewrites rejected (of 100) | 94 (84 dropped sections, 10 no tags) | 80 | 75 |
| Playbook at best checkpoint | 5,616 tokens, frozen from step 25 | 8,234 | 13,760 |

- With the rerun substituted for seed 0, FiNER E4 is 42.6, 53.3, 50.1: mean 48.7 (sd 5.5), **2.1 points below the base**, not +0.8.
  The 2-seed figure above was optimistic.
- Only about 6 rewrites were accepted. The playbook that was frozen early (5.6k tokens, 100 bullets) is worse than no playbook
  for seed 0 (-7.9 points), so a poor early playbook hurt and the rewrite step could not correct it.
- Failure mode differs from the old runs: 84 rewrites came back with tags but only one of the 7 section headers (for example
  895 output tokens from a 1,448-token prompt). That is the "context collapse" the paper describes, and my validator rejects it, so
  it shows up as "dropped sections". The old runs failed mostly by truncation instead.
- Not a clean comparison with s1 and s2: they ran with the old curator (no context guard). Differences in the failure mix between
  the runs may come from that, or from seed noise. I have not tested which.
- Conclusion: on FiNER, E4 as implemented is at best equal to the base and can be worse. Its low score reflects both the rewrite
  strategy and my implementation (strict validation, no retry on dropped sections).

## 6. What the data supports

The conclusions of the full run (5 runs, test split) are in 5.6 under "What this supports" and "What it does not support".
In short: all adaptation methods clearly beat the base on in-distribution Formula; ACE is best on average; ACE over append is
suggestive only; E3 vs E4 is not a clean ablation; nothing here speaks to generalisation.

About the 50/50 pilot (5.2, 5.5), which is superseded by the full run:
- It showed no distinguishable differences (the standard error at n=50 is about 7 points) and exposed the E4 truncation problem.
- "Best val" there is the maximum over 5 checkpoints on the same questions it is reported on, so it is optimistic.
  The full run avoids this by reporting the test split, which was used once per condition and never for selection.
- The within-run training accuracy rise (for example E3 54 to 68%) is not evidence of learning: the reflector sees the ground
  truth and the model regenerates on the same question.

## 7. Limitations and risks the reviewer should weigh

1. **Pilot: single seed, n=50.** No variance estimate. The full run (5.6) has 5 complete runs, but pairs of runs share a seed and differ only by GPU.
2. **E4:** the pilot version was invalid (5.3). Fixed by a 16k curator output budget (5.5). In the full run E4 also
   has an enforced 8000-token playbook cap that E2/E3 do not have (5.6), so E4 vs E3 differs in two ways:
   rewrite vs delta, and capped vs uncapped. If E4 behaves differently, those cannot be separated without another run.
3. **Temperature 0.** Upstream hard-codes it. Qwen recommends 0.7 / top-p 0.8 for non-thinking mode. Kept 0 for
   reproducibility; this is a decision to confirm. vLLM is not bitwise deterministic, so reruns can still differ slightly.
4. **Thinking mode off.** Chosen for cost and simplicity. Qwen3 thinking mode may score differently, and the
   TA asked to fix the inference mode, so this should be stated in the final write-up.
5. **E2 and E4 are my own constructions.** The TA's wording ("simple appending", "without incremental updates")
   leaves room for other definitions. E2 skips the LLM curator entirely, so E2 vs E3 also differs in curator
   quality, not only in append-vs-delta.
6. **Upstream "incremental" is just ADD** (section 3), so E3 vs E4 tests append-only deltas against rewrite,
   not the paper's full grow-and-refine.
7. **Context length differs from the chat agent's plan** (32768 vs 8192), harmless for 8B but should be recorded
   when comparing across models.
8. **Playbook token budget (8000) is only a prompt hint.** Upstream does not enforce it.
9. **Persistence:** large logs (34 MB for the pilot, per-call prompts and responses) are only in
   `/scratch-shared`, deleted after 14 days. The analyses in 5.3 and 5.4 depend on them.
10. **Not verified:** that Qwen3-8B's answer format failures stay at zero on FiNER (longer inputs, many labels).

## 8. Bugs found and fixed along the way

| Bug | Found by | Fix |
|---|---|---|
| `RewriteCurator` requested a fixed 16,384 output tokens, so a prompt over 16,384 tokens overflows the 32,768 context (HTTP 400, crashes the run) | FiNER seed 0 (step 67) | fixed: output budget is now capped at context minus prompt tokens (rewrite skipped as `rewrite_prompt_too_long` if under 2048 tokens remain), and a 400 error counts as a rejected rewrite. Tested with a stub. Rerun of FiNER seed 0 E4 submitted (`finer_qwen3-8b_n100_s0_e4fix`) |
| `json.dump` of argparse namespace (function object) crashed summaries | fake-server dry run | filter `func` out |
| `AppendCurator` lacked `.model`, crashing upstream's run-config writer | fake-server dry run | added attribute |
| Best-checkpoint rule differed from upstream (picked ties differently, no step-0 option) | code review | same rule as upstream |
| Bare `wait` in `compare.job` waited on the vLLM server, so the job idled 2 h 20 min after finishing | pilot | wait on own PIDs only |
| vLLM server bound to all interfaces without an API key | review | `--host 127.0.0.1` (the smoke test ran before this fix; the pilot ran after it) |

Upstream defects noticed, not touched: `utils.evaluate_test_set` returns an undefined `final_results` if no
sample produced a valid result (NameError); offline mode always tests on the full test set before and after training when a test split is
supplied (we avoid this by passing no test split to `train`).

Verification done: a fake OpenAI-compatible server exercised all four conditions and the frozen-playbook
eval before any GPU time was used; after refactoring, the new code regenerated the pilot's `summary.json` and
`table.md` from the raw logs byte-for-byte; train, val and test splits were checked to be disjoint
(0 overlapping questions, all unique within each split).

## 9. Open decisions and next steps

Needs user decision:
- E4 (Formula and FiNER): the crash bug is fixed; accept E4 as a weakened baseline, or rerun it without the 8000-token cap (needs a larger context, since the playbook then
  passes 16k tokens) so that it fails less often. Options in the chat.
- Keep temperature 0 or move to Qwen's recommended sampling.
- Whether to copy the per-call logs out of `/scratch-shared` (14-day deletion) and commit `replication/`.

Planned, in order:
1. Done: E4 fixed and rerun (5.5).
2. Done: full Formula run (5.6), aggregate in `reports/formula_n200_aggregate.md` (`summarize.py --aggregate`).
3. FiNER on Qwen3-8B (`--task finer` is wired up, untested at scale).
4. Qwen3-32B (1 to 2 H100), then Llama-3.3-70B (needs gated HF access, multi-GPU or quantization, record it).
5. Transfer and retrieval experiments from the TA's plan: `run_ace eval --playbook <frozen playbook>` already
   runs a frozen playbook with any served model; retrieval and the negative-transfer analysis are not built.

## 10. File map

| Path | Content |
|---|---|
| `replication/reports/formula_qwen3-8b_n50_s0/` | pilot summaries, playbooks, `table.md`, run logs |
| `replication/reports/smoke_29160129/` | smoke test outputs |
| `/scratch-shared/scur0941/ace/results/` | per-call LLM logs and vLLM logs (temporary) |
| `replication/jobs/` | `env.sh`, `smoke.job`, `compare.job`, `serve.job` |
| `replication/*.py` | `local_llm.py`, `curators.py`, `run_ace.py`, `summarize.py` |

## 11. AppWorld: status as of 2026-11-28 (inspection only, nothing run)

Task given: reproduce the AppWorld experiments with Qwen3-8B (conditions: ReAct without playbook, ACE offline with ground-truth
feedback, ACE offline without ground-truth feedback, ACE online; start with the first two), H100 only, same model settings as
Formula and FiNER, then smoke test before any full run. **So far I have only read the repository. I installed nothing, downloaded
no data, started no job and ran no AppWorld task.** There are no AppWorld results.

### 11.1 What exists

- `ace-appworld/` is a git submodule (`.gitmodules`: `https://github.com/ace-agent/ace-appworld.git`), checked out at commit
  `9f3e92155345a9159f3a8b25abc334eeca05b545` (2025-11-18, "Update README, LICENSE, config files"), working tree clean. This pins the code.
- Not present: AppWorld data (`ace-appworld/data` does not exist), the `appworld` and `appworld_experiments` packages (README says
  install from source, `pip install -e .`, `appworld install --repo`, `appworld download data`), Git LFS bundles. No Python 3.11
  was found on the login node (`which python3.11` fails); the project venv is Python 3.12.16 and `/usr/bin/python3.12` exists.
  AppWorld declares `requires-python >=3.11`, so 3.12 should satisfy it, but this is untested.
- Dependency versions are not pinned by a lock file in this repo (only `pyproject.toml` ranges), so pinning has to be done by us
  when we install (for example by freezing the environment after install).

### 11.2 The authors' configuration (from `experiments/configs/*.jsonnet` and `experiments/code/ace/`; paper not re-read)

| Item | Authors' setting |
|---|---|
| Model | DeepSeek-V3.1 via SambaNova API, for Generator, Reflector and Curator; temperature 0, `seed` 100, `use_cache` true, `max_retries` 50 |
| Agent | ReAct: one Python code block per step (`ignore_multiple_calls` true), `max_steps` 40, `max_cost_per_task` 10, `max_cost_overall` 1000 |
| Offline adaptation | `run_type ace-adaptation`, `dataset: train` only. The adaptation configs contain no validation split and no checkpoint selection. `num_epochs` is read by `run.py` (default 1) and is set explicitly (1) only in the no-GT config |
| With-GT feedback | `use_gt_code: true`: after a task ends, unit tests run; on failure the Reflector sees ground-truth code and the test report, and the task is retried up to `num_retries` = 5 times (new `AppWorld` each retry, reflection injected). Curator is also called |
| No-GT feedback | `use_gt_code: false`: one attempt per task, unit-test report still passed to the Reflector, Curator updates the playbook |
| Online | `ACE_online_no_GT`: `dataset: test_normal`, no-GT, adaptation and evaluation on the same test tasks |
| Evaluation | `run_type ace-evaluation` with a fixed playbook file, `dataset: test_normal` in the shipped config; README then runs `appworld evaluate <config> test_normal` and `test_challenge`, reporting aggregate TGC and SGC |
| Playbook update | Curator emits JSON `{reasoning, operations}`; only `ADD` accepted, sections whitelisted (8 sections), invalid JSON or schema means the update is skipped. Reflector output is not stored as lessons itself; it feeds the Curator |
| Playbook files shipped | `appworld_initial_playbook.txt` (1,469 bytes), `..._offline_trained_no_gt_playbook.txt` (1,723 bytes), `..._offline_trained_with_gt_playbook.txt` (**0 bytes, empty**), `..._online_trained_playbook.txt` (130,120 bytes) |
| Snapshots | Playbook is rewritten to `trained_playbook_file_path` after every curator call and a numbered snapshot every 30 tasks |

Split sizes (train, dev, test_normal, test_challenge) cannot be read from the repo without the data, so I do not state them here.
They need to be read from the downloaded data and the number of tasks and scenarios recorded.

### 11.3 Findings that affect our setup

1. **No "ReAct without a playbook" config exists** in `experiments/configs/`. The code has `BaseAgent`/`base_react` (`run_type non-ace-evaluation`) whose
   template has no playbook argument, but its generator prompt (`appworld_react_generator_prompt.txt`) contains a `{{ playbook }}` slot and
   says it is "provided with a curated playbook". A no-playbook condition therefore needs either a new config using `base_react`
   (and a prompt without the playbook text) or the ACE evaluation agent with an empty playbook. Which one is the "original" ReAct baseline is not clear from the repo and needs a decision.
2. **Provider.** `LiteLLMGenerator` only accepts providers `sambanova`, `together`, `openai`. With `provider: openai`, the OpenAI client reads
   `OPENAI_API_KEY` and `OPENAI_BASE_URL` from the environment, so a local vLLM server should work without editing upstream code.
   Not yet tried. Qwen3's thinking switch would have to go through `extra_body` in the model config (the code's own `chat_template_kwargs`
   branch is not forwarded to the client the way it would need to be); also untested.
3. **Cache and seeds.** `use_cache: true` caches LLM calls with joblib on disk, and the config `seed` is not forwarded to the API (the line is commented out in `lite_llm_generator.py`).
   With temperature 0 and caching, repeating a run with another seed can return identical cached outputs, and cached calls never reach the server, so they would not reflect real compute or runtime (I did not check how usage is recorded for cached responses). For our runs the cache must be off, and what the per-run "seed" changes (AppWorld `random_seed`, order of tasks) must be defined.
4. **Cost tracking is inactive for Qwen:** litellm has no price for `qwen3-8b`, so cost is 0 and the cost limits never trigger. Token usage has to be taken from the logged responses (`lm_calls.jsonl`).
5. **A credential-like string is hard-coded** in `experiments/code/ace/lite_llm_generator.py` (an `api_key=` in the `CHAT_COMPLETION["openai"]` lambda and in a commented line). I did not use it and will not copy it anywhere. Worth telling the authors; our code must never read it.
6. **Config file mismatch:** the no-GT adaptation and evaluation configs point to `appworld_offline_trained_no_gt_playbook_deepseek_3_1.txt`, but the shipped file is named `appworld_offline_trained_no_gt_playbook.txt`. We will write our own configs and not rely on these paths.
7. **Context.** The generator prompt file is 27,020 bytes (about 7k tokens by a rough 4 bytes per token, not measured) before the playbook and the growing ReAct history, and the shipped online playbook alone is 130 KB (roughly 30k+ tokens), so it
   would not fit a 32,768-token window. Whether 32k is enough for 40 steps of history plus a growing playbook is unmeasured. `max_prompt_length` / `max_output_length` trimming exists in the agent code (output blocks are shortened first). The smoke test has to measure the real prompt lengths before deciding whether the 32k limit must change.
8. **No validation-based playbook selection** in the original (adaptation on `train`, evaluation on the test splits). Our task description asks for validation-based selection; that is therefore a deviation we add, and a `dev` run per checkpoint has to be budgeted.
9. **Ground-truth information.** `relevant_apis` (the task's required APIs) is passed in the template parameters, but the generator prompt has no `relevant_apis` slot (grep count 0), so it is not shown to the model in this prompt. Not re-verified at run time.

### 11.4 Backup of earlier work

The Formula/FiNER work was staged (`git add replication ACE_COMMIT.txt QWEN8B_SHA.txt`, 286 files, scan for tokens and API-key patterns found nothing,
`.env` does not exist) but the commit and push were declined, so **at the time of writing it is not committed and not pushed.** The last commit on `origin/main` is `a09d544 replication init`.

### 11.5 Next steps (not started)

Install AppWorld from source into a separate environment with versions recorded, download the data and record split sizes, write our own configs
and a local-provider wrapper in `replication/appworld/` (upstream untouched), measure prompt lengths, run a small smoke test on train and dev tasks, then report
GPU-hour and SBU estimates before any full run. No estimate is given here because the per-task cost is not measured yet.

### 11.6 Progress since 11.5 (2026-11-28, evening)

Update to 11.4: the Formula/FiNER work **was** committed locally afterwards (`3f24ea9`, no co-author line); it is still not pushed. The AppWorld code below is not committed yet.

Done:
- AppWorld installed from source in `.venv-appworld` (pins in DESIGN_CHOICES.md C1), data downloaded, evaluator verified (ground-truth solutions pass, wrong answers fail, 4 tasks).
- Paper checked for the authors' setup (DeepSeek-V3.1 non-thinking, batch size 1, max 5 reflector rounds and **max 5 epochs**, baseline = the official AppWorld ReAct). Table 1 reference numbers are in DESIGN_CHOICES.md X8. The paper says 5 epochs while the shipped configs run 1: unresolved (X2).
- Upstream checked for the items that matter for fidelity: training order is the file order with no shuffle; parallel evaluation uses contiguous chunks via `chunk_and_return` (we call the same function); `base_react` already trims history at 50,000 characters while the ACE agents only at 400,000.
- Pipeline built in `replication/appworld/` and tested on a scripted stub (no real model): GT adaptation with 5 retries, no-GT adaptation, 2-process evaluation, baseline, rejected curator updates (reason logged, playbook unchanged), trimming logic on synthetic long prompts (prefix and last 5 messages kept, roles alternate, details logged), and that thinking-off, seed, 4096 cap, stop list and temperature reach the server request.
- Bug found and fixed by testing: AppWorld freezes `time.time()` inside each task, which made every timestamp and latency wrong (DESIGN_CHOICES.md G5).
- All changes relative to upstream are listed with file, original, change, reason and result impact in DESIGN_CHOICES.md section 9.

Not done: the real-model smoke test (job 29799931 on A100; the H100 submission 29799741 was cancelled while pending to start sooner, so smoke-test timings come from an A100 and must be scaled, about 1.9x slower than H100 on the Formula runs, not yet checked for AppWorld); dev-set checkpoint selection code; the cost estimate; online adaptation; any full run. Nothing from the smoke test is known yet.

### 11.7 Audit of context window, playbook budget and pruning in the Qwen3-8B runs (2026-11-29; read-only)

Full tables and sources: DESIGN_CHOICES.md section 10. Measured from saved configs and per-call logs; nothing rerun or changed.

| | Formula | FiNER |
|---|---|---|
| Model context window | 32,768 | 32,768 |
| Playbook budget in config | 8,000 (upstream default 80,000) | 8,000 |
| Budget enforced | E4 only (`--enforce_budget`); E2 has no budget; **E3 not enforced** (budget is Curator prompt text only, also upstream) | **no condition** |
| Pruning / dedup | none (bulletpoint analyzer off, as upstream default); ADD-only ACE | same |
| Max final playbook, E2 / E3 / E4 (tiktoken tokens) | 11.4k / 16.0k / 8.0k | 7.0k / 14.5k / 13.8k |
| Max prompt, Generator / Reflector / Curator for E3 (Qwen tokens) | 20.7k / 4.8k / 20.9k (64% of window) | 19.1k / 6.5k / 16.1k (58%) |
| Max prompt, E4 | 9.7k / 1.4k / 14.8k | 18.6k / 6.6k / 16.3k |

Findings: ACE and append exceeded the 8,000 budget by up to 2.0x with no failures; the window was never the limit for E2/E3 (max 64%). For E4 the binding limit is prompt plus the 16,384-token output request, which caused the FiNER seed-0 crash. Playbook sizes use tiktoken and prompt sizes use the Qwen tokenizer, so they are not directly comparable. The effect of using 8,000 instead of 80,000 on Curator behaviour is unmeasured.

Reproducibility limitation: the paper does not give model-specific context windows, output limits, temperature, GPT-OSS reasoning effort or provider for its appendix models, and the repository has no such configs (DESIGN_CHOICES.md 10.6). E4 limitations (mostly rejected rewrites, budget enforced on Formula only, FiNER seeds 1 and 2 run before the overflow fix and 300 to 700 tokens under the failing size): DESIGN_CHOICES.md 10.7. E4 is documented, not fixed or rerun.

### 11.8 GPT-OSS-120B and Llama-3.3-70B preparation (2026-11-29; nothing expensive launched)

Details and sources: DESIGN_CHOICES.md section 11.

- **Code:** new `api_llm.py`, `api_probe.py`, `llama_bench.py`, `jobs/api.job`, `jobs/llama_bench.job`; new `run_ace.py` flags; `compare.job` hooks; crash handler that saves partial playbooks. Behaviour of existing runs verified identical on a stub (7 runs, 0 differences). `env.sh` and all AppWorld files untouched (older than the queued jobs).
- **GPT-OSS final configuration** (`jobs/api.job`, not submitted): full datasets (Formula 500/300/200, FiNER 1000/500/441), 1 epoch, 5 reflector rounds, upstream 80,000 budget (hint only), upstream eval every 100 steps, train in file order, reasoning effort `medium` and `max_tokens` 8192 (both our choices), context 131,072 (so prompts up to about 122,880). Priority: E1 base and E3 ACE with ground truth; no-GT optional. 5-train/5-val check on both tasks: 0 failed calls, 0 truncated outputs, 7.8 s per call.
- **GPT-OSS estimates (projections):** Formula about 7 h, 12 h limit; FiNER about 15 to 30 h, 48 h limit; CPU only. FiNER ACE growth at Qwen's rate would exceed the context near step 950: decision needed (11.2).
- **Llama:** checkpoint verified (30 shards, 131.4 GiB, revision pinned). Benchmark job **29805805** (2 H100, TP2, BF16, at most 576 SBU) is queued, estimated start about 2026-12-01 03:27; no measurement yet. Theoretical: 128K does not fit 2 H100 at 0.90 utilisation (KV pool about 82 to 95k tokens); full 1000-step FiNER ACE needs about 122k tokens of playbook room, i.e. 128K on 4 H100 (or an unverified 2 H100 at 0.95). Estimated cost per seed about 1.7k SBU (32K, about 190 steps), 5.3k (64K, about 460 steps), 16.5k (128K, about 990 steps) on 2 H100; three seeds about 5k / 16k / 50k SBU. These are estimates to be replaced by the benchmark.
- **Queued AppWorld jobs:** 29799931, 29802109, 29802111 are still pending and unaffected.

### 11.9 Status update 2026-11-30 (details and sources: DESIGN_CHOICES.md 11.4 to 11.8)

Supersedes the "queued / pending" statements in 11.8: the AppWorld jobs have since run, and the Llama benchmark has run.

| Item | Status |
|---|---|
| AppWorld smoke (A100) | completed |
| AppWorld full seed 0 and baseline (H100) | **both failed in the official-evaluation wrapper (our bug)** after adaptation (6.4 h) and the baseline test-normal run; fixed (one line), tested on the real outputs on CPU; resume commands prepared, adaptation is not repeated. Measured so far: **Qwen3-8B ReAct baseline test-normal TGC 19.6 / SGC 5.4** (168 tasks); seed playbook on dev 35.1 / 10.5 (57 tasks) |
| GPT-OSS-120B Formula (full 500/300/200) | done: base test 64.5 (paper 71.5, **7 points lower, cause unknown**), ACE with ground truth test **88.0** (paper 88.5) |
| GPT-OSS-120B FiNER (1000/500/441) | stopped by us at step 526 after a 17 h API error storm during the step-500 validation (36.3k HTTP 5xx errors, 90 s gateway limit); checkpoints 100 to 500 saved; base val 62.6; ACE val 71.1, 74.3, 77.5, 75.7, 77.6 (the last on 458 of 500 examples, errors silently dropped by upstream). Re-validation of step 500 and the base test were submitted (29868309, 29868312); best-playbook test follows |
| Crash handler | did **not** fire under `scancel`; earlier claim withdrawn; `--save_steps` added |
| Llama-3.3-70B, 2 H100, BF16, TP2 | measured: 128K does not start; max 103,392 tokens; decode 29 to 24 tok/s, prefill 6.6k to 4.3k tok/s; about 65 s per step (approximate); the 103k-prompt speed test and the concurrency test failed/not run. First configuration: 64K, 300 steps, 5 rounds, about 10 h and 3.8k SBU per seed (projection), not submitted |
| Commit and backups | local commit `002d4b2` (142 files, no push). Backups in `~/ace_backups/`: first attempt failed (tar exit 1 on files still being written); Qwen and AppWorld archives running; the GPT-OSS archive must be redone after the FiNER evaluations end |
| Bounded API retries (added 2026-11-30) | 8 attempts with 10 to 120 s backoff in our client, then `ApiUnavailable`; partial scores are flagged in `summary.json` and in the table. Tested on stubs only. Local-run outputs unchanged (old vs new identical on 4 stub runs) |
| GPT-OSS FiNER base | **test 58.2** (441/441 scored; paper 66.6), val 62.6. Step-500 re-validation still running (150 of 500 after 55 min; many HTTP 504s at the 90 s gateway limit); best-playbook test waits for it |
| Llama 64K job | submitted by the user as 29869459 (2 H100, 18 h limit), pending; its saved config is the authority for the settings it used |
| AppWorld resume jobs | submitted by the user as 29869061 (full) and 29869062 (baseline), pending |

### 11.10 GPT-OSS FiNER checkpoint choice (2026-11-30, evening)

Step-500 re-validation on all 500 examples: **76.65%** (was 77.62% on 458). Full-validation curve: 71.1, 74.3, **77.45** (step 300), 75.65, 76.65. By upstream's rule the best checkpoint is **step 300**; its test evaluation (441 examples) is the next step (DESIGN_CHOICES.md 11.10). Qwen and AppWorld backups verified; the GPT-OSS archive is redone after that test.

### 11.11 Test sets and scoring verified (2026-11-30, evening; details: DESIGN_CHOICES.md section 12)

- **Test sets:** FiNER test = the authors' file with **441 examples** (4 entities each); Formula test = 200. No overlap with train or validation. The same 441 were used for every FiNER test score (Qwen3-8B all conditions and seeds, GPT-OSS base, the queued Llama run). FiNER validation was a seeded 200 of 500 for Qwen and the full 500 for GPT-OSS.
- **Scoring:** upstream code unchanged. FiNER `accuracy` is **per entity** (GPT-OSS base 58.2%); only 23.4% of examples are fully correct. Formula is exact float equality.
- **Not verified against the paper:** how the 441-example file was built, whether the paper uses the entity-level metric, the base-model prompt (paper: "default prompts provided by dataset authors"; ours: ACE Generator with an empty playbook, a candidate cause of the 7 to 8 point baseline gap) and whether deduplication was on for the authors' FiNER runs.

### 11.12 GPT-OSS-120B on AppWorld: prepared, smoke test not yet run (2026-11-30; details: DESIGN_CHOICES.md section 13)

New wrapper, configs, CPU jobs and `api_stats.py`; the queued Qwen jobs' files are unchanged. Settings (ours, not the paper's): medium reasoning, 8192 output tokens, 120K context guard, 8 retries x 30 s, 8 parallel tasks in evaluation. Checked on 4 real API calls through the pipeline and on a stub rehearsal (key never in any output; positive control passed). Projection for baseline plus offline ACE with GT, one seed: about 40k calls, 520 to 570M prompt tokens, baseline about 7 h and the ACE job about 35 to 45 h wall, about 1.1k SBU on CPU (all unmeasured). Next: run `uva_smoke.job`, then replace the projections with measurements.

### 11.13 Update 2026-12-01 (details: DESIGN_CHOICES.md 11.10, 13.6)

- **GPT-OSS FiNER, step-300 playbook, test (441/441 scored): 72.51% entity level** (37.6% of examples fully correct) vs base 58.22%; paper ACE 73.8 / base 66.6. 123 API errors were retried and all recovered.
- **GPT-OSS AppWorld smoke test passed** (8 min, 3.3 SBU): 0 failed calls, 0 overflows, 0 key leaks in 415 files; 4 to 6 s per call, 14 calls and 55 to 90 s per task. Bug found and fixed: the context guard had silently stayed at 32,768 instead of 120,000 (no effect on the smoke results). Revised full-run projection: baseline about 1.5 to 3 h, ACE job about 7 to 15 h, about 150 to 300M prompt tokens, about 0.3 to 0.8k SBU.
- Pending: AppWorld Qwen resume jobs (full, baseline) and Llama 64K (queued). The full GPT-OSS AppWorld jobs were submitted by the user, found to run with 16 instead of 8 parallel tasks (second settings bug, fixed), cancelled and resubmitted as 29948629 and 29948634 (DESIGN_CHOICES.md 13.7).
- **Overview folder:** `replication_results/` (by dataset, then model; copies only; README with one table of all runs, LOGS.md for raw logs and backups) is generated by `python -m replication.build_results_overview`; re-run it when jobs finish. Backups verified: Qwen, AppWorld and the new GPT-OSS archive all passed `gzip -t`.

### 11.14 All queued jobs finished (2026-12-02; details DESIGN_CHOICES.md 13.8, 13.9)

| Model | Task | Baseline | ACE with GT (test) | Notes |
|---|---|---|---|---|
| Llama-3.3-70B | FiNER test (441), 64K, 300 steps | 62.9 | **66.3** | paper 62.5 / 64.9; 6 h 46 min, about 2.6k SBU; not the 1000-step budget |
| GPT-OSS-120B | AppWorld test-normal TGC / SGC | 26.8 / 8.9 (**16 tasks never run**, lower bound) | **57.1 / 44.6** | dev-selected p90 |
| GPT-OSS-120B | AppWorld test-challenge | 16.3 / 5.8 | **41.5 / 20.9** | 0 failed calls, 0 trims, key scan clean |
| Qwen3-8B | AppWorld test-normal | 19.6 / 5.4 | 26.8 / 10.7 | dev picked the **seed playbook**, so no adaptation effect |
| Qwen3-8B | AppWorld test-challenge | 10.1 / 3.6 | 11.3 / 3.6 | same |

Issues: (1) the GPT-OSS baseline test-normal had 21 tasks not properly run (restart changed the process count); **repaired 2026-12-02: corrected 29.2 / 10.7** (original 26.8 / 8.9 kept; DESIGN_CHOICES.md 13.8a, 13.8b). (2) Qwen adapted checkpoints all scored below the seed playbook on dev. (3) GPT-OSS ACE has 1 to 3% empty replies at 40k-token prompts.

### 11.15 Qwen3-8B AppWorld: adapted (p90) playbook on the test splits, submitted 2026-12-04 (details: DESIGN_CHOICES.md section 14)

Dev selection had picked the seed playbook, so the existing Qwen "ACE" test rows are the seed playbook, not learned adaptation. Job **30146362** (`appworld/jobs/p90_eval.job`, 1 H100, expected about 2 to 3 h and 400 to 600 SBU, start estimated 2026-12-06) evaluates the p90 playbook (after 90 training tasks) once on test-normal and test-challenge with the same settings as the seed-playbook evaluations, into new folders; nothing existing is overwritten. New tool `appworld/compare_runs.py` (paired per-task comparison, scenario-bootstrap intervals, McNemar). Existing paired context: seed vs baseline is +7.1 TGC on test-normal (95% -1.2 to +15.5, p = 0.058) and +1.2 on test-challenge (-2.9 to +5.3, p = 0.57), Existing paired context: seed vs baseline is +7.1 TGC on test-normal (95% -1.2 to +15.5, p = 0.058) and +1.2 on test-challenge (-2.9 to +5.3, p = 0.57), i.e. not clearly different from noise. **Result (2026-12-08, DESIGN_CHOICES.md 14.2): p90 adapted playbook 28.0 / 8.9 (test-normal) and 10.1 / 4.3 (test-challenge) vs seed playbook 26.8 / 10.7 and 11.3 / 3.6 vs baseline 19.6 / 5.4 and 10.1 / 3.6. p90 vs seed: +1.2 and -1.2 TGC, all 95% intervals include zero, so learned adaptation shows no measurable benefit; the 32K guard trimmed 12.5% and 20.5% of calls (confound).** The first p90 submission had failed on a startup race and was resubmitted.

### 11.16 Why is our GPT-OSS AppWorld baseline below the paper's? (2026-12-07; details: DESIGN_CHOICES.md section 15)

Our baseline averages 15.5 against the paper's 34.6, while our ACE row (41.0) matches theirs (40.5). Confirmed: the baseline and the ACE condition use **different prompts and demonstrations** (7.7 KB, 1 demo vs 27 KB, 3 demos including one that ends without an answer), and 52% of baseline test-challenge failures are "answer returned for a task that expects none" against 11% for ACE; the seed playbook with the ACE prompt already scores 66.7 on dev against 31.6 for the baseline. Our baseline is also not the benchmark's official ReAct (different prompt, agent class, trimming). Untested hypotheses: the demos cause the no-answer behaviour; the paper used the official setup. Prepared (not yet run): the official ReAct agent on the 57 dev tasks, `appworld/jobs/official_react_dev.job`; deviations: chat completions (the UvA proxy has no Responses API), reasoning pass-back is accepted but dropped by the proxy, data 0.2.0 instead of 0.1.0 (3 dev tasks changed).
