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


@pytest.mark.xfail(strict=True, reason=f"autopilot_state.lane does not exist yet; {LANE_TASK}")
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
