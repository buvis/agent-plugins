"""Review, verification and re-entry keys of the controller state schema (AP00020)."""

from __future__ import annotations

import copy
import json
import sys
import unittest
from collections.abc import Callable
from pathlib import Path

from jsonschema import Draft202012Validator

from controller_test_support import frozen_state

ROOT = Path(__file__).resolve().parents[2]
CONTROLLER = ROOT / "plugins" / "autopilot" / "controller"
CONTRACT = ROOT / "plugins" / "autopilot" / "contracts" / "controller" / "workflow-v1.json"
sys.path.insert(0, str(CONTROLLER))

from autopilot_state import schema

SOLO_SIGNALS = ("unnamed_path", "security_diff", "check_failed", "critical_finding",
                "high_unresolved", "suite_red", "review_failed")
ESCALATION_SIGNALS = SOLO_SIGNALS + ("reentry",)
NEW_WORK_KEYS = ("prd_sha256", "code_lane", "consensus_engine", "doubt_reviewer",
                 "codex_implemented", "stage_seq", "lane_escalated", "gate_argv",
                 "build_coordinator", "build_sessions", "build_sessions_overflow")
NEW_BATCH_KEYS = ("review_deferrals", "last_complete", "prd_bases")
PRD_BASE_KEYS = {"base", "legacy", "codex_implemented", "gate_argv", "verification_required"}
EXIT_FACT_KEYS = ("provider", "adapter", "reason", "envelope_sha256")


def state_with(**workflow: object) -> dict:
    value = frozen_state()
    value["workflow"].update(copy.deepcopy(workflow))
    return value


def legacy_work() -> dict:
    return {"prd": "00020-autopilot-controller-review-v1.md", "source": "wip",
            "entered_at": "2026-12-06T10:00:00Z", "phase": "review",
            "completed_phases": ["plan", "build"], "lane": "full",
            "lane_reason": "escalated:reentry", "start_commit": "b" * 40}


def review_work(**changes: object) -> dict:
    value = {**legacy_work(), "prd_sha256": "a" * 64,
             "code_lane": {"lane": "solo", "reason": "docs_only",
                           "named_paths": ["docs/guide.md", "README.md"], "cards": []},
             "consensus_engine": "workflow", "doubt_reviewer": "fable",
             "codex_implemented": True, "stage_seq": 3,
             "lane_escalated": {"from": "solo", "signal": "reentry"},
             "gate_argv": ["python3", "-m", "pytest"],
             "build_coordinator": "session-build",
             "build_sessions": ["session-build", "session-rework"],
             "build_sessions_overflow": False}
    value.update(changes)
    return value


def stage(**changes: object) -> dict:
    bindings = {"prd_sha256": "a" * 64, "base_sha": "b" * 40, "head_sha": "e" * 40,
                "tree_sha": "f" * 40, "scope": {"kind": "prd", "refs": ["00020"]},
                "allowed_input_manifest_sha256": "9" * 64, "prior_evidence_sha256": None}
    context = {"lane": "full", "review_pass": "initial", "execution_profile": "standard",
               "consensus_engine": "workflow", "policy_digest": "d" * 64,
               "source_bindings": bindings, "resolved_roster": ["consensus", "doubt"],
               "excluded_jobs": [], "allowed_inputs": [],
               "session_identities": {"builder_session_refs": ["session-build"],
                                      "independent_contexts_required": True}}
    value = {"seq": 2, "cycle": 1, "lane": "full", "review_pass": "initial",
             "context": context, "context_sha256": "c" * 64,
             "jobs": {"doubt": ["review-2-doubt-1"],
                      "consensus": ["review-2-consensus-1", "review-2-consensus-2"]},
             "closed": False,
             "coordinator": {"actor_id": "owner-synthetic", "lease_epoch": 0,
                             "native_session_id": "session-review"}}
    value.update(changes)
    return value


def prd_base(index: int) -> dict:
    if index % 2:
        return {"base": None, "legacy": True, "codex_implemented": False,
                "gate_argv": None, "verification_required": False}
    return {"base": f"{index:040x}", "legacy": False, "codex_implemented": True,
            "gate_argv": ["make", "check"], "verification_required": True}


def review_batch(**changes: object) -> dict:
    value = {"completed_prds": ["00011-a.md"], "parks_consecutive": 0,
             "review_deferrals": [],
             "last_complete": {"op_id": "complete-00011", "prd": "00011-a.md",
                               "request_digest": "f" * 64},
             "prd_bases": {"00011-a.md": prd_base(0), "00012-b.md": prd_base(1)}}
    value.update(changes)
    return value


