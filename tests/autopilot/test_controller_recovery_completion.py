"""Completion sealed inside the saga, resumed through `main.py apply`
(design lines 1472-1579, 1978-1984).

A solo PRD is reviewed for real: a round staged through the public CLI, one
clean reviewer exit, a `review.close` that converges, and the closed workflow
committed. Crashes are OS-level (`os.replace`, `os.fsync`) inside the real
CLI process, never a controller module.
"""

from __future__ import annotations

import hashlib
import json
import sys

from jsonschema import Draft202012Validator

from controller_cli_support import MAIN, canonical, private_path, tree
from controller_review_close_support import ReviewCloseCase, close_payload, last_close
from controller_review_support import PACKAGE, PRD, PRD_ROOT

CONTRACT = PACKAGE / "contracts" / "controller" / "workflow-v1.json"

# Exits the CLI at one complete-saga boundary, or edits done/<prd> once right
# after the rename ("tamper[:mode]": append a line, "overwrite" one byte in the
# middle at the same length, or "random" same-length bytes); only os.replace
# and os.fsync are wrapped.
COMPLETE_CRASH_SCRIPT = r'''
import json, os, runpy, stat, sys
from pathlib import Path
main, project, prd, boundary = sys.argv[1:5]
state_path = Path(project) / ".autopilot" / "controller" / "state.json"
done = Path(project) / "docs" / "dev" / "project-management" / "prds" / "done" / prd
real_fsync, real_replace = os.fsync, os.replace
tampered = []

def workflow():
    try:
        return json.loads(state_path.read_bytes())["workflow"]
    except (OSError, ValueError, KeyError):
        return {}

def fsync(fd):
    real_fsync(fd)
    if not stat.S_ISDIR(os.fstat(fd).st_mode) or not done.exists():
        return
    if boundary == "renamed" and workflow().get("recovery") is not None:
        os._exit(87)
    if boundary.startswith("tamper") and not tampered:
        tampered.append(True)
        data, mode = done.read_bytes(), boundary.partition(":")[2]
        if mode == "overwrite":
            middle = len(data) // 2
            data = data[:middle] + bytes([data[middle] ^ 0x20]) + data[middle + 1:]
        elif mode == "random":
            data = os.urandom(len(data))
        else:
            data += b"edited after the rename\n"
        done.write_bytes(data)

def replace(source, dest, *args, **kwargs):
    real_replace(source, dest, *args, **kwargs)
    if boundary == "staged" and workflow().get("recovery") is not None and not done.exists():
        os._exit(87)
    if boundary == "committed" and (workflow().get("batch") or {}).get("last_complete"):
        os._exit(87)

os.fsync, os.replace = fsync, replace
sys.argv = [main] + sys.argv[5:]
sys.path.insert(0, str(Path(main).parent))
runpy.run_path(main, run_name="__main__")
'''

# From the trigger git call on, the clock reads one hour later: a slow git, so
# every bounded deadline has passed. The trigger is "git" (the controller's
# first git call) or a git subcommand such as "merge-base" (a later call, made
# after HEAD was read). Wraps subprocess and time only.
CLOCK_JUMP_SCRIPT = r'''
import runpy, subprocess, sys, time
from pathlib import Path
main, trigger = sys.argv[1:3]
sys.argv = [main] + sys.argv[3:]
sys.path.insert(0, str(Path(main).parent))
real_popen, real_monotonic = subprocess.Popen, time.monotonic
jumped = []

class Slow(real_popen):
    def __init__(self, args, *rest, **kwargs):
        argv = [str(a) for a in args] if isinstance(args, (list, tuple)) else [str(args)]
        if argv and Path(argv[0]).name == "git" and (trigger == "git" or trigger in argv[1:]):
            jumped.append(True)
        super().__init__(args, *rest, **kwargs)

time.monotonic = lambda: real_monotonic() + (3600.0 if jumped else 0.0)
subprocess.Popen = Slow
runpy.run_path(main, run_name="__main__")
'''


def digest(request: dict) -> str:
    return hashlib.sha256(canonical(request)).hexdigest()


