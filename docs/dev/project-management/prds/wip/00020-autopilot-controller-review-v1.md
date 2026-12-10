---
default_model: opus
model_tier_rationale: Extraction equivalence, public contracts and concurrent workflow authority require judgment.
lane: full
rework_cap: 3
plan_expansion: allow
eligibility: ls docs/dev/project-management/prds/done/00019-* docs/dev/project-management/prds/done/00085-* # link-ok: lifecycle output; 00085 is an ordering gate (herdr waits on it), not a code dependency
---
# Autopilot controller review, lanes and evidence guards

Source: [three-layer design](../../designs/00011-autopilot-standalone-design.md). Revised 2026-10-25. Split 2026-12-03: the triage-stub registry (CLI-121..125, intake 00094) moved to [PRD 00111](../backlog/00111-autopilot-triage-registry-publication-v1.md) and the semantic wave guards moved to [PRD 00112](../backlog/00112-autopilot-controller-waves-v1.md). Split again 2026-12-05 by risk: custody discharge and the deferral drain moved to [PRD 00116](../backlog/00116-autopilot-controller-custody-discharge-v1.md); the cap regression check and AP 00019 legacy adoption moved to [PRD 00114](../backlog/00114-autopilot-controller-review-recovery-v1.md). Split again 2026-12-06 after the fifth design review: saga receipt and replay recovery (receipt capacity, request-id ownership, finishing a sealed completion after a lease change, per-saga replay proof) moved to [PRD 00117](../backlog/00117-autopilot-controller-saga-receipt-recovery-v1.md); this PRD records those as fail-closed limits. This PRD keeps the core and fails closed where those PRDs will add judgment. Planning only; no publication, live installation, source retirement or hold activation.

## Overview

### Problem Statement
Moving the writer beside the plugin only helps if every state-changing path enforces lane, review and custody requirements in code.

### Target Users
Users running Autopilot independently or through headless OVCAQ, and maintainers verifying the layer boundary.

### Success Metrics
full_roster → every required lens has fresh accepted evidence. Named edge/error scenarios must also pass; real-host support requires separate probe evidence.

## Functional Decomposition

### Capability: Review

#### Feature: Atomic review acceptance
- **Description**: Enforce workflow review semantics in one authority.
- **Inputs**: AP 00012 policy/evidence, AP 00013 helper outputs, job/session facts and source lane fixtures.
- **Outputs**: Code-selected lanes, required jobs and atomic review/rework/custody acceptance.
- **Behavior**: Keep full/fast-track/solo routing and escalation in controller code. Preserve all mandatory lenses, blind fresh-session restrictions, R1–R5, cap two unless configured, severe custody and grouped rework. Helpers own semantic classification; controller validates AP 00012 policy against its own current job plan and expected PRD/code/input context. Validate per-reviewer terminal results independently of findings, including clean zero-finding results, exact conditional rosters, rubric coverage, artifact bytes, distinct native sessions and exited jobs. Caller-supplied result/session strings or copied context are not proof. Close persists effects atomically; lower-level handoff/recovery cannot bypass it.
- Scope after the 2026-12-05 split: severe custody means a `cap_critical` close opens a pending custody record that blocks that PRD's convergence, completion and re-entry; discharging it is PRD 00116. Deferred and unresolved findings are kept durably in workflow state; moving them to the deferred ledger is PRD 00116. A full-lane loop review at the cap with only non-critical findings stalls (`cap_unjudged`) instead of judging regressions; the regression check is PRD 00114. Work entered by an AP 00019 controller is refused for review (fail closed, no live store exists); adoption is PRD 00114.

### Capability: Evidence

#### Feature: Verification acceptance contract
- **Description**: Validate evidence without running supervisors.
- **Inputs**: Command/output artifacts and code/tree identities.
- **Outputs**: Accepted verification, with versioned negative fixtures.
- **Behavior**: Enforce verification reuse rules and the consistency of the recorded exit, summary and output bytes with the PRD's bound gate command and code identity. Record every verification as `caller-reported`: the controller does not run the gate in this PRD. Proof of the actual command exit/output (the controller running the gate, CLI-074 `autopilot verify`) belongs to [PRD 00021](../backlog/00021-autopilot-controller-records-v1.md) (decided 2026-12-05). Custody/push restrictions require host interception too. Extend protocol schemas/fixtures and advertise capabilities only when their rejecting paths pass.

## Structural Decomposition

### Repository Structure

```text
plugins/autopilot/controller/autopilot_state/review.py
plugins/autopilot/controller/autopilot_state/lane.py
plugins/autopilot/controller/autopilot_state/custody.py
plugins/autopilot/controller/autopilot_state/jobs.py
plugins/autopilot/controller/autopilot_state/bounded.py
plugins/autopilot/controller/autopilot_state/scope.py
plugins/autopilot/controller/autopilot_state/policy.py
plugins/autopilot/controller/autopilot_state/files.py
tests/autopilot/test_controller_recovery.py
tests/autopilot/test_cycle2_replay_pause.py
tests/autopilot/test_controller_review.py
tests/autopilot/test_controller_lane.py
tests/autopilot/test_controller_custody.py
plugins/autopilot/controller/autopilot_state/verification.py
plugins/autopilot/controller/autopilot_state/protocol.py
plugins/autopilot/contracts/controller/workflow-v1.json
plugins/autopilot/contracts/controller/fixtures-v1.json
plugins/autopilot/contracts/controller/provenance.json
tests/autopilot/test_controller_evidence.py
plugins/autopilot/CHANGELOG.md
plugins/autopilot/contracts/controller-v1.json
tools/autopilot/export-controller-contract.py
plugins/autopilot/README.md
tools/autopilot/source-map.json
tools/autopilot/update_helper_map.py
tests/autopilot/test_package.py
tests/autopilot/test_helper_provenance_real.py
```

