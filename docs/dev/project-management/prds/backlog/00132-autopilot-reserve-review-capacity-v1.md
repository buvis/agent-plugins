---
default_model: opus
model_tier_rationale: Controller state and public contracts must agree across operations.
lane: full
eligibility: test -f docs/dev/project-management/prds/done/00020-autopilot-controller-review-v1.md
ledger_keys: ["3f69767d9d4a", "effa864af30e"]
---
# Reserve enough capacity to finish a staged review

Source: [PRD 00020 review](../../reviews/00020-autopilot-controller-review-v1-review-1.md). Original hold IDs: 00131, 00132.

## Problem

Staging measures workflow bytes alone and checks retry slots only once. Close uses the byte cap for one reviewer across all evidence. A valid stage can therefore become impossible to close.

## Solution

Implement the following rules through the public controller operations.

## Requirements

### Must have

1. Check the complete candidate state at staging. Keep 4 MiB and 256 receipt slots free against the normal admission limits. Test both boundaries with a small workflow and a large private state or receipt list.
2. Keep the remaining review retry slots available on each job append. Accept an unrelated job with surplus room and refuse one that would take a reserved slot. A legal retry must still fit.
3. Enforce 24 MiB per exit envelope and the separate close limits of 256 artifacts and 256 MiB total reads. Close a valid maximum envelope with a shared review file. Refuse an over-budget close before committing any effects.

### Nice to have

None.

## Implementation

### Module: Controller

- **Location**: `plugins/autopilot/controller/autopilot_state/review.py`, `plugins/autopilot/controller/autopilot_state/review_close.py`, `plugins/autopilot/controller/autopilot_state/protocol.py`, `plugins/autopilot/controller/autopilot_state/jobs.py`, `plugins/autopilot/controller/autopilot_state/actors.py`, `plugins/autopilot/controller/autopilot_state/bounded.py`, `tests/autopilot/test_controller_review.py`, `tests/autopilot/test_controller_review_close_full.py`
- **Responsibility**: Reserve enough capacity to finish a staged review.
- **Exports**: Existing controller operations.

### Dependencies

PRD 00020 supplies the review state and operations.

## Tasks

### Phase 0: Foundation

- [ ] Recheck the reported behavior against the landed controller. Add a regression case for each rule above. Record any rule already satisfied and retain its passing test.

### Phase 1: Core

- [ ] Implement requirement 1 after Phase 0. Acceptance: Stage at both state and receipt headroom boundaries. Verify the outcomes specified above.
- [ ] Implement requirement 2 after Phase 0. Acceptance: Append an unrelated job with and without surplus retry capacity. Verify the outcomes specified above.
- [ ] Implement requirement 3 after Phase 0. Acceptance: Close a maximum-size envelope together with the shared review file. Verify the outcomes specified above.

## Success Criteria

- The regression cases pass through the controller, including persisted state where applicable.
- Refresh the controller delivery evidence for changed package bytes. Run the package provenance tests, the Autopilot suite and the repository validator.
