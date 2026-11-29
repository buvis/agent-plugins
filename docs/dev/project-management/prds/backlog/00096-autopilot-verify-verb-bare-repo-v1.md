---
default_model: sonnet
model_tier_rationale: exact call text and a text-scan test are given; a wrong edit breaks a named test. Premise-skip - each task re-checks the observed call sites before editing.
lane: full
eligibility: ls docs/dev/project-management/prds/done/00021-* # link-ok: lifecycle output
---
# Autopilot verify verb and bare-repo flags at the skill call sites

Source: follow-up of the bare-repo `--verify` fix (branch `bugfix/verify-bare-worktree`, merged to `master` as `266efa2`, CI run 46172415947). Requirements settled in that session on 2026-11-28; no discovery doc.

## Overview

### Problem Statement
The merged fix gave `plugins/autopilot/scripts/autopilot.py --verify` the `--git-dir` and `--work-tree` pair. No caller passes it, and the skills do not call `--verify` at all. Four skill files and one reference tell the agent to run a verb of the old, frozen `claude-autopilot` plugin:

`autopilot verify --gate-command "<suite>" [--cycle N]`

Evidence, 2026-11-28:
- `rg "run_gate|gate_command|gate-command" plugins/autopilot/scripts plugins/autopilot/controller` finds nothing. There is no `cli/` directory in `plugins/autopilot`.
- The verb exists only in the old source: `skills/run-autopilot/cli/__main__.py` (_add_verify, _run_verify) and `skills/run-autopilot/cli/verification.py` (`run_gate`), present in the installed cache `~/.claude/plugins/cache/buvis-plugins/autopilot/0.10.0`. That cache carries manifest version 0.9.0 and is the old plugin.
- `tools/autopilot/source-map.json` row `CLI-074` classifies `autopilot verify` as `redesign`, owner PRD `00021`, destination `verification.record`, evidence `planned`. PRD 00021 (records) names no task for the verb or its callers. This PRD closes that gap.
- The old verb also runs a bare `git rev-parse HEAD` (_resolve_verify_head) and passes no `--git-dir`. In a bare-repo home (`~/.claude`, tracked by `~/.buvis`) it fails the same way the new helper did before the fix.
- The new helper cannot write the file the skills name. `--verify --artifact docs/dev/project-management/autopilot/last-verification.json` exits 2 with `unsafe-artifact-path`, because `_in_live_state` in `plugins/autopilot/scripts/autopilot.py` refuses any path under `docs/dev/project-management/autopilot`. The README says the same: the helpers never write that directory, and the controller owns records.

### Target Users
Agents that run the work phase and the review phase, and users whose project root is a bare-repo home.

### Success Metrics
- `test_skills_name_no_verb_the_package_lacks` and `test_every_verify_call_carries_the_bare_repo_pair_rule` in `tests/autopilot/test_skill_verify_calls.py` pass.
- `test_state_schema_names_git_dir_and_repo_root_for_verify` in the same file passes.
- No skill text names a command that `plugins/autopilot/scripts/autopilot.py` rejects.

## Functional Decomposition

### Capability: Verify call contract

#### Feature: One documented verify invocation
- **Description**: Replace the missing `autopilot verify` verb in the skill text with the helper that exists.
- **Inputs**: `state.repo_root`, `state.git_dir`, the suite command, `HEAD`, the cycle number.
- **Outputs**: Skill text whose `--verify` call the helper accepts.
- **Behavior**: Every call site reads `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/autopilot.py" --verify --project-root <project root> --head-sha <HEAD> --artifact docs/dev/tmp/verification-<sha7>.json --log docs/dev/tmp/gate-<sha7>.log -- <suite argv>`. The artifact goes to `docs/dev/tmp/`, not to `last-verification.json`, because the helper refuses live state. Recording that artifact as `last-verification.json` is `verification.record` of PRD 00021 (controller-owned, `controller-required`); the skill text says so and names no other writer. (guess: the artifact name `verification-<sha7>.json`; any name under `docs/dev/tmp/` that the helper accepts is equivalent.)

#### Feature: Bare-repo pair at every call site
- **Description**: Make the skill text pass `--git-dir` and `--work-tree` when the project is tracked by a bare repository.
- **Inputs**: `state.git_dir` (optional) and `state.repo_root`, defined in `plugins/autopilot/skills/run-autopilot/references/state-schema.md`.
- **Outputs**: A one-sentence rule beside each call.
- **Behavior**: When `state.git_dir` is set, append `--git-dir <state.git_dir> --work-tree <state.repo_root>`. When it is unset, append neither flag. The two flags always travel together; the helper rejects one without the other with a usage error.

### Capability: Drift guard

#### Feature: Text-scan test of the call sites
- **Description**: Fail when skill text names a verb the package lacks, or a `--verify` call that omits the pair rule.
- **Inputs**: The five files in the Repository Structure.
- **Outputs**: Three tests in `tests/autopilot/test_skill_verify_calls.py`.
- **Behavior**: Scan each file for the literal `autopilot verify` and for `--verify` invocations; each `--verify` block must mention `state.git_dir`. Scan `state-schema.md` for the `git_dir` and `repo_root` rows.

