---
default_model: opus
model_tier_rationale: Crash and replay recovery of controller sagas guards data integrity across lease changes and capacity limits.
lane: full
rework_cap: 3
plan_expansion: allow
eligibility: ls docs/dev/project-management/prds/done/00020-* # link-ok: lifecycle output
---
# Autopilot controller saga receipt and replay recovery

Source: split from [PRD 00020](../done/00020-autopilot-controller-review-v1.md) on 2026-12-06 by user decision, after its fifth design review failed. Open items d3-1..d3-3 and the recorded limit d2-12 of that review (`../../designs/00020-autopilot-controller-review-v1-design.md` § Review log) are kernel properties: the AP 00019 `prd.stall`, `prd.park` and `prd.defer` sagas share them, so they are fixed here once for every saga instead of inside the review PRD.

## Overview

### Problem Statement
A controller saga (complete, stall, park, defer) commits its state change and writes its replay receipt in two separate transactions (`protocol.py:470-487`). A retry after a crash between them must return the original result exactly once. Today four gaps break that: a full receipt list makes `record_receipt` fail on every retry (`actors.py:327-335`); another operation can record a receipt under the pending saga's request id (`protocol.py:228-265,302-317`); a sealed completion whose actor left the registry after an owner release can never be finished, because its request digest binds that actor (`owner.py:252-281`, `protocol.py:310-317`); and `batch.last_complete` proves only the most recent completion, so an earlier completion without a receipt cannot be replayed after a later PRD completes.

### Target Users
Operators and loops that retry controller requests after a crash, and maintainers of the controller kernel.

### Success Metrics
Every committed saga can be replayed to its original result by an authorized retry, at any receipt-list fill level and after an owner lease change; no other request can take over its id.

## Functional Decomposition

### Capability: Saga recovery

#### Feature: Receipt capacity reserved per saga
- **Description**: A saga that will need a receipt cannot start without room for it.
- **Inputs**: Receipt list size, the kernel's normal and hard receipt limits.
- **Outputs**: Refusal before any intent or rename when no receipt slot is free.
- **Behavior**: Reserve one receipt slot at saga admission and hold it until the receipt is written; refuse the saga (`capacity_low`) before any effect when no slot is free. A retry of a committed saga always finds its reserved slot.

#### Feature: Request id ownership for pending sagas
- **Description**: A pending or committed saga owns its request id.
- **Inputs**: Pending markers, `batch.last_complete` and the saga's stored request digest.
- **Outputs**: Refusal of any other operation that reuses the id.
- **Behavior**: Any operation whose request id names a pending marker or a committed saga without a receipt is refused (`request_id_in_use`) unless it is the same request (same digest).

#### Feature: Completion after a lease change
- **Description**: Define who may finish a sealed saga after an owner release.
- **Inputs**: The stored request digest and actor, the current owner lease, the operator actor.
- **Outputs**: An authorized finish path that keeps the original result.
- **Behavior**: The original actor finishes it while registered. After that actor leaves, the current owner or the operator may finish the sealed saga through an explicit recovery operation that records both identities; the result and the receipt keep the original request digest.

#### Feature: Replay proof per saga
- **Description**: Every committed saga stays replayable until its receipt exists.
- **Inputs**: Saga commits and receipts.
- **Outputs**: A bounded per-request record of committed sagas without receipts.
- **Behavior**: Replace the single `batch.last_complete` with one record per committed saga whose receipt is not yet written (bounded by the reserved receipt slots above); remove the record in the transaction that writes the receipt. Never store the receipt in the saga's commit step (attempt 5 d2-1, d2-2 of PRD 00020 showed that strands the recovery marker). Store each park's original `systemic_halt` flag in its record, and lift the `replay_unprovable` refusal that PRD 00020 adds for receiptless park replays (its design, attempt 7 a6-d3-10).

## Structural Decomposition

### Repository Structure

```text
plugins/autopilot/controller/autopilot_state/protocol.py
plugins/autopilot/controller/autopilot_state/lifecycle.py
plugins/autopilot/controller/autopilot_state/files.py
plugins/autopilot/controller/autopilot_state/actors.py
plugins/autopilot/controller/autopilot_state/owner.py
plugins/autopilot/controller/autopilot_state/schema.py
plugins/autopilot/contracts/controller/workflow-v1.json
plugins/autopilot/contracts/controller/fixtures-v1.json
tests/autopilot/test_controller_saga_recovery.py
plugins/autopilot/CHANGELOG.md
plugins/autopilot/contracts/controller-v1.json
plugins/autopilot/README.md
tools/autopilot/source-map.json
```

### Module: Saga recovery
- **Maps to capability**: Saga recovery
- **Responsibility**: Exactly-once replay of every controller saga across crashes, capacity limits and lease changes.
- **Exports**: The receipt reservation, the request-id rule, the recovery finish operation and the per-saga replay record.
New symbols: `tests/autopilot/test_controller_saga_recovery.py`

## Dependency Graph

### Foundation Layer (Phase 0)
AP 00020 completed (the sealed `prd.complete` saga and `batch.last_complete` it adds). Temporary roots only.

### Core Layer (Phase 1)
- **Saga recovery**: Depends on Phase 0.

### Integration Layer (Phase 2)
- **Delivery evidence**: Depends on Phase 1.

## Implementation Phases

### Phase 0: Foundation
**Tasks**:
- [ ] Reproduce the four gaps through `main.py apply` for complete, stall, park and defer. (depends on: declared prerequisites) — Acceptance: receipt_full_retry_fails, foreign_request_takes_id, sealed_completion_after_release, earlier_completion_unreplayable fail on the current code.

**Exit Criteria**: Named task scenarios fail before the fix.

### Phase 1: Core
**Tasks**:
- [ ] Reserve receipt capacity at saga admission and own request ids for pending sagas. (depends on: Phase 0) — Acceptance: receipt_slot_reserved, saga_refused_without_slot, request_id_in_use_refused, same_request_replays.
- [ ] Add the per-saga replay record and the recovery finish after a lease change. (depends on: Phase 1 task 1) — Acceptance: earlier_completion_replays_after_later_one, sealed_completion_finished_by_owner_after_release, recovery_finish_keeps_original_digest, first_park_replays_original_halt_after_second_park.

**Exit Criteria**: The Phase 0 scenarios now pass.

### Phase 2: Integration
**Tasks**:
- [ ] Export the contract changes and refresh delivery evidence (controller-v1.json, README digest, successor receipt and the `behaviors` digest pin). (depends on: Phase 1) — Acceptance: tests/autopilot/test_helper_provenance_real.py and tests/autopilot/test_package.py pass against current bytes.

**Exit Criteria**: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q` and `python3 scripts/validate.py` pass.

## Test Strategy

### Critical Scenarios
- **Happy path**: a crash between commit and receipt, then a retry, returns the original result once.
- **Edge case**: a retry with the receipt list at its normal limit still records the receipt.
- **Error case**: another request reusing a pending saga's id is refused.

## Risks

- The recovery finish after a lease change is a new authority path; it must not let an operator change a saga's result.
- Until this PRD lands, PRD 00020 carries these four gaps as recorded limits.
