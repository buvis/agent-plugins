# Idea: fast-track cards keep the PRD's fenced code blocks in the goal

Recorded 2026-11-29 from the gems PRD 00222 fast-track run (branch `feature/bim-naive-timezone`). Not a code change in the frozen buvis/claude-autopilot: fix it in the port, with the fast-track defects of intake 00086 (PRD 00015).

## Problem

`skills/fast-track/scripts/cards_from_prd.py` (installed autopilot 0.10.0) builds the card's `Goal` from `plan.goal_lines` (line 240). A fenced code block in the PRD (```` ``` ````, such as an exact YAML step or exact text to insert) does not reach the goal. The implementor then works from a goal without the exact text that the PRD gives. In the 00222 run the operator restored the blocks from the PRD by hand.

## Proposed change

- Keep fenced code blocks, fences included, in the goal lines that the card takes from the PRD.
- Add a regression case: a PRD whose goal section has a fenced block renders a card whose `Goal` holds the block byte for byte.

## Also dropped: Feature behavior text

Added 2026-12-24 from an agent-skills fast-track run (PRD 00231 there). The goal is the problem statement plus the task lines (`skills/run-autopilot/cli/lane.py:361`, autopilot 0.10.0). A `#### Feature:` block's `Behavior` text never reaches the card, so a task that says "as the third Feature says" points at nothing. The operator added the text to the card by hand.

- Carry the Feature blocks that a card's tasks implement into its `Goal`.
- Mind the goal line limit: the lane check counts these lines too.

## Also dropped: the Requirements list, and test-only PRDs cannot finish

Added 2026-12-25 from a gems run of PRD 00278 (installed autopilot 0.10.0). `cli/lane.py` routed the PRD to fast-track (`card_sized`).

- The card's `Goal` held the `## Problem` text and the two task lines. All seven `### Must have` requirements, with the exact test name, the exact assert and the exact literal path, were missing.
- The PRD changes docstrings and tightens tests only, so every new test is green before implementation. The card's `## Tests` section is empty, so the lane dispatches the test author and then stops on `tests-green-before-implementation`. Such a stop parks the PRD in `hold/`.
- The driver set `lane_effective: "full"` and `lane_reason: "uncardable"` by hand.

Proposed change:

- Carry the Requirements list into the card's `Goal`, or refuse to card a PRD whose requirements do not fit.
- `cards_from_prd.py` exits 2 (the documented fallback to the full lane) for a PRD that names no behavior a test can fail on, or the lane skips the red check for a test-only or docstring-only card.

## Also dropped: Solution text cited by a task

On agent-skills PRD 00228, the card contained the Problem and tasks. A task said “exactly as in Solution”. The implementer had to restore the missing page ID error message by hand.

- Carry the cited Solution text into the card or link to the exact section of the source PRD. Preserve the wording even when the text is outside a fenced block.
- Regression case: render a card from a PRD with a task that says “exactly as in Solution”. Put the required error message only in Solution. Check that the card contains the exact message or that its link resolves to the section containing it.

## Open questions

- Does the port render cards from the same script, or from a new one? Check before you fix it.
