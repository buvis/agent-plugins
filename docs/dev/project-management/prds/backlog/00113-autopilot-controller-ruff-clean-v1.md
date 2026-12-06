---
catchup: skip
design: skip
default_model: sonnet
model_tier_rationale: each edit is given as exact text or a named ruff rule with its fix; ruff and the named controller tests fail loudly on a wrong edit. Premise-skip - task 1 re-measures the findings before any edit.
eligibility: ls docs/dev/project-management/prds/done/00097-* # link-ok: lifecycle output
---
# Autopilot controller ruff clean-up

Source: follow-up of PRD 00097 (branch `bugfix/bootstrap-recovery-race`, 2026-11-29). The user asked for this PRD; requirements settled in that session, no discovery doc.

## Overview

### Problem Statement
`uvx ruff check plugins/autopilot/controller` (ruff 0.17.6, master `85c95ed`, measured 2026-11-29) reports 16 findings. With the PRD 00097 branch it reports more, because that branch edits `actors.py`, `paths.py` and `store.py`. Nobody runs ruff on this directory, and CI has no ruff step (`rg ruff .github/workflows` finds nothing), so the findings grow unseen.

Most of them are false. `ruff.toml` sets `target-version = "py310"` for the whole repo, because CI and the specflow helpers run on Python 3.10. The controller needs Python 3.12 (`plugins/autopilot/README.md`: "The controller needs Python 3.12 or newer") and uses the 3.12 `type` alias statement. Ruff reports each such alias as `invalid-syntax` (9 findings in `files.py`, `frontmatter.py`, `lifecycle.py`, `store.py`).

The real findings on master:
- I001 import order in `plugins/autopilot/controller/autopilot_state/protocol.py` and `plugins/autopilot/controller/autopilot_state/store.py`.
- PLW1510 `subprocess.run` without `check` in `plugins/autopilot/controller/autopilot_state/lifecycle.py` (the eligibility runner and `_head_commit`). Both read `returncode` themselves, so `check=False` is the existing behavior.
- SIM102 nested `if` in `PrivateLayout` directory verification in `plugins/autopilot/controller/autopilot_state/actors.py`.
- PYI034 `PrivateLayout.__enter__` annotated `-> PrivateLayout` instead of `Self`.
- With the controller at py312, UP036 in `plugins/autopilot/controller/main.py` flags the `sys.version_info < (3, 12)` gate. That gate is deliberate: `main.py` is the syntax-neutral entry point that rejects an old Python with `incompatible_contract` before it imports 3.12 code. It must stay.

### Target Users
Maintainers who edit the controller and want ruff output that names only real problems.

### Success Metrics
- `uvx ruff check plugins/autopilot/controller` exits 0.
- `uvx ruff check --target-version py310 plugins/specflow` reports the same findings as before the change (the repo-wide 3.10 target is unchanged for the other plugins).
- `test_main_rejects_old_python_before_runtime_imports` in `tests/autopilot/test_controller_ruff_scope.py` passes.

## Functional Decomposition

### Capability: Ruff scope

#### Feature: Controller target version
- **Description**: Lint the controller as Python 3.12 code.
- **Inputs**: `ruff.toml`.
- **Outputs**: `ruff.toml` with two additions.
- **Behavior**: Keep `target-version = "py310"`. Add `per-file-target-version = { "plugins/autopilot/controller/**" = "py312" }` and a `[lint.per-file-ignores]` table with `"plugins/autopilot/controller/main.py" = ["UP036"]`, each with a one-line comment giving the reason (the 3.12 floor; the deliberate version gate). Tried 2026-11-29 with `--config` on a copy: the 9 `invalid-syntax` findings and the UP036 finding go away, 6 findings remain.

#### Feature: Real findings fixed
- **Description**: Fix the remaining findings without changing behavior.
- **Inputs**: The files listed in the Problem Statement.
- **Outputs**: Ruff-clean controller files.
- **Behavior**: I001: `uvx ruff check --fix --select I001 plugins/autopilot/controller`. PLW1510: add `check=False` to both `subprocess.run` calls in `lifecycle.py`; nothing else changes. SIM102: join the two `if` tests in `actors.py` with `and`, same message, same order. PYI034: annotate `PrivateLayout.__enter__` with `typing.Self` (Python 3.11+, the controller floor is 3.12). Fix any other finding that appears in task 1's measurement the same way: a named rule, the smallest edit, no behavior change.

### Capability: Delivery evidence

#### Feature: Re-sealed pins
- **Description**: Keep the provenance gate green after the controller bytes change.
- **Inputs**: `docs/dev/project-management/autopilot/reports/00018-v2-controller-delivery-receipts.json`, `docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json`, `tools/autopilot/source-map.json`.
- **Outputs**: Receipts pinned at the fix commit and a regenerated source map.
- **Behavior**: Same procedure as commit `7d87301` and the PRD 00097 re-seal: commit the code, re-run each `tasks[].command` in the 00018 receipt and write its counts, exit code and duration, set its `package_revision` to the code commit, update the 00014 receipt's `supersedes.artifact_sha256` and `package_revision`, then run `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json`.

