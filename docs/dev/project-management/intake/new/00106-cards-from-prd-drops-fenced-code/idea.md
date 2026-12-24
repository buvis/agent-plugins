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

## Open questions

- Does the port render cards from the same script, or from a new one? Check before you fix it.
