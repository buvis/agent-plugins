---
design: skip
model_tier_rationale: default_model omitted on purpose - one ledger row transcribed from exact text, haiku is enough; acceptance is rg, git diff and the repo validator
---
# Record the source's model change in the port drift ledger

Source: docs/dev/project-management/intake/processed/00153-record-source-model-bump/discovery.md
Scope: repo

## Problem

The frozen source buvis/claude-autopilot got one code commit after the port's pin 7e17947b. The user gave a freeze exception for it on 2026-12-24. Commit 767a7cbc moves the pinned models of the phase sessions from Opus 5 and Sonnet 5 to Opus 5.6 and Sonnet 5.6, and the default fallback model now reads the routed Sonnet constant instead of a second copy of the ID. The drift ledger has no row for it, and it still calls 7e17947b the final source commit. Without a row, a later repin or text change can bring the old IDs back unseen.

## Solution

Use the existing mechanism, as PRD 00104 did: add one row to the "Post-pin commits" table of the drift ledger. The row records that the port has no code to change, because its controller picks a tier and never a model ID (plugins/autopilot/controller/autopilot_state/policy.py:145-151). It also gives the exact corrections for four ported texts. This PRD does not make those corrections: each change of package bytes needs a full re-seal of the delivery receipts, and no running code reads these lines. The next PRD that re-seals applies them. No CHANGELOG entry: maintainer record only, nothing ships.

## Requirements

### Must have
- The "Post-pin commits" table gains the row below as its last row, directly before the paragraph that starts "Port of `9dba4206`".
- The row names the four texts, the exact corrections and the guard tests that go red with them.
- No other file changes.

### Nice to have
- None.

## Implementation

### Module: drift-ledger
- **Location**: `docs/dev/project-management/reviews/00012-post-pin-source-drift.md`
- **Responsibility**: Record post-pin source commits with their owners until the repin.
- **Exports**: one row in the section "Post-pin commits"

### Dependencies
- drift-ledger: No dependencies (foundation)

## Tasks

### Phase 0: Foundation
- [ ] Re-check the premises. Premise 1: `rg -n "767a7cbc" docs/dev/project-management/reviews/00012-post-pin-source-drift.md` finds nothing. Premise 2: `rg -n "claude-(opus|sonnet)-" plugins/autopilot -g "*.py"` finds nothing (the port still pins no model ID in code). If either premise is false, stop and report; do not edit. - Acceptance: both checks run and their results are in the task report.

### Phase 1: Core
- [ ] Insert the row below into the ledger at the place given in Requirements (depends on: Phase 0) - Acceptance: `rg -c "^\| .767a7cbc. \|" docs/dev/project-management/reviews/00012-post-pin-source-drift.md` prints 1, and `git diff --stat` lists only the ledger. Exact text:

```markdown
| `767a7cbc` | Freeze exception of 2026-12-24, so `7e17947b` is no longer the last source commit with code. `cli/routing.py`: the phase-session models move from `claude-opus-5[1m]` and `claude-sonnet-5[1m]` to `claude-opus-5-6[1m]` and `claude-sonnet-5-6[1m]`. `cli/runner.py`: the default fallback model reads the routed `SONNET` constant instead of its own copy of the ID. Four texts and the `sonnet-run.sh` help name the new IDs. | code: informational, the controller picks a tier and never a model ID; texts: port with the next re-seal | `buvis/agent-plugins#00019` (done; owns the `test_routing*.py` and `test_runner.py` cases), `buvis/ovcaq#00060` (owns the `test_loop.py` cases); the texts belong to the next PRD that re-seals the delivery pins | regression row `skills/run-autopilot/cli/test_runner.py::test_default_fallback_is_the_routed_sonnet_so_a_sonnet_launch_has_none`; new digests for the changed cases of `test_loop.py`, `test_routing_rework.py` and `test_runner.py`; new blobs for the changed assets | Open. Text corrections, `claude-opus-5` to `claude-opus-5-6` and `claude-sonnet-5` to `claude-sonnet-5-6`: `skills/plan-tasks/SKILL.md` (build-phase model note), `skills/use-sonnet/SKILL.md` (model override bullet), `skills/run-autopilot/references/model-ladder.md` (Reverting decay), `skills/run-autopilot/references/state-schema.md` (Precedence paragraph only; the `review_converged` sample row stays). They turn three guard cases red, which then need an allowed line each: `test_procedures_recovery.py` (state schema) and two in `test_procedures_run_autopilot_refs.py` (model ladder). |
```

## Success Criteria

- `rg -c "^\| .767a7cbc. \|" docs/dev/project-management/reviews/00012-post-pin-source-drift.md` prints 1.
- `rg -c "test_default_fallback_is_the_routed_sonnet_so_a_sonnet_launch_has_none" docs/dev/project-management/reviews/00012-post-pin-source-drift.md` prints 1.
- Full gate at the end: `python3 scripts/validate.py` passes.
