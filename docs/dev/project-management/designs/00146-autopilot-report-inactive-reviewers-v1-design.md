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
dispatch 1 (claude): cardinal-sin 0, blocker 0, non-blocker 0, question 0
Host mapping: native reviewer OpenAI gpt-6.1-sol/medium; engagement retry inspected dispatch IDs, receipt ownership and missing active Bob status.
dispatch 2 (codex): cardinal-sin 0, blocker 0, non-blocker 3, question 2
Host role swap: independent Anthropic claude-sonnet-5.5/xhigh via Kiro, session sess_4805fcc1-a0b6-4567-a9d0-e96f8c903b87. Native Claude weekly quota and Copilot monthly quota exhausted; retained outputs in autopilot/reports/00146-design-review-2-*.
Non-blockers: packaged close-reader coverage may differ from legacy replay; dispatched-disabled contradiction is residual producer risk; confirm receipt owner and merge-commit requirement. Questions: batch-skipped Carl roster classification and optional-persona definition on smaller rosters. These are recorded, not design blockers. Implementation follows existing resolved-roster semantics and preserves reader behavior.
