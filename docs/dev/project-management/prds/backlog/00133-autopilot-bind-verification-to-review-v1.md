---
default_model: opus
model_tier_rationale: Controller state and public contracts must agree across operations.
lane: full
eligibility: test -f docs/dev/project-management/prds/done/00020-autopilot-controller-review-v1.md
ledger_keys: ["00a545d53b49", "7d558e31ddee", "044a929616f4"]
---
# Bind verification evidence to the reviewed tree

Source: [PRD 00020 review](../../reviews/00020-autopilot-controller-review-v1-review-1.md). Original hold IDs: 00133, 00134, 00135.

## Problem

Failed runs can retain an unchecked log hash. Verification revisions use the list length, and close and handoff can check a different tree from the one observed at staging.

## Solution

Implement the following rules through the public controller operations.

## Requirements

### Must have

1. Hash the referenced log for every outcome, including failed, timed-out and output-capped runs. Limit each summary integer to 0 through 999999999. For a green run, find the declared summary in the hashed bytes even if a later stderr line resembles a summary.
2. Keep the newest 16 verification rows. Record the 17th and 18th successfully with strictly increasing revisions and verify that an evicted or superseded row cannot restore stale acceptance.
3. Bind the row used by close to the observed stage head. At handoff and completion check the recorded head and tree under the existing same-code rules. Test a changed tree between observation and close, and a permitted same-code change.

### Nice to have

None.

## Implementation

### Module: Controller

- **Location**: `plugins/autopilot/controller/autopilot_state/verification.py`, `plugins/autopilot/controller/autopilot_state/review_close.py`, `plugins/autopilot/controller/autopilot_state/lifecycle.py`, `tests/autopilot/test_controller_evidence_record.py`, `tests/autopilot/test_controller_review_close_full.py`, `tests/autopilot/test_controller_evidence_between.py`
- **Responsibility**: Bind verification evidence to the reviewed tree.
- **Exports**: Existing controller operations.

### Dependencies

PRD 00020 supplies the review state and operations.

## Tasks

### Phase 0: Foundation

- [ ] Recheck the reported behavior against the landed controller. Add a regression case for each rule above. Record any rule already satisfied and retain its passing test.

### Phase 1: Core

- [ ] Implement requirement 1 after Phase 0. Acceptance: Record each run outcome with matching and mismatched log bytes. Verify the outcomes specified above.
- [ ] Implement requirement 2 after Phase 0. Acceptance: Append verification rows across two evictions. Verify the outcomes specified above.
- [ ] Implement requirement 3 after Phase 0. Acceptance: Change HEAD between stage observation, close and handoff. Verify the outcomes specified above.

## Success Criteria

- The regression cases pass through the controller, including persisted state where applicable.
- Refresh the controller delivery evidence for changed package bytes. Run the package provenance tests, the Autopilot suite and the repository validator.
