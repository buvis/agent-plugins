"""`review.close` on the fast-track and solo lanes: binding checks,
dispositions, escalation and delta convergence (design lines 1095-1418).

Each test stages a real round through the public CLI, records reviewer exits
through `review.after_exit`, and calls the `review.close` reducer directly.
"""

from __future__ import annotations

import copy
import hashlib
import time

from controller_review_close_support import (
    PRD, ReviewCloseCase, close_payload, deferrals, finding, last_close, task, with_groups,
)
from controller_review_support import PRD_ROOT

from autopilot_state import jobs, review
from autopilot_state import lane as code_lane


def row_of(workflow: dict, job_id: str) -> dict:
    return next(row for row in workflow["jobs"] if row["spec"]["job_id"] == job_id)


class ReviewCloseFastTrackTest(ReviewCloseCase):
    lane = "fast-track"

    def test_clean_review_results(self) -> None:
        workflow = self.complete_all(self.fail_job(self.workflow, "blake"))  # blake: a1 failed, a2 clean
        evidence = self.evidence(workflow)
        self.assert_valid_evidence(workflow, evidence)
        before = copy.deepcopy(workflow)
        closed, result = self.close(workflow, close_payload(evidence))
        self.assertTrue(workflow == before, "review.close changed its input workflow")
        row = self.assert_close_row(closed, workflow, evidence, "converged", result)
        self.assertEqual((result["task_ids"], result["custody_op_id"]), ([], None))
        self.assertIs(closed["review"]["stage"]["closed"], True)
        self.assertEqual(row["verification_revision"], workflow["verification"][-1]["revision"])
        stage = workflow["review"]["stage"]
        expected = {("blake", 1, "failed", None)} | {
            (job, len(ids), "clean", f"reviewer-{ids[-1]}") for job, ids in stage["jobs"].items()}
        self.assertEqual(sorted(((item["job_ref"], item["attempt"], item["outcome"],
                                  item["native_session_ref"]) for item in row["results"]),
                                key=str),
                         sorted(expected, key=str))
        sessions = closed["review"]["reviewer_sessions"]
        self.assertEqual(sorted(sessions), sorted(f"reviewer-{ids[-1]}"
                                                  for ids in stage["jobs"].values()))
        self.assertEqual((deferrals(closed), closed["tasks"]), ([], workflow["tasks"]))

    def test_deferred_and_dismissed_findings_converge(self) -> None:
        alice, bob = (self.job_id(self.workflow, job) for job in ("alice", "bob"))
        medium = finding(alice, "M1", "medium", "src/app.py")
        low = finding(bob, "L1", "low", "src/util.py")
        workflow = self.complete_all(self.workflow, {"alice": (medium,), "bob": (low,)})
        evidence = self.evidence(workflow)
        both = (medium["finding_id"],)
        self.refused(workflow, close_payload(evidence, deferred=both, dismissed=both),
                     ("disposition_invalid",))
        self.refused(workflow, close_payload(evidence, deferred=(f"{alice}/M9",)),
                     ("disposition_invalid",))
        closed, result = self.close(workflow, close_payload(
            evidence, deferred=(medium["finding_id"],), dismissed=(low["finding_id"],)))
        row = self.assert_close_row(closed, workflow, evidence, "converged", result)
        self.assert_retained(closed, row, {medium["finding_id"]: ("deferred", None)})
        self.assertEqual(deferrals(closed, row["revision"])[0]["finding"], medium)

    def test_severe_findings_cannot_be_deferred_or_dismissed(self) -> None:
        self.assert_severe_kept()

    def tampered_then_closed(self, alter, rules: tuple[str, ...] = ()) -> None:
        """A payload altered after the exits (`alter(payload)`) is refused;
        the unaltered payload, alice's medium deferred, closes."""
        alice = finding(self.job_id(self.workflow, "alice"), "F1", "medium")
        workflow = self.complete_all(self.workflow, {"alice": (alice,)})
        payload = close_payload(self.evidence(workflow), deferred=(alice["finding_id"],))
        changed = copy.deepcopy(payload)
        alter(changed)
        self.assertNotEqual(changed, payload)
        self.refused(workflow, changed, rules)
        closed, result = self.close(workflow, payload)
        self.assert_close_row(closed, workflow, payload["evidence"], "converged", result)

    def changed_then_closed(self, alter, rules: tuple[str, ...]) -> None:
        """One envelope part altered between exit and close is refused; the
        unaltered record closes."""
        alice = self.job_id(self.workflow, "alice")
        self.tampered_then_closed(lambda payload: alter(payload["evidence"], alice), rules)

    def test_tampered_source_bindings_refused(self) -> None:
        def move(payload: dict) -> None:
            bindings = payload["evidence"]["source_bindings"]
            payload["evidence"]["source_bindings"] = {**bindings, "head_sha": "0" * 40}
        self.tampered_then_closed(move)

    def test_wrong_review_pass_refused(self) -> None:
        def delta(payload: dict) -> None:
            payload["evidence"]["review_pass"] = "delta"
        self.tampered_then_closed(delta)

    def test_forged_verification_refused(self) -> None:
        for key, value in (("outcome", "failed"), ("code_identity", "0" * 40)):
            with self.subTest(field=key):
                def forge(payload: dict, key: str = key, value: str = value) -> None:
                    payload["evidence"]["verification"][key] = value
                self.tampered_then_closed(forge, ("verification_not_bound",))

    def test_changed_review_file_refused(self) -> None:
        def rehash(payload: dict) -> None:
            artifact = next(row for row in payload["evidence"]["artifacts"]
                            if row["kind"] == "review-file")
            artifact["sha256"] = hashlib.sha256(b"# Other review\n").hexdigest()
        self.tampered_then_closed(rehash, ("artifact_bytes_mismatch",))
        workflow = self.complete_all(self.workflow)
        payload = close_payload(self.evidence(workflow))
        self.write("review-file.md", b"# Other review\n")  # same record, new bytes
        self.refused(workflow, payload, ("artifact_bytes_mismatch",))

    def test_finding_of_unknown_result_refused(self) -> None:
        stray = finding("review-s9-alice-a1", "X1", "low", "src/other.py")

        def add(payload: dict) -> None:
            evidence = payload["evidence"]
            evidence["findings"] = sorted([*evidence["findings"], stray],
                                          key=lambda row: row["finding_id"])
            payload["deferred_finding_ids"].append(stray["finding_id"])
        self.tampered_then_closed(add)

    def clean_round(self) -> tuple[dict, dict]:
        workflow = self.complete_all(self.workflow)
        return workflow, close_payload(self.evidence(workflow))

    def test_closed_stage_refuses_second_close(self) -> None:
        workflow, payload = self.clean_round()
        closed, result = self.close(workflow, payload)
        self.assertEqual(result["outcome"], "converged")
        self.refused(closed, payload)

    def test_close_outside_review_phase_refused(self) -> None:
        workflow, payload = self.clean_round()
        building = copy.deepcopy(workflow)
        building["work"]["phase"] = "build"
        self.refused(building, payload)
        self.assertEqual(self.close(workflow, payload)[1]["outcome"], "converged")

    def test_changed_prd_refused(self) -> None:
        workflow, payload = self.clean_round()
        path = self.root / PRD_ROOT / "wip" / PRD
        original = path.read_bytes()
        path.write_bytes(original + b"\nEdited after staging.\n")
        self.refused(workflow, payload, ("prd_changed",))
        path.write_bytes(original)
        self.assertEqual(self.close(workflow, payload)[1]["outcome"], "converged")

    def test_moved_head_refused(self) -> None:
        workflow, payload = self.clean_round()
        staged = workflow["review"]["stage"]["context"]["source_bindings"]["head_sha"]
        self.commit("after staging", {"src/later.py": "LATER = 1\n"})
        self.assertNotEqual(self.head(), staged)
        self.refused(workflow, payload)

    def test_changed_severity_refused(self) -> None:
        def lower(evidence: dict, job_id: str) -> None:  # medium -> low, still deferrable
            next(row for row in evidence["findings"]
                 if row["result_id"] == job_id)["severity"] = "low"
        self.changed_then_closed(lower, ("result_not_bound",))

    def test_changed_verdict_refused(self) -> None:
        def fail(evidence: dict, job_id: str) -> None:
            next(row for row in evidence["rubric_verdicts"]
                 if row["result_id"] == job_id)["verdict"] = "fail"
        self.changed_then_closed(fail, ("result_not_bound",))

    def test_changed_artifact_hash_refused(self) -> None:
        def rehash(evidence: dict, job_id: str) -> None:
            artifact = next(row for row in evidence["artifacts"] if row["result_id"] == job_id)
            artifact["sha256"] = hashlib.sha256(b"other output\n").hexdigest()
        self.changed_then_closed(rehash, ("result_not_bound", "artifact_bytes_mismatch"))

    def test_live_orphan_blocks_accepting_close(self) -> None:
        workflow = self.complete_all(self.workflow)
        evidence = self.evidence(workflow)
        template = row_of(workflow, self.job_id(workflow, "alice"))
        orphan_id = "review-s0-alice-a1"  # a row of a dropped stage, still running
        orphan = {"spec": {**copy.deepcopy(template["spec"]), "job_id": orphan_id},
                  "claimed_by": None, "claim_epoch": None, "exit_fact": None}
        live = {**workflow, "jobs": jobs.claim([*workflow["jobs"], orphan], orphan_id,
                                               "orphan-actor", 3)}
        self.refused(live, close_payload(evidence), ("builders_unsettled",))
        fact = {"outcome": "failed", "provider": template["exit_fact"]["provider"],
                "adapter": template["exit_fact"]["adapter"],
                "native_session_id": "reviewer-orphan", "reason": "stage dropped",
                "envelope_sha256": None}
        settled = review.after_exit(live, orphan_id, {"job_id": orphan_id, "exit_fact": fact},
                                    self.policy, str(self.root), deadline=time.monotonic() + 30)
        closed, result = self.close(settled, close_payload(evidence))
        self.assertEqual(result["outcome"], "converged")
        self.assertIn("reviewer-orphan", closed["review"]["reviewer_sessions"])

    def initial_rework(self, exhaust_blake: bool) -> dict:
        """Cycle 1 closes `rework` on one critical alice finding; blake
        either completes or is exhausted."""
        critical = finding(self.job_id(self.workflow, "alice"), "C1", "critical")
        workflow = self.exhaust(self.workflow, "blake") if exhaust_blake else self.workflow
        workflow = self.complete_all(workflow, {"alice": (critical,)},
                                     skip=("blake",) if exhaust_blake else ())
        evidence = with_groups(self.evidence(workflow), {"g-c": [critical["finding_id"]]})
        closed, result = self.close(workflow, close_payload(
            evidence, groups=("g-c",), tasks=(task("g-c", "fix-critical"),)))
        self.assertEqual((result["outcome"], result["task_ids"]), ("rework", ["fix-critical"]))
        return closed

    def delta_close(self, exhaust_blake: bool) -> dict:
        delta = self.complete_all(self.next_cycle(self.initial_rework(exhaust_blake)))
        self.assertEqual(list(delta["review"]["stage"]["jobs"]), ["eve"])
        _closed, result = self.close(delta, close_payload(self.evidence(delta)))
        self.assertEqual((result["cycle"], result["task_ids"]), (2, []))
        return result

    def test_exhausted_blind_initial_blocks_delta_convergence(self) -> None:
        self.assertEqual(self.delta_close(exhaust_blake=True)["outcome"], "park_required")

    def test_complete_initial_roster_allows_delta_convergence(self) -> None:
        self.assertEqual(self.delta_close(exhaust_blake=False)["outcome"], "converged")

    def test_fast_track_delta_severe_finding_parks(self) -> None:
        """The table has no fast-track cap row: a delta close with a severe
        finding parks, adds no task, and keeps the finding."""
        delta = self.next_cycle(self.initial_rework(exhaust_blake=False))
        high = finding(self.job_id(delta, "eve"), "H1", "high")
        delta = self.complete(delta, "eve", (high,))
        evidence = self.evidence(delta)
        for loop in (True, False):
            with self.subTest(loop=loop):
                closed, result = self.close(delta, close_payload(evidence), loop=loop)
                row = self.assert_close_row(closed, delta, evidence, "park_required", result)
                self.assertEqual((result["task_ids"], result["custody_op_id"]), ([], None))
                self.assertEqual(closed["tasks"], delta["tasks"])
                self.assert_retained(closed, row, {high["finding_id"]: ("park_required", None)})


