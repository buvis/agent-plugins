"""Review rounds: `review.stage` plans one reviewer row per roster job.

`record_stage` is a pure reducer over the `workflow` sub-document plus git
reads of the repository; every refusal is `rejected_evidence` with the
design's rule name (`refused: <rule>` on stderr).
"""

from __future__ import annotations

import copy
import functools
import hashlib
import importlib
import shutil
import sys
import types
from pathlib import Path

from . import actors, bounded, files, lane, verification

ENVELOPE_FINDINGS = 64           # findings in one envelope
ROSTER_MAX = 6                   # roster jobs in one stage (policy: 5)
DEFERRALS_MAX = 1024             # rows in batch.review_deferrals
JOBS_MAX = 256                   # workflow-v1.json jobs maxItems
SESSIONS_MAX = 512               # review.reviewer_sessions
CLOSES_MAX = 16                  # review.closes
STATE_HEADROOM = 4 * 1024 * 1024
TERMINAL_OUTCOMES = ("cap_pause", "cap_unjudged", "cap_critical", "park_required",
                     "reviewer_unavailable", "rework_overflow")
_HELPER_NAMES = ("review_evidence", "evidence_shapes", "rework_groups")


class HelperError(RuntimeError):
    """A review helper module could not be loaded, or its policy is invalid."""


@functools.cache
def helpers() -> types.SimpleNamespace:
    """The packaged review helpers, imported once from `scripts/`."""
    scripts = Path(__file__).resolve().parents[2] / "scripts"
    for name in _HELPER_NAMES:
        loaded = sys.modules.get(name)
        origin = getattr(loaded, "__file__", None)
        if loaded is not None and (origin is None
                                   or Path(origin).resolve() != scripts / f"{name}.py"):
            raise HelperError(f"{name} is already loaded from another file")
    sys.path.insert(0, str(scripts))
    try:
        return types.SimpleNamespace(
            **{name: importlib.import_module(name) for name in _HELPER_NAMES})
    except Exception as error:
        raise HelperError(f"cannot import the review helpers: {error}") from error


def load_policy() -> dict:
    found = helpers()
    try:
        policy = found.review_evidence.load_policy()
    except (OSError, ValueError) as error:
        raise HelperError(f"cannot read the review policy: {error}") from error
    if not found.evidence_shapes.root_valid(policy, policy):
        raise HelperError("the review policy is invalid")
    return policy


def review_job_id(seq: int, job_ref: str, attempt: int) -> str:
    return f"review-s{seq}-{job_ref}-a{attempt}"


def codex_present(workflow: dict) -> bool:
    """work.codex_implemented, or any task attempt with implementor "codex"
    (casefold), or a completed task with no attempts (unknown implementor
    fails toward the larger roster)."""
    if workflow["work"].get("codex_implemented"):
        return True
    return any(any(attempt["implementor"].casefold() == "codex" for attempt in task["attempts"])
               or (task["status"] == "completed" and not task["attempts"])
               for task in workflow["tasks"])


def resolve_roster(policy: dict, lane_name: str, review_pass: str,
                   facts: dict) -> tuple[list[dict], list[dict]]:
    """Required jobs, then each conditional job once in policy order; the
    excluded rows name every predicate of a job that did not join."""
    rules = policy["procedure"]["lanes"][lane_name]
    roles = {row["job_id"]: row["role_id"] for row in policy["reviewer_jobs"]}
    required = rules["delta_reviewer_jobs" if review_pass == "delta" else "required_reviewer_jobs"]
    roster = [{"job_id": job, "role_id": roles[job], "required": True, "activation": None}
              for job in required]
    if review_pass == "delta":
        return roster, []
    predicates = policy["procedure"]["conditional_predicates"]
    missed = []
    for row in rules["conditional_reviewer_jobs"]:
        predicate = predicates[row["predicate_id"]]
        observed = {"capability": predicate["capability"],
                    "value": facts[predicate["capability"]]}
        if any(entry["job_id"] == row["job_id"] for entry in roster):
            continue
        if observed["value"] == predicate["expected_value"]:
            roster.append({"job_id": row["job_id"], "role_id": roles[row["job_id"]],
                           "required": False,
                           "activation": {"predicate_id": row["predicate_id"],
                                          "observed": observed}})
        else:
            missed.append({"job_id": row["job_id"], "predicate_id": row["predicate_id"],
                           "observed": observed})
    joined = {entry["job_id"] for entry in roster}
    return roster, [row for row in missed if row["job_id"] not in joined]


