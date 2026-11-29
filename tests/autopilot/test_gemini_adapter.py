"""Gemini host adapter: real-host session var and a working job argv.

The Gemini adapter runs through the Copilot CLI (gemini.py module docstring).
The real host sets `COPILOT_AGENT_SESSION_ID`, not `GEMINI_SESSION_ID`; and a
real run needs its request text passed as the `-p` argument, not left on
stdin with a fixed placeholder sentence, and a real Copilot model id, not a
fictional one.
"""

from __future__ import annotations

import importlib
import re
import sys
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
SCRIPTS = TESTS.parents[1] / "plugins" / "autopilot" / "scripts"
for _path in (SCRIPTS, TESTS):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

gemini = importlib.import_module("gemini")
fakes = importlib.import_module("host_fakes")


class SessionFromRealHostEnvVarTest(unittest.TestCase):
    def test_reads_the_real_copilot_cli_session_env_var(self) -> None:
        """The real Copilot CLI host, not a test-local fake, sets
        COPILOT_AGENT_SESSION_ID. A resolver that only knows GEMINI_SESSION_ID
        never observes a real session."""
        session = gemini.session_from_environment({"COPILOT_AGENT_SESSION_ID": "cp-session-1"})
        self.assertIsNotNone(session)
        self.assertEqual(session.host_id, "gemini")
        self.assertEqual(session.session_id, "cp-session-1")
        self.assertEqual(session.source, "environment")

    def test_old_gemini_session_env_var_alone_is_not_the_primary_source(self) -> None:
        """GEMINI_SESSION_ID may still work as a fallback, but
        COPILOT_AGENT_SESSION_ID must win when both are present, since it is
        what the real host actually sets."""
        session = gemini.session_from_environment(
            {"COPILOT_AGENT_SESSION_ID": "cp-session-primary", "GEMINI_SESSION_ID": "legacy-session"}
        )
        self.assertEqual(session.session_id, "cp-session-primary")

    def test_no_session_env_var_present_resolves_to_none(self) -> None:
        self.assertIsNone(gemini.session_from_environment({}))


_REAL_MODEL_ID = re.compile(r"^gemini-\d")


class BuildJobArgvTest(fakes.ProjectCase):
    def test_request_text_travels_as_the_p_argument_not_stdin(self) -> None:
        """A real Copilot run reported it could not find instructions when
        the request only arrived on stdin with a fixed placeholder sentence.
        The -p argument must carry the actual request content: at minimum the
        job id and role id this specific request names."""
        request = fakes.build(self.root, job_id="eve-doubt-review", role_id="doubt-reviewer",
                              host_id="gemini", requester=fakes.native_session("gemini", "gm-1"))
        argv = gemini.build_job_argv(request)
        self.assertIn("-p", argv)
        prompt = argv[argv.index("-p") + 1]
        self.assertNotEqual(prompt, "Follow the instructions on standard input.")
        self.assertIn(request.job_id, prompt)
        self.assertIn(request.role_id, prompt)

    def test_model_id_is_a_real_gemini_identifier_not_a_placeholder(self) -> None:
        request = fakes.build(self.root, host_id="gemini", requester=fakes.native_session("gemini", "gm-2"))
        argv = gemini.build_job_argv(request)
        self.assertIn("--model", argv)
        model = argv[argv.index("--model") + 1]
        self.assertNotEqual(model, "gemini-4-neon")
        self.assertRegex(model, _REAL_MODEL_ID)


if __name__ == "__main__":
    unittest.main()
