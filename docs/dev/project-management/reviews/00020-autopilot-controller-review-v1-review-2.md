---
prd: docs/dev/project-management/prds/wip/00020-autopilot-controller-review-v1.md
review: 2
date: 2026-12-13
head_sha: 1503f03d47776d6fc473c84ebf85ab3c1a26b6c4
codex_thread_id: 01a24f57-2da2-7ce0-8519-f96188b2bd4b
reviewers: alice,blake,bob,carl
agents:
  alice: available
  blake: available
  bob: available
  carl: available
dispatch_rows:
  bob: d1859e3b
  carl: 09c24158
---

# Review: 00020-autopilot-controller-review-v1

Diff range: `30d0d1e116ca7da50f95e24f0364d46ac86bdbb7..24abcd8929f261557af48a412220d392340bd7fa` (incremental: the cycle 1 rework, tasks 16, 15, 17, 19, 18). HEAD moved to `1503f03d` during the cycle by one `docs(plan)` commit that touches no code, so the reviewed code is the HEAD code.

codex_rung_guard: not fired

## Review Summary

Reviewed: 19 completed tasks (cycle 1 rework tasks 15-19 in this diff)
PRDs checked: 00020-autopilot-controller-review-v1

Consensus engine: `legacy`. Doubt reviewer: `codex` (Bob); Eve not activated (no task attempt has `implementor: "codex"`), so this cycle wrote no verification-check queue. Bob's VERIFY items stay ordinary findings.

Context pack: ok. Settled-decisions ledger: present (57 cycle 1 entries). Prior-findings addendum passed to Alice, Bob, Carl. `review-stage` reported no staging errors.

Consolidation ran with `consolidate_findings.py` (`--ledger ... --ledger-dismiss BLAKE`). It did not merge Alice's R1 with the cycle 1 Bob row R9 (different cycle, the ledger dismisses only Blake), so the lead notes the cross-cycle match below.

### Agent Status

- Alice: ✅ Available (native Claude subagent, consensus lens, incremental)
- Blake: ✅ Available (native Claude subagent, blind lens, PRD-only)
- Bob: ✅ Available (codex, resumed thread, inlined prompt 621 KB). His first output carried every rubric verdict (R1-R13 with no R5, because the consensus rubric has no R5) and all D1-D5. The lead wrongly judged R5 missing and sent a retry that asked for R5; the retry invented `R5: fail`. The first output is the one consolidated; the retry output is kept as `bob-output-00020-c2-retry.txt`. Dispatch rows: `d1859e3b` (closed `error format-invalid` in error), `1940f7e1` (retry, ok). The first row's `error` outcome is a lead mistake, not a reviewer failure.
- Carl: ✅ Available (gemini-run backend=copilot model=gemini-3.8-flash). Verdicts R1-R13 (no R5), no issues.
- Eve: ⏸️ Disabled (codex doubt-roster guard did not fire)

### Mechanical checks

`review-stage` computed both blocks. Every `[MECH]` line is a row below (Bob raised them: R11-R16). Alice judged the lines at `test_controller_rework13_recovery.py:166` and `test_cycle2_entry_tasks.py:120` false positives (`reject_unchanged` asserts code and state; the `or` is a control-message guard).

### Scope note

Alice re-judged the cycle 1 rows. R1 (stale xfail), R2 (`cards` int), R3 (fixtures and policy digest, plus deferred R6/R7/R8/R28) and R4 (recovery `admit` seal) are resolved; she ran slices of the suite green. The one deferred item still real is cycle 1 R9: `prd.stall` with `site=cap_critical` has no custody proof check. The lead verified it: `rg cap_critical|custody` over `protocol.py` and `files.py` finds nothing, while the design (line 194) says `files.py` `stall` with site `cap_critical` requires custody proof. Cycle 1 R9 came from Bob, so with Alice's cycle 2 row this finding has two independent lenses across cycles.

