---
catchup: skip
design: skip
ledger: deferred/202611301243-deferred.json
ledger_key: fba03a5850d6
source_prd: 00020-autopilot-controller-review-v1.md
severity: 🟠
---

# Triage: A solo close that escalates writes `stage: null` and `lane_escalated.finding_...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202611301243`, ledger `deferred/202611301243-deferred.json`, type `deferred_decision`, cycle `1`, raised against `00020-autopilot-controller-review-v1.md`.

Issue: A solo close that escalates writes `stage: null` and `lane_escalated.finding_refs`. Both state validators reject that output, so public close cannot commit the escalation or retain its findings. Omit the cleared stage and type the finding references in both schemas.

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `fba03a5850d6`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `fba03a5850d6` from `00020-autopilot-controller-review-v1.md` until a human triages it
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
