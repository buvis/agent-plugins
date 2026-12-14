# Worktree plan: agent-plugins, bugfix/land-00020-on-master

Purpose: land PRD 00020 on master. Follow-up of the backlog review of 2026-12-10: agent-plugins is NO-GO until PRD 00020 lands.

1. Wait for PRD 00020 to finish in the worktree `feature-00020-autopilot-controller-review` DONE 2026-12-14.
   State 2026-12-14: the PRD is in `prds/done/` there and the branch is pushed (tip `4237bc65`). No loop runs there.
   Do not change that worktree from here.
2. Redo the merge of `feature/00020-autopilot-controller-review` in this worktree DONE 2026-12-14.
   Done 2026-12-14 on top of the two commits of 2026-12-13: `97c9f42f` merges the finished feature tip, `b7e4c749` merges master (`21727e7a`), `a8906031` pins the receipts and the source map again (package revision `b7e4c749`).
   Conflicts and how each was solved: the message of `97c9f42f`.
3. Run the suite DONE 2026-12-14.
   Expected result: green. On 2026-12-13 it was red (387 failed) because the 00020 work was not finished.
   2026-12-14, first run: 26 failed, 4562 passed, 1 skipped. Cause: PRD 00020 moved 22 map rows to PRDs 00111, 00114 and 00116, and the PRD 00015 tests on master did not know it. Fix: `a5835012` (its message has the three points).
   2026-12-14, second run on `a5835012`: 4591 passed, 1 skipped (`python -m pytest tests/autopilot -q`, Python 3.12).
   A separate review of `a5835012` found no fault in it. Its small findings are closed in `f4002bc7`. The receipts are sealed again at `f4002bc7` in the commit after it.
4. Open the pull request to master DONE 2026-12-14.
   Do not merge the pull request before the suite is green.
   Opened 2026-12-14: https://github.com/buvis/agent-plugins/pull/42. Local suite on `cc44673f`: 4595 passed, 1 skipped.
>>> 5. The person merges the pull request with a merge commit when its checks are green
   Warning: do not use "Squash and merge" or "Rebase and merge". The delivery receipts pin the commit `f4002bc7`, which is on this branch only. A merge commit keeps it in the history of master. After a squash, master fails its provenance tests as soon as the branch is deleted.
6. After the merge: remove the two 00020 plans from master, then the two worktrees and their branches
   Precondition: `git merge-base --is-ancestor f4002bc7 origin/master` exits 0. If it does not, keep the branch `bugfix/land-00020-on-master` on origin.
   Until this pull request is merged, the branch `feature/00015-autopilot-workflow-parity` must stay on origin: the receipts on master pin `0625674`, which is on that branch only (pull request 32 was a squash). After the merge no file pins it.
   Open after the landing, not part of it: `meta/project-capsule.md` still says that the 00020 batch is paused (the next catchup refreshes it); `tools/autopilot/prerequisites.py` gives PRD 00016 the predecessors 00015, 00020 and 00021, and PRD 00016 also names 00111; the 00018 receipt records 75 and 48 passed tests where the commands now give 82 and 126 (the same on master).

## Notes

Never run a loop on agent-plugins master while `prds/wip/` holds 00020 there. The drain resumes `wip/` first.