Task 18 (tests seeded through `add_round_close`, one `lifecycle._acceptance` stand-in): Alice judged it does not weaken the tests (production code untouched; the seeded rows still pass through the real `verification.accepted`; the stand-in is limited to the transition-table `converged` row). Bob disagrees for one test (R2).

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [1/4] | 🟠 | Second lens confirms the deferred BOB finding (cycle 1 R9) that `prd.stall` with `site=cap_critical` is not guarded. The design requires "custody proof, checked in protocol.run_saga before the saga starts" (design:413, design:194). `run_saga` calls `files.stall` unconditionally, and neither `protocol.py` nor `files.py` mentions custody or `cap_critical`. `tests/autopilot/test_controller_custody.py:4` says the stall half "belongs to the lifecycle task", and no test covers it. A caller can stall as `cap_critical` with no custody row, or clear a stage after an accepted critical exit. | plugins/autopilot/controller/autopilot_state/protocol.py:546 | general | ALICE |
| R2 | [1/4] | 🟠 | The receipt-dispatch test still inserts a fabricated `converged` close with no reviewer results. Task 12 explicitly requires a real review before this handoff. Drive `review.record_stage`, the required reviewer exits and `review.close` through the public protocol before testing handoff and completion receipts. | tests/autopilot/test_controller_schema_lifecycle.py:410 | 18 | BOB |
| R3 | [1/4] | 🟡 | `bind_full_lane` copies three lines of the `policy.bind` reducer (`protocol.py:417-420`) into a test helper. If the reducer gains a step, the lifecycle tests bind a lane differently from production. Bind through the `policy.bind` operation, as `test_controller_rework13_recovery.py` already does through the CLI, or share one function. | tests/autopilot/test_controller_lifecycle.py:169 | 18 | ALICE |
| R4 | [1/4] | 🟡 | `test_stored_card_ref_follows_the_name_of_the_entered_prd_file` inlines the write, commit and `prd.enter` sequence that the new `enter()` helper at line 46 wraps. Call `self.enter("00007-other.md", self.prd_text)`. | tests/autopilot/test_controller_review_card_refs.py:40 | 15 | ALICE |
| R5 | [1/4] | 🟡 | The bare-ref refusal accepts either `grant_not_allowed` or `inputs_insufficient`, an either-or hedge. `review._check_grants` deterministically raises `inputs_insufficient` here (`review.py:281-282`: the expected `card:<stem>#card-1` is not a subset of the bare grant). Pin that one rule so a different refusal path cannot satisfy the test. | tests/autopilot/test_controller_review_card_refs.py:31 | 15 | ALICE |
| R6 | [1/4] | 🟡 | The revised late-Codex test reaches the refusal, but it seeds an empty close and completes the build task without an implementor attempt. That build would require Eve in a real full review. Record a non-Codex attempt, close through the actual roster, and assert `acceptance_frozen` on the late attempt. | tests/autopilot/test_controller_tasks.py:369 | 7 | BOB |
| R7 | [1/4] | 🟡 | The coordinator test now covers the full-lane refusal. Add its solo counterpart so the policy repair also proves that the original build owner can stage a solo review. | tests/autopilot/test_controller_rework13_lifecycle_guards.py:199 | 16 | BOB |
| R8 | [1/4] | 🟡 | The rework design says a stage bound to the superseded policy digest can be staged again. Stage replacement refuses once any reviewer has claimed a row. Document when the coordinator can replace the stage and when the PRD must stall and re-enter. | plugins/autopilot/controller/autopilot_state/review.py:218 | 16 | BOB |
| R9 | [1/4] | 🟡 | `_code_lane` now just converts `named_paths` to a list and copies the fresh `cards` list. Convert `named_paths` directly in `_work_metadata` and keep the classifier's `cards` list. | plugins/autopilot/controller/autopilot_state/lifecycle.py:458 | 15 | BOB |
| R10 | [1/4] | 🟡 | `_GuardBase` supplies two roster helpers used only by the full-lane test. Build that test's grant directly and keep the shared handoff request helper. | tests/autopilot/test_controller_rework13_lifecycle_guards.py:149 | 16 | BOB |
| R11 | [1/4] | 🟡 | [MECH] The earlier-lease task-finish test delegates its assertions. Disable only the lease-epoch comparison and confirm `test_finish_rejects_an_inprogress_status_from_an_earlier_lease_epoch` fails while the same-epoch case passes. | tests/autopilot/test_controller_rework13_recovery.py:166 | 18 | BOB |
| R12 | [1/4] | 🟡 | [MECH] The packed-ref test has an `or` hedge. Require the fixture's branch ref to be packed and assert that `prd.enter` records the exact pre-pack HEAD. | tests/autopilot/test_cycle2_entry_tasks.py:120 | general | BOB |
| R13 | [1/4] | 🟡 | [MECH] The changed-seal test passes on the base, which already implements seal revalidation. Disable the pre-rename seal comparison and confirm `test_complete_resume_refuses_when_the_admission_seal_changed` fails. | tests/autopilot/test_controller_recovery.py:420 | 17 | BOB |
| R14 | [1/4] | 🟡 | [MECH] All 12 moved transition instances pass on the base. Keep them as characterization and verify the guards separately with `test_no_review_bypass_converged_handoff_without_a_close_is_refused` and `test_rework_handoff_after_a_rework_close_opens_the_next_cycle`. | tests/autopilot/test_controller_review_transitions.py:57 | 18 | BOB |
| R15 | [1/4] | 🟡 | [MECH] The reserve-rejection test passes on the base after the cap-one case was removed. Pair it with a positive schema case that accepts `review={"cap": 1}` and fails under the original frozen-cap schema. | tests/autopilot/test_controller_schema.py:140 | 18 | BOB |
| R16 | [1/4] | 🟡 | [MECH] The `job.next` test passes on the base with the renamed `auditor` role. Keep it as a metadata compatibility check and verify the reserved-role rule with `test_rejects_a_caller_spec_with_reviewer_role`. | tests/autopilot/test_cycle2_jobs_metadata.py:268 | 18 | BOB |
| R17 | [1/4] | ⚪ | `_scripts_verification()` imports the top-level name `verification` from `scripts/` without the loaded-origin guard that `review.helpers()` applies. If `scripts/` is already on `sys.path` behind another `verification.py`, the wrong module could be imported. The risk is low in the current CLI entry, because the `controller/` directory has no such file. | plugins/autopilot/controller/autopilot_state/verification.py:243 | 2 | BLAKE |
| R18 | [1/4] | ⚪ | A failed or timed-out verification run never has its log bytes read or hash-checked at `verification.record` time (`_run_outcome` reads the log only for a run that could pass). The row stores a caller-chosen `output_sha256`. The bytes are checked later at `review.close` through the artifact `_check_bytes` call, so the impact is limited. | plugins/autopilot/controller/autopilot_state/verification.py:328 | 2 | BLAKE |
| R19 | [1/4] | ⚪ | `_docs_only` (used for the "verification not applicable" close) tests `path.startswith("docs/")` on toplevel-relative paths. For a nested project (a non-empty `--show-prefix`) it matches the toplevel `docs/`, not the project's own docs. The store roots do honour the prefix. This is an edge case. | plugins/autopilot/controller/autopilot_state/review_close.py:75 | 1 | BLAKE |
| R20 | [1/4] | ⚪ | `review.close` logic lives in `review_close.py`, a module the PRD's Repository Structure does not list. This is an internal split of an oversized file with no behavioural scope creep, but it is a layout deviation. | plugins/autopilot/controller/autopilot_state/review_close.py:1 | 1 | BLAKE |

