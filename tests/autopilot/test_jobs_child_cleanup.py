"""jobs.py design §5: close_native_child's child cleanup record, foreign/
depth/shape refusals, and artifact-path containment.

Split out of test_jobs.py (PRD 00014 v2 rework) to keep that file under the
800-line style limit.
"""

from __future__ import annotations

import importlib
import os
import sys
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parents[1]
SCRIPTS = ROOT / "plugins" / "autopilot" / "scripts"
for _path in (SCRIPTS, TESTS):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

jobs = importlib.import_module("jobs")
fakes = importlib.import_module("host_fakes")


class ChildCleanupTest(fakes.ProjectCase):
    def setUp(self) -> None:
        super().setUp()
        self.parent = fakes.native_session("claude", "parent-1")
        self.out = self.root / "docs/dev/tmp/children"
        self.out.mkdir(parents=True)

    def child(self, **override) -> dict:
        fields = {"child_id": "agent-1", "kind": "in-session", "parent_session_id": "parent-1",
                  "depth": 1}
        return {**fields, **override}

    def close(self, *, child: dict | None = None, outcome: str = "completed",
              raw: bytes = b"out\n", path: Path | None = None) -> dict:
        return jobs.close_native_child(
            parent=self.parent, child=self.child() if child is None else child, outcome=outcome,
            raw_output=raw, artifact_path=self.out / "agent-1.log" if path is None else path,
            project_root=self.root,
        )

    def test_writes_the_raw_output_once_and_reports_its_digest(self) -> None:
        for child_id, outcome, raw in (("agent-1", "completed", b"alpha\n"),
                                       ("agent-2", "cancelled", b"")):
            with self.subTest(child_id=child_id):
                path = self.out / f"{child_id}.log"
                result = self.close(child=self.child(child_id=child_id), outcome=outcome,
                                    raw=raw, path=path)
                self.assertEqual(set(result), {"schema_version", "child_id", "outcome",
                                               "artifact", "cleanup"})
                self.assertEqual(
                    (result["schema_version"], result["child_id"], result["outcome"],
                     result["cleanup"]),
                    (1, child_id, outcome, "completed"),
                )
                artifact = result["artifact"]
                self.assertEqual(set(artifact), {"path", "sha256", "bytes"})
                self.assertEqual((artifact["sha256"], artifact["bytes"]),
                                 (fakes.sha256_hex(raw), len(raw)))
                self.assertFalse(Path(artifact["path"]).is_absolute())
                self.assertEqual(artifact["path"], path.relative_to(self.root).as_posix())
                self.assertEqual(path.read_bytes(), raw)

    def test_accepts_only_completed_cancelled_or_failed(self) -> None:
        for index, outcome in enumerate(("completed", "cancelled", "failed")):
            with self.subTest(outcome=outcome):
                result = self.close(outcome=outcome, path=self.out / f"ok-{index}.log")
                self.assertEqual(result["outcome"], outcome)
        refused = self.out / "refused.log"
        for outcome in ("complete", "Completed", "cancel", "failed ", "killed", ""):
            with self.subTest(outcome=outcome):
                with self.assertRaises(jobs.JobRefused):
                    self.close(outcome=outcome, path=refused)
                self.assertFalse(os.path.lexists(refused))

    def test_refuses_a_child_that_is_not_this_sessions_in_session_child(self) -> None:
        path = self.out / "foreign.log"
        for override in ({"kind": "cross-session"}, {"kind": "in-session "}, {"kind": "in_session"},
                         {"parent_session_id": "parent-10"}, {"parent_session_id": "parent-"},
                         {"parent_session_id": "Parent-1"}):
            with self.subTest(override=override):
                self.assert_refused("foreign_child", self.close, child=self.child(**override),
                                    path=path)
                self.assertFalse(os.path.lexists(path))

    def test_refuses_a_child_deeper_than_max_child_depth(self) -> None:
        path = self.out / "deep.log"
        for depth in (2, 3):
            with self.subTest(depth=depth):
                self.assert_refused("recursion_depth", self.close, child=self.child(depth=depth),
                                    path=path)
                self.assertFalse(os.path.lexists(path))
        self.assertEqual(self.close(child=self.child(depth=1), path=path)["child_id"], "agent-1")

    def test_child_mapping_holds_exactly_its_four_keys(self) -> None:
        full = self.child()
        path = self.out / "shape.log"
        for broken in ({k: v for k, v in full.items() if k != "depth"},
                       {k: v for k, v in full.items() if k != "child_id"},
                       {**full, "request_id": "a" * 64}, {**full, "depth": "1"},
                       {**full, "child_id": 7}):
            with self.subTest(child=broken):
                with self.assertRaises(jobs.JobRefused):
                    self.close(child=broken, path=path)
                self.assertFalse(os.path.lexists(path))

    def test_refuses_a_second_write_to_the_same_artifact(self) -> None:
        path = self.out / "agent-1.log"
        self.close(raw=b"first\n", path=path)
        with self.assertRaises((OSError, jobs.JobRefused)):
            self.close(child=self.child(child_id="agent-2"), raw=b"second\n", path=path)
        self.assertEqual(path.read_bytes(), b"first\n")

    def test_refuses_an_artifact_in_controller_state_or_outside_the_root(self) -> None:
        autopilot = self.root / "docs/dev/project-management/autopilot"
        state = autopilot / "children"
        for folder in (state, autopilot / "ledger", autopilot / "a/b"):
            folder.mkdir(parents=True)
        for path in (state / "agent-1.log", autopilot / "agent-1.log",
                     autopilot / "ledger/agent-1.log", autopilot / "ledger/x.log",
                     autopilot / "a/b/x.log"):
            with self.subTest(path=path):
                with self.assertRaises(jobs.JobRefused):
                    self.close(path=path)
                self.assertFalse(os.path.lexists(path))
        outside = self.temp / "elsewhere"
        outside.mkdir()
        with self.assertRaises((OSError, jobs.JobRefused)):
            self.close(path=outside / "agent-1.log")
        self.assertEqual(sorted(outside.iterdir()), [])
        near = self.root / "docs/dev/project-management/autopilot-notes"
        near.mkdir(parents=True)
        self.assertEqual(self.close(path=near / "agent-1.log")["cleanup"], "completed")

    def test_never_follows_a_symlink_at_or_above_the_artifact(self) -> None:
        outside = self.temp / "elsewhere"
        outside.mkdir()
        (self.out / "dangling.log").symlink_to(outside / "planted.log")
        (self.out / "escape").symlink_to(outside, target_is_directory=True)
        for path in (self.out / "dangling.log", self.out / "escape" / "agent-1.log"):
            with self.subTest(path=path):
                with self.assertRaises((OSError, jobs.JobRefused)):
                    self.close(path=path)
        self.assertEqual(sorted(outside.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
