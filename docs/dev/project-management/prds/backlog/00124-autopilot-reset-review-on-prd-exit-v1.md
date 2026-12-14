---
default_model: opus
model_tier_rationale: Controller state and public contracts must agree across operations.
lane: full
eligibility: test -f docs/dev/project-management/prds/done/00020-autopilot-controller-review-v1.md
ledger_keys: ["e4fc9cf69b5c", "f49d71e9d01a"]
---
# Reset review and verification on PRD exit

Source: [PRD 00020 review](../../reviews/00020-autopilot-controller-review-v1-review-1.md). Original hold IDs: 00124, 00125.

## Problem

Stall and park save the base and clear active work, but only completion resets review and verification. A later entry can inherit the previous close or gate.

## Solution

Implement the following rules through the public controller operations.

## Requirements

### Must have

1. Reset active review and verification in the same commit that ends work on stall or park. Retain the saved base, gate and verification requirement for the returning PRD.
2. After a failed gate, stall and re-enter the same PRD with a docs-only change. Reject a verification waiver until valid verification is recorded. Enter a different PRD and confirm it starts with empty review history and verification. PRD 00116 owns the custody admission half of stub 00125.

### Nice to have

None.

## Implementation

### Module: Controller

- **Location**: `plugins/autopilot/controller/autopilot_state/files.py`, `plugins/autopilot/controller/autopilot_state/lifecycle.py`, `plugins/autopilot/controller/autopilot_state/review_close.py`, `tests/autopilot/test_controller_lifecycle.py`, `tests/autopilot/test_controller_review_close.py`
- **Responsibility**: Reset review and verification on PRD exit.
- **Exports**: Existing controller operations.

### Dependencies

PRD 00020 supplies the review state and operations.

## Tasks

### Phase 0: Foundation

- [ ] Recheck the reported behavior against the landed controller. Add a regression case for each rule above. Record any rule already satisfied and retain its passing test.

### Phase 1: Core

- [ ] Implement requirement 1 after Phase 0. Acceptance: Exit a PRD by stall and by park, then inspect the next entry. Verify the outcomes specified above.
- [ ] Implement requirement 2 after Phase 0. Acceptance: Re-enter a docs-only PRD after a failed gate. Verify the outcomes specified above.

## Success Criteria

- The regression cases pass through the controller, including persisted state where applicable.
- Refresh the controller delivery evidence for changed package bytes. Run the package provenance tests, the Autopilot suite and the repository validator.
