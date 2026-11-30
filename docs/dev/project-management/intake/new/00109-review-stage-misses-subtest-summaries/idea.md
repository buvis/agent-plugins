# Idea: review-stage misses pytest summaries that carry subtest counts

Recorded 2026-11-30 from the AP 00014 v2 attempt-3 review (batch 202611291453). Not a code change in the frozen buvis/claude-autopilot: fix it in the port, with PRD 00015.

## Problem

The AP 00014 suite uses `unittest` `subTest`. Pytest then adds a `N subtests passed` part to the final summary line. The installed autopilot 0.10.0 `review-stage` (`skills/run-autopilot/cli/review_stage.py`) did not read the counts from that line, so the review context said "counts unavailable" while the gate was green. Review-1 finding R16 shows the effect.

A related gap: `replay_tests_against_base.py` `RESULT_RE` has no `SUBFAIL` alternative, so a subtest failure at the base reads as a pass in fail-first replay rows (review-1 R17).

## Proposed change

- Parse the pytest summary line with the optional `subtests passed` and `subtests failed` parts. Count a subtest failure as a failure.
- Teach the replay parser `SUBFAIL`.
- Add regression cases with real pytest summary lines that hold subtest parts.

## Open questions

- Confirm the exact line that `review-stage` reads, and the pytest version in `tools/autopilot/requirements-test.txt`, before you fix it.
