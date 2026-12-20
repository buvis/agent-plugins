"""`review.after_exit`: the reviewer exit fact and its envelope, bound at
`job.record_exit` (design lines 966-1095, open item a7-d1-1).

Each test stages a real fast-track round through the public CLI, claims the
controller's reviewer rows, and calls the reducer directly.
"""

from __future__ import annotations

import copy
import hashlib
import tempfile
import time

from controller_review_support import (
    LANES, POLICY, PROFILE, ROLES, ReviewStageCLITest, expected_roster, refusal_text,
)

import evidence_shapes
import review_evidence
from autopilot_state import actors, jobs, protocol, review

RUBRICS = review_evidence.required_rubrics(LANES["fast-track"])
BINDINGS = POLICY["execution_profiles"][PROFILE]["role_bindings"]
PRD_TEXT = "---\ndesign: skip\n---\n# PRD\n\n- **Location**: `src/app.py`\n\n"
ALICE, BLAKE = "review-s1-alice-a1", "review-s1-blake-a1"


def job_ref(job_id: str) -> str:
    return job_id.split("-")[2]


def attempt_of(job_id: str) -> int:
    return int(job_id.rsplit("-a", 1)[1])


def finding(job_id: str, local: str, **fields: object) -> dict:
    row = {"finding_id": f"{job_id}/{local}", "result_id": job_id, "severity": "medium",
           "title": "Unchecked input", "file": "src/app.py", "task_ref": None,
           "evidence": "VALUE is read without a bound."}
    return {**row, **fields}


def completed_fact(envelope: dict) -> dict:
    result = envelope["result"]
    return {"outcome": result["outcome"], "provider": result["provider"],
            "adapter": result["adapter"], "native_session_id": result["native_session_ref"],
            "reason": None, "envelope_sha256": evidence_shapes.digest(envelope)}


def unsuccessful_fact(job: str, outcome: str, session: str | None, reason: str) -> dict:
    return {"outcome": outcome, "provider": BINDINGS[job]["provider"],
            "adapter": BINDINGS[job]["adapters"][0], "native_session_id": session,
            "reason": reason, "envelope_sha256": None}


def row_of(workflow: dict, job_id: str) -> dict:
    return next(row for row in workflow["jobs"] if row["spec"]["job_id"] == job_id)


def job_ids(workflow: dict) -> list[str]:
    return [row["spec"]["job_id"] for row in workflow["jobs"]]


