"""Thin subclasses of the upstream ACE-AppWorld agents that add structured logging.

They change no behaviour: every override calls the upstream method and only records what happened. New agent types are
registered under new names ("*_logged") so our configs select them and upstream configs/classes stay untouched.

Events written to events_p<N>.jsonl (see runtime.EventLog), kinds:
  attempt_start, reflection, curator, playbook_update, task_result   (llm_call comes from runtime.py)
"""
import hashlib
import json
import re
import shutil
import time
from pathlib import Path

from appworld.common.constants import DEFAULT_EXPERIMENT_NAME
from appworld.common.path_store import path_store
from appworld.evaluator import evaluate_task

import appworld_experiments.code.ace.adaptation_react as adaptation_module
from appworld_experiments.code.ace.adaptation_agent import StarAgent
from appworld_experiments.code.ace.adaptation_react import SimplifiedReActStarAgent
from appworld_experiments.code.ace.base_agent import BaseAgent
from appworld_experiments.code.ace.base_react import BaseSimplifiedReActAgent
from appworld_experiments.code.ace.evaluation_agent import Agent
from appworld_experiments.code.ace.evaluation_react import SimplifiedReActAgent
from appworld_experiments.code.ace.playbook import extract_json_from_text

from replication.appworld.runtime import EVENTS, count_tokens, now

BULLET_ID = re.compile(r"^\[([a-z]+-\d+)\]", re.MULTILINE)
ALLOWED_SECTIONS = {
    "strategies_and_hard_rules", "apis_to_use_for_specific_information", "useful_code_snippets_and_templates",
    "common_mistakes_and_correct_strategies", "problem_solving_heuristics_and_workflows",
    "verification_checklist", "troubleshooting_and_pitfalls", "others",
}


def _sha(text):
    return hashlib.sha1((text or "").encode()).hexdigest()[:10]


class TaskLogging:
    """Mixin: tags LLM roles, tracks the attempt/step, archives every attempt, emits task_result."""

    run_dir = None          # set by the runner
    _attempt = 0

    def _tag_roles(self):
        for attr, role in (("generator_model", "generator"), ("reflector_model", "reflector"),
                           ("curator_model", "curator"), ("language_model", "generator")):
            model = getattr(self, attr, None)
            if model is not None:
                model.role = role

    def initialize(self, world):
        super().initialize(world)
        self._tag_roles()
        self._attempt += 1
        self._experiment_dir = Path(path_store.experiment_outputs) / (self._experiment_name or DEFAULT_EXPERIMENT_NAME)
        EVENTS.context.update(task_id=world.task_id, scenario_id=world.task_id.split("_")[0],
                              attempt=self._attempt, step=0)
        EVENTS.emit("attempt_start", playbook_tokens=count_tokens(getattr(self, "playbook", "") or ""),
                    playbook_sha=_sha(getattr(self, "playbook", "")))

    def next_execution_inputs_and_cost(self, *args, **kwargs):
        EVENTS.context["step"] = self.step_number
        return super().next_execution_inputs_and_cost(*args, **kwargs)

    def _task_output_dir(self, task_id):
        return Path(path_store.experiment_outputs) / (self._experiment_name or DEFAULT_EXPERIMENT_NAME) / "tasks" / task_id

    def _archive_previous_attempt(self):
        """AppWorld overwrites a task's output folder on every retry; keep each attempt's logs. Called when an attempt
        ends (adaptation: from curator_call, which runs right after the attempt) and once more when the task ends."""
        task_id = EVENTS.context.get("task_id")
        attempt = self._attempt
        if not task_id or attempt < 1 or self.run_dir is None or getattr(self, "_archived", None) == (task_id, attempt):
            return
        source = self._task_output_dir(task_id) / "logs"
        if source.exists():
            target = Path(self.run_dir) / "attempts" / task_id / f"a{attempt}"
            shutil.copytree(source, target, dirs_exist_ok=True)
        self._archived = (task_id, attempt)

    def solve_task(self, task_id, experiment_name=None):
        # Resume support (runner sets skip_first): tasks this process already finished are skipped, in order, so a run
        # that hit its time limit continues where it stopped. The playbook is reloaded by the runner. Positions, not task
        # ids, are used because adaptation can repeat tasks over epochs.
        self._calls_seen = getattr(self, "_calls_seen", 0) + 1
        if self._calls_seen <= getattr(self, "skip_first", 0):
            return
        self._experiment_name = experiment_name
        self._attempt = 0
        self._archived = None
        EVENTS.context.update(task_id=task_id, scenario_id=task_id.split("_")[0], attempt=0, step=0)
        start = now()
        error = None
        try:
            super().solve_task(task_id, experiment_name)
        except Exception as exception:     # one crashing task must not end a many-hour run; it is logged and counted as failed
            error = f"{type(exception).__name__}: {str(exception)[:300]}"
            EVENTS.emit("task_error", error=error)
        self._archive_previous_attempt()
        passes = failures = None
        try:
            tracker, _ = evaluate_task(task_id, experiment_name or DEFAULT_EXPERIMENT_NAME)
            passes, failures = len(tracker.passes), len(tracker.failures)
        except Exception as exception:  # evaluation problems are infrastructure failures, not task failures
            error = error or f"evaluation: {str(exception)[:300]}"
        crashed = error is not None
        success = False if crashed else ((failures == 0) if failures is not None else None)
        if failures is None and error is None:
            error = "evaluation failed"
        EVENTS.emit("task_result", success=success, tests_passed=passes, tests_failed=failures, error=error,
                    attempts=self._attempt, last_attempt_steps=self.step_number, seconds=round(now() - start, 1))
        EVENTS.context.pop("task_id", None)


