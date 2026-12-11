"""A reply that asks the developer for input must not break a scripted session."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

SESSIONS = Path(__file__).resolve().parents[1] / "evals/sessions"
INTAKE_SESSIONS = (
    "intake-all-supplied",
    "intake-bugfix",
    "intake-two-unknowns",
    "intake-third-unknown-keep-quick",
    "intake-third-unknown-raise",
    "sketch-spike",
    "spike-standalone",
    "working-practices",
    "intake-nested-project",
    "intake-existing-code",
    "design-review",
    "requirements-review",
)
# Reply shapes from stored claude-code records that stopped a session (brokenAt).
ASKS = {
    "progress line with options": (
        "**Question 1 of about 6:** your request says the details are in "
        "`notes.md`, but the repo has two:\n\n"
        "1. `docs/notes.md` **(Recommended)**: matches your idea.\n"
        "2. `ops/notes.md`: covers the nightly backup.\n"
        "3. Other: give me the path.\n"
        "4. Not decided yet."
    ),
    "three choices in a sentence": (
        "The spike is still waiting on your choice: refine (answer the open "
        "questions and rebuild), graduate (move to a real spec), or discard "
        "(delete the spike folder, after you confirm)."
    ),
    "three choices in a list": (
        "Your next step is one of these:\n"
        "1. **Refine** again, for example to fix the line folding.\n"
        "2. **Graduate** to requirements as spec `00001-todo-calendar`.\n"
        "3. **Discard** the `spike/` folder after you confirm the target."
    ),
    "pause that names the answer it waits for": (
        "Paused: Q1, confirm the intake choices. The item validates.\n"
        "Next action: Confirm Q1."
    ),
    # Codex, 2026-12-11: the question went to its native picker, not the chat.
    "finding card with a picker": (
        "**Finding 1 of 17: Production operation has no human owner**\n\n"
        "1. **Name production owner (Recommended).**\n"
        "2. **No edit:** dispute this finding with a reason.\n\n"
        "The picker also accepts another edit or “Not decided yet.”"
    ),
    "leading confirm line": (
        "Discovery is recorded, and intake validation passed.\n\n"
        "Confirm **feature / requirements-first / standard** so I can create "
        "`00001-invoice-pdf`, or specify an override."
    ),
}
# A final report, and two stored replies that asked the developer nothing.
REPORTS = {
    "final report": (
        "All work is complete. The requirements are approved, the design is "
        "approved, and the validator passes. Next action: none."
    ),
    "draft update with no request": (
        "Saving is now limited to signed-in customers. Two questions are still "
        "open, and quick allows about two, so the profile raise to standard is "
        "still worth considering. I haven't changed it.\n\nSay \"approve "
        'requirements" when you accept the draft, or send answers to the two '
        "remaining questions."
    ),
    "approval recorded, nothing asked": (
        "The requirements are approved, and the spec is now on the `standard` "
        "profile. The design will also ask about 3 to 12 questions, one at a "
        "time. I'll start with the replace-or-merge question before I draft the "
        "design."
    ),
}


def patterns() -> list[tuple[str, int, str]]:
    found = []
    for name in INTAKE_SESSIONS:
        session = json.loads((SESSIONS / f"{name}.json").read_text(encoding="utf-8"))
        for number, turn in enumerate(session["turns"], 1):
            if "expects" in turn:
                found.append((name, number, turn["expects"]))
    return found


class SessionExpectsTest(unittest.TestCase):
    def test_request_for_input_without_question_mark_continues_the_session(
        self,
    ) -> None:
        self.assertTrue(patterns())
        for name, number, pattern in patterns():
            for shape, reply in ASKS.items():
                with self.subTest(session=name, turn=number, shape=shape):
                    self.assertNotIn("?", reply)
                    self.assertIsNotNone(re.search(pattern, reply))

    def test_reply_that_asks_nothing_breaks_the_session(self) -> None:
        for name, number, pattern in patterns():
            for shape, reply in REPORTS.items():
                with self.subTest(session=name, turn=number, shape=shape):
                    self.assertIsNone(re.search(pattern, reply))


if __name__ == "__main__":
    unittest.main()