### Module: Review
- **Maps to capability**: Review
- **Responsibility**: Enforce workflow review semantics in one authority.
- **Exports**: Code-selected lanes, required jobs and atomic review/rework/custody acceptance.
New symbols: `plugins/autopilot/controller/autopilot_state/review.py`, `plugins/autopilot/controller/autopilot_state/lane.py`, `plugins/autopilot/controller/autopilot_state/custody.py`, `tests/autopilot/test_controller_review.py`, `tests/autopilot/test_controller_lane.py`, `tests/autopilot/test_controller_custody.py`

### Module: Evidence
- **Maps to capability**: Evidence
- **Responsibility**: Validate evidence without running supervisors.
- **Exports**: Accepted verification, with versioned negative fixtures.
New symbols: `plugins/autopilot/controller/autopilot_state/verification.py`, `tests/autopilot/test_controller_evidence.py`

- **Location**: `plugins/autopilot/controller/autopilot_state/schema.py`, `plugins/autopilot/controller/autopilot_state/lifecycle.py`, `plugins/autopilot/controller/autopilot_state/tasks.py`, `plugins/autopilot/controller/autopilot_state/bounded.py` (new: bounded git and process runner), `plugins/autopilot/controller/autopilot_state/scope.py`, `plugins/autopilot/controller/autopilot_state/policy.py`, `plugins/autopilot/controller/autopilot_state/files.py` (per the design's Module placement)

## Dependency Graph

### Foundation Layer (Phase 0)
AP 00019 completed; AP 00012 fixtures are sufficient, so implementation does not wait for helper 00013. Source rows R11/R12/R16/R28 retain explicit acceptance owners. Package containment is required by AGENTS.md:39. All workflow, process and git tests use temporary roots; never the implementation batch's state. These interfaces are chosen design requirements, not claims that they already exist.
- **Characterization/contracts**: Depends on the prerequisites above.

### Core Layer (Phase 1)
- **Review**: Depends on Phase 0 and the explicit task order below.
- **Evidence**: Depends on Phase 0 and the explicit task order below.

### Integration Layer (Phase 2)
- **Installed evidence and documentation**: Depends on Review and Evidence.

## Implementation Phases

### Phase 0: Foundation
**Goal**: Characterize premises and freeze inputs.

**Tasks**:
- [ ] Freeze equivalent lane/review/custody cases and exact evidence payloads. (depends on: declared prerequisites) — Acceptance: review_policy_equivalence preserves source outcomes and rechecks changed source premises.

**Exit Criteria**: Named task scenarios pass. Recheck observed-state premises; preserve already-satisfied behavior, skip and report conflicting edits.

### Phase 1: Core
**Goal**: Implement the declared ownership boundary.

**Tasks**:
- [ ] Implement lane selection/escalation and atomic review/rework/custody validation. (depends on: Phase 0) — Acceptance: full_roster, fast_track_complete_roster, solo_requires_review, clean_review_results, solo_escalates, cap_two and no_review_bypass exercise every public transition path.
- [ ] Implement verification acceptance without process/worktree actions. (depends on: Phase 1 task 1) — Acceptance: stale_code_rejected, stale_prd_same_policy_rejected, evidence_cannot_choose_context and blind_input_rejected reject incomplete evidence.

**Exit Criteria**: Named task scenarios pass. Recheck observed-state premises; preserve already-satisfied behavior, skip and report conflicting edits.

### Phase 2: Integration
**Goal**: Prove installed behavior and record evidence.

**Tasks**:
- [ ] Export reviews/verification capabilities (custody stays unavailable until PRD 00116) and run adversarial public CLI scenarios. (depends on: Phase 1) — Acceptance: forged_job_identity, live_reviewer_rejected and missing_lens_rejected prove typed requests cannot waive policy.
- [ ] Refresh delivery evidence for final package bytes: the schema and fixture edits change the controller bundle digest, so regenerate `plugins/autopilot/contracts/controller-v1.json`, its README digest, the successor receipt and the source map, without changing historical receipts. In the source map, set `delivery_prd` of CLI-121..125 to `00111`, of CLI-119, CLI-120, CLI-177..184 and BEH-398 to `00116`, and of CLI-066..070 (`autopilot cap-check`) and BEH-377 (tail sweep, not delivered here: a converged review defers its medium and low tail) to `00114`, keep them `planned`, update the `behaviors` digest pin after asserting only those rows changed, and allow `00111`, `00114` and `00116` in the `delivery_prd` assertion of tests/autopilot/test_helper_provenance_real.py. (depends on: Phase 2 task 1) — Acceptance: tests/autopilot/test_helper_provenance_real.py and tests/autopilot/test_package.py pass against current bytes; no path exemption or test exclusion is introduced.

**Exit Criteria**: Named integration scenarios, `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q` and `python3 scripts/validate.py` pass. Record missing real-host capabilities as unavailable.

## Test Strategy

### Critical Scenarios
- **Happy path**: full_roster → every required lens has fresh accepted evidence.
- **Edge case**: stale_code_rejected → earlier verification cannot approve changed code.
- **Error case**: no_review_bypass → direct completion/recovery cannot skip the gate.

## Risks

- Semantic correctness of reviewer findings still needs independent reviewers; structural validation cannot prove it.
- Controller acceptance cannot retroactively stop a forbidden push; host pre-action guards remain mandatory.
