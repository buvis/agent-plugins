---
default_model: opus
model_tier_rationale: Concurrent Git publication and recovery require controlled interleavings.
eligibility: test -f docs/dev/project-management/prds/done/00111-autopilot-triage-registry-publication-v1.md && test -f docs/dev/project-management/prds/done/00016-autopilot-controller-integration-v1.md && command -v "${OVCAQ_TRIAGE_EXECUTABLE:-ovcaq}" >/dev/null
---
# Verify default-branch publication of triage stubs

Source: [Discovery 00094](../../intake/processed/00094-triage-stub-numbers-on-default-branch/discovery.md).

## Overview

### Problem Statement
A stale worktree can reuse an intake or PRD number. A hold stub committed only on the work branch stays invisible to other writers. PRD 00111 owns publication (split from 00020 on 2026-12-03) and PRD 00016 owns the post-loop handoff. OVCAQ 00060 owns its managed consumer. This PRD tests their combined contract through the shipped interfaces.

### Target Users
Autopilot operators running batches in linked Git worktrees.

### Success Metrics
Each eligible unowned group gets one published hold stub. The work branch imports its original commit after loop exit. Failed publication preserves the ledger for retry.

## Functional Decomposition

### Capability: Publish a hold stub

#### Feature: Allocate numbers and recognize owners
- **Description**: Allocate above every reservation while respecting current ownership.
- **Inputs**: Selected batch ledger, selected PRD tree, caller worktree, fetched default tip and available refs.
- **Outputs**: Per-call minted basenames and skipped row count, plus unique batch-wide minted basenames.
- **Behavior**: Preserve CLI-121 through CLI-125 including help, --state, --batch and --prds. Use the frozen writer's qualification, folding, key and hold formatting rules. Count skipped rows as input rows minus newly minted stubs. An absent ledger succeeds with zero counts. Check owners in all four PRD buckets at both the caller and current default tip, including ledger_key and folded ledger_keys. Scan working paths, all available refs and their history for five-digit numbers in PRD buckets, intake directories and legacy discovery. Deleted entries and unrelated refs reserve numbers only.

#### Feature: Publish or defer
- **Description**: Publish each hold stub on the default branch with a normal fast-forward push.
- **Inputs**: Selected group, default branch, checkout state and Git outcome.
- **Outputs**: Published commit and pending synchronization, or visible deferral with the ledger retained.
- **Behavior**: Resolve origin/HEAD and fetch before allocation. Use a safe default checkout with clean management paths, otherwise a detached worktree from the fetched default tip. Preserve unrelated index and worktree changes. Retry only a non-fast-forward rejection, at most three times after the first attempt. Fetch and recheck numbers and owners each time. Hook rejection, branch protection or an unreachable remote defers publication immediately. Without a remote prefer local master, then main. Use a safe default checkout or detached commit followed by a safe fast-forward of the local default ref. Defer if that advance fails. Require one candidate commit directly on the fetched default tip, adding just the stub. Keep unpublished candidates outside live owner scans. Use detached publication for an ahead or divergent default. A refused push leaves both checkouts free of provisional owners. Without a remote, a loop on the default branch defers before writing and retries after exit.

### Capability: Synchronize the completed batch

#### Feature: Import the original commit after exit
- **Description**: Exercise the post-loop handoff owned by 00016 at the boundary documented in phase-done.md.
- **Inputs**: Pending publication, current default tip, loop exit and caller branch.
- **Outputs**: Original publication commit reachable from the caller or a reported blocked merge.
- **Behavior**: Minting leaves the running work branch tip unchanged. After exit the installed OVCAQ run supervisor (OV 00060) consumes the durable AP 00016 handoff and merges the current default tip. A blocked merge preserves the published stub and local work.

## Structural Decomposition

### Repository Structure

```text
tests/autopilot/test_triage_registry.py
```

### Module: Registry conformance
- **Maps to capability**: Publish a hold stub and synchronize the completed batch.
- **Responsibility**: Exercise both public interfaces with temporary Git repositories, linked checkouts and a second writer.
- **Exports**: Regression scenarios for allocation, publication, recovery and synchronization.
New symbols: `tests/autopilot/test_triage_registry.py`

## Dependency Graph

### Foundation Layer (Phase 0)
- Registry conformance fixtures depend on the public interfaces delivered by 00111 and 00016. Reuse the existing controller CLI test harness.