def _refuse(rule: str | None) -> Exception:
    from . import protocol

    return protocol.ProtocolError("rejected_evidence", rule=rule)


def _check_entry(workflow: dict, policy: dict, repo_root: str, deadline: float) -> None:
    """Phase, lane and PRD identity preconditions."""
    work = workflow["work"]
    if work is None or work.get("phase") != "review":
        raise _refuse(None)
    if work.get("lane") not in policy["procedure"]["lanes"]:
        raise _refuse("lane_unbound")
    if "prd_sha256" not in work:
        raise _refuse("legacy_work")
    if not lane.valid(work, work["lane"]):
        raise _refuse("lane_invalid")
    try:
        raw = bounded.read_bounded(repo_root, (files.PRD_ROOT / "wip" / work["prd"]).as_posix(),
                                   bounded.PRD_LIMIT, deadline=deadline,
                                   budget=bounded.ReadBudget())
    except (OSError, ValueError, bounded.BudgetError) as error:
        raise _refuse("prd_changed") from error
    if hashlib.sha256(raw).hexdigest() != work["prd_sha256"]:
        raise _refuse("prd_changed")
    if not work.get("start_commit"):
        raise _refuse(None)


def _observe(repo_root: str, deadline: float) -> tuple[str, str]:
    """(HEAD, its tree), resolved once; the tree must be clean at that HEAD."""
    try:
        head = bounded.git(repo_root, "rev-parse", "--verify", "HEAD^{commit}",
                           deadline=deadline).decode().strip()
        observed = verification.observe_tree(repo_root, deadline=deadline)
    except verification.ShapeRefused as error:
        raise _refuse(error.rule) from error
    except (bounded.GitError, bounded.BudgetError) as error:
        raise _refuse(None) from error
    if observed["head"] != head or not observed["clean"]:
        raise _refuse("dirty_tree")
    return head, observed["tree"]


def _check_round(workflow: dict) -> None:
    """Custody, close-count, round and rework preconditions."""
    work, review = workflow["work"], workflow["review"]
    if any(row["prd"] == work["prd"] and row["discharge"] is None
           for row in workflow.get("custody", [])):
        raise _refuse("custody_pending")
    closes = review.get("closes", [])
    if len(closes) >= CLOSES_MAX:
        raise _refuse("closes_full")
    generation, cycle = review.get("generation", 0), review.get("cycle", 1)
    current = [row for row in closes if row["generation"] == generation]
    if any((row["lane"], row["cycle"]) == (work["lane"], cycle) for row in current):
        raise _refuse("cycle_closed")
    if any(row["outcome"] in TERMINAL_OUTCOMES for row in current):
        raise _refuse(None)
    if cycle > 1:
        rework = set(review.get("rework_task_ids", []))
        if (not closes or (closes[-1]["outcome"], closes[-1]["cycle"]) != ("rework", cycle - 1)
                or any(task["id"] in rework and task["status"] != "completed"
                       for task in workflow["tasks"])):
            raise _refuse(None)


def _solo_signal(workflow: dict, repo_root: str, head: str, deadline: float) -> str | None:
    """The escalation signal of a solo-classified PRD not yet on the full lane."""
    work = workflow["work"]
    if work["code_lane"]["lane"] != "solo" or work["lane"] == "full":
        return None
    signal = lane.diff_signal(repo_root, work["start_commit"], deadline=deadline, head=head)
    rows = workflow.get("verification") or []
    if signal is None and rows and rows[-1]["outcome"] == "failed":
        signal = "suite_red"
    return signal


def _escalate(workflow: dict, signal: str) -> None:
    effect = lane.escalate(workflow, signal)
    workflow["work"].update(effect["work"])
    review = {**workflow["review"], **effect["review"]}
    review.pop("stage")
    sessions = review.get("reviewer_sessions", [])
    review["reviewer_sessions"] = sessions + [
        session for session in dict.fromkeys(effect["reviewer_sessions_appended"])
        if session not in sessions]
    workflow["review"] = review
    workflow["jobs"] = [row for row in workflow["jobs"]
                        if row["spec"]["job_id"] not in effect["jobs_removed"]]


