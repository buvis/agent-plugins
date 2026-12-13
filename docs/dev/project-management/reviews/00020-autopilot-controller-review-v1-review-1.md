---
prd: docs/dev/project-management/prds/wip/00020-autopilot-controller-review-v1.md
review: 1
date: 2026-12-07
head_sha: 30d0d1e116ca7da50f95e24f0364d46ac86bdbb7
codex_thread_id: 01a24f57-2da2-7ce0-8519-f96188b2bd4b
reviewers: alice,blake,bob,carl
agents:
  alice: available
  blake: available
  bob: available
  carl: available
dispatch_rows:
  bob: c4509b42
  carl: a4095147
---

# Review: 00020-autopilot-controller-review-v1

Diff range: `e3ee56662c309c6342a2d25ac95e74be945a1478..30d0d1e116ca7da50f95e24f0364d46ac86bdbb7`

codex_rung_guard: not fired

## Review Summary

Reviewed: 14 completed tasks
PRDs checked: 00020-autopilot-controller-review-v1

Consensus engine: `legacy` (single Alice subagent). Doubt reviewer: `codex` (Bob);
Eve not activated, so this cycle wrote no verification-check queue - `agents/bob.md`
emits no FIX/VERIFY/KNOWN-sourced queue entries (`source: "bob"` is reserved), and
his VERIFY items stay ordinary findings in the table below.

Context pack: ok. Settled-decisions ledger: none (cycle 1), so
`consolidate_findings.py` ran without `--ledger`/`--ledger-dismiss`.
`review-stage` reported no staging errors.

### Agent Status

- Alice: ✅ Available (native Claude subagent, consensus lens)
- Blake: ✅ Available (native Claude subagent, blind lens, PRD-only)
- Bob: ✅ Available (codex, doubt lens D1-D5 + de-slop). First dispatch failed
  `input_too_large` (1,148,860 > 1,048,576 characters); the one allowed retry
  trimmed the inlined diff by the six machine-written run-telemetry and
  build-assumption-ledger files it names in its own header (no product code) and
  succeeded. Dispatch rows: `5f972cea` (error), `c4509b42` (ok, retry).
- Carl: ✅ Available (gemini-run backend=copilot model=gemini-3.8-flash). His
  `-o` file is a tool transcript; his `[CARL]` issue lines and `R{n}` verdicts are
  at the end of it and are what consolidation read.
- Eve: ⏸️ Disabled (resolved doubt reviewer is `codex`; the codex doubt-roster
  guard did not fire - no task attempt has `implementor: "codex"`)

### Mechanical checks

`review-stage` computed both blocks into the cycle context and every `[MECH]`
line is represented in the table below (Bob and Carl both raised them):

- Tautological test shapes: 7 `[MECH]` lines over 514 test functions in 25 files.
- Fail-first replay: 285 touched tests ran against `e3ee56662c30`; 276 failed
  there, 9 passed (5 `[MECH]` lines), 14 test files could not be collected at base.

### Scope note