class ReviewAfterExitCase(ReviewStageCLITest):
    """Fixtures only: a staged fast-track round with every reviewer row planned."""

    lane = "fast-track"
    prd_text = PRD_TEXT

    def setUp(self) -> None:
        super().setUp()
        self.reach_review()
        self.swap_owner("session-review")
        roster = expected_roster("fast-track", fable=False, codex=True)
        self.per_job = self.grants(roster, "fast-track", self.entry, self.head())
        self.stage(self.owner, self.payload(self.per_job))
        self.workflow = self.state()["workflow"]
        self.policy = review.load_policy()

    # -- fixtures --------------------------------------------------------------

    def claim(self, workflow: dict, job_id: str) -> dict:
        return {**workflow, "jobs": jobs.claim(workflow["jobs"], job_id, "reviewer-actor", 7)}

    def output(self, artifact_id: str, data: bytes) -> tuple[str, str]:
        name = artifact_id.replace("/", "--")
        path = self.root / "docs" / "dev" / "tmp" / "review" / f"{name}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path.relative_to(self.root).as_posix(), hashlib.sha256(data).hexdigest()

    def envelope(self, job_id: str, session: str | None, findings: tuple = (),
                 outputs: tuple = (("output", b"No defects found.\n"),), *,
                 attempt: int | None = None, artifact_ids: tuple | None = None) -> dict:
        """A canonical per-attempt envelope (`envelope_of` order) for `job_id`."""
        job = job_ref(job_id)
        ids = artifact_ids or tuple(f"{job_id}/{local}" for local, _ in outputs)
        artifacts = []
        for artifact_id, (_, data) in zip(ids, outputs):
            path, sha = self.output(artifact_id, data)
            artifacts.append({"artifact_id": artifact_id, "kind": "reviewer-output",
                              "path": path, "sha256": sha, "result_id": job_id})
        rows = sorted((dict(row) for row in findings), key=lambda row: row["finding_id"])
        context = self.workflow["review"]["stage"]["context"]
        result = {"result_id": job_id, "job_ref": job, "role_id": ROLES[job],
                  "provider": BINDINGS[job]["provider"], "adapter": BINDINGS[job]["adapters"][0],
                  "attempt": attempt or attempt_of(job_id), "native_session_ref": session,
                  "source_binding_digest": evidence_shapes.digest(context["source_bindings"]),
                  "received_input_refs": sorted(self.per_job[job]),
                  "artifact_ids": sorted(ids), "outcome": "findings" if rows else "clean",
                  "finding_ids": [row["finding_id"] for row in rows], "reason": None}
        verdicts = [{"result_id": job_id, "namespace": namespace, "rule_id": rule,
                     "verdict": "pass", "evidence": "checked"}
                    for namespace, rule in sorted(RUBRICS[job])]
        return {"result": result, "findings": rows, "rubric_verdicts": verdicts,
                "artifacts": sorted(artifacts, key=lambda row: row["artifact_id"])}

    def exit(self, workflow: dict, job_id: str, fact: dict, envelope: dict | None = None,
             repo_root: str | None = None, *, deadline: float | None = None,
             payload_job_id: str | None = None) -> dict:
        payload = {"job_id": payload_job_id or job_id, "exit_fact": fact}
        if envelope is not None:
            payload["envelope"] = envelope
        return review.after_exit(workflow, job_id, payload, self.policy,
                                 repo_root or str(self.root),
                                 deadline=time.monotonic() + 30 if deadline is None else deadline)

    def refused(self, workflow: dict, job_id: str, fact: dict, envelope: dict | None = None,
                rules: tuple[str, ...] = (), repo_root: str | None = None,
                **options: object) -> None:
        """The exit is refused (`rejected_evidence`, one of `rules` when named)
        and the input workflow is unchanged."""
        before = copy.deepcopy(workflow)
        with self.assertRaises(protocol.ProtocolError) as caught:
            self.exit(workflow, job_id, fact, envelope, repo_root, **options)
        self.assertEqual(caught.exception.code, "rejected_evidence")
        if rules:
            self.assertRegex(refusal_text(caught.exception),
                             r"\b(?:" + "|".join(rules) + r")\b")
        self.assertTrue(workflow == before, "a refused exit changed its input workflow")

    def accepted(self, workflow: dict, job_id: str, fact: dict,
                 envelope: dict | None = None) -> dict:
        """The exit is stored exactly as submitted; return the new workflow."""
        result = self.exit(workflow, job_id, fact, envelope)
        self.assertEqual(row_of(result, job_id)["exit_fact"], fact)
        return result

    def assert_retry(self, workflow: dict, previous: str, planned: str) -> None:
        """`planned` is unclaimed, depends on `previous`, and the stage lists
        every attempt of its job in order (`stage.jobs[J]`, attempts 1..n)."""
        row = row_of(workflow, planned)
        self.assertEqual(row["spec"]["depends_on"], [previous])
        self.assertEqual((row["claimed_by"], row["exit_fact"]), (None, None))
        stem = planned.rsplit("-a", 1)[0]
        self.assertEqual(workflow["review"]["stage"]["jobs"][job_ref(planned)],
                         [f"{stem}-a{n}" for n in range(1, attempt_of(planned) + 1)])


