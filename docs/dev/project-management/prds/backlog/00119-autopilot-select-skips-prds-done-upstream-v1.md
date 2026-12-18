---
design: skip
default_model: sonnet
model_tier_rationale: transcription - every git command, record field and test name is given; the per-task classifier can still raise the enter-reducer task.
---
# Autopilot selection skips PRDs already done upstream

Source: session of 2026-12-06 in worktree `feature-00097-autopilot-concurrent-bootstrap-recovery-required`. No discovery doc; the user asked for this PRD directly after the incident below.

## Overview

### Problem Statement
Autopilot picks a PRD from the local `prds/wip/` and `prds/backlog/` folders only. It never asks whether the default branch on the remote already finished that PRD. On 2026-12-06 a worktree branched from a local `master` that was 8 commits behind `origin/master`. `autopilot enter --prd 00097-autopilot-concurrent-bootstrap-recovery-required-v1.md` moved the PRD from `backlog/` to `wip/` and opened a full build. But PR #26 had already fixed and merged PRD 00097, and `origin/master` held it in `prds/done/`. Only a catchup query of GitHub, which happened to list the merged branch, stopped a duplicate design, build and four-lens review. Issue #22 reports a related collision between two sessions.

### Target Users
Operators who start Autopilot in a worktree or a checkout that may lag the remote, and the unattended loop, which has no human to notice.

### Success Metrics
- `test_select_eligible_skips_a_prd_done_on_origin` and `test_enter_rejects_a_prd_done_on_origin` in `tests/autopilot/test_controller_lifecycle.py` pass.
- `test_select_eligible_selects_normally_without_an_origin` passes, and every existing test in `tests/autopilot/test_controller_lifecycle.py`, `tests/autopilot/test_controller_scope.py` and `tests/autopilot/test_controller_integration.py` passes without edits.

## Functional Decomposition

### Capability: Upstream completion check
Tell selection which local PRD candidates the remote default branch already holds in `prds/done/`.

#### Feature: Read the done list on origin
- **Description**: Return the basenames in `docs/dev/project-management/prds/done/` on the remote-tracking default branch.
- **Inputs**: `project_root` (a git work tree) and `fetch` (bool).
- **Outputs**: A tuple of `names` and a label. `names` is a `frozenset[str]` of basenames. The label is the ref, for example `origin/master`, followed by ` (fetch failed: <reason>)` when the fetch failed.
- **Behavior**:
  1. Run `git -C <project_root> symbolic-ref --short refs/remotes/origin/HEAD` (timeout 30 s). On a nonzero exit, an empty output, `OSError` or `subprocess.SubprocessError`, return `(frozenset(), "")`. No origin means no check, so a repo without a remote selects as before.
  2. The output (for example `origin/master`) is the ref. The branch is the text after the first `/`.
  3. When `fetch` is true, run `git -C <project_root> fetch --quiet origin <branch>` (timeout 30 s). A failure does not stop the check: it continues on the existing ref and adds ` (fetch failed: <first stderr line, or the exception text>)` to the label.
  4. Run `git -C <project_root> ls-tree --name-only <ref> docs/dev/project-management/prds/done/` (timeout 30 s). On any failure return `(frozenset(), "")`. Otherwise return the basename (`PurePosixPath(line).name`) of each non-empty output line.
- Matching is by exact basename. A `-v2` PRD that reworks a done `-v1` under the same number is still selectable.

#### Feature: Skip done-upstream candidates at pick time
- **Description**: `lifecycle.select_eligible` drops every wip or backlog candidate that is done upstream, and records it as a skip.
- **Inputs**: `project_root`.
- **Outputs**: The existing result dict, unchanged in shape: `{"prd", "source", "skipped", "scope"}`.
- **Behavior**: After the scope filter and before the selection loop, call the done-list reader with `fetch=True`. Remove each candidate whose name is in `names` from both the wip list and the backlog list. Append one record per removed candidate, wip first, then backlog, each in sequence order: `{"prd": <name>, "command": "upstream", "exit_code": -1, "note": "done upstream on <label>", "at": files._utc_now()}`. These records come before any eligibility skip records. `exit_code` -1 keeps its documented meaning, "the check did not answer yes or no", and `note` names the reason.

