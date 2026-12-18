"""`review.close` checks and effects, split out of `review.py`.

`check` runs checks 1-4 and decides the outcome; `commit` applies the
outcome's effects to the (already copied) workflow. Both are called only by
`review.close`.
"""

from __future__ import annotations

import copy

from . import bounded, custody, verification
from .review import _check_bytes, _escalate, _observe, _refuse, codex_present, helpers

TASKS_MAX = 256                  # workflow-v1.json tasks maxItems
GROUPING_KEYS_MAX = 64           # non-critical file keys the grouping call accepts
_COMPLETED = ("clean", "findings")
_SEVERITY_EMOJI = {"critical": "\U0001f534", "high": "\U0001f7e0", "medium": "\U0001f7e1",
                   "low": "⚪"}


def _envelope_of(evidence: dict, result_id: str) -> dict:
    """The exit envelope of `result_id`, rebuilt from the evidence record."""
    def own(key: str, order) -> list[dict]:
        return sorted((row for row in evidence[key] if row["result_id"] == result_id), key=order)

    return {"result": next(row for row in evidence["reviewer_results"]
                           if row["result_id"] == result_id),
            "findings": own("findings", lambda row: row["finding_id"]),
            "rubric_verdicts": own("rubric_verdicts",
                                   lambda row: (row["namespace"], row["rule_id"])),
            "artifacts": own("artifacts", lambda row: row["artifact_id"])}


def _check_results(workflow: dict, evidence: dict, owner: dict) -> list[str]:
    """Check 2's controller bindings of every stage row; returns X, the
    exhausted jobs (newest row exited unsuccessful, no attempt planned)."""
    shapes = helpers().evidence_shapes
    work, review = workflow["work"], workflow["review"]
    stage = review["stage"]
    by_job: dict[str, list[dict]] = {}
    for item in evidence["reviewer_results"]:
        by_job.setdefault(item["job_ref"], []).append(item)
    if set(by_job) != set(stage["jobs"]) or any(
            sorted((item["attempt"], item["result_id"]) for item in by_job[job])
            != list(enumerate(ids, 1)) for job, ids in stage["jobs"].items()):
        raise _refuse("attempt_history_mismatch")
    facts = {row["spec"]["job_id"]: row["exit_fact"] for row in workflow["jobs"]}
    for item in evidence["reviewer_results"]:
        fact = facts.get(item["result_id"])
        if fact is None:
            raise _refuse("reviewer_not_finished")
        if fact["outcome"] in _COMPLETED:
            if shapes.digest(_envelope_of(evidence, item["result_id"])) != fact["envelope_sha256"]:
                raise _refuse("result_not_bound")
        elif (item["finding_ids"] or item["native_session_ref"] != fact["native_session_id"]
              or any(item[key] != fact[key] for key in ("outcome", "provider", "adapter",
                                                         "reason"))):
            raise _refuse("unsuccessful_result_mismatch")
    forbidden = (set(stage["context"]["session_identities"]["builder_session_refs"])
                 | {row["exit_fact"].get("native_session_id") for row in workflow["jobs"]
                    if not row["spec"]["job_id"].startswith("review-")
                    and row["exit_fact"] is not None}
                 | {owner.get("native_session_id"), work.get("build_coordinator")}
                 | set(work.get("build_sessions", []))
                 | set(review.get("reviewer_sessions", []))) - {None}
    if any(item["native_session_ref"] in forbidden for item in evidence["reviewer_results"]):
        raise _refuse("session_forbidden")
    bound = stage.get("coordinator")
    if bound is not None and bound != {key: owner.get(key) for key in bound}:
        raise _refuse("coordinator_changed")
    return [job for job, ids in stage["jobs"].items() if facts[ids[-1]]["outcome"] not in _COMPLETED]


def _docs_only(repo_root: str, start: str, head: str, deadline: float) -> bool:
    """Every path of start..head is under a store root or is a toplevel
    `docs/` page ending in `.md` or `.rst`."""
    toplevel, roots = verification._scope(repo_root, deadline)
    names = bounded.git(toplevel, "diff", "--no-ext-diff", "--no-textconv", "--no-relative",
                        "--name-only", "--no-renames", "-z", start, head,
                        deadline=deadline).decode("utf-8", "surrogateescape")
    return all(any(verification._within(tuple(path.split("/")), root) for root in roots)
               or (path.startswith("docs/") and path.endswith((".md", ".rst")))
               for path in names.split("\0") if path)


