---
catchup: skip
design: skip
default_model: sonnet
model_tier_rationale: Isolated test of the existing catalog generator with explicit CLI steps and marker assertions.
eligibility: command -v claude
---
# Prove Claude marketplace install and hook execution

Source: [migration discovery](../../discovery/00155-rebase-plugin-migration.md).

## Overview

### Problem Statement

The monorepo validator and generator prove the package shape and the catalog text. The migration has no repeatable test showing that stock Claude installs a generated entry and executes a hook from the installed package's Claude namespace.

### Target Users

Maintainers preparing plugin migrations and verifying the generated Claude marketplace.

### Success Metrics

- `python3 -m unittest discover -s tests/compatibility -p test_claude_marketplace_install.py` passes both the installed-hook and broken-target scenarios with Claude Code 2.1.358.
- `python3 -m unittest discover -s scripts`, `python3 scripts/validate.py` and `python3 scripts/generate_marketplace.py --check` pass.

## Functional Decomposition

### Capability: Claude install proof

#### Feature: Install a generated marketplace entry

- **Description** Build a temporary portable package with a root Claude manifest. Generate its catalog and install the entry in an isolated profile.
- **Inputs** The existing generator, the stock Claude CLI, and a synthetic package with name `buvis-migration-fixture` and version `1.0.0`.
- **Outputs** A validated catalog and an installed plugin named `buvis-migration-fixture@buvis-agent-plugins`.
- **Behavior** Build the catalog by calling the existing `build_manifest` function. Strictly validate the catalog, add its local directory and install its plugin. Require exit status zero on all three steps and success from the JSON add and install results. Use a fresh temporary profile and working directory per test. Pass only PATH, SHELL, CLAUDE_CONFIG_DIR, CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 and DISABLE_AUTOUPDATER=1 to the child CLI. Keep all fixture files, CLI settings and marker files under the temporary directory.

#### Feature: Verify the installed hook

- **Description** Prove that the installed package runs its namespaced SessionStart hook.
- **Inputs** The installed fixture and the `claude --init-only --setting-sources user` command. [Claude CLI reference](https://code.claude.com/docs/en/cli-reference)
- **Outputs** An exact one-line marker for the working hook and a failed marker assertion for a missing hook script.
- **Behavior** Point the Claude manifest at `com.anthropic.claude-code/hooks.json`. Set its SessionStart command to run `start.sh` from that namespace via `${CLAUDE_PLUGIN_ROOT}`. The script writes `migration-hook-ran` followed by one line feed to the temporary marker path. In the broken fixture, leave the hook registration in place and omit its script. A zero CLI exit without the expected marker fails the proof. Fail with the stage and diagnostic output on command errors, a missing CLI, or a timeout. Use a 30-second limit per command. Use no model session, login or published plugin.

## Structural Decomposition

### Repository Structure

```text
tests/compatibility/test_claude_marketplace_install.py
```

### Module: Claude marketplace install tests

- **Maps to capability** Claude install proof.
- **Responsibility** Run the isolated positive and negative fixture cases with the stock CLI.
- **Location** `tests/compatibility/test_claude_marketplace_install.py`
- **Exports** The unittest discovery entry point for these cases.
- **New symbols**: `tests/compatibility/test_claude_marketplace_install.py`, `test_installed_namespaced_hook_writes_marker`, `test_missing_hook_target_fails_runtime_proof`, `buvis-migration-fixture`, `migration-hook-ran`

## Dependency Graph

### Foundation Layer (Phase 0)

- The existing generator validates the fixture's portable manifest. Source: `scripts/generate_marketplace.py`.

### Core Layer (Phase 1)

- Temporary fixture and catalog install depend on the generator and the stock Claude CLI on PATH.

### Integration Layer (Phase 2)

- Hook execution assertions depend on a successful fixture install in each test profile.

## Implementation Phases

### Phase 0: Foundation

**Goal** Confirm the generator and CLI premises before writing the tests.

- [ ] Confirm the generator and CLI are available (no dependencies). Acceptance: `python3 scripts/generate_marketplace.py --check` and `claude --version` exit zero. If either premise fails, report it before building the test.

**Exit Criteria** The generator check passes and the installed CLI reports its version.

### Phase 1: Core

**Goal** Install a fixture and verify hook execution.

- [ ] Add both synthetic fixture scenarios to `tests/compatibility/test_claude_marketplace_install.py` (depends on Phase 0). Acceptance: unittest discovery with the pattern `test_claude_marketplace_install.py` and filter `-k installed_namespaced_hook_writes_marker` passes. It requires the installed fixture to write the exact marker.

**Exit Criteria** The positive case passes against the stock CLI.

### Phase 2: Integration

**Goal** Prove that a missing script cannot pass the test.

- [ ] Run the negative case (depends on Phase 1). Acceptance: the same unittest command with filter `-k missing_hook_target_fails_runtime_proof` passes. It requires the strict catalog check and installation to succeed and the runtime marker assertion to fail for the missing script.

**Exit Criteria** Both cases and the existing checks in Success Metrics pass. Record the Claude version with the results. The only implementation file is the test module, outside ordinary CI discovery.

## Test Strategy

### Critical Scenarios

- **Happy path** `test_installed_namespaced_hook_writes_marker` checks the catalog, install and exact marker from a namespaced hook.
- **Edge case** Each case makes its own profile and marker, so a prior test run cannot supply the evidence.
- **Error case** `test_missing_hook_target_fails_runtime_proof` rejects an installed fixture whose registered hook script is absent.

## Risks

- **CLI availability** Run the test explicitly on hosts with stock Claude Code. The default test suite has no new CLI dependency.
- **Scope of evidence** This fixture proves a local install and hook execution. Live source changes, background updates, releases and other clients have separate evidence gates in the discovery.
