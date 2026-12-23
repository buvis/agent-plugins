# Plan for bugfix/00015-review-4

Scope: land PR #41 (the review-4 fixes of PRD 00015) on master, file its follow-ups as PRDs, then remove the
two PRD 00015 branches and this worktree. (An agent wrote this line on 2026-12-22 from the steps below. The
person can change it.)

Source: the final report of 2026-12-13 and
`docs/dev/project-management/reviews/00015-autopilot-workflow-parity-v1-review-4.md`, section Outcome.
Reviewed on 2026-12-22: the finished steps come first, then the open steps in execution order. The earlier text is in
`git show f583776e:docs/dev/project-management/plans/next-bugfix-00015-review-4.md`.

- [x] Finish review cycle 5 of PRD 00015
      Done 2026-12-13: review 5 saved (commit `d65943b8`), 12 findings, none High after adjudication.
      Reviewed head `9598867a`. File: `docs/dev/project-management/reviews/00015-autopilot-workflow-parity-v1-review-5.md`.
- [x] Decide: how to merge PR #41 so that the commit named by the AP00015 receipt stays on master
      Answer of the user, 2026-12-13: a merge commit. No squash and no rebase.
      The rule is in `AGENTS.md` on master since `6cccde58`.
- [x] Decide on review 5 rows R2, R9, R10: fix on this branch or accept and merge
      Done 2026-12-13: fixed on this branch in `c622ff78`. The patch review found nothing.
- [x] Record the follow-ups of review 5
      Done 2026-12-16 in commit `0243975e`: ledger rows for R4, R6, R7, R11, R12. R8 is in the re-seal task of
      backlog PRD 00119. Rows R1, R3 and R5 are in the draft of the step "Save PRD draft discovery-review-5..." below.
- [x] Remove the leftover directory of worktree bugfix-00015-follow-ups
      Done: the user approved warrant `03cfae20e1f86b1e024cc35e09b32a3e`. Checked 2026-12-22: the directory is gone.
      The branch is gone, local and remote. Its tip was `51892267`; `7f8099b2` held the fix.
      Master has a stronger fix (`plugins/autopilot/scripts/reports.py:67`), and review 3 discarded the comment row.
- [x] Purge the cycle-4 temp files
      Dropped 2026-12-13: `/purge-devtmp` works by age (seven days) and takes no path filter.
      All of `docs/dev/tmp/` goes when this worktree is removed (last step).
- [x] Decide: how to end the need of CI for branch feature/00015-autopilot-workflow-parity
      Cause: eleven test files below `tests/autopilot` read nine old commits by id (`git show <id>:<path>`), for
      example `test_procedures.py:654` (`d2070148`). Only that branch held them: PR #32 was a squash (`7d0ceda6`).
      CI fetches all branches and tags (`fetch-depth: 0`), so the tests pass only while a remote ref holds the commits.
      2026-12-20: an agent deleted the branch after a check of the receipts and the source map only. The `Validate`
      run of PR #41 then failed with 111 tests, each on a missing commit. The branch was restored at `84cd633e`.
      Answer of the user, 2026-12-22: option 1, join the history through PR #41.
      Option 1: join the branch into the history of master with a merge that changes no file (`git merge -s ours`),
      made on this branch, so that it lands with the merge commit of PR #41. Master did this for PRD 00020
      (`9021c996`). Cost: 154 more commits in the history of master, and that cannot be undone.
      Not chosen: option 2, a tag on `84cd633e`; option 3, keep the branch and say so in `AGENTS.md`; option 4, a
      PRD that makes the eleven test files read stored base text and not old commits.
      Done 2026-12-22: merge `d9fc2a21` on this branch (parents `de18e7fb` and `84cd633e`, no file changed).
      Checks at `d9fc2a21`: no commit that `tests`, `tools`, `plugins` or `scripts` name by id is outside the history
      of this branch (on master, nine are outside). The source map check and the contract check pass.
      `test_helper_provenance_real.py`, `test_helper_provenance.py` and `test_procedures.py`: 379 passed, 1 skipped.