Three reviewers independently traced the dominant failure cluster to one edit
inside this PRD's own range: task 12 (`8ad636c`) flipped the solo lane's
`fresh_coordinator_review` from `false` to `true` in
`plugins/autopilot/contracts/review-policy-v1.json` and recomputed
`policy_digest` by hand, without re-freezing
`plugins/autopilot/contracts/review-fixtures-v1.json`, whose embedded policy
copies still carry `false` and the old digest `cfd9fd5a…`. The build phase
recorded this as a "pre-existing regression"; it is not pre-existing - the
commit that introduced it belongs to this PRD. Reproduced here directly:
`pytest tests/autopilot/test_contract_fixtures.py` fails
`test_fixture_policies_differ_only_by_description_and_restamped_digest` and
`test_accepted_reviews_are_revision_bound_with_own_outputs_and_all_required_verdicts`
on exactly that digest pair.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [4/4] | 🟠 | The strict xfail at `tests/autopilot/test_controller_review.py:203` is stale. Its reason, "autopilot_state.lane does not exist yet; task 4", no longer holds, because `lane.py` exists. The 12 cases still xfail, so the source-versus-controller classify equivalence is never checked and a real failure is hidden. With `--runxfail` they fail on `len(verdict["cards"])` (`TypeError: object of type 'int' has no len()`), which is the `cards` contract break above. Fix: remove the marker and fix `classify`. | tests/autopilot/test_controller_review.py:203 | 1 | ALICE, BLAKE, BOB, CARL |
| R2 | [2/4] | 🔴 | `lane.classify` returns `cards` as an int count (`lane.py:343`, `lane.py:360`). The design (design:643) specifies the list `[f"{prd_stem}#card-{i}" ...]`. `lifecycle._code_lane` (`lifecycle.py:470`) then invents `card-N` strings with no PRD stem. Those fake refs become `card:` input grants and the fast-track scope refs in `review._check_grants` (`review.py:277`) and `review._context` (`review.py:294`). `tests/autopilot/test_controller_lane.py:218` pins the int shape, so the lane tests pass while the design contract is broken. Fix: have `classify` return the design's list and drop the `_code_lane` adapter. | plugins/autopilot/controller/autopilot_state/lane.py:360 | 4 | ALICE, CARL |
| R3 | [2/4] | 🔴 | Phase 0 `review_policy_equivalence` is broken, with 67 failures in tests/autopilot/test_controller_review.py. The embedded fixture policies "v1" and "v1-alt" in plugins/autopilot/contracts/review-fixtures-v1.json no longer pass `policy_valid` against the packaged plugins/autopilot/contracts/review-policy-v1.json. The fixture digests are cfd9fd5a... and 1a97019a..., and the packaged digest is 1b7fe6d6.... Every evidence fixture case, including the accepted `full-clean` case, now returns `schema_invalid` instead of its expected defect or acceptance. The frozen source-equivalence evidence was never re-frozen after the review-policy repin (git log shows the policy last touched by task 12 commit 8ad636c). | plugins/autopilot/contracts/review-fixtures-v1.json | 1 | BLAKE, CARL |
| R4 | [2/4] | 🔴 | Five tests in tests/autopilot/test_controller_recovery.py fail with `TypeError: complete_prd() missing 1 required keyword-only argument: 'admit'`. They cover `test_complete_refuses_before_accepted_review` and the complete-saga replay and crash-boundary cases. The `no_review_bypass` acceptance scenario ("direct completion/recovery cannot skip the gate") therefore has no passing test. The test at tests/autopilot/test_controller_recovery.py:110 is stale against the new `admit` seal in `complete_prd`. | plugins/autopilot/controller/autopilot_state/files.py:773 | 2 | BLAKE, CARL |
| R5 | [2/4] | 🟠 | Phase 2 and the exit criteria require `pytest tests/autopilot -q` to pass, and the cycle test gate reports exit 1 with no summary line. The failures I reproduced above are enough to prevent that. | N/A | general | BLAKE, BOB |
| R6 | [1/4] | 🟠 | plugins/autopilot/contracts/review-policy-v1.json:420 changes the solo lane to `fresh_coordinator_review: true` and gives a new `policy_digest` (cfd9fd5a... to 1b7fe6d6...). The AP00012 pin `contracts/review-fixtures-v1.json` still has the old digest and `false`. The design says solo has no fresh-coordinator rule (a7-d1-q1, design:2249), and `tests/autopilot/test_contract.py:153` asserts `fresh_coordinator_review is (name != "solo")`. The edit is in commit 8ad636c (task 12), which the design never lists as a contract edit, and the CHANGELOG does not mention it. It causes most of the 356 failures: `test_review_evidence_helpers`, `test_review_helpers_contract`, `test_review_helpers`, `test_cap_recovery_helpers`, `test_helper_recovery_v3`, `test_review_close_helpers`, `test_contract` and others report `schema_invalid`, `invalid-expected-context` or a digest mismatch. Fix: revert the policy edit, or regenerate every dependent pin and fixture and justify the edit in the design. | plugins/autopilot/contracts/review-policy-v1.json | 12 | ALICE |
| R7 | [1/4] | 🟠 | The PRD exit criterion (`python -m pytest tests/autopilot -q` passes) is not met: 356 failed, exit 1. This includes the task-1 Phase 0 characterization suite in the reviewed diff. I re-ran `tests/autopilot/test_controller_review.py`: 67 fail. They are `test_review_policy_equivalence_every_transition_row_drives_apply_to_its_phase` for build-tasks_done, review-rework and done-more_prds, and `..._evidence_fixture_outcome_is_preserved` and `..._one_change_to_accepted_is_rejected` (the policy-digest cause above). Tasks 12 and 14 were marked completed with a red suite. | tests/autopilot/test_controller_review.py:410 | general | ALICE |
| R8 | [1/4] | 🟠 | Four lifecycle transition-row tests in tests/autopilot/test_controller_review.py (for example `[build-tasks_done]`, `[review-rework]`, `[review-converged]`) fail. `running(phase)` builds a workflow without a bound lane or `code_lane`, but `_to_review` now requires one. The `review-rework` and `review-converged` cases also fail, and one more raises `TypeError` from pathlib on a `None` repo_root. The transition characterization is unproven. | plugins/autopilot/controller/autopilot_state/lifecycle.py:119 | 1 | BLAKE |
| R9 | [1/4] | 🟠 | `prd.stall` can clear a stage after an accepted critical exit without opening custody. It also accepts `site=cap_critical` without checking for custody tied to the last close. Enforce both rules in the saga and test the public stall and re-entry path. | plugins/autopilot/controller/autopilot_state/files.py:327 | 12 | BOB |
| R10 | [1/4] | 🟠 | `prd.park` clears the only durable indication of a critical finding in an open stage. Preserve pending custody when park would discard a stage with `critical_exited`, including after escalation. | plugins/autopilot/controller/autopilot_state/review.py:191 | 12 | BOB |
| R11 | [1/4] | 🟠 | Stall and park clear work, tasks and jobs but leave the prior PRD’s review and verification rows active. The next PRD can inherit a closed cycle or an old gate result. Apply the same per-PRD reset on every exit and preserve the re-entry verification requirement in `prd_bases`. | plugins/autopilot/controller/autopilot_state/files.py:339 | 12 | BOB |
| R12 | [1/4] | 🟠 | `prd.enter` omits the 63-row custody admission limit, and the docs-only check never reads the saved `verification_required` flag. Enforce both guards and test the waiver after a stall with a failed gate. | plugins/autopilot/controller/autopilot_state/lifecycle.py:630 | 6 | BOB |
| R13 | [1/4] | 🟠 | A solo close that escalates writes `stage: null` and `lane_escalated.finding_refs`. Both state validators reject that output, so public close cannot commit the escalation or retain its findings. Omit the cleared stage and type the finding references in both schemas. | plugins/autopilot/controller/autopilot_state/review_close.py:358 | 10 | BOB |
| R14 | [1/4] | 🟠 | `_frozen` covers only `done`. Between a converged close and handoff, `job.plan` can add a job that blocks that handoff. Use the current round’s close in the freeze predicate and test the interval through `main.py apply`. | plugins/autopilot/controller/autopilot_state/protocol.py:276 | 7 | BOB |
| R15 | [1/4] | 🟠 | When acceptance is revoked before handoff, `review.record_stage` returns `cycle_closed`. The reopening handoff only accepts phase `done`, so changed code can strand work in review. Open a new generation from the revoked close and retain the prior sessions and closes. | plugins/autopilot/controller/autopilot_state/review.py:156 | 12 | BOB |
| R16 | [1/4] | 🟠 | Entry records only the entry actor’s session. Later build and rework owners never enter `build_sessions`, and real operations cannot set its overflow flag. Record the current owner on the required commits and test a rework owner reporting as a delta reviewer. | plugins/autopilot/controller/autopilot_state/protocol.py:488 | 6 | BOB |
| R17 | [1/4] | 🟠 | Unsuccessful exits can store a staged builder session or the current coordinator’s session because `_check_session` omits those identities. Close then rejects the immutable exit fact. Apply the same forbidden-session rules at exit for every outcome. | plugins/autopilot/controller/autopilot_state/review.py:422 | 9 | BOB |
| R18 | [1/4] | 🟠 | Staging checks initial job capacity, but `job.plan` can consume slots reserved for retries. Staging also measures only the workflow object and skips the receipt headroom check. Enforce the remaining retry reservation on every append and measure the complete candidate state and receipt count at staging. | plugins/autopilot/controller/autopilot_state/review.py:230 | 8 | BOB |
| R19 | [1/4] | 🟠 | Close uses the exit envelope’s 24 MiB cap for the entire evidence record. A valid 24 MiB reviewer envelope plus the shared review file cannot close. Enforce the 256-artifact limit and use the close operation’s 256 MiB read budget. | plugins/autopilot/controller/autopilot_state/review_close.py:284 | 10 | BOB |
| R20 | [1/4] | 🟠 | Failed, timed-out and output-capped verification rows record hashes for logs the controller never reads. Green rows reparse merged output, which can reject a valid stdout summary when stderr contains a later summary-like line. Hash every log, bound the summary counters and search the hashed bytes for the declared green summary. | plugins/autopilot/controller/autopilot_state/verification.py:328 | 11 | BOB |
| R21 | [1/4] | 🟠 | The 17th verification record exceeds the schema limit because rows are never trimmed. Trimming alone would also reuse revisions because they come from list length. Keep the newest 16 rows and assign a monotonic revision. | plugins/autopilot/controller/autopilot_state/verification.py:347 | 11 | BOB |
| R22 | [1/4] | 🟠 | Close can bind verification recorded at a different commit because it calls `same_code` against live HEAD after observing the stage. Handoff and completion also omit the close’s `tree_sha` when checking acceptance. Bind the verification row to the observed stage SHA and pass the recorded tree to `same_code`. | plugins/autopilot/controller/autopilot_state/review_close.py:87 | general | BOB |
| R23 | [1/4] | 🟠 | Evidence readers enforce repository containment only. A tracked or ignored artifact outside the store can pass the clean-tree check and be accepted. Require artifact and log paths to be under the project’s store roots before reading them. | plugins/autopilot/controller/autopilot_state/verification.py:256 | 11 | BOB |
| R24 | [1/4] | 🟠 | A tracked product symlink can resolve through an ignored final symlink because `_resolve` checks only intermediate components. That leaves a link into the store undetected. Refuse a symlink at the final target and cover it in tree observation and same-code tests. | plugins/autopilot/controller/autopilot_state/verification.py:65 | 3 | BOB |
| R25 | [1/4] | 🟠 | A legacy build reaches `lane.floor` without `code_lane` and raises `KeyError`. Several new refusals also use rule names as public error codes, which the wire schema rejects. Return `rejected_evidence` with the named stderr rule and cover legacy bind, entry and handoff through the CLI. | plugins/autopilot/controller/autopilot_state/policy.py:154 | general | BOB |
| R26 | [1/4] | 🟠 | The new result union omits successful workflow shapes such as `{"job_count": 1}` and stall, park and defer results. These responses and their stored receipts fail the exported schema. Add every runtime result shape and validate a receipt from each public operation. | plugins/autopilot/contracts/controller/workflow-v1.json:1694 | 5 | BOB |
| R27 | [1/4] | 🟠 | Stage and close convert `HelperError` to `rejected_evidence`, while verification imports its helper without checking the module’s origin. Use one origin-checked loader and let the existing protocol handler return `incompatible_contract` for package failures. | plugins/autopilot/controller/autopilot_state/review.py:342 | general | BOB |
| R28 | [1/4] | 🟠 | Lifecycle and integration test suites fail because lifecycle guards (tasks_done requiring bound lane, converged requiring accepted review) were added without updating test fixtures | tests/autopilot/test_controller_lifecycle.py:364 | 12 | CARL |
| R29 | [1/4] | 🟡 | `lifecycle.apply(workflow, "converged")` with the default `repo_root=None` raises a raw `TypeError` from `_acceptance`, at `lifecycle.py:101` (pathlib on None). Every other refusal is `UnknownTransition`. `phase_complete` always passes `repo_root`, so no production caller is hit, but `_converged` and `_review_required` should raise `UnknownTransition` for a missing `repo_root`. | plugins/autopilot/controller/autopilot_state/lifecycle.py:101 | 12 | ALICE |
| R30 | [1/4] | 🟡 | The `("done", "more_prds")` row is kept only to raise `UnknownTransition("work_active")` (`lifecycle.py:178`). Its `_work_active` effect is never successful. The task-1 test `test_review_policy_equivalence_every_transition_row_drives_apply_to_its_phase` still expects the row to advance, which is one cause of the failure in the second finding. Either drop the row or update the characterization test to expect the refusal. | plugins/autopilot/controller/autopilot_state/lifecycle.py:178 | 12 | ALICE |
| R31 | [1/4] | 🟡 | The first `verification.record` takes the gate command from the caller's own artifact: `work["gate_argv"] = argv`, and `gate_argv` starts as `None`. No `verification.py` code compares it to a gate the PRD declares, although the spec says evidence must be consistent with "the PRD's bound gate command". The spec says verification is `caller-reported`, so this is acceptable only if the first record is the binding. The first caller picks the gate and later records must match it. The only extra guard is that an artifact needs a green summary reproduced from its log. | plugins/autopilot/controller/autopilot_state/verification.py:362 | 2 | BLAKE |
| R32 | [1/4] | 🟡 | Exit payload validation accepts null `envelope`, `provider` and `adapter` values that the wire schema rejects. Review exits also accept missing nullable fields. Match the wire types and require all six fact keys for review rows. | plugins/autopilot/controller/autopilot_state/payloads.py:119 | 7 | BOB |
| R33 | [1/4] | 🟡 | Fast-track persists `card-1` instead of `<prd_stem>#card-1`, and the test derives its expected grant from that same stored value. Construct canonical card refs at entry and assert the literal ref in a public staging test. | plugins/autopilot/controller/autopilot_state/lifecycle.py:458 | 4 | BOB |
| R34 | [1/4] | 🟡 | `test_late_codex_attempt_refused` attempts the converged handoff before any close, so the freeze assertion is unreachable. Drive a real full close without Eve and assert the late refusal and successful completion. | tests/autopilot/test_controller_tasks.py:368 | 7 | BOB |
| R35 | [1/4] | 🟡 | A caller-selected group can use the same ID as a synthetic `verification` or `doubt` group. Both tasks pass the list comparison, then one assignment overwrites the other. Require one task per distinct group and reserve the synthetic IDs. | plugins/autopilot/controller/autopilot_state/review_close.py:210 | 10 | BOB |
| R36 | [1/4] | 🟡 | The successor receipt lists new files but adds no AP00020 task rows, and the changelog omits the breaking v1 transition and job rules. Record evidence from the passing AP00020 gate and document the public behavior changes before resealing. | docs/dev/project-management/autopilot/reports/00018-v2-controller-delivery-receipts.json:47 | 14 | BOB |
| R37 | [1/4] | 🟡 | The three review and verification operations use a single-caller dispatcher and a sentinel to signal fallthrough. Dispatch the same closed operation set directly in `reduce_workflow` and retain the pause and recovery guard. | plugins/autopilot/controller/autopilot_state/protocol.py:378 | general | BOB |
| R38 | [1/4] | 🟡 | `_dispositions` rebuilds `set(chosen)` for each finding. Compute the set once and use it for the duplicate check and unresolved filter. | plugins/autopilot/controller/autopilot_state/review_close.py:127 | 10 | BOB |
| R39 | [1/4] | 🟡 | [MECH] `test_live_reviewer_rejected` has no inline assertion. Disable only the unexited-reviewer refusal and confirm the test fails through `refused_by`. | tests/autopilot/test_controller_protocol.py:541 | 13 | BOB |
| R40 | [1/4] | 🟡 | [MECH] `test_changed_severity_refused` delegates assertions. Disable the completed-envelope digest comparison and confirm the severity test fails through `changed_then_closed`. | tests/autopilot/test_controller_review_close.py:164 | 10 | BOB |
| R41 | [1/4] | 🟡 | [MECH] `test_changed_artifact_hash_refused` accepts either refusal rule. Change both the file bytes and the submitted hash after exit and require `result_not_bound`. | tests/autopilot/test_controller_review_close.py:176 | 10 | BOB |
| R42 | [1/4] | 🟡 | [MECH] `test_exit_fact_disagreeing_with_envelope_refused` delegates assertions. Disable the outcome and session comparisons independently and confirm the corresponding subtest fails each time. | tests/autopilot/test_controller_review_exit.py:472 | 9 | BOB |
| R43 | [1/4] | 🟡 | [MECH] `test_every_envelope_artifact_checked` delegates assertions. Limit byte validation to the first artifact and confirm the second-artifact hash case fails. | tests/autopilot/test_controller_review_exit.py:493 | 9 | BOB |
| R44 | [1/4] | 🟡 | [MECH] `test_replace_refused_outside_build_phase` delegates assertions. Disable the phase check and confirm the test fails through `reject`. | tests/autopilot/test_controller_tasks.py:355 | 7 | BOB |
| R45 | [1/4] | 🟡 | [MECH] `test_claim_admits_a_job_once_its_dependency_exits` passed on the base. Verify the paired `test_claim_rejects_a_job_whose_dependency_has_no_exit_fact` fails on the base and passes on the repaired revision. | tests/autopilot/test_controller_jobs.py:118 | 7 | BOB |
| R46 | [1/4] | 🟡 | [MECH] The kernel ownership and negative-cap tests passed on the base. Verify the new behavior with positive cases that accept a nondefault cap and an AP00020 review field. | tests/autopilot/test_controller_recovery_characterization.py:31 | 5 | BOB |
| R47 | [1/4] | 🟡 | [MECH] The code-lane, mistyped work-field and malformed review-result rejection tests passed on the base. For each shape, pair the rejection with a valid new object that the old schema rejects and the new schema accepts. | tests/autopilot/test_controller_schema_lifecycle_review.py:175 | 5 | BOB |
| R48 | [1/4] | 🟡 | [MECH] `test_preexisting_regression_ownership_is_referenced_not_reassigned` passed on the base. Verify the transfer with `test_review_custody_behaviors_moved_to_their_delivery_prd` against both revisions. | tests/autopilot/test_helper_provenance_real.py:233 | 14 | BOB |
| R49 | [1/4] | 🟡 | test_live_reviewer_rejected has no assertion: it only proves the code does not raise | tests/autopilot/test_controller_protocol.py:541 | 13 | CARL |
| R50 | [1/4] | 🟡 | test_changed_severity_refused has no assertion: it only proves the code does not raise | tests/autopilot/test_controller_review_close.py:164 | 10 | CARL |
| R51 | [1/4] | 🟡 | test_exit_fact_disagreeing_with_envelope_refused has no assertion: it only proves the code does not raise | tests/autopilot/test_controller_review_exit.py:472 | 9 | CARL |
| R52 | [1/4] | 🟡 | test_replace_refused_outside_build_phase has no assertion: it only proves the code does not raise | tests/autopilot/test_controller_tasks.py:355 | 7 | CARL |
| R53 | [1/4] | ⚪ | I did not execute the `forged_job_identity`, `live_reviewer_rejected` and `missing_lens_rejected` adversarial CLI scenarios, so I could not confirm them. | N/A | 3 | BLAKE |
| R54 | [1/4] | ⚪ | Repository-local Git clean filters can run during status checks. The design review records this remaining Git hardening gap outside AP00020’s agreed scope. | plugins/autopilot/controller/autopilot_state/verification.py:167 | 3 | BOB |
| R55 | [1/4] | ⚪ | Gate execution and reviewer origin remain reported by the caller or claimant. Controller-run gates belong to PRD 00021 and reviewer credentials belong to AP00016. | N/A | general | BOB |
| R56 | [1/4] | ⚪ | Receipt capacity, request-ID collisions, lease-change recovery and older receiptless completion replay remain fail-closed limits assigned to PRD 00117. | N/A | general | BOB |
| R57 | [1/4] | ⚪ | The workflow JSON schema exceeds the 800-line limit. AP00020 requires it to remain a portable contract with local references, so restructuring the existing artifact is outside this review’s repair scope. | plugins/autopilot/contracts/controller/workflow-v1.json:2914 | 5 | BOB |

