---
default_model: opus
model_tier_rationale: Preserve dispatch, verification and replay behavior while adapting three input formats across the port.
eligibility: test -f docs/dev/project-management/prds/done/00015-autopilot-workflow-parity-v1.md && test -f docs/dev/project-management/prds/done/00016-autopilot-controller-integration-v1.md # link-ok: lifecycle output
---
# Autopilot review prompt limits and subtest evidence

Source: [00108](../../intake/processed/00108-codex-review-prompt-over-input-limit/idea.md), [00109](../../intake/processed/00109-review-stage-misses-subtest-summaries/idea.md), and [AP 00014 review, R16 and R17](../../reviews/00014-autopilot-host-execution-v2-review-1.md).

## Overview

### Problem Statement
The installed 0.10.0 Codex reviewer puts the full prompt in argv. AP 00014 produced a 2.76 MB prompt, above the 1,048,576-character limit. The same review's gate reported unavailable counts despite a pytest summary with subtests. Replay omitted SUBFAIL and could report a touched test as passing against the base after a subtest failed.

### Target Users
Autopilot operators and reviewers using the ported review workflows.

### Success Metrics
Oversized prompts reach Codex by file reference. Review context shows parsed gate counts, and replay credits an observed subtest failure to the correct test.

## Functional Decomposition

### Capability: Review dispatch and evidence

#### Feature: Bounded Codex review input
- **Description**: Dispatch the assigned Codex review with the full prompt available to read.
- **Inputs**: The rendered prompt and the review's existing model, sandbox and output settings.
- **Outputs**: A Codex dispatch and its inline or file route in the review metadata.
- **Behavior**: Check the complete outgoing prompt in characters. Above 1,048,576 characters, keep the full prompt under the review scratch root and send a short instruction with its absolute path. Use the same read-only review permissions and require reading the complete file. Keep the existing inline path for prompts within the limit. Apply the limit to every Codex review launch that can inline a prompt, including retries. Keep the lens, model and provider selection rules.

#### Feature: Pytest subtest evidence
- **Description**: Parse final gate counts and attribute replay failures to the touched tests.
- **Inputs**: Captured gate output, the process exit code and pytest replay output.
- **Outputs**: The existing verification summary fields, the review's Test gate text and the replay verdicts.
- **Behavior**: The last complete legacy or pytest summary wins. Keep passed and skipped as top-level test counts. Fold pytest failed, errors and subtests failed into failed, and use the process exit for pytest. Accept subtests passed without adding it to passed. Keep no-tests or truncated summaries unavailable and preserve existing reuse guards. In replay, attribute SUBFAIL to its parent node ID and give it priority over PASSED for that node. Keep parameterized nodes separate and the existing display names.

## Structural Decomposition

### Repository Structure

```text
plugins/autopilot/skills/use-codex/scripts/codex-run.sh
plugins/autopilot/skills/review-work-completion/SKILL.md
plugins/autopilot/skills/review-work-completion/references/retry-policy.md
plugins/autopilot/scripts/verification.py
plugins/autopilot/scripts/replay_tests_against_base.py
plugins/autopilot/scripts/review_stage.py
plugins/autopilot/CHANGELOG.md
tests/autopilot/test_review_input_regressions.py
tests/autopilot/test_verification.py
tests/autopilot/test_review_helpers.py
tools/autopilot/source-map.json
```

### Module: Review dispatch
- **Maps to capability**: Review dispatch and evidence.
- **Responsibility**: Bound native Codex input on the AP 00015 shell route and the AP 00016 full-review binding.
- **Exports**: The existing Codex review command with recorded prompt transport.
- New symbols: `plugins/autopilot/skills/use-codex/scripts/codex-run.sh`, `tests/autopilot/test_review_input_regressions.py`

