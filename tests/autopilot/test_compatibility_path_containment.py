"""A contract's registration.asset, or a symlinked compatibility/host
directory, must never let the generator write or delete a file outside
plugins/autopilot (the plugin root). See AP00014 finding by Bob.

Split out of test_compatibility.py (PRD 00014 v2 rework task 10) to keep
that file under the 800-line style limit, as was done for
test_jobs_child_cleanup.py.
"""

from __future__ import annotations

import copy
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
            # The plugin root is tmp_root/plugins/autopilot, so this asset
            # names tmp_root/ap00014-escape.json, a test-owned path.
            outside_path = tmp_root / "ap00014-escape.json"
            contract = {
                "schema_version": 2,
                "hosts": {
                    "claude": {
                        "capabilities": ["delegation", "identity", "interception", "isolation"],
                        "session_env_var": "CLAUDE_CODE_SESSION_ID",
                        "registration": {
                            "asset": "../../ap00014-escape.json",
                            "activation": "client-manifest-hooks-field",
                        },
                    }
                },
            }
            _write_contract(tmp_root, contract)
            proc = _run_build(tmp_root)
            self.assertNotEqual(proc.returncode, 0, msg=proc.stdout)
            self.assertFalse(outside_path.exists())
            self.assertEqual(_bundle_names(tmp_root), [])

    def test_an_in_package_asset_other_than_the_host_hooks_path_aborts_the_build(self) -> None:
        for asset in ("scripts/autopilot.py", "compatibility/claude.json",
                      "compatibility/codex/hooks.json", "compatibility/../README.md"):
            with self.subTest(asset=asset), tempfile.TemporaryDirectory() as td:
                tmp_root = Path(td)
                contract = copy.deepcopy(REAL_CONTRACT)
                contract["hosts"]["claude"]["registration"]["asset"] = asset
                _write_contract(tmp_root, contract)
                proc = _run_build(tmp_root)
                self.assertNotEqual(proc.returncode, 0, msg=proc.stdout)
                self.assertFalse((tmp_root / "plugins" / "autopilot" / "scripts").exists())
                self.assertEqual(_bundle_names(tmp_root), [])

    def test_a_planted_tmp_sibling_symlink_never_redirects_a_write(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_root = Path(td)
            victim = tmp_root / "victim.json"
            victim.write_text("original", encoding="utf-8")
            compat_dir = _compatibility_dir(tmp_root)
            compat_dir.mkdir(parents=True)
            (compat_dir / "claude.json.tmp").symlink_to(victim)
            _write_contract(tmp_root, REAL_CONTRACT)
            proc = _run_build(tmp_root)
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            self.assertEqual(victim.read_text(encoding="utf-8"), "original")
            self.assertFalse((compat_dir / "claude.json").is_symlink())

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

    def test_rejecting_a_later_bundle_leaves_no_partial_write_of_an_earlier_one(self) -> None:
        """A symlinked codex.json that points outside is rejected only by
        the upfront containment check (claude/ stays a real directory), so
        claude.json, planned first, must not land either."""
        with tempfile.TemporaryDirectory() as td:
            tmp_root = Path(td)
            victim = tmp_root / "outside-codex.json"
            victim.write_text("original", encoding="utf-8")
            compat_dir = _compatibility_dir(tmp_root)
            compat_dir.mkdir(parents=True)
            (compat_dir / "codex.json").symlink_to(victim)

            _write_contract(tmp_root, REAL_CONTRACT)
            proc = _run_build(tmp_root)
            self.assertNotEqual(proc.returncode, 0, msg=proc.stdout)
            self.assertFalse((compat_dir / "claude.json").exists())
            self.assertFalse(_hooks_path(tmp_root, "claude").exists())
            self.assertEqual(victim.read_text(encoding="utf-8"), "original")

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
