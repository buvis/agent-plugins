# Plan for bugfix/00015-review-4

Follow-up of review cycle 4 of PRD 00015 (PR #41). Source: the final report of 2026-12-13 and
`docs/dev/project-management/reviews/00015-autopilot-workflow-parity-v1-review-4.md`, section Outcome.

- [x] Finish review cycle 5 of PRD 00015 (waiting for the review session that runs in this worktree)
      Staged 2026-12-13 22:16, cycle id `00015c5`, reviewed head `9598867a`, range `84cd633e..9598867a`.
      The result goes to `docs/dev/project-management/reviews/00015-autopilot-workflow-parity-v1-review-5.md`.
      If the cycle does not converge: fix the confirmed rows on this branch, then run cycle 6 in a fresh session.
      Done 2026-12-13: review 5 saved (commit d65943b8), 12 findings, none High after adjudication.
- [x] Decide: how to merge PR #41 so that the commit named by the AP00015 receipt stays on master
      Fact: `docs/dev/project-management/autopilot/reports/00015-procedure-delivery-receipts.json` names
      `package_revision` `c973f857`. Only branch `bugfix/00015-review-4` holds that commit.
      The map check must resolve it (`tools/autopilot/helper_map_successor.py:217`, `git cat-file -e`),
      and `tests/autopilot` runs that check in CI. CI fetches all branches (`fetch-depth: 0`), so the
      check passes only while a remote branch holds the commit. A squash or a rebase merge gives new commit ids.
      The same is true on master today: its receipt names `0625674`, which only
      `feature/00015-autopilot-workflow-parity` holds (PR #32 was a squash). Read from the code, not proven by a deletion.
      Option 1 (recommended): merge PR #41 with a merge commit. `c973f857` is then on master. No more work.
      Option 2: squash, then re-seal on master. One chore commit sets `package_revision` to the squash commit,
      regenerates `tools/autopilot/source-map.json` and re-pins `OTHER_ASSETS_SHA`. The branches stay until it lands.
      Option 3: squash and keep both branches on the remote, as after PR #32. Master CI then depends on them.
      Option 4: a PRD that changes the check so that it does not need the commit. It changes the receipt tools and their pins.
      Answer of the user, 2026-12-13: option 1, a merge commit.
- [ ] Merge PR #41 (waiting for the user; CI must pass at the PR head first)
      Use "Create a merge commit". Do not squash and do not rebase (decided 2026-12-13, step above).
      State 2026-12-13 23:16: review 5 rows R2, R9, R10 are fixed in `c622ff78`. The patch review found nothing.
      The four reviewers did not review that commit; review 5, section Outcome, records this.
      State 2026-12-20: master landed PRD 00020 with its own re-seal, and the PR conflicted in the three seal files.
      Master is merged into this branch (`0ff03616`) and the seal is new: `7e42344c` pins the merge, `34eabf08` pins
      `7e42344c`. The three receipts (00018, 00014, 00015) now name `7e42344c`. Full suite at `7e42344c`: 4626 passed, 1 skipped.
      After the merge, `git merge-base --is-ancestor 7e42344c origin/master` must exit 0.
      Merge soon: the next re-seal that lands on master makes this PR conflict again, and the seal must then be made again.
      CI note: the push that removed the conflict started CodeQL only. GitHub computed the merge state 13 minutes later
      and started no `Validate` run for that push. A later push starts it: check `gh run list --workflow Validate`.
      `Validate` run 50673997295 at `9fb49f5b` failed (111 tests) only because the old feature branch was deleted for
      about 30 minutes (step below). The agent token cannot re-run a run; a push starts a new one.
- [ ] Delete branch feature/00015-autopilot-workflow-parity (waiting for the user: decision below)
      DO NOT DELETE THIS BRANCH NOW. CI on master and on each pull request needs it.
      Eleven test files below `tests/autopilot` read nine old commits by id (`git show <id>:<path>`), for example
      `test_procedures.py:654` (`d2070148`). Only this branch holds them: PR #32 was a squash (`7d0ceda6`).
      CI fetches all branches, so the tests pass only while the branch is on the remote.
      2026-12-20: an agent deleted the branch after a check of the receipts and the source map only. The `Validate`
      run of PR #41 then failed with 111 tests, each on a missing commit. The branch is back on the remote and locally
      at `84cd633e`. The receipt check (`package_revision` is in master) is necessary but not sufficient.
      Full check before any deletion: list each 40-digit id in `tests`, `tools`, `plugins` and `scripts` of
      `origin/master` that is a commit, and make sure that `git merge-base --is-ancestor <id> origin/master` exits 0.
      Decision for the user (not asked yet), three options:
      Option 1 (recommended): join the branch into the history of master with a merge that changes no file
      (`git merge -s ours`), through its own pull request and a merge commit. Master did this for PRD 00020
      (`9021c996`). Then the branch can go. Cost: 154 more commits in the history of master.
      Option 2: keep the branch on the remote and say so in `AGENTS.md`. No history change, but CI depends on a
      branch that looks stale, and a clone without it fails the tests.
      Option 3: a PRD that makes the eleven test files read stored base text and not old commits. It removes the
      cause, but it changes many tests and needs a review cycle.
- [x] Purge the cycle-4 temp files (review cycle 5 has ended; the cycle-5 files `docs/dev/tmp/*00015c5*` go with them after the final cycle)
      Mine, all gitignored: `docs/dev/tmp/*00015c4*` and `docs/dev/tmp/pat-00015c4/`. Use `/purge-devtmp`.
      Keep `docs/dev/tmp/discovery-dirty-paths-in-dirty-tree-refusal.md` until the step below is done.
      Older, not from cycle 4: the `__pycache__` directories below `plugins/autopilot`, `scripts`,
      `tests/autopilot` and `tools/autopilot`, and `tools/autopilot/source-map.json.lock`.
      Dropped 2026-12-13: `/purge-devtmp` works by age (seven days) and takes no path filter, so it cannot
      purge only these files today. Dry run for this worktree: 727 stale files, 74 fresh files kept; not applied.
      All of `docs/dev/tmp/` goes when this worktree is removed after the merge (step above).
- [ ] Save PRD draft docs/dev/tmp/discovery-dirty-paths-in-dirty-tree-refusal.md (waiting for the user: the autopilot state file in this worktree stops the save)
      The draft is a discovery document: list the dirty paths in the `dirty-tree` refusal of the verify call.
      `elicit-requirements` and `create-prd` stop a save while `docs/dev/project-management/autopilot/state.json`
      is present in the worktree of the session. It is present here (last change 2026-12-10, batch 202611301243)
      and in the main checkout. The review session has ended, so no run is active here.
      2026-12-20: the file still names PRD 00015 in phase build. The batch went on elsewhere: PRD 00020 was built in
      worktree `feature-00020-autopilot-controller-review` and is on master. The file here is stale, but the skills
      stop on its presence, so the save still needs the word of the user.
      The draft has no number. Numbers above 00122 are in use on other refs.
      To save: the user confirms that the state file here is a leftover, or starts a session in a checkout
      without that file. Then run `/elicit-requirements <absolute path of the draft>` and
      `/create-prd <number>` with `Scope: repo`. An agent cannot create a full worktree of this repository in
      the sandbox (`git worktree add` fails on a `.claude/settings.json` fixture): use a sparse one, or the host.
      `docs/dev/tmp/` is gitignored: do not purge the draft before the save.
      Facts, if the draft is lost: `plugins/autopilot/scripts/verification.py:508-509` drops the list that
      `_dirty_check` returns. `tests/autopilot/test_cycle1_boundaries_verify.py:152` pins the exact refusal.
      PR #41 only documents the two git commands that list the paths
      (`plugins/autopilot/skills/work/references/final-verification.md`). Review 4, row R13.
      Open: its own PRD, or a task of backlog PRD 00021 or hold PRD 00096. Neither names the dirty paths today.
- [x] Remove the leftover directory of worktree bugfix-00015-follow-ups (waiting for the user: warrant 03cfae20e1f86b1e024cc35e09b32a3e)
      On the host, run `~/bin/warrant approve 03cfae20e1f86b1e024cc35e09b32a3e`.
      It runs `/bin/rm -rf ~/git/src/worktrees/agent-plugins/bugfix-00015-follow-ups`.
      `git worktree remove` unregistered the worktree and deleted part of it. Then the sandbox denied a delete.
      The branch is gone, local and remote (2026-12-13). Its tip was `51892267`; `7f8099b2` held the fix.
      Master has a stronger fix (`plugins/autopilot/scripts/reports.py:67`), and review 3 discarded the comment row.
- [x] Decide on review 5 rows R2, R9, R10 (waiting for the user): fix on this branch or accept and merge
- [x] Record follow-ups of review 5 (settled rows R4, R6, R7, R11, R12 to the ledger; R3 dispatch-contract.md:56 vs route_unavailable; R5 step 6 wording; R1 trap window; R8 AP00015 receipt missing in the re-seal task of backlog PRD 00119)
>>> - [ ] Save PRD draft docs/dev/tmp/discovery-review-5-follow-ups-of-prd-00015.md (waiting for the user: the autopilot state file in this worktree stops the save)
      Rows R1 (runner trap window), R3 (`dispatch-contract.md:56` FAILED vs `route_unavailable`) and R5 (step 3 and step 6 wording of the suite run) of review 5.
      Same blocker and same way to save as the step "Save PRD draft docs/dev/tmp/discovery-dirty-paths..." above: `/elicit-requirements <absolute path>`, then `/create-prd <number>` with `Scope: repo`.
      Done 2026-12-16: ledger rows for R4, R6, R7, R11, R12 (commit 0243975e); R8 added to the re-seal task of backlog PRD 00119 (same commit).
      `docs/dev/tmp/` is gitignored: do not purge the draft before the save.
- [ ] Delete branch bugfix/00015-review-4 and remove this worktree (waiting for the merge of PR #41)
      It also waits for the two "Save PRD draft" steps.
      First: `git merge-base --is-ancestor 7e42344c origin/master` must exit 0, and the full check of the step
      "Delete branch feature/00015-autopilot-workflow-parity" must find no commit outside master.
      Then delete the branch on the remote and locally.
      The worktree directory has the name of the old feature branch (`feature-00015-autopilot-workflow-parity`).
      Both drafts are in its gitignored `docs/dev/tmp/`: save them before the removal.
      `git worktree remove` fails in the sandbox: run `git worktree prune`, then request `/bin/rm -rf <directory>` through warrant.