### Module: Gate and replay evidence
- **Maps to capability**: Review dispatch and evidence.
- **Responsibility**: Share summary parsing through `verification.py`. Correct the AP 00016 replay replacement at its actual binding. The file tree names the candidate replay helper path if AP 00016 delegates to a package-local parser.
- **Exports**: `_parse_summary`, the Test gate block rendered by `stage_review`, and replay verdicts.
- New symbols: `plugins/autopilot/scripts/replay_tests_against_base.py`

## Dependency Graph

### Foundation Layer (Phase 0)
- **AP 00015 and AP 00016**: AP 00015 plans `codex-run.sh` and keeps the existing local review-stage helper. The source map marks the full-review launcher and replay regressions as replacements assigned to AP 00016.

### Core Layer (Phase 1)
- **Review dispatch**: Depends on the ported review runner and full-review binding.
- **Gate and replay evidence**: Depends on the ported verification and replay bindings. Keep the existing record and review-stage ownership boundaries.

### Integration Layer (Phase 2)
- **Review fixtures and source-map evidence**: Depend on review dispatch and gate/replay evidence.

## Implementation Phases

### Phase 0: Foundation
**Goal**: Locate the active paths and capture both failures.

**Tasks**:
- [ ] Recheck the entry points and reproduce each gap (depends on: AP 00015 and AP 00016). Acceptance: focused regressions fail on the active paths before edits. If a replacement already passes a regression, record that evidence and skip the redundant fix. If a mapped path moved, update the plan's path before editing. If an owner withheld a route, report that missing prerequisite without reviving an obsolete launcher.

**Exit Criteria**: The plan identifies the active Codex, verification and replay paths against the landed port.

### Phase 1: Core
**Goal**: Bound review input and preserve subtest evidence.

**Tasks**:
- [ ] Bound Codex input and record the transport (depends on: Phase 0). Acceptance: codex_review_input_limit captures fake Codex argv and stdin for the normal and retry paths. Cover the limit and an oversized multibyte prompt. File mode preserves the full contents under scratch, passes only the short reference to Codex and retains read-only permissions. Inline mode preserves the existing small prompt.
- [ ] Parse pytest summaries in the shared verifier and consume the resulting counts in review staging (depends on: Phase 0). Acceptance: pytest_subtest_gate_counts covers the AP 00014 green summary, a red subtest summary, process exit, the last complete summary, and unchanged legacy, missing and truncated inputs. review_context_uses_gate_counts checks the rendered Test gate block.
- [ ] Honor SUBFAIL in replay (depends on: Phase 0). Acceptance: replay_subfail_precedes_pass reports a touched base test with SUBFAIL as failed, even when PASSED also appears for that node. A different passing parameter remains eligible for the existing passing diagnostic.

**Exit Criteria**: The focused regressions pass through the review entry points.

### Phase 2: Integration
**Goal**: Record the port's behavior and regression evidence.

**Tasks**:
- [ ] Record the fixes in the changelog and reconcile the affected source-map rows and their evidence (depends on: Phase 1). Acceptance: the source-map tests retain the delivery owners and map the focused regressions to the active paths.

**Exit Criteria**: `AUTOPILOT_SOURCE_ROOT=~/git/src/github.com/buvis/claude-autopilot uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q` and `python3 scripts/validate.py` pass.

## Test Strategy

### Critical Scenarios
- **Happy path**: A normal review retains inline Codex input and its existing Test gate behavior for legacy output.
- **Edge case**: The recorded AP 00014 summary, `2281 passed, 1 skipped, 1 xfailed, 49068 subtests passed in 730.65s (0:12:10)`, produces 2281 passed, 0 failed and 1 skipped. The repository test requirements select pytest 8, so retain the observed line as a fixture.
- **Error case**: A subtest failure keeps the gate red and keeps the affected replay node out of passing diagnostics.

## Risks

- The review file route needs a readable scratch file. Keep it in the existing isolated review workspace and keep prompt contents out of metadata.
- This PRD changes the port only. Publication, live installation, hook activation and real host certification stay outside its scope.
