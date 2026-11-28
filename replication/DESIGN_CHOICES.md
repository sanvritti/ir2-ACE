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