def _check_verification(workflow: dict, evidence: dict, rules: dict, repo_root: str,
                        head: str, deadline: float) -> tuple[bool, int | None]:
    """Check 3: G is bound to the current verification row, or legitimately
    not applicable. Returns (G failed, the row's revision or None)."""
    g, rows = evidence["verification"], workflow.get("verification") or []
    try:
        if g["status"] == "ran":
            row = rows[-1] if rows else None
            log = next((item for item in evidence["artifacts"]
                        if item["artifact_id"] == g["output_artifact_id"]), None)
            if (row is None or log is None
                    or any(g[key] != row[key] for key in ("argv", "exit_code", "code_identity",
                                                          "outcome"))
                    or (log["kind"], log["sha256"]) != ("verification-log", row["output_sha256"])
                    or not verification.same_code(repo_root, row["code_identity"],
                                                  deadline=deadline)):
                raise _refuse("verification_not_bound")
            return g["outcome"] != "passed", row["revision"]
        if (g["reason"] not in rules["verification_not_applicable_reasons"] or rows
                or not _docs_only(repo_root, workflow["work"]["start_commit"], head, deadline)):
            raise _refuse("verification_not_bound")
    except verification.ShapeRefused as error:
        raise _refuse(error.rule) from error
    except (bounded.GitError, bounded.BudgetError) as error:
        raise _refuse(None) from error
    return False, None


def _check_helper(policy: dict, stage: dict, evidence: dict, exhausted: list[str]) -> None:
    """Check 2's helper: no defect, except those an exhausted job explains."""
    defects = set(helpers().review_evidence.check_evidence(policy, stage["context"], evidence)
                  .get("defects", []))
    if exhausted:
        defects.discard("required_job_failed")
        if not any(item["outcome"] in _COMPLETED for item in evidence["reviewer_results"]):
            defects.discard("missing_required_artifact")
    if defects:
        raise _refuse(sorted(defects)[0])


def _dispositions(work: dict, stage: dict, evidence: dict,
                  payload: dict) -> tuple[list[dict], list[dict]]:
    """Check 4: (deferred findings, U the unresolved findings)."""
    findings = {row["finding_id"]: row for row in evidence["findings"]}
    dismissed = payload["dismissed"]
    chosen = [*payload["deferred_finding_ids"], *(item.get("finding_id") for item in dismissed)]
    named = set(work["code_lane"]["named_paths"])
    solo_initial = (stage["lane"], stage["review_pass"]) == ("solo", "initial")
    if (len(set(chosen)) != len(chosen)
            or any(not isinstance(item.get("reason"), str) or not item["reason"]
                   for item in dismissed)
            or any(ref not in findings or findings[ref]["severity"] not in ("medium", "low")
                   or (solo_initial and findings[ref]["severity"] == "medium"
                       and findings[ref]["file"] in named) for ref in chosen)):
        raise _refuse("disposition_invalid")
    return ([findings[ref] for ref in payload["deferred_finding_ids"]],
            [row for row in evidence["findings"] if row["finding_id"] not in set(chosen)])


def _initial_complete(review: dict, lane_name: str) -> bool:
    """The initial close of this generation and lane had X empty."""
    first = next((row for row in review.get("closes", [])
                  if (row["generation"], row["lane"], row["cycle"])
                  == (review.get("generation", 0), lane_name, 1)), None)
    if first is None:
        return False
    newest: dict[str, dict] = {}
    for item in first["results"]:
        if item["attempt"] > newest.get(item["job_ref"], {"attempt": 0})["attempt"]:
            newest[item["job_ref"]] = item
    return all(item["outcome"] not in ("failed", "unavailable") for item in newest.values())


def _outcome(workflow: dict, stage: dict, unresolved: list[dict], exhausted: list[str],
             loop: bool) -> tuple[str, str | None]:
    """(outcome, escalation signal) from R and X, first matching row wins."""
    work, review, lane_name = workflow["work"], workflow["review"], stage["lane"]
    severe = [row for row in unresolved if row["severity"] in ("critical", "high")]
    critical = any(row["severity"] == "critical" for row in unresolved)
    initial = stage["review_pass"] == "initial"
    if lane_name == "solo":
        named = set(work["code_lane"]["named_paths"])
        if exhausted:
            return "escalated", "review_failed"
        if initial and critical:
            return "escalated", "critical_finding"
        if any(not initial or row["file"] not in named for row in severe):
            return "escalated", "high_unresolved"
    if not exhausted and not unresolved:
        outcome = "converged"
    elif exhausted and not critical:
        return "reviewer_unavailable", None
    elif lane_name == "full":
        if stage["cycle"] < review["cap"]:
            return "rework", None
        return ("cap_pause" if not loop else "cap_critical" if critical else "cap_unjudged"), None
    elif initial:
        return "rework", None
    else:
        outcome = "park_required" if lane_name == "fast-track" and severe else "converged"
    if outcome == "converged" and lane_name != "full" and not initial \
            and not _initial_complete(review, lane_name):
        return ("park_required", None) if lane_name == "fast-track" else ("escalated",
                                                                          "review_failed")
    return outcome, None


