"""`review.close` with an exhausted reviewer, the doubt constraint, and the
deferral reservation (design lines 1095-1418, attempt 4 d3-6).

Each test stages a real full-lane round, records reviewer exits through
`review.after_exit` (an exhausted job fails until no attempt is planned), and
calls the `review.close` reducer directly.
"""

from __future__ import annotations

import copy
import time

from controller_review_close_support import (
    DOUBT_UNMET, PRD, STEM, ReviewCloseCase, close_payload, deferrals, finding, task,
)
from controller_review_support import deferral, refusal_text

from autopilot_state import custody, protocol, review


class ReviewCloseExhaustionTest(ReviewCloseCase):
    lane = "full"

    def exhausted(self, job: str, rows: dict[str, tuple], *, cap: bool) -> tuple[dict, dict]:
        """`job` exhausted, every other roster job completed with `rows`."""
        workflow = self.complete_all(self.exhaust(self.workflow, job), rows, skip=(job,))
        workflow = self.at_cap(workflow) if cap else workflow
        return workflow, self.evidence(workflow)

    def test_sibling_critical_with_exhausted_reviewer_at_cap(self) -> None:
        critical = finding(self.job_id(self.workflow, "alice"), "C1", "critical")
        medium = finding(self.job_id(self.workflow, "bob"), "M1", "medium", "src/util.py")
        workflow, evidence = self.exhausted("blake", {"alice": (critical,), "bob": (medium,)},
                                            cap=True)
        blake = workflow["review"]["stage"]["jobs"]["blake"]
        self.assertGreater(len(blake), 1)
        for loop, outcome in ((True, "cap_critical"), (False, "cap_pause")):
            with self.subTest(outcome=outcome):
                closed, result = self.close(workflow, close_payload(evidence), loop=loop)
                row = self.assert_close_row(closed, workflow, evidence, outcome, result)
                self.assert_retained(closed, row, {critical["finding_id"]: (outcome, None),
                                                   medium["finding_id"]: (outcome, None)})
                self.assertEqual([item["op_id"] for item in custody.pending(closed, PRD)],
                                 [result["custody_op_id"]] if loop else [])
                self.assertEqual(sorted((item["attempt"], item["outcome"])
                                        for item in row["results"] if item["job_ref"] == "blake"),
                                 [(n, "failed") for n in range(1, len(blake) + 1)])

    def doubt_unmet_at_cap(self, loop: bool, outcome: str) -> None:
        high = finding(self.job_id(self.workflow, "alice"), "H1", "high")
        workflow, evidence = self.exhausted("eve", {"alice": (high,)}, cap=True)
        closed, result = self.close(workflow, close_payload(evidence), loop=loop)
        row = self.assert_close_row(closed, workflow, evidence, outcome, result)
        self.assert_retained(closed, row, {"doubt-unmet": (outcome, None),
                                           high["finding_id"]: (outcome, None)})
        synthetic = next(item for item in deferrals(closed, row["revision"])
                         if item["finding"]["finding_id"] == "doubt-unmet")
        self.assertEqual(synthetic["finding"], DOUBT_UNMET)
        pending = custody.pending(closed, PRD)
        self.assertEqual([item["op_id"] for item in pending],
                         [f"{STEM}-r{row['revision']}-custody"] if loop else [])
        self.assertEqual(result["custody_op_id"], pending[0]["op_id"] if loop else None)

    def test_doubt_exhausted_at_cap_loop(self) -> None:
        self.doubt_unmet_at_cap(True, "cap_critical")

    def test_doubt_exhausted_at_cap_interactive(self) -> None:
        self.doubt_unmet_at_cap(False, "cap_pause")

    def test_doubt_exhausted_below_cap(self) -> None:
        workflow, evidence = self.exhausted("eve", {}, cap=False)
        self.refused(workflow, close_payload(evidence), loop=True)  # no `doubt` task
        closed, result = self.close(workflow, close_payload(
            evidence, tasks=(task("doubt", "fix-doubt"),)), loop=True)
        row = self.assert_close_row(closed, workflow, evidence, "rework", result)
        self.assertEqual(result["task_ids"], ["fix-doubt"])
        self.assertEqual(closed["review"]["rework_task_ids"], ["fix-doubt"])
        self.assert_retained(closed, row, {"doubt-unmet": ("rework", "fix-doubt")})
        self.assertEqual(custody.pending(closed, PRD), [])

    def test_exhausted_without_critical(self) -> None:
        high = finding(self.job_id(self.workflow, "alice"), "H1", "high")
        for cap in (False, True):
            workflow, evidence = self.exhausted("blake", {"alice": (high,)}, cap=cap)
            for loop in (False, True):
                with self.subTest(cap=cap, loop=loop):
                    closed, result = self.close(workflow, close_payload(evidence), loop=loop)
                    row = self.assert_close_row(closed, workflow, evidence,
                                                "reviewer_unavailable", result)
                    self.assertEqual((result["task_ids"], result["custody_op_id"]), ([], None))
                    self.assertEqual(closed["tasks"], workflow["tasks"])
                    self.assert_retained(closed, row,
                                         {high["finding_id"]: ("reviewer_unavailable", None)})


