# Runner signal window and two text conflicts (review 5 of PRD 00015)

Status: processed, specced as PRD 00149. Recorded 2026-12-23.

Drafted 2026-12-16 by `/follow-up` from the outcome of review cycle 5 of PRD 00015
(`docs/dev/project-management/reviews/00015-autopilot-workflow-parity-v1-review-5.md`, rows R1, R3 and R5, each
adjudicated as a follow-up). The save waited for the merge of PR #41 (merge commit `137b9275`, 2026-12-23).

## Idea (from the follow-up list of review 5)

Three rows of review 5 stay open after PR #41. All three change shipped bytes below `plugins/autopilot`, so each
needs a re-seal of the delivery pins.

- R1 (runner): `capture_run` in `plugins/autopilot/skills/use-codex/scripts/codex-run.sh` sets no trap between the
  backend launch and `arm_abort`. A TERM to the group of the runner in that window ends the runner and leaves the
  backend, which has its own session. Proposed fix: arm the traps before the launch with a deferred pid.
- R3 (text): `plugins/autopilot/skills/use-codex/references/dispatch-contract.md` says that an auth-expired failure is
  marked FAILED with no fallback. The runner-auth route text says that an auth failure on a non-zero exit is
  `route_unavailable`: the lane goes to the native agent at the same model.
- R5 (text): step 3 of `plugins/autopilot/skills/review-work-completion/SKILL.md` calls the local verification the
  only suite run. Step 6 runs it again on `counts unavailable` and calls the facade the sole writer of
  `last-verification.json`.

Open in the draft: one PRD or three. Proposed: one PRD, three tasks, one re-seal at the end.
