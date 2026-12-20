"""`review.close` fixtures: a round staged through the public CLI, reviewer
rows that exit through `review.after_exit`, and the review-evidence-v1
record a coordinator builds from those exits (design lines 1095-1418)."""

from __future__ import annotations

import copy
import hashlib
import time

from controller_review_support import (
    BUILD_FILES, LANES, PRD, ROLES, ReviewStageCLITest, expected_roster, git, refusal_text,
)

import evidence_shapes
import review_evidence
from autopilot_state import jobs, protocol, review

STEM = PRD.removesuffix(".md")
PRD_TEXTS = {
    "full": "---\ndoubt_reviewer: fable\nconsensus_engine: workflow\n---\n# PRD\n\n"
            "- **Location**: `src/app.py`\n\n",
    "fast-track": "---\ndesign: skip\n---\n# PRD\n\n- **Location**: `src/app.py`\n\n",
    "solo": "---\ndesign: skip\n---\n# PRD\n\n- **Location**: `docs/guide.md`\n"
            "- **Location**: `tests/test_app.py`\n\n",
}
DOUBT_UNMET = {"finding_id": "doubt-unmet", "result_id": None, "severity": "critical",
               "title": "doubt_constraint_unmet", "file": None, "task_ref": None,
               "evidence": "doubt_constraint_unmet"}


def finding(job_id: str, local: str, severity: str = "medium", file: str | None = "src/app.py",
            title: str = "Unchecked input") -> dict:
    return {"finding_id": f"{job_id}/{local}", "result_id": job_id, "severity": severity,
            "title": title, "file": file, "task_ref": None,
            "evidence": f"{title} in {file}."}


def close_payload(evidence: dict, *, groups: tuple = (), tasks: tuple = (),
                  deferred: tuple = (), dismissed: tuple = ()) -> dict:
    return {"evidence": evidence, "rework_group_ids": list(groups),
            "rework_tasks": [dict(task) for task in tasks],
            "deferred_finding_ids": list(deferred),
            "dismissed": [{"finding_id": item, "reason": "not a defect"} for item in dismissed]}


def with_groups(evidence: dict, groups: dict[str, list[str]]) -> dict:
    """`evidence` whose `groups` are the named finding-id lists."""
    return {**evidence, "groups": [{"group_id": name, "finding_ids": ids,
                                    "rationale": "same file"}
                                   for name, ids in sorted(groups.items())]}


def task(group_id: str, task_id: str) -> dict:
    return {"group_id": group_id, "id": task_id, "subject": f"Fix {group_id}"}


def last_close(workflow: dict) -> dict:
    return workflow["review"]["closes"][-1]


def deferrals(workflow: dict, revision: int | None = None) -> list[dict]:
    """The deferral rows of this PRD, of the close at `revision` when given."""
    return [row for row in (workflow["batch"] or {}).get("review_deferrals", [])
            if row["prd"] == PRD and (revision is None or row["close_revision"] == revision)]


def retained(workflow: dict, revision: int) -> dict[str, dict]:
    """finding_id -> disposition of the rows the close at `revision` appended."""
    return {row["finding"]["finding_id"]: row["disposition"]
            for row in deferrals(workflow, revision)}


