---
catchup: skip
design: skip
ledger: deferred/202611301243-deferred.json
ledger_key: fe83d3e80bda
source_prd: 00020-autopilot-controller-review-v1.md
severity: 🟠
---

# Triage: `prd.stall` at any site other than `cap_critical` still clears an open stage...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202611301243`, ledger `deferred/202611301243-deferred.json`, type `deferred_decision`, cycle `3`, raised against `00020-autopilot-controller-review-v1.md`.

Issue: `prd.stall` at any site other than `cap_critical` still clears an open stage whose `critical_exited` is true, with no custody row. Design a6-d1-1 (design:1779-1784) requires the stall commit to open custody (site `cap_critical`) and names test `stall_with_exited_critical_at_cap_opens_custody`; no such test exists and `critical_exited` is never read by the stall path. Deferred to PRD 00116 by user decision at the cycle 3 cap pause (design:2140 allows naming it a PRD 00116 limit).

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `fe83d3e80bda`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `fe83d3e80bda` from `00020-autopilot-controller-review-v1.md` until a human triages it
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