class ConvergedCase(ReviewCloseCase):
    """A solo PRD whose real review round has closed `converged`."""

    lane = "solo"

    def prd_path(self, bucket: str):
        return self.root / PRD_ROOT / bucket / PRD

    def converge(self) -> dict:
        workflow = self.complete_all(self.workflow)
        return self.store_close(workflow, close_payload(self.evidence(workflow)), "converged")

    def store_close(self, workflow: dict, payload: dict, outcome: str) -> dict:
        """Close the round with `payload` (it must reach `outcome`) and store it."""
        closed, result = self.close(workflow, payload)
        self.assertEqual(result["outcome"], outcome, f"fixture: the review must close {outcome}")
        state = self.state()
        state["workflow"] = closed
        state["revision"] = max(state["revision"], last_close(closed)["revision"])
        self.seed(state)
        return closed

    def handoff_request(self, phase: str, next_phase: str, outcome: str) -> dict:
        return self.request(self.owner, "phase.handoff",
                            f"handoff-{outcome}-{self.state()['revision']}",
                            {"phase": phase, "next_phase": next_phase, "outcome": outcome})

    def reach_done(self) -> dict:
        closed = self.converge()
        self.call(self.owner, "phase.handoff", {"phase": "review", "next_phase": "done",
                                                "outcome": "converged"})
        return closed

    def complete_request(self, request_id: str = "complete-first") -> dict:
        return self.request(self.owner, "prd.complete", request_id, {})

    def completed_prds(self) -> list[str]:
        return (self.state()["workflow"]["batch"] or {}).get("completed_prds", [])