def _controller_groups(workflow: dict, unresolved: list[dict], extra: int) -> list | None:
    """The finding-id sets of the controller's rework groups over U, or None
    when grouping or task capacity overflows (`rework_overflow`)."""
    grouping = helpers().rework_groups
    keys = {grouping.file_key(row["file"] or "N/A") for row in unresolved
            if row["severity"] != "critical"}
    if len(keys) > GROUPING_KEYS_MAX:
        return None
    groups = grouping.group([{"finding_id": row["finding_id"], "file": row["file"] or "N/A",
                              "severity": _SEVERITY_EMOJI[row["severity"]]}
                             for row in unresolved])
    if len(workflow["tasks"]) + len(groups) + extra > TASKS_MAX:
        return None
    return [frozenset(item["finding_id"] for item in group["findings"]) for group in groups]


def _check_rework_payload(workflow: dict, evidence: dict, payload: dict, groups: list | None,
                          synthetic: dict[str, str]) -> dict[str, str]:
    """The payload's rework fields: empty unless `groups` (outcome `rework`),
    then the controller's groups plus one task per synthetic item. Returns
    finding_id -> task id."""
    ids, tasks = payload["rework_group_ids"], payload["rework_tasks"]
    if groups is None:
        if ids or tasks:
            raise _refuse("grouping_mismatch")
        return {}
    named = {group["group_id"]: group for group in evidence["groups"]}
    task_ids = [item["id"] for item in tasks]
    existing = {item["id"] for item in workflow["tasks"]}
    if (len(set(ids)) != len(ids) or len(ids) != len(groups)
            or any(ref not in named for ref in ids)
            or {frozenset(named[ref]["finding_ids"]) for ref in ids} != set(groups)
            or sorted(item["group_id"] for item in tasks) != sorted([*ids, *synthetic.values()])
            or len(set(task_ids)) != len(task_ids)
            or any(ref in existing or ref.startswith("review-") for ref in task_ids)):
        raise _refuse("grouping_mismatch")
    by_group = {item["group_id"]: item["id"] for item in tasks}
    task_of = {finding: by_group[ref] for ref in ids for finding in named[ref]["finding_ids"]}
    return {**task_of, **{finding: by_group[ref] for finding, ref in synthetic.items()}}


def _retain(workflow: dict, stage: dict, kept: list[tuple[str, str | None, dict]],
            exhausted: list[str], revision: int) -> list[str]:
    """Drop the superseded rework rows of this entry (X empty only), append
    one row per kept (outcome, task id, finding); return the new ids."""
    work, review = workflow["work"], workflow["review"]
    prd = work["prd"]
    batch = workflow["batch"] or {"completed_prds": [], "parks_consecutive": 0}
    rows = batch.get("review_deferrals", [])
    if not exhausted:
        superseded = {row["revision"] for row in review.get("closes", [])
                      if row["outcome"] == "rework" and row["lane"] == stage["lane"]
                      and row["generation"] == review.get("generation", 0)}
        rows = [row for row in rows if not (
            row["prd"] == prd and row["close_revision"] in superseded
            and row["disposition"].get("outcome") == "rework")]
    added = [{"deferral_id": f"{prd.removesuffix('.md')}-r{revision}-d{index}", "prd": prd,
              "close_seq": stage["seq"], "close_revision": revision,
              "disposition": {"outcome": outcome, "task_id": task_id},
              "finding": copy.deepcopy(finding)}
             for index, (outcome, task_id, finding) in enumerate(kept)]
    if added or workflow["batch"] is not None:
        workflow["batch"] = {**batch, "review_deferrals": rows + added}
    return [row["deferral_id"] for row in added]


def _branch(repo_root: str, deadline: float) -> str | None:
    """`git symbolic-ref --short -q HEAD`, or None on a detached HEAD."""
    try:
        code, out, _err = verification._run_git(repo_root, "symbolic-ref", "--short", "-q",
                                                "HEAD", deadline=deadline)
    except (bounded.GitError, bounded.BudgetError) as error:
        raise _refuse(None) from error
    return out.decode("utf-8", "surrogateescape").strip() if code == 0 else None


