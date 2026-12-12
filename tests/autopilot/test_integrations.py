"""integrations.py design §4/§5 contract: runner result classification, the
retry table, optional integration fallbacks and the auth-failure native route."""

from __future__ import annotations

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

POLICY = json.loads((ROOT / "plugins" / "autopilot" / "contracts" / "review-policy-v1.json")
                    .read_text(encoding="utf-8"))
OPTIONAL_IDS = {"codex", "gemini", "sonnet-runner", "qwen", "engram", "catchup",
                "consensus-workflow", "notification"}
ALL_AVAILABLE = frozenset(OPTIONAL_IDS)
MODELS = {"alice": "opus", "blake": "sonnet", "bob": "gpt-5.5", "carl": "gemini-3-pro", "eve": "haiku"}
ROLE_ROUTES = {"alice": "consensus-workflow", "bob": "codex", "carl": "gemini"}
ROUTE_PROVIDERS = {"codex": "openai", "gemini": "google", "consensus-workflow": "anthropic"}
UNAVAILABLE = "route_unavailable"
FAILED = "failed"
REFUSAL = "refusal_shape"
OK = "ok"


def plan(lane="full", *, gemini_cli=True, doubt=None, implementor="anthropic", native="anthropic",
         models=None, available=ALL_AVAILABLE, policy=POLICY, **kwargs) -> dict:
    return integrations.plan_lenses(
        policy, lane, gemini_cli_available=gemini_cli, doubt_reviewer=doubt,
        implementor_provider=implementor, native_provider=native,
        models=MODELS if models is None else models, available=available, **kwargs,
    )


def by_role(result: dict) -> dict:
    rows = {lens["role"]: lens for lens in result["lenses"]}
    assert len(rows) == len(result["lenses"]), "a role appears in more than one lens"
    return rows


def test_runner_result_names_and_failure_markers_match_the_contract():
    assert (integrations.RUNNER_OK, integrations.RUNNER_ROUTE_UNAVAILABLE,
            integrations.RUNNER_REFUSAL_SHAPE, integrations.RUNNER_FAILED) == (
        "ok", "route_unavailable", "refusal_shape", "failed")
    assert integrations.AUTH_FAILURE_MARKERS == ("Failed to authenticate", "OAuth session expired")
    assert integrations.SANDBOX_FAILURE_MARKER == "sandbox_apply: Operation not permitted"


@pytest.mark.parametrize(("exit_code", "output", "expected"), [
    (3, "", UNAVAILABLE),
    (4, "R1: pass\nall good", UNAVAILABLE),
    (1, "Failed to authenticate: OAuth session expired", UNAVAILABLE),
    (1, "error: Failed to authenticate with the provider", UNAVAILABLE),
    (2, "line one\nOAuth session expired at 10:00\n", UNAVAILABLE),
    (137, "Failed to authenticate", UNAVAILABLE),
    (124, "Failed to authenticate: OAuth session expired", FAILED),
    (124, "", FAILED),
    (1, "", FAILED),
    (1, "Failed to authorize the request", FAILED),
    (1, "OAuth session refreshed", FAILED),
    (2, "", FAILED),
    (5, "", FAILED),
    (34, "", FAILED),
    (13, "", FAILED),
    (0, "", OK),
    (0, "all checks passed", OK),
    (0, "Failed to authenticate: OAuth session expired", OK),
    (0, "I cannot verify the migration.", OK),
    (0, "R1: pass\nR2: pass\nCannot verify the migration.", OK),
    (0, "R1: fail\nR2: pass\nCANNOT VERIFY the migration.", OK),
    (0, "R1: fail\nR2: fail\n", OK),
    (0, "R1: fail\nR2: fail\nCannot verify the migration.", REFUSAL),
    (0, "R1: fail\nR2: pass\nCannot verify the migration.", OK),
    (0, "R7: fail\nI cannot verify the schema change.", REFUSAL),
    (0, "R12: fail\nCANNOT VERIFY the migration.", REFUSAL),
    (0, "the build failed; cannot verify", OK),
    (0, "R1: fail\nbypass mode\ncannot verify", REFUSAL),
], ids=["exit-3", "exit-4", "exit-1-both-markers", "exit-1-authenticate", "exit-2-oauth-expired",
        "exit-137-auth", "exit-124-auth-is-timeout", "exit-124", "exit-1-plain", "exit-1-near-miss-authorize",
        "exit-1-near-miss-oauth", "exit-2-plain", "exit-5", "exit-34", "exit-13", "exit-0-empty",
        "exit-0-text", "exit-0-auth-text", "exit-0-cannot-verify-no-verdict", "exit-0-passing-verdicts",
        "exit-0-mixed-verdicts", "exit-0-all-fail-no-cannot-verify", "exit-0-all-fail-cannot-verify",
        "exit-0-one-pass-cannot-verify", "exit-0-single-r7-fail", "exit-0-multi-digit-r12-fail",
        "exit-0-fail-prose-without-verdict", "exit-0-pass-substring-is-not-a-verdict"])
