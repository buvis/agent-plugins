"""PRD frontmatter, candidate selection and the lifecycle reducers."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

import pytest
from controller_cli_support import private_path, tree
from controller_owner_support import OwnerCLITest
from controller_review_support import add_round_close, git

ROOT = Path(__file__).resolve().parents[2]
CONTROLLER = ROOT / "plugins" / "autopilot" / "controller"
sys.path.insert(0, str(CONTROLLER))

from autopilot_state import actors, files, lane, lifecycle, policy, schema
from autopilot_state.frontmatter import (
    MALFORMED_WARNING,
    command_for,
    defaults,
    overwrite_warnings,
    parse,
)
from autopilot_state.protocol import ProtocolError
from autopilot_state.store import StateStore

PRD = """---
catchup: skip
design: skip
rework_cap: 4
design_gate: user
pause_on_ambiguity: true
default_model: opus
eligibility: "test -f docs/x.md"
---
# PRD body
"""


class ParseTest(unittest.TestCase):
    def test_reads_every_declared_field_from_the_frontmatter_block(self) -> None:
        fields, warnings = parse(PRD, available_tiers={"opus", "sonnet"})
        self.assertEqual(fields, {
            "catchup_mode": "skip",
            "design_mode": "skip",
            "rework_cap": 4,
            "design_gate": "user",
            "pause_on_ambiguity": True,
            "tier": "opus",
        })
        self.assertEqual(warnings, [])

    def test_fills_absent_fields_with_defaults(self) -> None:
        self.assertEqual(defaults(),
                         {"catchup_mode": "run", "design_mode": "run", "rework_cap": 2})
        fields, warnings = parse("---\ntitle: x\n---\n")
        self.assertEqual(fields, defaults())
        self.assertEqual(warnings, [])

    def test_missing_block_defaults_with_malformed_warning(self) -> None:
        fields, warnings = parse("# no frontmatter\n")
        self.assertEqual(fields, defaults())
        self.assertEqual(warnings, [MALFORMED_WARNING])

    def test_closing_fence_beyond_head_window_is_malformed(self) -> None:
        text = "---\n" + "x: y\n" * 20 + "catchup: skip\n---\n"
        self.assertEqual(parse(text), (defaults(), [MALFORMED_WARNING]))

    def test_invalid_values_keep_defaults_and_warn(self) -> None:
        text = "---\ncatchup: maybe\nrework_cap: 0\ndefault_model: opus\n---\n"
        fields, warnings = parse(text)
        self.assertEqual(fields, defaults())
        self.assertEqual(len(warnings), 3)
        self.assertIn("catchup='maybe'", warnings[0])
        self.assertIn("rework_cap='0'", warnings[1])
        self.assertIn("tier 'opus' is unavailable", warnings[2])


class OverwriteWarningsTest(unittest.TestCase):
    def test_flags_only_values_that_replace_a_different_prior_value(self) -> None:
        existing = {"rework_cap": 3, "design_mode": "run"}
        effective = {"rework_cap": 2, "design_mode": "run", "catchup_mode": "skip"}
        self.assertEqual(overwrite_warnings(existing, effective),
                         ["ovcaq: PRD frontmatter reset rework_cap 3 -> 2"])

    def test_unchanged_and_new_keys_are_silent(self) -> None:
        self.assertEqual(overwrite_warnings({"rework_cap": 2}, defaults()), [])
        self.assertEqual(overwrite_warnings({}, defaults()), [])


class CommandForTest(unittest.TestCase):
    def test_returns_unquoted_eligibility_command(self) -> None:
        self.assertEqual(command_for(PRD), "test -f docs/x.md")

    def test_strips_only_one_layer_of_matching_quotes(self) -> None:
        text = "---\neligibility: \"'test $(ls 'a b')'\"\n---\n"
        self.assertEqual(command_for(text), "'test $(ls 'a b')'")
        self.assertEqual(command_for("---\neligibility: 'true\n---\n"), "'true")

    def test_returns_none_when_absent(self) -> None:
        self.assertIsNone(command_for("---\ncatchup: run\n---\n"))
        self.assertIsNone(command_for("---\neligibility: \"\"\n---\n"))
        self.assertIsNone(command_for("no frontmatter\n"))


# -- lifecycle: temporary project roots, never this repo's own state ----------

BUCKETS = ("backlog", "wip", "hold", "done")
PROJECT_ID = "a" * 64
WORKFLOW_ID = "workflow-test"
OPERATOR = {"actor_id": "operator-test", "project_id": PROJECT_ID,
            "workflow_id": WORKFLOW_ID, "role": "operator", "lease_epoch": 0,
            "native_session_id": None, "secret_digest": "b" * 64}


def prd_text(eligibility: str | None = None) -> str:
    line = "" if eligibility is None else f"eligibility: {eligibility}\n"
    return f"---\n{line}---\n# PRD\n"


def solo_prd_text() -> str:
    """A PRD that `lane.classify` scores "solo" (doc-only named path)."""
    return "---\ndesign: skip\n---\n### Repository Structure\n```\ndocs/guide.md\n```\n"


def make_root(tmp_path: Path, *, wip: dict | None = None,
              backlog: dict | None = None) -> Path:
    root = tmp_path.resolve() / "project"
    for name in BUCKETS:
        (root / files.PRD_ROOT / name).mkdir(parents=True)
    for bucket, entries in (("wip", wip or {}), ("backlog", backlog or {})):
        for name, text in entries.items():
            (root / files.PRD_ROOT / bucket / name).write_text(text)
    subprocess.run(["git", "-C", str(root), "init", "--initial-branch=master"],
                   check=True, capture_output=True, timeout=30)
    return root


def make_store(root: Path, *, work: dict | None = None,
               completed: tuple[str, ...] = ()) -> StateStore:
    controller = root / ".autopilot" / "controller"
    controller.mkdir(parents=True)
    store = StateStore(controller / "state.json")
    state = schema.new_state(repo_root=root, project_id=PROJECT_ID, workflow_id=WORKFLOW_ID)
    state["actors"] = {OPERATOR["actor_id"]: OPERATOR}
    state["workflow"]["batch"] = {"completed_prds": list(completed), "parks_consecutive": 0}
    state["workflow"]["work"] = work
    store.initialize(state)
    return store


def work(prd: str, phase: str = "build", completed_phases: tuple[str, ...] = ()) -> dict:
    return {"prd": prd, "source": "wip", "entered_at": "2026-11-24T10:00:00Z",
            "phase": phase, "completed_phases": list(completed_phases),
            "lane": None, "lane_reason": None}


def bound_work(prd: str, phase: str = "build",
               completed_phases: tuple[str, ...] = ()) -> dict:
    """Work with a bound, valid full lane, so the tasks_done lane guard admits it."""
    return {**work(prd, phase, completed_phases), "lane": "full", "lane_reason": "design",
            "code_lane": {"lane": "full", "reason": "design", "named_paths": [], "cards": []}}


def bind_full_lane(store: StateStore) -> None:
    """Bind lane full after a real lifecycle.enter, as `policy.bind` commits it."""
    def bind(state: dict) -> None:
        bound = policy.bind("full", "design", state["workflow"]["work"])
        state["workflow"]["review"]["cap"] = bound.pop("review_cap")
        state["workflow"]["work"].update(bound)

    store.transaction(bind)


def commit_with_private_ignored(root: Path, monkeypatch) -> str:
    """A committed HEAD with the controller's private `.autopilot/` ignored, so
    the tree stays clean for the converged acceptance check."""
    (root / ".gitignore").write_text(".autopilot/\n")
    return _git_commit(root, monkeypatch, "initial")


def request(store: StateStore, operation: str, payload: dict,
            request_id: str | None = None) -> dict:
    revision = store.read()["revision"]
    return {"protocol_major": 1, "operation": operation,
            "request_id": request_id or f"req-{operation}-{revision}",
            "expected_revision": revision, "project_id": PROJECT_ID,
            "workflow_id": WORKFLOW_ID, "actor_id": OPERATOR["actor_id"], "job_id": None,
            "lease_epoch": 0, "payload": payload}


def run(reducer, store: StateStore, operation: str, payload: dict) -> dict:
    return reducer(store, request(store, operation, payload), store.read())


def bucket_of(root: Path, prd: str) -> list[str]:
    return [name for name in BUCKETS if (root / files.PRD_ROOT / name / prd).exists()]


def rejected(reducer, store: StateStore, operation: str, payload: dict) -> None:
    before = store.read()
    with pytest.raises(ProtocolError) as caught:
        run(reducer, store, operation, payload)
    assert caught.value.code == "rejected_evidence"
    assert store.read() == before


def test_select_eligible_reports_drained_with_no_skips_when_queues_are_empty(tmp_path):
    root = make_root(tmp_path)
    assert lifecycle.select_eligible(root) == {"prd": None, "source": "drained", "skipped": [],
                                               "scope": None}


def test_select_eligible_distinguishes_ineligible_backlog_from_an_empty_one(tmp_path):
    root = make_root(tmp_path, backlog={"00002-a.md": prd_text("exit 3"),
                                        "00003-b.md": prd_text('"test -f missing.md"')})
    result = lifecycle.select_eligible(root)
    assert (result["prd"], result["source"]) == (None, "drained")
    assert [{key: entry[key] for key in ("prd", "command", "exit_code", "note")}
            for entry in result["skipped"]] == [
        {"prd": "00002-a.md", "command": "exit 3", "exit_code": 3, "note": ""},
        {"prd": "00003-b.md", "command": "test -f missing.md", "exit_code": 1, "note": ""},
    ]
    assert all(entry["at"].endswith("Z") for entry in result["skipped"])
    assert result["scope"] is None
    assert bucket_of(root, "00002-a.md") == ["backlog"]


def test_select_eligible_takes_wip_before_a_lower_backlog_number(tmp_path):
    root = make_root(tmp_path, wip={"00005-w.md": prd_text("exit 1")},
                     backlog={"00001-b.md": prd_text()})
    assert lifecycle.select_eligible(root) == {"prd": "00005-w.md", "source": "wip",
                                               "skipped": [], "scope": None}


def test_select_eligible_runs_checks_from_project_root_and_skips_unmet(tmp_path):
    check = "test -f docs/dev/project-management/prds/backlog/00002-ok.md"
    root = make_root(tmp_path, backlog={"00001-no.md": prd_text("exit 1"),
                                        "00002-ok.md": prd_text(check),
                                        "notes.md": prd_text()})
    result = lifecycle.select_eligible(root)
    assert (result["prd"], result["source"]) == ("00002-ok.md", "backlog")
    assert [entry["prd"] for entry in result["skipped"]] == ["00001-no.md"]
    assert result["scope"] is None
    assert bucket_of(root, "00002-ok.md") == ["backlog"]


def test_evaluate_reports_a_check_that_cannot_answer_as_minus_one(tmp_path):
    assert lifecycle.evaluate("sleep 5", tmp_path, timeout=0.1) == (-1, "timeout")
    assert lifecycle.evaluate("exit 4", tmp_path) == (4, "")


def test_enter_picks_wip_before_backlog_and_moves_nothing(tmp_path):
    root = make_root(tmp_path, wip={"00009-w.md": prd_text()},
                     backlog={"00001-b.md": prd_text()})
    store = make_store(root)
    response = run(lifecycle.enter, store, "prd.enter",
                   {"prds": ["00001-b.md", "00009-w.md"]})
    assert response["ok"] and response["result"] == {"prd": "00009-w.md", "source": "wip"}
    entered = store.read()
    assert response["revision"] == entered["revision"]
    assert entered["workflow"]["work"]["prd"] == "00009-w.md"
    assert entered["workflow"]["work"]["phase"] == "build"
    assert bucket_of(root, "00001-b.md") == ["backlog"]


def test_enter_moves_the_lowest_backlog_sequence_into_wip(tmp_path):
    root = make_root(tmp_path, backlog={"00003-c.md": prd_text(), "00002-b.md": prd_text()})
    store = make_store(root)
    response = run(lifecycle.enter, store, "prd.enter",
                   {"prds": ["00003-c.md", "00002-b.md"]})
    assert response["result"] == {"prd": "00002-b.md", "source": "backlog"}
    assert bucket_of(root, "00002-b.md") == ["wip"]
    assert bucket_of(root, "00003-c.md") == ["backlog"]
    assert store.read()["workflow"]["work"]["source"] == "backlog"


def test_enter_never_reoffers_a_completed_prd(tmp_path):
    root = make_root(tmp_path, backlog={"00002-b.md": prd_text(), "00003-c.md": prd_text()})
    store = make_store(root, completed=("00002-b.md",))
    response = run(lifecycle.enter, store, "prd.enter",
                   {"prds": ["00002-b.md", "00003-c.md"]})
    assert response["result"]["prd"] == "00003-c.md"
    assert bucket_of(root, "00002-b.md") == ["backlog"]


def test_enter_rejects_when_every_candidate_is_already_completed(tmp_path):
    root = make_root(tmp_path, backlog={"00002-b.md": prd_text()})
    store = make_store(root, completed=("00002-b.md",))
    rejected(lifecycle.enter, store, "prd.enter", {"prds": ["00002-b.md"]})
    assert bucket_of(root, "00002-b.md") == ["backlog"]


def test_enter_replay_returns_the_cached_response_on_a_digest_match(tmp_path):
    root = make_root(tmp_path, backlog={"00002-b.md": prd_text()})
    store = make_store(root)
    replayed = request(store, "prd.enter", {"prds": ["00002-b.md"]}, "req-replayed")
    cached = {"ok": True, "revision": 1, "error_code": None, "retryable": False,
              "result": {"actor_id": OPERATOR["actor_id"],
                         "operator_actor_file": "/tmp/operator.json", "lease_epoch": 0}}

    def seed(state: dict) -> None:
        state["receipts"]["req-replayed"] = {
            "request_digest": actors.digest(actors.canonical(replayed)),
            "authorizing_actor": OPERATOR, "response": cached}

    store.transaction(seed)
    before = store.read()
    assert lifecycle.enter(store, replayed, before) == cached
    assert store.read() == before
    assert bucket_of(root, "00002-b.md") == ["backlog"]
    altered = {**replayed, "payload": {"prds": ["00003-c.md"]}}
    with pytest.raises(ProtocolError) as caught:
        lifecycle.enter(store, altered, before)
    assert caught.value.code == "invalid_request"


def test_handoff_applies_the_known_transition_rows(tmp_path, monkeypatch):
    root = make_root(tmp_path, wip={"00002-b.md": prd_text()})
    commit_with_private_ignored(root, monkeypatch)
    store = make_store(root, work=bound_work("00002-b.md"))
    response = run(lifecycle.handoff, store, "phase.handoff",
                   {"phase": "build", "next_phase": "review", "outcome": "tasks_done"})
    assert response["result"] == {"phase": "review", "next_phase": "review"}
    store.transaction(lambda state: add_round_close(root, state, "rework"))
    run(lifecycle.handoff, store, "phase.handoff",
        {"phase": "review", "next_phase": "review", "outcome": "rework"})
    store.transaction(lambda state: add_round_close(root, state, "converged"))
    run(lifecycle.handoff, store, "phase.handoff",
        {"phase": "review", "next_phase": "done", "outcome": "converged"})
    finished = store.read()["workflow"]["work"]
    assert (finished["phase"], finished["completed_phases"]) == ("done", ["review"])


def test_handoff_rejects_unknown_pairs_and_mismatched_evidence(tmp_path):
    root = make_root(tmp_path, wip={"00002-b.md": prd_text()})
    store = make_store(root, work=work("00002-b.md"))
    rejected(lifecycle.handoff, store, "phase.handoff",
             {"phase": "build", "next_phase": "done", "outcome": "converged"})
    rejected(lifecycle.handoff, store, "phase.handoff",
             {"phase": "build", "next_phase": "done", "outcome": "tasks_done"})
    rejected(lifecycle.handoff, store, "phase.handoff",
             {"phase": "review", "next_phase": "review", "outcome": "tasks_done"})


def test_handoff_requires_recovery_idle(tmp_path):
    root = make_root(tmp_path, wip={"00002-b.md": prd_text()})
    store = make_store(root, work=work("00002-b.md"))

    def stamp(state: dict) -> None:
        state["workflow"]["recovery"] = {"op": "pending", "boundary": "intent"}

    store.transaction(stamp)
    rejected(lifecycle.handoff, store, "phase.handoff",
             {"phase": "build", "next_phase": "review", "outcome": "tasks_done"})


@pytest.mark.parametrize("phase,completed_phases", [
    ("build", ()), ("review", ()), ("done", ()),
])
def test_false_success_cannot_complete_without_review(tmp_path, phase, completed_phases):
    root = make_root(tmp_path, wip={"00002-b.md": prd_text()})
    store = make_store(root, work=work("00002-b.md", phase, completed_phases))
    rejected(lifecycle.complete, store, "prd.complete", {})
    assert bucket_of(root, "00002-b.md") == ["wip"]
    assert store.read()["workflow"]["batch"]["completed_prds"] == []


def test_drained_build_reaches_done_but_still_cannot_complete(tmp_path):
    root = make_root(tmp_path, wip={"00002-b.md": prd_text()})
    store = make_store(root, work=work("00002-b.md"))
    run(lifecycle.handoff, store, "phase.handoff",
        {"phase": "build", "next_phase": "", "outcome": "drained"})
    assert store.read()["workflow"]["work"]["phase"] == "done"
    rejected(lifecycle.complete, store, "prd.complete", {})
    assert bucket_of(root, "00002-b.md") == ["wip"]


def test_complete_rejects_without_an_active_prd(tmp_path):
    root = make_root(tmp_path)
    store = make_store(root)
    rejected(lifecycle.complete, store, "prd.complete", {})


def test_complete_after_review_moves_once_and_records_the_prd(tmp_path, monkeypatch):
    root = make_root(tmp_path, wip={"00002-b.md": prd_text()})
    commit_with_private_ignored(root, monkeypatch)
    store = make_store(root, work=bound_work("00002-b.md", "review"))
    store.transaction(lambda state: add_round_close(root, state, "converged"))
    run(lifecycle.handoff, store, "phase.handoff",
        {"phase": "review", "next_phase": "done", "outcome": "converged"})
    response = run(lifecycle.complete, store, "prd.complete", {})
    assert response["result"] == {"prd": "00002-b.md"}
    final = store.read()
    assert response["revision"] == final["revision"]
    assert bucket_of(root, "00002-b.md") == ["done"]
    assert final["workflow"]["batch"]["completed_prds"] == ["00002-b.md"]
    assert final["workflow"]["work"] is None and final["workflow"]["recovery"] is None
    rejected(lifecycle.complete, store, "prd.complete", {})


def test_reset_prd_fields_preserves_batch_and_clears_per_prd_fields():
    batch = {"completed_prds": ["00001-a.md"], "parks_consecutive": 1}
    workflow = {"batch": batch, "review": {"cap": 2}, "recovery": None, "jobs": [],
                "work": {**work("00002-b.md", "done", ("review",)),
                         "lane": "full", "lane_reason": "design"},
                "tasks": [{"id": "t1", "subject": "x", "status": "completed",
                           "depends_on": [], "attempts": []}]}
    reset = lifecycle.reset_prd_fields(workflow)
    assert reset["batch"] == batch
    assert reset["work"] == {**work("00002-b.md"), "lane": None, "lane_reason": None}
    assert reset["tasks"] == []
    assert workflow["work"]["phase"] == "done" and workflow["tasks"]


# -- protocol.apply end to end: the real CLI, a real request file ---------------


class LifecycleProtocolTest(OwnerCLITest):
    """prd.enter, phase.handoff and prd.complete run outside apply_locked's lock."""

    def setUp(self) -> None:
        super().setUp()
        for name in BUCKETS:
            (self.root / files.PRD_ROOT / name).mkdir(parents=True)
        (self.root / files.PRD_ROOT / "backlog" / "00002-b.md").write_text(prd_text())
        (self.root / ".gitignore").write_text(".autopilot/\n")
        git(self.root, "init", "-q", "-b", "master")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "entry base")
        _, _, self.operator = self.bootstrap()

    def call(self, name: str, payload: dict) -> tuple[dict, dict]:
        request = self.request(self.operator, name, f"{name}-{self.state()['revision']}",
                               payload)
        response = self.response(self.apply(request, self.operator))
        state = self.state()
        self.assertEqual(response["revision"], state["revision"])
        self.assertEqual(state["receipts"][request["request_id"]]["response"], response)
        return request, response

    def test_enter_handoff_and_complete_dispatch_and_cache_receipts(self) -> None:
        request, entered = self.call("prd.enter", {"prds": ["00002-b.md"]})
        self.assertEqual(entered["result"], {"prd": "00002-b.md", "source": "backlog"})
        self.assertEqual(bucket_of(self.root, "00002-b.md"), ["wip"])
        before = tree(private_path(self.root))
        self.assertEqual(self.response(self.apply(request, self.operator)), entered)
        self.assertTrue(tree(private_path(self.root)) == before, "replay wrote state")
        self.call("policy.bind", {"lane": "full", "reason": "design"})
        _, handed = self.call("phase.handoff", {"phase": "build", "next_phase": "review",
                                                "outcome": "tasks_done"})
        self.assertEqual(handed["result"], {"phase": "review", "next_phase": "review"})
        state = self.state()
        add_round_close(self.root, state, "converged")
        self.seed(state)
        _, handed = self.call("phase.handoff", {"phase": "review", "next_phase": "done",
                                                "outcome": "converged"})
        self.assertEqual(handed["result"], {"phase": "done", "next_phase": "done"})
        _, completed = self.call("prd.complete", {})
        self.assertEqual(completed["result"], {"prd": "00002-b.md"})
        self.assertEqual(bucket_of(self.root, "00002-b.md"), ["done"])
        workflow = self.state()["workflow"]
        self.assertEqual(workflow["batch"]["completed_prds"], ["00002-b.md"])
        self.assertIsNone(workflow["work"])
        self.assertIsNone(workflow["recovery"])

    def test_lifecycle_rejections_change_no_private_state_or_bucket(self) -> None:
        complete = self.request(self.operator, "prd.complete", "complete-early", {})
        self.reject_unchanged(complete, self.operator, "rejected_evidence")
        handoff = self.request(self.operator, "phase.handoff", "handoff-idle",
                               {"phase": "build", "next_phase": "review",
                                "outcome": "tasks_done"})
        self.reject_unchanged(handoff, self.operator, "rejected_evidence")
        enter = self.request(self.operator, "prd.enter", "enter-early",
                             {"prds": ["00002-b.md"]})
        self.reject_unchanged(enter, None, "wrong_binding")
        self.reject_unchanged(enter | {"expected_revision": 5}, self.operator,
                              "revision_conflict")
        self.reject_unchanged(enter | {"payload": {"prds": "00002-b.md"}}, self.operator,
                              "invalid_request")
        self.assertEqual(bucket_of(self.root, "00002-b.md"), ["backlog"])

    def test_pending_owner_intent_refuses_saga_and_reducer_operations(self) -> None:
        acquire = self.request(self.operator, "owner.acquire", "acquire-crash",
                               {"mode": "manual", "native_session_id": "session-crash"})
        self.crash(acquire, self.operator, "intent_dir_fsynced")
        self.assertTrue((private_path(self.root) / "credential-intent.json").exists())
        for name, payload in (("prd.enter", {"prds": ["00002-b.md"]}),
                              ("task.start", {"id": "task-1"})):
            with self.subTest(operation=name):
                request = self.request(self.operator, name, f"{name}-pending", payload)
                self.reject_unchanged(request, self.operator, "recovery_required")
        self.assertEqual(bucket_of(self.root, "00002-b.md"), ["backlog"])


