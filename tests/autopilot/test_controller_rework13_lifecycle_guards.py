"""Guarded lifecycle transitions through the public CLI (design lines 1420-1471).

`no_review_bypass`: no handoff or completion reaches `done` without a real,
still-accepted converged close. `review_required` reopens review only after
one, and `more_prds` never resets an active PRD.
"""

from __future__ import annotations

import hashlib

from controller_review_close_support import (
    PRD_TEXTS, close_payload, finding, last_close, task, with_groups,
)
from controller_review_support import (
    BUILD_FILES, PRD, ReviewStageCLITest, expected_roster, git,
)

from test_controller_recovery_completion import ConvergedCase


class ReviewBypassTest(ConvergedCase):
    """A staged solo round; each case tries to skip or outlive its acceptance."""

    def refuse_handoff(self, phase: str, next_phase: str, outcome: str) -> None:
        self.reject_unchanged(self.handoff_request(phase, next_phase, outcome), self.owner,
                              "rejected_evidence")

    def test_no_review_bypass_converged_handoff_without_a_close_is_refused(self) -> None:
        self.refuse_handoff("review", "done", "converged")
        self.assertEqual(self.state()["workflow"]["work"]["phase"], "review")
        self.assertEqual(self.prd_path("wip").exists(), True)

    def test_no_review_bypass_prd_complete_in_review_is_refused(self) -> None:
        self.converge()
        self.reject_unchanged(self.complete_request(), self.owner, "rejected_evidence")
        self.assertEqual((self.prd_path("wip").exists(), self.prd_path("done").exists()),
                         (True, False))

    def test_no_review_bypass_rework_handoff_without_a_rework_close_is_refused(self) -> None:
        self.refuse_handoff("review", "review", "rework")
        self.converge()
        self.refuse_handoff("review", "review", "rework")
        self.assertEqual(self.state()["workflow"]["review"]["cycle"], 1)

    def test_rework_handoff_after_a_rework_close_opens_the_next_cycle(self) -> None:
        alice = finding(self.job_id(self.workflow, "alice"), "M1", "medium", "docs/guide.md")
        workflow = self.complete(self.workflow, "alice", (alice,))
        evidence = with_groups(self.evidence(workflow), {"g-guide": [alice["finding_id"]]})
        self.store_close(workflow, close_payload(evidence, groups=("g-guide",),
                                                 tasks=(task("g-guide", "fix-guide"),)),
                         "rework")
        self.refuse_handoff("review", "review", "rework")  # fix-guide is still pending
        self.call(self.owner, "task.start", {"id": "fix-guide"})
        self.call(self.owner, "task.finish", {"id": "fix-guide", "outcome": "completed"})
        response = self.call(self.owner, "phase.handoff", {
            "phase": "review", "next_phase": "review", "outcome": "rework"})
        self.assertEqual(response["result"], {"phase": "review", "next_phase": "review"})
        workflow = self.state()["workflow"]
        review = workflow["review"]
        self.assertEqual((workflow["work"]["phase"], review["cycle"], review.get("stage"),
                          review.get("rework_task_ids")), ("review", 2, None, []))
        self.assertEqual(last_close(workflow)["outcome"], "rework")

    def test_no_review_bypass_prd_edited_after_close_refuses_converged(self) -> None:
        self.converge()
        original = self.prd_path("wip").read_bytes()
        self.prd_path("wip").write_bytes(original + b"\nEdited after the close.\n")
        self.refuse_handoff("review", "done", "converged")
        self.prd_path("wip").write_bytes(original)
        self.call(self.owner, "phase.handoff", {"phase": "review", "next_phase": "done",
                                                "outcome": "converged"})
        work = self.state()["workflow"]["work"]
        self.assertEqual((work["phase"], "review" in work["completed_phases"]), ("done", True))

    def test_no_review_bypass_code_change_after_close_refuses_converged(self) -> None:
        self.converge()
        self.commit("late change", {BUILD_FILES[self.lane]: "VALUE = 3\n"})
        self.refuse_handoff("review", "done", "converged")
        self.assertEqual(self.state()["workflow"]["work"]["phase"], "review")

    def test_no_review_bypass_more_prds_on_an_active_prd_is_refused(self) -> None:
        self.reach_done()
        before = self.state()["workflow"]
        self.refuse_handoff("done", "build", "more_prds")
        after = self.state()["workflow"]
        self.assertEqual((after["work"]["prd"], after["work"]["phase"]), (before["work"]["prd"],
                                                                          "done"))
        self.assertEqual((after["tasks"], after["jobs"]), (before["tasks"], before["jobs"]))

    def test_review_required_refused_while_acceptance_still_holds(self) -> None:
        self.reach_done()
        self.refuse_handoff("done", "review", "review_required")
        self.assertIn("review", self.state()["workflow"]["work"]["completed_phases"])

    def test_review_required_reopens_review_after_a_code_change(self) -> None:
        self.reach_done()
        before = self.state()["workflow"]["review"]
        self.commit("late change", {BUILD_FILES[self.lane]: "VALUE = 3\n"})
        response = self.call(self.owner, "phase.handoff", {
            "phase": "done", "next_phase": "review", "outcome": "review_required"})
        self.assertEqual(response["result"], {"phase": "review", "next_phase": "review"})
        workflow = self.state()["workflow"]
        self.assertEqual(workflow["work"]["phase"], "review")
        self.assertNotIn("review", workflow["work"]["completed_phases"])
        review = workflow["review"]
        self.assertEqual((review["generation"], review["cycle"], review.get("stage"),
                          review.get("rework_task_ids")),
                         (before.get("generation", 0) + 1, 1, None, []))
        self.assertEqual((review["closes"], review["reviewer_sessions"]),
                         (before["closes"], before["reviewer_sessions"]))
        self.refuse_handoff("review", "done", "converged")

    def test_review_required_reopens_review_after_a_prd_edit(self) -> None:
        self.reach_done()
        head = self.head()
        wip = self.prd_path("wip")
        wip.write_bytes(wip.read_bytes() + b"\nEdited after done.\n")
        self.assertEqual(self.head(), head, "fixture: HEAD must not move")
        response = self.call(self.owner, "phase.handoff", {
            "phase": "done", "next_phase": "review", "outcome": "review_required"})
        self.assertEqual(response["result"], {"phase": "review", "next_phase": "review"})
        work = self.state()["workflow"]["work"]
        self.assertEqual((work["phase"], "review" in work["completed_phases"]),
                         ("review", False))

    def test_no_review_bypass_older_generation_close_refuses_converged(self) -> None:
        closed = last_close(self.reach_done())
        self.commit("late change", {BUILD_FILES[self.lane]: "VALUE = 3\n"})
        self.call(self.owner, "phase.handoff", {"phase": "done", "next_phase": "review",
                                                "outcome": "review_required"})
        git(self.root, "reset", "-q", "--hard", closed["head_sha"])
        self.assertEqual(self.head(), closed["head_sha"])
        self.assertEqual(hashlib.sha256(self.prd_path("wip").read_bytes()).hexdigest(),
                         closed["prd_sha256"])
        self.assertGreater(self.state()["workflow"]["review"]["generation"],
                           closed["generation"])
        self.refuse_handoff("review", "done", "converged")
        self.assertEqual(self.state()["workflow"]["work"]["phase"], "review")