def _coordinator_refusal(policy: dict, workflow: dict, owner: dict | None) -> str | None:
    work = workflow["work"]
    if work.get("build_sessions_overflow") or owner is None or not owner.get("native_session_id"):
        return "coordinator_unknown"
    if not policy["procedure"]["lanes"][work["lane"]]["fresh_coordinator_review"]:
        return None
    session = owner["native_session_id"]
    if (session == work.get("build_coordinator") or session in work.get("build_sessions", [])
            or session in workflow["review"].get("coordinator_sessions", [])):
        return "coordinator_not_fresh"
    return None


def _drop_open_stage(workflow: dict) -> None:
    """Replace an open stage only while none of its rows is claimed."""
    stage = workflow["review"].get("stage")
    if stage is None or stage["closed"]:
        return
    ids = {job_id for job_ids in stage["jobs"].values() for job_id in job_ids}
    if any(row["claimed_by"] is not None for row in workflow["jobs"]
           if row["spec"]["job_id"] in ids):
        raise _refuse(None)
    workflow["jobs"] = [row for row in workflow["jobs"] if row["spec"]["job_id"] not in ids]


def _check_reservations(policy: dict, workflow: dict, profile: str, roster: list[str]) -> None:
    """Roster size, and room for every legal retry, finding and session."""
    if len(roster) > ROSTER_MAX:
        raise _refuse("roster_too_large")
    rules = policy["procedure"]["lanes"][workflow["work"]["lane"]]
    retries = rules["rework_policy"]["reviewer_retry_limit"] + 1
    bindings = policy["execution_profiles"][profile]["role_bindings"]
    attempts = 0
    for job in roster:
        fallback = bindings[job]["fallback"]
        adapters = set(bindings[job]["adapters"]) | set(fallback["adapters"] if fallback else [])
        attempts += retries * len(adapters)
    if len(workflow["jobs"]) + attempts > JOBS_MAX:
        raise _refuse("jobs_full")
    deferrals = len((workflow["batch"] or {}).get("review_deferrals", []))
    if deferrals + ENVELOPE_FINDINGS * len(roster) + 2 > DEFERRALS_MAX:
        raise _refuse("deferrals_full")
    if len(workflow["review"].get("reviewer_sessions", [])) + attempts > SESSIONS_MAX:
        raise _refuse("sessions_full")


def _review_base(workflow: dict, review_pass: str) -> tuple[str, str | None]:
    """(base commit B, prior evidence digest) of this round."""
    work, review = workflow["work"], workflow["review"]
    if review_pass == "initial":
        return work["start_commit"], None
    generation = review.get("generation", 0)
    prior = next((row for row in reversed(review.get("closes", []))
                  if row["generation"] == generation and row["lane"] == work["lane"]), None)
    if prior is None:
        raise _refuse(None)
    return prior["head_sha"], prior["evidence_sha256"]


def _check_grants(policy: dict, work: dict, roster: list[str], per_job: dict,
                  span: str, prior: str | None) -> None:
    """Each roster job's grant must equal the computed input set."""
    rules = policy["procedure"]["lanes"][work["lane"]]
    exclusions = {row["job_id"]: set(row["excluded_input_kinds"])
                  for row in rules["input_exclusions"]}
    expected = {}
    for job in roster:
        kinds = exclusions.get(job, set())
        refs = {"prd:" + (files.PRD_ROOT / "wip" / work["prd"]).as_posix()}
        if "diff" not in kinds:
            refs.add(f"diff:{span}")
        if work["lane"] == "fast-track":
            refs |= {f"card:{ref}" for ref in work["code_lane"]["cards"]}
        if prior is not None and "sibling-findings" not in kinds:
            refs.add(f"sibling-findings:{prior}")
        expected[job] = refs
    if any(job not in per_job or not refs <= set(per_job[job]) for job, refs in expected.items()):
        raise _refuse("inputs_insufficient")
    if set(per_job) != set(expected) or any(sorted(per_job[job]) != sorted(refs)
                                            for job, refs in expected.items()):
        raise _refuse("grant_not_allowed")


