"""`review.record_stage` helpers: a git project driven to phase review through the public CLI."""

from __future__ import annotations

import copy
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from controller_cli_support import MAIN, canonical, private_path, strict_json, tree
from controller_owner_support import OwnerCLITest, credential

PACKAGE = Path(__file__).resolve().parents[2] / "plugins" / "autopilot"
for _path in (PACKAGE / "controller", PACKAGE / "scripts"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import evidence_shapes

POLICY = json.loads((PACKAGE / "contracts" / "review-policy-v1.json").read_text())
LANES = POLICY["procedure"]["lanes"]
ROLES = {row["job_id"]: row["role_id"] for row in POLICY["reviewer_jobs"]}
WRONG_BASE_RULES = {"grant_not_allowed", "inputs_insufficient", "context_invalid"}
PRD = "00002-b.md"
PRD_ROOT = "docs/dev/project-management/prds"
PRD_REF = f"prd:{PRD_ROOT}/wip/{PRD}"
REASONS = {"full": "design", "fast-track": "card_sized", "solo": "no_production_code"}
BUILD_FILES = {"full": "src/app.py", "fast-track": "src/app.py", "solo": "docs/guide.md"}
PROFILE = "source-parity"
GIT_CONFIG = ("-c", "user.name=Review Test", "-c", "user.email=review@example.invalid",
              "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null")

# Runs the CLI with review.ROSTER_MAX lowered, so a real roster crosses it.
ROSTER_LIMIT_SCRIPT = r'''
import runpy, sys
from pathlib import Path
main, limit = sys.argv[1:3]
sys.argv = [main] + sys.argv[3:]
sys.path.insert(0, str(Path(main).parent))
from autopilot_state import review
review.ROSTER_MAX = int(limit)
runpy.run_path(main, run_name="__main__")
'''

# Commits a new file (moving HEAD) right after the controller's first git
# call that names HEAD, before its next git call: an OS-level race, not a mock.
MOVE_HEAD_SCRIPT = r'''
import runpy, subprocess, sys
from pathlib import Path
main, project = sys.argv[1:3]
sys.argv = [main] + sys.argv[3:]
sys.path.insert(0, str(Path(main).parent))
real = subprocess.Popen
seen = {"head": False, "moved": False}
CONFIG = ["-c", "user.name=Mover", "-c", "user.email=mover@example.invalid",
          "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]

def move():
    (Path(project) / "docs").mkdir(exist_ok=True)
    (Path(project) / "docs" / "moved.md").write_text("Moved mid-decision.\n")
    for args in (["add", "-A"], ["commit", "-q", "-m", "move head"]):
        real(["git", "-C", project, *CONFIG, *args], stdout=subprocess.DEVNULL,
             stderr=subprocess.DEVNULL).wait()

class Moving(real):
    def __init__(self, args, *rest, **kwargs):
        argv = [str(a) for a in args] if isinstance(args, (list, tuple)) else [str(args)]
        if argv and Path(argv[0]).name == "git":
            if seen["head"] and not seen["moved"]:
                seen["moved"] = True
                move()
            elif any("HEAD" in a for a in argv):
                seen["head"] = True
        super().__init__(args, *rest, **kwargs)

subprocess.Popen = Moving
runpy.run_path(main, run_name="__main__")
'''


def git(root: Path, *args: str) -> str:
    completed = subprocess.run(["git", "-C", str(root), *GIT_CONFIG, *args],
                               capture_output=True, timeout=30, check=False)
    if completed.returncode != 0:
        raise AssertionError(completed.stderr.decode(errors="replace"))
    return completed.stdout.decode().strip()


def add_round_close(root: Path, state: dict, outcome: str) -> None:
    """Append to `state` the close row `review.close` writes for the current
    review round at HEAD: the evidence a `rework` or `converged` handoff
    checks, for tests whose subject is not the review round itself."""
    workflow = state["workflow"]
    work, review = workflow["work"], workflow["review"]
    prd_bytes = (root / PRD_ROOT / "wip" / work["prd"]).read_bytes()
    head = git(root, "rev-parse", "HEAD")
    review.setdefault("generation", 0)
    review.setdefault("cycle", 1)
    closes = review.setdefault("closes", [])
    closes.append({
        "seq": len(closes) + 1, "revision": state["revision"],
        "generation": review["generation"], "cycle": review["cycle"],
        "lane": work["lane"], "outcome": outcome, "proof": "claimant-reported",
        "evidence_sha256": hashlib.sha256(outcome.encode()).hexdigest(),
        "context_sha256": hashlib.sha256(b"context").hexdigest(),
        "prd_sha256": hashlib.sha256(prd_bytes).hexdigest(), "head_sha": head,
        "tree_sha": git(root, "rev-parse", f"{head}^{{tree}}"),
        "verification_revision": None, "results": [], "custody_op_id": None})
    workflow.setdefault("verification", [])


def exclusions(lane: str) -> dict[str, set[str]]:
    return {row["job_id"]: set(row["excluded_input_kinds"])
            for row in LANES[lane]["input_exclusions"]}


def expected_roster(lane: str, *, fable: bool, codex: bool) -> list[str]:
    """Required jobs, then each conditional job once, in policy order."""
    observed = {"gemini_cli_available": shutil.which("gemini") is not None,
                "doubt_reviewer_fable": fable, "implementor_codex_present": codex}
    roster = list(LANES[lane]["required_reviewer_jobs"])
    for row in LANES[lane]["conditional_reviewer_jobs"]:
        if observed[row["predicate_id"]] and row["job_id"] not in roster:
            roster.append(row["job_id"])
    return roster


def allowed_inputs(per_job: dict[str, list[str]]) -> dict:
    refs = sorted({ref for job_refs in per_job.values() for ref in job_refs})
    manifest = {"input_refs": refs,
                "per_job": {job: sorted(set(job_refs)) for job, job_refs in per_job.items()}}
    return {"manifest_sha256": evidence_shapes.digest(manifest), "input_refs": refs,
            "per_job": {job: sorted(job_refs) for job, job_refs in per_job.items()}}


def refusal_text(error: Exception) -> str:
    return " ".join([str(getattr(error, "rule", None)), *getattr(error, "__notes__", [])])


def deferral(index: int, text: str) -> dict:
    return {"deferral_id": f"pad-{index:04d}", "prd": PRD, "close_seq": 1,
            "close_revision": 1, "disposition": {"action": "defer"},
            "finding": {"text": text}}


def pad_workflow(workflow: dict, target: int, text_size: int = 64000) -> dict:
    """`workflow` with schema-legal deferral rows of `text_size` filler bytes
    until its canonical JSON is exactly `target` bytes, leaving room for a
    full-size close (deferrals_full). A larger `text_size` means fewer rows."""
    padded = copy.deepcopy(workflow)
    batch = padded["batch"] or {"completed_prds": [], "parks_consecutive": 0}
    rows = list(batch.get("review_deferrals", []))
    batch["review_deferrals"] = rows
    padded["batch"] = batch
    per_row = len(canonical(deferral(0, "x" * text_size))) + 1
    count = max(0, (target - len(canonical(padded)) - 2 * per_row) // per_row)
    rows.extend(deferral(len(rows) + index, "x" * text_size) for index in range(count))
    rows.append(deferral(len(rows), ""))
    rows[-1]["finding"]["text"] = "x" * (target - len(canonical(padded)))
    if len(canonical(padded)) != target or len(rows) > 1024 - 64 * 6 - 2:
        raise AssertionError("padding fixture misses its byte target or deferral room")
    return padded


STAGE_RESULT_KEYS = {"cycle", "seq", "lane", "review_pass", "context_sha256",
                     "required_jobs", "escalated", "staged"}
PRD_SCOPE = {"kind": "prd", "refs": ["00002"]}


def assert_staged(case, result: dict, *, lane: str, cycle: int, seq: int,
                  review_pass: str, escalated: bool, roster: list[str]) -> tuple[dict, dict]:
    """The result and the committed `review.stage` agree on the round and roster."""
    state = case.state()
    stage = state["workflow"]["review"]["stage"]
    assert set(result) == STAGE_RESULT_KEYS
    assert {key: result[key] for key in ("cycle", "seq", "lane", "review_pass",
                                         "escalated", "staged")} == {
        "cycle": cycle, "seq": seq, "lane": lane, "review_pass": review_pass,
        "escalated": escalated, "staged": True}
    key = "required_reviewer_jobs" if review_pass == "initial" else "delta_reviewer_jobs"
    assert set(result["required_jobs"]) == set(LANES[lane][key])
    resolved = stage["context"]["resolved_roster"]
    assert {row["job_id"]: row["role_id"] for row in resolved} == {
        job: ROLES[job] for job in roster}
    if review_pass == "initial":
        assert {row["job_id"]: row["required"] for row in resolved} == {
            job: job in LANES[lane][key] for job in roster}
    assert result["context_sha256"] == stage["context_sha256"]
    assert stage["context_sha256"] == evidence_shapes.digest(stage["context"])
    assert {key: stage[key] for key in ("seq", "cycle", "lane", "review_pass", "closed")} == {
        "seq": seq, "cycle": cycle, "lane": lane, "review_pass": review_pass, "closed": False}
    assert [row["job_id"] for row in stage["context"]["resolved_roster"]] == roster
    assert (stage["context"]["lane"], stage["context"]["review_pass"]) == (lane, review_pass)
    assert state["workflow"]["work"]["stage_seq"] == seq
    return state, stage


def assert_bindings(case, stage: dict, payload: dict, *, base: str, head: str,
                    scope: dict, prior: str | None, engine: str) -> None:
    context = stage["context"]
    prd_bytes = (case.root / PRD_ROOT / "wip" / PRD).read_bytes()
    assert context["source_bindings"] == {
        "prd_sha256": hashlib.sha256(prd_bytes).hexdigest(), "base_sha": base,
        "head_sha": head, "tree_sha": git(case.root, "rev-parse", f"{head}^{{tree}}"),
        "scope": scope,
        "allowed_input_manifest_sha256": payload["allowed_inputs"]["manifest_sha256"],
        "prior_evidence_sha256": prior}
    assert context["allowed_inputs"] == payload["allowed_inputs"]
    assert (context["execution_profile"], context["consensus_engine"],
            context["policy_digest"]) == (PROFILE, engine, POLICY["policy_digest"])
    assert context["session_identities"] == {
        "builder_session_refs": sorted(payload["builder_session_refs"]),
        "independent_contexts_required": True}


def assert_review_jobs(state: dict, stage: dict, per_job: dict[str, list[str]]) -> None:
    """One unclaimed controller row `review-s<seq>-<J>-a1` per roster job J."""
    seq = stage["seq"]
    assert stage["jobs"] == {job: [f"review-s{seq}-{job}-a1"] for job in per_job}
    rows = {row["spec"]["job_id"]: row for row in state["workflow"]["jobs"]}
    for job, refs in per_job.items():
        row = rows[f"review-s{seq}-{job}-a1"]
        assert row["spec"] == {
            "job_id": f"review-s{seq}-{job}-a1", "role": "reviewer", "depends_on": [],
            "input_digests": [evidence_shapes.digest(sorted(refs))],
            "isolation": "fresh-session", "tier": "policy", "effort": "high",
            "source_digest": stage["context_sha256"],
            "resource_digest": POLICY["policy_digest"],
            "permitted_operations": ["job.record_exit"]}
        assert (row["claimed_by"], row["exit_fact"]) == (None, None)


class ReviewStageCLITest(OwnerCLITest):
    """A git project whose PRD reaches phase review under a build owner."""

    lane = "full"
    prd_text = ""

    def setUp(self) -> None:
        super().setUp()
        for name in ("backlog", "wip", "hold", "done"):
            (self.root / PRD_ROOT / name).mkdir(parents=True)
        (self.root / PRD_ROOT / "backlog" / PRD).write_text(self.prd_text)
        (self.root / ".gitignore").write_text(".autopilot/\n")
        git(self.root, "init", "-q", "-b", "master")
        self.commit("entry base")
        self.entry = self.head()
        _, _, self.operator = self.bootstrap()
        self.owner = self.acquire_owner("session-build")

    def head(self) -> str:
        return git(self.root, "rev-parse", "HEAD")

    def commit(self, message: str, files: dict[str, str] | None = None) -> str:
        for name, text in (files or {}).items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", message)
        return self.head()

    def call(self, actor: Path, name: str, payload: dict) -> dict:
        request = self.request(actor, name, f"{name}-{self.state()['revision']}", payload)
        response = self.response(self.apply(request, actor))
        self.assertTrue(response["ok"], f"{name} failed during setup: {response}")
        return response

    def acquire_owner(self, session: str) -> Path:
        result = self.call(self.operator, "owner.acquire",
                           {"mode": "manual", "native_session_id": session})["result"]
        self.operator = Path(result["operator_actor_file"])
        return Path(result["actor_file"])

    def swap_owner(self, session: str) -> None:
        """Release the current lease, then acquire a new one for `session`."""
        result = self.call(self.owner, "owner.release", {})["result"]
        self.operator = Path(result["operator_actor_file"])
        self.owner = self.acquire_owner(session)

    def reach_review(self, *, handoff: bool = True, implementor: str | None = None) -> None:
        """Build one task and hand off to review; `handoff=False` stops in build.
        `implementor` records one completed task attempt by that implementor."""
        self.call(self.owner, "prd.enter", {"prds": [PRD]})
        self.call(self.owner, "policy.bind", {"lane": self.lane, "reason": REASONS[self.lane]})
        self.call(self.owner, "task.replace", {"tasks": [{"id": "a", "subject": "work",
                                                          "status": "pending",
                                                          "depends_on": []}],
                                               "allow_expansion": False})
        self.call(self.owner, "task.start", {"id": "a"})
        if implementor is not None:
            self.call(self.owner, "task.attempt", {"id": "a", "implementor": implementor,
                                                   "outcome": "completed"})
        self.call(self.owner, "task.finish", {"id": "a", "outcome": "completed"})
        self.commit("build", {BUILD_FILES[self.lane]: "VALUE = 1\n"})
        if handoff:
            self.handoff()

    def handoff(self) -> None:
        self.call(self.owner, "phase.handoff", {"phase": "build", "next_phase": "review",
                                                "outcome": "tasks_done"})

    def cards(self) -> list[str]:
        return self.state()["workflow"]["work"]["code_lane"]["cards"]

    def grants(self, roster: list[str], lane: str, base: str, head: str,
               prior: str | None = None) -> dict[str, list[str]]:
        """The exact per-job input set the design computes for each roster job."""
        excluded = exclusions(lane)
        per_job = {}
        for job in roster:
            refs = {PRD_REF}
            if "diff" not in excluded.get(job, set()):
                refs.add(f"diff:{base}..{head}")
            if lane == "fast-track":
                refs |= {f"card:{ref}" for ref in self.cards()}
            if prior is not None and "sibling-findings" not in excluded.get(job, set()):
                refs.add(f"sibling-findings:{prior}")
            per_job[job] = sorted(refs)
        return per_job

    def payload(self, per_job: dict[str, list[str]],
                builders: tuple[str, ...] = ("builder-alpha",)) -> dict:
        return {"execution_profile": PROFILE, "allowed_inputs": allowed_inputs(per_job),
                "builder_session_refs": list(builders)}

    def stage_request(self, actor: Path, payload: dict) -> dict:
        revision = self.state()["revision"]
        return self.request(actor, "review.record_stage",
                            f"review.record_stage-{revision}-{self.serial}", payload)

    def stage(self, actor: Path, payload: dict, prefix: list[str] | None = None) -> dict:
        request = self.stage_request(actor, payload)
        response = self.response(self.apply(request, actor, prefix=prefix),
                                 revision=request["expected_revision"] + 1)
        self.assertTrue(response["ok"])
        return response["result"]

    def refuse(self, actor: Path, payload: dict, rules: set[str],
               prefix: list[str] | None = None) -> None:
        """The stage is refused under one of `rules` and nothing is committed."""
        request = self.stage_request(actor, payload)
        before = tree(private_path(self.root))
        completed = self.apply(request, actor, prefix=prefix)
        self.response(completed, "rejected_evidence", revision=request["expected_revision"])
        stderr = completed.stderr.decode(errors="replace")
        self.assertTrue(any(re.search(rf"^refused: {re.escape(rule)}$", stderr, re.M)
                            for rule in rules), f"expected one of {rules}: {stderr}")
        self.assertTrue(tree(private_path(self.root)) == before,
                        "a refused stage changed private evidence")

    def refuse_unnamed(self, actor: Path, payload: dict) -> None:
        """The stage is refused (`rejected_evidence`, the design names no rule)
        and nothing is committed."""
        request = self.stage_request(actor, payload)
        before = tree(private_path(self.root))
        self.response(self.apply(request, actor), "rejected_evidence",
                      revision=request["expected_revision"])
        self.assertTrue(tree(private_path(self.root)) == before,
                        "a refused stage changed private evidence")

    def refuse_wrong_base(self, roster: list[str], lane: str) -> None:
        """Initial grants whose diff base is not work.start_commit are refused."""
        head = self.head()
        self.assertNotEqual(head, self.entry)
        self.refuse(self.owner, self.payload(self.grants(roster, lane, head, head)),
                    WRONG_BASE_RULES)
        self.assertIsNone(self.state()["workflow"]["review"].get("stage"))

    def roster_limit_prefix(self, limit: int) -> list[str]:
        return [sys.executable, "-c", ROSTER_LIMIT_SCRIPT, str(MAIN), str(limit)]

    def apply_moving_head(self, payload: dict) -> dict:
        request = self.stage_request(self.owner, payload)
        prefix = [sys.executable, "-c", MOVE_HEAD_SCRIPT, str(MAIN), str(self.root)]
        before = tree(private_path(self.root))
        completed = self.apply(request, self.owner, prefix=prefix)
        self.assertEqual(completed.returncode, 1, completed.stderr.decode(errors="replace"))
        response = strict_json(completed.stdout)
        self.assertIs(response["ok"], False)
        self.assertRegex(completed.stderr.decode(errors="replace"), r"(?m)^refused: [a-z_]+$")
        self.assertTrue(tree(private_path(self.root)) == before,
                        "a refused stage changed private evidence")
        return response

    def coordinator(self, session: str) -> dict:
        value = credential(self.owner)
        return {"actor_id": value["actor_id"], "lease_epoch": value["lease_epoch"],
                "native_session_id": session}

    def seed_rework_close(self, evidence_sha256: str) -> None:
        """Close the open cycle-1 stage with outcome `rework` at the current HEAD
        (the close-row shape `review.close` appends), and open cycle 2."""
        state = self.state()
        review, work = state["workflow"]["review"], state["workflow"]["work"]
        stage = review["stage"]
        head = self.head()
        review["closes"] = [{
            "seq": stage["seq"], "revision": state["revision"], "generation": 0,
            "cycle": 1, "lane": stage["lane"], "outcome": "rework",
            "proof": "claimant-reported", "evidence_sha256": evidence_sha256,
            "context_sha256": stage["context_sha256"], "prd_sha256": work["prd_sha256"],
            "head_sha": head, "tree_sha": git(self.root, "rev-parse", f"{head}^{{tree}}"),
            "verification_revision": None,
            "results": [{"job_ref": job, "attempt": 1, "outcome": "completed",
                         "native_session_ref": f"reviewer-{job}"}
                        for job in sorted(stage["jobs"])],
            "custody_op_id": None}]
        review["stage"] = {**stage, "closed": True}
        review["cycle"] = 2
        review["reviewer_sessions"] = [f"reviewer-{job}" for job in sorted(stage["jobs"])]
        self.seed(state)

    def seed_build_row(self, outcome: str) -> None:
        """A verification row for the current HEAD with the given suite outcome."""
        self.seed_build_rows([(self.head(), outcome)])

    def seed_build_rows(self, rows: list[tuple[str, str]]) -> None:
        """Verification rows, oldest first, one per (commit, suite outcome)."""
        state = self.state()
        state["workflow"]["verification"] = [{
            "code_identity": commit, "ran_at": commit, "reused": False,
            "argv": ["make", "test"], "exit_code": int(outcome == "failed"),
            "raw_exit_code": int(outcome == "failed"), "summary": None,
            "output_path": "docs/dev/tmp/verification.log",
            "output_sha256": hashlib.sha256(outcome.encode()).hexdigest(),
            "outcome": outcome, "proof": "controller-run", "revision": state["revision"]}
            for commit, outcome in rows]
        self.seed(state)

    def seed_work(self, **fields: object) -> None:
        state = self.state()
        state["workflow"]["work"].update(fields)
        self.seed(state)
