# Plan for feature/00020-autopilot-controller-review

Purpose: finish PRD 00020 (autopilot controller review) in this worktree. The steps come from the follow-up of the cycle 1 fix pass report of 2026-12-13.

- [x] Finish PRD 00020: run the done gate (waiting for a fresh session in this worktree)
  State 2026-12-13: the review loop converged at cycle 3 (`reviews/00020-autopilot-controller-review-v1-review-3.md`, suite 3289 passed, 1 skipped). You chose to defer the one open HIGH to PRD 00116: `prd.stall` at a site other than `cap_critical` clears a stage with `critical_exited` and opens no custody (design a6-d1-1, `protocol.py:530`). `state.json` holds phase `done`, `phases_completed` ["review"].
  To finish: run `/autopilot:run-autopilot` in a fresh session here. It runs the done gate: the verified `wip` to `done` move and the batch report.
  Next time, pass the pytest command as `--gate-command` to `review-stage`: `dev/bin/release-checks` does not exist in this repo.
- [x] Check that PRD 00116 (`prds/backlog/00116-autopilot-controller-custody-discharge-v1.md`) names the a6-d1-1 rule and the test `stall_with_exited_critical_at_cap_opens_custody` (waiting for the done gate of PRD 00020)
  If it does not, add them to that PRD. The rule: a stall with an open stage that has `critical_exited` opens custody (site `cap_critical`) in the stall commit.
- [x] Look at `fable: "lost"` in the `review-close` lens close-out (waiting for the done gate of PRD 00020)
  `review-close` printed it on the cycle 3 decision gate, although Eve was never active. If `state.review_lenses` holds a stale `fable` key, find what wrote it.
  Cause found 2026-12-13: not a stale key. `_lens_states` in the installed autopilot 0.10.0 (`skills/run-autopilot/cli/review_close.py:177-190`) closes every persona that is absent from the review file `agents:` block as "lost", so a lens that was never dispatched (Eve, lens `fable`) prints `fable: "lost"`. `state.review_lenses` is null now (the per-PRD reset cleared it), so no key needs cleaning.
  Do not start `autoclaude` in this worktree. After 00020 a loop can select PRD 00015. That PRD is in `backlog/` here and in `done/` on master. The repair is PRD 00119 (selection skips PRDs done upstream) and PRD 00118 (the loop honours the worktree scope), both in the backlog on master.
  If a loop runs here in spite of that: the PRD budget counts from 2026-12-13T09:02:49Z. Set `_AUTOPILOT_PRD_BUDGET_USD` first.
  Notes for the reviewers: `reviews/00020-autopilot-controller-review-v1-fix-pass-1.md` (items 2, 5 and 7) and `meta/assumptions.md` (sections 15 to 19). They hold the seeded review closes of task 18, the three low-severity notes and the tasks without an adversarial test round.
  When the PRD is in `prds/done/`: the worktree `land-00020` continues at step 2 of its plan (`plans/next-bugfix-land-00020-on-master.md` on branch `bugfix/land-00020-on-master`): merge, suite, pull request. That merge brings the PRD folders of master into the result.
- [x] Turn loupe back on for this worktree (`/loupe:loupe-toggle`; it was switched off during the cycle 2 rework)
- [x] Delete docs/dev/tmp/00020-recovery/ (waiting for the review of PRD 00020 to converge)
  The folder holds `state-before-recovery-2026-12-13.json` (the paused state before the recovery) and `rebuild_state_00020.py`. It is the way back to the parked state, so keep it until the review converges.
  The folder is untracked scratch. Warden asks before each `rm`.
- [x] Save PRD draft docs/dev/tmp/intake-draft-autopilot-split-hygiene-imported-names/prd-draft-v1.md (waiting for the autopilot run of PRD 00020 in this worktree to end)
  The draft folder holds `idea.md`, `discovery.md` and `prd-draft-v1.md` (title: Split-hygiene step keeps a name that another file imports; `Scope: repo`). No number is claimed. The two skills stopped their save because `autopilot/state.json` is present here.
  To save: run step 5 of `/elicit-requirements` for the item and step 6 of `/create-prd` for the PRD. Both commit on master. A session in a checkout without an autopilot run can do this earlier.
  Run the grounding gate again before the save: `python3 ~/.agents/skills/create-prd/scripts/ground_prd.py --root <master checkout> <draft>`. It passed on 2026-12-13 against master `42b3045` (0 blocking). PRD 00020 lands first and seals the delivery pins again, so the line numbers and receipts can change.
  The draft keeps one `(guess)`: the 00015 procedure receipt takes the re-seal procedure of PRD 00113. The discovery review was skipped on purpose.
  The folder is untracked scratch, and `purge-devtmp` can remove it. The lines below are sufficient to write the draft again.
  Evidence, 2026-12-13, task 18 of PRD 00020: `check_split_hygiene.py` of the installed autopilot 0.10.0 (`skills/work/scripts/`) printed `UNUSED | tests/autopilot/controller_review_support.py:171 | PRD_SCOPE | module-level binding never read in this file` and gave exit code 1. `tests/autopilot/test_controller_review.py:452` imports `PRD_SCOPE` and reads it at lines 475 and 676.
  Cause: `unused_bindings` looks for a read in the same file only. It skips `conftest.py`, but not a shared support module below `tests/`. The fix dispatch that follows can only delete, so it would break the importer. No fix was dispatched.
  The checker is a host tool: `plugins/autopilot/skills/work/references/style-gate.md` names it and the port inventory lists it as UTIL-016, but `plugins/` and `tools/` hold no such file, here or on origin/master. The source repository `buvis/claude-autopilot` is frozen.
  Repair in the draft: a new section "Split-hygiene importer check" in `style-gate.md` removes an `UNUSED` line when another Python file imports the name. It applies to the checker route and to the reading route. A prose pin test, a changelog line and a re-seal of the 00015 procedure receipt go with it.
- [x] Triage hold stubs 00119-00143 in prds/hold/ (minted by the done gate of PRD 00020; promote or close each). Number clash: the plan above names master PRD 00119 (selection skips PRDs done upstream), and a stub here now has 00119. Renumber one before the land-00020 merge
>>> - [ ] Fix the false 'lost' lens in the autopilot review-close (waiting for the user: the code is the installed plugin and the frozen buvis/claude-autopilot source, so a PRD in agent-plugins plugins/autopilot or a thaw must come first). _lens_states (cli/review_close.py:177-190) closes a persona that was never dispatched as 'lost'; it should close it as not-dispatched or skip it
  2026-12-16: the user chose the port. PRD 00146 is in the backlog on master at `18d79b64`. The open work is implementation after PRD 00020 lands. The cycle 3 replay verified that declaring Eve disabled reports her as skipped and preserves a real missing dispatch as lost.
  State 2026-12-22 21:58: PRD 00020 landed on master (PR #42), so implementation can start. A run already exists in the worktree `~/git/src/worktrees/agent-plugins/feature-00020-autopilot-controller-review`, branch `bugfix/autopilot-inactive-reviewers-retry` at `419cbeea`. `state.json` holds phase `build`, 0 tasks. Its last write was 2026-12-20 21:43.
  To continue: run `/autopilot:run-autopilot` in a fresh session in that worktree. Read `autopilot/reports/00146-build-progress.md` first. Do not run `branch-diff.sh` again: it emits more than one million tokens.
  The first attempt (`bugfix/autopilot-inactive-reviewers`, `8c35a08a`) has a test and a fix. It stopped because the served model of one worker was not recorded. The retry does not use that code.

After PRD 00020 is done, I can start PRD 00118 in its own worktree from master
