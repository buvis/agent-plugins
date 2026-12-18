"""Verification evidence: verification.record, accepted, current_row and verification_holds."""

from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path

import pytest
from test_controller_evidence_tree import (
    SCRATCH,
    STORE,
    commit,
    deadline,
    git,
    make_repo,
    write,
)

KIND = "verification-artifact-v1"
ARGV = ["pytest", "-q"]
GREEN = {"passed": 3, "failed": 0, "skipped": 1, "exit_code": 0}
GREEN_LOG = b"collected 4 items\nPASS 3 FAIL 0 SKIP 1 EXIT 0\n"
ROW_KEYS = {"code_identity", "ran_at", "reused", "argv", "exit_code", "raw_exit_code", "summary",
            "output_path", "output_sha256", "outcome", "proof", "revision"}


@pytest.fixture
def verification():
    from autopilot_state import verification as module
    return module


def row(job_id, *, exit_fact=None):
    return {"spec": {"job_id": job_id}, "claimed_by": None,
            "claim_epoch": None, "exit_fact": exit_fact}


def make_workflow(**overrides):
    base = {"work": {"phase": "review", "lane": "solo",
                     "prd": "00020-x.md", "prd_sha256": "a" * 64,
                     "gate_argv": None},
            "review": {"generation": 0, "cycle": 1, "closes": []},
            "verification": [], "jobs": [], "custody": []}
    base.update(overrides)
    return base


def work(**overrides):
    base = {"phase": "review", "lane": "solo", "prd": "00020-x.md", "prd_sha256": "a" * 64,
            "gate_argv": None}
    base.update(overrides)
    return base


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_bench(path: Path) -> Path:
    """A repo whose scratch dir (artifacts and logs) is ignored, so it stays clean."""
    return make_repo(path, {".gitignore": f"{SCRATCH}/\n", "README.md": "r\n",
                            "lib/a.py": "a = 1\n", f"{STORE}/a.md": "1\n"})


def head(repo: Path) -> str:
    return git(repo, "rev-parse", "HEAD")


def put(repo: Path, rel: str, data: bytes) -> dict:
    target = repo / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return {"path": rel, "sha256": sha(data)}


def log_ref(repo: Path, data: bytes = GREEN_LOG, name: str = "run.log") -> dict:
    return put(repo, f"{SCRATCH}/{name}", data)


def doc(head_sha: str, log: dict, **overrides) -> dict:
    base = {"schema_version": 1, "kind": KIND, "argv": list(ARGV), "head_sha": head_sha,
            "exit_code": 0, "summary": dict(GREEN), "timed_out": False,
            "output_limit_exceeded": False, "dirty_paths": [], "head_moved": False,
            "log": log, "reusable": True}
    base.update(overrides)
    return base


def payload(repo: Path, document: dict, name: str = "artifact.json") -> dict:
    return {"artifact": put(repo, f"{SCRATCH}/{name}", json.dumps(document).encode())}


def green(repo: Path, name: str = "artifact.json", **overrides) -> dict:
    return payload(repo, doc(head(repo), log_ref(repo), **overrides), name)


def failed(repo: Path, name: str = "failed.json", **overrides) -> dict:
    log = log_ref(repo, b"E assert 1 == 2\n", name + ".log")
    fields = {"exit_code": 1, "summary": None, "reusable": False} | overrides
    return payload(repo, doc(head(repo), log, **fields), name)


def record(verification, workflow: dict, pay: dict, repo: Path) -> tuple[dict, dict]:
    return verification.record(workflow, pay, str(repo), deadline=deadline())


def refusal(verification, workflow: dict, pay: dict, repo: Path) -> str | None:
    """The refusal rule, after checking record() left its input untouched."""
    snapshot = copy.deepcopy(workflow)
    with pytest.raises(verification.VerificationRefused) as caught:
        record(verification, workflow, pay, repo)
    assert workflow == snapshot
    return caught.value.rule


# -- record: active PRD, artifact location and bytes ---------------------------------