#### Feature: Refuse to enter a done-upstream PRD
- **Description**: The `prd.enter` reducer rejects a candidate that is done upstream, so a PRD named explicitly cannot bypass the pick-time check.
- **Inputs**: The `prds` payload of `prd.enter`.
- **Outputs**: The existing `rejected_evidence` protocol error when every candidate is done upstream. Otherwise the existing response.
- **Behavior**: In `lifecycle.enter`, after the `completed` filter builds `candidates`, call the done-list reader with `fetch=False` and drop every candidate in `names`. The reducer runs under the state lock, so it never fetches: it reads only the remote-tracking ref that pick time, catchup or the operator last fetched. An empty candidate list then raises `_rejected(revision)` through the existing `if not candidates` branch.

## Structural Decomposition

### Repository Structure

```text
plugins/autopilot/controller/autopilot_state/lifecycle.py   # all three features
plugins/autopilot/CHANGELOG.md                              # Fixed entry
tests/autopilot/test_controller_lifecycle.py                # new tests
docs/dev/project-management/autopilot/reports/00018-v2-controller-delivery-receipts.json   # re-sealed pin
docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json         # re-sealed pin
docs/dev/project-management/autopilot/reports/00015-procedure-delivery-receipts.json       # re-sealed pin (pins the changelog)
tools/autopilot/source-map.json                             # regenerated helper map
```

### Module: Controller lifecycle
- **Maps to capability**: Upstream completion check
- **Location**: `plugins/autopilot/controller/autopilot_state/lifecycle.py`
- **Responsibility**: Selection and entry exclude PRDs the remote default branch already finished.
- **Exports**:
  - `done_upstream(project_root, *, fetch)` - the done-list reader.
  - `select_eligible(project_root)` - unchanged signature, now skips done-upstream candidates.
  - `enter(store, request, current)` - unchanged signature, now drops done-upstream candidates.
New symbols: `done_upstream`

### Module: Lifecycle tests
- **Maps to capability**: Upstream completion check
- **Location**: `tests/autopilot/test_controller_lifecycle.py`
- **Responsibility**: Pin the skip, the rejection and the no-origin fallback against a real local bare remote.
- **Exports**:
  - `test_select_eligible_skips_a_prd_done_on_origin`
  - `test_select_eligible_selects_normally_without_an_origin`
  - `test_select_eligible_checks_the_existing_ref_when_fetch_fails`
  - `test_enter_rejects_a_prd_done_on_origin`
New symbols: `test_select_eligible_skips_a_prd_done_on_origin`, `test_select_eligible_selects_normally_without_an_origin`, `test_select_eligible_checks_the_existing_ref_when_fetch_fails`, `test_enter_rejects_a_prd_done_on_origin`

### Module: Delivery pins
- **Maps to capability**: Upstream completion check
- **Location**: the two delivery receipts and `tools/autopilot/source-map.json` in the tree above
- **Responsibility**: Bind the receipts to the new controller bytes. The 00018 receipt names `lifecycle.py`, so a change to that file needs a re-seal.
- **Exports**: Updated JSON files only.

## Dependency Graph

### Foundation Layer (Phase 0)
No dependencies - built first.

- **Controller lifecycle (`done_upstream`)**: the done-list reader.

### Core Layer (Phase 1)
- **Controller lifecycle (`select_eligible`, `enter`)**: Depends on [`done_upstream`].
- **Lifecycle tests**: Depends on [Controller lifecycle].

### Integration Layer (Phase 2)
- **Delivery pins**: Depends on [Controller lifecycle]. The re-seal closes the PRD.

## Implementation Phases

### Phase 0: Reader
**Goal**: A tested reader for the done list on origin.

**Tasks**:
- [ ] Add `done_upstream` to `plugins/autopilot/controller/autopilot_state/lifecycle.py`, with the four steps of "Read the done list on origin", and add `test_select_eligible_selects_normally_without_an_origin` to `tests/autopilot/test_controller_lifecycle.py` (no deps) - Acceptance: `python -m pytest tests/autopilot/test_controller_lifecycle.py -k without_an_origin -q` passes; the test also asserts `done_upstream(root, fetch=True) == (frozenset(), "")` in a repo without origin.

**Exit Criteria**: `done_upstream` returns `(frozenset(), "")` in a repo without an origin. The Phase 1 tests cover a real remote-tracking ref.

### Phase 1: Wiring
**Goal**: Selection and entry exclude done-upstream PRDs.

