# Idea: `autopilot enter` still reports the batch as closed after the mint

Recorded 2026-12-25 from a gems run of `/autopilot:run-autopilot 00278-...` (installed autopilot 0.10.0), over a `state.json` that a finished batch left (`phase: "done"`, `next_phase: ""`).

## Problem

`enter` stops with `stop: "batch_init"` and says: mint `state.batch` with statectl, then run `enter` again. After the mint, the second `enter` returns the same stop. `cli/enter.py` (the batch step) decides "closed" from `phase` and `next_phase` only, so a new `batch.id` changes nothing. `phase-build.md` Phase 0 gives no step that changes them.

The driver ran `autopilot phase-done --outcome more_prds`. It applied the per-PRD reset and set `phase: "build"`, and `enter` then passed.

## Proposed change

- `enter` mints the batch itself on a closed batch, and applies the per-PRD reset in the same write. Or `phase-build.md` names the `phase-done --outcome more_prds` step.
- Regression case: `enter --prd B` over a closed state passes after the documented steps, with no hand-written phase field.

## Pending finalize must take precedence over selection

On 2026-12-24, agent-skills PRD 00228 was at the done gate and still in `prds/wip/`. Bare `autopilot enter` selected 00183 and reset four fields. The operator restored them with `statectl`.

- Check for pending finalize before selecting a PRD, minting a batch or resetting state. When the current PRD is still in `wip/` and `phase` is `done`, keep it selected and leave its state intact.
- Regression case: put 00183 and 00228 in `wip/`, set the current PRD to 00228 at the done gate and run bare `enter`. Check that it selects nothing new and changes no state fields. Repeat with an explicit request for another PRD.

## Reset only after the previous PRD has left the done gate

The original intake `00122-enter-prd-skips-per-prd-reset` on the Seatbelt review branch recorded the reverse problem on agent-skills PRD 00213. A legitimate switch kept the previous PRD's done phase, completed review, tasks and work start commit. A bare call also ignored the skill argument and picked 00183. Specify both cases together.

- After finalization, pass a named PRD through to `enter --prd`. When the selected PRD changes, apply the same per-PRD reset as `more_prds`.
- Regression case: after A is finalized, enter B with a lower-numbered PRD also in `wip/`. Check that only B is selected, `phase` is `build`, `tasks` and `phases_completed` are empty and `work_start_sha` is unset.
