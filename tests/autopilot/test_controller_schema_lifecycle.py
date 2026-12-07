"""Workflow lifecycle, task and job shapes accepted by the controller schema."""

from __future__ import annotations

import copy
import hashlib
import sys
import unittest
from collections.abc import Callable
from pathlib import Path

from controller_owner_support import OwnerCLITest
from controller_review_support import git
from controller_test_support import WORKFLOW, frozen_state

ROOT = Path(__file__).resolve().parents[2]
CONTROLLER = ROOT / "plugins" / "autopilot" / "controller"
sys.path.insert(0, str(CONTROLLER))

from autopilot_state import files, schema

DEFAULT_WORKFLOW = {"batch": None, "work": None, "tasks": [],
                    "review": {"cap": 2}, "recovery": None, "jobs": []}
# Optional on a stored job spec, required from a caller (schema._JOB_SPEC_REQUIRED).
JOB_METADATA = ("source_digest", "resource_digest", "permitted_operations")


def task(task_id: str, status: str, depends_on: list) -> dict:
    return {"id": task_id, "subject": f"Subject of {task_id}", "status": status,
            "depends_on": depends_on, "attempts": []}


def job(job_id: str, role: str, depends_on: list, claimed_by: object,
        claim_epoch: object) -> dict:
    return {
        "spec": {"job_id": job_id, "role": role, "depends_on": depends_on,
                 "input_digests": ["a" * 64, "b" * 64], "isolation": "worktree",
                 "tier": "opus", "effort": "high", "source_digest": "c" * 64,
                 "resource_digest": "d" * 64, "permitted_operations": ["read", "write"]},
        "claimed_by": claimed_by, "claim_epoch": claim_epoch, "exit_fact": None,
    }


def valid_tasks() -> list:
    return [task("task-1", "pending", []),
            task("task-2", "in_progress", ["task-1"]),
            task("task-3", "completed", ["task-1", "task-2"]),
            task("task-4", "aborted", [])]


def valid_jobs() -> list:
    return [job("job-1", "builder", [], None, None),
            job("job-2", "reviewer", ["job-1"], "worker-2", 3)]


def batch() -> dict:
    return {"completed_prds": ["00012-x.md"], "parks_consecutive": 0}


def work(lane: object, lane_reason: object) -> dict:
    return {"prd": "00019-autopilot-controller-lifecycle-v1.md", "source": "wip",
            "entered_at": "2026-11-16T10:00:00Z", "phase": "build",
            "completed_phases": ["plan"], "lane": lane, "lane_reason": lane_reason}


def recovery() -> dict:
    return {"op": "advance", "boundary": "review"}


def state_with(**workflow: object) -> dict:
    value = frozen_state()
    value["workflow"].update(copy.deepcopy(workflow))
    return value


