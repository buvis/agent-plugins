"""Gemini host adapter: real-host session var and a working job argv.

The Gemini adapter runs through the Copilot CLI (gemini.py module docstring).
The real host sets `COPILOT_AGENT_SESSION_ID`, not `GEMINI_SESSION_ID`; and a
real run needs its request text passed as the `-p` argument, not left on
stdin with a fixed placeholder sentence. The model argument follows the
repository pin.
"""

from __future__ import annotations

import importlib
import sys
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
SCRIPTS = TESTS.parents[1] / "plugins" / "autopilot" / "scripts"
for _path in (SCRIPTS, TESTS):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

gemini = importlib.import_module("gemini")
jobs = importlib.import_module("jobs")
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

    def test_job_uses_the_pinned_copilot_gemini_model(self) -> None:
        request = fakes.build(self.root, host_id="gemini", requester=fakes.native_session("gemini", "gm-2"))
        argv = gemini.build_job_argv(request)
        self.assertIn("--model", argv)
        model = argv[argv.index("--model") + 1]
        self.assertEqual(model, "gemini-4-neon")

    def test_prompt_includes_the_bind_job_instruction(self) -> None:
        """A standalone (non-Claude host) job must bind its session to the
        job request before it reads any input, and the one place that
        assembles the full gemini prompt (the -p argument) must say so
        directly, not only in a separate stdin instruction built elsewhere."""
        request = fakes.build(self.root, job_id="eve-doubt-review", role_id="doubt-reviewer",
                              host_id="gemini", requester=fakes.native_session("gemini", "gm-3"))
        argv = gemini.build_job_argv(request)
        prompt = argv[argv.index("-p") + 1]
        self.assertIn("--bind-job", prompt)

    def test_inputs_listing_in_the_prompt_matches_the_standalone_instruction(self) -> None:
        """The inputs a request names must read the same in the gemini -p
        prompt and in the separately-built standalone launch instruction: an
        equality check, not a check of how either text is assembled."""
        request = fakes.build(self.root, host_id="gemini", requester=fakes.native_session("gemini", "gm-4"),
                              inputs=[fakes.DIFF])
        argv = gemini.build_job_argv(request)
        prompt = argv[argv.index("-p") + 1]
        result = jobs.request_job(request, seam=None, project_root=self.root,
                                  request_file=self.root / "docs/dev/tmp" / "gemini-job.json")
        stdin = result["instruction"]["stdin"]
        listing_line = f"- {fakes.DIFF['kind']}: {fakes.DIFF['path']}"
        self.assertIn(listing_line, prompt)
        self.assertIn(listing_line, stdin)


if __name__ == "__main__":
    unittest.main()