class ReviewAfterExitTest(ReviewAfterExitCase):

    # -- a7-d1-1: every exit with a session is checked, any outcome -----------

    def test_failed_exit_with_reused_session_refused_then_null_session_closes(self) -> None:
        workflow = self.claim(self.claim(self.workflow, ALICE), BLAKE)
        alice = self.envelope(ALICE, "reviewer-session-1")
        workflow = self.accepted(workflow, ALICE, completed_fact(alice), alice)
        self.assertEqual(row_of(workflow, ALICE)["exit_fact"]["envelope_sha256"],
                         evidence_shapes.digest(alice))
        reused = unsuccessful_fact("blake", "failed", "reviewer-session-1", "crashed")
        self.refused(workflow, BLAKE, reused, rules=("session_reused",))
        self.assertIsNone(row_of(workflow, BLAKE)["exit_fact"])
        fresh = unsuccessful_fact("blake", "failed", "reviewer-session-1b", "crashed")
        self.accepted(workflow, BLAKE, fresh)  # near miss: shares the reused prefix
        null = unsuccessful_fact("blake", "failed", None, "session_reused")
        workflow = self.accepted(workflow, BLAKE, null)
        self.assert_retry(workflow, BLAKE, "review-s1-blake-a2")
        workflow = self.claim(workflow, "review-s1-blake-a2")
        blake = self.envelope("review-s1-blake-a2", "reviewer-session-2")
        workflow = self.accepted(workflow, "review-s1-blake-a2", completed_fact(blake), blake)
        self.assertEqual(row_of(workflow, ALICE)["exit_fact"], completed_fact(alice))
        self.assertNotIn("review-s1-blake-a3", job_ids(workflow))

    def test_reviewer_reporting_build_session_refused_at_exit(self) -> None:
        workflow = self.claim(self.workflow, ALICE)
        workflow["work"] = {**workflow["work"],
                            "build_sessions": ["session-build", "build-two"]}
        failed = unsuccessful_fact("alice", "failed", "build-two", "crashed")
        self.refused(workflow, ALICE, failed, rules=("session_forbidden",))
        forbidden = self.envelope(ALICE, "build-two")
        self.refused(workflow, ALICE, completed_fact(forbidden), forbidden,
                     rules=("session_forbidden", "invalid_envelope"))
        near = self.envelope(ALICE, "build-two-x")
        result = self.accepted(workflow, ALICE, completed_fact(near), near)
        self.assertEqual(job_ids(result), job_ids(workflow))
        other = self.claim(self.workflow, ALICE)  # no build_sessions: the same session passes
        self.accepted(other, ALICE, unsuccessful_fact("alice", "failed", "build-two", "crashed"))

    def test_retry_reusing_failed_attempt_session_refused(self) -> None:
        workflow = self.claim(self.workflow, ALICE)
        failed = unsuccessful_fact("alice", "failed", "reviewer-alice-1", "invalid_output")
        workflow = self.accepted(workflow, ALICE, failed)
        second = "review-s1-alice-a2"
        self.assert_retry(workflow, ALICE, second)
        workflow = self.claim(workflow, second)
        reused = self.envelope(second, "reviewer-alice-1")
        self.refused(workflow, second, completed_fact(reused), reused,
                     rules=("session_reused", "invalid_envelope"))
        self.refused(workflow, second,
                     unsuccessful_fact("alice", "failed", "reviewer-alice-1", "crashed"),
                     rules=("session_reused",))
        fresh = self.envelope(second, "reviewer-alice-1b")
        result = self.accepted(workflow, second, completed_fact(fresh), fresh)
        self.assertEqual(row_of(result, ALICE)["exit_fact"], failed)
        self.assertEqual(row_of(result, second)["exit_fact"]["envelope_sha256"],
                         evidence_shapes.digest(fresh))

    # -- completed-exit envelope checks 1-5 ------------------------------------

    def test_empty_reviewer_output_refused(self) -> None:
        workflow = self.claim(self.workflow, ALICE)
        empty = self.envelope(ALICE, "reviewer-alice", outputs=(("output", b""),))
        self.refused(workflow, ALICE, completed_fact(empty), empty, rules=("invalid_envelope",))
        forged = self.envelope(ALICE, "reviewer-alice", outputs=(("output", b"real\n"),))
        forged["artifacts"][0]["sha256"] = hashlib.sha256(b"other\n").hexdigest()
        self.refused(workflow, ALICE, completed_fact(forged), forged,
                     rules=("invalid_envelope",))
        newline = self.envelope(ALICE, "reviewer-alice", outputs=(("output", b"\n"),))
        with tempfile.TemporaryDirectory() as elsewhere:  # the bytes live under repo_root
            self.refused(workflow, ALICE, completed_fact(newline), newline,
                         rules=("invalid_envelope",), repo_root=elsewhere)
        result = self.accepted(workflow, ALICE, completed_fact(newline), newline)
        self.assertEqual(row_of(result, ALICE)["exit_fact"]["envelope_sha256"],
                         evidence_shapes.digest(newline))

    def test_same_local_ids_from_two_reviewers_close(self) -> None:
        workflow = self.claim(self.claim(self.workflow, ALICE), BLAKE)
        alice = self.envelope(ALICE, "reviewer-alice", (finding(ALICE, "F1"),))
        workflow = self.accepted(workflow, ALICE, completed_fact(alice), alice)
        for wrong in ("F1", f"{BLAKE}F1", f"{ALICE}/F1"):
            with self.subTest(finding_id=wrong):
                bad = self.envelope(BLAKE, "reviewer-blake",
                                    (finding(BLAKE, "F1", finding_id=wrong),))
                self.refused(workflow, BLAKE, completed_fact(bad), bad,
                             rules=("invalid_envelope",))
        for wrong in ("output", f"{ALICE}/output"):
            with self.subTest(artifact_id=wrong):
                bad = self.envelope(BLAKE, "reviewer-blake", (finding(BLAKE, "F1"),),
                                    artifact_ids=(wrong,))
                self.refused(workflow, BLAKE, completed_fact(bad), bad,
                             rules=("invalid_envelope",))
        blake = self.envelope(BLAKE, "reviewer-blake", (finding(BLAKE, "F1"),))
        workflow = self.accepted(workflow, BLAKE, completed_fact(blake), blake)
        self.assertEqual(row_of(workflow, ALICE)["exit_fact"], completed_fact(alice))
        self.assertEqual([row_of(workflow, job)["exit_fact"]["outcome"]
                          for job in (ALICE, BLAKE)], ["findings", "findings"])
        self.assertNotIn("review-s1-blake-a2", job_ids(workflow))

    def test_long_finding_field_refused(self) -> None:
        workflow = self.claim(self.workflow, ALICE)
        prefix = f"{ALICE}/"
        long_id = prefix + "f" * (129 - len(prefix))
        for name, fields in (("title", {"title": "é" * 256 + "a"}),
                             ("file", {"file": "src/" + "é" * 254 + "a"}),
                             ("task_ref", {"task_ref": "t" * 513}),
                             ("finding_id", {"finding_id": long_id}),
                             ("row", {"evidence": "x" * 3100})):
            with self.subTest(field=name):
                bad = self.envelope(ALICE, "reviewer-alice", (finding(ALICE, "F1", **fields),))
                self.refused(workflow, ALICE, completed_fact(bad), bad,
                             rules=("invalid_envelope",))
        at_limit = (finding(ALICE, "F1", title="é" * 256, task_ref="t" * 512),
                    finding(ALICE, "F2", finding_id=long_id[:-1]))
        good = self.envelope(ALICE, "reviewer-alice", at_limit)
        result = self.accepted(workflow, ALICE, completed_fact(good), good)
        self.assertEqual(row_of(result, ALICE)["exit_fact"]["envelope_sha256"],
                         evidence_shapes.digest(good))

    def test_unsorted_envelope_refused(self) -> None:
        workflow = self.claim(self.workflow, ALICE)
        good = self.envelope(ALICE, "reviewer-alice",
                             (finding(ALICE, "F1"), finding(ALICE, "F2", severity="low")),
                             (("notes", b"Notes.\n"), ("output", b"Two findings.\n")))
        self.assertGreater(len(good["rubric_verdicts"]), 1)
        for key in ("findings", "rubric_verdicts", "artifacts"):
            with self.subTest(unsorted=key):
                bad = {**good, key: list(reversed(good[key]))}
                self.assertNotEqual(bad[key], good[key])
                self.refused(workflow, ALICE, completed_fact(bad), bad,
                             rules=("invalid_envelope",))
        extra = {**good, "groups": []}
        self.refused(workflow, ALICE, completed_fact(extra), extra, rules=("invalid_envelope",))
        mismatched = {**completed_fact(good), "envelope_sha256": evidence_shapes.digest(extra)}
        self.refused(workflow, ALICE, mismatched, good, rules=("invalid_envelope",))
        result = self.accepted(workflow, ALICE, completed_fact(good), good)
        self.assertEqual(row_of(result, ALICE)["exit_fact"]["envelope_sha256"],
                         evidence_shapes.digest(good))

    # -- invalid output, unsuccessful exits, retries ---------------------------

    def test_invalid_then_clean_closes(self) -> None:
        workflow = self.claim(self.workflow, ALICE)
        wrong_attempt = self.envelope(ALICE, "reviewer-alice-1", attempt=2)
        self.refused(workflow, ALICE, completed_fact(wrong_attempt), wrong_attempt,
                     rules=("invalid_envelope",))
        missing = self.envelope(ALICE, "reviewer-alice-1")
        missing["rubric_verdicts"] = missing["rubric_verdicts"][1:]
        self.refused(workflow, ALICE, completed_fact(missing), missing,
                     rules=("invalid_envelope",))
        failed = unsuccessful_fact("alice", "failed", "reviewer-alice-1", "invalid_output")
        self.refused(workflow, ALICE, failed, missing)  # an unsuccessful exit carries no envelope
        workflow = self.accepted(workflow, ALICE, failed)
        second = "review-s1-alice-a2"
        self.assert_retry(workflow, ALICE, second)
        self.assertEqual(job_ids(workflow), job_ids(self.workflow) + [second])
        workflow = self.claim(workflow, second)
        clean = self.envelope(second, "reviewer-alice-2")
        workflow = self.accepted(workflow, second, completed_fact(clean), clean)
        self.assertEqual(row_of(workflow, ALICE)["exit_fact"], failed)
        self.assertEqual(job_ids(workflow), job_ids(self.workflow) + [second])

    def test_unavailable_then_clean_closes(self) -> None:
        workflow = self.claim(self.claim(self.workflow, ALICE), BLAKE)
        stranger = {**unsuccessful_fact("alice", "unavailable", None, "provider down"),
                    "provider": "nobody", "adapter": "native-subagent-x"}
        self.refused(workflow, ALICE, stranger, rules=("adapter_not_allowed",))
        self.refused(workflow, ALICE, unsuccessful_fact("alice", "unavailable", None, ""))
        down = unsuccessful_fact("alice", "unavailable", None, "provider down")
        # one field off: another job's real adapter or provider, or alice's own
        # engine adapter, which the legacy consensus engine does not allow
        for field, value in (("adapter", BINDINGS["bob"]["adapters"][0]),
                             ("adapter", BINDINGS["alice"]["adapters"][1]),
                             ("provider", BINDINGS["bob"]["provider"])):
            with self.subTest(field=field, value=value):
                self.assertNotEqual(down[field], value)
                self.refused(workflow, ALICE, {**down, field: value},
                             rules=("adapter_not_allowed",))
        workflow = self.accepted(workflow, ALICE, down)
        self.assert_retry(workflow, ALICE, "review-s1-alice-a2")
        workflow = self.claim(workflow, "review-s1-alice-a2")
        clean = self.envelope("review-s1-alice-a2", "reviewer-alice-2")
        workflow = self.accepted(workflow, "review-s1-alice-a2", completed_fact(clean), clean)
        self.assertNotIn("review-s1-alice-a3", job_ids(workflow))
        # blake's retry budget is one retry on its one adapter: a second failure plans nothing
        workflow = self.accepted(workflow, BLAKE,
                                 unsuccessful_fact("blake", "unavailable", None, "quota"))
        self.assert_retry(workflow, BLAKE, "review-s1-blake-a2")
        workflow = self.claim(workflow, "review-s1-blake-a2")
        before = job_ids(workflow)
        workflow = self.accepted(workflow, "review-s1-blake-a2",
                                 unsuccessful_fact("blake", "unavailable", None, "quota"))
        self.assertEqual(job_ids(workflow), before)

    def test_orphan_reviewer_session_forbidden(self) -> None:
        workflow = self.claim(self.workflow, ALICE)
        workflow["review"] = {key: value for key, value in workflow["review"].items()
                              if key != "stage"}  # the stage was dropped (lane.escalate)
        real = self.envelope(ALICE, "orphan-1")
        fact = completed_fact(real)
        result = self.accepted(workflow, ALICE, fact, {"junk": True})  # envelope ignored
        self.assertIn("orphan-1", result["review"]["reviewer_sessions"])
        self.assertEqual(job_ids(result), job_ids(workflow))
        state = self.state()
        state["workflow"] = result
        self.seed(state)
        self.swap_owner("session-review-2")
        self.stage(self.owner, self.payload(self.per_job))
        later = self.claim(self.state()["workflow"], "review-s2-alice-a1")
        self.assertEqual(row_of(later, ALICE)["exit_fact"], fact)
        self.refused(later, "review-s2-alice-a1",
                     unsuccessful_fact("alice", "failed", "orphan-1", "crashed"),
                     rules=("session_reused", "session_forbidden"))
        self.accepted(later, "review-s2-alice-a1",
                      unsuccessful_fact("alice", "failed", "orphan-1b", "crashed"))

    # -- retry ladder: allowed_attempts over primary and fallback adapters ----

    def test_fallback_attempts_follow_primary_exhaustion(self) -> None:
        eve = [f"review-s1-eve-a{n}" for n in range(1, 6)]
        fallback = BINDINGS["eve"]["fallback"]
        self.assertIsNotNone(fallback)
        primary = unsuccessful_fact("eve", "unavailable", None, "quota")
        backup = {**primary, "provider": fallback["provider"], "adapter": fallback["adapters"][0]}
        self.assertNotEqual(backup["adapter"], primary["adapter"])
        workflow = self.claim(self.workflow, eve[0])
        # the fallback is open only after an unfinished attempt
        self.refused(workflow, eve[0], backup, rules=("adapter_not_allowed",))
        workflow = self.accepted(workflow, eve[0], primary)
        self.assert_retry(workflow, eve[0], eve[1])
        workflow = self.accepted(self.claim(workflow, eve[1]), eve[1], primary)
        # the primary adapter has used reviewer_retry_limit + 1 rows; the fallback has not
        self.assert_retry(workflow, eve[1], eve[2])
        workflow = self.claim(workflow, eve[2])
        self.refused(workflow, eve[2], primary, rules=("adapter_not_allowed",))
        workflow = self.accepted(workflow, eve[2], backup)
        self.assert_retry(workflow, eve[2], eve[3])
        workflow = self.claim(workflow, eve[3])
        before = job_ids(workflow)
        workflow = self.accepted(workflow, eve[3], backup)
        self.assertEqual(job_ids(workflow), before)  # both adapters spent: max_attempts = 4
        self.assertEqual(workflow["review"]["stage"]["jobs"]["eve"], eve[:4])

    # -- exit preconditions and bounds ------------------------------------------

    def test_exit_outside_claimed_open_review_row_refused(self) -> None:
        failed = unsuccessful_fact("alice", "failed", None, "crashed")
        self.refused(self.workflow, ALICE, failed)  # nobody claimed the row
        workflow = self.claim(self.claim(self.workflow, ALICE), BLAKE)
        self.refused(workflow, ALICE, failed, payload_job_id=BLAKE)
        for outcome in ("bogus", "invalid"):  # AP00012's set has only four outcomes
            with self.subTest(outcome=outcome):
                self.refused(workflow, ALICE, {**failed, "outcome": outcome})
        closed = copy.deepcopy(workflow)
        closed["review"]["stage"]["closed"] = True
        self.refused(closed, ALICE, failed)
        spec = {**row_of(workflow, ALICE)["spec"], "job_id": "impl-1", "role": "implementor"}
        other = self.claim({**workflow, "jobs": jobs.plan(workflow["jobs"], [spec])}, "impl-1")
        self.refused(other, "impl-1", failed)  # not a review row
        clean = self.envelope(ALICE, "reviewer-alice")
        self.refused(workflow, ALICE, completed_fact(clean), clean,
                     deadline=time.monotonic() - 1)  # no read after the deadline
        self.assert_retry(self.accepted(workflow, ALICE, failed), ALICE, "review-s1-alice-a2")

    def test_findings_beyond_envelope_cap_refused(self) -> None:
        workflow = self.claim(self.workflow, ALICE)
        rows = tuple(finding(ALICE, f"F{index:02d}") for index in range(65))
        over = self.envelope(ALICE, "reviewer-alice", rows)  # ENVELOPE_FINDINGS is 64
        self.refused(workflow, ALICE, completed_fact(over), over, rules=("invalid_envelope",))
        full = self.envelope(ALICE, "reviewer-alice", rows[:64])
        result = self.accepted(workflow, ALICE, completed_fact(full), full)
        self.assertEqual(row_of(result, ALICE)["exit_fact"]["outcome"], "findings")

    def test_finding_row_over_limit_refused(self) -> None:
        """Every field within its own cap; only the whole canonical row is over
        FINDING_LIMIT (3072 bytes), by an evidence string far below 3000."""
        workflow = self.claim(self.workflow, ALICE)
        local = "A" * (128 - len(f"{ALICE}/"))
        row = finding(ALICE, local, title="t" * 512, file="src/" + "f" * 508,
                      task_ref="k" * 512, evidence="")
        base = len(actors.canonical(row))
        over = {**row, "evidence": "e" * (3073 - base)}
        self.assertEqual(len(actors.canonical(over)), 3073)
        self.assertLess(len(over["evidence"]), 1500)
        bad = self.envelope(ALICE, "reviewer-alice", (over,))
        self.refused(workflow, ALICE, completed_fact(bad), bad, rules=("invalid_envelope",))
        good = self.envelope(ALICE, "reviewer-alice", ({**row, "evidence": "e" * (3072 - base)},))
        self.accepted(workflow, ALICE, completed_fact(good), good)

    # -- completed-exit identity and binding -----------------------------------

    def test_envelope_result_identity_mismatch_refused(self) -> None:
        workflow = self.claim(self.workflow, ALICE)
        good = self.envelope(ALICE, "reviewer-alice")
        refs = good["result"]["received_input_refs"]
        self.assertGreater(len(refs), 1)
        for field, value in (("result_id", BLAKE), ("job_ref", "blake"),
                             ("role_id", ROLES["blake"]), ("provider", BINDINGS["bob"]["provider"]),
                             ("adapter", BINDINGS["alice"]["adapters"][1]),
                             ("native_session_ref", "reviewer-alice-x"),
                             ("source_binding_digest", "0" * 64),
                             ("received_input_refs", refs[1:]), ("artifact_ids", [])):
            with self.subTest(field=field):
                self.assertNotEqual(good["result"][field], value)
                bad = copy.deepcopy(good)
                bad["result"][field] = value
                # the honest exit fact, re-pointed at the changed envelope's digest
                fact = {**completed_fact(good), "envelope_sha256": evidence_shapes.digest(bad)}
                self.refused(workflow, ALICE, fact, bad, rules=("invalid_envelope",))
        self.accepted(workflow, ALICE, completed_fact(good), good)

    def test_exit_fact_disagreeing_with_envelope_refused(self) -> None:
        workflow = self.claim(self.workflow, ALICE)
        clean = self.envelope(ALICE, "reviewer-alice")
        for field, value in (("outcome", "findings"), ("native_session_id", "reviewer-alice-x")):
            with self.subTest(fact_field=field):  # the digest still matches the envelope
                self.refused(workflow, ALICE, {**completed_fact(clean), field: value}, clean,
                             rules=("invalid_envelope",))
        two = self.envelope(ALICE, "reviewer-alice", (finding(ALICE, "F1"), finding(ALICE, "F2")))
        short = copy.deepcopy(two)
        short["result"]["finding_ids"] = [f"{ALICE}/F1"]
        unlisted = copy.deepcopy(two)
        unlisted["result"].update(outcome="clean", finding_ids=[])
        phantom = copy.deepcopy(clean)
        phantom["result"]["finding_ids"] = [f"{ALICE}/F1"]
        for name, bad in (("finding_ids_short", short), ("clean_with_findings", unlisted),
                          ("clean_with_finding_ids", phantom)):
            with self.subTest(envelope=name):
                self.refused(workflow, ALICE, completed_fact(bad), bad,
                             rules=("invalid_envelope",))
        self.accepted(workflow, ALICE, completed_fact(two), two)

    def test_every_envelope_artifact_checked(self) -> None:
        workflow = self.claim(self.workflow, ALICE)
        outputs = (("notes", b"Notes.\n"), ("output", b"Two artifacts.\n"))
        for name, change in (("forged_sha", {"sha256": hashlib.sha256(b"x\n").hexdigest()}),
                             ("other_job", {"result_id": BLAKE}),
                             ("unknown_kind", {"kind": "bogus"})):
            with self.subTest(second_artifact=name):
                bad = self.envelope(ALICE, "reviewer-alice", outputs=outputs)
                bad["artifacts"][1].update(change)
                self.refused(workflow, ALICE, completed_fact(bad), bad,
                             rules=("invalid_envelope",))
        empty = self.envelope(ALICE, "reviewer-alice", outputs=(outputs[0], ("output", b"")))
        self.refused(workflow, ALICE, completed_fact(empty), empty, rules=("invalid_envelope",))
        no_output = self.envelope(ALICE, "reviewer-alice")
        no_output["artifacts"][0]["kind"] = "review-file"  # no reviewer-output artifact left
        self.refused(workflow, ALICE, completed_fact(no_output), no_output,
                     rules=("invalid_envelope",))
        good = self.envelope(ALICE, "reviewer-alice", outputs=outputs)
        self.accepted(workflow, ALICE, completed_fact(good), good)

    def test_artifact_path_outside_repo_refused(self) -> None:
        workflow = self.claim(self.workflow, ALICE)
        data = b"Output kept outside the repository.\n"
        outside = self.base / "outside" / "output.md"
        outside.parent.mkdir()
        outside.write_bytes(data)
        self.assertEqual(self.root.parent, self.base)
        for path in (outside.as_posix(), "../outside/output.md"):
            with self.subTest(path=path):  # a real file with the right digest
                bad = self.envelope(ALICE, "reviewer-alice")
                bad["artifacts"][0].update(path=path, sha256=hashlib.sha256(data).hexdigest())
                self.refused(workflow, ALICE, completed_fact(bad), bad,
                             rules=("invalid_envelope",))

    def test_rubric_verdict_set_checked_not_counted(self) -> None:
        workflow = self.claim(self.workflow, ALICE)
        good = self.envelope(ALICE, "reviewer-alice")
        verdicts = good["rubric_verdicts"]
        for name, change in (("unknown_rule", {"rule_id": "R5"}),
                             ("duplicate_rule", {"rule_id": verdicts[-2]["rule_id"]}),
                             ("other_namespace", {"namespace": "D", "rule_id": "D1"}),
                             ("other_result", {"result_id": BLAKE})):
            with self.subTest(case=name):  # same verdict count, one required verdict gone
                bad = copy.deepcopy(good)
                bad["rubric_verdicts"][-1] = {**verdicts[-1], **change}
                bad["rubric_verdicts"].sort(key=lambda row: (row["namespace"], row["rule_id"]))
                self.assertEqual(len(bad["rubric_verdicts"]), len(verdicts))
                self.refused(workflow, ALICE, completed_fact(bad), bad,
                             rules=("invalid_envelope",))
        self.accepted(workflow, ALICE, completed_fact(good), good)


