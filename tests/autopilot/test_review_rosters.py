"""fast_track_roster: lane rosters per predicate combination, plan_lenses
role preservation and the diversity guard, and solo-lane escalation."""

from __future__ import annotations

import copy
import importlib
import itertools
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "plugins" / "autopilot" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

integrations = importlib.import_module("integrations")
roles = importlib.import_module("roles")

POLICY = json.loads((ROOT / "plugins" / "autopilot" / "contracts" / "review-policy-v1.json")
                    .read_text(encoding="utf-8"))
MODELS = {"alice": "opus", "blake": "sonnet", "bob": "gpt-5.5", "carl": "gemini-3-pro", "eve": "haiku"}
LANES = ("full", "fast-track", "solo")
ESCALATE_SIGNALS = ["unnamed_path", "security_diff", "check_failed", "critical_finding",
                    "high_unresolved", "suite_red", "review_failed"]
COMBOS = list(itertools.product(LANES, (True, False), ("fable", "Fable", None), (True, False)))


def expected_roster(lane: str, gemini_cli: bool, doubt: str | None, codex_impl: bool) -> list[str]:
    carl = ["carl"] if gemini_cli else []
    if lane == "solo":
        return ["alice"]
    if lane == "fast-track":
        return ["alice", "blake", "eve", "bob"] + carl
    return ["alice", "blake", "bob"] + carl + (["eve"] if doubt == "fable" or codex_impl else [])


def plan(lane="full", *, gemini_cli=False, doubt=None, implementor="anthropic", native="anthropic",
         models=None, available=frozenset(), policy=POLICY, **kwargs) -> dict:
    return integrations.plan_lenses(
        policy, lane, gemini_cli_available=gemini_cli, doubt_reviewer=doubt,
        implementor_provider=implementor, native_provider=native,
        models=MODELS if models is None else models, available=available, **kwargs,
    )


def lens_roles(result: dict) -> list[str]:
    return [lens["role"] for lens in result["lenses"]]


@pytest.mark.parametrize(("lane", "gemini_cli", "doubt", "codex_impl"), COMBOS)
def test_roster_matches_the_lane_and_its_predicates(lane, gemini_cli, doubt, codex_impl):
    facts = roles.ProfileFacts(gemini_cli_available=gemini_cli, doubt_reviewer=doubt,
                               implementor_codex_present=codex_impl)
    got = roles.roster(POLICY, POLICY["procedure"]["lanes"][lane], facts)
    assert got == expected_roster(lane, gemini_cli, doubt, codex_impl)


@pytest.mark.parametrize(("lane", "gemini_cli", "doubt", "implementor"),
                         list(itertools.product(LANES, (True, False), ("fable", None), ("anthropic", "openai"))))
def test_plan_lenses_never_drops_a_role_when_every_integration_is_absent(lane, gemini_cli, doubt, implementor):
    result = plan(lane, gemini_cli=gemini_cli, doubt=doubt, implementor=implementor)
    expected = expected_roster(lane, gemini_cli, doubt, implementor == "openai")
    assert lens_roles(result) == expected
    for lens in result["lenses"]:
        assert (lens["route"], lens["provider"], lens["model"]) == ("native", "anthropic", MODELS[lens["role"]])
        if lens["role"] in ("alice", "bob", "carl"):
            assert lens["fallback_used"] is True


@pytest.mark.parametrize(("implementor", "expected"), [
    ("openai", ["alice", "blake", "bob", "eve"]),
    ("anthropic", ["alice", "blake", "bob"]),
    ("google", ["alice", "blake", "bob"]),
])
def test_only_an_openai_implementor_adds_eve_to_the_full_roster(implementor, expected):
    assert lens_roles(plan(implementor=implementor)) == expected
    assert lens_roles(plan(implementor=implementor, available=frozenset({"codex"}))) == expected


EDITED_LANES = {
    "full": (["bob", "alice"], [{"job_id": "carl", "predicate_id": "gemini_cli_available"}]),
    "fast-track": (["bob", "eve", "alice"], [{"job_id": "carl", "predicate_id": "gemini_cli_available"},
                                             {"job_id": "blake", "predicate_id": "implementor_codex_present"}]),
    "solo": (["blake", "alice"], []),
}


