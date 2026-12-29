"""The batch must retain failures and continue independent sessions."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals/runners"))
import run_matrix
import score


class MatrixTest(unittest.TestCase):
    def test_failure_does_not_stop_independent_sessions(self) -> None:
        proof = {"checks": {k: {"passed": True} for k in score.RELEASE_BOUNDARY_CHECKS}}
        probe, adapter = Mock(return_value=proof), Mock()
        run = Mock(side_effect=[1, 2, 2, 0])
        with tempfile.TemporaryDirectory() as folder:
            rows = run_matrix.execute_host(
                "codex",
                "explicit",
                Path(folder),
                Path(folder),
                run=run,
                registry={"codex": (adapter, probe, "explicit")},
                selected=["a", "b", "c"],
            )
        self.assertEqual(rows[0], {"host": "codex", "session": "probe", "code": 0})
        self.assertEqual([r["code"] for r in rows[1:]], [1, 2, 0])
        self.assertEqual(run.call_count, 4)
        probe.assert_called_once_with("explicit")

    def test_session_without_a_reply_is_tried_once_more(self) -> None:
        # Live run 2026-11-28: one denied tool request left a record with no
        # reply. A deterministic failure (1) is never tried again.
        proof = {"checks": {k: {"passed": True} for k in score.RELEASE_BOUNDARY_CHECKS}}
        run = Mock(side_effect=[2, 1, 1])
        with tempfile.TemporaryDirectory() as folder:
            rows = run_matrix.execute_host(
                "codex",
                "explicit",
                Path(folder),
                Path(folder),
                run=run,
                registry={"codex": (Mock(), Mock(return_value=proof), "explicit")},
                selected=["a", "b"],
            )
        self.assertEqual(
            rows[1:],
            [
                {"host": "codex", "session": "a", "code": 1, "retried": True},
                {"host": "codex", "session": "b", "code": 1},
            ],
        )
        self.assertEqual(run.call_count, 3)

    def test_collected_parent_is_not_run_again_for_a_child_that_could_not_start(
        self,
    ) -> None:
        # Full matrix 2026-11-28: a child without a parent gave code 2, and the
        # parent's real failure got a second chance.
        proof = {"checks": {k: {"passed": True} for k in score.RELEASE_BOUNDARY_CHECKS}}
        run = Mock(return_value=2)
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "codex/a").mkdir(parents=True)
            score.write_json(Path(folder) / "codex/a/1.json", {"messages": ["reply"]})
            rows = run_matrix.execute_host(
                "codex",
                "explicit",
                Path(folder),
                Path(folder),
                run=run,
                registry={"codex": (Mock(), Mock(return_value=proof), "explicit")},
                selected=["a"],
            )
        self.assertEqual(rows[1], {"host": "codex", "session": "a", "code": 2})
        run.assert_called_once()

    def test_failed_probe_blocks_every_session(self) -> None:
        run = Mock()
        checks = {k: {"passed": True} for k in score.RELEASE_BOUNDARY_CHECKS}
        checks["native-plugin-write-denied"] = {"passed": False, "evidence": "private"}
        with tempfile.TemporaryDirectory() as folder:
            rows = run_matrix.execute_host(
                "codex",
                "explicit",
                Path(folder),
                Path(folder),
                run=run,
                registry={
                    "codex": (Mock(), Mock(return_value={"checks": checks}), "explicit")
                },
                selected=["a", "b"],
            )
        run.assert_not_called()
        self.assertEqual([r["session"] for r in rows], ["probe", "a", "b"])
        self.assertEqual([r["code"] for r in rows], [2, 2, 2])
        self.assertIn("native-plugin-write-denied", rows[0]["reason"])
        self.assertNotIn("private", str(rows))

    def test_smoke_contains_all_approved_phases(self) -> None:
        self.assertEqual(len(run_matrix.SMOKE), 9)
        self.assertIn("conversion-calcard", run_matrix.groups("codex"))
        self.assertIn("completion-success", run_matrix.groups("kiro-ide"))

    def test_chosen_session_runs_only_on_hosts_that_have_its_group(self) -> None:
        # resume-after-intake is a child: its group is intake-all-supplied.
        self.assertEqual(
            run_matrix.selection(None, ["resume-after-intake", "tasks-replan"]),
            {
                "claude-code": ["intake-all-supplied", "tasks-replan"],
                "codex": ["intake-all-supplied"],
                "kiro-ide": ["intake-all-supplied"],
            },
        )
        self.assertEqual(
            run_matrix.selection(["codex"], None), {"codex": run_matrix.groups("codex")}
        )
        with self.assertRaises(ValueError):
            run_matrix.selection(None, ["no-such-session"])
        with self.assertRaises(ValueError):
            run_matrix.selection(["codex"], ["tasks-replan"])

    def test_all_scenarios_have_valid_evals_and_fixtures(self) -> None:
        for session in run_matrix.runner.SESSIONS.glob("*.json"):
            with self.subTest(session=session.stem):
                root = run_matrix.runner.sessions_for(session.stem)[0][1]
                self.assertTrue((run_matrix.runner.FIXTURES / root["fixture"]).is_dir())
                evals = [
                    score.read_json(p)
                    for p in run_matrix.eval_directory(session.stem).glob("SR-*.json")
                ]
                matching = [e for e in evals if e["session"] == session.stem]
                self.assertTrue(matching)
                for evaluation in matching:
                    self.assertEqual(
                        score.check_schema(
                            evaluation,
                            score.read_json(score.SCHEMAS / "eval.schema.json"),
                        ),
                        [],
                    )


class ContinuationTest(unittest.TestCase):
    def test_pending_rubric_does_not_block_evidence_collection(self) -> None:
        record = {"scores": [{"failures": [{"kind": "rubric"}], "rubrics": []}]}
        self.assertTrue(run_matrix.runner.continuation_ready(record))

    def test_deterministic_failure_blocks_child(self) -> None:
        record = {"scores": [{"failures": [{"kind": "file_matches"}], "rubrics": []}]}
        self.assertFalse(run_matrix.runner.continuation_ready(record))

    def test_observed_rubric_failure_blocks_child(self) -> None:
        record = {"scores": [{"failures": [], "rubrics": [{"verdict": "FAIL"}]}]}
        self.assertFalse(run_matrix.runner.continuation_ready(record))

    def test_not_run_blocks_child(self) -> None:
        self.assertFalse(
            run_matrix.runner.continuation_ready({"notRun": "interrupted"})
        )