- [x] Merge PR #41 with a merge commit
      Done 2026-12-23 13:24 UTC by the user: merge commit `137b9275` on master (parents `7c029fab` and `87c375ee`).
      Head `87c375ee` passed all six checks on 2026-12-22.
      Checked 2026-12-23 on `origin/master`: `7e42344c` (named by the three receipts) is in the history, and no
      commit that `tests`, `tools`, `plugins` or `scripts` name by id is outside it.
      Not seen by the four reviewers: `c622ff78` (patch review only), the merge `0ff03616`, the two re-seals and
      the merge `d9fc2a21`.
- [x] Filed PRD 00148 (scope: repo)
      Done 2026-12-23: `docs/dev/project-management/prds/backlog/00148-autopilot-dirty-paths-in-dirty-tree-refusal-v1.md`,
      commits `942a04f0` (intake item) and `0438db59` (PRD) on master. Source: review 4, row R13.
      Skills: `elicit-requirements`, then `create-prd`. `review-discovery-doc` was skipped (rule of `/follow-up`).
      Answer of the user, 2026-12-22: the state file of this worktree is a leftover, so it did not stop the save.
      Decided in the PRD: its own PRD, no cap of the list, a re-seal in two commits.
- [x] Filed PRD 00149 (scope: repo)
      Done 2026-12-23: `docs/dev/project-management/prds/backlog/00149-autopilot-runner-signal-window-and-text-conflicts-v1.md`,
      commits `7a6914bf` (intake item) and `70d43620` (PRD) on master. Source: review 5, rows R1, R3 and R5.
      Skills: `elicit-requirements`, then `create-prd`. `review-discovery-doc` was skipped (rule of `/follow-up`).
      Decided in the PRD: one PRD with three fixes and one re-seal. R1: early traps in `capture_run`. R3: the code
      is the reference, and the row stays for a caller with no native route. R5: on a local run the facade writes
      the `--artifact` file.
      Measured 2026-12-23: the new signal test fails on master (exit -15, -2, -1, backend alive) and passes on a
      copy of the runner with the fix (143, 130, 129). It pins the copilot route only: the trace recipe stops the
      runner of the codex route before it starts codex.
- [x] Delete branch feature/00015-autopilot-workflow-parity
      Done 2026-12-23, after the merge of PR #41: deleted on the remote and locally. Its tip was `84cd633e`.
      Checked first on `origin/master` at `70d43620`: 13 commits are named by a 40-digit id in `tests`, `tools`,
      `plugins` and `scripts`, and 0 of them are outside the history. `84cd633e` is in the history of master.
      No open pull request has this branch, and no file in `tests`, `tools`, `plugins`, `scripts` or `.github`
      names it. To get the branch back: `git push origin 84cd633e:refs/heads/feature/00015-autopilot-workflow-parity`.
- [x] Delete branch bugfix/00015-review-4, then remove this worktree and this plan
      2026-12-23: `git rev-list --count origin/master..origin/bugfix/00015-review-4` printed 0, and the branch is
      deleted on the remote. The local branch is deleted after this commit: the worktree goes to a detached HEAD.
      The commit after this one removes this plan from master, as `8821d6cf` did for PRD 00020.
      NOT DONE BY THE AGENT: the removal of the worktree directory
      `~/git/src/worktrees/agent-plugins/feature-00015-autopilot-workflow-parity` (it has the name of the old
      feature branch). `git worktree remove` fails in the sandbox. A warrant request for `/bin/rm -rf <directory>`
      follows this commit, and the user approves it. After that, `git worktree prune` removes the record.
      The removal deletes the gitignored files of this worktree: the two saved drafts in `docs/dev/tmp/` and the
      autopilot state file. The state file holds the only batch row of PRD 00015 (batch 202611301243: 3 cycles,
      44 autonomous decisions, 24 of 24 tasks, lane full). The state file of worktree
      `archive-00020-controller-review` has the same batch id, but only the row of PRD 00020.