@pytest.mark.parametrize(("lane", "gemini_cli", "implementor"),
                         list(itertools.product(LANES, (True, False), ("anthropic", "openai"))))
def test_plan_lenses_follows_the_lane_jobs_in_the_given_policy(lane, gemini_cli, implementor):
    policy = copy.deepcopy(POLICY)
    required, conditional = EDITED_LANES[lane]
    policy["procedure"]["lanes"][lane]["required_reviewer_jobs"] = required
    policy["procedure"]["lanes"][lane]["conditional_reviewer_jobs"] = conditional
    facts = roles.ProfileFacts(gemini_cli_available=gemini_cli, doubt_reviewer=None,
                               implementor_codex_present=implementor == "openai")
    expected = roles.roster(policy, policy["procedure"]["lanes"][lane], facts)
    assert expected[:len(required)] == required
    result = plan(lane, gemini_cli=gemini_cli, implementor=implementor, policy=policy)
    assert lens_roles(result) == expected


def test_anthropic_implementor_without_integrations_reports_a_diversity_gap():
    assert plan(implementor="anthropic")["diversity_gap"] is True
    assert plan(implementor="anthropic", available=frozenset({"codex"}))["diversity_gap"] is False
    assert plan(implementor="openai")["diversity_gap"] is False
    assert plan(implementor="anthropic", gemini_cli=True, available=frozenset({"gemini"}))["diversity_gap"] is False
    anthropic_only = [frozenset({"notification"}), frozenset({"consensus-workflow"}), frozenset({"gemini"}),
                      frozenset({"sonnet-runner", "qwen", "engram", "catchup", "consensus-workflow", "notification"})]
    for available in anthropic_only:
        assert plan(implementor="anthropic", available=available)["diversity_gap"] is True, available
    assert plan(implementor="anthropic", native="openai")["diversity_gap"] is False
    assert plan(implementor="openai", native="openai")["diversity_gap"] is True


def test_diversity_gap_follows_the_selected_profile_guard():
    policy = copy.deepcopy(POLICY)
    unguarded = copy.deepcopy(policy["execution_profiles"]["source-parity"])
    unguarded["implementor_diversity_guard"] = False
    policy["execution_profiles"]["unguarded"] = unguarded
    policy["execution_profiles"]["parity-copy"] = copy.deepcopy(policy["execution_profiles"]["source-parity"])
    assert plan(policy=policy, profile_id="unguarded")["diversity_gap"] is False
    assert plan(policy=policy, profile_id="source-parity")["diversity_gap"] is True
    assert plan(policy=policy, profile_id="parity-copy")["diversity_gap"] is True
    assert plan(policy=policy, profile_id="codex-gemini")["diversity_gap"] is True
    assert lens_roles(plan(policy=policy, profile_id="unguarded")) == ["alice", "blake", "bob"]
    policy["execution_profiles"]["codex-gemini"]["implementor_diversity_guard"] = False
    policy["execution_profiles"]["parity-copy"]["implementor_diversity_guard"] = False
    assert plan(policy=policy, profile_id="codex-gemini")["diversity_gap"] is False
    assert plan(policy=policy, profile_id="parity-copy")["diversity_gap"] is False
    assert plan(policy=policy, profile_id="source-parity")["diversity_gap"] is True


@pytest.mark.parametrize("missing", ["alice", "bob", "eve"])
def test_missing_model_for_a_roster_job_raises_key_error_naming_it(missing):
    models = {job: model for job, model in MODELS.items() if job != missing}
    with pytest.raises(KeyError, match=missing):
        plan(implementor="openai", models=models)


def test_model_for_a_job_outside_the_roster_is_not_required():
    models = {job: MODELS[job] for job in ("alice", "blake", "bob")}
    assert lens_roles(plan(models=models)) == ["alice", "blake", "bob"]
    assert lens_roles(plan("solo", models={"alice": "opus"})) == ["alice"]


