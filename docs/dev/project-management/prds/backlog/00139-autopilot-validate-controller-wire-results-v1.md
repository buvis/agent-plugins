---
default_model: opus
model_tier_rationale: Controller state and public contracts must agree across operations.
lane: full
eligibility: test -f docs/dev/project-management/prds/done/00020-autopilot-controller-review-v1.md
ledger_keys: ["d9f7e281c749", "7cba95c5762f", "605227c4669b"]
---
# Validate controller results and refusals on the wire

Source: [PRD 00020 review](../../reviews/00020-autopilot-controller-review-v1-review-1.md). Original hold IDs: 00138, 00139, 00143.

## Problem

The public schema omits runtime success results. Some policy and entry refusals carry rule names outside the error enum, and legacy work can raise a missing-key exception.

## Solution

Implement the following rules through the public controller operations.

## Requirements

### Must have

1. Return rejected_evidence with the specific rule on stderr for bind_phase, lane_below_floor, uncardable, rework_cap_too_large, bases_full, base_diverged and prd_name_invalid. Exercise bind, entry and handoff via the CLI and validate the response schema.
2. Handle legacy work lacking a code lane with a typed refusal wherever a lane is required. Test an AP 00019 work row without an exception or partial write. PRD 00114 owns adopting that work into a valid review.
3. Cover every public operation in the exported result schema, including job count and stall, park and defer success shapes. Validate actual CLI responses and stored receipts for operations that write them, including replay. Retain rejection of malformed results.

### Nice to have

None.

## Implementation

### Module: Controller

- **Location**: `plugins/autopilot/controller/autopilot_state/policy.py`, `plugins/autopilot/controller/autopilot_state/lifecycle.py`, `plugins/autopilot/controller/autopilot_state/lane.py`, `plugins/autopilot/controller/autopilot_state/protocol.py`, `plugins/autopilot/controller/autopilot_state/schema.py`, `plugins/autopilot/contracts/controller/workflow-v1.json`, `tests/autopilot/test_controller_schema_lifecycle.py`, `tests/autopilot/test_controller_schema_lifecycle_review.py`, `tests/autopilot/test_controller_integration.py`
- **Responsibility**: Validate controller results and refusals on the wire.
- **Exports**: Existing controller operations.

### Dependencies

PRD 00020 supplies the review state and operations.

## Tasks

### Phase 0: Foundation

- [ ] Recheck the reported behavior against the landed controller. Add a regression case for each rule above. Record any rule already satisfied and retain its passing test.

### Phase 1: Core

- [ ] Implement requirement 1 after Phase 0. Acceptance: Validate each named refusal on stdout and its rule on stderr. Verify the outcomes specified above.
- [ ] Implement requirement 2 after Phase 0. Acceptance: Bind and hand off work from AP 00019. Verify the outcomes specified above.
- [ ] Implement requirement 3 after Phase 0. Acceptance: Validate each operation result and applicable receipt, including replay. Verify the outcomes specified above.

## Success Criteria

- The regression cases pass through the controller, including persisted state where applicable.
- Refresh the controller delivery evidence for changed package bytes. Run the package provenance tests, the Autopilot suite and the repository validator.
