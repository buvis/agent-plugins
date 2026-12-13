---
catchup: skip
design: skip
ledger: deferred/202611301243-deferred.json
ledger_key: 464d31a31a1e
source_prd: 00020-autopilot-controller-review-v1.md
severity: 🟠
---

# Triage: The PRD exit criterion (`python -m pytest tests/autopilot -q` passes) is not...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202611301243`, ledger `deferred/202611301243-deferred.json`, type `deferred_decision`, cycle `1`, raised against `00020-autopilot-controller-review-v1.md`.

Issue: The PRD exit criterion (`python -m pytest tests/autopilot -q` passes) is not met: 356 failed, exit 1. This includes the task-1 Phase 0 characterization suite in the reviewed diff. I re-ran `tests/autopilot/test_controller_review.py`: 67 fail. They are `test_review_policy_equivalence_every_transition_row_drives_apply_to_its_phase` for build-tasks_done, review-rework and done-more_prds, and `..._evidence_fixture_outcome_is_preserved` and `..._one_change_to_accepted_is_rejected` (the policy-digest cause above). Tasks 12 and 14 were marked completed with a red suite.

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `464d31a31a1e`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `464d31a31a1e` from `00020-autopilot-controller-review-v1.md` until a human triages it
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