@pytest.mark.parametrize("overrides", [
    {"lane": "Full"}, {"lane": "fast"}, {"lane": ""},
    {"profile_id": "source-parity2"}, {"profile_id": ""},
    {"implementor": "OpenAI"}, {"implementor": "mistral"}, {"implementor": "claude"},
    {"native": "Anthropic"}, {"native": "codex"}, {"native": ""},
], ids=["lane-case", "lane-prefix", "lane-empty", "profile-near-miss", "profile-empty",
        "implementor-case", "implementor-unknown", "implementor-host-name",
        "native-case", "native-host-name", "native-empty"])
def test_unknown_lane_profile_or_provider_raises(overrides):
    overrides = dict(overrides)
    lane = overrides.pop("lane", "full")
    with pytest.raises(ValueError):
        plan(lane, **overrides)


@pytest.mark.parametrize("signal", ESCALATE_SIGNALS)
def test_each_escalate_signal_escalates_the_solo_lane_to_full(signal):
    assert integrations.solo_escalation(POLICY, {signal}) == {"action": "escalate_full", "signals": [signal]}


def test_review_invalid_alone_retries_once():
    assert integrations.solo_escalation(POLICY, {"review_invalid"}) == {
        "action": "retry_once", "signals": ["review_invalid"]}


def test_no_signal_needs_no_action():
    assert integrations.solo_escalation(POLICY, set()) == {"action": "none", "signals": []}


def test_escalate_signals_are_listed_in_rule_order():
    signals = {"suite_red", "unnamed_path", "critical_finding"}
    assert integrations.solo_escalation(POLICY, signals) == {
        "action": "escalate_full", "signals": ["unnamed_path", "critical_finding", "suite_red"]}
    mixed = integrations.solo_escalation(POLICY, {"review_failed", "review_invalid", "security_diff"})
    assert mixed["action"] == "escalate_full"
    assert [s for s in mixed["signals"] if s != "review_invalid"] == ["security_diff", "review_failed"]


def test_escalation_order_comes_from_the_policy_rules():
    policy = copy.deepcopy(POLICY)
    rework = policy["procedure"]["lanes"]["solo"]["rework_policy"]
    rework["escalation_rules"] = list(reversed(rework["escalation_rules"]))
    assert integrations.solo_escalation(policy, {"unnamed_path", "suite_red"}) == {
        "action": "escalate_full", "signals": ["suite_red", "unnamed_path"]}


def test_escalation_actions_and_known_signals_come_from_the_policy():
    policy = copy.deepcopy(POLICY)
    rules = policy["procedure"]["lanes"]["solo"]["rework_policy"]["escalation_rules"]
    for rule in rules:
        if rule["signal"] == "check_failed":
            rule["action"] = "retry_once"
    rules.append({"signal": "lint_red", "action": "escalate_full", "anchor": "solo-escalation"})
    rules[:] = [rule for rule in rules if rule["signal"] != "suite_red"]
    assert integrations.solo_escalation(policy, {"check_failed"})["action"] != "escalate_full"
    assert integrations.solo_escalation(policy, {"check_failed", "review_invalid"}) == {
        "action": "retry_once", "signals": ["review_invalid"]}
    assert integrations.solo_escalation(policy, {"lint_red"}) == {"action": "escalate_full", "signals": ["lint_red"]}
    escalated = integrations.solo_escalation(policy, {"lint_red", "security_diff", "check_failed"})
    assert escalated["action"] == "escalate_full"
    assert [s for s in escalated["signals"] if s != "check_failed"] == ["security_diff", "lint_red"]
    with pytest.raises(ValueError):
        integrations.solo_escalation(policy, {"suite_red"})
    with pytest.raises(ValueError):
        integrations.solo_escalation(POLICY, {"lint_red"})


@pytest.mark.parametrize("signals", [
    {"suite-red"}, {"suite_red_"}, {"review"}, {"Unnamed_path"}, {""},
    {"suite_red", "review_invalidated"},
], ids=["dash", "suffix", "prefix", "case", "empty-name", "mixed-with-known"])
def test_unknown_signal_raises(signals):
    with pytest.raises(ValueError):
        integrations.solo_escalation(POLICY, signals)