@BaseAgent.register("base_react_logged")
class LoggedBaseReAct(TaskLogging, BaseSimplifiedReActAgent):
    pass


@Agent.register("ace_evaluation_react_logged")
class LoggedEvaluationReAct(TaskLogging, SimplifiedReActAgent):
    pass


@StarAgent.register("ace_adaptation_react_logged")
class LoggedAdaptationReAct(TaskLogging, SimplifiedReActStarAgent):
    """Adds playbook snapshots after every update, bullet provenance, rejected-update reasons and reflector output."""

    _update_count = 0
    _reflection_purpose = "retry"

    def reflector_call(self):
        text = super().reflector_call()
        parsed = extract_json_from_text(text) if text else None
        tags = parsed.get("bullet_tags") if isinstance(parsed, dict) else None
        # self.test_report is only current for the retry reflection (with GT) or in no-GT mode
        fresh_report = self._reflection_purpose == "retry" or not self.use_gt_code
        EVENTS.emit("reflection", purpose=self._reflection_purpose, text=text, bullet_tags=tags,
                    ground_truth_used=bool(self.world_gt_code), test_report=self.test_report if fresh_report else None)
        return text

    def curator_call(self):
        self._archive_previous_attempt()
        before = self.playbook or ""
        captured = {}
        original_generate = self.curator_model.generate

        def spy(*args, **kwargs):
            captured["messages"] = kwargs.get("messages") or (args[0] if args else None)
            output = original_generate(*args, **kwargs)
            captured["response"] = output.get("content")
            return output

        applied = []
        original_apply = adaptation_module.apply_curator_operations

        def apply_spy(playbook, operations, next_id):
            applied.append(operations)
            return original_apply(playbook, operations, next_id)

        self.curator_model.generate = spy
        adaptation_module.apply_curator_operations = apply_spy
        self._reflection_purpose = "for_curator"
        try:
            super().curator_call()
        finally:
            self.curator_model.generate = original_generate
            adaptation_module.apply_curator_operations = original_apply
            self._reflection_purpose = "retry"
        self._log_curator(before, captured, applied)

    def _log_curator(self, before, captured, applied):
        after = self.playbook or ""
        response = captured.get("response")
        outcome, reason, proposed, dropped = "no_change", None, None, []
        parsed = extract_json_from_text(response, "operations") if response else None
        if isinstance(parsed, dict) and isinstance(parsed.get("operations"), list):
            proposed = parsed["operations"]
        if not response:
            outcome, reason = "rejected", "empty_or_failed_curator_response"
        elif applied:
            outcome = "applied" if after != before else "no_change"
            kept = {(o.get("section"), o.get("content")) for o in applied[0]}
            dropped = [o for o in (proposed or []) if (o.get("section"), o.get("content")) not in kept
                       and isinstance(o, dict)]
        elif proposed is None:
            outcome, reason = "rejected", "no_valid_json_or_missing_operations"
        elif any(not isinstance(o, dict) or o.get("type") != "ADD" or {"type", "section", "content"} - set(o)
                 for o in proposed):
            outcome, reason = "rejected", "schema_error_or_non_ADD_operation"
        elif proposed:
            outcome, reason = "rejected", "all_operations_in_disallowed_sections"
        else:
            outcome = "no_operations_proposed"
        EVENTS.emit("curator", outcome=outcome, reason=reason, raw_response=response, proposed_operations=proposed,
                    dropped_operations=[{"section": d.get("section"), "content": d.get("content")} for d in dropped],
                    n_applied=sum(len(o) for o in applied),
                    prompt=(captured.get("messages") or [{}])[-1].get("content"),
                    playbook_sha_before=_sha(before), playbook_sha_after=_sha(after))
        if after != before:
            self._update_count += 1
            old_ids = set(BULLET_ID.findall(before))
            added = []
            section = None
            for line in after.splitlines():
                if line.startswith("##"):
                    section = line.strip("# ").strip()
                m = BULLET_ID.match(line)
                if m and m.group(1) not in old_ids:
                    added.append({"id": m.group(1), "section": section, "text": line.split("::")[-1].strip()
                                  if "::" in line else line[len(m.group(0)):].strip()})
            snapshots = Path(self.run_dir) / "playbooks"
            snapshots.mkdir(parents=True, exist_ok=True)
            (snapshots / f"v{self._update_count:04d}.txt").write_text(after)
            EVENTS.emit("playbook_update", version=self._update_count, bullets_added=added,
                        n_bullets=len(set(BULLET_ID.findall(after))), playbook_tokens=count_tokens(after),
                        source={"task_id": EVENTS.context.get("task_id"), "attempt": self._attempt})