## Structural Decomposition

### Repository Structure

```text
plugins/autopilot/skills/work/SKILL.md
plugins/autopilot/skills/work/references/final-verification.md
plugins/autopilot/skills/review-work-completion/SKILL.md
plugins/autopilot/skills/run-autopilot/references/lane-solo.md
plugins/autopilot/skills/run-autopilot/references/state-schema.md
tests/autopilot/test_skill_verify_calls.py
```

### Module: Skill call sites
- **Maps to capability**: Verify call contract
- **Responsibility**: Name the one verify command the package provides, with the bare-repo rule.
- **Exports**: Text only. Premise: the four files above still contain the string `autopilot verify`; re-check with `rg -c "autopilot verify" <file>` at execution and skip and report any file where it is absent.

### Module: Call-site drift test
- **Maps to capability**: Drift guard
- **Responsibility**: Keep skill text and helper CLI in step.
- **Exports**:
  - `test_skills_name_no_verb_the_package_lacks` - no `autopilot verify` string remains in the four call-site files.
  - `test_every_verify_call_carries_the_bare_repo_pair_rule` - each `--verify` block names `state.git_dir`.
  - `test_state_schema_names_git_dir_and_repo_root_for_verify` - `state-schema.md` rows exist.
New symbols: `test_skill_verify_calls.py`, `test_skills_name_no_verb_the_package_lacks`, `test_every_verify_call_carries_the_bare_repo_pair_rule`, `test_state_schema_names_git_dir_and_repo_root_for_verify`

## Dependency Graph

### Foundation Layer (Phase 0)
- **Call-site drift test**: no dependencies; written first, red against the current text.

### Core Layer (Phase 1)
- **Skill call sites**: depends on [Call-site drift test]. PRD 00021 must be in `done/` (see `eligibility`), so that `verification.record` exists to name.

### Integration Layer (Phase 2)
- No dependencies beyond Phase 1; the exit check runs the owned tests.

## Implementation Phases

### Phase 0: Failing guard
**Goal**: Pin the contract before any text moves.

**Tasks**:
- [ ] Add `tests/autopilot/test_skill_verify_calls.py` with the three tests above (no deps) - Acceptance: `python -m pytest tests/autopilot/test_skill_verify_calls.py -q` runs; `test_skills_name_no_verb_the_package_lacks` fails, naming the four files.

**Exit Criteria**: The guard is red for the stated reason.

### Phase 1: Rewrite the call sites
**Goal**: Replace the missing verb with the helper call and the bare-repo rule.

**Tasks**:
- [ ] Rewrite the verify call in `plugins/autopilot/skills/work/SKILL.md` and `plugins/autopilot/skills/work/references/final-verification.md` (depends on: Phase 0) - Acceptance: `python -m pytest tests/autopilot/test_skill_verify_calls.py -k "verb or pair" -q` passes for these two files.
- [ ] Rewrite the verify call in `plugins/autopilot/skills/review-work-completion/SKILL.md` and `plugins/autopilot/skills/run-autopilot/references/lane-solo.md` (depends on: Phase 0) - Acceptance: the same filter passes for these two files.
- [ ] Re-word the `last-verification.json` writer claims in those four files to name `verification.record` (PRD 00021) as the writer (depends on: the two tasks above) - Acceptance: `rg -c "sole writer of .docs/dev/project-management/autopilot/last-verification.json" <each file>` prints 0 for the four files.
- [ ] Add one line to the `git_dir` row of `plugins/autopilot/skills/run-autopilot/references/state-schema.md` naming `--verify` as a reader (depends on: Phase 0) - Acceptance: `test_state_schema_names_git_dir_and_repo_root_for_verify` passes.

**Exit Criteria**: The three owned tests pass. The full suite runs once at the end, through the orchestrator's final verification.

## Test Strategy

### Critical Scenarios
- **Happy path**: a plain repo project → the call text has no pair flags → Expected: the guard test passes.
- **Edge case**: a bare-repo home → the call text carries `--git-dir <state.git_dir> --work-tree <state.repo_root>` → Expected: `test_every_verify_call_carries_the_bare_repo_pair_rule` passes.
- **Error case**: one flag without the other → Expected: the helper exits 2 with the usage error (already covered by the merged fix; not re-tested here).

## Risks

- **PRD 00021 never defines `verification.record`**: the skill text would name a writer that does not exist. Mitigation: `eligibility` blocks selection until 00021 is in `done/`; if 00021 omits the verb again, task 3 stays unmet and is reported, not forced.
- **Old plugin 0.10.0 stays installed**: the cache still carries the old verb and its bare-repo failure. Mitigation: out of scope; the old source is frozen and the installed copy is replaced only by a release, which this PRD does not perform.
