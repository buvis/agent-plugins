---
default_model: opus
model_tier_rationale: Concurrent Git publication, rollback and remote compare-and-swap need judgment.
lane: full
rework_cap: 3
plan_expansion: allow
eligibility: ls docs/dev/project-management/prds/done/00020-* docs/dev/project-management/prds/done/00116-* # link-ok: lifecycle output; 00116 owns custody.record and the deferred ledger drain the registry reads
---
# Autopilot triage-stub registry publication

Source: split from [PRD 00020](../done/00020-autopilot-controller-review-v1.md) on 2026-12-03, after its design review failed with open registry blockers (see [the 00020 design Review log](../../designs/00020-autopilot-controller-review-v1-design-pre-split.md), d3-1, d3-11, d3-13). Rules: [intake 00094](../../intake/processed/00094-triage-stub-numbers-on-default-branch/discovery.md).

## Overview

### Problem Statement
A stale worktree can reuse an intake or PRD number, and a hold stub committed only on the work branch stays invisible to other writers. The controller must publish each unowned severe finding once, on the default branch, under a unique number.

### Target Users
Autopilot operators running batches in linked Git worktrees, and AP 00094, which tests this contract end to end.

### Success Metrics
Each eligible unowned group gets one published hold stub. A failed publication leaves the ledger, both checkouts and the remote unchanged and retryable.

## Functional Decomposition

### Capability: Registry

#### Feature: Default-branch registry for triage stubs
- **Description**: Publish each unowned severe finding once under a unique number.
- **Inputs**: Deferred ledger, worktree, default tip and number reservations; AP 00020 custody records.
- **Outputs**: Published hold stub and commit identity, or a retryable deferral.
- **Behavior**: Port CLI-121 through CLI-125 with the registry, ownership, retry and publication rules in intake 00094. Allow at most three retries after the initial non-fast-forward rejection. Preserve the ledger on deferral. Expose the committed default tip for synchronization after the loop exits.
- For a remote registry, build each publication as one commit whose sole parent is the fetched default tip and whose diff adds only that hold stub. The push must succeed only when the remote default still points at the fetched tip. Keep the candidate outside the caller's ownership scan and checkout until the remote accepts it. A failed attempt must leave no provisional owner on the caller or default checkout. A clean local default ahead of, or divergent from, the fetched tip requires detached publication. Preserve local commits, refs, index and working files on refusal.
- Without a remote, defer before writing when the running loop occupies the default branch. Report the reason and retain the ledger. The same ledger can be retried after loop exit. For other local-only checkouts, advance the default only when its expected tip and checkout can be updated safely.
- Every Git call made while the state lock is held has a timeout and a bounded output size.

## Structural Decomposition

### Repository Structure

```text
plugins/autopilot/controller/autopilot_state/registry.py
plugins/autopilot/controller/autopilot_state/protocol.py
plugins/autopilot/contracts/controller/workflow-v1.json
plugins/autopilot/contracts/controller/fixtures-v1.json
tests/autopilot/test_controller_registry.py
plugins/autopilot/CHANGELOG.md
plugins/autopilot/contracts/controller-v1.json
plugins/autopilot/README.md
tools/autopilot/source-map.json
```

### Module: Registry
- **Maps to capability**: Registry
- **Responsibility**: Mint, publish or defer hold stubs for unowned severe findings.
- **Exports**: The CLI-121..125 replacement operation and its publication result.
New symbols: `plugins/autopilot/controller/autopilot_state/registry.py`, `tests/autopilot/test_controller_registry.py`

## Dependency Graph

### Foundation Layer (Phase 0)
AP 00020 completed (custody records and review acceptance). All workflow, process and git tests use temporary roots; never the implementation batch's state.

### Core Layer (Phase 1)
- **Registry**: Depends on Phase 0.

### Integration Layer (Phase 2)
- **Delivery evidence**: Depends on Registry.

## Implementation Phases

### Phase 0: Foundation
**Goal**: Freeze the source semantics.

**Tasks**:
- [ ] Characterize CLI-121..125 from the frozen source and intake 00094. (depends on: declared prerequisites) — Acceptance: registry_equivalence pins help, option meaning, skipped counts and the absent-ledger case.

**Exit Criteria**: Named task scenarios pass.

### Phase 1: Core
**Goal**: Mint and publish safely.

**Tasks**:
- [ ] Implement the registry using intake 00094 Must have and Constraints. (depends on: Phase 0) — Acceptance: exercise all intake acceptance cases for minting with temporary local repositories, including competing advances, stale ownership, historical reservations, folded keys, unreachable and absent remotes, and preservation of the running work branch and index. AP 00016 owns the post-loop handoff. Test an ahead and a divergent default with unrelated commits. Verify the complete old-to-new remote range contains only the candidate stub commit with the expected parent. Reject a push once, confirm no provisional owner remains, remove the rejection and retry from the same checkout and ledger. Check one remote stub. Exercise local-only default-branch deferral and successful retry after exit. A Git call that hangs under the lock times out and defers.

**Exit Criteria**: Named task scenarios pass.

### Phase 2: Integration
**Goal**: Prove installed behavior and record evidence.

**Tasks**:
- [ ] Export the registry operation and refresh delivery evidence for final package bytes (controller-v1.json, README digest, successor receipt, source-map rows CLI-121..125). (depends on: Phase 1) — Acceptance: tests/autopilot/test_helper_provenance_real.py and tests/autopilot/test_package.py pass against current bytes; no path exemption or test exclusion is introduced.

**Exit Criteria**: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q` and `python3 scripts/validate.py` pass.

## Test Strategy

### Critical Scenarios
- **Happy path**: one stub lands on the remote default as one commit on the fetched tip.
- **Edge case**: a stale checkout whose folded key has an owner only on the fetched tip mints nothing.
- **Error case**: a refused push leaves the ledger, both tips and both checkouts unchanged.

## Risks

- Publication route (user decision 2026-12-05): each stub commit (parent = the fetched master tip) is published with a plain `git push origin <commit>:refs/heads/master`, with a remote-tip check just before the push and an exact old-to-new range check just after. No `--force-with-lease` exception. Git rejects the push when master moved forward; the loop refetches and retries at most 3 times. The user accepts the rare race where master is force-reset backward between the check and the push; the post-push range check must detect and report it.
- A timing-based race can pass without contention. Trigger the competing push at a controlled Git boundary.