## Structural Decomposition

### Repository Structure

```text
ruff.toml
plugins/autopilot/controller/main.py
plugins/autopilot/controller/autopilot_state/actors.py
plugins/autopilot/controller/autopilot_state/lifecycle.py
plugins/autopilot/controller/autopilot_state/protocol.py
plugins/autopilot/controller/autopilot_state/store.py
plugins/autopilot/controller/autopilot_state/paths.py
plugins/autopilot/controller/autopilot_state/files.py
plugins/autopilot/controller/autopilot_state/frontmatter.py
tests/autopilot/test_controller_ruff_scope.py
docs/dev/project-management/autopilot/reports/00018-v2-controller-delivery-receipts.json
docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json
tools/autopilot/source-map.json
```

### Module: Ruff config
- **Maps to capability**: Ruff scope
- **Responsibility**: Give the controller its real Python floor in lint.
- **Exports**: The two `ruff.toml` entries above. The aegis `protect_config.py` hook may refuse an edit to `ruff.toml`. If it does, stop and report the refusal; do not work around it.

### Module: Controller files
- **Maps to capability**: Ruff scope
- **Responsibility**: Carry no ruff finding.
- **Exports**: No new symbols. `paths.py`, `files.py` and `frontmatter.py` change only if task 1 finds a real finding in them.

### Module: Version-gate guard test
- **Maps to capability**: Ruff scope
- **Responsibility**: Keep the `main.py` gate that the UP036 ignore protects.
- **Exports**:
  - `test_main_rejects_old_python_before_runtime_imports` - parses `plugins/autopilot/controller/main.py` with `ast` and asserts that `main()` tests `sys.version_info < (3, 12)` before its first `import` statement.
New symbols: `tests/autopilot/test_controller_ruff_scope.py`, `test_main_rejects_old_python_before_runtime_imports`

### Module: Delivery pins
- **Maps to capability**: Delivery evidence
- **Responsibility**: Bind the receipts to the new controller bytes.
- **Exports**: Updated JSON files only.

## Dependency Graph

### Foundation Layer (Phase 0)
- **Ruff config**: no dependencies. PRD 00097 must be in `done/` first (see `eligibility`), because its branch edits the same controller files.
- **Version-gate guard test**: no dependencies.

### Core Layer (Phase 1)
- **Controller files**: depends on [Ruff config].

### Integration Layer (Phase 2)
- **Delivery pins**: depends on [Controller files].

## Implementation Phases

### Phase 0: Foundation
**Goal**: Measure, then scope ruff correctly.

**Tasks**:
- [ ] Re-measure with `uvx ruff check plugins/autopilot/controller --output-format concise` and record the list in the commit message (no deps) - Acceptance: the list is in the commit message. Premise: the findings in the Problem Statement still exist. Any that are gone are skipped and reported. New ones are fixed under the Feature rule.
- [ ] Add the two `ruff.toml` entries and `tests/autopilot/test_controller_ruff_scope.py` (depends on: the task above) - Acceptance: `uvx ruff check plugins/autopilot/controller --output-format concise` shows no `invalid-syntax` and no UP036; `python -m pytest tests/autopilot/test_controller_ruff_scope.py -q` passes.

**Exit Criteria**: Only real findings remain.

### Phase 1: Core
**Goal**: Fix the real findings.

**Tasks**:
- [ ] Apply the I001, PLW1510, SIM102 and PYI034 fixes (depends on: Phase 0) - Acceptance: `uvx ruff check plugins/autopilot/controller` exits 0; `python -m pytest tests/autopilot/test_controller_bootstrap.py tests/autopilot/test_controller_actors.py tests/autopilot/test_controller_lifecycle.py -q` passes.

**Exit Criteria**: The controller is ruff-clean.

### Phase 2: Integration
**Goal**: Keep provenance green.

**Tasks**:
- [ ] Re-seal the delivery pins (depends on: Phase 1) - Acceptance: `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json --check` exits 0; `python -m pytest tests/autopilot/test_helper_provenance_real.py tests/autopilot/test_package.py -q` passes after the commit (`test_package.py` reads `git archive HEAD`, so it sees only committed bytes).

**Exit Criteria**: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q` and `python3 scripts/validate.py` pass.

## Test Strategy

### Critical Scenarios
- **Happy path**: controller linted at py312 → Expected: `uvx ruff check plugins/autopilot/controller` exits 0.
- **Edge case**: someone removes the `main.py` version gate → Expected: `test_main_rejects_old_python_before_runtime_imports` fails, even though ruff stays quiet because of the ignore.
- **Error case**: a 3.11+ feature added outside the controller → Expected: still reported, because the repo default stays `py310`.

## Risks

- **`ruff.toml` is protected**: the aegis hook may block the config edit. Mitigation: the task stops and reports; the user applies the two lines.
- **Out of scope**: `uvx ruff check .` reports many more findings across the repo (67 auto-fixable on 2026-11-29). This PRD covers only `plugins/autopilot/controller`. A repo-wide clean-up and a CI ruff step need their own PRD.
