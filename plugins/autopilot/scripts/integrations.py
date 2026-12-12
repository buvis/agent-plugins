"""Optional integrations, runner result handling and reviewer lens planning
(design §4 and §5). Python 3.10 stdlib only."""

from __future__ import annotations

import re

from roles import ProfileFacts, roster

# integration id -> its source fallback rule.
OPTIONAL_INTEGRATIONS: dict[str, str] = {
    "codex": "Run bob as the Claude fallback reviewer at the same model.",
    "gemini": "Skip the carl lane by its predicate; it is never a mandatory lens.",
    "sonnet-runner": "Run the native agent at the same model.",
    "qwen": "Run the task on Claude at the task tier.",
    "engram": "Write a gap note in the capsule section.",
    "catchup": "Record each skipped step as a gap line.",
    "consensus-workflow": "Run alice as a native lens.",
    "notification": "No-op.",
}

# role -> preferred integration; a role not listed always runs native.
ROLE_INTEGRATION: dict[str, str] = {"alice": "consensus-workflow", "bob": "codex", "carl": "gemini"}
_INTEGRATION_PROVIDER = {"codex": "openai", "gemini": "google", "consensus-workflow": "anthropic"}
_PROVIDERS = ("anthropic", "openai", "google")

RUNNER_OK = "ok"
RUNNER_ROUTE_UNAVAILABLE = "route_unavailable"
RUNNER_REFUSAL_SHAPE = "refusal_shape"
RUNNER_FAILED = "failed"

AUTH_FAILURE_MARKERS: tuple[str, ...] = (
    "Failed to authenticate",
    "OAuth session expired",
)
SANDBOX_FAILURE_MARKER = "sandbox_apply: Operation not permitted"

_VERDICT = re.compile(r"R\d+: (pass|fail)")


def classify_runner_result(exit_code: int, output: str) -> str:
    """Map a runner exit code and output to one RUNNER_* result."""
    if exit_code in (3, 4):
        return RUNNER_ROUTE_UNAVAILABLE
    if exit_code == 124:
        return RUNNER_FAILED
    if exit_code != 0:
        if any(marker in output for marker in AUTH_FAILURE_MARKERS):
            return RUNNER_ROUTE_UNAVAILABLE
        return RUNNER_FAILED
    lines = output.splitlines()
    verdicts = [m.group(1) for m in (_VERDICT.fullmatch(line.strip()) for line in lines) if m]
    if (verdicts and all(v == "fail" for v in verdicts)
            and any("cannot verify" in line.lower() for line in lines)):
        return RUNNER_REFUSAL_SHAPE
    return RUNNER_OK


def next_action(result: str, retries_left: int) -> dict:
    """Return {"action": ..., "spends_retry": bool} for one runner result."""
    if result == RUNNER_ROUTE_UNAVAILABLE:
        return {"action": "native_same_model", "spends_retry": False}
    if result == RUNNER_OK:
        return {"action": "accept", "spends_retry": False}
    if result not in (RUNNER_REFUSAL_SHAPE, RUNNER_FAILED):
        raise ValueError(f"unknown runner result: {result!r}")
    if retries_left == 0:
        return {"action": "lane_failed", "spends_retry": False}
    if result == RUNNER_REFUSAL_SHAPE:
        return {"action": "retry_inlined", "spends_retry": True}
    return {"action": "retry", "spends_retry": True}


def plan_lenses(policy: dict, lane: str, *, gemini_cli_available: bool,
                doubt_reviewer: str | None, implementor_provider: str,
                native_provider: str, models: dict[str, str],
                available: frozenset[str], profile_id: str = "source-parity") -> dict:
    """One lens per roster job of `lane`: its preferred integration when
    available, else native on `native_provider` at the same model."""
    lanes = policy["procedure"]["lanes"]
    if lane not in lanes:
        raise ValueError(f"unknown lane: {lane!r}")
    if profile_id not in policy["execution_profiles"]:
        raise ValueError(f"unknown profile: {profile_id!r}")
    for name, provider in (("implementor_provider", implementor_provider),
                           ("native_provider", native_provider)):
        if provider not in _PROVIDERS:
            raise ValueError(f"unknown {name}: {provider!r}")
    facts = ProfileFacts(gemini_cli_available=gemini_cli_available, doubt_reviewer=doubt_reviewer,
                         implementor_codex_present=implementor_provider == "openai")
    lenses = []
    for job in roster(policy, lanes[lane], facts):
        integration = ROLE_INTEGRATION.get(job)
        routed = integration in available
        lenses.append({"role": job, "route": integration if routed else "native",
                       "provider": _INTEGRATION_PROVIDER[integration] if routed else native_provider,
                       "model": models[job], "fallback_used": integration is not None and not routed})
    guard = policy["execution_profiles"][profile_id]["implementor_diversity_guard"]
    gap = guard is True and all(lens["provider"] == implementor_provider for lens in lenses)
    return {"lenses": lenses, "diversity_gap": gap}


def solo_escalation(policy: dict, signals: set[str]) -> dict:
    """Apply the solo lane escalation rules in their listed order."""
    rules = policy["procedure"]["lanes"]["solo"]["rework_policy"]["escalation_rules"]
    unknown = signals - {rule["signal"] for rule in rules}
    if unknown:
        raise ValueError(f"unknown signals: {sorted(unknown)!r}")
    escalate = [rule["signal"] for rule in rules
                if rule["signal"] in signals and rule["action"] == "escalate_full"]
    if escalate:
        return {"action": "escalate_full", "signals": escalate}
    if "review_invalid" in signals:
        return {"action": "retry_once", "signals": ["review_invalid"]}
    return {"action": "none", "signals": []}
