---
prd: docs/dev/project-management/prds/backlog/00097-autopilot-concurrent-bootstrap-recovery-required-v1.md
review: 2
date: 2026-12-05
head_sha: 636e3e6158b80f7af92741c2a3d608656c5859e9
codex_thread_id: 01a2460c-65e0-7260-9dfa-1d17ccc07eca
reviewers: alice,blake,bob,carl
agents:
  alice: available
  blake: available
  bob: available
  carl: available
---

# Review: 00097-autopilot-concurrent-bootstrap-recovery-required-v1

Diff range: `2664db6e14bffca4b81694ec3c2d335f228e89fb..636e3e6158b80f7af92741c2a3d608656c5859e9`

codex_rung_guard: not fired

This is the canonical gate run of `/autopilot:review-work-completion`. Review 01 was an informal pass. This review is a full review, not an incremental one, because review 01 has no `head_sha`.

- Mode: standalone. There is no `state.json`, and the PRD is in `prds/backlog/`, not `prds/wip/`, because this repo has no `wip/` folder. The target is unambiguous: it is the only PRD on this branch.
- Engine: `consensus_engine` is legacy and `doubt_reviewer` is codex. The PRD frontmatter sets neither. Eve did not run because there is no record of codex-implemented tasks.
- Tasks: 4 completed tasks, from a hand-written `docs/dev/tmp/review-tasks-00097c02.json`.
- Pack: ok.
- Ledger: none. No settled-decisions ledger exists for this PRD.
- Dispatch rows: none. A standalone run opens no ledger rows.
- Bob: codex, first dispatch inlined (105 KB), exit 0, no refusal.
- Carl: `gemini-run` with backend copilot and model `gemini-3.8-flash`, exit 0.
- Consolidation: done by the script, then corrected by hand. The script merged by suffix stripping at `test_controller_bootstrap.py:449~457~1`. That put Alice's module-docstring finding and Bob's two-branches-unpinned finding into the no-assertion row, and it left Carl's identical no-assertion row apart. The rows below split and re-merge those findings. Alice's and Blake's test-name rows are one issue, so they are merged.
- Fail-first replay: the mechanical replay collected 0 tests, because the module imports `StateLinkCountError` and `retry_link_count` at collection. Review 01 showed by hand that the race test is red at base (git-archive overlay). See R6.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Found By |
|-----|-----------|----------|-------|------|----------|
| R1 | [3/4] | 🟡 | The two race tests have no explicit assertion. They fail only through an uncaught StateIOError. If the 0.1 s timer removes the link before the inspection runs, the test passes without exercising the retry. Assert the resolved root and the layout result, and assert that the alias still exists when the inspection starts. | tests/autopilot/test_controller_bootstrap.py:449 | Alice, Bob, Carl, mech-check |
| R2 | [2/4] | 🟡 | The Phase 0 acceptance wants the commit message to name the raise file, line and interleaving. Commit 06798f7 does not. The test docstring and the PRD Resolution record carry the sites, but the PRD box is ticked as if the commit message met it. | docs/dev/project-management/prds/backlog/00097-autopilot-concurrent-bootstrap-recovery-required-v1.md:120 | Alice, Bob |
| R3 | [2/4] | 🟡 | The retry window is fixed at about 1 s (50 x 0.02 s). A healthy winner that stays descheduled between `os.link` and `os.unlink` for longer than that still makes the loser answer `recovery_required`. A link count that stays wrong now fails after about 1 s per inspection. | plugins/autopilot/controller/autopilot_state/store.py:71 | Blake, Bob |
| R4 | [1/4] | 🟡 | The root race test creates the extra link before the inspection starts, so only the `stat` check at `paths.py:49` is exercised. The retry paths of the `fstat` check (`paths.py:62`) and the final re-check (`paths.py:97`) are not pinned. | tests/autopilot/test_controller_bootstrap.py:449 | Bob |
| R5 | [1/4] | 🟡 | The post-open check retries a link count of zero. Zero means that the opened file lost its last name, so a retry can accept a replacement after the original inspection detected the removal. | plugins/autopilot/controller/autopilot_state/paths.py:62 | Bob |
| R6 | [1/4] | 🟡 | The test module puts the controller directory first on `sys.path` and imports fix-only symbols at collection. The base replay therefore collected zero tests and could not show the race tests failing on the old code. | tests/autopilot/test_controller_bootstrap.py:20 | Bob |
| R7 | [2/4] | ⚪ | The PRD Success Metrics and "New symbols" lines name one test, `test_bootstrap_race_never_reports_recovery_required`. The code has two tests with suffixes, which both match `-k never_reports_recovery_required`. | docs/dev/project-management/prds/backlog/00097-autopilot-concurrent-bootstrap-recovery-required-v1.md:138 | Alice, Blake |
| R8 | [1/4] | ⚪ | The race tests use a synthetic hard link and call the two inspections directly. They would not catch a race at a site the author did not list. The four-process test and the stress run are the only end-to-end evidence. | tests/autopilot/test_controller_bootstrap.py:427 | Blake |
| R9 | [1/4] | ⚪ | The fix adds `StateLinkCountError` and `retry_link_count` to `store.py`, and it edits three files, but the PRD says "No new public symbols" and allows one edited file. The Resolution record reports the scope deviation. | plugins/autopilot/controller/autopilot_state/store.py:63 | Blake |
| R10 | [1/4] | ⚪ | No test pins the PRD error-case scenario: a state file with no lock and no winner running must return `recovery_required`. `test_persistent_extra_link_to_state_is_still_refused` covers a different case. | tests/autopilot/test_controller_bootstrap.py:466 | Blake |
| R11 | [1/4] | ⚪ | The module docstring says that the file tests the bootstrap "through the public controller CLI". The new race and retry tests call `paths`, `actors` and `retry_link_count` in-process. | tests/autopilot/test_controller_bootstrap.py:1 | Alice |

