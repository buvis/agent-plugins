---
default_model: sonnet
model_tier_rationale: transcription - both text edits and every test assertion are given word for word; the delivery-map task has no exact text, so design owns it and the full test run is its gate.
---
# Review skill calls the consensus workflow by name; solo lane names the orchestrator model

Source: session of 2026-12-13 in a gems worktree (PRD 00253, solo lane, installed plugin 0.10.0). No discovery doc; the user decided both items in the follow-up walkthrough of that session.

## Problem

Two procedure texts give a wrong result in a session that runs outside the host's configuration directory.

First, the consensus workflow call. The `Workflow` tool refused a `scriptPath` to the workflow file in the user's configuration directory: "scriptPath must be a script path this tool returned, or a file you can already read". The file is outside the worktree, so the review ran with one reviewer instead of the fan-out. In the same session a call by the name `review-fanout` with empty args resolved and stopped at the script's own `INVALID_ARGS` check, with zero agents. The fast-track skill already calls by name since commit 7d0ceda6, and the solo lane follows the fast-track rule. The review skill still tells the session to call by path, and it defines a fallback only for an absent file, not for a refused call:

- plugins/autopilot/skills/review-work-completion/SKILL.md:381-390

Second, the solo lane's attempt record. Step 6 of the runbook writes the value of `state.session_model` (default `sonnet`) as the attempt's `model`:

- plugins/autopilot/skills/run-autopilot/references/lane-solo.md:75

That field is the model the loop asks for. The session above ran on Fable, and its two ledger rows say `sonnet`. The same wrong label appears after a promotion signal. But `model` cannot simply carry the truth: the review gate reads the last attempt's `model` to pick the next rework tier, and `opus` or `fable` there means "escalation exhausted" and parks the PRD:

- plugins/autopilot/skills/run-autopilot/references/phase-review.md:255-261

## Solution

Make the review skill call the workflow the way fast-track does, by name, and treat a refused call as an absent workflow file, so the existing fallback applies. In the solo runbook, keep `model` as the ladder tier and add one attempt field, `orchestrator_model`, that names the model the session really runs on. Both changes are procedure text plus the tests that pin it. The controller's attempt record stores only `implementor` and `outcome` today (plugins/autopilot/controller/autopilot_state/tasks.py:104-110); storing `model` and `orchestrator_model` belongs to the port of the attempt record and is out of scope here.

## Requirements

### Must have

- The review skill's "Alice on the workflow engine" block calls the workflow by name. Replace the fenced call and the sentence after it (lines 381-388 today) with exactly:

  ````
  ```
  Workflow tool:
    name: review-fanout
    args: { ... }
  ```

  Call the workflow by its name, as the fast-track skill does. The `Workflow` tool refuses a script path outside the working directory, and the workflow file is outside every project but the host's configuration directory. A call that the tool refuses, or a name that it does not know, counts as an absent workflow file (next paragraph).
  ````

  The file then holds no line with the word `scriptPath`, and the text `name: review-fanout` one time.
- Step 6 of the solo runbook writes this attempt record (one line, replaces line 75 today):

  ```json
  {"attempt": 1, "model": "<state.session_model or \"sonnet\">", "orchestrator_model": "<the model this session runs on>", "outcome": "completed", "review_cycle": null, "cause": null, "implementor": "orchestrator", "preflight_outcome": null, "pipeline": "solo"}
  ```

  and this paragraph follows the JSON block, before the paragraph that starts with "`orchestrator` is the existing no-dispatch value":

  ```
  `model` stays the tier the loop asks for: the review gate reads it to pick the
  next rework tier (`references/phase-review.md` Phase 6), so it cannot carry
  the truth about this session. `orchestrator_model` carries it: the model this
  session runs on, as its tier word (`haiku`, `sonnet`, `opus` or `fable`) or,
  for another provider's model, the model id. The two differ in an attended
  session and after a promotion signal.
  ```

  The model id for another provider's model is the id as the host shows it to the session (guess).
- The `tasks[].attempts` row of the state schema lists the field: add `"orchestrator_model"?: string` to the record signature, after `"model": string`, and append this sentence to the row: "**Orchestrator model:** `orchestrator_model` (string?; the model the editing session itself ran on, written by the solo lane beside `implementor: "orchestrator"`; `model` stays the ladder tier. Absent on attempts written before this field existed)."
- Premise for each text edit, checked again at execution: `rg -c scriptPath plugins/autopilot/skills/review-work-completion/SKILL.md` prints 2, and `rg -c orchestrator_model plugins/autopilot/skills` prints nothing. A failed premise means that another change already touched the text: skip that edit and report it, never force it.

### Nice to have

- None.

## Implementation

### Module: review skill text
- **Location**: `plugins/autopilot/skills/review-work-completion/SKILL.md`
- **Responsibility**: The procedure a review session follows to start the consensus workflow.
- **Exports**: none (procedure text).

