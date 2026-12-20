---
default_model: opus
model_tier_rationale: Controller state and public contracts must agree across operations.
lane: full
eligibility: test -f docs/dev/project-management/prds/done/00020-autopilot-controller-review-v1.md
ledger_keys: ["58da15b03c4c", "bc79460c3004"]
---
# Keep build and reviewer sessions separate across owner changes

Source: [PRD 00020 review](../../reviews/00020-autopilot-controller-review-v1-review-1.md). Original hold IDs: 00129, 00130.

## Problem

Entry records a builder session, but subsequent owners can perform build or rework without entering that history. An unsuccessful exit also applies fewer session checks than close.

## Solution

Implement the following rules through the public controller operations.

## Requirements

### Must have

1. Record the current build or rework owner on the commits identified by the PRD 00020 design. Deduplicate session IDs and set the overflow flag at the design limit. Exercise owner rotation and overflow through public operations.
2. Apply the forbidden-session checks before persisting every review exit with a session ID. Cover staged builder identities, the current coordinator, and a rework owner reporting as a delta reviewer. Reject the conflicting exit without consuming the attempt and accept a distinct permitted session.

### Nice to have

None.

## Implementation

### Module: Controller

- **Location**: `plugins/autopilot/controller/autopilot_state/protocol.py`, `plugins/autopilot/controller/autopilot_state/review.py`, `plugins/autopilot/controller/autopilot_state/review_close.py`, `plugins/autopilot/controller/autopilot_state/lifecycle.py`, `tests/autopilot/test_controller_review_exit.py`, `tests/autopilot/test_controller_review_close.py`
- **Responsibility**: Keep build and reviewer sessions separate across owner changes.
- **Exports**: Existing controller operations.

### Dependencies

PRD 00020 supplies the review state and operations.

## Tasks

### Phase 0: Foundation

- [ ] Recheck the reported behavior against the landed controller. Add a regression case for each rule above. Record any rule already satisfied and retain its passing test.

### Phase 1: Core

- [ ] Implement requirement 1 after Phase 0. Acceptance: Rotate build and rework owners and fill the session history. Verify the outcomes specified above.
- [ ] Implement requirement 2 after Phase 0. Acceptance: Submit each exit outcome with a forbidden and a permitted identity. Verify the outcomes specified above.

## Success Criteria

- The regression cases pass through the controller, including persisted state where applicable.
- Refresh the controller delivery evidence for changed package bytes. Run the package provenance tests, the Autopilot suite and the repository validator.
