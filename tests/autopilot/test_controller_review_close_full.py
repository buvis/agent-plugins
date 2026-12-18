"""`review.close` on the full lane: the rework cap, retention and superseded
rework rows, task overflow, and critical findings at the cap (design lines
1095-1418).

Each test stages a real round through the public CLI, records reviewer exits
through `review.after_exit`, and calls the `review.close` reducer directly.
"""

from __future__ import annotations

import copy

from controller_review_close_support import (
    PRD, STEM, ReviewCloseCase, close_payload, deferrals, finding, task, with_groups,
)

from autopilot_state import custody, review


def done_task(index: int) -> dict:
    return {"id": f"done-{index}", "subject": "done", "status": "completed",
            "depends_on": [], "attempts": []}


class ReviewCloseFullTest(ReviewCloseCase):
    lane = "full"

    def stalled_row(self) -> dict:
        """A rework row an earlier, stalled entry of this PRD left behind."""
        return {"deferral_id": f"{STEM}-r1-d0", "prd": PRD, "close_seq": 1, "close_revision": 1,
                "disposition": {"outcome": "rework", "task_id": "old-fix"},
                "finding": finding("review-s9-alice-a1", "OLD", "high")}

    def rework_cycle_one(self) -> tuple[dict, dict, dict]:
        """Cycle 1: alice's high finding is reworked, her medium deferred.
        Returns (closed workflow, close row, the high finding)."""
        alice = self.job_id(self.workflow, "alice")
        high = finding(alice, "H1", "high", "src/app.py")
        medium = finding(alice, "M1", "medium", "src/util.py")
        workflow = self.complete_all(self.workflow, {"alice": (high, medium)})
        batch = workflow["batch"] or {"completed_prds": [], "parks_consecutive": 0}
        workflow["batch"] = {**batch, "review_deferrals": [self.stalled_row()]}
        evidence = with_groups(self.evidence(workflow), {"g-app": [high["finding_id"]]})
        closed, result = self.close(workflow, close_payload(
            evidence, groups=("g-app",), tasks=(task("g-app", "fix-app"),),
            deferred=(medium["finding_id"],)))
        row = self.assert_close_row(closed, workflow, evidence, "rework", result)
        self.assertEqual(result["task_ids"], ["fix-app"])
        self.assert_retained(closed, row, {high["finding_id"]: ("rework", "fix-app"),
                                           medium["finding_id"]: ("deferred", None)})
        return closed, row, high

    def test_cap_two(self) -> None:
        self.assertEqual(self.workflow["review"]["cap"], 2)
        closed, _row, _high = self.rework_cycle_one()
        self.assertEqual(closed["review"]["rework_task_ids"], ["fix-app"])
        self.assertIn({"id": "fix-app", "subject": "Fix g-app", "status": "pending",
                       "depends_on": [], "attempts": []}, closed["tasks"])
        cycle2 = self.next_cycle(closed)
        high = finding(self.job_id(cycle2, "bob"), "H2", "high", "src/app.py")
        cycle2 = self.complete_all(cycle2, {"bob": (high,)})
        evidence = with_groups(self.evidence(cycle2), {"g-app": [high["finding_id"]]})
        self.refused(cycle2, close_payload(evidence, groups=("g-app",),
                                           tasks=(task("g-app", "fix-again"),)),
                     ("grouping_mismatch",), loop=True)
        for loop, outcome in ((True, "cap_unjudged"), (False, "cap_pause")):
            with self.subTest(outcome=outcome):
                after, result = self.close(cycle2, close_payload(evidence), loop=loop)
                row = self.assert_close_row(after, cycle2, evidence, outcome, result)
                self.assertEqual((result["task_ids"], result["custody_op_id"]), ([], None))
                self.assert_retained(after, row, {high["finding_id"]: (outcome, None)})
                self.assertEqual(after["tasks"], cycle2["tasks"])
                self.assertEqual(custody.pending(after, PRD), [])

    def test_rework_findings_in_snapshot_and_superseded(self) -> None:
        closed, first, _high = self.rework_cycle_one()
        snapshot = deferrals(closed)
        self.assertEqual(snapshot[0], self.stalled_row())
        deferred = [row for row in deferrals(closed, first["revision"])
                    if row["disposition"]["outcome"] == "deferred"]
        cycle2 = self.complete_all(self.next_cycle(closed))
        final, result = self.close(cycle2, close_payload(self.evidence(cycle2)))
        self.assertEqual(result["outcome"], "converged")
        self.assertEqual(deferrals(final), [self.stalled_row(), *deferred])

    def test_unavailable_close_keeps_rework_findings(self) -> None:
        closed, _first, _high = self.rework_cycle_one()
        cycle2 = self.exhaust(self.next_cycle(closed), "blake")
        medium = finding(self.job_id(cycle2, "alice"), "M2", "medium", "src/app.py")
        cycle2 = self.complete_all(cycle2, {"alice": (medium,)}, skip=("blake",))
        evidence = self.evidence(cycle2)
        after, result = self.close(cycle2, close_payload(evidence), loop=True)
        row = self.assert_close_row(after, cycle2, evidence, "reviewer_unavailable", result)
        self.assertEqual(result["task_ids"], [])
        self.assertEqual(deferrals(after)[:len(deferrals(closed))], deferrals(closed))
        self.assert_retained(after, row, {medium["finding_id"]: ("reviewer_unavailable", None)})

    def test_severe_findings_cannot_be_deferred_or_dismissed(self) -> None:
        self.assert_severe_kept()

    def test_rework_grouping_must_match_controller_groups(self) -> None:
        """Groups: each critical alone, one per file key, at most four
        non-critical (src/a.py and src/b.py merge as the closest pair)."""
        alice, bob = (self.job_id(self.workflow, job) for job in ("alice", "bob"))
        crit, high, med = (finding(alice, local, severity, "src/app.py") for local, severity
                           in (("C1", "critical"), ("H1", "high"), ("M1", "medium")))
        lows = tuple(finding(bob, f"L{i}", "low", f"src/{name}.py")
                     for i, name in enumerate("abcd", 1))
        workflow = self.complete_all(self.workflow, {"alice": (crit, high, med), "bob": lows})
        evidence = self.evidence(workflow)
        c, h, m = crit["finding_id"], high["finding_id"], med["finding_id"]
        la, lb, lc, ld = (row["finding_id"] for row in lows)

        def rework(groups: dict[str, list[str]]) -> dict:
            names = tuple(sorted(groups))
            return close_payload(with_groups(evidence, groups), groups=names,
                                 tasks=tuple(task(name, f"fix-{name}") for name in names))

        wrong = {"split_file": {"c": [c], "h": [h], "m": [m], "ab": [la, lb], "x": [lc],
                                "y": [ld]},
                 "critical_shares": {"chm": [c, h, m], "ab": [la, lb], "x": [lc], "y": [ld]},
                 "five_non_critical": {"c": [c], "hm": [h, m], "a": [la], "b": [lb],
                                       "x": [lc], "y": [ld]}}
        for name, groups in wrong.items():
            with self.subTest(grouping=name):
                self.refused(workflow, rework(groups), ("grouping_mismatch",))
        legal = rework({"c": [c], "hm": [h, m], "ab": [la, lb], "x": [lc], "y": [ld]})
        closed, result = self.close(workflow, legal)
        self.assert_close_row(closed, workflow, legal["evidence"], "rework", result)
        self.assertEqual(sorted(result["task_ids"]),
                         ["fix-ab", "fix-c", "fix-hm", "fix-x", "fix-y"])

    def test_rework_task_ids_must_be_new(self) -> None:
        high = finding(self.job_id(self.workflow, "alice"), "H1", "high")
        workflow = self.complete_all(self.workflow, {"alice": (high,)})
        self.assertIn("a", [row["id"] for row in workflow["tasks"]])
        evidence = with_groups(self.evidence(workflow), {"g-app": [high["finding_id"]]})
        for task_id in ("a", "review-fix-app"):  # an existing task id; the controller's prefix
            with self.subTest(task_id=task_id):
                self.refused(workflow, close_payload(evidence, groups=("g-app",),
                                                     tasks=(task("g-app", task_id),)))
        _closed, result = self.close(workflow, close_payload(
            evidence, groups=("g-app",), tasks=(task("g-app", "fix-app"),)))
        self.assertEqual(result["task_ids"], ["fix-app"])

    def test_task_overflow_closes_with_empty_rework_fields(self) -> None:
        high = finding(self.job_id(self.workflow, "alice"), "H1", "high")
        workflow = self.complete_all(self.workflow, {"alice": (high,)})
        evidence = with_groups(self.evidence(workflow), {"g-app": [high["finding_id"]]})
        rework = close_payload(evidence, groups=("g-app",), tasks=(task("g-app", "fix-app"),))

        def with_tasks(count: int) -> dict:
            padded = copy.deepcopy(workflow)
            padded["tasks"] += [done_task(i) for i in range(count - len(padded["tasks"]))]
            return padded

        full = with_tasks(256)
        self.refused(full, rework, ("grouping_mismatch",))
        closed, result = self.close(full, close_payload(evidence))
        row = self.assert_close_row(closed, full, evidence, "rework_overflow", result)
        self.assertEqual((result["task_ids"], closed["tasks"]), ([], full["tasks"]))
        self.assert_retained(closed, row, {high["finding_id"]: ("rework_overflow", None)})
        room = with_tasks(255)
        self.refused(room, close_payload(evidence), ("grouping_mismatch",))
        closed, result = self.close(room, rework)
        self.assertEqual((result["outcome"], result["task_ids"]), ("rework", ["fix-app"]))
        self.assertEqual(len(closed["tasks"]), 256)

    def test_critical_closes_on_every_path(self) -> None:
        critical = finding(self.job_id(self.workflow, "alice"), "C1", "critical")
        below = self.complete_all(self.workflow, {"alice": (critical,)})
        evidence = with_groups(self.evidence(below), {"g-c": [critical["finding_id"]]})
        rework = close_payload(evidence, groups=("g-c",), tasks=(task("g-c", "fix-c"),))
        self.assertEqual(self.close(below, rework, loop=True)[1]["outcome"], "rework")
        capped = self.at_cap(below)
        self.refused(capped, rework, ("grouping_mismatch",), loop=True)
        loop_closed, loop = self.close(capped, close_payload(evidence), loop=True)
        row = self.assert_close_row(loop_closed, capped, evidence, "cap_critical", loop)
        self.assertEqual(loop["custody_op_id"], f"{STEM}-r{row['revision']}-custody")
        self.assertEqual([item["op_id"] for item in custody.pending(loop_closed, PRD)],
                         [loop["custody_op_id"]])
        self.assert_retained(loop_closed, row, {critical["finding_id"]: ("cap_critical", None)})
        paused, pause = self.close(capped, close_payload(evidence))
        row = self.assert_close_row(paused, capped, evidence, "cap_pause", pause)
        self.assertEqual((pause["task_ids"], pause["custody_op_id"]), ([], None))
        self.assertEqual(custody.pending(paused, PRD), [])
        self.assert_retained(paused, row, {critical["finding_id"]: ("cap_pause", None)})

    def test_max_envelopes_close_with_critical(self) -> None:
        self.assertEqual(review.ENVELOPE_FINDINGS, 64)
        stage_jobs = list(self.workflow["review"]["stage"]["jobs"])
        findings = {job: tuple(finding(self.job_id(self.workflow, job), f"F{i:02d}", "medium",
                                       f"src/{job}/m{i}.py") for i in range(64))
                    for job in stage_jobs}
        findings["alice"] = (finding(self.job_id(self.workflow, "alice"), "C00", "critical"),
                             *findings["alice"][1:])
        workflow = self.at_cap(self.complete_all(self.workflow, findings))
        evidence = self.evidence(workflow)
        closed, result = self.close(workflow, close_payload(evidence), loop=True)
        row = self.assert_close_row(closed, workflow, evidence, "cap_critical", result)
        self.assert_retained(closed, row, {item["finding_id"]: ("cap_critical", None)
                                           for rows in findings.values() for item in rows})
        self.assertEqual(len(deferrals(closed)), 64 * len(stage_jobs))
        self.assertEqual(len(custody.pending(closed, PRD)), 1)

    def test_custody_survives_stall(self) -> None:
        """The review.close half: an at-cap critical with more than 64
        non-critical file keys opens custody, never `rework_overflow`."""
        alice, blake = (self.job_id(self.workflow, job) for job in ("alice", "blake"))
        rows = {"alice": (finding(alice, "C00", "critical"),
                          *(finding(alice, f"M{i:02d}", "medium", f"src/m{i}.py")
                            for i in range(63))),
                "blake": tuple(finding(blake, f"B{i}", "low", f"lib/b{i}.py") for i in range(2))}
        workflow = self.complete_all(self.workflow, rows)
        evidence = self.evidence(workflow)
        overflow, below = self.close(workflow, close_payload(evidence), loop=True)
        self.assertEqual((below["outcome"], below["custody_op_id"]), ("rework_overflow", None))
        self.assertEqual(custody.pending(overflow, PRD), [])
        closed, result = self.close(self.at_cap(workflow), close_payload(evidence), loop=True)
        self.assertEqual(result["outcome"], "cap_critical")
        self.assertEqual([item["op_id"] for item in custody.pending(closed, PRD)],
                         [result["custody_op_id"]])
        self.assertEqual(len(deferrals(closed)), 66)  # 1 critical, 63 + 2 others: 65 file keys
