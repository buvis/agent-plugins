"""The probe harness must never let a stale legacy session-id env var leak
into a launched host as though it were that host's own identity. The real
Gemini host now sets `COPILOT_AGENT_SESSION_ID`; `GEMINI_SESSION_ID` is kept
only as a fallback name a session may still set. A value already present in
the harness's own environment before any launch must not reach the child
through that legacy name either."""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
PROBE_HOST_PATH = ROOT / "tools" / "autopilot" / "probe-host.py"


def _load_probe_host():
    spec = importlib.util.spec_from_file_location("probe_host_under_test_session_scrub", PROBE_HOST_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class LaunchScrubsTheLegacyGeminiSessionEnvVarTest(unittest.TestCase):
    def setUp(self) -> None:
        self.module = _load_probe_host()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def _echo_env_script(self, var_name: str) -> Path:
        script = self.root / "echo_env.py"
        script.write_text(
            "import os, sys\n"
            f"sys.stdout.write(os.environ.get({var_name!r}, '<absent>'))\n",
            encoding="utf-8",
        )
        return script

    def test_a_stale_legacy_gemini_session_id_does_not_reach_the_launched_child(self) -> None:
        cwd = self.root / "cwd"
        cwd.mkdir()
        output = self.root / "evidence" / "gemini-run"
        output.parent.mkdir()
        script = self._echo_env_script("GEMINI_SESSION_ID")
        argv = [sys.executable, str(script)]
        with mock.patch.dict(os.environ, {"GEMINI_SESSION_ID": "stale-leaked-session"}):
            record = self.module.launch(argv, cwd, "", 10, output, self.root)
        stdout_path = self.root / record["stdout_path"]
        self.assertEqual(stdout_path.read_text(encoding="utf-8"), "<absent>")

    def test_a_stale_copilot_session_id_also_does_not_reach_the_launched_child(self) -> None:
        # Control: the primary session var (already in the scrub set) must
        # stay scrubbed too, so this test cannot pass by accident of a fix
        # that scrubs everything indiscriminately and masks the legacy gap.
        cwd = self.root / "cwd"
        cwd.mkdir()
        output = self.root / "evidence" / "gemini-run"
        output.parent.mkdir()
        script = self._echo_env_script("COPILOT_AGENT_SESSION_ID")
        argv = [sys.executable, str(script)]
        with mock.patch.dict(os.environ, {"COPILOT_AGENT_SESSION_ID": "stale-primary-session"}):
            record = self.module.launch(argv, cwd, "", 10, output, self.root)
        stdout_path = self.root / record["stdout_path"]
        self.assertEqual(stdout_path.read_text(encoding="utf-8"), "<absent>")

    def test_an_unrelated_env_var_still_reaches_the_launched_child(self) -> None:
        # Devon-proof: a fix that scrubs the whole environment, not just the
        # named session vars, must not pass this.
        cwd = self.root / "cwd"
        cwd.mkdir()
        output = self.root / "evidence" / "gemini-run"
        output.parent.mkdir()
        script = self._echo_env_script("UNRELATED_PROBE_VAR")
        argv = [sys.executable, str(script)]
        with mock.patch.dict(os.environ, {"UNRELATED_PROBE_VAR": "still-here"}):
            record = self.module.launch(argv, cwd, "", 10, output, self.root)
        stdout_path = self.root / record["stdout_path"]
        self.assertEqual(stdout_path.read_text(encoding="utf-8"), "still-here")

    def test_gemini_session_id_is_in_the_hosts_own_scrub_set(self) -> None:
        self.assertIn("GEMINI_SESSION_ID", self.module.HOST_SESSION_ENV)


if __name__ == "__main__":
    unittest.main()
