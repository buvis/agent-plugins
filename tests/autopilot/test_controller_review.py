"""Phase 0 `review_policy_equivalence`: the source lane, review and custody
decisions frozen as fixtures before the controller ports them.

Source pin `e960ef1` (`buvis/claude-autopilot`, read-only): `cli/lane.py`,
`cli/lane_check.py`, `work/scripts/work_routing.py`,
`plan-tasks/scripts/classify_tier.py`. Controller pin `f40004a`:
`policy.route`. Each deliberate deviation is pinned with its reason.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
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

import review_evidence
from autopilot_state import lifecycle, policy

POLICY = json.loads((PACKAGE / "contracts" / "review-policy-v1.json").read_text())
LANES = POLICY["procedure"]["lanes"]
FIXTURES = json.loads((PACKAGE / "contracts" / "review-fixtures-v1.json").read_text())
WORKFLOW_CONTRACT = json.loads(
    (PACKAGE / "contracts" / "controller" / "workflow-v1.json").read_text())

SOURCE_REPO = Path.home() / "git" / "src" / "github.com" / "buvis" / "claude-autopilot"
SOURCE_PIN = "e960ef1"
# git blob ids of the frozen source files at the pin; a change means a
# source premise moved and every fixture below must be rechecked.
SOURCE_BLOBS = {
    "skills/run-autopilot/cli/lane.py": "74feab6bbe57c3a770a4fd8077ebc9eade1d5ff1",
    "skills/run-autopilot/cli/lane_check.py": "a92b15a7878084018b437eec255d33aa56471d5c",
    "skills/work/scripts/work_routing.py": "de0b6bd564e24427e5255496970e681cfa173384",
    "skills/plan-tasks/scripts/classify_tier.py": "0759e6a46651e459da0d1097ed00caca4b5628a3",
}

LANE_TASK = "plan task 4: Add lane.py (code lane classification, solo diff check, escalation)"
LIFECYCLE_TASK = "plan task 12: Guard lifecycle transitions and seal completion"
EXPORT_TASK = "plan task 13: Export reviews/verification capabilities"


# -- the source lane table --------------------------------------------------


def prd(declared: dict[str, str], locations: tuple[str, ...] = (), body: str = "") -> str:
    head = "".join(f"{key}: {value}\n" for key, value in declared.items())
    lines = "".join(f"- **Location**: `{path}`\n" for path in locations)
    return f"---\n{head}---\n# PRD\n\n{lines}\n{body}"


def two_phase_tasks() -> str:
    first = "".join(f"- [ ] first step {i}\n" for i in range(21))
    second = "".join(f"- [ ] second step {i}\n" for i in range(20))
    return f"## Tasks\n\n### Phase 1: one\n\n{first}\n### Phase 2: two\n\n{second}"


SKIP = {"design": "skip"}
# id, declared, locations, body, source (lane, reason, named, production, cards),
# controller (lane, reason) or None when the controller keeps the source verdict.
LANE_TABLE = [
    ("override_solo", {"lane": "solo"}, ("src/app.py",), "",
     ("solo", "override", ("src/app.py",), ("src/app.py",), 1), None),
    ("override_fast_track_uncardable", {"lane": "fast-track"}, (), "",
     ("fast-track", "override", (), (), 0), ("full", "uncardable")),
    ("invalid_override_ignored", {"lane": "turbo", **SKIP}, ("src/app.py",), "",
     ("fast-track", "card_sized", ("src/app.py",), ("src/app.py",), 1), None),
    ("hook_path", SKIP, ("plugins/x/hooks/guard.py",), "",
     ("full", "hook", ("plugins/x/hooks/guard.py",), ("plugins/x/hooks/guard.py",), 1),
     None),
    ("hook_basename_near_miss", SKIP, ("src/hook.py",), "",
     ("fast-track", "card_sized", ("src/hook.py",), ("src/hook.py",), 1), None),
    ("security_path", SKIP, ("src/auth.py",), "",
     ("full", "security_path", ("src/auth.py",), ("src/auth.py",), 1), None),
    ("security_near_miss", SKIP, ("src/author.py",), "",
     ("fast-track", "card_sized", ("src/author.py",), ("src/author.py",), 1), None),
    ("unparsed", SKIP, (), "", ("full", "unparsed", (), (), 0), None),
    ("design_not_skipped", {}, ("src/app.py",), "",
     ("full", "design", ("src/app.py",), ("src/app.py",), 1), None),
    ("no_production_code", SKIP, ("docs/guide.md", "tests/test_app.py"), "",
     ("solo", "no_production_code", ("docs/guide.md", "tests/test_app.py"), (), 1), None),
    ("glob_is_uncardable", SKIP, ("src/*.py",), "",
     ("full", "uncardable", ("src/*.py",), ("src/*.py",), 0), None),
    ("two_cards", SKIP, ("src/app.py",), two_phase_tasks(),
     ("fast-track", "card_sized", ("src/app.py",), ("src/app.py",), 2),
     ("full", "multi_card")),
]
LANE_IDS = [row[0] for row in LANE_TABLE]


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(SOURCE_REPO), *args],
                          capture_output=True, timeout=30, check=False)


@pytest.fixture(scope="module")
def source_lane(tmp_path_factory):
    """The source `cli/lane.py` at the pin, loaded from a temporary copy of
    its skill layout (it loads its two path predicates by relative path)."""
    if _git("rev-parse", "--verify", f"{SOURCE_PIN}^{{commit}}").returncode != 0:
        pytest.skip(f"frozen source {SOURCE_REPO} at {SOURCE_PIN} is not reachable here")
    copy = tmp_path_factory.mktemp("source")
    for rel in SOURCE_BLOBS:
        shown = _git("show", f"{SOURCE_PIN}:{rel}")
        assert shown.returncode == 0, shown.stderr
        (copy / rel).parent.mkdir(parents=True, exist_ok=True)
        (copy / rel).write_bytes(shown.stdout)
    spec = importlib.util.spec_from_file_location(
        "source_lane_e960ef1", copy / "skills/run-autopilot/cli/lane.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # its dataclasses resolve their module here
    spec.loader.exec_module(module)
    yield module, copy
    sys.modules.pop(spec.name, None)


def test_review_policy_equivalence_source_premises_are_unchanged_at_the_pin(source_lane):
    listed = _git("ls-tree", SOURCE_PIN, *SOURCE_BLOBS)
    assert listed.returncode == 0, listed.stderr
    blobs = {line.split("\t")[1]: line.split()[2]
             for line in listed.stdout.decode().splitlines()}
    assert blobs == SOURCE_BLOBS


def test_review_policy_equivalence_source_solo_signals_match_lane_check(source_lane):
    _module, copy = source_lane
    text = (copy / "skills/run-autopilot/cli/lane_check.py").read_text()
    assert ('SESSION_SIGNALS = ("critical_finding", "high_unresolved", "suite_red", '
            '"review_failed")') in text
    assert 'CHECK_FAILED = "check_failed"' in text
    assert 'return "unnamed_path"' in text and 'return "security_diff"' in text


@pytest.mark.parametrize("row", LANE_TABLE, ids=LANE_IDS)
def test_review_policy_equivalence_source_classify_at_e960ef1(source_lane, row):
    module, _copy = source_lane
    _id, declared, locations, body, expected, _controller = row
    verdict = module.classify(prd(declared, locations, body), declared)
    assert (verdict.lane, verdict.reason, verdict.paths, verdict.prod_paths,
            verdict.cards) == expected


@pytest.mark.parametrize("row", LANE_TABLE, ids=LANE_IDS)
def test_review_policy_equivalence_policy_route_at_f40004a_equals_source(row):
    _id, declared, _locations, _body, expected, _controller = row
    lane, reason, named, production, cards = expected
    routed = policy.route({**declared, "named_paths": list(named),
                           "production_paths": list(production), "plan_cards": cards})
    assert routed == {"lane": lane, "reason": reason}


# Each case changes one input of a card-sized base, so every signal is read
# on its own: cards, production paths, a later path, and unseen paths.
ROUTE_BASE = {"design": "skip", "named_paths": ["src/app.py"],
              "production_paths": ["src/app.py"], "plan_cards": 1}


@pytest.mark.parametrize("change,expected", [
    ({}, ("fast-track", "card_sized")),
    ({"plan_cards": 0}, ("full", "uncardable")),
    ({"production_paths": []}, ("solo", "no_production_code")),
    ({"production_paths": [], "plan_cards": 0}, ("solo", "no_production_code")),
    ({"named_paths": ["src/login_token.py"],
      "production_paths": ["src/login_token.py"]}, ("full", "security_path")),
    ({"named_paths": ["pkg/foo_hook.py"], "production_paths": ["pkg/foo_hook.py"]},
     ("full", "hook")),
    ({"named_paths": ["src/app.py", "pkg/foo_hook.py"]}, ("full", "hook")),
    ({"lane": "solo", "named_paths": ["pkg/foo_hook.py"]}, ("solo", "override")),
], ids=["base", "no_cards", "no_production", "no_production_no_cards", "unseen_security",
        "unseen_hook", "hook_not_first", "override_beats_hook"])
def test_review_policy_equivalence_policy_route_reads_each_signal_on_its_own(change, expected):
    lane, reason = expected
    assert policy.route({**ROUTE_BASE, **change}) == {"lane": lane, "reason": reason}


# A malformed field, its exact reason, and the well-formed neighbour (same
# change in valid form) that must not run full.
@pytest.mark.parametrize("malformed,reason,valid,valid_routed", [
    ({"named_paths": "src/app.py"}, "unparsed",
     {"named_paths": ["src/app.py"]}, ("fast-track", "card_sized")),
    ({"plan_cards": True}, "uncardable", {"plan_cards": 1}, ("fast-track", "card_sized")),
    ({"plan_cards": "1"}, "uncardable", {"plan_cards": 1}, ("fast-track", "card_sized")),
    ({"production_paths": "", "plan_cards": 0}, "uncardable",
     {"production_paths": [], "plan_cards": 0}, ("solo", "no_production_code")),
], ids=["paths_not_a_list", "cards_bool", "cards_text", "production_not_a_list"])
def test_review_policy_equivalence_policy_route_fails_toward_full(malformed, reason, valid,
                                                                  valid_routed):
    base = {"design": "skip", "named_paths": ["src/app.py"], "plan_cards": 1}
    assert policy.route({**base, **malformed}) == {"lane": "full", "reason": reason}
    lane, valid_reason = valid_routed
    assert policy.route({**base, **valid}) == {"lane": lane, "reason": valid_reason}
    assert policy.route("not a mapping") == {"lane": "full", "reason": "unparsed"}


@pytest.mark.xfail(strict=True, reason=f"autopilot_state.lane does not exist yet; {LANE_TASK}")
@pytest.mark.parametrize("row", LANE_TABLE, ids=LANE_IDS)
def test_review_policy_equivalence_controller_classify_keeps_source_or_named_deviation(row):
    from autopilot_state import lane

    _id, declared, locations, body, expected, controller = row
    source_lane_name, source_reason, named, _production, cards = expected
    verdict = lane.classify(prd(declared, locations, body))
    assert (verdict["lane"], verdict["reason"]) == (controller or (source_lane_name,
                                                                   source_reason))
    assert tuple(verdict["named_paths"]) == named
    assert len(verdict["cards"]) == cards


# -- deviations from the source, each with its reason -----------------------

DEVIATIONS = {
    "cap_unjudged": "a full-lane loop review at the cap with only non-critical findings "
                    "stalls; the source defers them when none regressed (regression "
                    "check is PRD 00114)",
    "multi_card_full": "fast-track with two cards runs full: one stage binds one scope, "
                       "the source reviewed each card with its own lens results",
    "uncardable_override_full": "a fast-track override with zero cards runs full "
                                "(lane-fast-track.md:22-31)",
    "withheld_accept": "custody discharge, the source's accept included, stays reserved "
                       "and unavailable until PRD 00116 and AP00016",
    "terminal_reviewer_unavailable": "a reviewer exhausted after retry with no critical "
                                     "finding ends the review; the source marked it "
                                     "unavailable and went on",
    "no_tail_sweep": "a converged close defers its medium and low tail instead of "
                     "making tail tasks; BEH-377 moves to PRD 00114",
}


def test_review_policy_equivalence_every_lane_deviation_is_named_with_a_reason():
    changed = {row[0]: row[5] for row in LANE_TABLE if row[5] is not None}
    assert changed == {"override_fast_track_uncardable": ("full", "uncardable"),
                       "two_cards": ("full", "multi_card")}
    assert all(reason.strip() for reason in DEVIATIONS.values())
    # every deviation moves toward the larger review, never below the source
    order = {"solo": 0, "fast-track": 1, "full": 2}
    for row in LANE_TABLE:
        if row[5] is not None:
            assert order[row[5][0]] > order[row[4][0]], row[0]


def test_review_policy_equivalence_withheld_accept_keeps_custody_unavailable():
    controller = WORKFLOW_CONTRACT["x-controller"]
    assert controller["reserved_operations"]["custody.discharge"] == "workflow.custody.v1"
    assert controller["reserved_operations"]["custody.record"] == "workflow.custody.v1"
    assert "workflow.custody.v1" in controller["unavailable_capabilities"]


@pytest.mark.xfail(strict=True, reason=f"reviews/verification still unavailable; {EXPORT_TASK}")
def test_review_policy_equivalence_reviews_export_while_custody_stays_withheld():
    unavailable = WORKFLOW_CONTRACT["x-controller"]["unavailable_capabilities"]
    assert "workflow.reviews.v1" not in unavailable
    assert "workflow.verification.v1" not in unavailable
    assert "workflow.custody.v1" in unavailable


# -- cap branches: source outcome vs controller outcome ---------------------

# lane, session mode, cycle position, unresolved items R, source signal (None:
# no escalation rule), source outcome, controller outcome, deviation or None.
CAP_TABLE = [
    ("full", "loop", "below_cap", "critical", None, "rework", "rework", None),
    ("full", "interactive", "below_cap", "high", None, "rework", "rework", None),
    ("full", "loop", "below_cap", "doubt-unmet", "doubt_constraint_unmet",
     "rework", "rework", None),
    ("full", "loop", "at_cap", "critical", "critical_unresolved_at_cap",
     "stall:cap_critical", "cap_critical", None),
    ("full", "loop", "at_cap", "doubt-unmet", "doubt_constraint_unmet",
     "stall:cap_critical", "cap_critical", None),
    ("full", "loop", "at_cap", "high", "high_unresolved_at_cap_loop",
     "defer", "cap_unjudged", "cap_unjudged"),
    ("full", "interactive", "at_cap", "critical", "critical_unresolved_at_cap",
     "cap_pause", "cap_pause", None),
    ("full", "interactive", "at_cap", "high", "high_unresolved_at_cap_interactive",
     "cap_pause", "cap_pause", None),
    ("full", "interactive", "at_cap", "doubt-unmet", "doubt_constraint_unmet",
     "cap_pause", "cap_pause", None),
    ("full", "loop", "at_cap", "none", None, "converged", "converged", None),
    ("full", "loop", "below_cap", "exhausted", "reviewer_failed_after_retry",
     "mark_unavailable", "reviewer_unavailable", "terminal_reviewer_unavailable"),
    ("full", "loop", "at_cap", "medium_tail", None, "tail_sweep", "converged",
     "no_tail_sweep"),
    ("fast-track", "loop", "delta", "high", "critical_or_high_survives_delta",
     "branch_and_park", "park_required", None),
    ("solo", "loop", "initial", "critical", "critical_finding",
     "escalate_full", "escalated", None),
]
CAP_IDS = ["-".join(row[:4]) for row in CAP_TABLE]
# Source outcome -> the policy action that produces it. Renamed outcomes
# (same decision, controller name) are not deviations.
SOURCE_ACTIONS = {"stall:cap_critical": "stall_or_pause", "cap_pause": "stall_or_pause",
                  "defer": "defer", "mark_unavailable": "mark_unavailable",
                  "branch_and_park": "branch_and_park", "escalate_full": "escalate_full"}
RENAMED = {("stall:cap_critical", "cap_critical"), ("branch_and_park", "park_required"),
           ("escalate_full", "escalated")}


def escalation_rules(lane: str) -> dict[str, str]:
    rules = LANES[lane]["rework_policy"]["escalation_rules"]
    return {rule["signal"]: rule["action"] for rule in rules}


@pytest.mark.parametrize("row", CAP_TABLE, ids=CAP_IDS)
def test_review_policy_equivalence_cap_branch_rests_on_a_source_rule(row):
    lane, _mode, _position, _items, signal, source, controller, deviation = row
    if signal is not None:
        rules = escalation_rules(lane)
        assert signal in rules, signal
        if signal == "doubt_constraint_unmet":
            assert rules[signal] == "treat_as_critical"
        else:
            assert rules[signal] == SOURCE_ACTIONS[source]
    same = source == controller or (source, controller) in RENAMED
    assert (deviation is None) == same
    if deviation is not None:
        assert deviation in DEVIATIONS


def test_review_policy_equivalence_doubt_unmet_is_critical_only_in_full():
    assert escalation_rules("full")["doubt_constraint_unmet"] == "treat_as_critical"
    assert "doubt_constraint_unmet" not in escalation_rules("fast-track")
    assert "doubt_constraint_unmet" not in escalation_rules("solo")


def test_review_policy_equivalence_interactive_at_cap_pauses_for_every_item():
    interactive = [row for row in CAP_TABLE if row[1] == "interactive" and row[2] == "at_cap"]
    assert {row[3] for row in interactive} == {"critical", "high", "doubt-unmet"}
    assert {row[6] for row in interactive} == {"cap_pause"}
    loop = [row for row in CAP_TABLE if row[0] == "full" and row[1] == "loop"
            and row[2] == "at_cap" and row[3] in {"critical", "high", "doubt-unmet"}]
    assert {row[3]: row[6] for row in loop} == {
        "critical": "cap_critical", "doubt-unmet": "cap_critical", "high": "cap_unjudged"}


def test_review_policy_equivalence_every_deviation_is_pinned_somewhere():
    used = {row[7] for row in CAP_TABLE if row[7]} | {"multi_card_full",
                                                     "uncardable_override_full",
                                                     "withheld_accept"}
    assert used == set(DEVIATIONS)


@pytest.mark.parametrize("lane,cap,retries", [
    ("full", 2, 1), ("fast-track", 1, 1), ("solo", 1, 1)])
def test_review_policy_equivalence_cap_defaults_and_retry_limit(lane, cap, retries):
    rework = LANES[lane]["rework_policy"]
    assert rework["cycle_cap_default"] == cap
    assert rework["reviewer_retry_limit"] == retries
    expected_override = "prd_frontmatter.rework_cap" if lane == "full" else None
    assert rework["cap_override_source"] == expected_override


# -- solo signals -----------------------------------------------------------

SOURCE_SOLO_SIGNALS = ("unnamed_path", "security_diff", "check_failed",
                       "critical_finding", "high_unresolved", "suite_red", "review_failed")


def test_review_policy_equivalence_solo_signals_all_escalate_to_full():
    rules = escalation_rules("solo")
    escalating = tuple(signal for signal, action in rules.items()
                       if action == "escalate_full")
    assert escalating == SOURCE_SOLO_SIGNALS
    assert rules["review_invalid"] == "retry_once"
    assert "review_invalid" not in SOURCE_SOLO_SIGNALS


def test_review_policy_equivalence_controller_solo_signals_and_lane_order():
    from autopilot_state import lane

    assert lane.SOLO_SIGNALS == SOURCE_SOLO_SIGNALS
    assert lane.LANE_ORDER == {"solo": 0, "fast-track": 1, "full": 2}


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


@pytest.mark.xfail(strict=True, reason=f"(done, review_required) row missing; {LIFECYCLE_TASK}")
def test_review_policy_equivalence_review_required_reopens_review():
    assert lifecycle.TRANSITIONS[("done", "review_required")].next_phase == "review"


def running(phase: str) -> dict:
    return {"batch": {"completed_prds": [], "parks_consecutive": 0},
            "work": {"prd": "00001-example", "phase": phase, "completed_phases": [],
                     "lane": "full", "lane_reason": "design"},
            "recovery": None, "tasks": [], "jobs": [], "review": {"cap": 2}}


@pytest.mark.parametrize("row", TRANSITION_ROWS, ids=["-".join(row[0]) for row in TRANSITION_ROWS])
def test_review_policy_equivalence_every_transition_row_drives_apply_to_its_phase(row):
    (phase, outcome), next_phase = row
    workflow = running(phase)
    before = json.loads(json.dumps(workflow))
    moved = lifecycle.apply(workflow, outcome)
    # a drained row ends the batch ("" next phase) with the PRD record at done
    assert moved["work"]["phase"] == (next_phase or "done")
    assert lifecycle.next_phase(phase, outcome) == next_phase
    assert workflow == before


@pytest.mark.parametrize("phase,outcome", [
    ("build", "converged"), ("done", "rework"), ("review", "tasks_done"), ("review", "")])
def test_review_policy_equivalence_unknown_transition_pairs_are_refused(phase, outcome):
    with pytest.raises(lifecycle.UnknownTransition):
        lifecycle.apply(running(phase), outcome)


# -- AP00012 evidence fixtures: exact payloads, source outcomes -------------

CASES = FIXTURES["cases"]


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_review_policy_equivalence_evidence_fixture_outcome_is_preserved(case):
    result = review_evidence.check_evidence(
        FIXTURES["policies"][case["policy"]], case["expected_context"], case["input"])
    expect = case["expect"]
    assert result["ok"] is (expect["outcome"] == "accepted")
    assert sorted(result.get("defects", [])) == sorted(expect.get("defects", []))


CLEAN = {case["name"]: case for case in CASES
         if case["name"] in {"full-clean", "fast-track-clean", "solo-clean"}}


def _changed_digest(evidence: dict) -> None:
    evidence["policy_binding"]["policy_digest"] = "0" * 64


def _dropped(key: str):
    return lambda evidence: evidence.pop(key)


# One change to an accepted case, and the defect the source names for it.
MUTATIONS = {
    "policy_digest_changed": (_changed_digest, ["policy_digest_mismatch"]),
    "verification_dropped": (_dropped("verification"), ["schema_invalid"]),
    "schema_version_dropped": (_dropped("schema_version"), ["schema_invalid"]),
}


@pytest.mark.parametrize("mutation", MUTATIONS)
@pytest.mark.parametrize("name", sorted(CLEAN))
def test_review_policy_equivalence_evidence_one_change_to_accepted_is_rejected(name, mutation):
    case = CLEAN[name]
    policy_doc = FIXTURES["policies"][case["policy"]]
    evidence = json.loads(json.dumps(case["input"]))
    assert review_evidence.check_evidence(policy_doc, case["expected_context"],
                                          evidence)["ok"] is True
    change, defects = MUTATIONS[mutation]
    change(evidence)
    result = review_evidence.check_evidence(policy_doc, case["expected_context"], evidence)
    assert result["ok"] is False
    assert result["defects"] == defects


@pytest.mark.parametrize("evidence", [{}, "garbage", None, []],
                         ids=["empty", "text", "none", "list"])
def test_review_policy_equivalence_empty_or_garbage_evidence_is_rejected(evidence):
    case = CLEAN["full-clean"]
    result = review_evidence.check_evidence(
        FIXTURES["policies"][case["policy"]], case["expected_context"], evidence)
    assert result["ok"] is False
    assert result["defects"] == ["schema_invalid"]


def test_review_policy_equivalence_evidence_fixtures_cover_both_outcomes_and_policies():
    assert len(CASES) == 55
    assert {case["expect"]["outcome"] for case in CASES} == {"accepted", "rejected"}
    assert {case["policy"] for case in CASES} == set(FIXTURES["policies"])
    assert len({case["name"] for case in CASES}) == len(CASES)


# -- review.record_stage, driven as `review.stage` through the public CLI ----

import copy
import hashlib
import time

from controller_review_support import (
    PRD_SCOPE, WRONG_BASE_RULES, ReviewStageCLITest, assert_bindings, assert_review_jobs,
    assert_staged, expected_roster, pad_workflow, refusal_text,
)


class ReviewStageFullTest(ReviewStageCLITest):
    lane = "full"
    prd_text = prd({"doubt_reviewer": "fable", "consensus_engine": "workflow"},
                   ("src/app.py",))

    def roster(self) -> list[str]:
        return expected_roster("full", fable=True, codex=True)

    def test_full_roster(self) -> None:
        self.reach_review()
        self.swap_owner("session-review")
        head, roster = self.head(), self.roster()
        self.refuse_wrong_base(roster, "full")
        per_job = self.grants(roster, "full", self.entry, head)
        payload = self.payload(per_job, ("builder-zeta", "builder-alpha"))
        result = self.stage(self.owner, payload)
        state, stage = assert_staged(self, result, lane="full", cycle=1, seq=1,
                                     review_pass="initial", escalated=False, roster=roster)
        assert_bindings(self, stage, payload, base=self.entry, head=head, scope=PRD_SCOPE,
                        prior=None, engine="workflow")
        assert_review_jobs(state, stage, per_job)
        self.assertEqual(stage["coordinator"], self.coordinator("session-review"))
        rows = {row["job_id"]: row for row in stage["context"]["resolved_roster"]}
        self.assertEqual(rows["alice"], {"job_id": "alice", "role_id": "consensus",
                                         "required": True, "activation": None})
        # Both eve predicates hold; she joins once, through the first in policy order.
        self.assertEqual(rows["eve"], {"job_id": "eve", "role_id": "doubt", "required": False,
                                       "activation": {"predicate_id": "doubt_reviewer_fable",
                                                      "observed": {"capability": "doubt_reviewer",
                                                                   "value": "fable"}}})
        excluded = {row["job_id"]: row["predicate_id"]
                    for row in stage["context"]["excluded_jobs"]}
        self.assertEqual(excluded, {} if "carl" in roster else {"carl": "gemini_cli_available"})

    def test_roster_too_large(self) -> None:
        review = importlib.import_module("autopilot_state.review")
        self.assertEqual(review.ROSTER_MAX, 6)
        self.reach_review()
        self.swap_owner("session-review")
        roster = self.roster()
        payload = self.payload(self.grants(roster, "full", self.entry, self.head()))
        self.refuse(self.owner, payload, {"roster_too_large"},
                    prefix=self.roster_limit_prefix(len(roster) - 1))
        self.assertIsNone(self.state()["workflow"]["review"].get("stage"))
        result = self.stage(self.owner, payload, prefix=self.roster_limit_prefix(len(roster)))
        self.assertIs(result["staged"], True)
        self.assertEqual(sorted(self.state()["workflow"]["review"]["stage"]["jobs"]),
                         sorted(roster))


class ReviewStageFastTrackTest(ReviewStageCLITest):
    lane = "fast-track"
    prd_text = prd(SKIP, ("src/app.py",))

    def roster(self) -> list[str]:
        return expected_roster("fast-track", fable=False, codex=True)

    def card_scope(self) -> dict:
        return {"kind": "card", "refs": self.cards()}

    def test_fast_track_complete_roster(self) -> None:
        self.reach_review()
        self.swap_owner("session-review")
        head, roster = self.head(), self.roster()
        per_job = self.grants(roster, "fast-track", self.entry, head)
        partial = {job: refs for job, refs in per_job.items() if job != "bob"}
        self.refuse(self.owner, self.payload(partial), {"inputs_insufficient", "context_invalid"})
        diff = f"diff:{self.entry}..{head}"
        blind_diff = {**per_job, "blake": sorted([*per_job["blake"], diff])}
        self.refuse(self.owner, self.payload(blind_diff), {"grant_not_allowed"})
        stale = {job: [ref.replace(diff, f"diff:{self.entry}..{self.entry}") for ref in refs]
                 for job, refs in per_job.items()}
        self.refuse(self.owner, self.payload(stale), {"grant_not_allowed", "inputs_insufficient"})
        forged = self.payload(per_job)
        forged["allowed_inputs"]["manifest_sha256"] = (
            self.payload(partial)["allowed_inputs"]["manifest_sha256"])
        self.refuse(self.owner, forged, WRONG_BASE_RULES)
        self.refuse_wrong_base(roster, "fast-track")
        payload = self.payload(per_job, ("builder-one",))
        result = self.stage(self.owner, payload)
        state, stage = assert_staged(self, result, lane="fast-track", cycle=1, seq=1,
                                     review_pass="initial", escalated=False, roster=roster)
        assert_bindings(self, stage, payload, base=self.entry, head=head,
                        scope=self.card_scope(), prior=None, engine="legacy")
        assert_review_jobs(state, stage, per_job)

    def test_operator_cannot_stage_for_fresh_owner(self) -> None:
        self.reach_review(handoff=False)
        payload = self.payload(self.grants(self.roster(), "fast-track", self.entry, self.head()))
        self.refuse_unnamed(self.owner, payload)  # work.phase is still "build"
        self.handoff()
        self.refuse(self.owner, payload, {"coordinator_not_fresh"})  # the build session
        self.swap_owner("session-review")
        self.refuse(self.operator, payload, {"coordinator_not_caller"})
        self.assertIsNone(self.state()["workflow"]["review"].get("stage"))
        self.assertIs(self.stage(self.owner, payload)["staged"], True)
        self.assertEqual(self.state()["workflow"]["review"]["stage"]["coordinator"],
                         self.coordinator("session-review"))

    def reach_delta(self) -> tuple[str, str, str]:
        """Stage cycle 1 at `first`, close it `rework` there, commit `rework`."""
        self.reach_review()
        self.swap_owner("session-review")
        first = self.head()
        self.stage(self.owner, self.payload(
            self.grants(self.roster(), "fast-track", self.entry, first)))
        bindings = self.state()["workflow"]["review"]["stage"]["context"]["source_bindings"]
        self.assertEqual((bindings["base_sha"], bindings["head_sha"]), (self.entry, first))
        prior = hashlib.sha256(b"cycle-1-evidence").hexdigest()
        self.seed_rework_close(prior)
        rework = self.commit("rework", {"src/app.py": "VALUE = 2\n"})
        return first, rework, prior

    def test_delta_base_is_prior_head(self) -> None:
        first, rework, prior = self.reach_delta()
        self.swap_owner("session-review-2")
        self.assertEqual(len({self.entry, first, rework}), 3)
        from_entry = self.grants(["eve"], "fast-track", self.entry, rework, prior)
        self.refuse(self.owner, self.payload(from_entry),
                    {"grant_not_allowed", "inputs_insufficient"})
        per_job = self.grants(["eve"], "fast-track", first, rework, prior)
        payload = self.payload(per_job)
        result = self.stage(self.owner, payload)
        state, stage = assert_staged(self, result, lane="fast-track", cycle=2, seq=2,
                                     review_pass="delta", escalated=False, roster=["eve"])
        assert_bindings(self, stage, payload, base=first, head=rework,
                        scope=self.card_scope(), prior=prior, engine="legacy")
        assert_review_jobs(state, stage, per_job)

    def test_delta_reviewer_gets_prior_findings(self) -> None:
        first, rework, prior = self.reach_delta()
        self.swap_owner("session-review-2")
        blind = self.grants(["eve"], "fast-track", first, rework)
        self.refuse(self.owner, self.payload(blind), {"inputs_insufficient"})
        stale = hashlib.sha256(b"cycle-0-evidence").hexdigest()
        wrong = self.grants(["eve"], "fast-track", first, rework, stale)
        self.refuse(self.owner, self.payload(wrong), {"grant_not_allowed", "inputs_insufficient"})
        per_job = self.grants(["eve"], "fast-track", first, rework, prior)
        self.assertIn(f"sibling-findings:{prior}", per_job["eve"])
        self.stage(self.owner, self.payload(per_job))
        state = self.state()
        assert_review_jobs(state, state["workflow"]["review"]["stage"], per_job)

    def test_cycle_two_same_coordinator_refused(self) -> None:
        first, rework, prior = self.reach_delta()
        payload = self.payload(self.grants(["eve"], "fast-track", first, rework, prior))
        self.refuse(self.owner, payload, {"coordinator_not_fresh"})
        self.swap_owner("session-review")  # a new lease, the same native session
        self.refuse(self.owner, payload, {"coordinator_not_fresh"})
        self.swap_owner("session-review-2")
        self.assertIs(self.stage(self.owner, payload)["staged"], True)
        review = self.state()["workflow"]["review"]
        self.assertEqual(review["stage"]["coordinator"], self.coordinator("session-review-2"))
        self.assertEqual(review["coordinator_sessions"], ["session-review", "session-review-2"])

    def test_head_moves_between_checks_refused(self) -> None:
        self.reach_review()
        self.swap_owner("session-review")
        head, roster = self.head(), self.roster()
        refused = self.apply_moving_head(
            self.payload(self.grants(roster, "fast-track", self.entry, head)))
        self.assertEqual(refused["error_code"], "rejected_evidence")
        moved = self.head()
        self.assertNotEqual(moved, head, "the race never moved HEAD")
        self.assertIsNone(self.state()["workflow"]["review"].get("stage"))
        payload = self.payload(self.grants(roster, "fast-track", self.entry, moved))
        self.assertIs(self.stage(self.owner, payload)["staged"], True)
        bindings = self.state()["workflow"]["review"]["stage"]["context"]["source_bindings"]
        self.assertEqual(bindings["head_sha"], moved)

    def test_capacity_low_staging_refused(self) -> None:
        review = importlib.import_module("autopilot_state.review")
        protocol = importlib.import_module("autopilot_state.protocol")
        actors = importlib.import_module("autopilot_state.actors")
        self.assertEqual(actors.NORMAL_STATE_LIMIT, 14680064)
        self.reach_review()
        self.swap_owner("session-review")
        state = self.state()
        payload = self.payload(self.grants(self.roster(), "fast-track", self.entry, self.head()))
        limit = actors.NORMAL_STATE_LIMIT - 4 * 1024 * 1024
        over = pad_workflow(state["workflow"], limit + 1)
        untouched = copy.deepcopy(over)
        with self.assertRaises(protocol.ProtocolError) as caught:
            review.record_stage(over, payload, str(self.root), owner=state["owner"],
                                deadline=time.monotonic() + 30)
        self.assertRegex(refusal_text(caught.exception), r"\bcapacity_low\b")
        self.assertTrue(over == untouched, "a refused stage changed its input workflow")
        few = pad_workflow(state["workflow"], limit + 1, text_size=300000)  # bytes, not rows
        self.assertLess(len(few["batch"]["review_deferrals"]), 64)
        with self.assertRaises(protocol.ProtocolError) as caught:
            review.record_stage(few, payload, str(self.root), owner=state["owner"],
                                deadline=time.monotonic() + 30)
        self.assertRegex(refusal_text(caught.exception), r"\bcapacity_low\b")
        under = pad_workflow(state["workflow"], limit - 512 * 1024)
        workflow, result = review.record_stage(under, payload, str(self.root),
                                               owner=state["owner"],
                                               deadline=time.monotonic() + 30)
        self.assertIs(result["staged"], True)
        self.assertEqual(workflow["review"]["stage"]["seq"], 1)
        self.assertTrue(self.state() == state, "a direct reducer call committed to the store")


class ReviewStageSoloTest(ReviewStageCLITest):
    lane = "solo"
    prd_text = prd(SKIP, ("docs/guide.md", "tests/test_app.py"))

    def solo_payload(self) -> tuple[dict, dict]:
        per_job = self.grants(["alice"], "solo", self.entry, self.head())
        return per_job, self.payload(per_job)

    def test_solo_requires_review(self) -> None:
        self.reach_review()
        self.swap_owner("session-review")
        self.refuse_wrong_base(["alice"], "solo")
        per_job, payload = self.solo_payload()
        result = self.stage(self.owner, payload)
        state, stage = assert_staged(self, result, lane="solo", cycle=1, seq=1,
                                     review_pass="initial", escalated=False, roster=["alice"])
        assert_bindings(self, stage, payload, base=self.entry, head=self.head(),
                        scope=PRD_SCOPE, prior=None, engine="legacy")
        assert_review_jobs(state, stage, per_job)
        self.assertEqual(state["workflow"]["work"]["lane"], "solo")
        self.assertNotIn("lane_escalated", state["workflow"]["work"])

    def test_solo_stage_refused_on_build_session_overflow(self) -> None:
        self.reach_review()
        self.swap_owner("session-review")
        _, payload = self.solo_payload()
        self.seed_work(build_sessions_overflow=True)
        self.refuse(self.owner, payload, {"coordinator_unknown"})
        self.seed_work(build_sessions_overflow=False)
        result = self.stage(self.owner, payload)
        self.assertEqual((result["lane"], result["staged"]), ("solo", True))

    def test_red_build_row_escalates_solo_at_staging(self) -> None:
        self.reach_review()
        self.swap_owner("session-review")
        self.seed_build_row("failed")
        roster = expected_roster("full", fable=False, codex=True)
        per_job = self.grants(roster, "full", self.entry, self.head())
        result = self.stage(self.owner, self.payload(per_job))
        state, stage = assert_staged(self, result, lane="full", cycle=1, seq=1,
                                     review_pass="initial", escalated=True, roster=roster)
        work = state["workflow"]["work"]
        self.assertEqual((work["lane"], work["lane_escalated"]),
                         ("full", {"from": "solo", "signal": "suite_red"}))
        eve = {row["job_id"]: row for row in stage["context"]["resolved_roster"]}["eve"]
        self.assertEqual(eve["activation"], {
            "predicate_id": "implementor_codex_present",
            "observed": {"capability": "implementor_codex_present", "value": True}})
        assert_review_jobs(state, stage, per_job)

    def test_escalated_roster_drops_eve_without_codex_implementor(self) -> None:
        self.reach_review(implementor="claude")
        self.swap_owner("session-review")
        self.seed_build_row("failed")
        roster = expected_roster("full", fable=False, codex=False)
        per_job = self.grants(roster, "full", self.entry, self.head())
        result = self.stage(self.owner, self.payload(per_job))
        state, stage = assert_staged(self, result, lane="full", cycle=1, seq=1,
                                     review_pass="initial", escalated=True, roster=roster)
        self.assertIs(state["workflow"]["work"]["codex_implemented"], False)
        self.assertNotIn("eve", stage["jobs"])
        excluded = {(row["job_id"], row["predicate_id"]): row["observed"]
                    for row in stage["context"]["excluded_jobs"]}
        self.assertEqual(excluded[("eve", "implementor_codex_present")],
                         {"capability": "implementor_codex_present", "value": False})
        assert_review_jobs(state, stage, per_job)

    def test_stale_red_build_row_keeps_solo_at_staging(self) -> None:
        self.reach_review()
        self.swap_owner("session-review")
        self.seed_build_rows([(self.entry, "failed"), (self.head(), "passed")])
        _, payload = self.solo_payload()
        result = self.stage(self.owner, payload)
        self.assertEqual((result["lane"], result["escalated"]), ("solo", False))
        self.assertEqual(list(self.state()["workflow"]["review"]["stage"]["jobs"]), ["alice"])
        self.assertNotIn("lane_escalated", self.state()["workflow"]["work"])

    def test_green_build_row_keeps_solo_at_staging(self) -> None:
        self.reach_review()
        self.swap_owner("session-review")
        self.seed_build_row("passed")
        _, payload = self.solo_payload()
        result = self.stage(self.owner, payload)
        self.assertEqual((result["lane"], result["escalated"]), ("solo", False))
        self.assertNotIn("lane_escalated", self.state()["workflow"]["work"])
