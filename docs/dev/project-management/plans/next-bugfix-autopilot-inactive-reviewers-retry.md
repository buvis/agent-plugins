# Plan for bugfix/autopilot-inactive-reviewers-retry

Scope: PRD 00146 only.
- [x] Run the completion review of PRD 00146 until it passes
- [x] Finalize PRD 00146: run /autopilot:run-autopilot in a new session
  Check: the PRD is in `prds/done/`, and the batch deferred record holds review finding R9 (provenance test file size).
  The same record holds two follow-ups outside this plan. Carl's dead model pin stays open. The review-skill PRD was dropped on 2026-12-27 (not worth the work).
- [x] Merge master and re-seal the delivery pins
  PR #41 merged on 2026-12-23 (`137b9275`). It edits the same review skill, delivery receipt and `source-map.json`.
  After the merge, re-run the receipt commands and set `package_revision`.
  Then run `tools/autopilot/update_helper_map.py`.
  Line references that moved need new `destination_line` values. See `autopilot/reports/00146-build-progress.md`.
  The generator cannot move line references. The build used a script with `map_slice.replace_atomically`.
  Do not hand-edit `source-map.json` and do not load all of it into context (`autopilot/reports/00146-planning-blocker.md`).
  If the update needs one of these two actions, stop and record the reason.
  Run the full suite and `python3 scripts/validate.py` again.
  The full suite command: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot`. The default `python3` has no pytest.
  Done 2026-12-27: `996b985c`, `5c9d346b`, `56e43d0f`. Full suite 4627 passed, 1 skipped. `validate.py` passed.
>>> - [ ] Merge pull request #45 with a merge commit (waiting for the user)
  Wait check: `test "$(gh pr view 45 --json state -q .state)" = MERGED`
  Why: #44 put the content on `master` on 2026-12-27, but as a squash (`9f008473`). The delivery receipts on `master` name `5c9d346b`, and only this branch holds that commit.
  Do: check that CI is green, then merge with `gh pr merge 45 --repo buvis/agent-plugins --merge`. Do not squash or rebase. Do not delete the branch before the check passes.
  Check: `git merge-base --is-ancestor 5c9d346b origin/master` exits 0.
  Order: the merge changes the public `master`, so the user does it or approves it.
- [ ] Finish 'Run PRD 00146' in the 00020 plan (waiting for a session there)
  Wait check: `grep -qE "\[x\] Run PRD 00146" /Users/bob/git/src/worktrees/agent-plugins/archive-00020-controller-review/docs/dev/project-management/plans/next-feature-00020-autopilot-controller-review.md`
  Why: that plan still says the build has not started. A session in this worktree cannot write there.
  Do: in `~/git/src/worktrees/agent-plugins/archive-00020-controller-review`, open `plans/next-feature-00020-autopilot-controller-review.md`.
  Do: run `plan.mjs done` on the step "Run PRD 00146" and add the merge commit to its details.
  Check: the step shows `[x]`.
  Order: it needs the merge of the pull request.
