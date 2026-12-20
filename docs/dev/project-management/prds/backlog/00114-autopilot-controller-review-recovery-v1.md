---
default_model: opus
model_tier_rationale: Regression judgment at the cap and legacy-state adoption need bounded git and careful state reasoning.
lane: full
rework_cap: 3
plan_expansion: allow
eligibility: ls docs/dev/project-management/prds/done/00020-* # link-ok: lifecycle output
---
# Autopilot controller cap regression check and legacy review adoption

Source: split from [PRD 00020](../done/00020-autopilot-controller-review-v1.md) on 2026-12-05, after its third design review failed (see the 00020 design Review log, items v3-1..v3-4, v3-10, v3-12, and the regression and legacy sections of `../../designs/00020-autopilot-controller-review-v1-design-split-attempt-2.md`).

## Overview

### Problem Statement
AP 00020 fails closed in two places: a full-lane loop review at the cap with only non-critical findings stalls (`cap_unjudged`) instead of deferring them when no finding regressed, and a PRD entered by an AP 00019 controller cannot be reviewed. Both need careful, bounded logic.

### Target Users
Unattended loop batches at the rework cap, and stores carrying AP 00019 work.

### Success Metrics
Loop-mode cap outcomes match the source's regression rule; AP 00019 work reaches a valid review.

## Functional Decomposition

### Capability: Cap regression

#### Feature: Bounded regression verdicts
- **Description**: Classify each severe finding at the cap as regressing or not, as `cap_check.classify_findings` does.
- **Inputs**: Rework findings, previous close head, stage head.
- **Outputs**: A verdict per finding (`true`, `false`, `indeterminate`); the close outcome `cap_regression` or `converged (R deferred)`.
- **Behavior**: Keep the helper's range checks (40-hex heads, distinct heads, ancestry). Pass plain validated paths after `--` from the toplevel, `--no-textconv` to blame, and check blob size before blame so git memory stays bounded; anything unbounded or failed is `indeterminate`, which blocks convergence. Persist each finding's own verdict with its deferral row. A parity test pins the port to the helper.

### Capability: Tail sweep

#### Feature: Sweep the medium and low tail after convergence
- **Source**: source-map row BEH-377 (`skills/run-autopilot/references/phase-review.md`, "Tail sweep"), assigned here by AP 00020's reseal on 2026-12-06. AP 00020 does not deliver it: its converged close defers the tail to `batch.review_deferrals` and freezes tasks and jobs.
- **Description**: Let a converged review turn its actionable medium and low findings into work tasks that are fixed before the PRD finalizes, without another review cycle, as the source does.
- **Inputs**: A converged `review.close` and its deferred medium and low findings.
- **Outputs**: Sweep task rows bound to that close; an acceptance that still holds after the sweep commits.
- **Behavior**: The converged close creates the sweep tasks in its own commit. The AP 00020 freeze exempts those task ids only. Acceptance after the sweep requires every sweep task completed and a passed verification at the new HEAD; any other commit still revokes it. Findings a sweep task fixed leave `batch.review_deferrals`; the rest stay.

### Capability: Legacy adoption

#### Feature: Adopt AP 00019 work
- **Description**: Let work entered before AP 00020 reach a valid review.
- **Inputs**: AP 00019 `work`, tasks and attempts.
- **Outputs**: PRD identity, code lane, valid lane and cap, Codex flag, and a build-boundary coordinator.
- **Behavior**: Compute AP 00020 entry keys from the current wip bytes, derive the Codex flag from attempts, raise an invalid lane to full and recompute the cap. Define a recovery transition that establishes a build boundary under a known owner before a fresh review, and a `(done, review_required)` route for an AP 00019 `done` without acceptance.

## Structural Decomposition

### Repository Structure

```text
plugins/autopilot/controller/autopilot_state/review.py
plugins/autopilot/controller/autopilot_state/lifecycle.py
plugins/autopilot/controller/autopilot_state/lane.py
tests/autopilot/test_controller_review_recovery.py
plugins/autopilot/CHANGELOG.md
plugins/autopilot/contracts/controller-v1.json
plugins/autopilot/README.md
```

### Module: Review recovery
- **Maps to capability**: Cap regression, Tail sweep and Legacy adoption
- **Responsibility**: Replace AP 00020's fail-closed paths with judged outcomes.
- **Exports**: Per-finding regression verdicts; the tail sweep path; legacy adoption and recovery transitions.
New symbols: `tests/autopilot/test_controller_review_recovery.py`

## Dependency Graph

### Foundation Layer (Phase 0)
AP 00020 completed (bounded git runner, review close, `cap_unjudged`). Temporary roots only.

### Core Layer (Phase 1)
- **Regression and adoption**: Depends on Phase 0.

### Integration Layer (Phase 2)
- **Delivery evidence**: Depends on Phase 1.

## Implementation Phases

### Phase 0: Foundation
**Tasks**:
- [ ] Characterize `cap_check.classify_findings` and the AP 00019 work shape. (depends on: declared prerequisites) — Acceptance: regression_parity fixtures and legacy_state fixtures.

**Exit Criteria**: Named task scenarios pass.

### Phase 1: Core
**Tasks**:
- [ ] Implement bounded per-finding regression verdicts. (depends on: Phase 0) — Acceptance: regression_parity, regression_equal_heads_refused, regression_divergent_refused, regression_large_blob_indeterminate, regression_textconv_ignored.
- [ ] Implement legacy adoption and recovery transitions. (depends on: Phase 1 task 1) — Acceptance: legacy_fast_track_raised, legacy_codex_attempt_adds_eve, legacy_review_gets_coordinator, legacy_done_review_required.
- [ ] Implement the tail sweep after a converged close. (depends on: Phase 1 task 1) — Acceptance: tail_sweep_tasks_created_by_converged_close, tail_sweep_commit_keeps_acceptance, non_sweep_commit_revokes_acceptance, tail_sweep_needs_passed_verification.

**Exit Criteria**: Named task scenarios pass.

### Phase 2: Integration
**Tasks**:
- [ ] Refresh delivery evidence for final package bytes, including source-map rows CLI-066..070 (`autopilot cap-check`) and BEH-377 (tail sweep), both assigned here by AP 00020's reseal, and the `behaviors` digest pin. (depends on: Phase 1) — Acceptance: tests/autopilot/test_helper_provenance_real.py and tests/autopilot/test_package.py pass against current bytes.

**Exit Criteria**: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q` and `python3 scripts/validate.py` pass.

## Test Strategy

### Critical Scenarios
- **Happy path**: a pre-existing HIGH at the cap is deferred, a regressing HIGH stalls.
- **Edge case**: equal previous and current heads are refused, never approved.
- **Error case**: an oversized blob yields `indeterminate` and blocks convergence.

## Risks

- Parity with the helper depends on git blame semantics; the parity test must run on the supported git versions.
