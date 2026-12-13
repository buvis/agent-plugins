---
catchup: skip
design: skip
ledger: deferred/202611301243-deferred.json
ledger_key: 605227c4669b
source_prd: 00020-autopilot-controller-review-v1.md
severity: 🟠
---

# Triage: Public CLI emits error codes outside the closed `error_code` enum (`bind_phas...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202611301243`, ledger `deferred/202611301243-deferred.json`, type `deferred_decision`, cycle `3`, raised against `00020-autopilot-controller-review-v1.md`.

Issue: Public CLI emits error codes outside the closed `error_code` enum (`bind_phase`, `lane_below_floor`, `uncardable`, `rework_cap_too_large`, `bases_full`, `base_diverged`, `prd_name_invalid`). Settled deferral: same defect as the cycle 1 deferral at policy.py:154.

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `605227c4669b`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `605227c4669b` from `00020-autopilot-controller-review-v1.md` until a human triages it
- **Exports**: none

### Dependencies
- triage: No dependencies (foundation)

## Tasks

### Phase 0: Foundation
- [ ] triage: promote to backlog or close - Acceptance: this file is no longer under docs/dev/project-management/prds/hold/

### Phase 1: Core
No implementation tasks until attended triage.

## Success Criteria

- This file is no longer under `docs/dev/project-management/prds/hold/`.