class WorkflowLifecycleSchemaTest(unittest.TestCase):
    def assert_invalid(self, value: object) -> None:
        with self.assertRaises(schema.SchemaError):
            schema.validate_state(value)

    def assert_valid(self, value: dict) -> None:
        original = copy.deepcopy(value)
        self.assertEqual(schema.validate_state(value), original)

    def test_untouched_default_workflow_is_still_accepted(self) -> None:
        self.assertEqual(WORKFLOW, DEFAULT_WORKFLOW)
        value = frozen_state()
        value["workflow"] = copy.deepcopy(DEFAULT_WORKFLOW)
        self.assert_valid(value)
        fresh = schema.new_state(repo_root=Path("/project"), project_id="c" * 64,
                                 workflow_id="lifecycle")
        self.assertEqual(schema.validate_state(fresh)["workflow"], DEFAULT_WORKFLOW)

    def test_accepts_task_records_in_every_status_and_returns_independent_copy(self) -> None:
        value = state_with(tasks=valid_tasks())
        original = copy.deepcopy(value)
        validated = schema.validate_state(value)
        self.assertEqual(validated, original)
        self.assertEqual([item["status"] for item in validated["workflow"]["tasks"]],
                         ["pending", "in_progress", "completed", "aborted"])
        validated["workflow"]["tasks"][1]["depends_on"].append("local mutation")
        validated["workflow"]["tasks"].pop()
        self.assertEqual(value, original)
        self.assert_valid(state_with(tasks=[task("only", "completed", [])]))
        self.assert_valid(state_with(tasks=[]))

    def test_rejects_task_status_outside_the_four_lifecycle_values(self) -> None:
        for status in ("complete", "completed-extra", "Completed", "in-progress",
                       "inprogress", "pending_extra", "abort", "", None, 1):
            for index in (0, 1, 2, 3):
                tasks = valid_tasks()
                tasks[index]["status"] = status
                with self.subTest(status=status, index=index):
                    self.assert_invalid(state_with(tasks=tasks))

    def test_rejects_non_string_task_ids_and_dependency_entries(self) -> None:
        for task_id in (7, None, True, ["task-1"], {"id": "task-1"}):
            for index in (0, 1, 2, 3):
                tasks = valid_tasks()
                tasks[index]["id"] = task_id
                with self.subTest(task_id=task_id, index=index):
                    self.assert_invalid(state_with(tasks=tasks))
        for depends_on in ([7], [None], ["task-1", 7], [["task-1"]], "task-1",
                           None, {}, "", 0):
            tasks = valid_tasks()
            tasks[2]["depends_on"] = depends_on
            with self.subTest(depends_on=depends_on):
                self.assert_invalid(state_with(tasks=tasks))

    def test_rejects_task_records_missing_a_field_or_not_objects(self) -> None:
        for key in ("id", "subject", "status", "depends_on", "attempts"):
            tasks = valid_tasks()
            del tasks[1][key]
            with self.subTest(missing=key):
                self.assert_invalid(state_with(tasks=tasks))
        tasks = valid_tasks()
        tasks[1]["unknown"] = None
        with self.subTest(extra="unknown"):
            self.assert_invalid(state_with(tasks=tasks))
        for tasks in (["task"], [valid_tasks()[0], "task"], {"task-1": valid_tasks()[0]}):
            with self.subTest(tasks=tasks):
                self.assert_invalid(state_with(tasks=tasks))

    def test_rejects_task_subject_not_a_non_empty_string_and_attempts_not_a_list(self) -> None:
        for field, values in (("subject", (7, None, "", ["subject"])),
                              ("attempts", ("x", None, {}, 0, ("attempt",)))):
            for bad in values:
                for index in (0, 1, 2, 3):
                    tasks = valid_tasks()
                    tasks[index][field] = bad
                    with self.subTest(field=field, bad=bad, index=index):
                        self.assert_invalid(state_with(tasks=tasks))

    def test_accepts_job_records_claimed_and_unclaimed(self) -> None:
        value = state_with(jobs=valid_jobs())
        original = copy.deepcopy(value)
        validated = schema.validate_state(value)
        self.assertEqual(validated, original)
        jobs = validated["workflow"]["jobs"]
        self.assertEqual([item["spec"]["job_id"] for item in jobs], ["job-1", "job-2"])
        self.assertEqual([(item["claimed_by"], item["claim_epoch"]) for item in jobs],
                         [(None, None), ("worker-2", 3)])
        jobs[0]["spec"]["input_digests"].append("local mutation")
        self.assertEqual(value, original)
        self.assert_valid(state_with(jobs=[job("job-solo", "tester", [], "worker-9", 0)]))
        self.assert_valid(state_with(jobs=[]))

    def test_rejects_jobs_missing_or_with_non_string_job_id(self) -> None:
        for index in (0, 1):
            jobs = valid_jobs()
            del jobs[index]["spec"]["job_id"]
            with self.subTest(missing_at=index):
                self.assert_invalid(state_with(jobs=jobs))
        for job_id in (7, None, True, ["job-1"], {"job_id": "job-1"}):
            for index in (0, 1):
                jobs = valid_jobs()
                jobs[index]["spec"]["job_id"] = job_id
                with self.subTest(job_id=job_id, index=index):
                    self.assert_invalid(state_with(jobs=jobs))
        for jobs in (["job"], [valid_jobs()[0], "job"], {"job-1": valid_jobs()[0]}):
            with self.subTest(jobs=jobs):
                self.assert_invalid(state_with(jobs=jobs))

    def test_batch_work_and_recovery_reject_values_that_are_neither_null_nor_object(self) -> None:
        for key in ("batch", "work", "recovery"):
            self.assert_valid(state_with(**{key: None}))
            for replacement in ([], ["batch"], "batch", 0, 1, True, False, 1.5):
                with self.subTest(key=key, replacement=replacement):
                    self.assert_invalid(state_with(**{key: replacement}))

    def assert_rejects_shape_breaks(self, key: str, valid: dict, bad_values: dict,
                                    wrap: Callable[[dict], object] = lambda record: record) -> None:
        for field in valid:
            broken = copy.deepcopy(valid)
            del broken[field]
            with self.subTest(key=key, missing=field):
                self.assert_invalid(state_with(**{key: wrap(broken)}))
        with self.subTest(key=key, extra="unknown"):
            self.assert_invalid(state_with(**{key: wrap({**valid, "unknown": None})}))
        for field, values in bad_values.items():
            for bad in values:
                with self.subTest(key=key, field=field, bad=bad):
                    self.assert_invalid(state_with(**{key: wrap({**valid, field: bad})}))

    def test_rejects_job_and_job_spec_records_with_missing_extra_or_mistyped_fields(self) -> None:
        claimed = valid_jobs()[1]
        self.assert_rejects_shape_breaks("jobs", claimed, {
            "claimed_by": [7, ["worker-2"], {"id": "worker-2"}],
            "claim_epoch": ["3", 1.5, [3], {"epoch": 3}],
            "exit_fact": ["done", 7, ["done"]],
        }, wrap=lambda record: [valid_jobs()[0], record])

        def with_spec(spec: dict) -> list:
            return [valid_jobs()[0], {**valid_jobs()[1], "spec": spec}]

        spec = claimed["spec"]
        stored = {field: value for field, value in spec.items() if field not in JOB_METADATA}
        self.assert_rejects_shape_breaks("jobs", stored, {
            "role": [None, 7, ["builder"]],
            "depends_on": ["job-1", None, {}, [7], [None], ["job-1", 7]],
            "input_digests": ["a" * 64, None, {}, [7], [None]],
            "isolation": [None, 7, ["worktree"]],
            "tier": [None, 7, ["opus"]],
            "effort": [None, 7, ["high"]],
            "source_digest": [None, 7, "c" * 63, "C" * 64, ["c" * 64]],
            "resource_digest": [None, 7, "d" * 63, "D" * 64, ["d" * 64]],
            "permitted_operations": [[], None, "read", [7], [""], ["read", None]],
        }, wrap=with_spec)
        # A row stored before the metadata keys existed still validates, so each
        # one is optional on a stored spec while a present value is checked above.
        for field in JOB_METADATA:
            with self.subTest(stored_without=field):
                self.assert_valid(state_with(jobs=with_spec(
                    {name: value for name, value in spec.items() if name != field})))

    def test_accepts_populated_batch_and_rejects_malformed_batch(self) -> None:
        self.assert_valid(state_with(batch=batch()))
        self.assert_valid(state_with(batch={"completed_prds": [], "parks_consecutive": 3}))
        self.assert_rejects_shape_breaks("batch", batch(), {
            "completed_prds": ["00012-x.md", None, {"prd": "00012-x.md"}, 0,
                               [None], [None, 0], ["00012-x.md", 7]],
            "parks_consecutive": ["0", None, 1.5, [0], -1],
        })

    def test_accepts_populated_work_and_rejects_malformed_work(self) -> None:
        self.assert_valid(state_with(work=work("solo", "docs-only diff")))
        self.assert_valid(state_with(work=work(None, None)))
        self.assert_valid(state_with(work={**work(None, None), "source": "backlog"}))
        self.assert_rejects_shape_breaks("work", work("solo", "docs-only diff"), {
            "source": ["done", "WIP", "Backlog", "hold", "", None],
            "completed_phases": ["plan", None, {"plan": True}, [1, None], ["plan", 7]],
            "prd": [None, 7, ["00019-autopilot-controller-lifecycle-v1.md"]],
            "entered_at": [None, 7, ["2026-11-16T10:00:00Z"]],
            "phase": [None, 7, ["build"]],
            "lane": [7, ["solo"], {"lane": "solo"}],
            "lane_reason": [7, ["docs-only diff"], {"reason": "docs-only diff"}],
        })

    def test_accepts_populated_recovery_and_rejects_malformed_recovery(self) -> None:
        self.assert_valid(state_with(recovery=recovery()))
        self.assert_rejects_shape_breaks("recovery", recovery(), {
            "op": [None, 1, ["advance"], ""],
            "boundary": [None, 1, {"name": "review"}, ""],
        })

    def test_review_requires_an_integer_cap_and_rejects_unknown_keys(self) -> None:
        # AP00020 drops the frozen cap (design "state $defs drop cap const 2").
        for cap in (2, 3, 8):
            self.assert_valid(state_with(review={"cap": cap}, tasks=valid_tasks(),
                                         jobs=valid_jobs()))
        for review in ({"cap": -1}, {"cap": True}, {"cap": 1.5},
                       {"cap": "2"}, {"cap": None}, {"cap": 2, "cap_extra": 2},
                       {"cap": 2, "unknown": 0}, {"cap_extra": 2}, {}, None, [2], 2):
            for populated in (False, True):
                workflow = {"review": review}
                if populated:
                    workflow.update(tasks=valid_tasks(), jobs=valid_jobs())
                with self.subTest(review=review, populated=populated):
                    self.assert_invalid(state_with(**workflow))

    def test_workflow_rejects_unknown_and_missing_keys_when_populated(self) -> None:
        for field in ("batch_extra", "tasks_extra", "phase", "next_phase"):
            for populated in (False, True):
                value = state_with(tasks=valid_tasks(), jobs=valid_jobs()) if populated \
                    else frozen_state()
                value["workflow"][field] = None
                with self.subTest(field=field, populated=populated):
                    self.assert_invalid(value)
        for key in DEFAULT_WORKFLOW:
            value = state_with(tasks=valid_tasks(), jobs=valid_jobs())
            del value["workflow"][key]
            with self.subTest(missing=key):
                self.assert_invalid(value)


