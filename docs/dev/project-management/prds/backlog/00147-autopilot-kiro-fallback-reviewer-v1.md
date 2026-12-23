---
design: skip
default_model: opus
model_tier_rationale: the fallback trigger rule and the provider-to-host contract are invented here, not transcribed (escalator: invented contract).
---
# Autopilot Kiro fallback reviewer lane

Source: user request 2026-12-23, in the gems worktree `bugfix/dot-root-shell-quoting`. PRD 00275 ran its fast-track roster with no Gemini lens (Copilot said `Model "gemini-3.8-flash" is not available`, then the user's Copilot credits ran out) and with a Claude subagent in place of a codex lane whose sandbox denied every read. The user chose `grok-4.7` through Kiro as the fallback. No discovery doc.

## Overview

### Problem Statement
`plugins/autopilot/scripts/gemini.py` runs Gemini only through `copilot --model` (`COPILOT_MODEL = "gemini-4-neon"`). When Copilot has no quota, the carl lens is missing and the report says so. Kiro (`kiro-cli chat --no-interactive --model <id> "<prompt>"`) serves non-Anthropic models and is installed on the user's machine. Measured 2026-12-23: `--model grok-4.7` returned `ok` on stdout and kept its INFO log lines on stderr. Kiro has no Gemini model, so the fallback keeps model-family diversity instead of the Google family.

### Target Users
The user, running unattended review rosters where the third-family lens must not vanish when one provider is out of quota.

### Success Metrics
- `kiro.build_job_argv` returns `["kiro-cli", "chat", "--no-interactive", "--model", "grok-4.7", <prompt>]` for a carl job.
- With the gemini host unavailable, `autopilot.py` plans the carl lens on the `kiro` host, and reports it as `kiro` with the model name.
- With the gemini host available, the plan is unchanged (byte-identical to today).
- `pytest tests/autopilot/test_kiro_host.py` passes.

## Functional Decomposition

### Capability: Kiro host adapter
Identity and job argv for models served by the Kiro CLI.

#### Feature: Kiro adapter module
- **Description**: A host adapter `kiro` beside `gemini.py`, with the same static probe contract.
- **Inputs**: the environment; the `kiro-cli` binary on PATH.
- **Outputs**: a `ProbeResult` (unavailable when `kiro-cli` is absent), and `build_job_argv`.
- **Behavior**: `probe` checks `shutil.which("kiro-cli")` only and never runs it; `can_delegate` is false; capabilities are `identity` and `isolation`, as in `gemini.py`. `KIRO_MODEL = "grok-4.7"` is pinned and never `auto`, which may pick an Anthropic model.

#### Feature: Host registration
- **Description**: Make `kiro` a known host so jobs and doctor accept it.
- **Inputs**: `hosts.ADAPTERS`.
- **Outputs**: `kiro` accepted by `jobs.py` host validation and listed by `doctor.py`.
- **Behavior**: add `"kiro": "kiro"` to `ADAPTERS`. `PROVIDER_HOSTS` gains no entry: Kiro is a transport, not a provider.

### Capability: Carl lens fallback
Keep a third-family lens when Gemini cannot run.

#### Feature: Fallback host for the google provider
- **Description**: When the `gemini` host probes unavailable, route the carl role to `kiro`.
- **Inputs**: the probe results for `gemini` and `kiro`.
- **Outputs**: the carl job's `host_id`, and a report line naming host and model.
- **Behavior**: use `gemini` when available; else `kiro` when available; else skip the lens, as today (`integrations.py` already states carl is never a mandatory lens). A runtime quota or `not available` failure from a started gemini job is out of scope: the rule reads probes only (guess: the controller has no retry hook for a lane that already started).

## Structural Decomposition

### Repository Structure

```
plugins/autopilot/scripts/
├── kiro.py          # Maps to: Kiro adapter module
├── hosts.py         # Maps to: Host registration
└── roles.py         # Maps to: Fallback host for the google provider
tests/autopilot/
└── test_kiro_host.py
```

### Module: Kiro adapter
- **Maps to capability**: Kiro host adapter
- **Responsibility**: identity, static probe and job argv for Kiro-served models
- **Location**: `plugins/autopilot/scripts/kiro.py`, `tests/autopilot/test_kiro_host.py`
- **New symbols**: `kiro.py`, `KIRO_BINARY`, `KIRO_MODEL`, `test_kiro_host.py`
- **Exports**:
  - `probe(project_root)` - static availability of `kiro-cli`
  - `build_job_argv(request, prompt)` - the argv above

### Module: Host routing
- **Maps to capability**: Host registration, Carl lens fallback
- **Responsibility**: know `kiro`, and pick the carl host
- **Location**: `plugins/autopilot/scripts/hosts.py`, `plugins/autopilot/scripts/roles.py`
- **Exports**: `ADAPTERS` (extended); the google provider resolves to `gemini`, else `kiro`

## Dependency Graph

### Foundation Layer (Phase 0)
- **kiro adapter**: no dependencies

### Core Layer (Phase 1)
- **host routing**: depends on [kiro adapter]

## Implementation Phases

### Phase 0: Adapter
**Goal**: a `kiro` adapter exists and is registered.

**Tasks**:
- [ ] Write the adapter tests, and watch them fail (no deps) - Acceptance: `python3 -m pytest tests/autopilot/test_kiro_host.py -k "argv or probe"` fails before `kiro.py` exists.
- [ ] Add `plugins/autopilot/scripts/kiro.py` and the `ADAPTERS` entry (depends on: previous task) - Acceptance: the same command passes.

**Exit Criteria**: `hosts.adapter("kiro")` returns the module.

### Phase 1: Routing
**Goal**: the carl lens falls back to Kiro.

**Tasks**:
- [ ] Add routing tests: gemini available keeps `gemini`; gemini unavailable and kiro available gives `kiro`; both unavailable skips the lens (depends on: Phase 0) - Acceptance: `python3 -m pytest tests/autopilot/test_kiro_host.py -k "route"` fails.
- [ ] Implement the rule in `plugins/autopilot/scripts/roles.py` (depends on: previous task) - Acceptance: the same command passes.

**Exit Criteria**: `python3 -m pytest tests/autopilot -k "kiro or gemini or roles"` passes.

## Test Strategy

### Critical Scenarios
- **Happy path**: gemini unavailable, `kiro-cli` on PATH → Expected: carl runs on `kiro` with `grok-4.7`.
- **Edge case**: gemini available → Expected: plan identical to today; no `kiro` job.
- **Error case**: neither binary on PATH → Expected: the lens is skipped and the report lists it as missing, never as a pass.

## Risks

- **Credits**: `grok-4.7` costs 2.7x Kiro credits per call. Mitigation: it runs only when Gemini cannot; `glm-5` (0.5x) is the documented cheaper swap, changed in one constant.
- **Not Google**: the fallback lens is a different family from the lens it replaces. Mitigation: the report names the real host and model, so nobody reads it as a Gemini review.
- **Out of scope**: the codex lane's own fallback (its sandbox denial is intake item 00115) and Kiro `gpt-5.6-terra` for it. Separate PRD.
