---
default_model: opus
model_tier_rationale: Custody discharge and deferral transfer guard data integrity under crash and replay.
lane: full
rework_cap: 3
plan_expansion: allow
eligibility: ls docs/dev/project-management/prds/done/00020-* # link-ok: lifecycle output
ledger_keys: ["4d86491b9bf0", "037910c9ba0a", "fe83d3e80bda"]
---
# Autopilot controller custody discharge and deferral drain

Source: split from [PRD 00020](../done/00020-autopilot-controller-review-v1.md) on 2026-12-05, after its third design review failed (see the 00020 design Review log, items v3-5 and d3s-6, d3s-9 and the custody and drain sections of `../../designs/00020-autopilot-controller-review-v1-design-split-attempt-2.md`).

## Overview

### Problem Statement
AP 00020 opens a custody row when a review ends `cap_critical` and keeps every deferred or unresolved finding in `batch.review_deferrals`. Nothing yet discharges custody or moves deferrals into the durable deferred ledger, so both lists only grow and fail closed at their bounds.

### Target Users
Operators resolving a critical finding at the cap, and the triage registry (PRD 00111) that reads the deferred ledger.

### Success Metrics
A reverted critical range discharges with tree proof; every deferral reaches the ledger exactly once across crashes and replays.

## Functional Decomposition

### Capability: Custody

#### Feature: Custody record and discharge
- **Description**: Implement `custody.record` and `custody.discharge` (`workflow.custody.v1`).
- **Inputs**: AP 00020 custody rows, git state, operator actor.
- **Outputs**: Discharged custody rows whose findings and follow-up move to the deferrals.
- **Behavior**: Port CLI-119, CLI-120 and CLI-177..184 (`autopilot custody`, `list`, `resolve`). `revert` and `branch-and-revert` require tree proof at HEAD with toplevel-anchored literal pathspecs (`:(top,literal)`). `accept` stays refused until AP 00016 supplies an attended credential. A stub follow-up binds by `custody_op_id`. Discharge copies findings, follow-up and discharge identity into `batch.review_deferrals`; evicting a discharged row then loses nothing.

#### Feature: Stall opens custody (design rule a6-d1-1)
- **Description**: `prd.stall` at any site, not only `cap_critical`, opens custody when the PRD has an open review stage whose job exited `critical_exited`.
- **Inputs**: Open stage with `critical_exited`, the stall request.
- **Outputs**: A custody row (site `cap_critical`) written in the stall commit; the stage is cleared in the same commit.
- **Behavior**: Today `prd.stall` at another site clears the stage and opens no custody (`protocol.py:530`), so the critical finding loses custody. Deferred from PRD 00020 cycle 3 by user decision 2026-12-13. The rule: a stall with an open stage that has `critical_exited` opens custody (site `cap_critical`) in the stall commit.

### Capability: Deferrals

#### Feature: Deferral drain and ledger capacity
- **Description**: Move `batch.review_deferrals` rows into the deferred ledger through the existing `prd.defer` saga.
- **Inputs**: Batch rows, deferred ledger.
- **Outputs**: Ledger items equal to the rows; rows removed in the same commit.
- **Behavior**: `prd` travels in the envelope only; admission works for inactive PRDs and recognizes committed replays first; removal matches the exact row. Every ledger append path (stall, park, defer) preflights the next document size before any intent or rename; the reader is bounded at the descriptor; an operator `ledger-rotate` command frees capacity. Optionally `prd.complete` then requires the PRD's rows drained.

## Structural Decomposition

### Repository Structure

```text
plugins/autopilot/controller/autopilot_state/custody.py
plugins/autopilot/controller/autopilot_state/files.py
plugins/autopilot/controller/autopilot_state/protocol.py
plugins/autopilot/controller/main.py
plugins/autopilot/contracts/controller/workflow-v1.json
plugins/autopilot/contracts/controller/fixtures-v1.json
tests/autopilot/test_controller_custody_discharge.py
plugins/autopilot/CHANGELOG.md
plugins/autopilot/contracts/controller-v1.json
plugins/autopilot/README.md
tools/autopilot/source-map.json
```

### Module: Custody
- **Maps to capability**: Custody and Deferrals
- **Responsibility**: Discharge custody and drain deferrals durably.
- **Exports**: `custody.record`, `custody.discharge`, the drain record type, `ledger-rotate`.
New symbols: `tests/autopilot/test_controller_custody_discharge.py`

## Dependency Graph

### Foundation Layer (Phase 0)
AP 00020 completed (custody rows, `batch.review_deferrals`, bounded git runner). Temporary roots only.

### Core Layer (Phase 1)
- **Custody and drain**: Depends on Phase 0.

### Integration Layer (Phase 2)
- **Delivery evidence**: Depends on Phase 1.

## Implementation Phases

### Phase 0: Foundation
**Tasks**:
- [ ] Characterize CLI-119, CLI-120 and CLI-177..184 from the frozen source. (depends on: declared prerequisites) — Acceptance: custody_equivalence pins list, resolve and help semantics, with `accept` recorded as deferred to AP 00016.

**Exit Criteria**: Named task scenarios pass.

### Phase 1: Core
**Tasks**:
- [ ] Implement custody record and discharge with tree proof. (depends on: Phase 0) — Acceptance: custody_revert_proven, custody_reintroduction_refused (nested project), custody_accept_refused, custody_findings_transferred, stall_with_exited_critical_at_cap_opens_custody (a stall at a site other than `cap_critical` with a `critical_exited` stage opens custody in the stall commit).
- [ ] Preserve pending critical custody across park, including after escalation. Refuse entry at 63 custody rows to reserve the last slot. (depends on: Phase 0) Acceptance: exercise stall, park and re-entry through the CLI. Check custody survives loss of the open stage, replay creates no second row, and entry succeeds at 62 rows but refuses at 63. PRD 00124 owns the verification waiver after re-entry.
- [ ] Implement the deferral drain and ledger capacity. (depends on: Phase 1 task 1) — Acceptance: drain_exact_row, drain_inactive_prd, drain_replay_after_commit, ledger_full_refused_before_rename, ledger_rotate_frees_capacity.

**Exit Criteria**: Named task scenarios pass.

### Phase 2: Integration
**Tasks**:
- [ ] Export `workflow.custody.v1` and refresh delivery evidence (controller-v1.json, README digest, successor receipt, AP 00014 receipt `package_revision` and `supersedes`, source-map rows CLI-119, CLI-120, CLI-177..184 and BEH-398 (custody journal) and the `behaviors` digest pin). (depends on: Phase 1) — Acceptance: tests/autopilot/test_helper_provenance_real.py and tests/autopilot/test_package.py pass against current bytes.

**Exit Criteria**: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q` and `python3 scripts/validate.py` pass.

## Test Strategy

### Critical Scenarios
- **Happy path**: revert at HEAD discharges; the ledger holds findings, follow-up and discharge identity.
- **Edge case**: a drain replayed after commit returns the committed result.
- **Error case**: a full ledger refuses stall before the PRD moves.

## Risks

- A custody range whose files later work changed cannot be discharged until AP 00016's attended `accept`.