### Module: solo runbook text
- **Location**: `plugins/autopilot/skills/run-autopilot/references/lane-solo.md`, `plugins/autopilot/skills/run-autopilot/references/state-schema.md`
- **Responsibility**: The attempt record a solo session writes, and the schema row that defines it.
- **Exports**: the attempt field below.
- **New symbols**: `orchestrator_model`

### Module: procedure tests
- **Location**: `tests/autopilot/test_procedures_fast_track.py`, `tests/autopilot/test_procedures_review.py`, `tests/autopilot/test_procedures_run_autopilot_refs.py`
- **Responsibility**: Pin both texts, so a later edit that brings back the path call or drops the field goes red.
- **Exports**: the tests below.
- **New symbols**: `test_review_skill_treats_a_refused_workflow_call_as_an_absent_workflow_file`, `test_solo_attempt_record_keeps_the_ladder_tier_and_names_the_orchestrator_model`, `test_state_schema_lists_the_orchestrator_model_of_an_attempt`

### Module: delivery records
- **Location**: `tools/autopilot/source-map.json`, `plugins/autopilot/CHANGELOG.md`
- **Responsibility**: Record the three text changes as adaptations of the source assets, and tell the user what changed.
- **Exports**: none.

### Dependencies
- procedure tests: No dependencies (foundation). They are red until the text changes.
- review skill text: Depends on [procedure tests].
- solo runbook text: Depends on [procedure tests].
- delivery records: Depends on [review skill text, solo runbook text].

## Tasks

### Phase 0: Foundation
- [ ] In `tests/autopilot/test_procedures_fast_track.py`, widen the parameters of `test_consensus_workflow_is_called_by_name_never_by_script_path` from `DISPATCH_FILES` to `(*DISPATCH_FILES, "review-work-completion/SKILL.md")`. Change nothing else in that file; `DISPATCH_FILES` itself stays as it is, because other tests read it. - Acceptance: `python -m pytest tests/autopilot/test_procedures_fast_track.py -k called_by_name_never_by_script_path -q` fails only on the new parameter, with `SKILL.md: 2 lines name scriptPath`.
- [ ] Add `test_review_skill_treats_a_refused_workflow_call_as_an_absent_workflow_file` to `tests/autopilot/test_procedures_review.py`. It reads the review skill, joins wrapped lines with one space, and asserts that the sentence "A call that the tool refuses, or a name that it does not know, counts as an absent workflow file (next paragraph)." occurs one time. - Acceptance: `python -m pytest tests/autopilot/test_procedures_review.py -k refused_workflow_call -q` fails with a count of 0.
- [ ] Add `test_solo_attempt_record_keeps_the_ladder_tier_and_names_the_orchestrator_model` and `test_state_schema_lists_the_orchestrator_model_of_an_attempt` to `tests/autopilot/test_procedures_run_autopilot_refs.py`. The first asserts that one line of the solo runbook holds both `"model": "<state.session_model or \"sonnet\">"` and `"orchestrator_model": "<the model this session runs on>"`, and that the text "`orchestrator_model` carries it: the model this" occurs one time. The second asserts that the `tasks[].attempts` row of the state schema holds `"model": string, "orchestrator_model"?: string` and the text "**Orchestrator model:** `orchestrator_model` (string?;". - Acceptance: `python -m pytest tests/autopilot/test_procedures_run_autopilot_refs.py -k orchestrator_model -q` fails on both tests.

### Phase 1: Core
- [ ] Check the premise, then edit the review skill as "Must have" gives it (depends on: Phase 0) - Acceptance: `python -m pytest tests/autopilot/test_procedures_fast_track.py tests/autopilot/test_procedures_review.py -k "called_by_name_never_by_script_path or refused_workflow_call" -q` passes.
- [ ] Check the premise, then edit the solo runbook and the state schema row as "Must have" gives them (depends on: Phase 0) - Acceptance: `python -m pytest tests/autopilot/test_procedures_run_autopilot_refs.py -k orchestrator_model -q` passes.
- [ ] Record the three text changes in `tools/autopilot/source-map.json` the way the map records every adapted section of a source asset (each adaptation carries a stated reason), and add one line under Unreleased, Fixed in `plugins/autopilot/CHANGELOG.md`: "**autopilot**: The review skill calls the consensus workflow by name, and a refused call falls back as an absent workflow does. The solo lane's attempt record keeps the ladder tier in `model` and names the session's real model in `orchestrator_model`." (depends on: the two tasks above) - Acceptance: `python -m pytest tests/autopilot/test_provenance.py tests/autopilot/test_inventory.py tests/autopilot/test_resource_closure.py -q` passes.

**Exit Criteria**: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q` and `python3 scripts/validate.py` pass.

## Success Criteria

- `test_consensus_workflow_is_called_by_name_never_by_script_path` passes for the review skill as well as for the two fast-track files.
- `test_review_skill_treats_a_refused_workflow_call_as_an_absent_workflow_file`, `test_solo_attempt_record_keeps_the_ladder_tier_and_names_the_orchestrator_model` and `test_state_schema_lists_the_orchestrator_model_of_an_attempt` pass.
- No existing test in `tests/autopilot` is edited beyond the one parameter list in Phase 0.
