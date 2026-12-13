---
default_model: opus
model_tier_rationale: Controller state and public contracts must agree across operations.
lane: full
eligibility: test -f docs/dev/project-management/prds/done/00020-autopilot-controller-review-v1.md
ledger_keys: ["fba03a5850d6", "c9643bd32a69", "d9d1c6fbb661"]
---
# Commit escalation and recover a revoked review

Source: [PRD 00020 review](../../reviews/00020-autopilot-controller-review-v1-review-1.md). Original hold IDs: 00126, 00127, 00128.

## Problem

Solo escalation writes a null stage and finding references that the validators reject. A converged review also has an interval before handoff in which a job can be added or a code change can revoke acceptance.

## Solution

Implement the following rules through the public controller operations.

## Requirements

### Must have

1. On a solo close that escalates, omit the cleared stage and retain finding references in a form accepted by both the private state validator and the exported schema. Reload the persisted state and stage the full review.
2. Freeze ordinary task and job changes from a converged close through handoff. Through the public CLI, attempt to plan a job in that interval and check that the handoff still succeeds.
3. If acceptance is revoked before handoff, permit a new review generation. Test that the prior closes and reviewer sessions survive, the old close cannot authorize handoff, and the new round can close.

### Nice to have

None.

## Implementation

### Module: Controller

- **Location**: `plugins/autopilot/controller/autopilot_state/review.py`, `plugins/autopilot/controller/autopilot_state/review_close.py`, `plugins/autopilot/controller/autopilot_state/lifecycle.py`, `plugins/autopilot/controller/autopilot_state/protocol.py`, `plugins/autopilot/controller/autopilot_state/schema.py`, `plugins/autopilot/contracts/controller/workflow-v1.json`, `tests/autopilot/test_controller_review_close.py`, `tests/autopilot/test_controller_review_transitions.py`, `tests/autopilot/test_controller_schema_lifecycle_review.py`
- **Responsibility**: Commit escalation and recover a revoked review.
- **Exports**: Existing controller operations.

### Dependencies

PRD 00020 supplies the review state and operations.

## Tasks

### Phase 0: Foundation

- [ ] Recheck the reported behavior against the landed controller. Add a regression case for each rule above. Record any rule already satisfied and retain its passing test.

### Phase 1: Core

- [ ] Implement requirement 1 after Phase 0. Acceptance: Commit and reload a solo-to-full escalation. Verify the outcomes specified above.
- [ ] Implement requirement 2 after Phase 0. Acceptance: Attempt a late job between convergence and handoff. Verify the outcomes specified above.
- [ ] Implement requirement 3 after Phase 0. Acceptance: Stage again after the accepted code changes. Verify the outcomes specified above.

## Success Criteria

- The regression cases pass through the controller, including persisted state where applicable.
- Refresh the controller delivery evidence for changed package bytes. Run the package provenance tests, the Autopilot suite and the repository validator.