def check(policy: dict, workflow: dict, payload: dict, repo_root: str, owner: dict,
          deadline: float) -> dict:
    """Checks 1-4 and the outcome; returns what the effects need."""
    work, review = workflow["work"], workflow["review"]
    stage, evidence = review.get("stage"), payload["evidence"]
    if (stage is None or stage["closed"]
            or (stage["cycle"], stage["lane"]) != (review.get("cycle", 1), work["lane"])):
        raise _refuse(None)
    head, tree = _observe(repo_root, deadline)
    if (head != stage["context"]["source_bindings"]["head_sha"]
            or not helpers().evidence_shapes.evidence_valid(evidence)):
        raise _refuse(None)
    rules = policy["procedure"]["lanes"][stage["lane"]]
    exhausted = _check_results(workflow, evidence, owner)
    _check_bytes(evidence["artifacts"], repo_root, deadline, "artifact_bytes_mismatch")
    failed, verification_revision = _check_verification(workflow, evidence, rules, repo_root,
                                                        head, deadline)
    _check_helper(policy, stage, evidence, exhausted)
    deferred, unresolved = _dispositions(work, stage, evidence, payload)
    synthetic = {}
    if failed:
        synthetic["verification"] = ("verification", "high", "verification_failed")
    if (any(rule["signal"] == "doubt_constraint_unmet"
            for rule in rules["rework_policy"]["escalation_rules"])
            and codex_present(workflow) and "eve" in exhausted):
        synthetic["doubt-unmet"] = ("doubt", "critical", "doubt_constraint_unmet")
    items = [{"finding_id": finding, "result_id": None, "severity": severity, "title": title,
              "file": None, "task_ref": None, "evidence": title}
             for finding, (_group, severity, title) in synthetic.items()]
    outcome, signal = _outcome(workflow, stage, unresolved + items, exhausted,
                               owner.get("mode") == "supervised")
    if outcome == "converged" and custody.pending(workflow, work["prd"]):
        raise _refuse("custody_pending")
    if outcome == "converged" and any(row["exit_fact"] is None for row in workflow["jobs"]):
        raise _refuse("builders_unsettled")
    groups = _controller_groups(workflow, unresolved, len(synthetic)) \
        if outcome == "rework" else None
    if outcome == "rework" and groups is None:
        outcome = "rework_overflow"
    task_of = _check_rework_payload(workflow, evidence, payload, groups,
                                    {finding: row[0] for finding, row in synthetic.items()})
    return {"stage": stage, "head": head, "tree": tree, "exhausted": exhausted,
            "verification_revision": verification_revision, "outcome": outcome,
            "signal": signal, "deferred": deferred, "unresolved": unresolved + items,
            "task_of": task_of}


def commit(result: dict, payload: dict, checked: dict, repo_root: str, revision: int,
           deadline: float) -> tuple[dict, dict]:
    """Apply the close effects of `checked` to `result`; return (new workflow, result)."""
    work, review, stage = result["work"], result["review"], checked["stage"]
    outcome, evidence = checked["outcome"], payload["evidence"]
    kept = [("deferred", None, row) for row in checked["deferred"]] + [
        (outcome, checked["task_of"].get(row["finding_id"]), row) for row in checked["unresolved"]]
    refs = _retain(result, stage, kept, checked["exhausted"], revision)
    custody_op_id, task_ids = None, []
    if outcome == "cap_critical":
        result = custody.open_entry(
            result, work["prd"], site="cap_critical",
            commit_range=f"{work['start_commit']}..{checked['head']}",
            branch=_branch(repo_root, deadline), cycle=stage["cycle"], close_seq=stage["seq"],
            close_revision=revision)
        custody_op_id = result["custody"][-1]["op_id"]
    stage["closed"] = True
    sessions = review.get("reviewer_sessions", [])
    review["reviewer_sessions"] = sessions + [
        item["native_session_ref"] for item in evidence["reviewer_results"]
        if item["native_session_ref"] is not None and item["native_session_ref"] not in sessions]
    review["closes"] = [*review.get("closes", []), {
        "seq": stage["seq"], "revision": revision, "generation": review.get("generation", 0),
        "cycle": stage["cycle"], "lane": stage["lane"], "outcome": outcome,
        "proof": "claimant-reported",
        "evidence_sha256": helpers().evidence_shapes.digest(evidence),
        "context_sha256": stage["context_sha256"], "prd_sha256": work["prd_sha256"],
        "head_sha": checked["head"], "tree_sha": checked["tree"],
        "verification_revision": checked["verification_revision"],
        "results": [{key: item[key] for key in ("job_ref", "attempt", "outcome",
                                                "native_session_ref")}
                    for item in evidence["reviewer_results"]],
        "custody_op_id": custody_op_id}]
    if outcome == "rework":
        task_ids = [item["id"] for item in payload["rework_tasks"]]
        result["tasks"] = [*result["tasks"], *({"id": item["id"], "subject": item["subject"],
                                                "status": "pending", "depends_on": [],
                                                "attempts": []}
                                               for item in payload["rework_tasks"])]
        review["rework_task_ids"] = task_ids
    elif outcome == "escalated":
        _escalate(result, checked["signal"])
        result["review"]["stage"] = None
        work["lane_escalated"]["finding_refs"] = refs
    return result, {"cycle": stage["cycle"], "outcome": outcome, "task_ids": task_ids,
                    "custody_op_id": custody_op_id}
