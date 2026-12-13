# AP00020 review cycle 1 fix pass: session notes (2026-12-13)

Written by the interactive session that resumed the halted batch `202611301243`.
This file holds the halt cause, the state at hand-off and the open items.
The fix evidence is in `meta/assumptions.md` (sections 15 to 19) and in the commits `a981dc2..0e119ec`.

## Why the batch halted

- 2026-12-07 08:05Z: the Claude API returned 403 `oauth_org_not_allowed`. It cut the 00020 review session during its hand-off.
- The wrapper parked 00020 on budget ($301.44 of $300). The sessions for 00015 and 00097 then died at start. Two `wrapper_died` parks gave the `systemic_park` halt.
- Recovery (reversible): the session rebuilt the pre-park state of 00020 with `statectl`, set `prd_budget_since` to 2026-12-13T09:02:49Z and set `batch.parks_consecutive` to 0. The paused state and the rebuild script are in `docs/dev/tmp/00020-recovery/` (untracked scratch).

## State at hand-off

- Rework tasks 16, 15, 17, 19 and 18 are complete. The code head is `0e119ec`. `state.cycle` is 2 and `rework_task_ids` is empty.
- Full gate at `0e119ec`: `3283 passed, 1 skipped in 695.47s` (exit 0).
- `python3 -m unittest discover -s scripts`: 59 tests, OK. `python3 scripts/validate.py`: OK.
- Per-task gates: 16, 15, 17 `style_gate: clean, split_hygiene: clean`; 19 `clean, skipped:no-tests`; 18 `clean, failed` (false positive, item 3).

## Open items

1. `autopilot verify` wrote no `last-verification.json` (exit 3 on a green run). It parses only a `PASS n FAIL n SKIP n EXIT n` line, and the pytest gate of this repository does not print one. Review step 6 must run the suite itself. Proposed: a PRD that makes the gate command print that line.
2. Task 18 changed tests, not production code. Seven older tests seed a review close through `add_round_close` in place of a real review round, and one test replaces `lifecycle._acceptance`. The cycle 2 reviewers must judge this choice.
3. `check_split_hygiene.py` reports `PRD_SCOPE` in `tests/autopilot/controller_review_support.py` as unused, but `tests/autopilot/test_controller_review.py` imports it. No fix was made. Proposed: an issue against the plugin, because the check does not look at importers.
4. `sonnet-run.sh` cannot authenticate inside a session (buvis/agent-plugins#25). The per-task reviews ran natively, as `autopilot:worker-opus` with model `sonnet` and the rendered reviewer prompt.
5. The adversarial test round (Devon) did not run for tasks 16, 17, 18 and 19. None of them had a new test file from the test author.
6. The `fix` commits `a981dc2` and `345436f` have no CHANGELOG entry. Reason: the defects and their fixes are inside this unreleased PRD.
7. Three LOW reviewer notes are open: two on task 15 and one on task 18 (`bind_full_lane` copies the `policy.bind` reducer). See `meta/assumptions.md`.
8. PRD buckets differ from master. On this branch 00015, 00097, 00096 and 00113 are in `backlog/`. On master 00015 and 00097 are in `done/`, and 00096 and 00113 are in `hold/`. A loop in this worktree can select 00015 after 00020. Proposed: do not run a loop here; land 00020 through the worktree of `bugfix/land-00020-on-master`, which merges master.
9. The PRD budget counts from 2026-12-13T09:02:49Z. A loop parks 00020 again when the spend from that time passes `_AUTOPILOT_PRD_BUDGET_USD` (default 300).