def custody_row(index: int) -> dict:
    return {"op_id": f"000{index:02d}-x-r{index}-custody", "prd": f"000{index:02d}-x.md",
            "site": "cap_critical", "commit_range": f"{'b' * 40}..{'e' * 40}",
            "branch": None if index % 2 else "feature/review", "cycle": 2,
            "close_seq": index + 1, "close_revision": index + 10,
            "follow_up": None, "discharge": None}


def verification_row(index: int) -> dict:
    """A design row (verification.record effect): even rows passed, odd rows killed and failed."""
    if index % 2:
        return {"code_identity": "1" * 40, "ran_at": "1" * 40, "reused": False,
                "argv": ["make", "check"], "exit_code": 124, "raw_exit_code": None,
                "summary": None, "output_path": "docs/dev/tmp/gate.log",
                "output_sha256": "2" * 64, "outcome": "failed",
                "proof": "caller-reported", "revision": index}
    return {"code_identity": "e" * 40, "ran_at": "b" * 40, "reused": True,
            "argv": ["make", "check"], "exit_code": 0, "raw_exit_code": 0,
            "summary": {"passed": 3, "failed": 0, "skipped": 0, "exit_code": 0},
            "output_path": "docs/dev/tmp/gate.log", "output_sha256": "3" * 64,
            "outcome": "passed", "proof": "caller-reported", "revision": index}


def deferral_row(index: int) -> dict:
    """A design row of batch.review_deferrals (review.close retention)."""
    return {"deferral_id": f"00020-x-r{index}-d0", "prd": "00020-x.md", "close_seq": 3,
            "close_revision": index, "disposition": {"outcome": "rework",
                                                     "task_id": "review-fix-1"},
            "finding": {"finding_id": f"f-{index}", "result_id": "result-1",
                        "severity": "high", "title": "Unchecked input",
                        "file": "src/app.py", "task_ref": None,
                        "evidence": "src/app.py:7 reads input unchecked"}}


def without(record: dict, field: str) -> dict:
    return {key: value for key, value in record.items() if key != field}


class SchemaCase(unittest.TestCase):
    def assert_invalid(self, value: object) -> None:
        with self.assertRaises(schema.SchemaError):
            schema.validate_state(value)

    def assert_valid(self, value: dict) -> None:
        original = copy.deepcopy(value)
        self.assertEqual(schema.validate_state(value), original)

    def assert_each_rejected(self, key: str, build: Callable[..., dict],
                             bad_values: dict) -> None:
        for field, values in bad_values.items():
            for bad in values:
                with self.subTest(key=key, field=field, bad=bad):
                    self.assert_invalid(state_with(**{key: build(**{field: bad})}))


