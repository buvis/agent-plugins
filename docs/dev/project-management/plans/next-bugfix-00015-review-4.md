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
- [ ] Merge PR #41 (waiting for the user; after the decision on review 5 rows R2, R9, R10)
      Use "Create a merge commit". Do not squash and do not rebase (decided 2026-12-13, step above).
      After the merge, `git merge-base --is-ancestor c973f857 origin/master` must exit 0.
- [ ] Delete branch feature/00015-autopilot-workflow-parity, local and remote (waiting for the merge of PR #41)
      Do not delete it before this check passes, or CI on master fails:
      read `package_revision` in the AP00015 receipt on `origin/master`, then
      `git merge-base --is-ancestor <that id> origin/master` must exit 0.
      Then run `git push origin --delete feature/00015-autopilot-workflow-parity` and
      `git branch -D feature/00015-autopilot-workflow-parity`.
      The same check applies before the deletion of `bugfix/00015-review-4`.
      This worktree directory has the name of the feature branch but holds `bugfix/00015-review-4`. Remove it after the merge.
- [ ] Purge the cycle-4 temp files (review cycle 5 has ended; the cycle-5 files `docs/dev/tmp/*00015c5*` go with them after the final cycle)
      Mine, all gitignored: `docs/dev/tmp/*00015c4*` and `docs/dev/tmp/pat-00015c4/`. Use `/purge-devtmp`.
      Keep `docs/dev/tmp/discovery-dirty-paths-in-dirty-tree-refusal.md` until the step below is done.
      Older, not from cycle 4: the `__pycache__` directories below `plugins/autopilot`, `scripts`,
      `tests/autopilot` and `tools/autopilot`, and `tools/autopilot/source-map.json.lock`.
- [ ] Save PRD draft docs/dev/tmp/discovery-dirty-paths-in-dirty-tree-refusal.md (waiting for the end of the review session in this worktree)
      The draft is a discovery document: list the dirty paths in the `dirty-tree` refusal of the verify call.
      `elicit-requirements` stopped the save: `docs/dev/project-management/autopilot/state.json` is present here
      and review cycle 5 runs here. The draft has no number. Numbers above 00122 are in use on other refs.
      To save: run `/elicit-requirements docs/dev/tmp/discovery-dirty-paths-in-dirty-tree-refusal.md`, then
      `/create-prd <number>` with `Scope: repo`. `docs/dev/tmp/` is gitignored: do not purge the draft before the save.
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
>>> - [ ] Record follow-ups of review 5 (settled rows R4, R6, R7, R11, R12 to the ledger; R3 dispatch-contract.md:56 vs route_unavailable; R5 step 6 wording; R1 trap window; R8 AP00015 receipt missing in the re-seal task of backlog PRD 00119)