### Lead assessment (standalone: reported, not written as tasks)

There are no 🔴 or 🟠 findings. The proposed dispositions follow, for the rework.

- R1: Fix. Add the assertions, and assert that the alias exists at the start of the call.
- R2: Fix the record, not the history. Change the PRD Phase 0 line to say that the commit message does not carry the sites, and that the test docstring and the Resolution record do. The commit is not rewritten.
- R3: Accept. Review 01 #3 already accepted this. The window is two syscalls long. Waiting on the lock would break the lock-free inspection design. The stress run gave 0 failures in 7280 calls.
- R4: Fix. Add one test that forces the count to 2 at `fstat`, and one that forces it at the re-check. Use a seam on `os.fstat` and `Path.stat`.
- R5: Reject. A retry runs the whole inspection again from a fresh `stat` and `open`, and that new inspection applies every check (`paths.py:42-62`, `paths.py:88-98`). Nothing that was removed is accepted. A link count of zero after the open is what a lock holder's normal atomic replace produces, so a retry is the correct response to it.
- R6: Accept, with evidence. Review 01 showed by hand that the race test is red at base. Moving the imports to make the file collect at base is test churn for a check that was already done.
- R7: Fix. Change the two PRD lines to name both tests.
- R8: Accept. The PRD allows the smallest seam, and the four-process test and the stress run cover end to end (review 01 #2).
- R9: Accept. The PRD premise allows another file, and the Resolution record already reports the deviation.
- R10: Fix. Add a test for the no-lock, half-written state, or name an existing test that pins it. No test in `test_controller_bootstrap.py` does.
- R11: Fix. Change the module docstring.

## Alice

The two race tests assert nothing explicit (🟡 x2). The PRD-literal gaps are ⚪: the commit message, the test name, and the module docstring. Alice checked every cited raise-site line number against the code at `7df431e`.

R1: pass
R2: pass
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: pass
R10: pass
R11: pass
R12: pass
R13: pass

## Blake

Five ⚪ findings: the test-name split, the synthetic interleaving, the scope and symbols deviation, the fixed 1 s window, and the untested no-lock error case. He ran the 5 targeted tests, and they passed.

B1: pass
B2: pass
B3: pass
B4: pass
B5: pass
B6: pass
B7: pass
B8: pass
B9: pass
B10: pass
B11: pass
B12: pass
B13: pass
B14: pass
B15: pass
B16: pass
B17: pass
B18: pass
B19: pass

## Bob

Seven 🟡 findings, all bucketed under FIX, with none under VERIFY or KNOWN. The lead rejects the zero-link finding (R5) for the reason given above.

R1: fail
R2: fail
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: fail
R10: pass
R11: pass
R12: pass
R13: pass

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Carl

Backend copilot, model `gemini-3.8-flash`. He repeated the two mechanical no-assertion findings (🟡).

R1: pass
R2: fail
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: pass
R10: pass
R11: pass
R12: pass
R13: pass

Verdict: 11 findings
Tests: 3272 passed, 0 failed, 1 skipped, 1 xfailed (suite run this cycle: autopilot pytest 2668 passed, 1 skipped, 1 xfailed; engram, specflow and validator unittest 604 OK; validate.py, marketplace, rule inventory and release boundary OK)

## Outcome (2026-12-05, rework after review 02)

The user chose to fix R3, R6 and R8 instead of accepting them. The developer's rule is to accept fixes only and to hide no evidence. Every row except R5 is now fixed.

- R1, R4, R10, R11: fixed in `391fc44`. The race tests assert their results. Two one-shot seams force `st_nlink == 2` at the `fstat` check and at the final re-check. A new test pins the PRD error case: a state file whose lock is gone. Mutation runs: each new test fails when its guarded branch is removed.
- R2, R7: fixed in `391fc44`. The PRD names both split tests, and it records the Phase 0 commit-message deviation. The commit is not rewritten.
- R3: fixed in `a7fc867`. A loser now waits while another open holds `LOCK_EX` on `state.json.lock`, then checks once more. A persistent wrong link count with no writer fails at once. An inspection under its own store lock does not wait on itself (guard pinned by mutation).
- R6: fixed in `a7fc867`. The test module reaches the fix-only names through `store` at call time, so it collects on the pre-fix code.
- R8: fixed in `a7fc867`. `test_cli_replay_waits_for_a_publishing_writer` runs the race through the CLI with the lock held for 1.5 s.
- R5: rejected. A retry runs the whole inspection again from a fresh `stat` and `open`, so nothing removed is accepted. With the lock-aware wait, a link count of zero (an atomic replace by a lock holder) is retried only while that holder still holds the lock.
- R9: no change. The scope deviation stays recorded in the PRD.
- Pins re-sealed in `cd4d097` (at `391fc44`) and `5df8621` (at `a7fc867`).
- Evidence: `00097-evidence/` holds the fail-first logs at `2664db6` and at the one-second design `7df431e`, the stress script, the metric runner and the success-metric logs at the final revision. The raw logs of the earlier `7df431e` metric run were deleted and are lost; the PRD Resolution record says so.

Deferred: `consolidate_findings.py` merges different findings that cite one file after it strips the line suffix. In this cycle it put three findings into R1 and left Carl's identical row apart (`test_controller_bootstrap.py:449~457~1`). This repo has no port of the script: it is row UTIL-023 in `tools/autopilot/source-inventory.json`, and the source is the frozen `buvis/claude-autopilot`. The fix belongs to the port of that script, with a regression test built from this cycle's merge warning lines. Until then, the lead splits such rows by hand.

The incremental review 03 (`--since 636e3e6158b80f7af92741c2a3d608656c5859e9`) runs in a fresh session.