class ReviewWorkKeysSchemaTest(SchemaCase):
    def test_work_accepts_every_review_key_and_each_one_stays_optional(self) -> None:
        self.assert_valid(state_with(work=legacy_work()))
        self.assert_valid(state_with(work=review_work()))
        self.assert_valid(state_with(work=review_work(
            consensus_engine="shadow", doubt_reviewer="codex", codex_implemented=False,
            stage_seq=0, lane_escalated={"from": "fast-track", "signal": "suite_red"},
            gate_argv=None, build_coordinator=None, build_sessions=[],
            build_sessions_overflow=True,
            code_lane={"lane": "fast-track", "reason": "card_sized",
                       "named_paths": ["src/app.py"],
                       "cards": ["00020-autopilot-controller-review-v1#card-1"]})))
        self.assert_valid(state_with(work=review_work(consensus_engine="legacy")))
        for key in NEW_WORK_KEYS:
            with self.subTest(without=key):
                self.assert_valid(state_with(work=without(review_work(), key)))
        with self.subTest(extra="build_sessions_extra"):
            self.assert_invalid(state_with(work=review_work(build_sessions_extra=[])))

    def test_work_rejects_mistyped_identity_engine_and_session_keys(self) -> None:
        self.assert_each_rejected("work", review_work, {
            "prd_sha256": ["a" * 63, "a" * 65, "A" * 64, "g" * 64, 7],
            "consensus_engine": ["legacy-extra", "Legacy", "workflows", "", 7],
            "doubt_reviewer": ["codex-extra", "Fable", "fable2", "", 7],
            "codex_implemented": [0, 1, "false"],
            "stage_seq": [-1, True, "0", 1.5],
            "gate_argv": ["python3 -m pytest", [7], ["python3", None], {}],
            "build_coordinator": ["", 7, ["session-build"]],
            "build_sessions": ["session-build", [7], [""], ["s-1", "s-1"], {}],
            "build_sessions_overflow": [0, 1, "true"],
        })

    def test_code_lane_requires_its_four_classify_keys_and_a_known_lane(self) -> None:
        code_lane = review_work()["code_lane"]
        for field in code_lane:
            with self.subTest(missing=field):
                self.assert_invalid(state_with(work=review_work(
                    code_lane=without(code_lane, field))))
        for bad in ({**code_lane, "unknown": None}, {**code_lane, "lane": "turbo"},
                    {**code_lane, "lane": "solo-extra"}, {**code_lane, "cards": "card-1"},
                    {**code_lane, "named_paths": "docs/guide.md"}, {**code_lane, "reason": 7},
                    {**code_lane, "named_paths": [7]}, {**code_lane, "cards": [None]},
                    "solo", []):
            with self.subTest(code_lane=bad):
                self.assert_invalid(state_with(work=review_work(code_lane=bad)))

    def test_lane_escalated_accepts_each_solo_signal_and_reentry_only(self) -> None:
        for origin in ("solo", "fast-track"):
            for signal in ESCALATION_SIGNALS:
                with self.subTest(origin=origin, signal=signal):
                    self.assert_valid(state_with(work=review_work(
                        lane_escalated={"from": origin, "signal": signal})))
        for signal in ("reentry-extra", "suite_red_extra", "unnamed", "uncardable",
                       "multi_card", "full", "", None, 7):
            with self.subTest(signal=signal):
                self.assert_invalid(state_with(work=review_work(
                    lane_escalated={"from": "solo", "signal": signal})))
        for bad in ({"from": "solo"}, {"signal": "reentry"}, "reentry",
                    {"from": "turbo", "signal": "reentry"},
                    {"from": "full", "signal": "reentry"},
                    {"from": "solo", "signal": "reentry", "unknown": None}):
            with self.subTest(lane_escalated=bad):
                self.assert_invalid(state_with(work=review_work(lane_escalated=bad)))

    def test_build_sessions_hold_at_most_sixty_four_sessions(self) -> None:
        sessions = [f"session-{index:02d}" for index in range(65)]
        self.assert_valid(state_with(work=review_work(build_sessions=sessions[:1])))
        self.assert_valid(state_with(work=review_work(build_sessions=sessions[:64])))
        self.assert_invalid(state_with(work=review_work(build_sessions=sessions)))