def _context(policy: dict, workflow: dict, payload: dict, binding: dict) -> dict:
    """The ten-key expected context of this stage."""
    work = workflow["work"]
    sessions = set(payload["builder_session_refs"]) | {
        row["exit_fact"].get("native_session_id") for row in workflow["jobs"]
        if not row["spec"]["job_id"].startswith("review-") and row["exit_fact"] is not None}
    scope = ({"kind": "card", "refs": work["code_lane"]["cards"]} if work["lane"] == "fast-track"
             else {"kind": "prd", "refs": [work["prd"][:5]]})
    return {"lane": work["lane"], "review_pass": binding["review_pass"],
            "execution_profile": payload["execution_profile"],
            "consensus_engine": work["consensus_engine"],
            "policy_digest": policy["policy_digest"],
            "source_bindings": {"prd_sha256": work["prd_sha256"], "base_sha": binding["base"],
                                "head_sha": binding["head"], "tree_sha": binding["tree"],
                                "scope": scope,
                                "allowed_input_manifest_sha256":
                                    payload["allowed_inputs"]["manifest_sha256"],
                                "prior_evidence_sha256": binding["prior"]},
            "resolved_roster": binding["roster"], "excluded_jobs": binding["excluded"],
            "allowed_inputs": payload["allowed_inputs"],
            "session_identities": {"builder_session_refs": sorted(sessions - {None}),
                                   "independent_contexts_required":
                                       lane.independent_contexts(policy, work["lane"])}}


def _commit_stage(policy: dict, workflow: dict, context: dict, owner: dict) -> dict:
    """Plan one reviewer row per roster job and open the stage; return it."""
    shapes = helpers().evidence_shapes
    work, review = workflow["work"], workflow["review"]
    work["stage_seq"] = work.get("stage_seq", 0) + 1
    seq, context_sha256 = work["stage_seq"], shapes.digest(context)
    per_job = context["allowed_inputs"]["per_job"]
    stage_jobs = {}
    for entry in context["resolved_roster"]:
        job_id = review_job_id(seq, entry["job_id"], 1)
        stage_jobs[entry["job_id"]] = [job_id]
        workflow["jobs"].append({"spec": {
            "job_id": job_id, "role": "reviewer", "depends_on": [],
            "input_digests": [shapes.digest(sorted(per_job[entry["job_id"]]))],
            "isolation": "fresh-session", "tier": "policy", "effort": "high",
            "source_digest": context_sha256, "resource_digest": policy["policy_digest"],
            "permitted_operations": ["job.record_exit"]},
            "claimed_by": None, "claim_epoch": None, "exit_fact": None})
    session = owner["native_session_id"]
    review["coordinator_sessions"] = sorted({*review.get("coordinator_sessions", []), session})
    review["stage"] = {"seq": seq, "cycle": review.get("cycle", 1), "lane": work["lane"],
                       "review_pass": context["review_pass"], "context": context,
                       "context_sha256": context_sha256, "jobs": stage_jobs, "closed": False,
                       "coordinator": {"actor_id": owner["actor_id"],
                                       "lease_epoch": owner["lease_epoch"],
                                       "native_session_id": session}}
    return review["stage"]


def record_stage(workflow: dict, payload: dict, repo_root: str, *, owner: dict | None,
                 deadline: float) -> tuple[dict, dict]:
    """`review.stage`: check every precondition, then open one review stage.
    Returns (new workflow, result); the input workflow is never changed."""
    try:
        policy, found = load_policy(), helpers()
    except HelperError as error:
        raise _refuse(None) from error
    result = copy.deepcopy(workflow)
    _check_entry(result, policy, repo_root, deadline)
    head, tree = _observe(repo_root, deadline)
    _check_round(result)
    signal = _solo_signal(result, repo_root, head, deadline)
    if signal is not None:
        _escalate(result, signal)
    rule = _coordinator_refusal(policy, result, owner)
    if rule == "coordinator_not_fresh" and signal is not None:
        return result, {"escalated": True, "staged": False, "refused": rule}
    if rule is not None:
        raise _refuse(rule)
    work, cycle = result["work"], result["review"].get("cycle", 1)
    rules = policy["procedure"]["lanes"][work["lane"]]
    review_pass = "delta" if cycle > 1 and rules["delta_reviewer_jobs"] else "initial"
    if (payload["execution_profile"] not in policy["execution_profiles"]
            or not found.evidence_shapes.allowed_inputs_valid(payload["allowed_inputs"])):
        raise _refuse("context_invalid")
    facts = {"gemini_cli": shutil.which("gemini") is not None,
             "doubt_reviewer": work["doubt_reviewer"],
             "implementor_codex_present": codex_present(result)}
    roster, excluded = resolve_roster(policy, work["lane"], review_pass, facts)
    job_refs = [entry["job_id"] for entry in roster]
    _drop_open_stage(result)
    _check_reservations(policy, result, payload["execution_profile"], job_refs)
    base, prior = _review_base(result, review_pass)
    _check_grants(policy, work, job_refs, payload["allowed_inputs"]["per_job"],
                  f"{base}..{head}", prior)
    context = _context(policy, result, payload, {
        "review_pass": review_pass, "base": base, "head": head, "tree": tree, "prior": prior,
        "roster": roster, "excluded": excluded})
    if (not found.evidence_shapes.context_valid(context)
            or found.review_evidence.context_invalid(policy, context)):
        raise _refuse("context_invalid")
    stage = _commit_stage(policy, result, context, owner)
    if len(actors.canonical(result)) > actors.NORMAL_STATE_LIMIT - STATE_HEADROOM:
        raise _refuse("capacity_low")
    return result, {"cycle": stage["cycle"], "seq": stage["seq"], "lane": stage["lane"],
                    "review_pass": review_pass, "context_sha256": stage["context_sha256"],
                    "required_jobs": [entry["job_id"] for entry in roster if entry["required"]],
                    "escalated": signal is not None, "staged": True}


