# Discovery: Record the source's model change in the port drift ledger

## Classification
Depth: minimal | Date: 2026-12-24

Source: `idea.md` beside this file.

## Problem
Source commit `767a7cbc` landed after the port's pin `7e17947b`. The drift ledger is the place that keeps such commits until the next repin, and it has no row for this one. Without a row, a repin or a text change can bring the old model IDs back unseen.

## Requirements

### Must have
- One row for `767a7cbc` in the "Post-pin commits" table of `docs/dev/project-management/reviews/00012-post-pin-source-drift.md`.
- The row says that the port has no code to change: the controller picks a tier (`job_requirements` in `plugins/autopilot/controller/autopilot_state/policy.py`), never a model ID.
- The row gives the exact text corrections, their files, and the guard tests that go red with them.

### Out of scope
- The text corrections themselves. Each change of package bytes needs a full re-seal of the delivery receipts. No running code reads these lines. The next PRD that re-seals applies them.
- The repin to `767a7cbc`.
- The Fable 5 wording in `agent-invocation.md` and `subagent-dispatch.md`: the source did not change it, and the `fable` alias already selects the current model.

## Success Criteria
- The ledger has exactly one row for `767a7cbc`, and no other file changes.

## Discovery Log
No questions to the user: the repository answered them.

- Does the port pin a model ID in code? No. Searched `plugins/autopilot` at `3f06d0ec`: the IDs are in Markdown only.
- Do the text corrections pass the tests? Not alone. A trial edit on 2026-12-24 at `3f06d0ec` made three guard cases red: one in `test_procedures_recovery.py` and two in `test_procedures_run_autopilot_refs.py`. The provenance, inventory, closure and package tests stayed green (165 passed).
- Is there a precedent? Yes. PRD 00104 added a ledger row in the same way.