class _GuardBase(ReviewStageCLITest):
    """The shared request helpers; holds no test case of its own."""

    def handoff_request(self, phase: str, next_phase: str, outcome: str) -> dict:
        return self.request(self.owner, "phase.handoff", f"handoff-{self.state()['revision']}",
                            {"phase": phase, "next_phase": next_phase, "outcome": outcome})

    def stage_payload(self) -> dict:
        return self.payload(self.grants(self.stage_roster(), self.lane,
                                        self.entry, self.head()))

    def stage_roster(self) -> list[str]:
        return ["alice"]


class BuildGuardTest(_GuardBase):
    """`tasks_done` needs a bound lane and records the build coordinator."""

    lane = "solo"
    prd_text = PRD_TEXTS["solo"]

    def test_tasks_done_records_the_build_coordinator(self) -> None:
        self.reach_review()
        work = self.state()["workflow"]["work"]
        self.assertEqual((work["phase"], work["build_coordinator"]), ("review", "session-build"))

    def test_tasks_done_refused_while_the_lane_is_unbound(self) -> None:
        self.call(self.owner, "prd.enter", {"prds": [PRD]})
        self.call(self.owner, "task.replace", {"tasks": [{"id": "a", "subject": "work",
                                                          "status": "pending",
                                                          "depends_on": []}],
                                               "allow_expansion": False})
        self.call(self.owner, "task.start", {"id": "a"})
        self.call(self.owner, "task.finish", {"id": "a", "outcome": "completed"})
        self.reject_unchanged(self.handoff_request("build", "review", "tasks_done"), self.owner,
                              "rejected_evidence")
        self.assertEqual(self.state()["workflow"]["work"]["phase"], "build")

    def test_review_required_refused_after_a_drained_done(self) -> None:
        self.reach_review(handoff=False)
        self.call(self.owner, "phase.handoff", {"phase": "build", "next_phase": "",
                                                "outcome": "drained"})
        self.assertEqual(self.state()["workflow"]["work"]["phase"], "done")
        self.commit("late change", {BUILD_FILES[self.lane]: "VALUE = 3\n"})
        self.reject_unchanged(self.handoff_request("done", "review", "review_required"),
                              self.owner, "rejected_evidence")


class FreshCoordinatorGuardTest(_GuardBase):
    """A full-lane build owner cannot stage its own review."""

    lane = "full"
    prd_text = PRD_TEXTS["full"]

    def stage_roster(self) -> list[str]:
        return expected_roster("full", fable=True, codex=True)

    def test_build_owner_returns_after_handoff_refused(self) -> None:
        self.reach_review(handoff=False)
        self.swap_owner("session-handoff")
        self.handoff()
        self.assertEqual(self.state()["workflow"]["work"]["build_coordinator"],
                         "session-handoff")
        self.swap_owner("session-build")
        self.refuse(self.owner, self.stage_payload(), {"coordinator_not_fresh"})
        self.assertIsNone(self.state()["workflow"]["review"].get("stage"))
        self.swap_owner("session-review")
        self.stage(self.owner, self.stage_payload())
        self.assertIsNotNone(self.state()["workflow"]["review"].get("stage"))
