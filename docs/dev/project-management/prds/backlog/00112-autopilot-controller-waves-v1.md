---
default_model: opus
model_tier_rationale: Wave acceptance binds concurrent member reviews to one landing decision.
lane: full
rework_cap: 3
plan_expansion: allow
eligibility: ls docs/dev/project-management/prds/done/00020-* # link-ok: lifecycle output
---
# Autopilot controller semantic wave guards

Source: split from [PRD 00020](../done/00020-autopilot-controller-review-v1.md) on 2026-12-03, after its design review failed with open wave blockers (see [the 00020 design Review log](../../designs/00020-autopilot-controller-review-v1-design-pre-split.md), d3-12). Worktree and process mechanics stay with OVCAQ (`ovcaq wave ...` rows in `tools/autopilot/source-map.json`).

## Overview

### Problem Statement
A wave lands several PRDs at once. The controller must refuse assembly or landing unless every member has a final, accepted review bound to the exact code that lands.

### Target Users
Users running Autopilot waves through OVCAQ, and maintainers verifying the layer boundary.

### Success Metrics
wave_land_requires_accepted_review: landing is refused unless every member has a closed, accepted review for the assembled tree.

## Functional Decomposition

### Capability: Waves

#### Feature: Semantic wave guards
- **Description**: Authorize wave plans, member results, assembly and landing without running supervisors.
- **Inputs**: Proposed wave membership, member outcomes, AP 00020 review and verification acceptance records, tree identities.
- **Outputs**: Semantic wave permissions, with versioned negative fixtures.
- **Behavior**: Define workflow.waves.v1 semantic operations for plans, member results, assembly and landing authorization; no worktree or process mechanics. A provisional or superseded member review never authorizes landing. Extend protocol schemas and fixtures, and advertise the waves capability only when its rejecting paths pass.

## Structural Decomposition

### Repository Structure

```text
plugins/autopilot/controller/autopilot_state/waves.py
plugins/autopilot/controller/autopilot_state/protocol.py
plugins/autopilot/contracts/controller/workflow-v1.json
plugins/autopilot/contracts/controller/fixtures-v1.json
tests/autopilot/test_controller_waves.py
plugins/autopilot/CHANGELOG.md
plugins/autopilot/contracts/controller-v1.json
plugins/autopilot/README.md
```

### Module: Waves
- **Maps to capability**: Waves
- **Responsibility**: Guard wave assembly and landing with accepted review evidence.
- **Exports**: wave.plan, wave.record_member, wave.authorize_assembly, wave.authorize_land.
New symbols: `plugins/autopilot/controller/autopilot_state/waves.py`, `tests/autopilot/test_controller_waves.py`

## Dependency Graph

### Foundation Layer (Phase 0)
AP 00020 completed (review and verification acceptance). All workflow, process and git tests use temporary roots; never the implementation batch's state.

### Core Layer (Phase 1)
- **Waves**: Depends on Phase 0.

### Integration Layer (Phase 2)
- **Delivery evidence**: Depends on Waves.

## Implementation Phases

### Phase 0: Foundation
**Goal**: Freeze wave semantics.

**Tasks**:
- [ ] Characterize wave plan, member, assembly and landing outcomes from the frozen source. (depends on: declared prerequisites) — Acceptance: wave_equivalence preserves source outcomes.

**Exit Criteria**: Named task scenarios pass.

### Phase 1: Core
**Goal**: Guard landing.

**Tasks**:
- [ ] Implement semantic wave guards without process or worktree actions. (depends on: Phase 0) — Acceptance: wave_land_requires_accepted_review, wave_provisional_member_rejected and wave_stale_tree_rejected reject incomplete evidence.

**Exit Criteria**: Named task scenarios pass.

### Phase 2: Integration
**Goal**: Prove installed behavior and record evidence.

**Tasks**:
- [ ] Export the waves capability and refresh delivery evidence for final package bytes (controller-v1.json, README digest, successor receipt). (depends on: Phase 1) — Acceptance: tests/autopilot/test_helper_provenance_real.py and tests/autopilot/test_package.py pass against current bytes; no path exemption or test exclusion is introduced.

**Exit Criteria**: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q` and `python3 scripts/validate.py` pass.

## Test Strategy

### Critical Scenarios
- **Happy path**: all members accepted on the assembled tree, landing authorized.
- **Edge case**: a member re-reviewed after assembly invalidates the earlier authorization.
- **Error case**: a provisional member review cannot authorize landing.

## Risks

- Controller authorization cannot stop a forbidden push; host pre-action guards remain mandatory.
