---
catchup: skip
design: skip
ledger: deferred/202611301243-deferred.json
ledger_key: 701731eb2ffc
source_prd: 00020-autopilot-controller-review-v1.md
severity: 🟠
---

# Triage: plugins/autopilot/contracts/review-policy-v1.json:420 changes the solo lane t...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202611301243`, ledger `deferred/202611301243-deferred.json`, type `deferred_decision`, cycle `1`, raised against `00020-autopilot-controller-review-v1.md`.

Issue: plugins/autopilot/contracts/review-policy-v1.json:420 changes the solo lane to `fresh_coordinator_review: true` and gives a new `policy_digest` (cfd9fd5a... to 1b7fe6d6...). The AP00012 pin `contracts/review-fixtures-v1.json` still has the old digest and `false`. The design says solo has no fresh-coordinator rule (a7-d1-q1, design:2249), and `tests/autopilot/test_contract.py:153` asserts `fresh_coordinator_review is (name != "solo")`. The edit is in commit 8ad636c (task 12), which the design never lists as a contract edit, and the CHANGELOG does not mention it. It causes most of the 356 failures: `test_review_evidence_helpers`, `test_review_helpers_contract`, `test_review_helpers`, `test_cap_recovery_helpers`, `test_helper_recovery_v3`, `test_review_close_helpers`, `test_contract` and others report `schema_invalid`, `invalid-expected-context` or a digest mismatch. Fix: revert the policy edit, or regenerate every dependent pin and fixture and justify the edit in the design.

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `701731eb2ffc`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `701731eb2ffc` from `00020-autopilot-controller-review-v1.md` until a human triages it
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
