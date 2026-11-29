"""Policy-driven role resolution for an execution profile (design §6).

Resolution is static: a resolvable profile only says every role has a host
that implements its required capabilities. `certified` is always False here;
`certifiable` only says observed evidence covers every role.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from guards import GuardDuty
from hosts import ADAPTER_KINDS, PROVIDER_HOSTS

# predicate_id -> ProfileFacts field the predicate reads.
PREDICATES: dict[str, str] = {
    "gemini_cli_available": "gemini_cli_available",
    "doubt_reviewer_fable": "doubt_reviewer",
    "implementor_codex_present": "implementor_codex_present",
}

HOSTS_CONTRACT_FILE = Path(__file__).resolve().parent.parent / "contracts" / "hosts.json"
COMPATIBILITY_DIR = Path(__file__).resolve().parent.parent / "compatibility"

# capability_kind (what make_row takes) -> the hosts.json role_requirements key.
_ROLE_KIND_TO_CONTRACT_KEY: dict[str, str] = {
    "cross-session": "reviewer-cross-session",
    "in-session": "reviewer-in-session",
    "implementor": "implementor",
}


def load_hosts_contract() -> dict[str, Any]:
    """Return the packaged AP00014 host contract, independent of the working directory."""
    return json.loads(HOSTS_CONTRACT_FILE.read_text(encoding="utf-8"))


def host_duty_coverage(host_id: str) -> dict[str, str] | None:
    """The packaged compatibility bundle's duty_coverage for one host, or
    None when the bundle is missing, unreadable or has no coverage object."""
    bundle = COMPATIBILITY_DIR / f"{host_id}.json"
    try:
        coverage = json.loads(bundle.read_text(encoding="utf-8")).get("duty_coverage")
    except (OSError, ValueError, AttributeError):
        return None
    return coverage if isinstance(coverage, dict) else None


def required_capabilities_from_contract(contract: dict[str, Any]) -> dict[str, frozenset[str]]:
    """hosts.json's `role_requirements`, keyed by the capability_kind
    `make_row` reads, so the JSON stays the single source of truth a role's
    required capabilities cannot drift from unnoticed."""
    role_requirements = contract["role_requirements"]
    return {
        kind: frozenset(role_requirements[key])
        for kind, key in _ROLE_KIND_TO_CONTRACT_KEY.items()
    }


def implementor_duties_from_contract(contract: dict[str, Any]) -> tuple[str, ...]:
    """hosts.json's `implementor_duties`; every name must be a real GuardDuty,
    or a typo or a renamed duty would be enforced as a silent no-op."""
    duties = tuple(contract["implementor_duties"])
    unknown = [duty for duty in duties if duty not in {d.value for d in GuardDuty}]
    if unknown:
        raise ValueError(f"unknown implementor duties in hosts.json: {unknown!r}")
    return duties


_HOSTS_CONTRACT = load_hosts_contract()
REQUIRED_CAPABILITIES: dict[str, frozenset[str]] = required_capabilities_from_contract(_HOSTS_CONTRACT)
IMPLEMENTOR_DUTIES: tuple[str, ...] = implementor_duties_from_contract(_HOSTS_CONTRACT)


@dataclass(frozen=True)
class ProfileFacts:
    gemini_cli_available: bool
    doubt_reviewer: str | None
    implementor_codex_present: bool


@dataclass(frozen=True)
class RoleRow:
    role: str
    role_id: str
    host_id: str | None
    adapter: str | None
    execution: str | None
    required_capabilities: tuple[str, ...]
    status: str
    missing: tuple[str, ...]
    unobserved: tuple[str, ...]
    duties: tuple[str, ...]


@dataclass(frozen=True)
class ResolvedProfile:
    profile_id: str
    lane: str
    claude_free: bool
    status: str
    certifiable: bool
    certified: bool
    roles: tuple[RoleRow, ...]


def roster(policy: dict[str, Any], lane: dict[str, Any], facts: ProfileFacts) -> list[str]:
    """Required jobs in lane order, then each conditional job whose predicate holds, once."""
    predicates = policy["procedure"]["conditional_predicates"]
    jobs = list(lane["required_reviewer_jobs"])
    for row in lane["conditional_reviewer_jobs"]:
        predicate_id = row["predicate_id"]
        if predicate_id not in PREDICATES or predicate_id not in predicates:
            raise ValueError(f"unknown predicate: {predicate_id!r}")
        holds = getattr(facts, PREDICATES[predicate_id]) == predicates[predicate_id]["expected_value"]
        if holds and row["job_id"] not in jobs:
            jobs.append(row["job_id"])
    return jobs


def make_row(role: str, role_id: str, host_id: str | None, adapter: str | None,
             execution: str | None, blockers: list[str], *, capability_kind: str | None,
             claude_free: bool, implemented: Mapping[str, frozenset[str]],
             observed: Mapping[str, frozenset[str]], duties: tuple[str, ...] = ()) -> RoleRow:
    required = REQUIRED_CAPABILITIES[capability_kind] if capability_kind else frozenset()
    if claude_free and host_id == "claude":
        blockers.append("claude_excluded")
    blockers += [f"{host_id}:{cap}" for cap in required if cap not in implemented.get(host_id, frozenset())]
    unobserved = [f"{host_id}:{cap}" for cap in required if cap not in observed.get(host_id, frozenset())]
    return RoleRow(
        role=role, role_id=role_id, host_id=host_id, adapter=adapter, execution=execution,
        required_capabilities=tuple(sorted(required)),
        status="blocked" if blockers else "resolved",
        missing=tuple(sorted(blockers)), unobserved=tuple(sorted(unobserved)),
        duties=duties,
    )


def _reviewer_rows(policy: dict[str, Any], lane: str, facts: ProfileFacts,
                   bindings: dict[str, Any], role_ids: dict[str, str],
                   context: dict[str, Any]) -> list[RoleRow]:
    rows = []
    for job in roster(policy, policy["procedure"]["lanes"][lane], facts):
        binding = bindings.get(job)
        if binding is None:
            rows.append(make_row(job, role_ids[job], None, None, None, [f"no_role_binding:{job}"],
                                 capability_kind=None, **context))
            continue
        adapter = binding["adapters"][0]
        if adapter not in ADAPTER_KINDS:
            rows.append(make_row(job, role_ids[job], None, adapter, None, [f"unknown_adapter:{adapter}"],
                                 capability_kind=None, **context))
            continue
        host_id, execution = ADAPTER_KINDS[adapter]
        rows.append(make_row(job, role_ids[job], host_id, adapter, execution, [],
                             capability_kind=execution, **context))
    return rows


def _implementor_rows(profile: dict[str, Any], context: dict[str, Any]) -> list[RoleRow]:
    rows = []
    for provider in profile["implementor_providers"]:
        host_id = PROVIDER_HOSTS.get(provider)
        blockers = [] if host_id else [f"unknown_provider:{provider}"]
        duties = IMPLEMENTOR_DUTIES if host_id else ()
        if host_id:
            # Each required duty gates resolution: the host's generated
            # bundle must mark it intercepted.
            coverage = host_duty_coverage(host_id)
            if coverage is None:
                blockers.append(f"{host_id}:compatibility_bundle_unreadable")
            else:
                blockers += [f"{host_id}:{duty}" for duty in duties
                             if coverage.get(duty) != "intercepted"]
        rows.append(make_row(f"implementor:{provider}", "implementor", host_id, None,
                             "cross-session", blockers,
                             capability_kind="implementor" if host_id else None,
                             duties=duties, **context))
    return rows


def resolve_profile(policy: dict[str, Any], *, profile_id: str, lane: str, facts: ProfileFacts,
                    implemented: Mapping[str, frozenset[str]],
                    observed: Mapping[str, frozenset[str]] | None) -> ResolvedProfile:
    if profile_id not in policy["execution_profiles"]:
        raise ValueError(f"unknown execution profile: {profile_id!r}")
    if lane not in policy["procedure"]["lanes"]:
        raise ValueError(f"unknown lane: {lane!r}")
    profile = policy["execution_profiles"][profile_id]
    bindings = profile["role_bindings"]
    providers = list(profile["implementor_providers"])
    for binding in bindings.values():
        providers.append(binding["provider"])
        if binding["fallback"] is not None:
            providers.append(binding["fallback"]["provider"])
    claude_free = "anthropic" not in providers
    context = {"claude_free": claude_free, "implemented": implemented, "observed": observed or {}}
    role_ids = {job["job_id"]: job["role_id"] for job in policy["reviewer_jobs"]}

    rows = _reviewer_rows(policy, lane, facts, bindings, role_ids, context)
    rows += _implementor_rows(profile, context)

    blocked = any(row.status == "blocked" for row in rows)
    return ResolvedProfile(
        profile_id=profile_id, lane=lane, claude_free=claude_free,
        status="blocked" if blocked else "resolvable",
        certifiable=not blocked and all(row.unobserved == () for row in rows),
        certified=False, roles=tuple(rows),
    )