class ReviewAfterExitWorkflowEngineTest(ReviewAfterExitCase):
    """Consensus engine `workflow`: alice starts on `review-fanout-workflow`
    and may move to `native-subagent` only after the engine is unavailable."""

    prd_text = PRD_TEXT.replace("design: skip\n", "design: skip\nconsensus_engine: workflow\n")

    def test_alice_moves_to_second_adapter_after_first_exhausted(self) -> None:
        alice = [f"review-s1-alice-a{n}" for n in range(1, 6)]
        self.assertEqual(self.workflow["review"]["stage"]["context"]["consensus_engine"],
                         "workflow")
        native, engine = BINDINGS["alice"]["adapters"]
        down = {**unsuccessful_fact("alice", "unavailable", None, "engine down"), "adapter": engine}
        crashed = unsuccessful_fact("alice", "failed", None, "crashed")
        self.assertEqual(crashed["adapter"], native)
        workflow = self.claim(self.workflow, alice[0])
        self.refused(workflow, alice[0], crashed, rules=("adapter_not_allowed",))
        workflow = self.accepted(workflow, alice[0], down)
        self.assert_retry(workflow, alice[0], alice[1])
        workflow = self.accepted(self.claim(workflow, alice[1]), alice[1], down)
        self.assert_retry(workflow, alice[1], alice[2])  # a third row, for the second adapter
        workflow = self.claim(workflow, alice[2])
        self.refused(workflow, alice[2], down, rules=("adapter_not_allowed",))
        workflow = self.accepted(workflow, alice[2], crashed)
        self.assert_retry(workflow, alice[2], alice[3])
        workflow = self.claim(workflow, alice[3])
        clean = self.envelope(alice[3], "reviewer-alice-4")
        workflow = self.accepted(workflow, alice[3], completed_fact(clean), clean)
        self.assertNotIn(alice[4], job_ids(workflow))
        self.assertEqual(workflow["review"]["stage"]["jobs"]["alice"], alice[:4])


