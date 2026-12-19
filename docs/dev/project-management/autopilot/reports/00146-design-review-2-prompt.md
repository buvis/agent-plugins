Read-only independent design review. No tools needed; all inputs follow. Return findings only with severity cardinal-sin|blocker|non-blocker|question, title, evidence, suggested_fix. Anchor each finding and checked-correct note to a section. Inspect at least three concerns. Blocking: wrong or unbuildable design. Non-blocking: real concern that does not block planning. Question: ambiguity. Not everything is a blocker.
# Cardinal sins (immediate blockers)


Flag any of these as blockers regardless of justification. They are non-negotiable because getting them wrong has asymmetric, usually irreversible cost:

- No rollback plan for stateful changes
- Secrets in config files, plaintext environment variables, or source code
- Single point of failure on a write path, without explicit acceptance and justification
- No identified human owner for production operation
- No observability for user-visible operations (no way to know if it is broken)
- "We will figure it out later" attached to a load-bearing concern (security, data integrity, observability, compliance)
- Unbounded resource consumption with no limits, quotas, or backpressure
- Schema changes without a migration plan
- Vendor lock-in for critical infrastructure without an exit strategy
- Authentication or authorization deferred to a later phase
- Data deletion, correction, or export with no defined path (compliance trap)
- Persistent data without a backup and tested restore procedure
- Public API contracts without a versioning strategy
- Hardcoded credentials, keys, or tokens anywhere in the doc or referenced code
- Critical decisions made by acclamation without recorded alternatives or rationale


PRD:
---
default_model: sonnet
model_tier_rationale: The status mapping, text edits and regression cases are specified.
eligibility: ls docs/dev/project-management/prds/done/00020-* # link-ok: lifecycle output; 00020 re-seals the same delivery pins
---
# Report inactive reviewers as skipped at review close

## Problem

PRD 00020 cycle 3 ran Alice, Blake, Bob and Carl. Its review file listed those four in the agents block. The installed 0.10.0 close reader reported Eve's fable lens as lost. No Eve dispatch had gone missing.

The portable review-file format defines `disabled` but its example marks all five personas available. It gives the writer no rule for an inactive optional reviewer. The packaged close proposal already returns just the validated reviewer results.

## Solution

Write the existing disabled status for an optional persona outside the resolved roster. On 2026-12-16, replaying the cycle 3 file with only `eve: disabled` added changed fable from lost to skipped. Both dispatch outcomes stayed the same. Removing Bob's status while retaining his dispatch ID still closed his row as lost.

## Requirements

### Must have

- Add this rule to step 8 and the review-file format. “For each optional persona outside the resolved roster, write its status as disabled in the agents block. Omit it from the reviewers list and dispatch rows. For a persona on the roster, use the actual outcome. A missing result alone never establishes that a persona was disabled.”
- Show Alice, Blake, Bob and Carl available, Eve disabled, and only the four participants in the reviewers list. Include only real dispatch IDs in the dispatch rows.
- Apply the rule to inactive Carl, including a batch skip with its recorded reason. A timeout, exhausted retry or successful substitute for an active persona retains its existing outcome. A dispatched reviewer without a reported status can still be identified as lost.

### Nice to have

None.

## Implementation

### Module: Review file producer

- **Location**: `plugins/autopilot/skills/review-work-completion/SKILL.md`, `plugins/autopilot/skills/review-work-completion/references/output-formats.md`
- **Responsibility**: Write each agent status from the resolved roster and dispatch results.
- **Exports**: Review-file frontmatter.

### Module: Regression and delivery checks

- **Location**: `tests/autopilot/test_procedures_review.py`, `tests/autopilot/test_review_close_helpers.py`, `plugins/autopilot/CHANGELOG.md`, `docs/dev/project-management/autopilot/reports/00015-procedure-delivery-receipts.json`, `tools/autopilot/source-map.json`, `tests/autopilot/test_helper_provenance_real.py`
- **Responsibility**: Pin the shipped example and the writer instruction. Refresh the delivery receipt for the changed procedure.
- **New symbols**: `test_review_file_marks_inactive_reviewers_disabled`
- **Exports**: None.

### Dependencies

PRD 00015 provides the portable review skill. PRD 00020 lands first because its landing changes the same delivery pins.

## Tasks

### Phase 0: Foundation

- [ ] Add the procedure regression test. Read the Review File Format example and check the agents, reviewers and dispatch rows by name. Check the step 8 rule for an inactive persona and the missing-result exception. Acceptance: the test fails against the old example. If the example already passes, check both optional-persona cases before editing it.

### Phase 1: Core

- [ ] After Phase 0, apply the instruction and format example above. Record the change in the plugin changelog. Acceptance: the regression passes with Eve disabled and no Eve dispatch. The rule covers inactive Carl. A rostered Bob with a missing result cannot be classified as disabled. Run the existing clean-evidence close test as a control.
- [ ] After the procedure change, check which receipt owns the two procedure files. Refresh its delivery pins against the committed package. Acceptance: the procedure map, package and provenance tests pass on the final committed bytes.

## Success Criteria

- The four-reviewer file represents Eve as skipped under the 0.10.0 close rules. Active reviewer outcomes and dispatch accounting remain accurate. The portable close proposal contains only validated reviewer results.
- The Autopilot test suite and the repository validator pass. Regression tests run from repository fixtures without an installed legacy plugin.

DESIGN:
# Design: report inactive reviewers

## Architecture fit
Change the portable review producer instructions. Keep close-reader behavior unchanged.

## Module placement
Edit plugins/autopilot/skills/review-work-completion/SKILL.md and references/output-formats.md. Add regression coverage in tests/autopilot/test_procedures_review.py and retain close-helper controls. Refresh the owning delivery receipt and source map using existing tools.

## Interfaces & contracts
For each optional persona outside the resolved roster, write its status as disabled in the agents block. Omit it from the reviewers list and dispatch rows. For a persona on the roster, use the actual outcome. A missing result alone never establishes that a persona was disabled.
The example lists alice, blake, bob and carl as available, eve as disabled, reviewers: alice,blake,bob,carl, and only actual participating dispatch IDs.
Inactive Carl, including a batch skip, carries its recorded reason. Active timeouts, exhausted retries and successful substitutes retain existing outcomes. A dispatched reviewer without a status remains identifiable as lost.

## Data flow
Resolved roster plus dispatch outcomes determine review frontmatter. The close reader consumes it without changes. Delivery pins bind the committed procedure bytes.

## Reuse inventory
Existing output-formats.md Review File Format defines disabled. Existing test_review_close_helpers.py:test_clean_evidence_with_no_consolidated_rows_prepares_empty_proposals is the control. Existing dispatch_rows maps persona names to IDs.

## Alternatives considered
Choose the smallest diff: clarify producer rules and correct its example. Changing close-reader inference would conceal lost active results. Adding a new status would change the format without benefit.

## Risks & edge cases
Do not infer inactivity from absent output. Distinguish inactive Carl from an active failed Carl. Future optional personas can use the same roster rule; new outcome types remain separate work. Package revision pins require a committed package before receipt refresh.

## Test strategy outline
Write the named regression first and observe failure against old instructions. Parse the example by persona and check both optional cases and missing-result exception. Run the clean-evidence close control, procedure/provenance checks, complete Autopilot suite and repository validator.

## Review log