### Core Layer (Phase 1)
- Publication scenarios depend on Phase 0 fixtures.

### Integration Layer (Phase 2)
- Post-loop scenarios depend on Phase 1 publication and its commit identity. Use the installed ovcaq executable on PATH, or the path in OVCAQ_TRIAGE_EXECUTABLE when supplied. Invoke the same executable at selection and managed acceptance using an argument array for the run. A missing executable keeps the PRD in backlog. An installed executable that cannot perform the handoff fails the managed test. Standalone plugin verification remains independent.

## Implementation Phases

### Phase 0: Foundation
**Goal**: Distinguish number reservations from current owners.

**Tasks**:
- [ ] Exercise stale checkout, intake, deleted discovery, fetched default and unmerged PRD reservations. Vary which holds the highest number. (depends on: prerequisites) Acceptance: registry_reservations checks the exact next number and proves an abandoned owner cannot suppress a new stub.
- [ ] Exercise the options, absent ledger, open HIGH/CRITICAL and cap stalls, excluded rows, folded keys and owners in each current bucket. (depends on: prerequisites) Acceptance: registry_owners checks hold content, exact basenames, skipped counts and deduplicated batch totals on repeat calls.

**Exit Criteria**: Run `python3 -m pytest tests/autopilot/test_triage_registry.py -k 'registry_reservations or registry_owners'`.

### Phase 1: Core
**Goal**: Verify what lands under contention and after failure.

**Tasks**:
- [ ] Publish with clean, dirty and absent default checkouts in remote and local-only repositories. (depends on: Phase 0) Acceptance: registry_publish checks changed paths in each commit, staged and unstaged bytes, default selection and deferral when a local fast-forward is unsafe. Include ahead and divergent local default tips. Inspect the entire old-to-new remote range for exactly one commit parented by the fetched tip, containing only the stub. Assert local-only minting on the active default defers without changing its tip and succeeds after loop exit.
- [ ] Advance the remote between allocation and push. Claim the candidate number, then separately claim the same key. Sustain contention until retries run out. (depends on: Phase 0) Acceptance: registry_race checks renumbering, a single canonical owner, and four total attempts on sustained contention.
- [ ] Reject a push through a hook or remote policy and separately make the remote unreachable. Restore access and retry. Interrupt bookkeeping after successful publication and rerun from a stale checkout. (depends on: Phase 0) Acceptance: registry_recovery checks immediate deferral with a reason, an intact ledger and one published stub after recovery. After a rejected push, verify neither checkout contains a provisional owner and both tips are unchanged. Lift the rejection and retry from the same checkout with the original ledger. Inspect the remote for exactly one published owner.

**Exit Criteria**: Run `python3 -m pytest tests/autopilot/test_triage_registry.py -k 'registry_publish or registry_race or registry_recovery'`.

### Phase 2: Integration
**Goal**: Verify post-loop synchronization.

**Tasks**:
- [ ] Launch the installed OVCAQ run command with temporary linked repositories and controlled phase processes. Publish, advance the default tip, then keep the last phase alive after drain. Release it and inspect the target branch. Repeat with a merge conflict and unrelated staged and unstaged changes. (depends on: Phase 1 and OV 00060) Acceptance: registry_handoff observes the original caller tip while the phase is alive, then both the published commit and later default tip in its ancestry. On conflict it checks the reported pending result, original caller tip, index entries and working bytes. The fixture may arrange Git history and inspect outcomes. Only the production supervisor may initiate the import.

**Exit Criteria**: Run `python3 -m pytest tests/autopilot/test_triage_registry.py` and `python3 scripts/validate.py`. Require registry_handoff to execute with the supplied installed supervisor and pass both outcomes. A skipped or unavailable managed case leaves this PRD open.

## Test Strategy

### Critical Scenarios
- **Happy path**: Inspect the bare remote after minting, then verify ancestry on the caller after exit.
- **Edge case**: Rerun twice from a stale checkout whose folded key has an owner only on the fetched tip. Both calls must report zero minted and the same skipped count.
- **Error case**: Count push attempts during policy refusal and during a race. Inspect ledger bytes and both branch tips.

## Risks

- A timing-based race can pass without contention. Trigger the competing push at a controlled Git boundary and assert the rejection.
- A cherry-pick can reproduce file contents. Check ancestry using the original commit ID.