def test_classify_runner_result_maps_exit_code_and_output(exit_code, output, expected):
    assert integrations.classify_runner_result(exit_code, output) == expected


@pytest.mark.parametrize(("result", "retries_left", "expected"), [
    ("route_unavailable", 1, {"action": "native_same_model", "spends_retry": False}),
    ("route_unavailable", 0, {"action": "native_same_model", "spends_retry": False}),
    ("refusal_shape", 1, {"action": "retry_inlined", "spends_retry": True}),
    ("refusal_shape", 2, {"action": "retry_inlined", "spends_retry": True}),
    ("refusal_shape", 0, {"action": "lane_failed", "spends_retry": False}),
    ("failed", 1, {"action": "retry", "spends_retry": True}),
    ("failed", 3, {"action": "retry", "spends_retry": True}),
    ("failed", 0, {"action": "lane_failed", "spends_retry": False}),
    ("ok", 1, {"action": "accept", "spends_retry": False}),
    ("ok", 0, {"action": "accept", "spends_retry": False}),
])
def test_next_action_follows_the_retry_table(result, retries_left, expected):
    assert integrations.next_action(result, retries_left) == expected


@pytest.mark.parametrize("result", ["bogus", "OK", "fail", ""])
def test_next_action_rejects_an_unknown_result_instead_of_spending_a_retry(result):
    with pytest.raises(ValueError, match="unknown runner result"):
        integrations.next_action(result, 1)


def test_exit_one_auth_failure_routes_native_without_retry():
    result = integrations.classify_runner_result(1, "Failed to authenticate: OAuth session expired")
    assert result == "route_unavailable"
    assert integrations.next_action(result, retries_left=1) == {
        "action": "native_same_model", "spends_retry": False}
    models = {**MODELS, "bob": "gpt-5.5-codex-high"}
    rows = by_role(plan(models=models, available=ALL_AVAILABLE - {"codex"}))
    assert rows["bob"] == {"role": "bob", "route": "native", "provider": "anthropic",
                           "model": "gpt-5.5-codex-high", "fallback_used": True}
    assert rows["alice"]["route"] == "consensus-workflow"
    assert rows["alice"]["model"] == "opus"


def test_optional_integrations_name_exactly_the_contract_ids():
    assert set(integrations.OPTIONAL_INTEGRATIONS) == OPTIONAL_IDS
    assert len(integrations.OPTIONAL_INTEGRATIONS) == 8


@pytest.mark.parametrize(("integration_id", "words"), [
    ("codex", ("claude", "same model")),
    ("gemini", ("carl", "predicate")),
    ("sonnet-runner", ("native", "same model")),
    ("qwen", ("claude", "task tier")),
    ("engram", ("capsule", "gap")),
    ("catchup", ("skip", "gap")),
    ("consensus-workflow", ("native", "alice")),
    ("notification", ("no-op",)),
])
def test_each_optional_integration_describes_its_source_fallback(integration_id, words):
    rule = integrations.OPTIONAL_INTEGRATIONS[integration_id]
    assert isinstance(rule, str)
    assert rule.strip()
    for word in words:
        assert word in rule.lower(), f"{integration_id} fallback does not mention {word!r}: {rule!r}"


def test_optional_integration_fallbacks_are_distinct_and_keep_their_own_key_words():
    rules = {key: value.lower() for key, value in integrations.OPTIONAL_INTEGRATIONS.items()}
    assert len(set(rules.values())) == len(rules), "two integrations share one fallback rule"
    owners = {"no-op": {"notification"}, "task tier": {"qwen"}, "alice": {"consensus-workflow"},
              "carl": {"gemini"}, "predicate": {"gemini"}}
    for word, owner in owners.items():
        assert {key for key, rule in rules.items() if word in rule} == owner, word
    assert "claude" not in rules["notification"]
    assert "native" not in rules["notification"]


def test_role_integration_names_the_preferred_route_of_each_routed_role():
    assert integrations.ROLE_INTEGRATION == {"alice": "consensus-workflow", "bob": "codex", "carl": "gemini"}