Raw per-reviewer outputs: `docs/dev/tmp/alice-output-00020-c1.txt`,
`docs/dev/tmp/blake-output-00020-c1.txt`, `docs/dev/tmp/bob-output-00020-c1.txt`,
`docs/dev/tmp/carl-output-00020-c1.txt`.

## Alice

Six findings (4 high, 2 medium), all in the table above as R1, R2, R6, R7, R29
and R30. Her central claim is the policy/fixture digest split introduced by task
12, with the extra evidence that the design records solo as having no
fresh-coordinator rule (a7-d1-q1) and that `tests/autopilot/test_contract.py:153`
asserts `fresh_coordinator_review is (name != "solo")` - so the flip contradicts
both the design and a pinned contract test, and the fix is more likely a revert
than a re-freeze.

Checked and clean: no function over 50 lines in
`plugins/autopilot/controller/autopilot_state`; largest file `files.py` at 793
lines (under 800); no debug or TODO residue (the stderr `refused:` print in
`protocol.py:777` is intended); git calls take only controller-derived or
schema-validated shas; `bounded.read_bounded` rejects `..`, absolute paths and
symlinks.

R1: pass
R2: fail
R3: fail
R4: fail
R6: pass
R7: pass
R8: pass
R9: fail
R10: pass
R11: pass
R12: pass
R13: pass

