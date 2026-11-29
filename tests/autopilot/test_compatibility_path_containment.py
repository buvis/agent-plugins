"""A contract's registration.asset, or a symlinked compatibility/host
directory, must never let the generator write or delete a file outside
plugins/autopilot (the plugin root). See AP00014 finding by Bob.

Split out of test_compatibility.py (PRD 00014 v2 rework task 10) to keep
that file under the 800-line style limit, as was done for
test_jobs_child_cleanup.py.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from test_compatibility import (
    REAL_CONTRACT,
    _bundle_names,
    _compatibility_dir,
    _hooks_path,
    _run_build,
    _write_contract,
)


class PathContainmentTest(unittest.TestCase):
    def test_an_asset_path_that_escapes_the_plugin_root_aborts_the_build(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_root = Path(td)
            # The escape target lives beside tmp_root, not under a hardcoded
            # /tmp - on macOS a tempdir resolves under /var/folders/..., so
            # asserting against a literal /tmp path never catches anything.
            outside_path = (tmp_root / ".." / "ap00014-escape.json").resolve()
            depth = len(tmp_root.resolve().parts) - len(outside_path.parent.parts) + 1
            contract = {
                "schema_version": 2,
                "hosts": {
                    "claude": {
                        "capabilities": ["delegation", "identity", "interception", "isolation"],
                        "session_env_var": "CLAUDE_CODE_SESSION_ID",
                        "registration": {
                            "asset": "/".join([".."] * depth) + "/ap00014-escape.json",
                            "activation": "client-manifest-hooks-field",
                        },
                    }
                },
            }
            _write_contract(tmp_root, contract)
            outside_path.unlink(missing_ok=True)
            try:
                proc = _run_build(tmp_root)
                self.assertNotEqual(proc.returncode, 0, msg=proc.stdout)
                self.assertFalse(outside_path.exists())
                self.assertEqual(_bundle_names(tmp_root), [])
            finally:
                outside_path.unlink(missing_ok=True)

    def test_a_symlinked_compatibility_dir_is_never_followed_for_existing_files(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_root = Path(td)
            outside_dir = tmp_root / "outside"
            outside_dir.mkdir()
            (outside_dir / "victim.json").write_text("{}", encoding="utf-8")

            plugin_dir = tmp_root / "plugins" / "autopilot"
            plugin_dir.mkdir(parents=True)
            compat_dir = plugin_dir / "compatibility"
            compat_dir.symlink_to(outside_dir, target_is_directory=True)

            _write_contract(tmp_root, REAL_CONTRACT)
            proc = _run_build(tmp_root)
            self.assertNotEqual(proc.returncode, 0, msg=proc.stdout)
            self.assertTrue((outside_dir / "victim.json").exists())

    def test_a_symlinked_host_subdirectory_is_never_followed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_root = Path(td)
            outside_dir = tmp_root / "outside-host"
            outside_dir.mkdir()
            (outside_dir / "hooks.json").write_text("{}", encoding="utf-8")

            compat_dir = _compatibility_dir(tmp_root)
            compat_dir.mkdir(parents=True)
            (compat_dir / "claude").symlink_to(outside_dir, target_is_directory=True)

            _write_contract(tmp_root, REAL_CONTRACT)
            proc = _run_build(tmp_root)
            self.assertNotEqual(proc.returncode, 0, msg=proc.stdout)
            self.assertTrue((outside_dir / "hooks.json").exists())

    def test_rejecting_the_hooks_asset_leaves_no_partial_write_of_a_sibling_bundle(self) -> None:
        """claude.json and claude/hooks.json are two planned writes for the
        same host. A symlinked claude/ must abort the whole build before
        either write lands - not after claude.json is already on disk, which
        is the partial-mutation the upfront containment validation fixes."""
        with tempfile.TemporaryDirectory() as td:
            tmp_root = Path(td)
            outside_dir = tmp_root / "outside-host"
            outside_dir.mkdir()

            compat_dir = _compatibility_dir(tmp_root)
            compat_dir.mkdir(parents=True)
            (compat_dir / "claude").symlink_to(outside_dir, target_is_directory=True)

            _write_contract(tmp_root, REAL_CONTRACT)
            proc = _run_build(tmp_root)
            self.assertNotEqual(proc.returncode, 0, msg=proc.stdout)
            self.assertFalse((compat_dir / "claude.json").exists())
            self.assertFalse((compat_dir / "codex.json").exists())

    def test_in_bounds_assets_still_get_planned_and_written(self) -> None:
        """Behavior-preserving regression guard: legitimate registrations
        inside the plugin root still produce their hooks.json asset."""
        with tempfile.TemporaryDirectory() as td:
            tmp_root = Path(td)
            _write_contract(tmp_root, REAL_CONTRACT)
            proc = _run_build(tmp_root)
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            self.assertTrue(_hooks_path(tmp_root, "claude").is_file())
            self.assertTrue(_hooks_path(tmp_root, "codex").is_file())


if __name__ == "__main__":
    unittest.main()
