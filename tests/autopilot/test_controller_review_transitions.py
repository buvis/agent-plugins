"""Phase 0 `review_policy_equivalence`: the frozen transition rows and the
phase each row drives `lifecycle.apply` to. Moved out of
`test_controller_review.py` to keep that file under 800 lines.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "plugins" / "autopilot"
CONTROLLER = PACKAGE / "controller"
SCRIPTS = PACKAGE / "scripts"
for _path in (CONTROLLER, SCRIPTS):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from autopilot_state import lifecycle

# -- transition rows --------------------------------------------------------

TRANSITION_ROWS = [
    (("build", "tasks_done"), "review"),
    (("review", "rework"), "review"),
    (("review", "converged"), "done"),
    (("done", "more_prds"), "build"),
    (("done", "drained"), ""),
    (("build", "drained"), ""),
]


def test_review_policy_equivalence_transition_rows_are_frozen():
    current = {key: row.next_phase for key, row in lifecycle.TRANSITIONS.items()}
    frozen = dict(TRANSITION_ROWS)
    assert {key: current.get(key) for key in frozen} == frozen
    assert set(current) - set(frozen) <= {("done", "review_required")}


def test_review_policy_equivalence_review_required_reopens_review():
    assert lifecycle.TRANSITIONS[("done", "review_required")].next_phase == "review"


def running(phase: str) -> dict:
    return {"batch": {"completed_prds": [], "parks_consecutive": 0},
            "work": {"prd": "00001-example", "phase": phase, "completed_phases": [],
                     "lane": "full", "lane_reason": "design",
                     "code_lane": {"lane": "full", "reason": "design",
                                   "named_paths": [], "cards": []}},
            "recovery": None, "tasks": [], "jobs": [], "review": {"cap": 2}}


@pytest.mark.parametrize("row", TRANSITION_ROWS, ids=["-".join(row[0]) for row in TRANSITION_ROWS])
def test_review_policy_equivalence_every_transition_row_drives_apply_to_its_phase(
        row, monkeypatch):
    (phase, outcome), next_phase = row
    workflow = running(phase)
    if (phase, outcome) == ("review", "rework"):
        # the rework guard needs a rework close for the current round
        workflow["review"]["closes"] = [
            {"generation": 0, "cycle": 1, "lane": "full", "outcome": "rework"}]
    if (phase, outcome) == ("review", "converged"):
        # the table is under test, not the acceptance predicate, which reads the
        # PRD and git; its own tests run on a real repository
        monkeypatch.setattr(lifecycle, "_acceptance", lambda *_args: (None, ""))
    before = json.loads(json.dumps(workflow))
    assert lifecycle.next_phase(phase, outcome) == next_phase
    if (phase, outcome) == ("done", "more_prds"):
        # refused while work is active; the row stays only for contract stability
        with pytest.raises(lifecycle.UnknownTransition, match="work_active"):
            lifecycle.apply(workflow, outcome)
    else:
        moved = lifecycle.apply(workflow, outcome)
        # a drained row ends the batch ("" next phase) with the PRD record at done
        assert moved["work"]["phase"] == (next_phase or "done")
    assert workflow == before


@pytest.mark.parametrize("phase,outcome", [
    ("build", "converged"), ("done", "rework"), ("review", "tasks_done"), ("review", "")])
def test_review_policy_equivalence_unknown_transition_pairs_are_refused(phase, outcome):
    with pytest.raises(lifecycle.UnknownTransition):
        lifecycle.apply(running(phase), outcome)