## Blake

Seven findings (3 high, 3 medium, 1 low), in the table above as R1, R3, R4, R5,
R8, R31 and R53. He found the code himself from the PRD alone and ran the
spec-named test files narrowly, reaching the same stale-fixture conclusion
independently of Alice and of the diff.

Verified as present and consistent with the spec: the ordered atomic rejections
in `review.py` / `review_close.py` (envelope and attempt identity, artifact
byte-hash recheck, distinct and exited sessions, builder or coordinator session
as reviewer, verification bound to the current row and code, helper
`check_evidence` defects); `_outcome` returning `cap_unjudged` for a loop review
at the cap with only non-critical findings and `cap_critical` opening a custody
row; `custody.py` open-and-pending only, with the custody capability still in
`unavailable_capabilities`; `lifecycle.py` refusing `converged` unless
`verification.accepted` returns no rule, and custody blocking re-entry; legacy
work without `prd_sha256` refused as `legacy_work`; the source-map `delivery_prd`
rows and package digest checks passing.

B1: fail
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
B15: fail
B16: fail
B17: pass
B18: pass
B19: pass

## Bob

Thirty findings in his FIX bucket (20 high, 10 medium), twelve in VERIFY and four
in KNOWN; all forty-six are in the table above. He is the only lens that went
deep into the saga and evidence internals: custody loss on `prd.stall` and
`prd.park`, the per-PRD reset leaving review and verification rows live, the
missing 63-row custody admission limit, the escalating-solo close that both
schemas reject, the `_frozen`-covers-only-`done` window, verification row
trimming and revision reuse, store-root containment for artifact and log reads,
the final-component symlink hole, and the result-union gaps in
`workflow-v1.json`.

