"""Core custody (design lines 1958-1963): `custody.open_entry` and
`custody.pending`, and the custody row a `cap_critical` close opens.

The `prd.enter` (`custody_pending`, `custody_full`) half belongs to the lifecycle
task and is not tested here; the `prd.stall` (site `cap_critical`) guard is.
"""

from __future__ import annotations

import copy

import pytest
from test_controller_lifecycle import bucket_of, make_root, make_store, prd_text, request, work

from autopilot_state import protocol
from autopilot_state.protocol import ProtocolError

from controller_review_close_support import (
    PRD, STEM, ReviewCloseCase, close_payload, deferrals, finding, last_close, task, with_groups,
)
from controller_review_support import git

from autopilot_state import custody


def entry(prd: str, revision: int, discharge: object = None) -> dict:
    return {"op_id": f"{prd.removesuffix('.md')}-r{revision}-custody", "prd": prd,
            "site": "cap_critical", "commit_range": "a..b", "branch": None, "cycle": 1,
            "close_seq": 1, "close_revision": revision, "follow_up": None,
            "discharge": discharge}


def test_open_entry_appends_one_pending_row_without_changing_its_input():
    earlier = entry("00007-z.md", 3)
    workflow = {"custody": [earlier]}
    before = copy.deepcopy(workflow)
    opened = custody.open_entry(workflow, PRD, site="cap_critical", commit_range="1a2b..3c4d",
                                branch="master", cycle=2, close_seq=3, close_revision=41)
    assert workflow == before
    assert opened["custody"] == [earlier, {
        "op_id": f"{STEM}-r41-custody", "prd": PRD, "site": "cap_critical",
        "commit_range": "1a2b..3c4d", "branch": "master", "cycle": 2, "close_seq": 3,
        "close_revision": 41, "follow_up": None, "discharge": None}]


def test_open_entry_defaults_custody_to_empty_and_names_the_prd_stem():
    opened = custody.open_entry({}, "00031-other-name.md", site="cap_critical",
                                commit_range="aa..bb", branch=None, cycle=1, close_seq=7,
                                close_revision=99)
    assert opened["custody"] == [{
        "op_id": "00031-other-name-r99-custody", "prd": "00031-other-name.md",
        "site": "cap_critical", "commit_range": "aa..bb", "branch": None, "cycle": 1,
        "close_seq": 7, "close_revision": 99, "follow_up": None, "discharge": None}]


def test_pending_lists_only_undischarged_rows_of_that_prd():
    rows = [entry(PRD, 5), entry(PRD, 6, discharge={"revision": 8}),
            entry("00002-bc.md", 7), entry(PRD, 9)]
    workflow = {"custody": rows}
    assert custody.pending(workflow, PRD) == [rows[0], rows[3]]
    assert custody.pending(workflow, "00002-bc.md") == [rows[2]]
    assert custody.pending(workflow, "00002.md") == []
    assert custody.pending({"custody": []}, PRD) == []
    assert custody.pending({}, PRD) == []


class CustodyCloseTest(ReviewCloseCase):
    lane = "full"

    def at_cap_critical(self) -> tuple[dict, dict, tuple[dict, dict]]:
        critical = finding(self.job_id(self.workflow, "alice"), "C1", "critical")
        high = finding(self.job_id(self.workflow, "bob"), "H1", "high", "src/util.py")
        workflow = self.at_cap(self.complete_all(self.workflow, {"alice": (critical,),
                                                                 "bob": (high,)}))
        return workflow, self.evidence(workflow), (critical, high)

    def test_cap_critical_close_opens_one_pending_row(self) -> None:
        workflow, evidence, findings = self.at_cap_critical()
        closed, result = self.close(workflow, close_payload(evidence), loop=True)
        self.assertEqual(result["outcome"], "cap_critical")
        row, head = last_close(closed), self.head()
        expected = {"op_id": f"{STEM}-r{row['revision']}-custody", "prd": PRD,
                    "site": "cap_critical", "commit_range": f"{self.entry}..{head}",
                    "branch": "master", "cycle": 1, "close_seq": row["seq"],
                    "close_revision": row["revision"], "follow_up": None, "discharge": None}
        self.assertEqual(custody.pending(closed, PRD), [expected])
        self.assertEqual(closed["custody"], [*workflow.get("custody", []), expected])
        self.assertEqual((result["custody_op_id"], row["custody_op_id"]),
                         (expected["op_id"], expected["op_id"]))
        self.assertEqual(sorted(item["finding"]["finding_id"]
                                for item in deferrals(closed, row["revision"])),
                         sorted(item["finding_id"] for item in findings))
        git(self.root, "checkout", "-q", "--detach")
        detached, _result = self.close(workflow, close_payload(evidence), loop=True)
        self.assertIsNone(custody.pending(detached, PRD)[0]["branch"])

    def test_cap_critical_at_cycle_two_opens_a_cycle_two_row(self) -> None:
        """Cycle 1 reworks a high finding and defers a medium; cycle 2 (the
        cap) closes `cap_critical`. The row names cycle 2, and the two closes
        commit distinct revisions, so no deferral or custody id repeats."""
        alice = self.job_id(self.workflow, "alice")
        high, medium = finding(alice, "H1", "high"), finding(alice, "M1", "medium", "src/util.py")
        first = self.complete_all(self.workflow, {"alice": (high, medium)})
        evidence = with_groups(self.evidence(first), {"g-app": [high["finding_id"]]})
        reworked, result = self.close(first, close_payload(
            evidence, groups=("g-app",), tasks=(task("g-app", "fix-app"),),
            deferred=(medium["finding_id"],)), loop=True)
        self.assertEqual(result["outcome"], "rework")
        cycle2 = self.next_cycle(reworked)
        critical = finding(self.job_id(cycle2, "bob"), "C2", "critical")
        cycle2 = self.complete_all(cycle2, {"bob": (critical,)})
        self.assertEqual((cycle2["review"]["cycle"], cycle2["review"]["cap"]), (2, 2))
        evidence = self.evidence(cycle2)
        closed, result = self.close(cycle2, close_payload(evidence), loop=True)
        row = self.assert_close_row(closed, cycle2, evidence, "cap_critical", result)
        self.assertEqual([(item["op_id"], item["cycle"], item["close_seq"], item["close_revision"])
                          for item in custody.pending(closed, PRD)],
                         [(f"{STEM}-r{row['revision']}-custody", 2, row["seq"], row["revision"])])
        revisions = [item["revision"] for item in closed["review"]["closes"]]
        self.assertEqual(len(revisions), len(set(revisions)))
        rows = closed["batch"]["review_deferrals"]
        self.assertEqual(len({item["deferral_id"] for item in rows}), len(rows))
        self.assertTrue(all(item["deferral_id"].startswith(f"{STEM}-r{item['close_revision']}-d")
                            for item in rows))
        self.assertEqual({item["finding"]["finding_id"] for item in rows},
                         {medium["finding_id"], critical["finding_id"]})
        op_ids = [item["op_id"] for item in closed["custody"]]
        self.assertEqual(len(op_ids), len(set(op_ids)))

    def test_pending_custody_refuses_converged_close(self) -> None:
        workflow = self.complete_all(self.workflow)
        payload = close_payload(self.evidence(workflow))
        opened = {"site": "cap_critical", "commit_range": f"{self.entry}..{self.head()}",
                  "branch": "master", "cycle": 1, "close_seq": 1, "close_revision": 2}
        held = custody.open_entry(workflow, PRD, **opened)
        self.refused(held, payload)
        other = custody.open_entry(workflow, "00009-z.md", **opened)
        _closed, result = self.close(other, payload)
        self.assertEqual(result["outcome"], "converged")
        discharged = copy.deepcopy(held)
        discharged["custody"][-1]["discharge"] = {"revision": 3}
        self.assertEqual(self.close(discharged, payload)[1]["outcome"], "converged")


