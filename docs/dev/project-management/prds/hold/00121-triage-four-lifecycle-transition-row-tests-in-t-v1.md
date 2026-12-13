---
catchup: skip
design: skip
ledger: deferred/202611301243-deferred.json
ledger_key: 9b3677d9fb95
source_prd: 00020-autopilot-controller-review-v1.md
severity: 🟠
---

# Triage: Four lifecycle transition-row tests in tests/autopilot/test_controller_review...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202611301243`, ledger `deferred/202611301243-deferred.json`, type `deferred_decision`, cycle `1`, raised against `00020-autopilot-controller-review-v1.md`.

Issue: Four lifecycle transition-row tests in tests/autopilot/test_controller_review.py (for example `[build-tasks_done]`, `[review-rework]`, `[review-converged]`) fail. `running(phase)` builds a workflow without a bound lane or `code_lane`, but `_to_review` now requires one. The `review-rework` and `review-converged` cases also fail, and one more raises `TypeError` from pathlib on a `None` repo_root. The transition characterization is unproven.

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `9b3677d9fb95`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `9b3677d9fb95` from `00020-autopilot-controller-review-v1.md` until a human triages it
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