WORKFLOW_RESULTS = {
    "prd.enter": {"prd": "00002-b.md", "source": "backlog"},
    "phase.handoff": {"phase": "done", "next_phase": ""},
    "prd.complete": {"prd": "00002-b.md"},
    "prd.stall": {"operation_id": "op-1", "kind": "stall", "replayed": False,
                  "systemic_halt": False},
    "prd.park": {"operation_id": "op-2", "kind": "park", "replayed": True,
                 "systemic_halt": True},
    "prd.defer": {"operation_id": "op-3", "kind": "defer", "replayed": False,
                  "systemic_halt": False},
    "task.replace": {"task_count": 0},
    "task.attempt": {"task_id": "task-1", "status": "in_progress", "attempts": 2},
    "lane.route": {"lane": "fast-track", "reason": "card_sized"},
    "policy.bind": {"lane": "full", "lane_reason": "design"},
    "job.plan": {"job_count": 3},
    "job.claim": {"job_id": "job-1", "claimed_by": "operator-synthetic", "claim_epoch": 0},
    "job.next": {**job("job-1", "builder", [], None, None)["spec"],
                 "instruction": "run job job-1 (builder)"},
}


def state_with_result(result: object) -> dict:
    value = frozen_state()
    receipt = copy.deepcopy(value["receipts"]["open-synthetic"])
    receipt["request_digest"] = "d" * 64
    receipt["response"]["result"] = result
    value["receipts"]["workflow-result"] = receipt
    return value


