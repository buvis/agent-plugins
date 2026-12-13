# Worktree plan: agent-plugins, bugfix/land-00020-on-master

Purpose: land PRD 00020 on master. Follow-up of the backlog review of 2026-12-10: agent-plugins is NO-GO until PRD 00020 lands.

1. Wait for PRD 00020 to finish in the worktree `feature-00020-autopilot-controller-review`
   State 2026-12-13: the PRD is in `prds/hold/` there, after review cycle 1 (57 findings, 356 tests failed). A session of the person repairs it.
   Do not change that worktree from here.
2. Redo the merge of `feature/00020-autopilot-controller-review` in this worktree
   State 2026-12-13: two local commits (`2dd44f8` merge, `1df41dd` re-pin). Nothing is pushed.
3. Run the suite
   Expected result: green. On 2026-12-13 it was red (387 failed) because the 00020 work is not finished.
4. Open the pull request to master
   Do not merge the pull request before the suite is green.

## Notes

Never run a loop on agent-plugins master while `prds/wip/` holds 00020 there. The drain resumes `wip/` first.
