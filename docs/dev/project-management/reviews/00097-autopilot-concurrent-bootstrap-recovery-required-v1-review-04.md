---
prd: docs/dev/project-management/prds/backlog/00097-autopilot-concurrent-bootstrap-recovery-required-v1.md
review: 4
date: 2026-12-06
head_sha: b83f4b28d378d013406595aae75ea093d9872dfc
codex_thread_id: 01a2460c-65e0-7260-9dfa-1d17ccc07eca
reviewers: alice,blake,bob,carl
agents:
  alice: available
  blake: available
  bob: available
  carl: available
---

# Review: 00097-autopilot-concurrent-bootstrap-recovery-required-v1

Diff range: `e4bc484130d831a8466f3f4f9459f56dfe6896f5..b83f4b28d378d013406595aae75ea093d9872dfc`

codex_rung_guard: not fired

This is an incremental review of the review-03 rework (`5cd26f1`, `c29ab91`, `b83f4b2`).

- Mode: standalone. There is no `state.json`, and the PRD is in `prds/backlog/`.
- Engine: `consensus_engine` is legacy and `doubt_reviewer` is codex. The PRD frontmatter sets neither. Eve did not run because there is no record of codex-implemented tasks.
- Tasks: 7 completed tasks, from a hand-written `docs/dev/tmp/review-tasks-00097c04.json` (review-03's six plus the review-03 rework task).
- Pack: ok.
- Ledger: passed with `--settled-ledger` and `--ledger-dismiss BLAKE`. It auto-dismissed two Blake rows. The lead dismissed a third by hand (below).
- Prior findings: the review-03 table with a disposition column, passed with `--prior-findings`.
- Dispatch rows: none. A standalone run opens no ledger rows.
- Bob: codex, first dispatch inlined (141 KB), resumed thread `01a2460c`, exit 0, no refusal. The thread id came back unchanged.
- Carl: `gemini-run` with backend copilot and model `gemini-3.8-flash`, exit 0. He left no `__pycache__` behind.
- Consolidation: done by the script, then merged by hand in two places. Blake's evidence row and Bob's VERIFY row (R2) name one gap. The mech-check replay row and Bob's KNOWN row (R7) name the same test. The script's suffix-stripping merge of Alice's and Blake's docstring rows (R1, `:449` ~ `:458`) is correct: both name the same docstring.
- Fail-first replay: 10 touched tests ran against `e4bc484`. 9 failed there and 1 passed (R7).
- Verification-check queue: not written (standalone run, no `state.cycle`).

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Found By |
|-----|-----------|----------|-------|------|----------|
| R1 | [2/4] | ⚪ | The `hold_lock_while_linked` docstring cites `store.py:517` (link) and `store.py:523` (unlink). After `5cd26f1` the calls are at 534 and 540. The test docstring names no revision, so it reads as current. | tests/autopilot/test_controller_bootstrap.py:449 | Alice, Blake |
| R2 | [2/4] | 🟡 | The 100-run metric and the 8x25 stress were last measured at `5df8621`. `5cd26f1` changed the lock held during the final inspection. Re-run the metric scripts at the reviewed revision into a fresh directory, and keep the earlier logs. | docs/dev/project-management/prds/backlog/00097-autopilot-concurrent-bootstrap-recovery-required-v1.md:171 | Blake, Bob |
| R3 | [1/4] | 🟡 | The two primary race tests reach `store.share_lock_unless_writer` before either inspection. On the original `2664db6` code they fail with `AttributeError`, before they reach the link-count defect. | tests/autopilot/test_controller_bootstrap.py:478 | Bob |
| R4 | [1/4] | 🟡 | The contention handler in `share_lock_unless_writer` covers `os.fstat` as well as `fcntl.flock`. A `BlockingIOError` from `fstat` would report a writer although the probe never tried the lock. | plugins/autopilot/controller/autopilot_state/store.py:95 | Bob |
| R5 | [1/4] | 🟡 | The probe lost its unconditional descriptor cleanup. If `fstat` or `flock` raises `KeyboardInterrupt`, the descriptor stays open in a process that catches it. | plugins/autopilot/controller/autopilot_state/store.py:89 | Bob |
| R6 | [1/4] | ⚪ | The PRD Resolution record says that both in-process race tests hold the lock for 1.5 s. They now release it when the probe sees the writer. Only the CLI smoke test holds for 1.5 s, and the tracked fail-first logs ran an earlier test version. | docs/dev/project-management/prds/backlog/00097-autopilot-concurrent-bootstrap-recovery-required-v1.md:165 | Bob |
| R7 | [1/4] | 🟡 | `test_persistent_extra_link_to_state_is_still_refused` passes at `e4bc484`. That revision already refused the alias without sleeping. The new sleep assertion only removes the scheduler dependence. | tests/autopilot/test_controller_bootstrap.py:604 | Bob (KNOWN), mech-check |

### Auto-dismissed (ledger)

- [BLAKE] ⚪ `retry_link_count` waits with no upper bound while another open holds LOCK_EX and the count stays wrong. | File: plugins/autopilot/controller/autopilot_state/store.py:113. Dismissed by review-03 R1: a deadline brings back the fixed window that review-02 R3 removed; every locked controller call already blocks on flock with no timeout, so the reader wait has the same contract.
- [BLAKE] ⚪ The fix commit message does not name the raise-site file, line and interleaving. | File: N/A. Dismissed by review-03 R13: the PRD records the deviation and the commit is not rewritten (review-02 R2).
- [BLAKE] ⚪ The fix edits `store.py`, `paths.py` and `actors.py`, not one of the four listed files. | File: plugins/autopilot/controller/autopilot_state/paths.py:49. Dismissed by hand, by review-02 R9: the PRD premise allows another file when the race needs it, and the Resolution record reports it. The script missed the match because the ledger entry names `store.py`. Blake himself notes that the Resolution record documents it.

### Lead assessment (standalone: reported, not written as tasks)

There are no 🔴 or 🟠 findings. As in review 03, fix what can be fixed, and accept or reject only with evidence.

- R1: Fix. Drop the two `store.py` line numbers and name `StateStore._replace_bytes` alone. A later edit cannot make the docstring stale again. The `paths.py`, `actors.py` and `protocol.py` citations still match (Blake checked them).
- R2: Fix. Copy `run_metric.py` and `bootstrap_race.py` unchanged into a new `00097-evidence/<revision>/` directory and run them there at the final code revision. The `5df8621` logs stay as they are. Record the new run in the PRD Resolution record.
- R3: Accept. Review-03 R6 asked for exactly this: release the writer from the probe, so that the tests cannot pass without a retry. That needs the probe seam, which the original code does not have. The red run on the original design is tracked in `fail-first-at-2664db6.log` (the `a7fc867` test file). The R6 fix was red on behavior at `cff4385` (review-03 Outcome). An OS-level sync that works on both revisions would bring back the timer that review-03 R6 removed.
- R4: Fix. `fstat` on an open descriptor does not return `EAGAIN` on macOS or Linux, so this is hardening, not a live bug. It costs nothing in the same edit as R5: limit the contention handler to the `flock` call.
- R5: Fix. Close the descriptor in a `finally` unless it is returned to the caller. Test that a `KeyboardInterrupt` from `flock` closes it and propagates.
- R6: Fix the PRD text.
- R7: Accept as a fact, not a defect. The test's purpose since review-03 R8 is to remove the 0.5 s time bound. It is not meant to be red on the incremental base.

## Alice

One ⚪ finding (R1). She confirmed that review-03 R2, R3, R5, R6 (in-process half), R7, R8, R14 and R15 are fixed, and that the ledger rows stay settled. She checked that holding `LOCK_SH` through the final run cannot self-deadlock, because neither inspection takes a flock. She ran the bootstrap test module on Python 3.12: 36 passed.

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

One 🟡 and four ⚪ findings. The ledger dismissed three of them. He ran the bootstrap test module with unittest: 36 tests, OK, no bytecode written. He checked the raise sites, the `protocol.py:697` mapping and the no-lock case.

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

Four findings under FIX, one under VERIFY, one under KNOWN.

R1: fail
R2: fail
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: pass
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

Backend copilot, model `gemini-3.8-flash`. No issues found.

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

Verdict: 7 findings
Tests: 3282 passed, 0 failed, 1 skipped, 1 xfailed (suite run this cycle: autopilot pytest 2678 passed, 1 skipped, 1 xfailed; engram, specflow and validator unittest 604 OK; validate.py, marketplace, rule inventory and release boundary OK)