class ReviewExitProtocolTest(ReviewAfterExitCase):
    """`job.record_exit` dispatch, through `protocol.reduce_workflow` itself."""

    def dispatch(self, workflow: dict, job_id: str, exit_fact: dict, actor_id: str,
                envelope: dict | None = None) -> dict:
        payload = {"job_id": job_id, "exit_fact": exit_fact}
        if envelope is not None:
            payload["envelope"] = envelope
        request = {"actor_id": actor_id, "lease_epoch": 7, "operation": "job.record_exit",
                  "payload": payload}
        return protocol.reduce_workflow(request, workflow, str(self.root),
                                        deadline=time.monotonic() + 30)

    def test_wrong_actor_exit_on_claimed_review_row_refused(self) -> None:
        workflow = self.claim(self.workflow, ALICE)
        failed = unsuccessful_fact("alice", "failed", None, "crashed")
        with self.assertRaises(protocol.ProtocolError) as caught:
            self.dispatch(copy.deepcopy(workflow), ALICE, failed, "someone-else")
        self.assertEqual(caught.exception.code, "rejected_evidence")
        self.assertIsNone(row_of(workflow, ALICE)["exit_fact"])
        self.dispatch(workflow, ALICE, failed, "reviewer-actor")
        self.assertEqual(row_of(workflow, ALICE)["exit_fact"], failed)

    def test_critical_finding_sets_stage_critical_exited(self) -> None:
        workflow = self.claim(self.workflow, ALICE)
        critical = self.envelope(ALICE, "reviewer-alice",
                                 (finding(ALICE, "F1", severity="critical"),))
        self.assertNotIn("critical_exited", self.workflow["review"]["stage"])
        self.dispatch(workflow, ALICE, completed_fact(critical), "reviewer-actor", critical)
        self.assertTrue(workflow["review"]["stage"]["critical_exited"])