class ReviewCloseSoloTest(ReviewCloseCase):
    lane = "solo"

    def alice(self, *rows: dict) -> tuple[dict, dict]:
        workflow = self.complete(self.workflow, "alice", rows)
        return workflow, self.evidence(workflow)

    def escalated(self, workflow: dict, evidence: dict, signal: str) -> dict:
        closed, result = self.close(workflow, close_payload(evidence))
        self.assertEqual((result["outcome"], result["task_ids"], result["custody_op_id"]),
                         ("escalated", [], None))
        self.assertEqual(last_close(closed)["outcome"], "escalated")
        self.assertEqual(closed["work"]["lane"], "full")
        escalation = closed["work"]["lane_escalated"]
        self.assertEqual((escalation["from"], escalation["signal"]), ("solo", signal))
        effect = code_lane.escalate(workflow, signal)  # the full lane's cap, cycle 1, no stage
        self.assertEqual(closed["work"]["lane_reason"], f"escalated:{signal}")
        self.assertEqual({key: closed["review"][key] for key in effect["review"]},
                         effect["review"])
        stage_ids = {job_id for ids in workflow["review"]["stage"]["jobs"].values()
                     for job_id in ids}
        self.assertEqual([row["spec"]["job_id"] for row in closed["jobs"]],
                         [row["spec"]["job_id"] for row in workflow["jobs"]
                          if row["spec"]["job_id"] not in effect["jobs_removed"]])
        self.assertFalse([row for row in closed["jobs"]
                          if row["spec"]["job_id"] in stage_ids and row["claimed_by"] is None])
        self.assertLessEqual(set(effect["reviewer_sessions_appended"]),
                             set(closed["review"]["reviewer_sessions"]))
        return closed

    def test_solo_escalates(self) -> None:
        alice = self.job_id(self.workflow, "alice")
        critical = finding(alice, "C1", "critical", "docs/guide.md")
        self.escalated(*self.alice(critical), "critical_finding")
        outside = finding(alice, "H1", "high", "docs/guide.md.orig")  # near miss of a named path
        self.escalated(*self.alice(outside), "high_unresolved")
        failed = self.exhaust(self.workflow, "alice")
        self.escalated(failed, self.evidence(failed), "review_failed")
        inside = finding(alice, "H2", "high", "docs/guide.md")
        workflow, evidence = self.alice(inside)
        closed, result = self.close(workflow, close_payload(
            with_groups(evidence, {"g-guide": [inside["finding_id"]]}), groups=("g-guide",),
            tasks=(task("g-guide", "fix-guide"),)))
        self.assertEqual((result["outcome"], result["task_ids"]), ("rework", ["fix-guide"]))
        self.assertEqual(closed["work"]["lane"], "solo")
        self.assertNotIn("lane_escalated", closed["work"])

    def test_solo_in_scope_medium_requires_rework(self) -> None:
        alice = self.job_id(self.workflow, "alice")
        inside = finding(alice, "M1", "medium", "docs/guide.md")
        outside = finding(alice, "M2", "medium", "docs/guide.md.orig")
        high = finding(alice, "H1", "high", "tests/test_app.py")
        workflow, evidence = self.alice(inside, outside, high)
        ids = {"inside": inside["finding_id"], "outside": outside["finding_id"],
               "high": high["finding_id"]}
        for options in ({"deferred": (ids["inside"], ids["outside"])},
                        {"dismissed": (ids["inside"],)}, {"dismissed": (ids["high"],)},
                        {"deferred": (ids["outside"],), "dismissed": (ids["outside"],)}):
            with self.subTest(**{key: ",".join(value) for key, value in options.items()}):
                self.refused(workflow, close_payload(evidence, **options), ("disposition_invalid",))
        grouped = with_groups(evidence, {"g-guide": [ids["inside"]], "g-tests": [ids["high"]]})
        closed, result = self.close(workflow, close_payload(
            grouped, groups=("g-guide", "g-tests"), deferred=(ids["outside"],),
            tasks=(task("g-guide", "fix-guide"), task("g-tests", "fix-tests"))))
        row = self.assert_close_row(closed, workflow, grouped, "rework", result)
        self.assertEqual(sorted(result["task_ids"]), ["fix-guide", "fix-tests"])
        self.assertEqual(sorted(closed["review"]["rework_task_ids"]), ["fix-guide", "fix-tests"])
        self.assert_retained(closed, row, {ids["inside"]: ("rework", "fix-guide"),
                                           ids["high"]: ("rework", "fix-tests"),
                                           ids["outside"]: ("deferred", None)})
        added = [item for item in closed["tasks"] if item not in workflow["tasks"]]
        self.assertEqual(sorted(added, key=lambda item: item["id"]), [
            {"id": "fix-guide", "subject": "Fix g-guide", "status": "pending",
             "depends_on": [], "attempts": []},
            {"id": "fix-tests", "subject": "Fix g-tests", "status": "pending",
             "depends_on": [], "attempts": []}])

    def test_escalation_keeps_findings(self) -> None:
        alice = self.job_id(self.workflow, "alice")
        critical = finding(alice, "C1", "critical", "docs/guide.md")
        low = finding(alice, "L1", "low", "docs/other.md")
        workflow, evidence = self.alice(critical, low)
        closed, result = self.close(workflow, close_payload(evidence, deferred=(low["finding_id"],)))
        row = self.assert_close_row(closed, workflow, evidence, "escalated", result)
        self.assert_retained(closed, row, {critical["finding_id"]: ("escalated", None),
                                           low["finding_id"]: ("deferred", None)})
        rows = deferrals(closed, row["revision"])
        self.assertEqual({item["finding"]["finding_id"]: item["finding"] for item in rows},
                         {critical["finding_id"]: critical, low["finding_id"]: low})
        refs = closed["work"]["lane_escalated"]["finding_refs"]
        self.assertEqual(sorted(refs), sorted(item["deferral_id"] for item in rows))
        self.assertEqual(closed["work"]["lane_escalated"],
                         {"from": "solo", "signal": "critical_finding", "finding_refs": refs})

    def test_critical_closes_on_every_path_solo_escalation(self) -> None:
        critical = finding(self.job_id(self.workflow, "alice"), "C1", "critical", "docs/guide.md")
        workflow, evidence = self.alice(critical)
        grouped = with_groups(evidence, {"g-c": [critical["finding_id"]]})
        self.refused(workflow, close_payload(grouped, groups=("g-c",),
                                             tasks=(task("g-c", "fix-c"),)),
                     ("grouping_mismatch",))
        closed = self.escalated(workflow, grouped, "critical_finding")
        self.assertEqual({item["finding"]["finding_id"]: item["disposition"]["outcome"]
                          for item in deferrals(closed)}, {critical["finding_id"]: "escalated"})