class ReviewStateKeysSchemaTest(SchemaCase):
    def test_review_coordinator_sessions_hold_at_most_cap_plus_one_entries(self) -> None:
        for cap in (2, 3, 5, 8):
            sessions = [f"session-{index:02d}" for index in range(cap + 2)]
            with self.subTest(cap=cap):
                self.assert_valid(state_with(review={"cap": cap}))
                self.assert_valid(state_with(review={"cap": cap, "coordinator_sessions": []}))
                self.assert_valid(state_with(review={
                    "cap": cap, "coordinator_sessions": sessions[:cap + 1]}))
                self.assert_invalid(state_with(review={
                    "cap": cap, "coordinator_sessions": sessions}))
        for bad in ("session-00", [7], [""], ["session-00", None], {},
                    ["session-00", "session-00"]):
            with self.subTest(coordinator_sessions=bad):
                self.assert_invalid(state_with(review={"cap": 2, "coordinator_sessions": bad}))

    def test_review_stage_critical_exited_is_an_optional_boolean(self) -> None:
        self.assert_valid(state_with(review={"cap": 2, "cycle": 1, "stage": stage()}))
        for flag in (True, False):
            with self.subTest(critical_exited=flag):
                self.assert_valid(state_with(review={
                    "cap": 2, "cycle": 1, "stage": stage(critical_exited=flag)}))
        for bad in ("true", 1, 0, None, [True]):
            with self.subTest(critical_exited=bad):
                self.assert_invalid(state_with(review={
                    "cap": 2, "cycle": 1, "stage": stage(critical_exited=bad)}))
        self.assert_invalid(state_with(review={
            "cap": 2, "cycle": 1, "stage": stage(critical_exited_extra=True)}))
        coordinator = stage()["coordinator"]
        bad_stage = {
            "seq": ["x", -1, True, None],
            "cycle": ["x", -1, True, None],
            "context_sha256": ["C" * 64, "c" * 63, "", None],
            "context": ["context", [], 7, None],
            "jobs": [None, [], "review-2-doubt-1", {"doubt": "review-2-doubt-1"},
                     {"doubt": [7]}],
            "closed": [None, "false", 0, 1],
            "coordinator": ["owner-synthetic", [], 7, {}, without(coordinator, "actor_id"),
                            {**coordinator, "actor_id": ""},
                            {**coordinator, "lease_epoch": -1},
                            {**coordinator, "lease_epoch": "0"},
                            {**coordinator, "unknown": None}],
        }
        for field, values in bad_stage.items():
            for bad in values:
                with self.subTest(stage_field=field, bad=bad):
                    self.assert_invalid(state_with(review={
                        "cap": 2, "cycle": 1, "stage": stage(**{field: bad})}))
        for bad in (-1, "1", True, 1.5):
            with self.subTest(review_cycle=bad):
                self.assert_invalid(state_with(review={
                    "cap": 2, "cycle": bad, "stage": stage()}))

    def test_batch_accepts_review_keys_and_each_one_stays_optional(self) -> None:
        self.assert_valid(state_with(batch={"completed_prds": [], "parks_consecutive": 0}))
        self.assert_valid(state_with(batch=review_batch()))
        self.assert_valid(state_with(batch=review_batch(prd_bases={}, last_complete={
            "op_id": "complete-00012", "prd": "00012-b.md", "request_digest": "e" * 64})))
        for key in NEW_BATCH_KEYS:
            with self.subTest(without=key):
                self.assert_valid(state_with(batch=without(review_batch(), key)))

    def test_batch_rejects_malformed_prd_bases_last_complete_and_deferrals(self) -> None:
        entry = prd_base(0)
        bad_entries = [without(entry, field) for field in entry]
        bad_entries += [{**entry, "unknown": None}, {**entry, "base": "b" * 39},
                        {**entry, "base": "B" * 40}, {**entry, "legacy": 0},
                        {**entry, "codex_implemented": "true"},
                        {**entry, "verification_required": None},
                        {**entry, "gate_argv": "make check"}, {**entry, "gate_argv": [7]},
                        {**entry, "gate_argv": ["make", None]}, "b" * 40, None]
        for bad in bad_entries:
            with self.subTest(prd_base=bad):
                self.assert_invalid(state_with(batch=review_batch(
                    prd_bases={"00011-a.md": prd_base(1), "00012-b.md": bad})))
        self.assert_invalid(state_with(batch=review_batch(
            prd_bases={"00011-a.md": prd_base(1), "": prd_base(0)})))
        deferral = deferral_row(0)
        bad_deferrals = [[7], [None], [7, None], [deferral, None], ["deferral"], [{}],
                         [{**deferral, "unknown": None}]]
        bad_deferrals += [[without(deferral, field)] for field in deferral]
        for bad in bad_deferrals:
            with self.subTest(review_deferrals=bad):
                self.assert_invalid(state_with(batch=review_batch(review_deferrals=bad)))
        rows = [deferral_row(index) for index in range(1025)]
        self.assert_valid(state_with(batch=review_batch(review_deferrals=rows[:1])))
        self.assert_valid(state_with(batch=review_batch(review_deferrals=rows[:1024])))
        self.assert_invalid(state_with(batch=review_batch(review_deferrals=rows)))
        last = review_batch()["last_complete"]
        bad_last = [without(last, field) for field in last]
        bad_last += [{**last, "extra": None}, {**last, "request_digest": "F" * 64},
                     {**last, "op_id": ""}, {**last, "prd": ""}, "complete-00011"]
        for bad in bad_last:
            with self.subTest(last_complete=bad):
                self.assert_invalid(state_with(batch=review_batch(last_complete=bad)))
        for bad in ("deferral", {}, 7):
            with self.subTest(review_deferrals=bad):
                self.assert_invalid(state_with(batch=review_batch(review_deferrals=bad)))
        self.assert_invalid(state_with(batch=review_batch(prd_bases=[prd_base(0)])))

    def test_prd_bases_hold_at_most_two_hundred_fifty_six_entries(self) -> None:
        bases = {f"{index:05d}-prd.md": prd_base(index) for index in range(257)}
        self.assert_invalid(state_with(batch=review_batch(prd_bases=bases)))
        del bases["00256-prd.md"]
        self.assert_valid(state_with(batch=review_batch(prd_bases=bases)))

    def test_workflow_custody_and_verification_are_optional_bounded_lists(self) -> None:
        self.assert_valid(state_with(custody=[], verification=[]))
        rows = [custody_row(index) for index in range(65)]
        self.assert_valid(state_with(custody=rows[:2]))
        self.assert_valid(state_with(custody=rows[:64]))
        self.assert_invalid(state_with(custody=rows))
        for key in ("custody", "verification"):
            for bad in ("rows", {}, 7):
                with self.subTest(key=key, bad=bad):
                    self.assert_invalid(state_with(**{key: bad}))
        self.assert_invalid(state_with(custody_extra=[]))
        row = custody_row(0)
        for field in row:
            with self.subTest(missing=field):
                self.assert_invalid(state_with(custody=[without(row, field)]))
        for field, bad in (("unknown", None), ("op_id", ""), ("cycle", -1),
                           ("close_seq", "1"), ("close_revision", True), ("branch", 7),
                           ("site", ""), ("site", 7), ("site", None),
                           ("commit_range", "b" * 40), ("commit_range", ""),
                           ("commit_range", 7), ("commit_range", None),
                           ("commit_range", f"{'B' * 40}..{'e' * 40}"),
                           ("commit_range", f"{'b' * 40}...{'e' * 40}"),
                           ("commit_range", f"{'b' * 39}..{'e' * 40}"),
                           ("prd", ""), ("prd", 7), ("prd", None)):
            with self.subTest(field=field, bad=bad):
                self.assert_invalid(state_with(custody=[{**row, field: bad}]))
        verified = [verification_row(index) for index in range(17)]
        self.assert_valid(state_with(verification=verified[:2]))
        self.assert_valid(state_with(verification=verified[:16]))
        self.assert_invalid(state_with(verification=verified))
        passed = verification_row(0)
        bad_rows = [without(passed, field) for field in passed]
        bad_rows += [{**passed, "unknown": None}, {**passed, "outcome": "banana"},
                     {**passed, "outcome": ""}, {**passed, "outcome": None},
                     {**passed, "code_identity": "E" * 40},
                     {**passed, "code_identity": "e" * 39}, {**passed, "ran_at": 7},
                     {**passed, "reused": 0}, {**passed, "argv": "make check"},
                     {**passed, "argv": [7]}, {**passed, "exit_code": "0"},
                     {**passed, "output_sha256": "A" * 64}, {**passed, "output_path": 7},
                     {**passed, "summary": "PASS 3"}, {**passed, "revision": -1},
                     {**passed, "proof": ""}, 7, None, "row"]
        for bad in bad_rows:
            with self.subTest(verification_row=bad):
                self.assert_invalid(state_with(verification=[bad]))


