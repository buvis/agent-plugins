---
prd: docs/dev/project-management/prds/wip/00020-autopilot-controller-review-v1.md
review: 3
date: 2026-12-13
head_sha: 8022d1664f62c88f856a34fcd9bfe26314b9aeb5
codex_thread_id: 01a24f57-2da2-7ce0-8519-f96188b2bd4b
reviewers: alice,blake,bob,carl
agents:
  alice: available
  blake: available
  bob: available
  carl: available
dispatch_rows:
  bob: 7bd328e3
  carl: 2b90ecc9
---

# Review: 00020-autopilot-controller-review-v1

Diff range: `1503f03d47776d6fc473c84ebf85ab3c1a26b6c4..8022d1664f62c88f856a34fcd9bfe26314b9aeb5` (incremental: the cycle 2 rework, tasks 20 and 21).

codex_rung_guard: not fired

## Review Summary

Reviewed: 21 completed tasks (cycle 2 rework tasks 20-21 in this diff)
PRDs checked: 00020-autopilot-controller-review-v1

Consensus engine: `legacy`. Doubt reviewer: `codex` (Bob); Eve not activated (no task attempt has `implementor: "codex"`), so this cycle wrote no verification-check queue.

Context pack: ok. Settled-decisions ledger: present. Prior-findings addendum passed to Alice, Bob, Carl. `review-stage` reported no staging errors. Its gate step ran `dev/bin/release-checks`, which does not exist in this repo (exit 127, no counts); the lead ran the real gate below.

Consolidation ran with `consolidate_findings.py` (`--ledger ... --ledger-dismiss BLAKE`). The script did not merge Alice's R1 with Bob's R3 (same defect, same file and line, different wording), so the lead merged them by hand into one two-lens row (consolidated R1 below). The script also did not auto-dismiss two Blake rows that restate cycle 1 deferrals (R2, R10); the lead marks them settled below.

### Agent Status

- Alice: ✅ Available (native Claude subagent, consensus lens, incremental)
- Blake: ✅ Available (native Claude subagent, blind lens, PRD-only)
- Bob: ✅ Available (codex, resumed thread, inlined prompt 453 KB). One output with R1-R13 (no R5, the consensus rubric has none) and D1-D5; no retry.
- Carl: ✅ Available (gemini-run). Verdicts R1-R13 (no R5), no issues.
- Eve: ⏸️ Disabled (codex doubt-roster guard did not fire)

### Mechanical checks

`review-stage` computed both blocks. The one `[MECH]` row (R8) is a positive-control observation Alice also judged intended.

### Scope note