ENVELOPE_LIMIT = 256 * 1024      # canonical bytes of one envelope
ENVELOPE_ARTIFACTS = 32          # artifact rows in one envelope
ENVELOPE_ARTIFACT_BYTES = 24 * 1024 * 1024  # file bytes behind them
FINDING_LIMIT = 3072             # canonical bytes of one finding row
OUTCOMES = ("clean", "findings", "failed", "unavailable")
_ENVELOPE_KEYS = {"result", "findings", "rubric_verdicts", "artifacts"}


def allowed_attempts(policy: dict, context: dict, job_ref: str,
                     history: list[dict]) -> list[tuple[str, str]]:
    """(provider, adapter) pairs of the profile binding and its fallback for
    which review_evidence.profile_mismatch(policy, context, candidate,
    history) is False and the adapter has fewer than reviewer_retry_limit + 1
    rows in history (AP00012 counts retries per adapter)."""
    mismatch = helpers().review_evidence.profile_mismatch
    rules = policy["procedure"]["lanes"][context["lane"]]
    retries = rules["rework_policy"]["reviewer_retry_limit"]
    binding = policy["execution_profiles"][context["execution_profile"]]["role_bindings"][job_ref]
    pairs = [(binding["provider"], adapter) for adapter in binding["adapters"]]
    if binding["fallback"] is not None:
        pairs += [(binding["fallback"]["provider"], adapter)
                  for adapter in binding["fallback"]["adapters"]]
    return [(provider, adapter) for provider, adapter in pairs
            if not mismatch(policy, context,
                            {"job_ref": job_ref, "provider": provider, "adapter": adapter},
                            history)
            and sum(row["adapter"] == adapter for row in history) < retries + 1]


def _check_session(workflow: dict, job_id: str, session: str | None) -> None:
    """a7-d1-1: a builder session, or one already recorded against any other
    row of this workflow, is refused for every exit."""
    if session is None:
        return
    if session in (workflow["work"] or {}).get("build_sessions", []):
        raise _refuse("session_forbidden")
    used = set(workflow["review"].get("reviewer_sessions", [])) | {
        row["exit_fact"].get("native_session_id") for row in workflow["jobs"]
        if row["exit_fact"] is not None and row["spec"]["job_id"] != job_id}
    if session in used:
        raise _refuse("session_reused")


def _in_canonical_order(envelope: dict) -> bool:
    """The three lists sorted as `envelope_of` sorts them."""
    return (envelope["findings"] == sorted(envelope["findings"],
                                           key=lambda row: row["finding_id"])
            and envelope["rubric_verdicts"] == sorted(
                envelope["rubric_verdicts"], key=lambda row: (row["namespace"], row["rule_id"]))
            and envelope["artifacts"] == sorted(envelope["artifacts"],
                                                key=lambda row: row["artifact_id"]))


def _within_size(envelope: dict) -> bool:
    """Check 2: canonical, row and field byte bounds."""
    def fits(value: str | None, limit: int) -> bool:
        return value is None or len(value.encode("utf-8")) <= limit

    findings, artifacts = envelope["findings"], envelope["artifacts"]
    return (len(actors.canonical(envelope)) <= ENVELOPE_LIMIT
            and len(findings) <= ENVELOPE_FINDINGS and len(artifacts) <= ENVELOPE_ARTIFACTS
            and all(len(actors.canonical(row)) <= FINDING_LIMIT
                    and all(fits(row[key], 512) for key in ("file", "title", "task_ref"))
                    and fits(row["finding_id"], 128) for row in findings)
            and all(fits(row["artifact_id"], 128) for row in artifacts))