REVIEW_RESULTS = {
    "review.record_stage": {"cycle": 1, "seq": 2, "lane": "full", "review_pass": "initial",
                            "context_sha256": "c" * 64,
                            "required_jobs": ["review-2-doubt-1", "review-2-consensus-1"],
                            "escalated": False, "staged": True},
    "review.record_stage delta": {"cycle": 2, "seq": 5, "lane": "fast-track",
                                  "review_pass": "delta", "context_sha256": "d" * 64,
                                  "required_jobs": [], "escalated": True, "staged": True},
    "review.record_stage escalate-only": {"escalated": True, "staged": False,
                                          "refused": "coordinator_not_fresh"},
    "review.close": {"cycle": 2, "outcome": "rework",
                     "task_ids": ["review-fix-1", "review-fix-2"], "custody_op_id": None},
    "review.close custody": {"cycle": 3, "outcome": "cap_critical", "task_ids": [],
                             "custody_op_id": "00020-x-r9-custody"},
    "verification.record": {"code_identity": "e" * 40, "outcome": "passed",
                            "reused": False, "escalated": False},
    "verification.record red": {"code_identity": "1" * 40, "outcome": "failed",
                                "reused": True, "escalated": True},
}


def state_with_result(result: object) -> dict:
    value = frozen_state()
    receipt = copy.deepcopy(value["receipts"]["open-synthetic"])
    receipt["request_digest"] = "d" * 64
    receipt["response"]["result"] = result
    value["receipts"]["review-result"] = receipt
    return value