KNOWN (out of scope, with his justifications): repository-local git clean
filters during status checks (recorded design gap); gate execution and reviewer
origin staying caller-reported (PRD 00021 and AP00016); receipt capacity,
request-id collisions, lease-change recovery and receiptless completion replay
(PRD 00117); `workflow-v1.json` exceeding the 800-line limit, which AP00020
requires to stay one portable contract.

R1: fail
R2: fail
R3: fail
R4: fail
R6: pass
R7: fail
R8: fail
R9: fail
R10: fail
R11: fail
R12: pass
R13: fail

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Carl

Twelve findings (3 critical, 2 high, 7 medium), in the table above as R2, R3, R4,
R1, R28 and R49-R52. He raised the digest split, the `complete_prd(admit=...)`
signature break and the `lane.classify` `cards` shape as critical, and he
independently reproduced the suite failure and the `--runxfail` TypeError.
Backend and model: `copilot` / `gemini-3.8-flash`.

R1: fail
R2: fail
R3: fail
R4: fail
R6: pass
R7: pass
R8: pass
R9: fail
R10: pass
R11: pass
R12: pass
R13: pass

Verdict: 57 findings
Tests: 2901 passed, 356 failed, 1 skipped (suite run this cycle, exit 1; 12 xfailed; `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q` at head 30d0d1e116ca7da50f95e24f0364d46ac86bdbb7 in 648.34s. `review-stage` returned `verdict: "stale"` and `Tests: counts unavailable (suite run this cycle, exit 1, no PASS/FAIL/SKIP/EXIT summary line)` because its reader expects the counts line to begin with `N passed` while this one begins `356 failed`; the counts here are read verbatim from this cycle's own gate log, `docs/dev/tmp/gate-00020-c1.log:10414`. `last-verification.json` was not written or fabricated and the suite was not re-run. This is a red suite, never a pass.)
