---
catchup: skip
design: skip
ledger: deferred/202611301243-deferred.json
ledger_key: 4d86491b9bf0
source_prd: 00020-autopilot-controller-review-v1.md
severity: 🟠
---

# Triage: `prd.stall` can clear a stage after an accepted critical exit without opening...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202611301243`, ledger `deferred/202611301243-deferred.json`, type `deferred_decision`, cycle `1`, raised against `00020-autopilot-controller-review-v1.md`.

Issue: `prd.stall` can clear a stage after an accepted critical exit without opening custody. It also accepts `site=cap_critical` without checking for custody tied to the last close. Enforce both rules in the saga and test the public stall and re-entry path.

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `4d86491b9bf0`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `4d86491b9bf0` from `00020-autopilot-controller-review-v1.md` until a human triages it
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
