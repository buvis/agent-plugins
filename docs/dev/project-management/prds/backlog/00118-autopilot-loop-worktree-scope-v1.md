---
default_model: sonnet
model_tier_rationale: the command output, the routing rule and the tests are given exactly; selection logic already exists and is tested (PRD 00085), so this PRD adds a verb and a call site, not new judgment.
eligibility: ls docs/dev/project-management/prds/done/00020-* # link-ok: lifecycle output; 00020 re-seals the same controller bundle pins
---
# Autopilot loop honours the worktree scope

Source: user request 2026-12-06, in the AP00020 worktree session. The user wanted one worktree to run only its own PRD, and found that `autoclaude` would continue into the backlog. No discovery doc.

Amended 2026-12-25: the verb takes `--prd`, for buvis/ovcaq PRD 00071. OVCAQ enters one named PRD through `prd.enter`, which runs no eligibility check.

## Overview

### Problem Statement
PRD 00085 added a per-worktree scope file (`git rev-parse --git-path autopilot-scope`) and scoped selection in the controller (`lifecycle.select_eligible`, `plugins/autopilot/controller/autopilot_state/lifecycle.py:257`). The loops in use do not call it. `autoclaude` and `autocodex` run the frozen buvis/claude-autopilot 0.10.0 skills. Those skills pick a PRD with `autopilot select` at two sites: build Phase 0, and done-gate step 10 (`references/phase-done.md:68`), which starts the next PRD with `phase-done --outcome more_prds` while any PRD is left. 0.10.0 `cli/selection.py` has no scope. So a loop in a feature worktree drains the whole backlog after its own PRD (measured 2026-12-06 in the AP00020 worktree: 00015 and 00097 are eligible now, and five more PRDs become eligible when 00020 is done). (unverified library claim)

`autopilot` is not part of the frozen repo. It is a bash function in the buvis dotfiles (`~/.config/bash/plugins/development.plugin.bash:86-90`) that runs `python3 <plugin cache>/skills/run-autopilot/cli/__main__.py "$@"`. Sessions reach it through the user profile. A change there scopes the live loop without editing the frozen repo.

PRD 00016 already makes controller selection the only source of the basename at cutover (its Phase 1 acceptance). This PRD covers the time before cutover, and gives both periods one implementation: the controller's.

### Target Users
The user, running one loop per worktree with `autoclaude` or `autocodex`. (unverified library claim)

### Success Metrics
- In a worktree whose scope holds only `00005-b-v1.md`, `autopilot select` prints `"source": "drained"` after `00005-b-v1.md` leaves `wip/`, even when `backlog/` holds an eligible `00003-a-v1.md`. So the done gate ends the batch instead of starting another PRD.
- Without a scope file, `autopilot select` output is byte-identical to the 0.10.0 output.
- `tests/autopilot/test_controller_select_command.py` passes.

## Functional Decomposition

### Capability: Scoped selection command

#### Feature: Controller `select` verb
- **Description**: One command that prints the controller's scoped selection in the shape the 0.10.0 skills read.
- **Inputs**: `--json select [--prd <basename>] [--project-root <path>]`; `--json` is required, as for every verb of `plugins/autopilot/controller/main.py`, and the routing patch passes it. `--project-root` resolves as in the existing `scope` subcommand.
- **Outputs**: One JSON line on stdout, exit 0: `{"prd": <basename> | null, "source": "wip" | "backlog" | "drained", "skipped": [...], "scope": [<sorted basenames>] | null}`. `prd` and `source` have the 0.10.0 meaning; `skipped` uses the entries `select_eligible` returns; `scope` is the 00085 field.
- **Behavior**: Call `lifecycle.select_eligible(project_root)`; move no file, write no state. `ScopeRefusal` prints its message on stderr and exits 3. `ScopeError` (invalid scope file) prints its message on stderr and exits 2. The 0.10.0 skills read only `prd` and `source`, so the extra keys change nothing for them. With `--prd`, `select_eligible(project_root, only=<basename>)` applies the scope filter first, then keeps only that name, then applies the same wip-first and eligibility rules. An eligible backlog PRD or a `wip/` PRD returns its name. An ineligible backlog PRD returns `"prd": null`, `"source": "drained"` and one `skipped` entry. An absent or out-of-scope name returns `"prd": null`, `"source": "drained"` and `"skipped": []`. It never returns another PRD.

### Capability: Live loop routing

#### Feature: Dotfiles `autopilot select` routing
- **Description**: The bash `autopilot` function sends `select` to the controller verb when the worktree has a scope file.
- **Inputs**: `autopilot select [args]`, the scope file path from `git rev-parse --git-path autopilot-scope`, and the agent-plugins checkout at `~/git/src/github.com/buvis/agent-plugins`.
- **Outputs**: The controller verb's output and exit code when routed; otherwise the 0.10.0 verb, unchanged.
- **Behavior**: Route only when the scope file exists and `~/git/src/github.com/buvis/agent-plugins/plugins/autopilot/controller/main.py` exists. With no scope file, never route: the 00085 refusal for unscoped linked worktrees stays off until cutover, so existing worktrees behave as today. A routed call that exits nonzero is returned as is; it never falls back to the unscoped verb, because a fallback would pick an out-of-scope PRD. Every other subcommand is unchanged.
- **Constraint**: `~/.config/bash` is read-only in the agent sandbox. The edit is a commit in the bare `~/.buvis` repo applied through a warranted `git am` of a patch the task prepares.

## Structural Decomposition

### Repository Structure