class WorkflowReceiptResultTest(unittest.TestCase):
    def test_receipts_retain_every_lifecycle_task_policy_and_job_result_shape(self) -> None:
        for operation, result in WORKFLOW_RESULTS.items():
            value = state_with_result(result)
            with self.subTest(operation=operation):
                self.assertEqual(schema.validate_state(value), value)

    def test_receipts_reject_unknown_and_malformed_workflow_results(self) -> None:
        bad = [
            {}, {"unknown": 1}, {"prd": "00002-b.md", "extra": None},
            {"prd": "00002-b.md", "source": "hold"}, {"prd": ""},
            {"phase": "", "next_phase": "review"}, {"phase": "done", "next_phase": None},
            {**WORKFLOW_RESULTS["prd.stall"], "kind": "complete"},
            {**WORKFLOW_RESULTS["prd.stall"], "replayed": 0},
            {**WORKFLOW_RESULTS["prd.stall"], "operation_id": ""},
            {"task_count": -1}, {"job_count": True},
            {**WORKFLOW_RESULTS["task.attempt"], "status": "done"},
            {**WORKFLOW_RESULTS["task.attempt"], "attempts": "2"},
            {"lane": "turbo", "reason": "override"}, {"lane": "full", "reason": ""},
            {"lane": "solo", "lane_reason": None},
            {**WORKFLOW_RESULTS["job.claim"], "claimed_by": None},
            {**WORKFLOW_RESULTS["job.claim"], "claim_epoch": -1},
        ]
        for result in bad:
            with self.subTest(result=result):
                with self.assertRaises(schema.SchemaError):
                    schema.validate_state(state_with_result(result))


