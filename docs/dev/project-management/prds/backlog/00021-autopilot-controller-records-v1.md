---
default_model: opus
model_tier_rationale: Extraction equivalence, public contracts and concurrent workflow authority require judgment.
lane: full
rework_cap: 3
eligibility: ls docs/dev/project-management/prds/done/00020-* # link-ok: lifecycle output
---
# Autopilot controller record commits and extraction conformance

Source: [three-layer design](../../designs/00011-autopilot-standalone-design.md). Revised 2026-10-29. Planning only; no publication, live installation, source retirement or hold activation.

## Overview

### Problem Statement
Record-store commits must share workflow authority and survive crashes without duplicating commits or changing unrelated staged work.

### Target Users
Users running Autopilot independently or through headless OVCAQ, and maintainers verifying the layer boundary.

### Success Metrics
controller_installed_lifecycle → one controller records a complete fresh workflow. Named edge/error scenarios must also pass; real-host support requires separate probe evidence.

## Functional Decomposition

### Capability: Records

#### Feature: Recoverable record-store commit
- **Description**: Own scoped git effects at accepted workflow boundaries.
- **Inputs**: Accepted phase, configured record roots and the claude-autopilot `skills/run-autopilot/cli/store_tree.py` and verification behavior at pin e960ef1cc43e72bf92593b2f16c7a37c71ea7e48.
- **Outputs**: Committed identity or typed clean/ignored/error result and recoverable intent.
- **Behavior**: Implement records.commit inside the controller; agents/OVCAQ request it. Exclude state/locks/logs/caches, obey ignore rules without force-add, preserve unrelated staged/unstaged changes and anchor pathspecs. Clean/ignored is no-op. Failure blocks advancement without phase replay; reconcile commit-before-ack crash. Preserve code identity separately from record commit SHA.

#### Feature: Controller-run verification gate
- **Description**: Prove the actual gate command exit and output (moved from AP 00020 on 2026-12-05).
- **Inputs**: AP 00020's `verification.record` and bound gate command, CLI-074 `autopilot verify` at pin e960ef1.
- **Outputs**: Verification rows marked `controller-run` instead of AP 00020's `caller-reported`.
- **Behavior**: Port CLI-074 so the controller runs the bound gate command under a deadline and output cap at the current code identity, writes the log and artifact itself, and records the row. Review acceptance may then require a `controller-run` row.
#### Feature: Verification record
- **Ownership open (found 2026-12-05 when merging master into the AP 00020 branch)**: this feature (added 2026-11-28) and the AP 00020 core design (`designs/00020-autopilot-controller-review-v1-design.md` § verification.py) both define `verification.record` and both make `workflow.verification.v1` available, with different payloads (this one: `autopilot.py --verify` artifact plus `head_sha`, writes `last-verification.json`; AP 00020: `scripts/verification.run_verification` artifact, appends `workflow.verification` rows marked `caller-reported`). Settle one owner before either PRD is planned. If AP 00020 keeps the operation, this feature shrinks to the `last-verification.json` projection and the controller-run gate above.
- **Description**: Own the write of `docs/dev/project-management/autopilot/last-verification.json`, the reserved operation `verification.record` (capability `workflow.verification.v1`, listed under `reserved_operations` in `plugins/autopilot/contracts/controller/workflow-v1.json`). Added 2026-11-28 to close the port gap of source row CLI-074 (`autopilot verify`, `redesign`, owner PRD 00021): no helper may write live state (`_in_live_state` in `plugins/autopilot/scripts/autopilot.py` refuses it), so the controller records.
- **Inputs**: A mutation request with `operation: verification.record` and a payload naming the artifact path that `plugins/autopilot/scripts/autopilot.py --verify` wrote under `docs/dev/tmp/`, and the `head_sha` it verified.
- **Outputs**: `last-verification.json` holding the artifact's bytes, and a replay receipt.
- **Behavior**: Refuse with `rejected_evidence` when the artifact does not parse, is not `reusable`, names a `head_sha` other than the payload's, or when the project's HEAD differs from it. Write atomically through the existing recoverable-intent path; same request replays the original result. Move `workflow.verification.v1` from `unavailable_capabilities` to `capabilities`. The record carries code identity only; it never changes the record-commit SHA of `records.commit`. (guess: the payload keys are `artifact` and `head_sha`.)

