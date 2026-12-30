"""A host's review sample spans sessions and remains bound to the frozen evidence."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals/runners"))
import review_matrix
import score


def catalog() -> dict:
    return {
        f"claude-code/session-{i}/1.json": {
            "host": "claude-code",
            "evidenceSha256": str(i),
            "verdicts": {
                f"SR-REQ-001:{j}": {
                    "verdict": "PASS",
                    "judge": "model:judge",
                    "reason": "evidence",
                }
                for j in range(12)
            },
        }
        for i in range(3)
    }


class HostReviewTest(unittest.TestCase):
    def test_ten_passes_across_sessions_not_ten_per_session(self) -> None:
        batch = review_matrix.selection(catalog())
        self.assertEqual(len(batch["samples"]["claude-code"]), 10)
        self.assertEqual(len(review_matrix.required(batch, "claude-code")[0]), 10)

    def test_failures_always_require_review(self) -> None:
        data = catalog()
        data["claude-code/session-0/1.json"]["verdicts"]["SR-REQ-001:0"]["verdict"] = (
            "FAIL"
        )
        batch = review_matrix.selection(data)
        required, _ = review_matrix.required(batch, "claude-code")
        self.assertIn("claude-code/session-0/1.json#SR-REQ-001:0", required)
        self.assertEqual(len(required), 11)

    def test_two_wrong_of_ten_escalate_entire_host(self) -> None:
        batch = review_matrix.selection(catalog())
        for key in batch["samples"]["claude-code"][:2]:
            batch["verdicts"][key] = {
                "verdict": "FAIL",
                "judge": "human:developer",
                "reason": "incorrect",
            }
        keys, manual_all = review_matrix.required(batch, "claude-code")
        self.assertTrue(manual_all)
        self.assertEqual(len(keys), 36)

    def test_one_wrong_does_not_escalate(self) -> None:
        batch = review_matrix.selection(catalog())
        batch["verdicts"][batch["samples"]["claude-code"][0]] = {
            "verdict": "FAIL",
            "judge": "human:developer",
            "reason": "incorrect",
        }
        self.assertFalse(review_matrix.required(batch, "claude-code")[1])

    def test_rescoring_keeps_sample(self) -> None:
        batch = review_matrix.selection(catalog())
        self.assertEqual(review_matrix.selection(catalog(), batch), batch)

    def test_changed_evidence_rejects_old_sample(self) -> None:
        batch = review_matrix.selection(catalog())
        data = catalog()
        data["claude-code/session-0/1.json"]["evidenceSha256"] = "changed"
        with self.assertRaises(score.RecordError):
            review_matrix.selection(data, batch)

    def test_only_required_reviews_of_identical_evidence_carry_over(self) -> None:
        changed = "claude-code/session-0/1.json"
        data = catalog()
        data[changed]["verdicts"]["SR-REQ-001:0"]["verdict"] = "FAIL"
        old = review_matrix.selection(data)
        old["verdicts"] = {
            f"{path}#{key}": {
                "verdict": "PASS",
                "judge": "human:test",
                "reason": "checked",
            }
            for path, item in old["records"].items()
            for key in item["verdicts"]
        }
        with self.assertRaisesRegex(score.RecordError, "unchanged evidence"):
            review_matrix.reuse_reviews(review_matrix.selection(data), old)
        batch = review_matrix.selection(
            {**data, changed: {**data[changed], "evidenceSha256": "different"}}
        )
        review_matrix.reuse_reviews(batch, old)
        self.assertEqual(
            set(batch["verdicts"]),
            {k for k in batch["samples"]["claude-code"] if not k.startswith(changed)},
        )
        old["records"][changed]["evidenceSha256"] = "different"
        with self.assertRaisesRegex(score.RecordError, "invalid previous"):
            review_matrix.reuse_reviews(batch, old)

    def test_empty_host_requires_no_sample(self) -> None:
        batch = review_matrix.selection({})
        self.assertEqual(review_matrix.required(batch, "codex"), (set(), False))

    def test_duplicate_sample_is_rejected(self) -> None:
        batch = review_matrix.selection(catalog())
        batch["samples"]["claude-code"][1] = batch["samples"]["claude-code"][0]
        with self.assertRaises(score.RecordError):
            review_matrix.required(batch, "claude-code")


class IncompleteRecordTest(unittest.TestCase):
    def catalog_with(self, **fields: object) -> dict:
        import tempfile
        from unittest import mock

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            record = score.read_json(
                score.ROOT / "tests/specflow/fixtures/results/manual.json"
            )
            record.update(fields)
            path = root / "claude-code" / "one" / "1.json"
            path.parent.mkdir(parents=True)
            score.write_json(path, record)
            with mock.patch.object(review_matrix, "latest_paths", return_value=[path]):
                return review_matrix.catalog(root)

    def test_recorded_host_finding_needs_no_review(self) -> None:
        for reason in review_matrix.RECORDED:
            self.assertEqual(self.catalog_with(notRun=reason + ": x"), {})

    def test_collection_failure_and_broken_session_still_block(self) -> None:
        with self.assertRaises(score.RecordError):
            self.catalog_with(notRun="probe timed out")
        with self.assertRaises(score.RecordError):
            self.catalog_with(brokenAt=2)

    def test_confirmed_host_break_stays_failed_and_bound_to_the_batch(self) -> None:
        import tempfile
        from unittest import mock

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "kiro-ide/status-summary/1.json"
            path.parent.mkdir(parents=True)
            record = score.read_json(
                score.ROOT / "tests/specflow/fixtures/results/manual.json"
            )
            record["brokenAt"] = len(record["messages"]) + 1
            self.assertEqual(score.score_record(record), 1)
            score.write_json(path, record)
            relative = path.relative_to(root).as_posix()
            digest = score.evidence_digest(record)
            finding = {
                "recordSha256": digest,
                "finding": "Host stopped the walkthrough",
            }
            findings = root / "broken-sessions.json"
            score.write_json(findings, {relative: finding})
            with (
                mock.patch.object(review_matrix, "latest_paths", return_value=[path]),
                mock.patch.object(review_matrix, "BREAKS", findings),
                mock.patch.object(score, "model_judge") as judge,
            ):
                args = ["--results", folder, "--judge-model", "judge"]
                self.assertEqual(review_matrix.main(args), 1)
                judge.assert_not_called()
                batch = score.read_json(root / "review.json")
                self.assertEqual(batch["records"][relative]["evidenceSha256"], digest)
                self.assertEqual(batch["records"][relative]["verdicts"], {})
                self.assertEqual(score.read_json(path), record)
                for invalid in ({**finding, "finding": ""}, None):
                    score.write_json(findings, {relative: invalid})
                    self.assertEqual(review_matrix.main(args), 2)
                score.write_json(findings, {relative: finding})
                score.write_json(path, {**record, "notes": "different evidence"})
                self.assertEqual(review_matrix.main(args), 2)


class BatchScoringTest(unittest.TestCase):
    def test_only_the_current_batch_can_override_the_model(self) -> None:
        record = score.read_json(
            score.ROOT / "tests/specflow/fixtures/results/manual.json"
        )
        evals = [({"rule": "SR-DLG-003", "assertions": [{"kind": "rubric"}]}, "rev")]
        _, digest = score.rubric_evidence(record, evals, {})
        key = "SR-DLG-003:1"
        record["rubricReview"] = {
            "evidenceSha256": digest,
            "batchFile": "old.json",
            "verdicts": {
                key: {
                    "verdict": "PASS",
                    "judge": "model:judge",
                    "reason": "clear",
                    "review": {
                        "verdict": "FAIL",
                        "judge": "human:test",
                        "reason": "unclear",
                    },
                }
            },
        }
        scope = {
            "batchFile": "new.json",
            "evidenceSha256": digest,
            "sample": [],
            "manualAll": False,
            "required": [],
            "verdicts": {},
            "complete": True,
        }
        decisions = score.rubric_verdicts(
            record, evals, {}, None, {"batchScope": scope}
        )
        self.assertTrue(decisions[key]["passed"])
        self.assertNotIn("review", record["rubricReview"]["verdicts"][key])

    def write_unjudged_record(self, path: Path) -> None:
        record = score.read_json(
            score.ROOT / "tests/specflow/fixtures/results/manual.json"
        )
        path.parent.mkdir(parents=True)
        record["session"] = path.parent.name
        score.write_json(path, record)
        score.write_json(
            path.parent / "SR-DLG-003.json",
            {
                "schemaVersion": 1,
                "rule": "SR-DLG-003",
                "session": path.parent.name,
                "assertions": [{"kind": "rubric", "rubric": "Is the status clear?"}],
            },
        )

    def test_rerun_reaches_new_record_despite_old_peer_batch(self) -> None:
        import tempfile
        from unittest import mock

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            paths = [root / "kiro-ide" / name / "1.json" for name in ("first", "last")]
            for path in paths:
                self.write_unjudged_record(path)
            with (
                mock.patch.object(review_matrix, "latest_paths", return_value=paths),
                mock.patch.object(score, "tree_files", return_value={}),
                mock.patch.object(
                    review_matrix.run_matrix,
                    "eval_directory",
                    side_effect=lambda name: root / "kiro-ide" / name,
                ),
                mock.patch.object(
                    score,
                    "model_judge",
                    return_value={
                        "verdict": "PASS",
                        "judge": "model:judge",
                        "reason": "clear",
                    },
                ) as judge,
            ):
                self.check_selected_rerun(root, paths, judge)

    def check_selected_rerun(self, root: Path, paths: list[Path], judge) -> None:
        args = ["--results", str(root), "--judge-model", "judge"]
        self.assertEqual(review_matrix.main(args), 1)
        old = root / "review.json"
        batch = score.read_json(old)
        batch["verdicts"] = {
            k: {"verdict": "PASS", "judge": "human:test", "reason": "checked"}
            for k in batch["required"]
        }
        score.write_json(old, batch)
        self.assertEqual(review_matrix.main(args), 0)
        replacement = score.read_json(paths[1])
        replacement["messages"][0] = "New evidence"
        replacement.pop("rubricReview")
        paths[1] = paths[1].with_name("2.json")
        score.write_json(paths[1], replacement)
        judge.reset_mock()
        fresh = [
            "--results",
            str(root),
            "--review-file",
            "new.json",
            "--reuse-from",
            "review.json",
        ]
        self.assertEqual(review_matrix.main(fresh), 2)
        self.assertFalse((root / "new.json").exists())
        self.assertEqual(review_matrix.main([*fresh, "--judge-model", "judge"]), 1)
        judge.assert_called_once()
        self.assertEqual(score.read_json(old), batch)
        new = score.read_json(root / "new.json")
        first = "kiro-ide/first/1.json#SR-DLG-003:1"
        last = "kiro-ide/last/2.json#SR-DLG-003:1"
        self.assertEqual(new["verdicts"], {first: batch["verdicts"][first]})
        self.assertEqual(new["required"], [first, last])
        self.assertFalse(score.read_json(paths[0])["scores"][0]["passed"])
        new["verdicts"][last] = batch["verdicts"][first]
        score.write_json(root / "new.json", new)
        self.assertEqual(review_matrix.main(fresh), 0)
        judge.assert_called_once()
        self.assertEqual(score.read_json(root / "new.json"), new)

    def test_peer_reviews_gate_scores_and_changed_evidence_invalidates_batch(
        self,
    ) -> None:
        import tempfile
        from unittest import mock

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            paths = []
            for name in ("first", "second"):
                record = score.read_json(
                    score.ROOT / "tests/specflow/fixtures/results/manual.json"
                )
                record["session"] = name
                eval_dir = root / "evals" / name
                eval_dir.mkdir(parents=True)
                score.write_json(
                    eval_dir / "SR-DLG-003.json",
                    {
                        "schemaVersion": 1,
                        "rule": "SR-DLG-003",
                        "session": name,
                        "assertions": [
                            {"kind": "rubric", "rubric": "Synthetic judgment test"}
                        ],
                    },
                )
                with mock.patch.object(
                    score,
                    "model_judge",
                    return_value={
                        "verdict": "PASS",
                        "judge": "model:judge",
                        "reason": "synthetic",
                    },
                ):
                    score.score_record(
                        record, eval_dir, results=root, judge_model="judge"
                    )
                path = root / "kiro-ide" / name / "1.json"
                path.parent.mkdir(parents=True)
                score.write_json(path, record)
                paths.append(path)
            with (
                mock.patch.object(review_matrix, "latest_paths", return_value=paths),
                mock.patch.object(
                    review_matrix.run_matrix,
                    "eval_directory",
                    side_effect=lambda name: root / "evals" / name,
                ),
            ):
                batch = review_matrix.selection(review_matrix.catalog(root))
                key = "kiro-ide/first/1.json#SR-DLG-003:1"
                batch["verdicts"][key] = {
                    "verdict": "PASS",
                    "judge": "human:test",
                    "reason": "synthetic review",
                }
                score.write_json(root / "review.json", batch)
                first = score.read_json(paths[0])
                self.assertEqual(
                    score.score_record(
                        first,
                        root / "evals/first",
                        results=root,
                        reviews={"batchFile": "review.json"},
                    ),
                    1,
                )
                batch["verdicts"]["kiro-ide/second/1.json#SR-DLG-003:1"] = batch[
                    "verdicts"
                ][key]
                score.write_json(root / "review.json", batch)
                self.assertEqual(
                    score.score_record(
                        first,
                        root / "evals/first",
                        results=root,
                        reviews={"batchFile": "review.json"},
                    ),
                    0,
                )
                # Source evidence changes, not merely a derived score.
                second = score.read_json(paths[1])
                second["messages"][0] = "Changed evidence"
                score.write_json(paths[1], second)
                with self.assertRaises(score.RecordError):
                    score.score_record(first, root / "evals/first", results=root)

    def test_unverified_scope_cannot_be_supplied_by_review_file(self) -> None:
        record = score.read_json(
            score.ROOT / "tests/specflow/fixtures/results/manual.json"
        )
        with self.assertRaises(score.RecordError):
            score.score_record(record, reviews={"batchScope": {"complete": True}})