def test_verification_refused_is_an_exception_carrying_its_rule(verification):
    for rule in ("unproven_green", "gate_changed", None):
        refused = verification.VerificationRefused(rule)
        assert isinstance(refused, Exception)
        assert refused.rule == rule


def test_stale_prd_same_policy_rejected(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    pay = green(repo)
    for stale in (make_workflow(work=None),
                  make_workflow(work=work(phase="done", gate_argv=list(ARGV))),
                  make_workflow(work=work(phase="reviewed", gate_argv=list(ARGV)))):
        assert refusal(verification, stale, pay, repo) is None
    # only build and review are active: any other phase is refused, not a denylist
    for phase in ("planning", "abandoned", "Build", ""):
        stale = make_workflow(work=work(phase=phase, gate_argv=list(ARGV)))
        assert refusal(verification, stale, pay, repo) is None
    for active in ("build", "review"):
        workflow = make_workflow(work=work(phase=active, gate_argv=list(ARGV)))
        new, result = record(verification, workflow, pay, repo)
        assert result["outcome"] == "passed"
        assert len(new["verification"]) == 1


def test_evidence_cannot_choose_context(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    document = json.dumps(doc(head(repo), log_ref(repo))).encode()
    outside = tmp_path / "outside.json"
    outside.write_bytes(document)
    for path in ("../outside.json", str(outside), f"{SCRATCH}/../../../../outside.json"):
        pay = {"artifact": {"path": path, "sha256": sha(document)}}
        assert refusal(verification, make_workflow(), pay, repo) == "invalid_artifact"
    inside = {"artifact": put(repo, f"{SCRATCH}/inside.json", document)}
    new, result = record(verification, make_workflow(), inside, repo)
    assert result["outcome"] == "passed"
    assert new["verification"][0]["code_identity"] == head(repo)
    # the log path the artifact names gets the same containment check
    (tmp_path / "outside.log").write_bytes(GREEN_LOG)
    for index, path in enumerate(("../outside.log", str(tmp_path / "outside.log"),
                                  f"{SCRATCH}/../../../../outside.log")):
        log = {"path": path, "sha256": sha(GREEN_LOG)}
        pay = payload(repo, doc(head(repo), log), f"outlog{index}.json")
        assert refusal(verification, make_workflow(), pay, repo) == "invalid_artifact"


def test_blind_input_rejected(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    real = green(repo, "real.json")
    other = failed(repo, "other.json")
    # the caller claims the hash of a different, valid artifact it never ran
    blind = {"artifact": {"path": real["artifact"]["path"],
                          "sha256": other["artifact"]["sha256"]}}
    assert refusal(verification, make_workflow(), blind, repo) == "artifact_bytes_mismatch"
    _new, result = record(verification, make_workflow(), real, repo)
    assert result["outcome"] == "passed"


def test_artifact_bytes_mismatch_rejected(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    pay = green(repo)
    good = pay["artifact"]["sha256"]
    near = good[:-1] + ("0" if good[-1] != "0" else "1")
    for declared in ("0" * 64, near, good[::-1]):
        bad = {"artifact": {"path": pay["artifact"]["path"], "sha256": declared}}
        assert refusal(verification, make_workflow(), bad, repo) == "artifact_bytes_mismatch"
    # the log bytes must match the hash the artifact names for them
    log = log_ref(repo, GREEN_LOG, "tampered.log")
    (repo / log["path"]).write_bytes(GREEN_LOG + b"extra\n")
    tampered = payload(repo, doc(head(repo), log), "tampered.json")
    assert refusal(verification, make_workflow(), tampered, repo) == "artifact_bytes_mismatch"


def test_fifo_artifact_path_refused(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    fifo = repo / SCRATCH / "fifo.json"
    fifo.parent.mkdir(parents=True, exist_ok=True)
    os.mkfifo(fifo)
    pay = {"artifact": {"path": f"{SCRATCH}/fifo.json", "sha256": sha(b"")}}
    assert refusal(verification, make_workflow(), pay, repo) == "invalid_artifact"
    # a FIFO in the log path the artifact names is refused the same way
    os.mkfifo(repo / SCRATCH / "fifo.log")
    log = {"path": f"{SCRATCH}/fifo.log", "sha256": sha(b"")}
    fifo_log = payload(repo, doc(head(repo), log), "fifolog.json")
    assert refusal(verification, make_workflow(), fifo_log, repo) == "invalid_artifact"
    _new, result = record(verification, make_workflow(), green(repo, "plain.json"), repo)
    assert result["outcome"] == "passed"


def test_symlink_swap_artifact_path_refused(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    pay = green(repo)
    target = repo / pay["artifact"]["path"]
    _new, result = record(verification, make_workflow(), pay, repo)
    assert result["outcome"] == "passed"
    # swap the same bytes in behind a symlink, once out of the repo, once inside it
    for name, holder in (("outside.json", tmp_path), ("held.json", repo / SCRATCH)):
        (holder / name).write_bytes(target.read_bytes())
        target.unlink()
        os.symlink(holder / name, target)
        assert refusal(verification, make_workflow(), pay, repo) == "invalid_artifact"
        target.unlink()
        target.write_bytes((holder / name).read_bytes())
    # the same swap behind the log path the artifact names
    log = log_ref(repo, GREEN_LOG, "swapped.log")
    log_target = repo / log["path"]
    swapped = payload(repo, doc(head(repo), log), "swapped.json")
    for name, holder in (("outside.log", tmp_path), ("held.log", repo / SCRATCH)):
        (holder / name).write_bytes(GREEN_LOG)
        log_target.unlink()
        os.symlink(holder / name, log_target)
        assert refusal(verification, make_workflow(), swapped, repo) == "invalid_artifact"
        log_target.unlink()
        log_target.write_bytes(GREEN_LOG)
    _new, result = record(verification, make_workflow(), swapped, repo)
    assert result["outcome"] == "passed"


def test_malformed_artifact_refused(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    log, now = log_ref(repo), head(repo)
    bad = [doc(now, log, kind="verification-artifact-v2"), doc(now, log, schema_version=2),
           doc(now, log, argv=[]), doc(now, log, argv=["pytest", 7]), doc(now, log, argv="pytest"),
           doc(now, log, argv=["x"] * 65), doc(now, log, argv=["é" * 2049]),
           doc(now, log, argv=["é" * 2048 + "a"]), doc(now, log, argv=["a" * 4000] * 5),
           doc(now, log, argv=["b" * 4096] * 4 + ["c"]),
           doc(now, log, argv=["b" * 4096] * 3 + ["é" * 2048, "c"]),
           doc(now, log, extra=1),
           # helper field types: a truthy string is not a bool, "0" is not an int
           doc(now, log, timed_out="no"), doc(now, log, exit_code="0"),
           doc(now, log, dirty_paths="x"), doc(now, log) | {"head_sha": 7},
           doc(now, log, summary=[]), doc(now, log, reusable=1)]
    missing = doc(now, log)
    del missing["reusable"]
    for index, document in enumerate([*bad, missing]):
        pay = payload(repo, document, f"bad{index}.json")
        assert refusal(verification, make_workflow(), pay, repo) == "invalid_artifact"
    garbage = {"artifact": put(repo, f"{SCRATCH}/garbage.json", b"{not json")}
    assert refusal(verification, make_workflow(), garbage, repo) == "invalid_artifact"
    for index, argv in enumerate((["x"] * 64, ["é" * 2048], ["b" * 4096] * 4)):
        pay = failed(repo, f"edge{index}.json", argv=argv)
        new, result = record(verification, make_workflow(), pay, repo)
        assert (result["outcome"], new["verification"][0]["argv"]) == ("failed", argv)


def test_incomplete_run_refused(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    for index, fields in enumerate(({"head_moved": True}, {"dirty_paths": ["lib/a.py"]},
                                    {"dirty_paths": ["lib/a.py", "lib/b.py"]})):
        pay = green(repo, f"incomplete{index}.json", **fields)
        assert refusal(verification, make_workflow(), pay, repo) == "incomplete_run"
    _new, result = record(verification, make_workflow(), green(repo), repo)
    assert result["outcome"] == "passed"


# -- record: command and code binding ------------------------------------------------


def test_changed_gate_command_refused(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    workflow = make_workflow(work={k: v for k, v in work().items() if k != "gate_argv"})
    first, _result = record(verification, workflow, green(repo), repo)
    assert first["work"]["gate_argv"] == ARGV
    assert "gate_argv" not in workflow["work"]
    for index, argv in enumerate((["pytest", "-q", "-x"], ["pytest"], ["pytest", "-qq"],
                                  ["python", "-q"], ["pytest -q"])):
        pay = green(repo, f"changed{index}.json", argv=argv)
        assert refusal(verification, first, pay, repo) == "gate_changed"
    second, result = record(verification, first, green(repo, "same.json"), repo)
    assert result["outcome"] == "passed"
    assert second["work"]["gate_argv"] == ARGV
    assert [r["revision"] for r in second["verification"]] == [0, 1]
    # argument boundaries count: the same joined string is a different command
    spaced = make_workflow(work=work(gate_argv=["pytest", "-q "]))
    pay = green(repo, "boundary.json", argv=["pytest", "-q", ""])
    assert refusal(verification, spaced, pay, repo) == "gate_changed"


def test_first_record_sets_gate_from_the_artifact(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    for argv in (["pytest", "-q"], ["make", "check", "FAST=1"]):
        pay = green(repo, f"{argv[0]}.json", argv=argv)
        new, _result = record(verification, make_workflow(), pay, repo)
        assert new["work"]["gate_argv"] == argv
        assert new["verification"][0]["argv"] == argv


def test_stale_code_rejected(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    old = head(repo)
    write(repo, {"lib/a.py": "a = 2\n"})
    now = commit(repo, "product change")
    log = log_ref(repo)
    stale = payload(repo, doc(old, log), "stale.json")
    unknown = payload(repo, doc("0" * 40, log), "unknown.json")
    for gate in (None, list(ARGV)):
        for pay in (stale, unknown):
            assert refusal(verification, make_workflow(work=work(gate_argv=gate)), pay,
                           repo) == "not_current_code"
    current = payload(repo, doc(now, log), "current.json")
    _new, result = record(verification, make_workflow(), current, repo)
    assert (result["code_identity"], result["reused"]) == (now, False)
    write(repo, {f"{STORE}/scratch.md": "store dirt\n"})
    _new, result = record(verification, make_workflow(), current, repo)
    assert result["outcome"] == "passed"
    write(repo, {"lib/new.py": "dirt\n"})
    assert refusal(verification, make_workflow(), current, repo) == "not_current_code"


def test_first_record_cannot_reuse(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    ran_at = head(repo)
    log = log_ref(repo)
    write(repo, {f"{STORE}/a.md": "2\n"})
    now = commit(repo, "store-only change")
    pay = payload(repo, doc(ran_at, log, reusable=True), "reusable.json")
    assert refusal(verification, make_workflow(), pay, repo) == "not_current_code"
    gated = make_workflow(work=work(gate_argv=list(ARGV)))
    new, result = record(verification, gated, pay, repo)
    assert result == {"code_identity": now, "outcome": "passed", "reused": True,
                      "escalated": False}
    assert (new["verification"][0]["ran_at"], new["verification"][0]["reused"]) == (ran_at, True)
    assert new["verification"][0]["code_identity"] == now
    # reuse needs a reusable-shaped run, not only a store-only diff
    unshaped = payload(repo, doc(ran_at, log, reusable=False), "unshaped.json")
    assert refusal(verification, gated, unshaped, repo) == "not_current_code"


# -- record: outcome ------------------------------------------------------------------


def test_nonzero_exit_without_summary_records_failed(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    summary = {"passed": 1, "failed": 2, "skipped": 0, "exit_code": 2}
    for exit_code, summ in ((1, None), (2, summary)):
        pay = failed(repo, f"exit{exit_code}.json", exit_code=exit_code, summary=summ)
        new, result = record(verification, make_workflow(), pay, repo)
        written = new["verification"][0]
        assert result["outcome"] == written["outcome"] == "failed"
        assert (written["exit_code"], written["raw_exit_code"]) == (exit_code, exit_code)
        assert written["summary"] == summ


def test_zero_exit_without_summary_refused(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    red = {"passed": 2, "failed": 1, "skipped": 0, "exit_code": 0}
    nonzero = {"passed": 3, "failed": 0, "skipped": 1, "exit_code": 1}
    cases = ({"summary": None}, {"summary": red}, {"summary": nonzero}, {"reusable": False})
    for index, fields in enumerate(cases):
        pay = green(repo, f"unproven{index}.json", **fields)
        assert refusal(verification, make_workflow(), pay, repo) == "unproven_green"
    _new, result = record(verification, make_workflow(), green(repo), repo)
    assert result["outcome"] == "passed"


def proven(verification, repo: Path, log: bytes, summary: dict, name: str) -> str | None:
    """None when a zero-exit run over these log bytes records passed, else the refusal."""
    pay = payload(repo, doc(head(repo), log_ref(repo, log, name + ".log"), summary=summary),
                  name + ".json")
    try:
        _new, result = record(verification, make_workflow(), pay, repo)
    except verification.VerificationRefused as refused:
        return refused.rule
    assert result["outcome"] == "passed"
    return None


def test_empty_log_with_summary_refused(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    one = {"passed": 1, "failed": 0, "skipped": 0, "exit_code": 0}
    assert proven(verification, repo, b"", one, "empty") == "unproven_green"
    assert proven(verification, repo, b"PASS 1 FAIL 0 SKIP 0 EXIT 0\n", one, "full") is None


def test_one_byte_log_with_summary_refused(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    one = {"passed": 1, "failed": 0, "skipped": 0, "exit_code": 0}
    for index, byte in enumerate((b"x", b"\n", b"1")):
        assert proven(verification, repo, byte, one, f"byte{index}") == "unproven_green"


def test_summary_with_interleaved_stderr(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    one = {"passed": 1, "failed": 0, "skipped": 0, "exit_code": 0}
    noisy = b"some stderr line\nPASS 1 FAIL 0 SKIP 0 EXIT 0\nmore stderr\n"
    assert proven(verification, repo, noisy, one, "noisy") is None
    assert proven(verification, repo, b"PASS 0001 FAIL 0 SKIP 0 EXIT 0", one, "padded") is None
    assert proven(verification, repo, GREEN_LOG, GREEN, "green") is None
    nears = (b"PASS 11 FAIL 0 SKIP 0 EXIT 0\n", b"PASS 1 FAIL 0 SKIP 0 EXIT 07\n",
             b"PASS 1 FAIL 0 SKIP 1 EXIT 0\n", b"PASS 1 FAIL 0 SKIP 0\n",
             b"PASS 3 FAIL 0 SKIP 1 EXIT 0\n", b"PASS 1 FAIL 9 SKIP 0 EXIT 0\n")
    for index, near in enumerate(nears):
        rule = proven(verification, repo, b"noise\n" + near, one, f"near{index}")
        assert rule == "unproven_green"


def test_timed_out_or_truncated_run_records_failed_at_current_code(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    old, log = head(repo), log_ref(repo, b"partial\n", "cut.log")
    write(repo, {f"{STORE}/a.md": "2\n"})
    now = commit(repo, "store-only change")
    gated = make_workflow(work=work(gate_argv=list(ARGV)))
    cases = (({"timed_out": True}, 124), ({"output_limit_exceeded": True}, 125),
             ({"timed_out": True, "output_limit_exceeded": True}, 124))
    for index, (fields, code) in enumerate(cases):
        fields = fields | {"exit_code": None, "summary": None}
        pay = payload(repo, doc(now, log, **fields), f"cut{index}.json")
        new, result = record(verification, gated, pay, repo)
        written = new["verification"][0]
        assert (result["outcome"], written["outcome"]) == ("failed", "failed")
        assert (written["exit_code"], written["raw_exit_code"]) == (code, None)
        assert written["code_identity"] == now
        stale = payload(repo, doc(old, log, **fields), f"stale{index}.json")
        assert refusal(verification, gated, stale, repo) == "not_current_code"


# -- record: effect -------------------------------------------------------------------


def test_every_row_caller_reported(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    first_head = head(repo)
    red = failed(repo)
    start = make_workflow(work=work(phase="build"))
    first, result = record(verification, start, red, repo)
    assert start["verification"] == [] and start["work"]["gate_argv"] is None
    assert result == {"code_identity": first_head, "outcome": "failed", "reused": False,
                      "escalated": False}
    assert first["verification"] == [{
        "code_identity": first_head, "ran_at": first_head, "reused": False, "argv": ARGV,
        "exit_code": 1, "raw_exit_code": 1, "summary": None,
        "output_path": f"{SCRATCH}/failed.json.log", "output_sha256": sha(b"E assert 1 == 2\n"),
        "outcome": "failed", "proof": "caller-reported", "revision": 0}]
    write(repo, {f"{STORE}/a.md": "2\n"})
    second_head = commit(repo, "store-only change")
    second, result = record(verification, first, green(repo), repo)
    assert len(first["verification"]) == 1
    assert result == {"code_identity": second_head, "outcome": "passed", "reused": False,
                      "escalated": False}
    rows = second["verification"]
    assert [set(r) for r in rows] == [ROW_KEYS, ROW_KEYS]
    assert [r["proof"] for r in rows] == ["caller-reported", "caller-reported"]
    assert [r["revision"] for r in rows] == [0, 1]
    assert [r["code_identity"] for r in rows] == [first_head, second_head]
    assert rows[1]["summary"] == GREEN
    assert (rows[1]["output_path"], rows[1]["output_sha256"]) == (f"{SCRATCH}/run.log",
                                                                  sha(GREEN_LOG))


def test_failed_solo_review_record_flags_escalation(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    cases = ((("solo", "review"), True), (("full", "review"), False),
             (("fast-track", "review"), False), (("solo", "build"), False))
    for (lane, phase), escalated in cases:
        workflow = make_workflow(work=work(lane=lane, phase=phase))
        new, result = record(verification, workflow, failed(repo), repo)
        assert result["escalated"] is escalated
        assert new["work"]["lane"] == lane
    _new, result = record(verification, make_workflow(), green(repo), repo)
    assert (result["outcome"], result["escalated"]) == ("passed", False)


# -- current_row and verification_holds ----------------------------------------------


def vrow(revision: int, outcome: str, code: str) -> dict:
    return {"revision": revision, "outcome": outcome, "code_identity": code}


def test_current_row_is_the_last_verification_row(verification):
    first, second = vrow(0, "failed", "1" * 40), vrow(1, "passed", "2" * 40)
    assert verification.current_row(make_workflow(verification=[])) is None
    assert verification.current_row(make_workflow(verification=[first])) == first
    assert verification.current_row(make_workflow(verification=[first, second])) == second


def test_verification_holds_binds_the_close_revision(verification):
    code, other = "1" * 40, "2" * 40
    rows = [vrow(0, "failed", other), vrow(1, "passed", code)]
    holds = verification.verification_holds
    close = {"head_sha": code, "verification_revision": 1}
    assert holds(make_workflow(verification=rows), close) is None
    for revision in (2, 5):
        close = {"head_sha": code, "verification_revision": revision}
        assert holds(make_workflow(verification=[vrow(0, "failed", other),
                                                 vrow(1, "failed", other)]),
                     close) == "verification_changed"
    assert holds(make_workflow(verification=[]),
                 {"head_sha": code, "verification_revision": 0}) == "verification_changed"
    bound = {"head_sha": code, "verification_revision": 0}
    # a later passed row on other code replaces the row the close bound
    assert holds(make_workflow(verification=[vrow(0, "passed", code),
                                             vrow(1, "passed", other)]),
                 bound) == "verification_changed"
    # the newest row is still the bound revision R: it holds whatever its code or outcome
    for newest in (vrow(0, "passed", other), vrow(0, "failed", other)):
        assert holds(make_workflow(verification=[newest]), bound) is None
    # or a later row is passed at the close's head_sha
    assert holds(make_workflow(verification=[vrow(0, "passed", other),
                                             vrow(1, "passed", code)]), bound) is None


def test_verification_holds_for_a_not_applicable_close_only_without_rows(verification):
    close = {"head_sha": "1" * 40, "verification_revision": None}
    holds = verification.verification_holds
    assert holds(make_workflow(verification=[]), close) is None
    for rows in ([vrow(0, "passed", "1" * 40)], [vrow(0, "failed", "2" * 40)],
                 [vrow(0, "failed", "2" * 40), vrow(1, "passed", "1" * 40)]):
        assert holds(make_workflow(verification=rows), close) == "verification_changed"


# -- accepted -------------------------------------------------------------------------


def close_row(code: str, **overrides) -> dict:
    base = {"seq": 0, "generation": 0, "cycle": 1, "lane": "solo", "outcome": "converged",
            "head_sha": code, "prd_sha256": "a" * 64, "verification_revision": 0}
    base.update(overrides)
    return base


def accepting(repo: Path, **overrides) -> dict:
    """A settled, converged solo round whose close binds the passed row at HEAD."""
    code = head(repo)
    base = make_workflow(
        review={"generation": 0, "cycle": 1, "closes": [close_row(code)],
                "reviewer_sessions": ["sess-r1", "sess-r2"]},
        verification=[vrow(0, "passed", code)],
        jobs=[row("task-1", exit_fact={"outcome": "exited", "native_session_id": "sess-b1"}),
              row("review-s1-blake-a1",
                  exit_fact={"outcome": "exited", "native_session_id": "sess-r9"})])
    base.update(overrides)
    return base


def accepted(verification, workflow: dict, repo: Path) -> str | None:
    return verification.accepted(workflow, str(repo), deadline=deadline())


def test_accepted_holds_for_a_settled_converged_round(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    workflow = accepting(repo)
    assert accepted(verification, workflow, repo) is None
    code = head(repo)
    others = [close_row(code, cycle=0, seq=0), close_row(code, lane="full", seq=1),
              close_row(code, generation=1, outcome="blocked", seq=2)]
    workflow["review"]["closes"] = [*others, close_row(code, seq=3)]
    assert accepted(verification, workflow, repo) is None
    workflow["review"]["closes"] = [close_row(code, seq=3), *others]
    assert accepted(verification, workflow, repo) is None


def test_accepted_not_converged(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    code = head(repo)
    for closes in ([], [close_row(code, outcome="blocked")],
                   [close_row(code, outcome="converged-x")],
                   [close_row(code, cycle=0), close_row(code, generation=1),
                    close_row(code, lane="full")]):
        workflow = accepting(repo)
        workflow["review"]["closes"] = closes
        workflow["work"]["prd_sha256"] = "b" * 64  # not_converged is checked first
        assert accepted(verification, workflow, repo) == "not_converged"


def test_accepted_prd_changed(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    for changed in ("b" * 64, "a" * 63 + "b", "b" + "a" * 63):
        workflow = accepting(repo)
        workflow["work"]["prd_sha256"] = changed
        assert accepted(verification, workflow, repo) == "prd_changed"


def test_accepted_custody_pending(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    pending = {"prd": "00020-x.md", "discharge": None}
    for custody in ([pending], [{"prd": "00019-y.md", "discharge": None}, pending]):
        assert accepted(verification, accepting(repo, custody=custody), repo) == "custody_pending"
    settled = [{"prd": "00020-x.md.bak", "discharge": None}, {"prd": "00020-x", "discharge": None},
               {"prd": "00020-x.md", "discharge": {"op_id": "op-1"}}]
    assert accepted(verification, accepting(repo, custody=settled), repo) is None
    assert accepted(verification, accepting(repo, custody=[]), repo) is None


def test_accepted_code_changed(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    workflow = accepting(repo)
    write(repo, {f"{STORE}/a.md": "2\n"})
    commit(repo, "store-only change")
    assert accepted(verification, workflow, repo) is None
    write(repo, {"lib/new.py": "dirt\n"})
    assert accepted(verification, workflow, repo) == "code_changed"
    commit(repo, "product change")
    assert accepted(verification, workflow, repo) == "code_changed"
    other = make_bench(tmp_path / "other")
    write(other, {"lib/a.py": "a = 3\n"})
    commit(other, "a different product")
    assert accepted(verification, accepting(other), other) is None
    # repo_root reaches the code check: the same workflow fails against another repo
    assert accepted(verification, accepting(repo), other) == "code_changed"


def test_accepted_verification_changed(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    code = head(repo)
    for rows in ([], [vrow(1, "failed", "2" * 40)],
                 [vrow(0, "failed", "2" * 40), vrow(1, "failed", "2" * 40)],
                 [vrow(0, "passed", code), vrow(1, "passed", "2" * 40)]):
        workflow = accepting(repo, verification=rows)
        assert accepted(verification, workflow, repo) == "verification_changed"
    workflow = accepting(repo, verification=[])
    workflow["review"]["closes"] = [close_row(code, verification_revision=None)]
    assert accepted(verification, workflow, repo) is None


def test_accepted_session_conflict(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    for session in ("sess-r1", "sess-r2"):
        workflow = accepting(repo)
        workflow["jobs"][0]["exit_fact"]["native_session_id"] = session
        assert accepted(verification, workflow, repo) == "session_conflict"
    # every builder job is checked, not only the first
    workflow = accepting(repo)
    workflow["jobs"].append(row("task-2", exit_fact={"outcome": "exited",
                                                     "native_session_id": "sess-r1"}))
    assert accepted(verification, workflow, repo) == "session_conflict"
    for session in ("sess-r", "sess-r10", "sess-b2"):
        workflow = accepting(repo)
        workflow["jobs"][0]["exit_fact"]["native_session_id"] = session
        assert accepted(verification, workflow, repo) is None


def test_relabelled_job_blocks_completion(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    workflow = accepting(repo)
    # a caller job relabelled as implementor, planned before the close and still unexited
    workflow["jobs"].append(row("task-1-relabelled"))
    assert accepted(verification, workflow, repo) == "builders_unsettled"
    for job_id in ("task-2", "build-a1", "reviewer-a1", "s1-review-a1"):
        workflow = accepting(repo, jobs=[row(job_id)])
        assert accepted(verification, workflow, repo) == "builders_unsettled"
    # every job is checked, not only the last: an unexited job ahead of exited ones
    first = accepting(repo)
    first["jobs"].insert(0, row("task-1-relabelled"))
    assert accepted(verification, first, repo) == "builders_unsettled"
    # the same plan after no converged close for this round is refused too
    replanned = accepting(repo)
    replanned["jobs"].append(row("task-1-relabelled"))
    replanned["review"]["closes"] = []
    assert accepted(verification, replanned, repo) == "not_converged"
    assert accepted(verification, accepting(repo, jobs=[]), repo) is None


def test_accepted_unexited_review_job_unsettled(verification, tmp_path):
    repo = make_bench(tmp_path / "repo")
    workflow = accepting(repo)
    workflow["jobs"].append(row("review-s1-carl-a1"))
    assert accepted(verification, workflow, repo) == "builders_unsettled"
    workflow["jobs"][-1]["exit_fact"] = {"outcome": "exited", "native_session_id": "sess-r8"}
    assert accepted(verification, workflow, repo) is None
    ahead = accepting(repo)
    ahead["jobs"].insert(0, row("review-s1-carl-a1"))
    assert accepted(verification, ahead, repo) == "builders_unsettled"