### Capability: Conformance

#### Feature: One extraction artifact
- **Description**: Provide the installed artifact required by OVCAQ cutover.
- **Inputs**: AP 00018–00020, record fixtures and current OVCAQ regression inventory.
- **Outputs**: Relocatable controller with complete core/jobs/reviews/records contracts.
- **Behavior**: Carry source store/workflow tests as mapped behavioral cases, including cf8be72 and any 00062 reversion changes available at integration. Generate provenance and exact source disposition in AP 00012's independent inventory/map, including retained/replaced/obsolete regression-case evidence; current-source mismatch requires reconciliation before consumers remove old code. Normal target conformance consumes committed fixtures without source checkout or home-directory dependencies. No hidden OVCAQ import or plugin supervisor.

Controller artifact for OVCAQ: commit `plugins/autopilot/contracts/controller-conformance-v1.json` as a regular file (no symlink in its path, under 16 MiB). It is a JSON object with exactly these keys: evidence (list of str containing the exact strings "core", "jobs", "reviews", "records"), package_version (str, the plugin manifest version), controller_digest (str, the sha256 of AP 00018's `plugins/autopilot/contracts/controller-v1.json`), source_pin (str, the OVCAQ commit the extraction was verified against). Document the `sha256sum plugins/autopilot/contracts/controller-conformance-v1.json` output in `plugins/autopilot/README.md`; OVCAQ pins path and digest as `[workflow] controller_artifact` and `controller_artifact_sha256`. (link-ok: external configuration keys in buvis/ovcaq docs/operations.md.)

## Structural Decomposition

### Repository Structure

```text
plugins/autopilot/controller/autopilot_state/records.py
plugins/autopilot/controller/autopilot_state/verification.py
tests/autopilot/test_controller_verification.py
plugins/autopilot/controller/autopilot_state/protocol.py
tests/autopilot/test_controller_records.py
tests/autopilot/test_controller_record_recovery.py
plugins/autopilot/contracts/controller/workflow-v1.json
plugins/autopilot/contracts/controller/fixtures-v1.json
plugins/autopilot/contracts/controller/provenance.json
plugins/autopilot/contracts/controller-conformance-v1.json
plugins/autopilot/contracts/controller-v1.json
tools/autopilot/export-controller-contract.py
tools/autopilot/update_helper_map.py
tests/autopilot/test_package.py
tests/autopilot/test_helper_provenance_real.py
tools/autopilot/controller-conformance.py
tools/autopilot/source-inventory.json
tools/autopilot/source-map.json
tests/autopilot/test_controller_installed.py
plugins/autopilot/README.md
plugins/autopilot/CHANGELOG.md
```

### Module: Records
- **Maps to capability**: Records
- **Responsibility**: Own scoped git effects at accepted workflow boundaries.
- **Exports**: Committed identity or typed clean/ignored/error result and recoverable intent.
New symbols: `plugins/autopilot/controller/autopilot_state/records.py`, `tests/autopilot/test_controller_records.py`, `tests/autopilot/test_controller_record_recovery.py`, `plugins/autopilot/controller/autopilot_state/verification.py`, `tests/autopilot/test_controller_verification.py`, `verification_record_writes_reusable_artifact`, `verification_record_rejects_stale_head`, `verification_record_rejects_non_reusable_artifact`, `verification_record_replay_returns_original`

### Module: Conformance
- **Maps to capability**: Conformance
- **Responsibility**: Provide the installed artifact required by OVCAQ cutover.
- **Exports**: Relocatable controller with complete core/jobs/reviews/records contracts.
New symbols: `plugins/autopilot/contracts/controller-conformance-v1.json`, `tools/autopilot/controller-conformance.py`, `tests/autopilot/test_controller_installed.py`

## Dependency Graph

### Foundation Layer (Phase 0)
AP 00020 completed. OVCAQ 00058 later verifies extraction against its then-current services, including 00062; this PRD need not wait for the OVCAQ consumer. Package containment is required by AGENTS.md:39. All workflow, process and git tests use temporary roots; never the implementation batch's state. These interfaces are chosen design requirements, not claims that they already exist.
- **Characterization/contracts**: Depends on the prerequisites above.

### Core Layer (Phase 1)
- **Records**: Depends on Phase 0 and the explicit task order below.
- **Conformance**: Depends on Phase 0 and the explicit task order below.

### Integration Layer (Phase 2)
- **Installed evidence and documentation**: Depends on Records and Conformance.

## Implementation Phases

### Phase 0: Foundation
**Goal**: Characterize premises and freeze inputs.

**Tasks**:
- [ ] Map record commit/reuse behavior and define exact result/recovery payloads. (depends on: declared prerequisites) — Acceptance: record_source_equivalence rechecks pinned source and enumerates clean/ignored/failure outcomes.

**Exit Criteria**: Named task scenarios pass. Recheck observed-state premises; preserve already-satisfied behavior, skip and report conflicting edits.

### Phase 1: Core
**Goal**: Implement the declared ownership boundary.

**Tasks**:
- [ ] Implement scoped record commits with intent recovery and replay receipts. (depends on: Phase 0) — Acceptance: unrelated_index_preserved, ignored_store_noop and commit_before_ack_recovery use real temporary git repositories.
- [ ] Implement `verification.record` in `plugins/autopilot/controller/autopilot_state/verification.py` and advertise `workflow.verification.v1`. (depends on: Phase 1 task 1) — Premise: `workflow.verification.v1` is still under `unavailable_capabilities` in `plugins/autopilot/contracts/controller/workflow-v1.json`; re-check at execution and skip and report if another PRD already owns it. Acceptance: `verification_record_writes_reusable_artifact`, `verification_record_rejects_stale_head`, `verification_record_rejects_non_reusable_artifact` and `verification_record_replay_returns_original` in `tests/autopilot/test_controller_verification.py` use real temporary git repositories.
- [ ] Wire accepted-boundary bookkeeping and code-identity preservation. (depends on: Phase 1 task 1) — Acceptance: record_failure_blocks_advance and record_only_verification_reuse prevent phase replay or stale verification.

**Exit Criteria**: Named task scenarios pass. Recheck observed-state premises; preserve already-satisfied behavior, skip and report conflicting edits.

### Phase 2: Integration
**Goal**: Prove installed behavior and record evidence.

**Tasks**:
- [ ] Refresh the controller contract export, README digest, successor receipt and source map against final bytes, preserving historical receipts. Produce the installed conformance artifact using the refreshed contract digest. (depends on: Phase 1) — Acceptance: controller_installed_lifecycle and controller_no_upper_imports pass with OVCAQ/Tower unavailable; source-disposition rows contain evidence. controller_artifact_pinnable asserts `plugins/autopilot/contracts/controller-conformance-v1.json` is a regular file under 16 MiB with no symlink in its path, parses as a JSON object with exactly the keys evidence, package_version, controller_digest, source_pin, that evidence contains "core", "jobs", "reviews", "records", that controller_digest equals the sha256 of `plugins/autopilot/contracts/controller-v1.json`, and that the README digest equals the sha256 of its raw bytes.

**Exit Criteria**: Named integration scenarios, `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q` and `python3 scripts/validate.py` pass. Record missing real-host capabilities as unavailable.

## Test Strategy

### Critical Scenarios
- **Happy path**: controller_installed_lifecycle → one controller records a complete fresh workflow.
- **Edge case**: ignored_store_noop → ignored records remain ignored.
- **Error case**: commit_before_ack_recovery → retry returns the original commit without duplicates.

## Risks

- Git operations and state transactions are not one atomic write; recovery is required.
- No publishing or source deletion follows merely from a local conformance bundle.
