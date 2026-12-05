# Idea: review-stage misses pytest summaries that carry subtest counts

Status: processed, specced as PRD 00108. Recorded 2026-11-30.

[Review prompt limits and subtest evidence](../../../prds/backlog/00108-autopilot-review-input-and-evidence-v1.md)

Recorded 2026-11-30 from the AP 00014 v2 attempt-3 review (batch 202611291453). Not a code change in the frozen buvis/claude-autopilot: fix it in the port, with PRD 00015.

## Problem

The AP 00014 suite uses `unittest` `subTest`. Pytest then adds a `N subtests passed` part to the final summary line. The installed autopilot 0.10.0 `review-stage` (`skills/run-autopilot/cli/review_stage.py`) did not read the counts from that line, so the review context said "counts unavailable" while the gate was green. Review-1 finding R16 shows the effect.

A related gap: `replay_tests_against_base.py` `RESULT_RE` has no `SUBFAIL` alternative, so a subtest failure at the base reads as a pass in fail-first replay rows (review-1 R17).

## Proposed change

- Parse the pytest summary line with the optional `subtests passed` and `subtests failed` parts. Count a subtest failure as a failure.
- Teach the replay parser `SUBFAIL`.
- Add regression cases with real pytest summary lines that hold subtest parts.

## Code findings

- The installed `review-stage` reads counts from `verification.run_gate`. Its parser searches stdout for the last `PASS n FAIL n SKIP n EXIT n` line. The recorded AP 00014 gate printed `2281 passed, 1 skipped, 1 xfailed, 49068 subtests passed in 730.65s (0:12:10)`. That run used unpinned `--with pytest`. `tools/autopilot/requirements-test.txt` specifies `pytest>=8,<9`, which resolved to 8.4.2 on 2026-12-04.
- The installed replay parser's `RESULT_RE` omits `SUBFAIL`. The source map assigns the replay replacement regressions to AP 00016.
