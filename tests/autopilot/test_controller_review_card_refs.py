"""Fast-track card refs carry the stem of the entered PRD file (design
`f"{prd_stem}#card-{i}"`), both in `work.code_lane.cards` and in the
`card:<ref>` input grants of the staged review jobs."""

from __future__ import annotations

from controller_review_support import (
    PRD, PRD_ROOT, ReviewStageCLITest, assert_review_jobs, expected_roster,
)

from test_controller_review import SKIP, prd, two_phase_tasks

ENTERED_REF = "00002-b#card-1"


class ReviewStageCardRefTest(ReviewStageCLITest):
    lane = "fast-track"
    prd_text = prd(SKIP, ("src/app.py",))

    def test_fast_track_card_ref_carries_the_entered_prd_stem(self) -> None:
        self.assertEqual(PRD, "00002-b.md", "fixture: the harness enters 00002-b.md")
        self.reach_review()
        self.assertEqual(self.cards(), [ENTERED_REF])
        self.swap_owner("session-review")
        roster = expected_roster("fast-track", fable=False, codex=True)
        per_job = self.grants(roster, "fast-track", self.entry, self.head())
        self.assertEqual({job: f"card:{ENTERED_REF}" in refs for job, refs in per_job.items()},
                         {job: True for job in roster})
        bare = {job: sorted(ref.replace(f"card:{ENTERED_REF}", "card:card-1") for ref in refs)
                for job, refs in per_job.items()}
        self.refuse(self.owner, self.payload(bare), {"grant_not_allowed", "inputs_insufficient"})
        self.assertIs(self.stage(self.owner, self.payload(per_job))["staged"], True)
        state = self.state()
        stage = state["workflow"]["review"]["stage"]
        assert_review_jobs(state, stage, per_job)
        granted = stage["context"]["allowed_inputs"]["per_job"]
        self.assertEqual({job: f"card:{ENTERED_REF}" in refs for job, refs in granted.items()},
                         {job: True for job in roster})

    def test_stored_card_ref_follows_the_name_of_the_entered_prd_file(self) -> None:
        (self.root / PRD_ROOT / "backlog" / "00007-other.md").write_text(self.prd_text)
        self.commit("second prd")
        self.call(self.owner, "prd.enter", {"prds": ["00007-other.md"]})
        self.assertEqual(self.cards(), ["00007-other#card-1"])

    def enter(self, name: str, text: str) -> None:
        (self.root / PRD_ROOT / "backlog" / name).write_text(text)
        self.commit(f"enter {name}")
        self.call(self.owner, "prd.enter", {"prds": [name]})

    def test_stored_card_ref_keeps_a_stem_of_more_than_two_hyphen_segments(self) -> None:
        self.enter("00031-lane-cards-v2.md", self.prd_text)
        self.assertEqual(self.cards(), ["00031-lane-cards-v2#card-1"])

    def test_solo_lane_prd_stores_its_stem_qualified_card_ref(self) -> None:
        self.enter("00032-docs-only-notes.md", prd(SKIP, ("README.md",)))
        self.assertEqual(self.cards(), ["00032-docs-only-notes#card-1"])

    def test_full_lane_prd_stores_its_stem_qualified_card_ref(self) -> None:
        self.enter("00033-design-run-app.md", prd({"design": "run"}, ("src/app.py",)))
        self.assertEqual(self.cards(), ["00033-design-run-app#card-1"])

    def test_two_phase_prd_stores_one_ref_per_plan_card(self) -> None:
        self.enter("00034-two-phase-plan.md", prd(SKIP, ("src/app.py",), two_phase_tasks()))
        self.assertEqual(self.cards(), ["00034-two-phase-plan#card-1",
                                        "00034-two-phase-plan#card-2"])