class ReviewCloseCase(ReviewStageCLITest):
    """Fixtures only: a staged round of `lane`, exits recorded in memory."""

    implementor: str | None = None
    stage_in_setup = True

    def setUp(self) -> None:
        self.prd_text = PRD_TEXTS[self.lane]
        super().setUp()
        self.reach_review(implementor=self.implementor)
        if self.lane != "solo":
            self.seed_build_row("passed")
        self.swap_owner("session-review")
        self.policy = review.load_policy()
        self.envelopes: dict[str, dict] = {}
        if self.stage_in_setup:
            self.workflow = self.stage_round()

    # -- staging -------------------------------------------------------------

    def roster(self) -> list[str]:
        if self.lane == "solo":
            return ["alice"]
        return expected_roster(self.lane, fable=self.lane == "full",
                               codex=self.implementor is None)

    def stage_round(self, roster: list[str] | None = None, base: str | None = None,
                    prior: str | None = None) -> dict:
        self.per_job = self.grants(roster or self.roster(), self.lane, base or self.entry,
                                   self.head(), prior)
        self.stage(self.owner, self.payload(self.per_job))
        return self.state()["workflow"]

    def next_cycle(self, workflow: dict, session: str = "session-review-2") -> dict:
        """Store `workflow` (closed `rework`) with its rework tasks done, commit
        the fix, and stage cycle 2 under a fresh coordinator."""
        state, done = self.state(), copy.deepcopy(workflow)
        for row in done["tasks"]:
            if row["id"] in done["review"]["rework_task_ids"]:
                row["status"] = "completed"
        done["review"]["cycle"] = 2
        done["work"]["phase"] = "review"
        state["workflow"] = done
        self.seed(state)
        self.commit("rework", {BUILD_FILES[self.lane]: "VALUE = 2\n"})
        if self.lane != "solo":
            self.seed_build_row("passed")
        self.swap_owner(session)
        close, delta = last_close(done), LANES[self.lane]["delta_reviewer_jobs"]
        if delta:
            return self.stage_round(list(delta), close["head_sha"], close["evidence_sha256"])
        return self.stage_round()

    # -- exits -----------------------------------------------------------------

    def write(self, name: str, data: bytes) -> tuple[str, str]:
        path = self.root / "docs" / "dev" / "tmp" / "review" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path.relative_to(self.root).as_posix(), hashlib.sha256(data).hexdigest()

    def next_row(self, workflow: dict, job: str) -> tuple[str, int, tuple[str, str]]:
        """(job id, attempt, first allowed (provider, adapter)) of J's newest row."""
        stage = workflow["review"]["stage"]
        ids = stage["jobs"][job]
        facts = {row["spec"]["job_id"]: row["exit_fact"] for row in workflow["jobs"]}
        pairs = review.allowed_attempts(self.policy, stage["context"], job,
                                        [facts[earlier] for earlier in ids[:-1]])
        return ids[-1], len(ids), pairs[0]

    def exit(self, workflow: dict, job_id: str, fact: dict, envelope: dict | None) -> dict:
        claimed = {**workflow, "jobs": jobs.claim(workflow["jobs"], job_id, "reviewer-actor", 7)}
        payload = {"job_id": job_id, "exit_fact": fact}
        if envelope is not None:
            payload["envelope"] = envelope
        return review.after_exit(claimed, job_id, payload, self.policy, str(self.root),
                                 deadline=time.monotonic() + 30)

    def complete(self, workflow: dict, job: str, findings: tuple = ()) -> dict:
        """J's newest row exits completed with `findings` (rows of `finding`)."""
        job_id, attempt, (provider, adapter) = self.next_row(workflow, job)
        context = workflow["review"]["stage"]["context"]
        artifact_id = f"{job_id}/output"
        path, sha = self.write(f"{job_id}--output.md", f"{job_id} reviewed.\n".encode())
        rows = sorted((dict(row) for row in findings), key=lambda row: row["finding_id"])
        result = {"result_id": job_id, "job_ref": job, "role_id": ROLES[job],
                  "provider": provider, "adapter": adapter, "attempt": attempt,
                  "native_session_ref": f"reviewer-{job_id}",
                  "source_binding_digest": evidence_shapes.digest(context["source_bindings"]),
                  "received_input_refs": sorted(self.per_job[job]),
                  "artifact_ids": [artifact_id], "outcome": "findings" if rows else "clean",
                  "finding_ids": [row["finding_id"] for row in rows], "reason": None}
        rubrics = review_evidence.required_rubrics(LANES[context["lane"]])[job]
        envelope = {"result": result, "findings": rows,
                    "rubric_verdicts": [{"result_id": job_id, "namespace": namespace,
                                         "rule_id": rule, "verdict": "pass",
                                         "evidence": "checked"}
                                        for namespace, rule in sorted(rubrics)],
                    "artifacts": [{"artifact_id": artifact_id, "kind": "reviewer-output",
                                   "path": path, "sha256": sha, "result_id": job_id}]}
        fact = {"outcome": result["outcome"], "provider": provider, "adapter": adapter,
                "native_session_id": result["native_session_ref"], "reason": None,
                "envelope_sha256": evidence_shapes.digest(envelope)}
        self.envelopes[job_id] = envelope
        return self.exit(workflow, job_id, fact, envelope)

    def fail_job(self, workflow: dict, job: str) -> dict:
        job_id, _attempt, (provider, adapter) = self.next_row(workflow, job)
        fact = {"outcome": "failed", "provider": provider, "adapter": adapter,
                "native_session_id": None, "reason": "crashed", "envelope_sha256": None}
        return self.exit(workflow, job_id, fact, None)

    def exhaust(self, workflow: dict, job: str) -> dict:
        """Fail J until the controller plans no further attempt."""
        while True:
            before = len(workflow["review"]["stage"]["jobs"][job])
            workflow = self.fail_job(workflow, job)
            if len(workflow["review"]["stage"]["jobs"][job]) == before:
                return workflow

    def complete_all(self, workflow: dict, findings: dict[str, tuple] | None = None,
                     skip: tuple[str, ...] = ()) -> dict:
        for job in workflow["review"]["stage"]["jobs"]:
            if job not in skip:
                workflow = self.complete(workflow, job, (findings or {}).get(job, ()))
        return workflow

    def job_id(self, workflow: dict, job: str) -> str:
        return workflow["review"]["stage"]["jobs"][job][-1]

    # -- evidence --------------------------------------------------------------

    def verification(self, workflow: dict, artifacts: list[dict]) -> dict:
        """G: `not-applicable` (docs-only) for solo, else `ran` matching the
        current verification row, its log among `artifacts`."""
        if self.lane == "solo":
            return {"status": "not-applicable", "reason": "docs-only"}
        row = workflow["verification"][-1]
        path, sha = self.write("verification.log", row["outcome"].encode())
        artifacts.append({"artifact_id": "verification-log", "kind": "verification-log",
                          "path": path, "sha256": sha, "result_id": None})
        return {"status": "ran", "argv": row["argv"], "exit_code": row["exit_code"],
                "output_artifact_id": "verification-log",
                "code_identity": row["code_identity"], "outcome": row["outcome"]}

    def unsuccessful_result(self, job: str, job_id: str, attempt: int, fact: dict,
                            context: dict) -> dict:
        return {"result_id": job_id, "job_ref": job, "role_id": ROLES[job],
                "provider": fact["provider"], "adapter": fact["adapter"], "attempt": attempt,
                "native_session_ref": fact["native_session_id"],
                "source_binding_digest": evidence_shapes.digest(context["source_bindings"]),
                "received_input_refs": sorted(self.per_job[job]), "artifact_ids": [],
                "outcome": fact["outcome"], "finding_ids": [], "reason": fact["reason"]}

    def evidence(self, workflow: dict) -> dict:
        """The review-evidence-v1 record of the open stage: every row's result
        (completed rows from their envelopes), the review file, and G."""
        stage = workflow["review"]["stage"]
        context = stage["context"]
        facts = {row["spec"]["job_id"]: row["exit_fact"] for row in workflow["jobs"]}
        path, sha = self.write("review-file.md", b"# Review\n")
        artifacts = [{"artifact_id": "review-file", "kind": "review-file", "path": path,
                      "sha256": sha, "result_id": None}]
        results, findings, verdicts = [], [], []
        for job, ids in stage["jobs"].items():
            for attempt, job_id in enumerate(ids, 1):
                fact = facts[job_id]
                if fact["outcome"] not in ("clean", "findings"):
                    results.append(self.unsuccessful_result(job, job_id, attempt, fact, context))
                    continue
                envelope = self.envelopes[job_id]
                results.append(envelope["result"])
                findings += envelope["findings"]
                verdicts += envelope["rubric_verdicts"]
                artifacts += envelope["artifacts"]
        g = self.verification(workflow, artifacts)
        return {"schema_version": 1, "lane": context["lane"],
                "review_pass": context["review_pass"],
                "policy_binding": {"policy_digest": context["policy_digest"],
                                   "execution_profile": context["execution_profile"]},
                "source_bindings": context["source_bindings"],
                "reviewer_results": sorted(results, key=lambda row: row["result_id"]),
                "artifacts": sorted(artifacts, key=lambda row: row["artifact_id"]),
                "findings": sorted(findings, key=lambda row: row["finding_id"]),
                "groups": [],
                "rubric_verdicts": sorted(verdicts, key=lambda row: (
                    row["result_id"], row["namespace"], row["rule_id"])),
                "verification": g}

    def assert_valid_evidence(self, workflow: dict, evidence: dict) -> None:
        """Fixture guard: a complete roster's record passes the helper, so a
        refusal below comes from the change under test."""
        context = workflow["review"]["stage"]["context"]
        self.assertEqual(review_evidence.check_evidence(self.policy, context, evidence)
                         .get("defects", []), [])

    # -- close -----------------------------------------------------------------

    def close(self, workflow: dict, payload: dict, *, loop: bool = False) -> tuple[dict, dict]:
        """`review.close` as the current owner; `loop` = a supervised owner."""
        owner = {**self.state()["owner"], "mode": "supervised" if loop else "manual"}
        return review.close(workflow, payload, str(self.root), owner=owner,
                            deadline=time.monotonic() + 30)

    def refused(self, workflow: dict, payload: dict, rules: tuple[str, ...] = (), *,
                loop: bool = False) -> None:
        """The close is refused (`rejected_evidence`, one of `rules` when
        named) and its input workflow is unchanged."""
        before = copy.deepcopy(workflow)
        with self.assertRaises(protocol.ProtocolError) as caught:
            self.close(workflow, payload, loop=loop)
        self.assertEqual(caught.exception.code, "rejected_evidence")
        if rules:
            self.assertRegex(refusal_text(caught.exception),
                             r"\b(?:" + "|".join(rules) + r")\b")
        self.assertTrue(workflow == before, "a refused close changed its input workflow")

    def at_cap(self, workflow: dict) -> dict:
        """`workflow` whose rework cap equals its current cycle."""
        capped = copy.deepcopy(workflow)
        capped["review"]["cap"] = capped["review"].get("cycle", 1)
        return capped

    def assert_close_row(self, workflow: dict, before: dict, evidence: dict, outcome: str,
                         result: dict) -> dict:
        """The close row and result bind this stage, head, evidence and outcome."""
        stage, row = before["review"]["stage"], last_close(workflow)
        head = self.head()
        self.assertEqual(len(workflow["review"]["closes"]),
                         len(before["review"].get("closes", [])) + 1)
        expected = {"seq": stage["seq"], "generation": before["review"].get("generation", 0),
                    "cycle": stage["cycle"], "lane": stage["lane"], "outcome": outcome,
                    "proof": "claimant-reported",
                    "evidence_sha256": evidence_shapes.digest(evidence),
                    "context_sha256": stage["context_sha256"],
                    "prd_sha256": before["work"]["prd_sha256"], "head_sha": head,
                    "tree_sha": git(self.root, "rev-parse", f"{head}^{{tree}}"),
                    "custody_op_id": result["custody_op_id"]}
        self.assertEqual({key: row[key] for key in expected}, expected)
        stored = self.state()["revision"]  # the close commits the store's next revision
        self.assertIn(row["revision"], (stored, stored + 1),
                      "the close revision is not the store revision it commits")
        self.assertEqual(set(result), {"cycle", "outcome", "task_ids", "custody_op_id"})
        self.assertEqual((result["cycle"], result["outcome"]), (stage["cycle"], outcome))
        return row

    def assert_severe_kept(self) -> None:
        """Cycle 1: a critical or high finding is neither deferred nor
        dismissed (`disposition_invalid`), a dismissal needs a reason, and
        the legal payload closes `rework` with both severe findings."""
        alice, bob = (self.job_id(self.workflow, job) for job in ("alice", "bob"))
        critical = finding(alice, "C1", "critical", "src/app.py")
        high = finding(alice, "H1", "high", "src/util.py")
        low = finding(bob, "L1", "low", "src/other.py")
        workflow = self.complete_all(self.workflow, {"alice": (critical, high), "bob": (low,)})
        evidence = self.evidence(workflow)
        groups = {"g-c": [critical["finding_id"]], "g-h": [high["finding_id"]]}

        def rework(kept: tuple[str, ...], **dispositions: tuple) -> dict:
            return close_payload(with_groups(evidence, {name: groups[name] for name in kept}),
                                 groups=kept, tasks=tuple(task(name, f"fix-{name[2:]}")
                                                          for name in kept), **dispositions)

        for severe, others in ((critical, ("g-h",)), (high, ("g-c",))):
            for key in ("deferred", "dismissed"):
                with self.subTest(finding=severe["finding_id"], disposition=key):
                    self.refused(workflow, rework(others, **{key: (severe["finding_id"],
                                                                   low["finding_id"])}),
                                 ("disposition_invalid",))
        legal = rework(("g-c", "g-h"), dismissed=(low["finding_id"],))
        blank, missing = copy.deepcopy(legal), copy.deepcopy(legal)
        blank["dismissed"][0]["reason"] = ""
        del missing["dismissed"][0]["reason"]
        self.refused(workflow, blank)
        self.refused(workflow, missing)
        closed, result = self.close(workflow, legal)
        row = self.assert_close_row(closed, workflow, legal["evidence"], "rework", result)
        self.assert_retained(closed, row, {critical["finding_id"]: ("rework", "fix-c"),
                                           high["finding_id"]: ("rework", "fix-h")})

    def assert_retained(self, workflow: dict, row: dict, expected: dict[str, tuple]) -> None:
        """The close appended exactly `expected` (finding_id -> (outcome,
        task_id)), each finding stored whole under its own deferral id."""
        rows = deferrals(workflow, row["revision"])
        self.assertEqual({item["finding"]["finding_id"]: (item["disposition"]["outcome"],
                                                          item["disposition"]["task_id"])
                          for item in rows}, expected)
        self.assertEqual(sorted(item["deferral_id"] for item in rows),
                         sorted(f"{STEM}-r{row['revision']}-d{i}" for i in range(len(rows))))
        self.assertTrue(all(item["close_seq"] == row["seq"] and set(item) == {
            "deferral_id", "prd", "close_seq", "close_revision", "disposition", "finding"}
            for item in rows))
