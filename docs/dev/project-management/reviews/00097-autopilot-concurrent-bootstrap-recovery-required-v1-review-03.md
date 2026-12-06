---
prd: docs/dev/project-management/prds/backlog/00097-autopilot-concurrent-bootstrap-recovery-required-v1.md
review: 3
date: 2026-12-05
head_sha: e4bc484130d831a8466f3f4f9459f56dfe6896f5
codex_thread_id: 01a2460c-65e0-7260-9dfa-1d17ccc07eca
reviewers: alice,blake,bob,carl
agents:
  alice: available
  blake: available
  bob: available
  carl: available
---

# Review: 00097-autopilot-concurrent-bootstrap-recovery-required-v1

Diff range: `636e3e6158b80f7af92741c2a3d608656c5859e9..e4bc484130d831a8466f3f4f9459f56dfe6896f5`

codex_rung_guard: not fired

This is an incremental review of the review-02 rework (`391fc44`, `cd4d097`, `a7fc867`, `5df8621`, `e4bc484`).

- Mode: standalone. There is no `state.json`, and the PRD is in `prds/backlog/`. The target is the only PRD on this branch.
- Engine: `consensus_engine` is legacy and `doubt_reviewer` is codex. The PRD frontmatter sets neither. Eve did not run because there is no record of codex-implemented tasks.
- Tasks: 6 completed tasks, from a hand-written `docs/dev/tmp/review-tasks-00097c03.json` (review-02's four plus the two rework tasks).
- Pack: ok. Its findings precedent is from other PRDs and has no bearing here.
- Ledger: new this cycle. It holds the review-02 settled rows R5 (refuted) and R9 (accepted). It auto-dismissed one Blake row (below).
- Prior findings: the review-02 table with a disposition column, passed with `--prior-findings`.
- Dispatch rows: none. A standalone run opens no ledger rows.
- Bob: codex, first dispatch inlined (170 KB), resumed thread `01a2460c`, exit 0, no refusal. The thread id came back unchanged.
- Carl: `gemini-run` with backend copilot and model `gemini-3.8-flash`, exit 0. He ran tests without `PYTHONDONTWRITEBYTECODE`. The lead removed the ignored `__pycache__` directories he left under `plugins`, `scripts` and `tests`.
- Consolidation: done by the script, then merged by hand in two places. Alice's flock-error row and Bob's probe-error row (R5) name one defect. The mech-check replay row and Bob's KNOWN row (R16) name the same tests.
- Fail-first replay: 11 touched tests ran against `636e3e6`. 7 failed there and 4 passed (see R16).

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Found By |
|-----|-----------|----------|-------|------|----------|
| R1 | [1/4] | 🟡 | `retry_link_count` has no deadline. While a process holds LOCK_EX on `state.json.lock` and a link count is wrong, the lock-free inspections retry every 20 ms with no limit. A wedged lock holder with a persistent extra link hangs the caller. | plugins/autopilot/controller/autopilot_state/store.py:95 | Blake |
| R2 | [1/4] | 🟡 | The final inspection runs after the probe closes its descriptor. A second writer can take the lock in that gap, and a link-count error from the final `action()` then escapes as `recovery_required`. Keep the shared lock through the final inspection, and test a writer handoff. | plugins/autopilot/controller/autopilot_state/store.py:108 | Bob |
| R3 | [1/4] | 🟡 | `_STATE_LOCK_HELD` turns off every probe in the context. A caller that holds project A's lock can answer `recovery_required` while project B has a live publisher. Track the identities of the held locks, and test two projects. | plugins/autopilot/controller/autopilot_state/store.py:80 | Bob |
| R4 | [1/4] | 🟡 | The probe treats contention on any object at the lock pathname as a publisher. `O_NOFOLLOW` protects only the last component, and the probe does not validate the opened file. | plugins/autopilot/controller/autopilot_state/store.py:83 | Bob |
| R5 | [2/4] | 🟡 | Every `os.open` error becomes "no writer", descriptor exhaustion included. A `flock` error other than contention escapes as a raw `OSError`, outside the `StateIOError` mapping of `_resolve_project_root_once`. Handle absence explicitly, and translate other probe failures to `StateIOError`. | plugins/autopilot/controller/autopilot_state/store.py:84 | Bob, Alice |
| R6 | [1/4] | 🟡 | The two in-process race tests start the release timer before the inspection. A scheduling pause can let the timer remove the alias first, and the tests then pass without a retry. The CLI test's timeout can likewise expire during process startup. | tests/autopilot/test_controller_bootstrap.py:473 | Bob |
| R7 | [1/4] | 🟡 | The `fstat` and final re-check tests count injected values, not inspection attempts. With either link-count guard deleted, the result is still good and there is still one injection, so the tests pass. | tests/autopilot/test_controller_bootstrap.py:554 | Bob |
| R8 | [1/4] | 🟡 | The persistent-alias test requires two inspections to finish within 0.5 s. Scheduler delay alone can fail it on a loaded machine. Assert that no retry sleep runs instead. | tests/autopilot/test_controller_bootstrap.py:588 | Bob |
| R9 | [1/4] | 🟡 | An interruption before `stop.touch()` leaves the eight stress workers running. | docs/dev/project-management/reviews/00097-evidence/run_metric.py:25 | Bob |
| R10 | [1/4] | 🟡 | The metric runner counts pytest exit zero as a pass and ignores worker exit codes. A skipped target or a worker with `loops 0` would pass. Bob notes that the supplied logs meet the stricter checks. | docs/dev/project-management/reviews/00097-evidence/run_metric.py:39 | Bob |
| R11 | [1/4] | ⚪ | `resolve_project_root` calls `root.resolve()` outside the `try` that maps `OSError` to `StateIOError`. | plugins/autopilot/controller/autopilot_state/paths.py:69 | Blake |
| R12 | [1/4] | ⚪ | The race test is split into two tests with names other than the spec's. The case "loser starts after the intent, before the lock check" is exercised only through the link-count seam. | tests/autopilot/test_controller_bootstrap.py:507 | Blake |
| R13 | [1/4] | ⚪ | The Phase 0 commit message does not name the raise site. The PRD records the deviation. | N/A | Blake |
| R14 | [1/4] | ⚪ | The PRD Phase 0 deviation points to the removed `link_state_briefly` helper. It is now `hold_lock_while_linked`. | docs/dev/project-management/prds/backlog/00097-autopilot-concurrent-bootstrap-recovery-required-v1.md:120 | Bob |
| R15 | [1/4] | ⚪ | The CHANGELOG says that the inspection waits for as long as the writer holds the lock. It returns as soon as an inspection succeeds. | plugins/autopilot/CHANGELOG.md:11 | Bob |
| R16 | [1/4] | 🟡 | Four touched tests pass at `636e3e6`: the own-lock, missing-lock, `fstat` and re-check tests. | tests/autopilot/test_controller_bootstrap.py:570 | Bob (KNOWN), mech-check |

### Auto-dismissed (ledger)

- [BLAKE] 🟡 The fix adds public symbols `StateLinkCountError`, `retry_link_count` and `writer_holds_lock` and edits three files, against "No new public symbols". Dismissed by the ledger entry for review-02 R9: the PRD premise allows another file when the race needs it, and the PRD Resolution record reports the scope and symbol deviation.

### Lead assessment (standalone: reported, not written as tasks)

There are no 🔴 or 🟠 findings. The developer's rule from review 02 is to fix what can be fixed, and to accept or reject only with evidence.

- R1: Reject. A deadline brings back the fixed window that review-02 R3 removed. A healthy but slow winner would again make the loser answer `recovery_required`. Every locked controller call already blocks on `flock` with no timeout (`store.py` `_locked`), so a wedged lock holder already stops the controller. The reader's wait has the same contract.
- R2: Fix. When no writer holds the lock, take `LOCK_SH` without waiting and hold it through the final inspection. A writer then cannot publish during that run. Test a writer that takes the lock in the gap.
- R3: Fix. Record the `(st_dev, st_ino)` of each lock that the context holds, and skip the probe only for that lock. Test an inspection of project B while the context holds project A's lock.
- R4: Reject. The lock lives in the user's private `0700` directory, so only the same user can place an object there. Contention can make the wait longer only while the inspection itself keeps raising `StateLinkCountError`. Every inspection refuses a lock file that is not a regular file with one link (`paths.py:87-88`) with a `StateIOError`, which is not retried.
- R5: Fix. A missing lock means no writer. Translate every other `os.open` or `flock` failure to `StateIOError` with the lock path and the cause.
- R6: Fix the in-process half. Release the writer from the probe, at the moment the reader first sees the held lock, not from a timer. Then the tests cannot pass without a retry. Accept the CLI half: it is the end-to-end smoke test (review-02 R8). The deterministic proof is in the in-process tests. The child must still be running after the 1.5 s hold, or `assertRaises(TimeoutExpired)` fails.
- R7: Fix. Assert that the probe ran, so that a deleted guard fails the test.
- R8: Fix. Make the retry sleep raise in that test, and drop the 0.5 s bound.
- R9, R10: Reject. These scripts are evidence: they are the scripts that produced the tracked logs. A changed script would no longer match its logs. Bob confirms that the logs meet the stricter checks.
- R11: Refute. Alice ran it on Python 3.12: a symlink loop raises `RuntimeError` from both the old strict call and the new non-strict one, and a non-strict `resolve()` does not raise for a missing path. The behavior is the same as before.
- R12, R13: Discard. Both restate deviations that review 02 fixed by recording them in the PRD (review-02 R2 and R7). The seam is the smallest one the PRD allows (review-02 R8).
- R14, R15: Fix.
- R16: Accept as a fact, not a defect. The own-lock and missing-lock tests guard behavior that the base already had. Review 02 showed by mutation that they fail when their guarded branch is removed. The `fstat` and re-check tests pass at `636e3e6` because the one-second window retried there too. `00097-evidence/fail-first-at-2664db6.log` shows both red on the pre-fix code. After R7 they also fail when their guard is deleted.

## Alice

One ⚪ finding: a `flock` error other than contention escapes the probe (merged into R5). She confirmed that R1 to R4, R6 to R8, R10 and R11 of review 02 are fixed, and that R5 and R9 stay settled. She ran the bootstrap test module (32 passed) and `validate.py`. She checked that the raise-site line numbers in the Resolution record match the code.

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

Two 🟡 and three ⚪ findings. The ledger dismissed the scope-deviation row. He ran the bootstrap test module (32 tests, OK) and read the evidence summary.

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

Eleven findings under FIX and one under KNOWN, none under VERIFY.

R1: fail
R2: fail
R3: pass
R4: fail
R6: pass
R7: fail
R8: pass
R9: fail
R10: fail
R11: pass
R12: pass
R13: pass

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Carl

Backend copilot, model `gemini-3.8-flash`. No issues found. He ran the controller test files and `validate.py`.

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

Verdict: 16 findings
Tests: 3278 passed, 0 failed, 1 skipped, 1 xfailed (suite run this cycle: autopilot pytest 2674 passed, 1 skipped, 1 xfailed; engram, specflow and validator unittest 604 OK; validate.py, marketplace, rule inventory and release boundary OK)

## Outcome (2026-12-05, rework after review 03)

The lead applied the assessment above under the standing authorization. Every fix row is fixed. The rejected and accepted rows are in the ledger with their reasons.

- R2, R3, R5: fixed in `5cd26f1`. `store.share_lock_unless_writer` replaces `writer_holds_lock`. When no writer holds the lock, it takes `LOCK_SH` without waiting, and `retry_link_count` holds it through the final inspection. `StateStore._locked` records the `(st_dev, st_ino)` of each lock that it holds, so only that lock skips the probe. A missing lock file means no writer. Every other probe failure is a `StateIOError` that names the lock.
- R6 (in-process half), R7, R8: fixed in `5cd26f1`. The race tests release the writer from the probe, at the moment the reader first sees it, and assert that this happened once. The `fstat` and re-check tests assert that the probe ran. The persistent-alias test makes the retry sleep raise, and it has no time bound.
- R14, R15: fixed in `5cd26f1`. The PRD Phase 0 line names `hold_lock_while_linked`. The CHANGELOG line and the PRD Resolution record describe the shared-lock final check.
- Fail-first at `cff4385`: 9 failed, 27 passed. The R2 test ("BlockingIOError not raised"), the R3 test (the final run raised `StateLinkCountError`), and both R5 tests (a raw `OSError`, and a `StateLinkCountError` in place of the lock error) failed on behavior, not only on the new name. After the fix: 36 passed.
- Mutation at `5cd26f1`, in a scratch worktree that the lead then removed: with the `fstat` guard (`paths.py:61-62`) deleted, `test_transient_link_count_at_open_is_retried` fails. With the re-check guard (`paths.py:97-99`) deleted, `test_transient_link_count_at_final_recheck_is_retried` fails. Both fail on "Expected 'share_lock_unless_writer' to have been called once. Called 0 times."
- Pins re-sealed in `c29ab91`: the 00018 receipt pins `5cd26f1` with 104, 75, 48 and 79 passed (each task run on its own). The 00014 receipt supersedes it, and the source map is regenerated. `update_helper_map --check` and `export-controller-contract --check` pass. The provenance successor and real tests: 68 passed, 1 skipped.
- Ruff on the two changed Python files: no new findings. The import order in `store.py` and the Python 3.10 syntax errors were there before this change (the `ruff.toml` target follow-up).
- Full gate at `c29ab91`: autopilot pytest 2678 passed, 1 skipped, 1 xfailed; engram, specflow and validator unittest 604 OK; `validate.py`, marketplace, rule inventory and release boundary OK (exit 0). The first gate run failed two `test_helper_provenance_real.py` tests. Loupe had reformatted `store.py` and the test module on disk at an agent stop, after the commit. The lead reverted those bytes to `5cd26f1`, turned loupe off for this worktree, and ran the gate again. Nothing that was committed changed.
- R1, R4, R9, R10, R11, R12, R13: no change, for the reasons in the lead assessment and the ledger.

The incremental review 04 (`--since e4bc484130d831a8466f3f4f9459f56dfe6896f5`, Bob resuming thread `01a2460c-65e0-7260-9dfa-1d17ccc07eca`, prior findings from this table) runs in a fresh session.