STALL_PRD = "00002-b.md"


def stall_case(tmp_path, *, rows: list[dict], closes: list[dict]):
    """A wip PRD under a stored state, and the `prd.stall cap_critical` request plus the
    state `run_saga` is handed, carrying the given custody rows and review closes."""
    root = make_root(tmp_path, wip={STALL_PRD: prd_text()})
    store = make_store(root, work=work(STALL_PRD))
    stall = request(store, "prd.stall",
                    {"prd": STALL_PRD, "site": "cap_critical", "detail": "critical at cap"})
    current = store.read()
    current["workflow"] = {**current["workflow"], "custody": rows, "review": {"closes": closes}}
    return root, store, stall, current


def test_cap_critical_stall_without_custody_is_refused_and_moves_nothing(tmp_path):
    root, store, stall, current = stall_case(tmp_path, rows=[], closes=[])
    with pytest.raises(ProtocolError) as caught:
        protocol.run_saga(stall, current, store)
    assert (caught.value.code, caught.value.rule) == ("rejected_evidence", "custody_required")
    assert bucket_of(root, STALL_PRD) == ["wip"]


def test_cap_critical_stall_needs_the_row_the_last_close_opened(tmp_path):
    older, newer = entry(STALL_PRD, 3), entry(STALL_PRD, 5)
    closes = [{"custody_op_id": older["op_id"]}, {"custody_op_id": None}]
    root, store, stall, current = stall_case(tmp_path, rows=[older, newer], closes=closes)
    with pytest.raises(ProtocolError) as caught:
        protocol.run_saga(stall, current, store)
    assert caught.value.rule == "custody_required"
    assert bucket_of(root, STALL_PRD) == ["wip"]


def test_cap_critical_stall_refuses_another_prds_row_and_a_discharged_one(tmp_path):
    other, done = entry("00009-z.md", 5), entry(STALL_PRD, 5, discharge={"revision": 6})
    for row in (other, done):
        root, store, stall, current = stall_case(
            tmp_path / row["prd"] / str(row["close_revision"]), rows=[row],
            closes=[{"custody_op_id": row["op_id"]}])
        with pytest.raises(ProtocolError) as caught:
            protocol.run_saga(stall, current, store)
        assert caught.value.rule == "custody_required"
        assert bucket_of(root, STALL_PRD) == ["wip"]


def test_cap_critical_stall_with_the_matching_pending_row_moves_the_prd_to_hold(tmp_path):
    row = entry(STALL_PRD, 5)
    root, store, stall, current = stall_case(tmp_path, rows=[row],
                                             closes=[{"custody_op_id": row["op_id"]}])
    protocol.run_saga(stall, current, store)
    assert bucket_of(root, STALL_PRD) == ["hold"]


def test_other_stall_sites_need_no_custody(tmp_path):
    root, store, stall, current = stall_case(tmp_path, rows=[], closes=[])
    stall = {**stall, "payload": {**stall["payload"], "site": "wrapper_died"}}
    protocol.run_saga(stall, current, store)
    assert bucket_of(root, STALL_PRD) == ["hold"]