@pytest.mark.parametrize(("role", "native"), list(itertools.product(
    ("alice", "bob", "carl"), ("anthropic", "openai", "google"))))
def test_plan_lenses_routes_a_role_only_through_its_preferred_integration(role, native):
    integration = ROLE_ROUTES[role]
    rows = by_role(plan(implementor="openai", native=native, available=frozenset({integration})))
    assert rows[role] == {"role": role, "route": integration, "provider": ROUTE_PROVIDERS[integration],
                          "model": MODELS[role], "fallback_used": False}
    for other, lens in rows.items():
        if other != role:
            assert (lens["route"], lens["provider"]) == ("native", native), other
    rows = by_role(plan(implementor="openai", native=native, available=ALL_AVAILABLE - {integration}))
    assert rows[role] == {"role": role, "route": "native", "provider": native,
                          "model": MODELS[role], "fallback_used": True}


@pytest.mark.parametrize("lane", ["full", "fast-track", "solo"])
def test_no_available_integration_keeps_every_mandatory_role(lane):
    required = POLICY["procedure"]["lanes"][lane]["required_reviewer_jobs"]
    rows = by_role(plan(lane, gemini_cli=False, available=frozenset()))
    assert set(required) <= set(rows)
    for role, lens in rows.items():
        assert lens["route"] == "native"
        assert lens["model"] == MODELS[role]


def test_codex_fallback_runs_bob_as_claude_at_the_same_model():
    present = by_role(plan(available=frozenset({"codex"})))["bob"]
    assert present == {"role": "bob", "route": "codex", "provider": "openai",
                       "model": "gpt-5.5", "fallback_used": False}
    absent = by_role(plan(available=frozenset({"gemini", "consensus-workflow"})))["bob"]
    assert absent == {"role": "bob", "route": "native", "provider": "anthropic",
                      "model": "gpt-5.5", "fallback_used": True}


def test_consensus_workflow_fallback_runs_alice_natively():
    present = by_role(plan(available=frozenset({"consensus-workflow"})))["alice"]
    assert present == {"role": "alice", "route": "consensus-workflow", "provider": "anthropic",
                       "model": "opus", "fallback_used": False}
    absent = by_role(plan(available=frozenset({"codex"}), native="google"))["alice"]
    assert absent == {"role": "alice", "route": "native", "provider": "google",
                      "model": "opus", "fallback_used": True}


def test_gemini_cli_predicate_skips_carl_but_a_missing_gemini_route_keeps_carl_native():
    assert "carl" not in by_role(plan(gemini_cli=False))
    assert "carl" not in by_role(plan(gemini_cli=False, available=frozenset()))
    routed = by_role(plan(gemini_cli=True, available=frozenset({"gemini"})))["carl"]
    assert routed == {"role": "carl", "route": "gemini", "provider": "google",
                      "model": "gemini-3-pro", "fallback_used": False}
    fallback = by_role(plan(gemini_cli=True, available=frozenset({"codex"})))["carl"]
    assert fallback == {"role": "carl", "route": "native", "provider": "anthropic",
                        "model": "gemini-3-pro", "fallback_used": True}


@pytest.mark.parametrize("native", ["anthropic", "openai", "google"])
def test_native_fallback_takes_the_host_native_provider(native):
    rows = by_role(plan(native=native, available=frozenset()))
    for role in ("alice", "bob", "carl"):
        assert (rows[role]["route"], rows[role]["provider"], rows[role]["fallback_used"]) == (
            "native", native, True)


@pytest.mark.parametrize(("native", "available"), list(itertools.product(
    ("anthropic", "openai", "google"), (ALL_AVAILABLE, frozenset()))))
def test_roles_without_a_preferred_integration_run_native_without_fallback(native, available):
    rows = by_role(plan(implementor="openai", native=native, available=available))
    for role in ("blake", "eve"):
        assert rows[role] == {"role": role, "route": "native", "provider": native,
                              "model": MODELS[role], "fallback_used": False}


def test_available_matches_whole_integration_ids_only():
    near_misses = frozenset({"Codex", "codex-cli", "consensus", "consensus-workflow2", "gemini-cli"})
    rows = by_role(plan(available=near_misses))
    for role in ("alice", "bob", "carl"):
        assert (rows[role]["route"], rows[role]["fallback_used"]) == ("native", True)
    routed = by_role(plan(available=near_misses | {"codex"}))
    assert routed["bob"]["route"] == "codex"
    assert routed["alice"]["route"] == "native"