class ReviewCloseNoCodexTest(ReviewCloseCase):
    """Eve joins through the fable predicate; no task names a codex implementor."""

    lane = "full"
    implementor = "claude"

    def test_doubt_exhausted_without_codex_is_unavailable(self) -> None:
        self.assertIn("eve", self.workflow["review"]["stage"]["jobs"])
        workflow = self.at_cap(self.complete_all(self.exhaust(self.workflow, "eve"),
                                                 skip=("eve",)))
        evidence = self.evidence(workflow)
        closed, result = self.close(workflow, close_payload(evidence), loop=True)
        row = self.assert_close_row(closed, workflow, evidence, "reviewer_unavailable", result)
        self.assertIsNone(result["custody_op_id"])
        self.assert_retained(closed, row, {})


class ReviewCloseDeferralReservationTest(ReviewCloseCase):
    lane = "full"
    stage_in_setup = False

    def padded(self, workflow: dict, count: int) -> dict:
        padded = copy.deepcopy(workflow)
        batch = padded["batch"] or {"completed_prds": [], "parks_consecutive": 0}
        padded["batch"] = {**batch, "review_deferrals": [deferral(i, "x") for i in range(count)]}
        return padded

    def test_full_deferrals_cannot_drop_custody(self) -> None:
        roster = self.roster()
        self.per_job = self.grants(roster, "full", self.entry, self.head())
        stage_payload, state = self.payload(self.per_job), self.state()
        limit = review.DEFERRALS_MAX - review.ENVELOPE_FINDINGS * len(roster) - 2
        with self.assertRaises(protocol.ProtocolError) as caught:
            review.record_stage(self.padded(state["workflow"], limit + 1), stage_payload,
                                str(self.root), owner=state["owner"],
                                deadline=time.monotonic() + 30)
        self.assertRegex(refusal_text(caught.exception), r"\bdeferrals_full\b")
        workflow, _staged = review.record_stage(self.padded(state["workflow"], limit),
                                                stage_payload, str(self.root),
                                                owner=state["owner"],
                                                deadline=time.monotonic() + 30)
        critical = finding(self.job_id(workflow, "alice"), "C1", "critical")
        high = finding(self.job_id(workflow, "bob"), "H1", "high", "src/util.py")
        workflow = self.at_cap(self.complete_all(workflow, {"alice": (critical,),
                                                            "bob": (high,)}))
        evidence = self.evidence(workflow)
        closed, result = self.close(workflow, close_payload(evidence), loop=True)
        row = self.assert_close_row(closed, workflow, evidence, "cap_critical", result)
        self.assertEqual(len(closed["batch"]["review_deferrals"]), limit + 2)
        self.assert_retained(closed, row, {critical["finding_id"]: ("cap_critical", None),
                                           high["finding_id"]: ("cap_critical", None)})
        self.assertEqual([item["op_id"] for item in custody.pending(closed, PRD)],
                         [result["custody_op_id"]])
