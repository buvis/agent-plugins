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
>>> - [ ] Merge PR #41 with a merge commit (waiting for the user)
      Use "Create a merge commit". Do not squash and do not rebase (step "Decide: how to merge PR #41" above).
      Checked 2026-12-22: the PR is open and mergeable with no conflict. Head `f583776e` passed all six checks on
      2026-12-20. Later commits: the merge `d9fc2a21` (no file changed) and changes of this plan only.
      Look at the checks of the newest head before the merge: `gh pr checks 41`.
      The PR lists 154 more commits since 2026-12-22: the old feature branch, joined by `d9fc2a21` (step above).
      Master is at `8821d6cf` (no commit since 2026-12-18) and is in this branch (merge `0ff03616`).
      The three receipts (00018, 00014, 00015) name `7e42344c`: `7e42344c` pins the merge of master, and `34eabf08`
      pins `7e42344c`. Full suite at `7e42344c`: 4626 passed, 1 skipped.
      Each push to this branch changes the head and starts a new `Validate` run (about 20 minutes). Wait for it.
      After the merge, `git merge-base --is-ancestor 7e42344c origin/master` must exit 0.
      Merge soon: the next re-seal that lands on master makes this PR conflict in the three seal files. The repair
      is a merge of master and two re-seal commits (the first pins the merge, the second pins the first).
      Not seen by the four reviewers: `c622ff78` (patch review only), the merge `0ff03616`, the two re-seals and
      the merge `d9fc2a21`.
      The agent token cannot re-run a workflow run. A push starts a new one.
- [ ] Save PRD draft discovery-dirty-paths-in-dirty-tree-refusal.md (waiting for PR #41)
      Path: `docs/dev/tmp/discovery-dirty-paths-in-dirty-tree-refusal.md`. It is gitignored: do not purge it.
      The draft is a discovery document: list the dirty paths in the `dirty-tree` refusal of the verify call.
      `elicit-requirements` and `create-prd` stop a save while `docs/dev/project-management/autopilot/state.json`
      is present in the worktree of the session. It is present here.
      Checked 2026-12-22: the file is of 2026-12-10. It names batch 202611301243 in phase build and lists PRD 00015
      as completed. PRD 00020, the next one of the batch, was built in another worktree and is on master.
      Answer of the user, 2026-12-22: the state file here is a leftover. Save both drafts with the normal skills
      in a session of this worktree, directly after the merge of PR #41. Do not change the state file.
      Why after the merge: the skills merge master into the current branch. Before the merge of PR #41 that puts
      new commits on the PR and starts a new CI run. After it, each such merge is a fast-forward.
      To save: `git merge --ff-only origin/master`, then `/elicit-requirements <absolute path of the draft>` and
      `/create-prd <number>` with `Scope: repo`. Skip `review-discovery-doc` (rule of `/follow-up`).
      An agent cannot create a full worktree of this repository in the sandbox (`git worktree add` fails on a
      `.claude/settings.json` fixture): use a sparse one for the commit on master, or the host.
      The draft has no number. Numbers above 00122 are in use on other refs.
      Checked 2026-12-22: no PRD and no intake item on master names `dirty-tree` or `dirty_paths`.
      `/purge-devtmp` moves files older than seven days to `docs/dev/tmp/.trash/`. If the draft is missing, look there.
      Facts, if the draft is lost: `plugins/autopilot/scripts/verification.py:508-509` drops the list that
      `_dirty_check` returns. `tests/autopilot/test_cycle1_boundaries_verify.py:152` pins the exact refusal.
      PR #41 only documents the two git commands that list the paths
      (`plugins/autopilot/skills/work/references/final-verification.md`). Review 4, row R13.
      Open: its own PRD, or a task of backlog PRD 00021 or hold PRD 00096. Neither names the dirty paths today.
- [ ] Save PRD draft discovery-review-5-follow-ups-of-prd-00015.md (waiting for PR #41)
      Path: `docs/dev/tmp/discovery-review-5-follow-ups-of-prd-00015.md`. It is gitignored: do not purge it.
      Rows R1 (runner trap window), R3 (`dispatch-contract.md:56` FAILED vs `route_unavailable`) and R5 (step 3 and
      step 6 wording of the suite run) of review 5.
      Same answer of the user and same way to save as the step "Save PRD draft discovery-dirty-paths..." above.
      Checked 2026-12-22: no PRD and no intake item on master names `route_unavailable` or `trap window`.
- [ ] Delete branch feature/00015-autopilot-workflow-parity (waiting for the merge of PR #41)
      DO NOT DELETE THIS BRANCH BEFORE THE MERGE. Until then, CI on master and on each pull request needs it.
      First, the full check on master: list each 40-digit id in `tests`, `tools`, `plugins` and `scripts` of
      `origin/master` that is a commit, and make sure that `git merge-base --is-ancestor <id> origin/master` exits 0.
      On 2026-12-22 nine such commits are outside master. After the merge of PR #41 the count must be 0.
      A check of the receipts and the source map alone is not sufficient (2026-12-20, step "Decide: how to end the
      need of CI..." above).
      Then delete the branch on the remote and locally. Its tip is `84cd633e`.
- [ ] Delete branch bugfix/00015-review-4, then remove this worktree and this plan
      It waits for the merge of PR #41 and for the two "Save PRD draft" steps: both drafts are in the gitignored
      `docs/dev/tmp/` of this worktree.
      First: `git rev-list --count origin/master..origin/bugfix/00015-review-4` must print 0.
      Then delete the branch on the remote and locally.
      This plan lands on master with PR #41. Remove it there when no step is open, as `8821d6cf` did for PRD 00020.
      The removal deletes the gitignored state file of this worktree. It holds the only batch row of PRD 00015
      (batch 202611301243: 3 cycles, 44 autonomous decisions, 24 of 24 tasks, lane full). The state file of worktree
      `archive-00020-controller-review` has the same batch id, but only the row of PRD 00020.
      The worktree directory has the name of the old feature branch (`feature-00015-autopilot-workflow-parity`).
      `git worktree remove` fails in the sandbox: run `git worktree prune`, then request `/bin/rm -rf <directory>`
      through warrant.