**Tasks**:
- [ ] Call `done_upstream(project_root, fetch=True)` in `select_eligible` and append the skip records exactly as "Skip done-upstream candidates at pick time" gives them. Add `test_select_eligible_skips_a_prd_done_on_origin` and `test_select_eligible_checks_the_existing_ref_when_fetch_fails` (depends on: Phase 0) - Acceptance: `python -m pytest tests/autopilot/test_controller_lifecycle.py -k "done_on_origin or fetch_fails" -q` passes. The done-on-origin test puts `00001-a.md` in local `backlog/` and on origin's `prds/done/`, and `00002-b.md` only in local `backlog/`. It asserts `00002-b.md` is picked and `skipped[0]` has `prd == "00001-a.md"`, `command == "upstream"`, `exit_code == -1` and `note == "done upstream on origin/master"`. The fetch-fails test builds a clone of a local bare repo, commits the PRD to the bare repo's `prds/done/`, fetches once, then points `remote.origin.url` at a missing path, and asserts that the skip note contains `fetch failed`.
- [ ] Call `done_upstream(Path(current["repo_root"]), fetch=False)` in `enter` and drop the matches from `candidates`. Add `test_enter_rejects_a_prd_done_on_origin` (depends on: the task above) - Acceptance: `python -m pytest tests/autopilot/test_controller_lifecycle.py -k enter_rejects_a_prd_done_on_origin -q` passes. The test asserts a `ProtocolError` with code `rejected_evidence`, and asserts that the PRD is still in `backlog/` (`bucket_of` returns `["backlog"]`).
- [ ] Add under `### Fixed` in `plugins/autopilot/CHANGELOG.md`: `- **autopilot**: selection and entry skip a PRD that origin's default branch already holds in prds/done/` (depends on: the tasks above) - Acceptance: `rg -c "already holds in prds/done/" plugins/autopilot/CHANGELOG.md` prints `1`.

**Exit Criteria**: The four new tests pass. The orchestrator runs the full suite once at the end, and the existing tests in `tests/autopilot/test_controller_lifecycle.py`, `tests/autopilot/test_controller_scope.py` and `tests/autopilot/test_controller_integration.py` pass unchanged. Their temp repos have no origin, so the check returns an empty set for them.

### Phase 2: Integration
**Goal**: Keep provenance green.

**Tasks**:
- [ ] Re-seal the delivery pins: commit the code, re-run each `tasks[].command` in the 00018 receipt and write its counts, exit code and duration, set its `package_revision` to the code commit, update the 00014 receipt's `supersedes.artifact_sha256` and `package_revision`, re-mint the 00015 receipt (`docs/dev/project-management/autopilot/reports/00015-procedure-delivery-receipts.json`: it pins `plugins/autopilot/CHANGELOG.md`, which this PRD changes) by re-running each `tasks[].command` and setting `package_revision` to the code commit, then run `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json` (depends on: Phase 1) - Acceptance: `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json --check` exits 0; `python -m pytest tests/autopilot/test_helper_provenance_real.py tests/autopilot/test_package.py -q` passes after the commit (`test_package.py` reads `git archive HEAD`, so it sees only committed bytes).

**Exit Criteria**: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q` and `python3 scripts/validate.py` pass.

## Test Strategy

### Critical Scenarios
- **Happy path**: a backlog PRD sits in origin's `prds/done/` → Expected: it is skipped with `note` "done upstream on origin/master", and the next PRD is picked.
- **Edge case**: no `origin` remote, or no `refs/remotes/origin/HEAD` → Expected: selection is exactly as before, with no skip records.
- **Edge case**: origin holds `00005-x-v1.md` in `done/`, and local `backlog/` holds `00005-x-v2.md` → Expected: `00005-x-v2.md` is selectable (exact basename match).
- **Error case**: the fetch fails (offline, or the URL is gone) → Expected: the check runs on the existing ref, and any skip note says `fetch failed`.
- **Error case**: `prd.enter` names only a done-upstream PRD → Expected: `rejected_evidence`, and no move from `backlog/`.

## Risks

- **A fetch adds latency, or hangs, at pick time**: the fetch has a 30 s timeout, and a failure falls back to the existing ref. Pick time already runs eligibility commands under the same 30 s timeout.
- **A stale remote-tracking ref lets an explicit `prd.enter` through**: the reducer never fetches, because it runs under the state lock. The pick-time fetch and catchup keep the ref fresh. The residual gap is an explicit entry in a checkout that nothing has fetched. This PRD accepts that gap.
- **A clone whose `origin` is not the canonical remote**: the check then compares against that remote. That is still the remote the operator pushes to, so the result is the one that matters to that checkout.