# -- protocol.apply end to end: every WORKFLOW_RESULTS operation, for real --------

PRD_ENTER_COMPLETE = "00011-complete.md"
PRD_DEFER_PARK = "00012-defer-park.md"
PRD_STALL = "00013-stall.md"
BUCKETS = ("backlog", "wip", "hold", "done")

CARD_SIZED_FRONTMATTER = {"design": "skip", "named_paths": ["src/app/render.py"],
                          "production_paths": ["src/app/render.py"], "plan_cards": 1}


def job_spec(job_id: str) -> dict:
    return {"job_id": job_id, "role": "builder", "depends_on": [],
            "input_digests": ["a" * 64], "isolation": "worktree", "tier": "opus",
            "effort": "high", "source_digest": "c" * 64, "resource_digest": "d" * 64,
            "permitted_operations": ["read", "write"]}


# One corruption per result field name; the same field name means the same
# schema check (_identity, _text, _counter, ...) in every operation's shape.
RESULT_FIELD_CORRUPTIONS = {
    "prd": "", "source": "hold", "phase": "", "next_phase": None,
    "operation_id": "", "kind": "complete", "replayed": 0, "systemic_halt": 0,
    "task_count": -1, "job_count": True, "task_id": "", "status": "done",
    "attempts": "2", "lane": "turbo", "reason": "", "lane_reason": None,
    "job_id": "", "claimed_by": None, "claim_epoch": -1,
    "role": "", "depends_on": "job-1", "input_digests": ["zz"], "isolation": "",
    "tier": "", "effort": "", "source_digest": "zz", "resource_digest": "zz",
    "permitted_operations": [], "instruction": "",
}