Prior cycle 2 R2 (fabricated converged close in the receipt-dispatch test) is resolved: `RealReviewReceiptTest` drives a real solo review round. Prior cycle 2 R1 is resolved for its explicit `cap_critical` half (`custody.stall_refusal`, called from `run_saga`) and still open for its open-stage half: design open item a6-d1-1 (design:1779-1784) says `prd.stall` with an open stage that has `critical_exited` opens custody in the stall commit, with test `stall_with_exited_critical_at_cap_opens_custody`. `critical_exited` is set at `review.py:588` and never read by the stall path. Two lenses (Alice, Bob) raised it independently, and the design binds it to a task, so it is an unresolved HIGH.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/4] | 🟠 | `prd.stall` at any site other than `cap_critical` still clears an open stage whose `critical_exited` is true, with no custody row. Design a6-d1-1 (design:1779-1784) requires the stall commit to open custody (site `cap_critical`) and names test `stall_with_exited_critical_at_cap_opens_custody`; no such test exists and `critical_exited` is never read by the stall path. Implement the rule and the test through `main.py apply`, and verify custody blocks re-entry. | plugins/autopilot/controller/autopilot_state/protocol.py:530 | 20 | ALICE, BOB |
| R2 | [1/4] | 🟠 | Public CLI emits error codes outside the closed `error_code` enum (`bind_phase`, `lane_below_floor`, `uncardable`, `rework_cap_too_large`, `bases_full`, `base_diverged`, `prd_name_invalid`). Settled deferral: same defect as the cycle 1 deferral (policy.py:154). | plugins/autopilot/controller/autopilot_state/policy.py:163 | general | BLAKE |
| R3 | [1/4] | 🟡 | The new custody tests pass fabricated review and custody rows to `run_saga`; drive a real `cap_critical` close and stall through the public CLI. | tests/autopilot/test_controller_custody.py:148 | 20 | BOB |
| R4 | [1/4] | 🟡 | No test sends a `prd.stall` `cap_critical` request through `protocol.apply` or the CLI and checks the `rejected_evidence` error code. Add one `apply`-level test. | tests/autopilot/test_controller_custody.py:576 | 20 | ALICE |
| R5 | [1/4] | 🟡 | `RealReviewReceiptTest.corrupted_results_rejected` duplicates the existing receipt corruption loop; extract one helper. | tests/autopilot/test_controller_schema_lifecycle.py:515 | 21 | BOB |
| R6 | [1/4] | 🟡 | [MECH] The matching-pending-row and ordinary-site success tests pass against the incremental base; they are positive controls. | tests/autopilot/test_controller_custody.py:190 | 20 | BOB |
| R7 | [1/4] | 🟡 | The conditional roster depends on `shutil.which("gemini")` on the controller host. | plugins/autopilot/controller/autopilot_state/review.py:368 | Phase 1 task 1 | BLAKE |
| R8 | [1/4] | ⚪ | Two separate `from autopilot_state import` statements; merge them. | tests/autopilot/test_controller_custody.py:15 | 20 | ALICE |
| R9 | [1/4] | ⚪ | A legacy work row without `code_lane` raises `KeyError` in `lane.floor` or `policy.bind`. Settled deferral (cycle 1, policy.py:154). | plugins/autopilot/controller/autopilot_state/lane.py:369 | general | BLAKE |
| R10 | [1/4] | ⚪ | `_frozen` docstring still says the fuller freeze condition has not landed. | plugins/autopilot/controller/autopilot_state/protocol.py:276 | general | BLAKE |
| R11 | [1/4] | ⚪ | Verification-acceptance tests live in `test_controller_evidence_record.py`, not the file the spec names. | tests/autopilot/test_controller_evidence_record.py:129 | Phase 1 task 2 | BLAKE |
| R12 | [1/4] | ⚪ | The custody list is capped at 64 rows; a 65th `cap_critical` close fails state admission. | plugins/autopilot/controller/autopilot_state/schema.py:657 | general | BLAKE |
| R13 | [1/4] | ⚪ | Formatting: missing blank lines near `_reduce_review_exit` and `_NOT_HANDLED`; re-entry base map not in the PRD text. | plugins/autopilot/controller/autopilot_state/protocol.py:363 | general | BLAKE |

### Auto-dismissed (ledger)

- [BLAKE] 🟡 The PRD's bound gate command is set by whichever caller records first (`verification.py:362`). Dismissed by the ledger: deferred in cycle 1 under the loop-mode scope rule.

Raw per-reviewer outputs: `docs/dev/tmp/alice-output-c3-20261213.txt`, `docs/dev/tmp/blake-output-c3-20261213.txt`, `docs/dev/tmp/bob-output-c3-20261213.txt`, `docs/dev/tmp/carl-output-c3-20261213.txt`.

## Alice

Three findings (consolidated R1, R4, R8). Prior cycle 2 R2 resolved, R1 half resolved. She ran custody and schema-lifecycle tests (30 passed), checked the re-seal pins by hash.

R1: pass
R2: pass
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

## Blake

Eight findings, one ledger-dismissed (consolidated R2, R7, R9-R13). Narrow runs: 417 passed on six test files, 30 passed and 1 skipped on package and provenance tests, `scripts/validate.py` valid.

B1: pass
B2: pass
B3: pass
B4: pass
B5: fail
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

Four findings (consolidated R1, R3, R5, R6). His VERIFY item is the `[MECH]` row R6. Rubric: R1 fail, R2 fail, R9 fail; D1-D5 pass.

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

All clear: `[CARL] ✅ No issues found`.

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

Verdict: 13 findings
Tests: 3289 passed, 0 failed, 1 skipped (suite run this cycle, exit 0; `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q` at 8022d1664f62c88f856a34fcd9bfe26314b9aeb5 in 769.75s; `review-stage`'s gate step ran a nonexistent `dev/bin/release-checks` (exit 127), so the lead ran the suite directly and `last-verification.json` was not written)