### Auto-dismissed (ledger)

- [BLAKE] ⚪ Dismissed medium/low findings leave no durable trace in workflow state (`review_close.py:127`). Dismissed by the ledger: deferred in cycle 1 as R38-class scope row ("Deferred by the loop-mode scope rule").

Raw per-reviewer outputs: `docs/dev/tmp/alice-output-00020-c2.txt`, `docs/dev/tmp/blake-output-00020-c2.txt`, `docs/dev/tmp/bob-output-00020-c2.txt`, `docs/dev/tmp/carl-output-00020-c2.txt`.

## Alice

Four findings (R1, R3, R4, R5). She re-judged the cycle 1 rows R1-R4 resolved, the single-voice deferrals R6, R7, R8, R28 resolved by the rework, and R9 still real (R1 above). She ran slices of the suite green (260 passed, 1 skipped; 361 passed, 0 skipped), `python3 scripts/validate.py` and the 59 `scripts` tests; she did not wait for the full gate.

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

Four low findings plus one ledger-dismissed row (R17-R20). No Critical, High or Medium defects. He checked lane routing and escalation, the roster and evidence checks, atomic review close, no review bypass, the verification contract, the package and the tests, ran 49 passed and 1 skipped on three test files and `scripts/validate.py` (valid).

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

Eleven findings (R2, R6-R16). His VERIFY items are the `[MECH]` rows R11-R16. Rubric: R1 fail, R2 fail, R9 fail; D1-D5 pass.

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

Verdict: 20 findings
Tests: 3283 passed, 0 failed, 1 skipped (suite run this cycle, exit 0; `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q` at 24abcd8929f261557af48a412220d392340bd7fa in 894.45s; read from `docs/dev/tmp/gate-00020-c2.log:47`. `review-stage` returned `Tests: counts unavailable (suite run this cycle, exit 0, no PASS/FAIL/SKIP/EXIT summary line)` because its reader expects a `PASS n FAIL n` line; `last-verification.json` was not written or fabricated.)