class WorkflowReceiptResultDispatchTest(OwnerCLITest):
    """Every WORKFLOW_RESULTS operation, dispatched for real, rejects a corrupted result.

    Each operation runs through the real protocol/reducer path (apply_locked or
    apply_unlocked's saga), with the minimal realistic precondition it needs, so
    the receipt checked below is one the controller actually produced.
    """

    def setUp(self) -> None:
        super().setUp()
        for name in BUCKETS:
            (self.root / files.PRD_ROOT / name).mkdir(parents=True)
        for prd in (PRD_ENTER_COMPLETE, PRD_DEFER_PARK, PRD_STALL):
            (self.root / files.PRD_ROOT / "backlog" / prd).write_text(f"---\n---\n# {prd}\n")
        # A real HEAD, so the review->done gate can bind a close to the code;
        # the private controller directory stays out of the tracked tree.
        (self.root / ".gitignore").write_text(".autopilot/\n")
        git(self.root, "init", "-q", "-b", "master")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "entry base")
        _, opened, self.operator = self.bootstrap()
        self.actor_id = opened["result"]["actor_id"]

    def _seed_converged_close(self) -> None:
        """Seed the converged close of the current review round at HEAD (the
        close-row shape `review.close` appends): the precondition the
        review->done `converged` handoff checks, not itself under test here."""
        state = self.state()
        work, review = state["workflow"]["work"], state["workflow"]["review"]
        self.assertEqual(work["phase"], "review")
        prd_bytes = (self.root / files.PRD_ROOT / "wip" / PRD_ENTER_COMPLETE).read_bytes()
        prd_sha256 = hashlib.sha256(prd_bytes).hexdigest()
        self.assertEqual(work["prd_sha256"], prd_sha256)
        head = git(self.root, "rev-parse", "HEAD")
        # No review.stage ran, so the first round's key may be unset yet.
        review.setdefault("generation", 0)
        review.setdefault("cycle", 1)
        review.setdefault("closes", []).append({
            "seq": work.get("stage_seq", 1), "revision": state["revision"],
            "generation": review["generation"], "cycle": review["cycle"],
            "lane": work["lane"], "outcome": "converged", "proof": "claimant-reported",
            "evidence_sha256": hashlib.sha256(b"converged").hexdigest(),
            "context_sha256": hashlib.sha256(b"context").hexdigest(),
            "prd_sha256": prd_sha256, "head_sha": head,
            "tree_sha": git(self.root, "rev-parse", f"{head}^{{tree}}"),
            "verification_revision": None, "results": [], "custody_op_id": None})
        self.assertEqual(state["workflow"].setdefault("verification", []), [])
        self.assertEqual(state["workflow"].get("custody", []), [])
        self.assertEqual(state["workflow"]["jobs"], [])
        self.seed(state)

    def call(self, name: str, payload: dict) -> tuple[dict, dict]:
        request = self.request(self.operator, name, f"{name}-{self.state()['revision']}",
                               payload)
        response = self.response(self.apply(request, self.operator))
        state = self.state()
        self.assertEqual(response["revision"], state["revision"])
        self.assertEqual(state["receipts"][request["request_id"]]["response"], response)
        return request, response

    def assert_rejects_corrupted_result(self, operation: str, request_id: str,
                                        result: dict) -> None:
        for field in result:
            corrupted = copy.deepcopy(self.state())
            corrupted["receipts"][request_id]["response"]["result"][field] = \
                RESULT_FIELD_CORRUPTIONS[field]
            with self.subTest(operation=operation, field=field):
                with self.assertRaises(schema.SchemaError):
                    schema.validate_state(corrupted)

    def _dispatch_lane_and_jobs(self) -> list[tuple[str, str, dict]]:
        checks = []
        request, response = self.call("lane.route", {"prd_frontmatter": CARD_SIZED_FRONTMATTER})
        self.assertEqual(response["result"], {"lane": "fast-track", "reason": "card_sized"})
        checks.append(("lane.route", request["request_id"], response["result"]))
        request, response = self.call("job.plan", {"jobs": [job_spec("build")]})
        self.assertEqual(response["result"], {"job_count": 1})
        checks.append(("job.plan", request["request_id"], response["result"]))
        request, response = self.call("job.next", {})
        self.assertEqual(response["result"], {**job_spec("build"),
                                              "instruction": "run job build (builder)"})
        checks.append(("job.next", request["request_id"], response["result"]))
        request, response = self.call("job.claim", {"job_id": "build"})
        self.assertEqual(response["result"], {"job_id": "build", "claimed_by": self.actor_id,
                                              "claim_epoch": 0})
        checks.append(("job.claim", request["request_id"], response["result"]))
        return checks

    def _dispatch_prd_lifecycle(self) -> list[tuple[str, str, dict]]:
        checks = []
        request, response = self.call("prd.enter", {"prds": [PRD_ENTER_COMPLETE]})
        self.assertEqual(response["result"], {"prd": PRD_ENTER_COMPLETE, "source": "backlog"})
        checks.append(("prd.enter", request["request_id"], response["result"]))
        request, response = self.call("policy.bind", {"lane": "full", "reason": "design"})
        self.assertEqual(response["result"], {"lane": "full", "lane_reason": "design"})
        checks.append(("policy.bind", request["request_id"], response["result"]))
        plan = [{"id": "a", "subject": "work", "status": "pending", "depends_on": []}]
        request, response = self.call("task.replace", {"tasks": plan, "allow_expansion": False})
        self.assertEqual(response["result"], {"task_count": 1})
        checks.append(("task.replace", request["request_id"], response["result"]))
        request, response = self.call("task.attempt", {"id": "a", "implementor": "devon",
                                                        "outcome": "completed"})
        self.assertEqual(response["result"], {"task_id": "a", "status": "pending",
                                              "attempts": 1})
        checks.append(("task.attempt", request["request_id"], response["result"]))
        # `tasks_done` requires every task row finished, so drive task "a" to
        # completed through the public task operations before the handoff.
        self.call("task.start", {"id": "a"})
        _, finished = self.call("task.finish", {"id": "a", "outcome": "completed"})
        self.assertEqual(finished["result"], {"task_id": "a", "status": "completed",
                                              "attempts": 1})
        self.call("phase.handoff", {"phase": "build", "next_phase": "review",
                                    "outcome": "tasks_done"})
        self._seed_converged_close()
        request, response = self.call("phase.handoff", {"phase": "review", "next_phase": "done",
                                                         "outcome": "converged"})
        self.assertEqual(response["result"], {"phase": "done", "next_phase": "done"})
        checks.append(("phase.handoff", request["request_id"], response["result"]))
        request, response = self.call("prd.complete", {})
        self.assertEqual(response["result"], {"prd": PRD_ENTER_COMPLETE})
        checks.append(("prd.complete", request["request_id"], response["result"]))
        return checks

    def _dispatch_defer_park_and_stall(self) -> list[tuple[str, str, dict]]:
        checks = []
        self.call("prd.enter", {"prds": [PRD_DEFER_PARK]})
        request, response = self.call("prd.defer", {"prd": PRD_DEFER_PARK,
                                                     "record": {"type": "deferred_decision"}})
        self.assertEqual(response["result"]["kind"], "defer")
        checks.append(("prd.defer", request["request_id"], response["result"]))
        request, response = self.call("prd.park", {"prd": PRD_DEFER_PARK, "site": "wrapper_died",
                                                    "detail": "session ended"})
        self.assertEqual(response["result"]["kind"], "park")
        checks.append(("prd.park", request["request_id"], response["result"]))
        self.call("prd.enter", {"prds": [PRD_STALL]})
        request, response = self.call("prd.stall", {"prd": PRD_STALL, "site": "cap_regression",
                                                     "detail": "review cap hit"})
        self.assertEqual(response["result"]["kind"], "stall")
        checks.append(("prd.stall", request["request_id"], response["result"]))
        return checks

    def test_dispatches_all_thirteen_operations_and_rejects_each_corrupted_result(self) -> None:
        checks = (self._dispatch_lane_and_jobs() + self._dispatch_prd_lifecycle()
                 + self._dispatch_defer_park_and_stall())
        self.assertEqual({operation for operation, _, _ in checks}, set(WORKFLOW_RESULTS))
        for operation, request_id, result in checks:
            self.assert_rejects_corrupted_result(operation, request_id, result)


if __name__ == "__main__":
    unittest.main()
