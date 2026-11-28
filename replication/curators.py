"""Curator variants for the controlled comparison. Each is a drop-in for `ace.core.Curator`:
the ACE training loop is identical across conditions, only `curate()` differs.

  AppendCurator  - E2: append every reflection's key insight verbatim (no LLM call, no dedup).
  RewriteCurator - E4: the curator LLM rewrites the whole playbook each step (no delta edits).
  (E3, full ACE, is the unmodified upstream Curator that emits ADD deltas.)
"""
import re

import openai

from llm import timed_llm_call
from utils import count_tokens
from logger import log_curator_failure
from playbook_utils import (apply_curator_operations, extract_json_from_text,
                            get_next_global_id, parse_playbook_line)


class AppendCurator:
    SECTION = "strategies_and_insights"
    model = "none (no LLM call)"

    def curate(self, current_playbook, recent_reflection, next_global_id=1, **_):
        parsed = extract_json_from_text(recent_reflection) if recent_reflection else None
        insight = parsed.get("key_insight", "").strip() if isinstance(parsed, dict) else ""
        if not insight:
            return current_playbook, next_global_id, [], {}
        op = {"type": "ADD", "section": self.SECTION, "content": insight}
        playbook, next_id = apply_curator_operations(current_playbook, [op], next_global_id)
        return playbook, next_id, [op], {}


REWRITE_PROMPT = """You are a master curator of knowledge. Your job is to maintain a playbook that will be used to help answer similar questions, based on a reflection from a previous attempt.

**Context:**
- The reflection is generated using ground truth answers that will NOT be available when the playbook is being used. So the playbook must help its user produce predictions that likely align with ground truth.

**Instructions:**
- Review the current playbook and the reflection, then output the COMPLETE updated playbook.
- Add new insights from the reflection, and you may merge, rewrite or delete existing bullets to keep the playbook concise and accurate.
- Keep the exact format: section headers start with "## " and every bullet is one line `[id] helpful=X harmful=Y :: content`.
- Keep the existing section headers. Keep ids and helpful/harmful counts of bullets you retain. Give new bullets ids of the form `<prefix>-<5 digit number>` using numbers from {next_id} upwards.
- Total playbook budget: {token_budget} tokens. Training progress: sample {current_step} out of {total_samples}.

**Recent Reflection:**
{recent_reflection}

**Current Playbook:**
{current_playbook}

**Question Context:**
{question_context}

Output ONLY the complete updated playbook between <playbook> and </playbook> tags, with no other text.
"""


CONTEXT_LEN = 32768       # vLLM --max-model-len in jobs/env.sh
TOKEN_MARGIN = 1.15       # our cl100k count undercounts Qwen tokens
MIN_OUTPUT = 2048


COMPRESS_NOTE = """

**IMPORTANT:** the playbook below is {size} tokens, over the hard budget of {budget}. Output a version under
{budget} tokens: merge overlapping bullets and delete redundant, vague or low-value ones. Keep the most useful bullets."""


class PromptTooLong(Exception):
    def __init__(self, room):
        self.room = room


class RewriteCurator:
    """enforce_budget: a rewrite over `token_budget` tokens gets one compression retry, then is rejected.
    Without it the budget in the prompt is only a hint, which the model ignores (pilot: 10.6k vs 8k)."""

    def __init__(self, client, model, max_tokens=4096, api_provider="local", enforce_budget=False):
        self.client, self.model, self.max_tokens, self.api_provider = client, model, max_tokens, api_provider
        self.enforce_budget = enforce_budget

    def curate(self, current_playbook, recent_reflection, question_context, current_step,
               total_samples, token_budget, log_dir=None, call_id="curate",
               next_global_id=1, use_json_mode=False, **_):
        def ask(playbook, suffix, call_suffix=""):
            prompt = REWRITE_PROMPT.format(
                next_id=next_global_id, token_budget=token_budget, current_step=current_step,
                total_samples=total_samples, recent_reflection=recent_reflection,
                current_playbook=playbook, question_context=question_context)
            if suffix:
                prompt += suffix
            room = CONTEXT_LEN - int(count_tokens(prompt) * TOKEN_MARGIN) - 64
            if room < MIN_OUTPUT:
                raise PromptTooLong(room)
            return timed_llm_call(self.client, self.api_provider, self.model, prompt, role="curator",
                                  call_id=call_id + call_suffix, max_tokens=min(self.max_tokens, room),
                                  log_dir=log_dir)

        call_info = {}
        try:
            response, call_info = ask(current_playbook, "")
            new_playbook = self._extract_playbook(response)
            problem = self._validate(current_playbook, new_playbook)
            if not problem and self.enforce_budget and count_tokens(new_playbook) > token_budget:
                note = COMPRESS_NOTE.format(size=count_tokens(new_playbook), budget=token_budget)
                response, call_info = ask(new_playbook, note, "_compress")
                new_playbook = self._extract_playbook(response)
                problem = self._validate(current_playbook, new_playbook)
                if not problem and count_tokens(new_playbook) > token_budget:
                    problem = "rewrite_over_budget"
        except PromptTooLong as e:
            response, problem = f"(not sent: only {e.room} tokens left in context)", "rewrite_prompt_too_long"
        except openai.BadRequestError as e:
            response, problem = str(e), "rewrite_context_error"
        if problem:
            log_curator_failure(log_dir, current_step, problem, response, 0)
            return current_playbook, next_global_id, [], call_info
        return (new_playbook, max(next_global_id, get_next_global_id(new_playbook)),
                [{"type": "REWRITE"}], call_info)

    @staticmethod
    def _extract_playbook(response):
        match = re.search(r"<playbook>(.*?)</playbook>", response, re.DOTALL)
        if not match:
            return None
        lines = [ln.rstrip() for ln in match.group(1).strip().split("\n")]
        return "\n".join(ln for ln in lines if ln.startswith("##") or parse_playbook_line(ln) or not ln.strip())

    @staticmethod
    def _validate(old, new):
        if new is None:
            return "rewrite_no_playbook_tags"  # typically truncated at max_tokens
        old_headers = {ln.strip() for ln in old.split("\n") if ln.startswith("##")}
        new_headers = {ln.strip() for ln in new.split("\n") if ln.startswith("##")}
        if not old_headers <= new_headers:
            return "rewrite_dropped_sections"
        return None
