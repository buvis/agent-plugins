# Idea: `autopilot enter` still reports the batch as closed after the mint

Recorded 2026-12-25 from a gems run of `/autopilot:run-autopilot 00278-...` (installed autopilot 0.10.0), over a `state.json` that a finished batch left (`phase: "done"`, `next_phase: ""`).

## Problem

`enter` stops with `stop: "batch_init"` and says: mint `state.batch` with statectl, then run `enter` again. After the mint, the second `enter` returns the same stop. `cli/enter.py` (the batch step) decides "closed" from `phase` and `next_phase` only, so a new `batch.id` changes nothing. `phase-build.md` Phase 0 gives no step that changes them.

The driver ran `autopilot phase-done --outcome more_prds`. It applied the per-PRD reset and set `phase: "build"`, and `enter` then passed.

## Proposed change

- `enter` mints the batch itself on a closed batch, and applies the per-PRD reset in the same write. Or `phase-build.md` names the `phase-done --outcome more_prds` step.
- Regression case: `enter --prd B` over a closed state passes after the documented steps, with no hand-written phase field.

## Related

A gems session saw this. Another defect of the same step chain (no per-PRD reset for a named PRD) is in intake 00122, `enter-prd-skips-per-prd-reset`. Specify both together.