def _identity_holds(policy: dict, context: dict, job: tuple[str, str, int], fact: dict,
                    envelope: dict) -> bool:
    """Check 4: the envelope is this attempt's, as the exit fact reports it."""
    job_id, job_ref, attempt = job
    result, prefix = envelope["result"], job_id + "/"
    roles = {row["job_id"]: row["role_id"] for row in policy["reviewer_jobs"]}
    ids = ([row["finding_id"] for row in envelope["findings"]]
           + [row["artifact_id"] for row in envelope["artifacts"]])
    rows = envelope["findings"] + envelope["rubric_verdicts"] + envelope["artifacts"]
    return (result["result_id"] == job_id and result["job_ref"] == job_ref
            and result["attempt"] == attempt and result["role_id"] == roles.get(job_ref)
            and all(result[key] == fact.get(key) for key in ("outcome", "provider", "adapter"))
            and result["native_session_ref"] == fact["native_session_id"]
            and result["source_binding_digest"]
            == helpers().evidence_shapes.digest(context["source_bindings"])
            and all(value.startswith(prefix) for value in ids)
            and all(row["result_id"] == job_id for row in rows)
            and set(result["artifact_ids"]) == {row["artifact_id"] for row in envelope["artifacts"]}
            and set(result["received_input_refs"])
            == set(context["allowed_inputs"]["per_job"][job_ref]))


def _check_bytes(artifacts: list[dict], repo_root: str, deadline: float,
                 rule: str = "invalid_envelope") -> None:
    """Check 5: every artifact file hashes to its digest, within the byte cap;
    a reviewer-output file is never empty. A mismatch is refused as `rule`."""
    budget, total = bounded.ReadBudget(), 0
    for row in artifacts:
        try:
            data = bounded.read_bounded(repo_root, row["path"], ENVELOPE_ARTIFACT_BYTES - total,
                                        deadline=deadline, budget=budget)
        except bounded.BudgetError as error:
            raise _refuse(None) from error
        except (OSError, ValueError) as error:
            raise _refuse(rule) from error
        total += len(data)
        if (hashlib.sha256(data).hexdigest() != row["sha256"]
                or (row["kind"] == "reviewer-output" and not data)):
            raise _refuse(rule)


def _check_envelope(policy: dict, context: dict, job: tuple[str, str, int], fact: dict,
                    envelope: object, repo_root: str, deadline: float) -> None:
    """Completed-exit checks 1-5; any failure is `invalid_envelope`."""
    found = helpers()
    shapes, evidence = found.evidence_shapes, found.review_evidence
    if (not isinstance(envelope, dict) or set(envelope) != _ENVELOPE_KEYS
            or fact["native_session_id"] is None or fact.get("reason") is not None
            or shapes.digest(envelope) != fact.get("envelope_sha256")):
        raise _refuse("invalid_envelope")
    rules = policy["procedure"]["lanes"][context["lane"]]
    wrapped = {"schema_version": 1, "lane": context["lane"], "review_pass": context["review_pass"],
               "policy_binding": {"policy_digest": context["policy_digest"],
                                  "execution_profile": context["execution_profile"]},
               "source_bindings": context["source_bindings"],
               "reviewer_results": [envelope["result"]], "artifacts": envelope["artifacts"],
               "findings": envelope["findings"], "groups": [],
               "rubric_verdicts": envelope["rubric_verdicts"],
               "verification": {"status": "not-applicable", "reason": "exit"}}
    if (not shapes.evidence_valid(wrapped) or not _in_canonical_order(envelope)
            or evidence.duplicate_defects(wrapped) or evidence.attribution_defects(wrapped)
            or evidence.input_session_defects(policy, context, wrapped, rules)
            or evidence.rubric_output_defects(policy, wrapped, rules)
            - {"missing_required_artifact"}
            or not _within_size(envelope)
            or not _identity_holds(policy, context, job, fact, envelope)):
        raise _refuse("invalid_envelope")
    _check_bytes(envelope["artifacts"], repo_root, deadline)


