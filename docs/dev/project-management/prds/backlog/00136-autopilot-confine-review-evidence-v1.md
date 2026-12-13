---
default_model: opus
model_tier_rationale: Controller state and public contracts must agree across operations.
lane: full
eligibility: test -f docs/dev/project-management/prds/done/00020-autopilot-controller-review-v1.md
ledger_keys: ["88911c74774b", "0f1da77ad0d4", "c03e3dcb90e4"]
---
# Confine evidence and verify helper origins

Source: [PRD 00020 review](../../reviews/00020-autopilot-controller-review-v1-review-1.md). Original hold IDs: 00136, 00137, 00140.

## Problem

The evidence readers permit regular files anywhere in the repository. Tree observation skips the last symlink component, and helper failures can surface as an evidence error or load a module of unknown origin.

## Solution

Implement the following rules through the public controller operations.

## Requirements

### Must have

1. Require verification artifacts, logs and reviewer evidence under the project store roots before reading them. Cover ignored and tracked files outside the store, a nested project, and valid evidence inside its store.
2. Reject a product link whose final target is itself a symlink, including an ignored link into the store. Check both tree observation and same-code comparison.
3. Use origin-checked package helpers for staging, close and verification. Missing or wrong-origin helpers return incompatible_contract through the public CLI. Invalid caller evidence still returns rejected_evidence.

### Nice to have

None.

## Implementation

### Module: Controller

- **Location**: `plugins/autopilot/controller/autopilot_state/review.py`, `plugins/autopilot/controller/autopilot_state/review_close.py`, `plugins/autopilot/controller/autopilot_state/verification.py`, `plugins/autopilot/controller/autopilot_state/bounded.py`, `plugins/autopilot/controller/autopilot_state/protocol.py`, `tests/autopilot/test_controller_evidence_tree.py`, `tests/autopilot/test_controller_evidence_between.py`, `tests/autopilot/test_controller_evidence_record.py`, `tests/autopilot/test_controller_review_close.py`
- **Responsibility**: Confine evidence and verify helper origins.
- **Exports**: Existing controller operations.

### Dependencies

PRD 00020 supplies the review state and operations.

## Tasks

### Phase 0: Foundation

- [ ] Recheck the reported behavior against the landed controller. Add a regression case for each rule above. Record any rule already satisfied and retain its passing test.

### Phase 1: Core

- [ ] Implement requirement 1 after Phase 0. Acceptance: Read artifacts and logs inside and outside a nested project store. Verify the outcomes specified above.
- [ ] Implement requirement 2 after Phase 0. Acceptance: Check the final symlink target during observation and same-code comparison. Verify the outcomes specified above.
- [ ] Implement requirement 3 after Phase 0. Acceptance: Exercise missing, wrong-origin and valid helpers at all three operations. Verify the outcomes specified above.

## Success Criteria

- The regression cases pass through the controller, including persisted state where applicable.
- Refresh the controller delivery evidence for changed package bytes. Run the package provenance tests, the Autopilot suite and the repository validator.