```text
plugins/autopilot/controller/main.py
plugins/autopilot/controller/autopilot_state/lifecycle.py
tests/autopilot/test_controller_select_command.py
plugins/autopilot/README.md
plugins/autopilot/CHANGELOG.md
docs/dev/project-management/autopilot/reports/00018-v2-controller-delivery-receipts.json
docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json
tools/autopilot/source-map.json
```

### Module: Controller CLI
- **Maps to capability**: Scoped selection command
- **Responsibility**: The `select` subcommand.
- **Location**: `plugins/autopilot/controller/main.py`, and the `only` argument of `select_eligible` in `plugins/autopilot/controller/autopilot_state/lifecycle.py`
- **Reuse**: `lifecycle.select_eligible`, `scope.ScopeRefusal`, `scope.ScopeError`, the `emit` helper and the parser pattern of the `scope` subcommand.
New symbols: `tests/autopilot/test_controller_select_command.py`, `test_select_command_scoped_drains_after_scoped_prd_leaves`, `test_select_command_unscoped_main_checkout_matches_lowest`, `test_select_command_refusal_exits_3_and_moves_nothing`, `test_select_command_invalid_scope_exits_2`, `test_select_command_output_keys`, `test_select_command_named_prd_returns_only_that_prd`, `test_select_command_named_ineligible_prd_is_skipped`

### Module: Dotfiles routing patch
- **Maps to capability**: Live loop routing
- **Responsibility**: A `git format-patch` file for the `~/.buvis` repo that changes only the `autopilot()` function.
- **Location**: `docs/dev/tmp/00118-autopilot-select-routing.patch` (scratch; the warrant request reads it from there, and the applied commit in `~/.buvis` is the durable record).

## Dependency Graph

### Foundation Layer (Phase 0)
- **Controller CLI**: no dependency inside this PRD. PRD 00020 must be done first (see `eligibility`), because both PRDs re-seal the controller bundle pins.

### Core Layer (Phase 1)
- **Dotfiles routing patch**: depends on [Controller CLI].

### Integration Layer (Phase 2)
- **Delivery pins and docs**: depend on [Controller CLI].

## Implementation Phases

### Phase 0: Foundation
**Goal**: The controller prints scoped selection.

**Tasks**:
- [ ] Add the `select` subcommand to `plugins/autopilot/controller/main.py` and `tests/autopilot/test_controller_select_command.py` with its `--prd` option (the `only` argument of `select_eligible` in `plugins/autopilot/controller/autopilot_state/lifecycle.py`) and the seven tests named above, on temporary git repositories with a real `git worktree add`. Premise: `lifecycle.select_eligible` calls `scope.filter_candidates` (PRD 00085); if it does not, stop and report. (no deps) - Acceptance: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_controller_select_command.py tests/autopilot/test_controller_scope.py -q` passes.

**Exit Criteria**: The verb prints the documented JSON and exit codes.

### Phase 1: Core
**Goal**: The live loop uses it.

**Tasks**:
- [ ] Write the routing patch for `autopilot()` in `~/.config/bash/plugins/development.plugin.bash` and store it at `docs/dev/tmp/00118-autopilot-select-routing.patch`. Prove it with a bash test run against a copy of the function in a temporary worktree: with a scope file, `autopilot select` prints `"drained"` after the scoped PRD leaves `wip/`; without one, the output equals the 0.10.0 output. Then file `~/bin/warrant request --no-wait --reason "AP00118 scoped select routing" -- git --git-dir=$HOME/.buvis --work-tree=$HOME am <patch path>` and record the warrant id in the commit message. (depends on: Phase 0) - Acceptance: the patch applies with `git apply --check` against a copy of the current file; the bash test passes; the warrant id is recorded. Applying the warrant is the user's step.

**Exit Criteria**: The patch and its test exist, and the warrant is filed.

### Phase 2: Integration
**Goal**: Document and re-seal.

**Tasks**:
- [ ] Document the `select` verb and the routing in `plugins/autopilot/README.md`; add an `Added` entry in `plugins/autopilot/CHANGELOG.md`; re-seal the delivery pins with the procedure of PRD 00113's Delivery evidence feature. (depends on: Phase 0) - Acceptance: `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json --check` exits 0; `python -m pytest tests/autopilot/test_helper_provenance_real.py tests/autopilot/test_package.py -q` passes after the commit.

**Exit Criteria**: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q` and `python3 scripts/validate.py` pass.

## Test Strategy

### Critical Scenarios
- **Happy path**: scope `00005-b-v1.md`, `00005-b` moved to `done/`, `00003-a` in `backlog/` → `{"prd": null, "source": "drained", ...}`.
- **Edge case**: no scope file in the main checkout, two `wip/` PRDs → the lowest, as 0.10.0 picks.
- **Error case**: linked worktree, no scope, two `wip/` PRDs → exit 3 with the 00085 refusal message, no file moved. (The dotfiles routing never sends this case to the controller; the verb still refuses for later hosts.)

## Risks

- **tracon counts stay unscoped**: the dashboard's backlog count comes from the frozen 0.10.0 tracon. It shows all backlog PRDs. Cosmetic only; fixed at cutover.
- **The routing depends on the agent-plugins checkout path**: a missing checkout means no routing, and the loop selects as today. The README names the path.
- **autocodex**: it uses the same `autopilot` function only if its sessions load the bash profile. Task 2's test covers the bash function only; check autocodex in the same task and record the result.
- **Out of scope**: editing the frozen buvis/claude-autopilot repo, and the cutover wiring that PRD 00016 owns.