class ReviewReceiptResultTest(unittest.TestCase):
    def test_receipts_retain_every_review_and_verification_result_shape(self) -> None:
        for name, result in REVIEW_RESULTS.items():
            value = state_with_result(result)
            with self.subTest(result=name):
                self.assertEqual(schema.validate_state(value), value)

    def test_receipts_reject_malformed_review_and_verification_results(self) -> None:
        staged = REVIEW_RESULTS["review.record_stage"]
        escalated = REVIEW_RESULTS["review.record_stage escalate-only"]
        closed = REVIEW_RESULTS["review.close"]
        verified = REVIEW_RESULTS["verification.record"]
        bad = [without(result, field) for result in (staged, closed, verified)
               for field in result]
        bad += [{**result, "unknown": None} for result in (staged, escalated, closed, verified)]
        bad += [{**staged, "review_pass": "initial-extra"}, {**staged, "review_pass": ""},
                {**staged, "required_jobs": "review-2-doubt-1"},
                {**staged, "required_jobs": [7]}, {**staged, "escalated": 0},
                {**staged, "staged": "true"}, {**staged, "staged": False},
                {**staged, "context_sha256": "C" * 64}, {**staged, "seq": -1},
                {**staged, "lane": "turbo"}, {**escalated, "staged": True},
                {**escalated, "escalated": "true"}, {**escalated, "refused": ""},
                {**closed, "task_ids": "review-fix-1"}, {**closed, "task_ids": [7]},
                {**closed, "custody_op_id": ""}, {**closed, "custody_op_id": 7},
                {**closed, "cycle": -1}, {**closed, "outcome": ""},
                {**closed, "outcome": None}, {**verified, "code_identity": "e" * 39},
                {**verified, "code_identity": "E" * 40},
                {**verified, "code_identity": "e" * 64},
                {**verified, "outcome": "passed-extra"}, {**verified, "outcome": "PASSED"},
                {**verified, "outcome": "skipped"}, {**verified, "outcome": "error"},
                {**verified, "outcome": "banana"}, {**verified, "outcome": ""},
                {**verified, "outcome": None}, {**verified, "reused": 0},
                {**verified, "escalated": "false"}, {**closed, "outcome": "banana"},
                {**closed, "outcome": "Rework"}, {**staged, "cycle": -1},
                {**staged, "cycle": "x"}, {**staged, "cycle": None},
                {**closed, "outcome": "rework", "custody_op_id": "x"}]
        for result in bad:
            with self.subTest(result=result):
                with self.assertRaises(schema.SchemaError):
                    schema.validate_state(state_with_result(result))


def resolve(document: dict, node: dict) -> dict:
    while "$ref" in node:
        target = document
        for part in node["$ref"].removeprefix("#/").split("/"):
            target = target[part]
        node = target
    return node


def branch(document: dict, node: dict, kind: str) -> dict:
    """The schema node of the given JSON type, looking through anyOf and oneOf."""
    node = resolve(document, node)
    if node.get("type") == kind:
        return node
    for option in node.get("anyOf", []) + node.get("oneOf", []):
        option = resolve(document, option)
        if option.get("type") == kind:
            return option
    raise AssertionError(f"No {kind} branch in {node}")


def allows_null(document: dict, node: dict) -> bool:
    node = resolve(document, node)
    kind = node.get("type")
    if kind == "null" or (isinstance(kind, list) and "null" in kind):
        return True
    return any(allows_null(document, option)
               for option in node.get("anyOf", []) + node.get("oneOf", []))


class WorkflowContractMirrorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.document = json.loads(CONTRACT.read_bytes())
        self.workflow = branch(self.document, self.document["$defs"]["workflow"], "object")
        self.states = Draft202012Validator({**self.document, "$ref": "#/$defs/state"})

    def member(self, parent: dict, key: str, kind: str) -> dict:
        return branch(self.document, parent["properties"][key], kind)

    def assert_contract_accepts(self, validator: Draft202012Validator, value: object) -> None:
        self.assertEqual([error.message for error in validator.iter_errors(value)], [])

    def assert_contract_rejects_each(self, key: str, build: Callable[..., dict],
                                     bad_values: dict) -> None:
        for field, values in bad_values.items():
            for bad in values:
                with self.subTest(key=key, field=field, bad=bad):
                    self.assertFalse(self.states.is_valid(
                        state_with(**{key: build(**{field: bad})})))

    def test_contract_work_and_batch_mirror_new_optional_keys_and_bounds(self) -> None:
        work = self.member(self.workflow, "work", "object")
        self.assertLessEqual(set(NEW_WORK_KEYS), set(work["properties"]))
        self.assertEqual(set(work["required"]), {"prd", "source", "entered_at", "phase",
                                                 "completed_phases", "lane", "lane_reason"})
        self.assertEqual(self.member(work, "build_sessions", "array")["maxItems"], 64)
        escalated = self.member(work, "lane_escalated", "object")
        signal = resolve(self.document, escalated["properties"]["signal"])
        self.assertEqual(set(signal["enum"]), set(ESCALATION_SIGNALS))
        batch = self.member(self.workflow, "batch", "object")
        self.assertLessEqual(set(NEW_BATCH_KEYS), set(batch["properties"]))
        self.assertEqual(set(batch["required"]), {"completed_prds", "parks_consecutive"})
        self.assertEqual(self.member(batch, "review_deferrals", "array")["maxItems"], 1024)
        bases = self.member(batch, "prd_bases", "object")
        self.assertEqual(bases["maxProperties"], 256)
        entry = branch(self.document, bases["additionalProperties"], "object")
        self.assertEqual(set(entry["required"]), PRD_BASE_KEYS)
        self.assertEqual(set(entry["properties"]), PRD_BASE_KEYS)
        self.assertIs(entry["additionalProperties"], False)
        origin = resolve(self.document, escalated["properties"]["from"])
        self.assertEqual(set(origin["enum"]), {"solo", "fast-track"})

    def test_contract_types_every_new_work_and_batch_value(self) -> None:
        for value in (state_with(work=review_work()),
                      state_with(work=review_work(gate_argv=None, build_coordinator=None,
                                                  lane_escalated={"from": "fast-track",
                                                                  "signal": "suite_red"})),
                      state_with(batch=review_batch()),
                      state_with(batch=review_batch(review_deferrals=[deferral_row(0)]))):
            self.assert_contract_accepts(self.states, value)
        code_lane = review_work()["code_lane"]
        self.assert_contract_rejects_each("work", review_work, {
            "prd_sha256": ["A" * 64, "a" * 63, 7, {}],
            "code_lane": [{}, "solo", {**code_lane, "lane": "turbo"},
                          {**code_lane, "reason": 7}, {**code_lane, "named_paths": [7]},
                          {**code_lane, "cards": [None]}, {**code_lane, "unknown": None},
                          without(code_lane, "cards")],
            "lane_escalated": [{"from": "full", "signal": "reentry"},
                               {"from": "solo", "signal": "banana"}, {"from": "solo"}, {}],
            "consensus_engine": ["banana", 7], "doubt_reviewer": ["banana", 7],
            "codex_implemented": [0, "true"], "stage_seq": [-1, "0"],
            "gate_argv": [[7], "make check", {}],
            "build_coordinator": ["", 7], "build_sessions": [[7], ["s-1", "s-1"], "s-1"],
            "build_sessions_overflow": [0, "false"],
        })
        entry = prd_base(0)
        last = review_batch()["last_complete"]
        self.assert_contract_rejects_each("batch", review_batch, {
            "last_complete": [{}, "complete-00011", {**last, "request_digest": "F" * 64},
                              {**last, "op_id": ""}, {**last, "unknown": None}],
            "prd_bases": [{"00012-b.md": bad} for bad in (
                {**entry, "base": "B" * 40}, {**entry, "legacy": 0},
                {**entry, "codex_implemented": "true"}, {**entry, "gate_argv": [7]},
                {**entry, "gate_argv": "make check"}, {**entry, "verification_required": None},
                without(entry, "base"), {**entry, "unknown": None}, None)]
            + [{"": entry}, [entry]],
            "review_deferrals": [[7], [None], ["deferral"], {},
                                 [deferral_row(index) for index in range(1025)]],
        })

    def test_contract_review_custody_and_verification_mirror_new_keys(self) -> None:
        self.assertEqual(set(self.workflow["required"]),
                         {"batch", "work", "tasks", "review", "recovery", "jobs"})
        self.assertEqual(self.member(self.workflow, "custody", "array")["maxItems"], 64)
        self.assertEqual(self.member(self.workflow, "verification", "array")["maxItems"], 16)
        review = self.member(self.workflow, "review", "object")
        self.assertNotIn("const", resolve(self.document, review["properties"]["cap"]))
        self.assertIn("coordinator_sessions", review["properties"])
        self.assertEqual(set(review["required"]), {"cap"})
        stage_node = self.member(review, "stage", "object")
        flag = resolve(self.document, stage_node["properties"]["critical_exited"])
        self.assertEqual(flag["type"], "boolean")
        self.assertNotIn("critical_exited", stage_node.get("required", []))

    def test_contract_types_review_custody_and_verification_values(self) -> None:
        self.assert_contract_accepts(self.states, state_with(
            review={"cap": 8, "cycle": 1, "stage": stage(critical_exited=True),
                    "coordinator_sessions": ["session-review"]},
            custody=[custody_row(0), custody_row(1)],
            verification=[verification_row(index) for index in range(16)]))
        coordinator = stage()["coordinator"]
        bad_stage = {"seq": ["x", -1], "cycle": ["x", -1], "context_sha256": ["C" * 64],
                     "context": ["context", 7], "jobs": [None, [], {"doubt": [7]}],
                     "closed": [None, "false"], "critical_exited": ["true"],
                     "coordinator": ["owner-synthetic", {}, {**coordinator, "unknown": None},
                                     {**coordinator, "lease_epoch": -1}]}
        for field, values in bad_stage.items():
            for bad in values:
                with self.subTest(stage_field=field, bad=bad):
                    self.assertFalse(self.states.is_valid(state_with(review={
                        "cap": 2, "cycle": 1, "stage": stage(**{field: bad})})))
        for review in ({"cap": 2, "cycle": -1}, {"cap": 2, "cycle": "1"},
                       {"cap": 2, "coordinator_sessions": [7]},
                       {"cap": 2, "coordinator_sessions": ["s-1", "s-1"]},
                       {"cap": 2, "coordinator_sessions": "s-1"}):
            with self.subTest(review=review):
                self.assertFalse(self.states.is_valid(state_with(review=review)))
        row = custody_row(0)
        for field, bad in (("site", ""), ("site", 7), ("commit_range", "b" * 40),
                           ("commit_range", 7), ("prd", ""), ("prd", 7), ("cycle", -1),
                           ("unknown", None)):
            with self.subTest(custody_field=field, bad=bad):
                self.assertFalse(self.states.is_valid(state_with(custody=[{**row, field: bad}])))
        passed = verification_row(0)
        for bad in (without(passed, "outcome"), {**passed, "outcome": "banana"},
                    {**passed, "code_identity": "E" * 40}, {**passed, "reused": 0},
                    {**passed, "argv": [7]}, {**passed, "unknown": None}, 7,
                    [verification_row(index) for index in range(17)]):
            rows = bad if isinstance(bad, list) else [bad]
            with self.subTest(verification=bad):
                self.assertFalse(self.states.is_valid(state_with(verification=rows)))

    def test_contract_job_exit_payload_admits_optional_review_exit_keys(self) -> None:
        payload = branch(self.document, self.document["$defs"]["job_exit_payload"], "object")
        self.assertEqual(set(payload["required"]), {"job_id", "exit_fact"})
        self.assertEqual(self.member(payload, "envelope", "object")["type"], "object")
        fact = self.member(payload, "exit_fact", "object")
        self.assertEqual(set(fact["required"]), {"outcome", "native_session_id"})
        self.assertLessEqual(set(EXIT_FACT_KEYS), set(fact["properties"]))
        self.assertIs(fact["additionalProperties"], False)
        nullable = {key: allows_null(self.document, fact["properties"][key])
                    for key in EXIT_FACT_KEYS}
        self.assertEqual(nullable, {"provider": False, "adapter": False,
                                    "reason": True, "envelope_sha256": True})
        payloads = Draft202012Validator({**self.document, "$ref": "#/$defs/job_exit_payload"})
        review_fact = {"outcome": "findings", "native_session_id": "session-r1",
                       "provider": "anthropic", "adapter": "claude-code", "reason": None,
                       "envelope_sha256": "a" * 64}
        for value in ({"job_id": "job-1", "exit_fact": {"outcome": "clean",
                                                        "native_session_id": None}},
                      {"job_id": "review-2-doubt-1", "exit_fact": review_fact, "envelope": {}},
                      {"job_id": "review-2-doubt-1", "exit_fact": {
                          **review_fact, "outcome": "unavailable", "reason": "quota",
                          "envelope_sha256": None}}):
            with self.subTest(valid=value):
                self.assert_contract_accepts(payloads, value)
        bad_facts = [{**review_fact, "reason": 7}, {**review_fact, "reason": ""},
                     {**review_fact, "envelope_sha256": "A" * 64},
                     {**review_fact, "envelope_sha256": "a" * 63},
                     {**review_fact, "envelope_sha256": 7},
                     {**review_fact, "provider": ""}, {**review_fact, "provider": None},
                     {**review_fact, "adapter": 7}, {**review_fact, "unknown": None}]
        for fact_value in bad_facts:
            with self.subTest(exit_fact=fact_value):
                self.assertFalse(payloads.is_valid(
                    {"job_id": "review-2-doubt-1", "exit_fact": fact_value}))
        for value in ({"job_id": "review-2-doubt-1", "exit_fact": review_fact, "envelope": "x"},
                      {"job_id": "review-2-doubt-1", "exit_fact": review_fact, "unknown": {}}):
            with self.subTest(payload=value):
                self.assertFalse(payloads.is_valid(value))


if __name__ == "__main__":
    unittest.main()