# -- task 6: review entry metadata, base map and re-entry ---------------------
# Design lines 368-424, 1419-1470, 1579-1583, 1719-1773.


def _git_commit(root: Path, monkeypatch, message: str) -> str:
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", os.devnull)
    monkeypatch.setenv("HOME", str(root))
    identity = ["-c", "user.name=test", "-c", "user.email=test@example.invalid",
               "-c", "commit.gpgsign=false"]
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", *identity, "commit", "--quiet", "--allow-empty", "-m", message],
                   cwd=root, check=True, capture_output=True)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True,
                          capture_output=True, text=True).stdout.strip()


def _orphan_commit(root: Path, monkeypatch, message: str) -> str:
    """A commit with no ancestry relation to the branch's prior history."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", os.devnull)
    monkeypatch.setenv("HOME", str(root))
    identity = ["-c", "user.name=test", "-c", "user.email=test@example.invalid",
               "-c", "commit.gpgsign=false"]
    subprocess.run(["git", "checkout", "--quiet", "--orphan", "divergent"], cwd=root,
                   check=True, capture_output=True)
    subprocess.run(["git", *identity, "commit", "--quiet", "--allow-empty", "-m", message],
                   cwd=root, check=True, capture_output=True)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True,
                          capture_output=True, text=True).stdout.strip()


def _verification_row() -> dict:
    return {"code_identity": "a" * 40, "ran_at": "b" * 40, "reused": False,
            "argv": ["pytest"], "exit_code": 0, "raw_exit_code": 0, "summary": None,
            "output_path": "out.txt", "output_sha256": "c" * 64, "outcome": "passed",
            "proof": "p", "revision": 1}


def test_enter_records_the_review_work_metadata(tmp_path, monkeypatch):
    root = make_root(tmp_path, backlog={"00002-b.md": prd_text()})
    head = _git_commit(root, monkeypatch, "initial")
    store = make_store(root)
    run(lifecycle.enter, store, "prd.enter", {"prds": ["00002-b.md"]})
    committed = store.read()["workflow"]["work"]
    assert len(committed["prd_sha256"]) == 64
    assert committed["code_lane"]["lane"] in ("solo", "fast-track", "full")
    assert committed["consensus_engine"] == "legacy"
    assert committed["doubt_reviewer"] == "codex"
    assert committed["codex_implemented"] is False
    assert committed["stage_seq"] == 0
    assert committed["start_commit"] == head
    assert store.read()["workflow"]["batch"]["prd_bases"]["00002-b.md"]["base"] == head


def test_enter_with_git_failure_records_no_base(tmp_path):
    root = make_root(tmp_path, backlog={"00002-b.md": prd_text()})
    store = make_store(root)
    run(lifecycle.enter, store, "prd.enter", {"prds": ["00002-b.md"]})
    workflow = store.read()["workflow"]
    assert workflow["work"]["start_commit"] is None
    assert workflow["batch"].get("prd_bases", {}) == {}


def test_prd_name_with_space_refused_at_entry(tmp_path):
    root = make_root(tmp_path, backlog={"00002-b.md": prd_text()})
    store = make_store(root)
    before = store.read()
    with pytest.raises(ProtocolError) as caught:
        run(lifecycle.enter, store, "prd.enter", {"prds": ["00002 b.md"]})
    assert caught.value.code == "prd_name_invalid"
    assert store.read() == before


def test_enter_refuses_a_candidate_with_pending_custody(tmp_path):
    root = make_root(tmp_path,
                     backlog={"00002-b.md": prd_text(), "00003-c.md": prd_text()})
    store = make_store(root)

    def seed(state: dict) -> None:
        state["workflow"]["custody"] = [{
            "op_id": "op-1", "prd": "00002-b.md", "site": "cap_critical",
            "commit_range": f"{'a' * 40}..{'b' * 40}", "branch": None, "cycle": 1,
            "close_seq": 1, "close_revision": 1, "follow_up": None, "discharge": None}]

    store.transaction(seed)
    response = run(lifecycle.enter, store, "prd.enter",
                   {"prds": ["00002-b.md", "00003-c.md"]})
    assert response["result"]["prd"] == "00003-c.md"


def test_completed_prd_base_removed(tmp_path, monkeypatch):
    root = make_root(tmp_path, backlog={"00002-b.md": prd_text()})
    commit_with_private_ignored(root, monkeypatch)
    store = make_store(root)
    run(lifecycle.enter, store, "prd.enter", {"prds": ["00002-b.md"]})
    bind_full_lane(store)
    assert "00002-b.md" in store.read()["workflow"]["batch"]["prd_bases"]
    run(lifecycle.handoff, store, "phase.handoff",
        {"phase": "build", "next_phase": "review", "outcome": "tasks_done"})
    store.transaction(lambda state: add_round_close(root, state, "converged"))
    run(lifecycle.handoff, store, "phase.handoff",
        {"phase": "review", "next_phase": "done", "outcome": "converged"})
    run(lifecycle.complete, store, "prd.complete", {})
    assert "00002-b.md" not in store.read()["workflow"]["batch"]["prd_bases"]


def test_enter_after_256_completions_allowed(tmp_path, monkeypatch):
    """Each completion frees its slot, so the map never grows past 256."""
    root = make_root(tmp_path,
                     backlog={"00002-b.md": prd_text(), "00003-c.md": prd_text()})
    commit_with_private_ignored(root, monkeypatch)
    store = make_store(root)

    def seed(state: dict) -> None:
        state["workflow"]["batch"]["prd_bases"] = {
            f"{index:05d}-x.md": {"base": "a" * 40, "legacy": False,
                                  "codex_implemented": False, "gate_argv": None,
                                  "verification_required": False}
            for index in range(255)}

    store.transaction(seed)
    run(lifecycle.enter, store, "prd.enter", {"prds": ["00002-b.md"]})
    bind_full_lane(store)
    run(lifecycle.handoff, store, "phase.handoff",
        {"phase": "build", "next_phase": "review", "outcome": "tasks_done"})
    store.transaction(lambda state: add_round_close(root, state, "converged"))
    run(lifecycle.handoff, store, "phase.handoff",
        {"phase": "review", "next_phase": "done", "outcome": "converged"})
    run(lifecycle.complete, store, "prd.complete", {})
    # The completion above freed its slot, so a 256th PRD still fits.
    run(lifecycle.enter, store, "prd.enter", {"prds": ["00003-c.md"]})
    bases = store.read()["workflow"]["batch"]["prd_bases"]
    assert len(bases) == 256
    assert "00002-b.md" not in bases and "00003-c.md" in bases


def test_enter_refuses_a_new_base_when_the_map_is_full(tmp_path, monkeypatch):
    root = make_root(tmp_path, backlog={"00002-b.md": prd_text()})
    _git_commit(root, monkeypatch, "initial")
    store = make_store(root)

    def seed(state: dict) -> None:
        state["workflow"]["batch"]["prd_bases"] = {
            f"{index:05d}-x.md": {"base": "a" * 40, "legacy": False,
                                  "codex_implemented": False, "gate_argv": None,
                                  "verification_required": False}
            for index in range(256)}

    store.transaction(seed)
    before = store.read()
    with pytest.raises(ProtocolError) as caught:
        run(lifecycle.enter, store, "prd.enter", {"prds": ["00002-b.md"]})
    assert caught.value.code == "bases_full"
    assert store.read() == before


def _stall_and_return_to_backlog(root: Path, store, prd: str) -> None:
    files.stall(store, project_root=root, prd=prd, site="s", detail="d")
    (root / files.PRD_ROOT / "hold" / prd).rename(root / files.PRD_ROOT / "backlog" / prd)


def test_reentry_keeps_pre_stall_production_commit(tmp_path, monkeypatch):
    root = make_root(tmp_path, backlog={"00002-b.md": prd_text()})
    base = _git_commit(root, monkeypatch, "initial")
    store = make_store(root)
    run(lifecycle.enter, store, "prd.enter", {"prds": ["00002-b.md"]})
    _stall_and_return_to_backlog(root, store, "00002-b.md")
    _git_commit(root, monkeypatch, "later, unrelated")
    run(lifecycle.enter, store, "prd.enter", {"prds": ["00002-b.md"]})
    assert store.read()["workflow"]["work"]["start_commit"] == base


def test_reentry_reviews_full_lane(tmp_path, monkeypatch):
    root = make_root(tmp_path, backlog={"00002-b.md": solo_prd_text()})
    _git_commit(root, monkeypatch, "initial")
    store = make_store(root)
    run(lifecycle.enter, store, "prd.enter", {"prds": ["00002-b.md"]})
    code_lane = store.read()["workflow"]["work"]["code_lane"]["lane"]
    assert code_lane == "solo", "control: the fixture PRD classifies as solo"
    _stall_and_return_to_backlog(root, store, "00002-b.md")
    _git_commit(root, monkeypatch, "later, unrelated")
    run(lifecycle.enter, store, "prd.enter", {"prds": ["00002-b.md"]})
    work = store.read()["workflow"]["work"]
    assert work["lane_escalated"] == {"from": code_lane, "signal": "reentry"}
    assert lane.floor(work) == "full"


def test_reentry_at_older_commit_refused(tmp_path, monkeypatch):
    root = make_root(tmp_path, backlog={"00002-b.md": prd_text()})
    _git_commit(root, monkeypatch, "initial")
    store = make_store(root)
    run(lifecycle.enter, store, "prd.enter", {"prds": ["00002-b.md"]})
    files.stall(store, project_root=root, prd="00002-b.md", site="s", detail="d")
    (root / files.PRD_ROOT / "hold" / "00002-b.md").rename(
        root / files.PRD_ROOT / "backlog" / "00002-b.md")
    _orphan_commit(root, monkeypatch, "divergent history")
    before = store.read()
    with pytest.raises(ProtocolError) as caught:
        run(lifecycle.enter, store, "prd.enter", {"prds": ["00002-b.md"]})
    assert caught.value.code == "base_diverged"
    assert store.read() == before


def test_legacy_stall_reentry_stays_legacy(tmp_path, monkeypatch):
    root = make_root(tmp_path, wip={"00002-b.md": prd_text()})
    base = _git_commit(root, monkeypatch, "initial")
    legacy_work = {**work("00002-b.md"), "start_commit": base}
    store = make_store(root, work=legacy_work)
    files.stall(store, project_root=root, prd="00002-b.md", site="s", detail="d")
    assert store.read()["workflow"]["batch"]["prd_bases"]["00002-b.md"]["legacy"] is True
    (root / files.PRD_ROOT / "hold" / "00002-b.md").rename(
        root / files.PRD_ROOT / "backlog" / "00002-b.md")
    _git_commit(root, monkeypatch, "later, unrelated")
    run(lifecycle.enter, store, "prd.enter", {"prds": ["00002-b.md"]})
    restored = store.read()["workflow"]["work"]
    assert "prd_sha256" not in restored and "code_lane" not in restored
    assert restored["start_commit"] == base


def test_reentry_keeps_codex_participation(tmp_path, monkeypatch):
    root = make_root(tmp_path, backlog={"00002-b.md": prd_text()})
    _git_commit(root, monkeypatch, "initial")
    store = make_store(root)
    run(lifecycle.enter, store, "prd.enter", {"prds": ["00002-b.md"]})

    def mark_codex(state: dict) -> None:
        state["workflow"]["work"]["codex_implemented"] = True

    store.transaction(mark_codex)
    _stall_and_return_to_backlog(root, store, "00002-b.md")
    assert store.read()["workflow"]["batch"]["prd_bases"]["00002-b.md"][
        "codex_implemented"] is True
    _git_commit(root, monkeypatch, "later, unrelated")
    run(lifecycle.enter, store, "prd.enter", {"prds": ["00002-b.md"]})
    assert store.read()["workflow"]["work"]["codex_implemented"] is True


def test_reentry_keeps_gate_command_and_waiver_refusal(tmp_path, monkeypatch):
    root = make_root(tmp_path, backlog={"00002-b.md": prd_text()})
    _git_commit(root, monkeypatch, "initial")
    store = make_store(root)
    run(lifecycle.enter, store, "prd.enter", {"prds": ["00002-b.md"]})

    def mark_gate(state: dict) -> None:
        state["workflow"]["work"]["gate_argv"] = ["pytest", "-q"]
        state["workflow"]["verification"] = [_verification_row()]

    store.transaction(mark_gate)
    _stall_and_return_to_backlog(root, store, "00002-b.md")
    entry = store.read()["workflow"]["batch"]["prd_bases"]["00002-b.md"]
    assert entry["gate_argv"] == ["pytest", "-q"]
    assert entry["verification_required"] is True
    _git_commit(root, monkeypatch, "later, unrelated")
    run(lifecycle.enter, store, "prd.enter", {"prds": ["00002-b.md"]})
    reentered = store.read()["workflow"]
    assert reentered["work"]["gate_argv"] == ["pytest", "-q"]
    assert reentered["batch"]["prd_bases"]["00002-b.md"]["verification_required"] is True


if __name__ == "__main__":
    unittest.main()