def claim_mismatch(workflow: dict, job_id: str, request: dict) -> bool:
    """True when `job_id` is claimed by someone other than the caller."""
    row = next((item for item in workflow["jobs"] if item["spec"]["job_id"] == job_id), None)
    held = row and row["claimed_by"] is not None and (row["claimed_by"], row["claim_epoch"])
    return bool(held and held != (request["actor_id"], request["lease_epoch"]))


def _plan_retry(result: dict, row: dict, stage: dict, job_id: str, job_ref: str,
                ids: list[str], attempt: int) -> None:
    planned = review_job_id(stage["seq"], job_ref, attempt + 1)
    result["jobs"].append({"spec": {**copy.deepcopy(row["spec"]), "job_id": planned,
                                    "depends_on": [job_id]},
                           "claimed_by": None, "claim_epoch": None, "exit_fact": None})
    stage["jobs"][job_ref] = [*ids, planned]


def after_exit(workflow: dict, job_id: str, payload: dict, policy: dict, repo_root: str, *,
               deadline: float) -> dict:
    """`job.record_exit` for a review row: check the exit fact (and, for a
    completed exit, its envelope), store it, and plan the next attempt after
    an unsuccessful one. Returns the new workflow; the input is never changed."""
    fact = payload["exit_fact"]
    row = next((row for row in workflow["jobs"] if row["spec"]["job_id"] == job_id), None)
    if (row is None or payload["job_id"] != job_id or not job_id.startswith("review-")
            or row["claimed_by"] is None):
        raise _refuse(None)
    if row["exit_fact"] is not None:
        if actors.canonical(row["exit_fact"]) == actors.canonical(fact):
            return copy.deepcopy(workflow)
        raise _refuse(None)
    if fact["outcome"] not in OUTCOMES:
        raise _refuse(None)
    _check_session(workflow, job_id, fact["native_session_id"])
    result = copy.deepcopy(workflow)
    next(item for item in result["jobs"]
         if item["spec"]["job_id"] == job_id)["exit_fact"] = copy.deepcopy(fact)
    review, stage = result["review"], result["review"].get("stage")
    job_ref = next((ref for ref, ids in (stage or {"jobs": {}})["jobs"].items()
                    if job_id in ids), None)
    if job_ref is None:  # orphan row: its stage was dropped or replaced
        if fact["native_session_id"] is not None:
            review["reviewer_sessions"] = [*review.get("reviewer_sessions", []),
                                           fact["native_session_id"]]
        return result
    if stage["closed"]:
        raise _refuse(None)
    ids, context = stage["jobs"][job_ref], stage["context"]
    attempt = ids.index(job_id) + 1
    facts = {item["spec"]["job_id"]: item["exit_fact"] for item in workflow["jobs"]}
    history = [facts[earlier] for earlier in ids[:attempt - 1]]
    pair = fact.get("provider"), fact.get("adapter")
    if pair not in allowed_attempts(policy, context, job_ref, history):
        raise _refuse("adapter_not_allowed")
    if fact["outcome"] in ("clean", "findings"):
        envelope = payload.get("envelope")
        _check_envelope(policy, context, (job_id, job_ref, attempt), fact,
                        envelope, repo_root, deadline)
        if any(row["severity"] == "critical" for row in envelope["findings"]):
            stage["critical_exited"] = True
        return result
    if ("envelope" in payload or fact.get("envelope_sha256") is not None
            or not isinstance(fact.get("reason"), str) or not fact["reason"]):
        raise _refuse(None)
    if allowed_attempts(policy, context, job_ref, [*history, fact]):
        _plan_retry(result, row, stage, job_id, job_ref, ids, attempt)
    return result


def close(workflow: dict, payload: dict, repo_root: str, *, owner: dict, deadline: float,
          revision: int | None = None) -> tuple[dict, dict]:
    """`review.close`: check the staged round's evidence, decide the outcome
    and commit its effects. `revision` is the store revision this close
    commits (default: the stored revision plus one). Returns (new workflow,
    result); the input workflow is never changed."""
    from . import review_close

    try:
        policy = load_policy()
    except HelperError as error:
        raise _refuse(None) from error
    result = copy.deepcopy(workflow)
    _check_entry(result, policy, repo_root, deadline)
    checked = review_close.check(policy, result, payload, repo_root, owner, deadline)
    if revision is None:
        from . import protocol
        revision = protocol.revision_hint(Path(repo_root)) + 1
    return review_close.commit(result, payload, checked, repo_root, revision, deadline)
