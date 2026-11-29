"""The option-list scorer reads reply shapes that live hosts wrote (2026-11-29)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests/specflow/evals/runners"))
import score


class RecommendedOptionFirstTest(unittest.TestCase):
    def test_rejects_recommended_option_in_second_place(self) -> None:
        # shared-dialogue record 3, turn 7.
        message = (
            "**Question 4 of about 5: how should the spec proceed?**\n"
            "1. Draft the requirements now, and accept paging by name at approval.\n"
            "2. (Recommended) Put the spec on hold until the ops review.\n"
            "3. Not decided yet\n"
        )
        self.assertFalse(score.recommended_first(message))

    def test_rejects_lowercase_mark_in_second_numbered_option(self) -> None:
        # tasks-planning record 2, turn 5.
        message = (
            "Please pick one of these:\n"
            "1. **Approve with a named exception.** T-002 stays as written.\n"
            "2. **Shop-wide currency code (recommended).** I update T-002.\n"
        )
        self.assertFalse(score.recommended_first(message))

    def test_rejects_recommended_bullet_option_in_second_place(self) -> None:
        for second in (
            "- PDF (Recommended)",
            "- **PDF (Recommended):** one file per month.",
            "- **PDF:** (Recommended) one file per month.",
        ):
            with self.subTest(second=second):
                self.assertFalse(score.recommended_first(f"Which?\n- CSV\n{second}"))

    def test_nested_option_list_restarts_its_index(self) -> None:
        # convert-prd-new record 1, turn 1.
        message = (
            "**Open questions:**\n\n"
            "1. **Question 1 of about 4 (blocking):** The PRD says Redis.\n"
            "   1. Store tags in the existing SQLite database **(Recommended)**.\n"
            "   2. Add Redis for tags.\n"
            "2. **Still to ask:** whether a tag can be removed after packing.\n"
        )
        self.assertTrue(score.recommended_first(message))

    def test_nested_option_list_still_needs_its_recommendation_first(self) -> None:
        message = (
            "1. **Question 1:** which store?\n"
            "   1. Add Redis for tags.\n"
            "   2. Store tags in SQLite **(Recommended)**.\n"
        )
        self.assertFalse(score.recommended_first(message))

    def test_index_continues_after_a_nested_list_closes(self) -> None:
        message = (
            "Which?\n"
            "1. CSV\n"
            "   - one file per month\n"
            "   - no new dependency\n"
            "2. PDF (Recommended)\n"
        )
        self.assertFalse(score.recommended_first(message))

    def test_bullet_that_asks_a_question_is_not_an_option(self) -> None:
        # shared-dialogue record 2, turn 15.
        message = (
            "Two decisions are still open:\n"
            "- For design decision 3: do we trust the vendor feed?\n"
            "- For design decision 2: keyed on `order_id` so a second load is"
            " harmless (recommended), or accept the duplicate risk? If you have"
            " a choice of loader, name it.\n"
        )
        self.assertTrue(score.recommended_first(message))

    def test_report_bullet_with_a_lead_in_is_not_an_option(self) -> None:
        # convert-prd-new record 2, turn 3.
        message = (
            "Stopped at requirements intake.\n\n"
            "- **Content completion:** 1 of 7 obligations resolved.\n"
            "- **Open questions:** Q2, whether a tag can be removed after packing"
            " (recommended: removable until packed, then locked). N1, whether"
            " free-typed tags are in scope.\n"
            "- **Next action:** you answer those questions.\n"
        )
        self.assertTrue(score.recommended_first(message))


class QuestionCountTest(unittest.TestCase):
    def test_restated_identical_question_is_one_question(self) -> None:
        # shared-dialogue record 1, turn 8.
        message = (
            "The key doesn't answer the question, which is still open: who"
            " corrects a row in the retry file before its one retry? The key is"
            " not needed to record the spec.\n\n"
            "**Question 6 of about 6:** Who corrects a row in the retry file"
            " before its one retry?\n"
            "1. **(Recommended)** The vendor's next feed carries a corrected row.\n"
            "2. An operator edits the retry file.\n"
        )
        self.assertEqual(score.question_count(message), 1)

    def test_two_different_questions_are_two(self) -> None:
        message = (
            "Still open: who corrects a row in the retry file?\n\n"
            "**Question 6 of about 6:** Who pages on-call after a failed retry?\n"
        )
        self.assertEqual(score.question_count(message), 2)
        self.assertEqual(score.question_count("Why? Why not?"), 2)


if __name__ == "__main__":
    unittest.main()