class CompletionResumeTest(ConvergedCase):
    """prd.complete: fresh, crashed at each boundary, and retried through the CLI."""

    def setUp(self) -> None:
        super().setUp()
        self.closed = self.reach_done()
        self.contract = json.loads(CONTRACT.read_bytes())

    def crash_complete(self, request: dict, boundary: str) -> None:
        prefix = [sys.executable, "-c", COMPLETE_CRASH_SCRIPT, str(MAIN), str(self.root),
                  PRD, boundary]
        completed = self.apply(request, self.owner, prefix=prefix)
        self.assertEqual(completed.returncode, 87, f"boundary not reached: {boundary}: "
                         + completed.stderr.decode(errors="replace"))
        self.assertEqual(completed.stdout, b"")

    def assert_completed(self, request: dict, response: dict) -> None:
        """Done once, bookkeeping sealed to this request, receipt valid and stable."""
        self.assertTrue(response["ok"])
        self.assertEqual(response["result"]["prd"], PRD)
        self.assertLessEqual(set(response["result"]), {"prd", "replayed"})
        state = self.state()
        workflow = state["workflow"]
        self.assertEqual((self.prd_path("done").exists(), self.prd_path("wip").exists()),
                         (True, False))
        self.assertEqual(self.completed_prds(), [PRD])
        self.assertIsNone(workflow["recovery"])
        self.assertIsNone(workflow["work"])
        self.assertEqual((workflow["review"], workflow["verification"]), ({"cap": 2}, []))
        self.assertEqual(workflow["batch"]["last_complete"],
                         {"op_id": request["request_id"], "prd": PRD,
                          "request_digest": digest(request)})
        receipt = state["receipts"][request["request_id"]]
        self.assertEqual((receipt["response"], receipt["request_digest"]),
                         (response, digest(request)))
        results = Draft202012Validator({**self.contract, "$ref": "#/$defs/workflow_result"})
        states = Draft202012Validator({**self.contract, "$ref": "#/$defs/state"})
        self.assertEqual([error.message for error in results.iter_errors(response["result"])],
                         [])
        self.assertEqual([error.message for error in states.iter_errors(state)], [])
        before = tree(private_path(self.root))
        self.assertEqual(self.response(self.apply(request, self.owner)), response)
        self.assertTrue(tree(private_path(self.root)) == before, "second retry wrote state")

    def test_fresh_completion_seals_last_complete_and_stores_a_valid_receipt(self) -> None:
        request = self.complete_request()
        response = self.response(self.apply(request, self.owner))
        self.assertEqual(response["result"], {"prd": PRD})
        self.assert_completed(request, response)

    def test_crash_after_the_marker_resumes_with_the_stored_seal(self) -> None:
        request = self.complete_request()
        wip_bytes = self.prd_path("wip").read_bytes()
        self.crash_complete(request, "staged")
        marker = self.state()["workflow"]["recovery"]
        operation = json.loads(marker["op"])
        self.assertEqual((operation["kind"], operation["id"]), ("complete", request["request_id"]))
        self.assertEqual(operation["seal"], {
            "close_seq": last_close(self.closed)["seq"],
            "prd_sha256": hashlib.sha256(wip_bytes).hexdigest(),
            "head_sha": self.head(), "request_digest": digest(request)})
        self.assertEqual(self.completed_prds(), [])
        response = self.response(self.apply(request, self.owner))
        self.assertIs(response["result"].get("replayed"), True)
        self.assert_completed(request, response)

    def test_crash_after_the_rename_landed_resumes_without_a_second_move(self) -> None:
        request = self.complete_request()
        self.crash_complete(request, "renamed")
        self.assertEqual(self.prd_path("done").exists(), True)
        self.assertIsNotNone(self.state()["workflow"]["recovery"])
        self.assertEqual(self.completed_prds(), [])
        self.assert_completed(request, self.response(self.apply(request, self.owner)))

    def test_completion_committed_before_its_receipt_replays_from_last_complete(self) -> None:
        request = self.complete_request()
        self.crash_complete(request, "committed")
        self.assertNotIn(request["request_id"], self.state()["receipts"])
        self.assertEqual(self.completed_prds(), [PRD])
        response = self.response(self.apply(request, self.owner))
        self.assertIs(response["result"].get("replayed"), True)
        self.assert_completed(request, response)

    def test_workflow_result_rejects_an_unknown_complete_result_key(self) -> None:
        results = Draft202012Validator({**self.contract, "$ref": "#/$defs/workflow_result"})
        self.assertTrue(results.is_valid({"prd": PRD, "replayed": True}))
        self.assertFalse(results.is_valid({"prd": PRD, "replayed": "yes"}))
        self.assertFalse(results.is_valid({"prd": PRD, "prd_sha256": "0" * 64}))

    def test_foreign_actor_cannot_resume_completion(self) -> None:
        request = self.complete_request()
        self.crash_complete(request, "staged")
        foreign = dict(self.request(self.operator, "prd.complete", request["request_id"], {}),
                       expected_revision=request["expected_revision"])
        self.assertNotEqual(foreign["actor_id"], request["actor_id"])
        self.reject_unchanged(foreign, self.operator, "invalid_request")
        self.assertEqual((self.prd_path("wip").exists(), self.completed_prds()), (True, []))
        self.assertNotIn(request["request_id"], self.state()["receipts"])
        self.assert_completed(request, self.response(self.apply(request, self.owner)))

    def test_seal_mismatch_after_a_resumed_rename_requires_recovery(self) -> None:
        request = self.complete_request()
        self.crash_complete(request, "renamed")
        with self.prd_path("done").open("ab") as handle:
            handle.write(b"edited while the marker was pending\n")
        self.response(self.apply(request, self.owner), "recovery_required")
        self.assertEqual(self.completed_prds(), [])
        self.assertIsNotNone(self.state()["workflow"]["recovery"])
        self.assertNotIn(request["request_id"], self.state()["receipts"])

    def refuse_tampered_rename(self, boundary: str) -> None:
        """done/<prd> edited right after the fresh rename: refused before bookkeeping."""
        request = self.complete_request()
        prefix = [sys.executable, "-c", COMPLETE_CRASH_SCRIPT, str(MAIN), str(self.root),
                  PRD, boundary]
        self.response(self.apply(request, self.owner, prefix=prefix), "recovery_required")
        self.assertTrue(self.prd_path("done").exists())
        self.assertEqual(self.completed_prds(), [])
        self.assertIsNone((self.state()["workflow"]["batch"] or {}).get("last_complete"))
        self.assertNotIn(request["request_id"], self.state()["receipts"])

    def test_seal_mismatch_after_a_fresh_rename_refuses_before_bookkeeping(self) -> None:
        self.refuse_tampered_rename("tamper")

    def test_same_length_overwrite_after_a_fresh_rename_refuses_before_bookkeeping(
            self) -> None:
        self.refuse_tampered_rename("tamper:overwrite")

    def test_random_bytes_after_a_fresh_rename_refuse_before_bookkeeping(self) -> None:
        self.refuse_tampered_rename("tamper:random")

    def refuse_on_budget(self, trigger: str) -> None:
        """The clock jumps at `trigger`: a JSON refusal, the PRD still in wip/,
        no recovery marker, no completion and no receipt."""
        request = self.complete_request()
        prefix = [sys.executable, "-c", CLOCK_JUMP_SCRIPT, str(MAIN), trigger]
        completed = self.apply(request, self.owner, prefix=prefix)
        self.response(completed, "rejected_evidence")
        self.assertNotIn("Traceback", completed.stderr.decode(errors="replace"))
        self.assertEqual((self.prd_path("wip").exists(), self.prd_path("done").exists()),
                         (True, False))
        self.assertIsNone(self.state()["workflow"]["recovery"])
        self.assertEqual(self.completed_prds(), [])
        self.assertNotIn(request["request_id"], self.state()["receipts"])

    def test_budget_error_on_prd_complete_returns_a_json_refusal(self) -> None:
        self.refuse_on_budget("git")

    def test_budget_error_at_a_later_git_call_refuses_before_the_rename(self) -> None:
        # merge-base runs in same_code after HEAD was read, still before the rename.
        self.refuse_on_budget("merge-base")
