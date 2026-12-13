---
default_model: sonnet
model_tier_rationale: transcription only - exact section text given and prose pins fail loudly; the one edit to an existing test file (a digest re-pin) is named in its task
design: skip
eligibility: ls docs/dev/project-management/prds/done/00020-* # link-ok: lifecycle output; 00020 re-seals the same delivery pins
---

# Split-hygiene step keeps a name that another file imports

Source: `docs/dev/project-management/intake/processed/00144-autopilot-split-hygiene-imported-names/discovery.md`. The discovery review was skipped on purpose by the follow-up skill.
Scope: repo

## Problem

Step 5.65 of the work skill runs a split-hygiene check on the test files of a task. The check reports a module-level name as `UNUSED` when nothing in the same file reads it. A shared test support module holds names that other test files import, so the report is false for them. On 2026-12-13 the host checker reported the constant PRD_SCOPE of the support module `tests/autopilot/controller_review_support.py`, while `tests/autopilot/test_controller_review.py` imports that name (both files come with PRD 00020 and are not on master before it lands). The step then sends a fix agent that can only delete, and the deletion breaks the importer. The checker is a host tool from the frozen repository `buvis/claude-autopilot`, so the package cannot repair the checker. The package owns the step text in `plugins/autopilot/skills/work/references/style-gate.md`, and that text has the same rule for the route without a checker.

## Solution

Add an importer check to the step text. It runs on each `UNUSED` line before the outcome ladder reads the result, for the checker route and for the reading route. A line whose name another Python file imports leaves the list. The lines that stay decide the outcome. The record of the change follows PRD 00122: the source map records the adapted section with its reason, and the changelog gets one line.

Text block A, the new section. It goes into `style-gate.md` directly before the heading `## Split-hygiene outcome ladder`. Its heading line is `## Split-hygiene importer check`. Its body is the four paragraphs below, verbatim, each paragraph on one line, with one blank line between paragraphs:

```markdown
Runs on every `UNUSED` line before § Split-hygiene outcome ladder reads the result, on both routes: the host's checker and the reading check. Both look for a read in the reported file only, so a name that another file imports is reported falsely, and the deletion-only fix would break that importer.

For each `UNUSED` line, take the reported name, and take the stem of the reported file as the module name. Search every other Python file of the repository, with `rg` or by reading. A file is an importer when both hold: a line that starts with `import` or `from`, after any indent, holds the module name as a whole word, and the file holds the reported name as a whole word. A file with a star import of the module is an importer of every name.

A line with an importer is a false report: remove it, and name the removed line and the first importer found (`<path>:<line>` of its import line) in the task's evidence. `SHADOWED` lines are never removed here.

The lines that stay decide the outcome: none left counts as exit 0, and one or more count as exit 1 with only those lines in the fix dispatch. When the search cannot run, take the exit 2 row: record `split_hygiene: failed:importer search unavailable` and do NOT dispatch Ivan.
```

The section holds no example from this repository, because the package runs in other projects.

Text block B, one new line. It goes directly below the heading `## Split-hygiene outcome ladder`, before the first bullet, with one blank line on each side:

```markdown
Apply § Split-hygiene importer check to the reported lines first: the lines that stay decide which row applies.
```

Text block C, the changelog line under `## [Unreleased]`, `### Fixed`:

```markdown
- **autopilot**: The split-hygiene step of the work skill no longer treats a test name as unused when another file imports it, so its delete-only fix cannot break that importer.
```

## Requirements

### Must have
- The step removes an `UNUSED` line when another Python file of the repository imports the reported name, before any fix dispatch.
- With no line left, the step records `split_hygiene: clean` and dispatches no fix.
- With lines left, the fix dispatch gets those lines only.
- The rule applies to the checker route and to the reading route.
- `SHADOWED` lines, the `conftest.py` exclusion and the set of `split_hygiene` values in `plugins/autopilot/skills/work/references/attempt-logging.md` do not change. The new failure text uses the existing `failed:<detail>` form.
- A search that cannot run never removes a line and never starts a fix dispatch.
- The delivery pins agree with the final package bytes.

### Nice to have
- The task evidence names each removed line and its importer. Text block A already states this.

## Implementation

### Module: Step text
- **Location**: `plugins/autopilot/skills/work/references/style-gate.md`
- **Responsibility**: Holds the new section (text block A) and the ladder line (text block B). No other line of the file changes.
- **Exports**: the section `## Split-hygiene importer check`

### Module: Prose pins
- **Location**: `tests/autopilot/test_procedures_work_refs.py`
- **Responsibility**: Pins the importer rule with the existing scan `kept_rule_errors`, so a later edit that removes the rule turns a test red.
- **Exports**: `IMPORTER_RULES`, `test_split_hygiene_never_deletes_a_name_another_file_imports`
- **New symbols**: `IMPORTER_RULES`, `test_split_hygiene_never_deletes_a_name_another_file_imports`

### Module: Delivery pins
- **Location**: `plugins/autopilot/CHANGELOG.md`, `tools/autopilot/source-map.json`, `docs/dev/project-management/autopilot/reports/00015-procedure-delivery-receipts.json`, `tests/autopilot/test_helper_provenance_real.py`
- **Responsibility**: Records the change and binds the receipts to the new bytes. The 00015 receipt lists `style-gate.md` and `CHANGELOG.md` in `paths`, so a change to either file needs a re-seal.
- **Exports**: none

### Dependencies
- Step text: No dependencies (foundation)
- Prose pins: Depends on [Step text]
- Delivery pins: Depends on [Step text, Prose pins]. The re-seal closes the PRD.

## Tasks

### Phase 0: Foundation
- [ ] Add `IMPORTER_RULES` and `test_split_hygiene_never_deletes_a_name_another_file_imports` to `tests/autopilot/test_procedures_work_refs.py`, directly below `test_reference_keeps_its_semantic_rules_unmarked_in_their_sections`. The test asserts `kept_rule_errors(SKILLS / "work/references/style-gate.md", IMPORTER_RULES) == []`. `IMPORTER_RULES` is a tuple of five pairs: `("## Split-hygiene importer check", "A line with an importer is a false report")`, `("## Split-hygiene importer check", "on both routes: the host's checker and the reading check")`, `("## Split-hygiene importer check", "`SHADOWED` lines are never removed here")`, `("## Split-hygiene importer check", "`split_hygiene: failed:importer search unavailable` and do NOT dispatch Ivan")`, `("## Split-hygiene outcome ladder", "Apply § Split-hygiene importer check to the reported lines first")`. - Acceptance: before the next task, `python -m pytest tests/autopilot/test_procedures_work_refs.py -k never_deletes_a_name -q` fails with five `lost:` entries.
- [ ] Insert text block A and text block B into `plugins/autopilot/skills/work/references/style-gate.md` at the places that Solution gives. Premise: `rg -c "^## Split-hygiene outcome ladder" plugins/autopilot/skills/work/references/style-gate.md` prints 1 and `rg -c "^## Split-hygiene importer check"` on the same file finds nothing. Check the premise at execution. If it fails, change nothing and report. (depends on: the task above) - Acceptance: `python -m pytest tests/autopilot/test_procedures_work_refs.py -q` passes, with the new test and with `test_adapted_reference_keeps_its_headings_and_most_base_lines_verbatim_and_unmarked` and `test_local_sections_stay_unmarked_and_name_their_role_or_gate`.

### Phase 1: Core
- [ ] Add text block C to `plugins/autopilot/CHANGELOG.md`. Record the new section in `tools/autopilot/source-map.json` the way the map records every adapted section of a source asset, with the reason "package-side importer check; the source step has none". (depends on: Phase 0) - Acceptance: `python -m pytest tests/autopilot/test_provenance.py tests/autopilot/test_inventory.py tests/autopilot/test_resource_closure.py -q` passes.
- [ ] Re-seal the delivery pins: commit the changes above, re-run each `tasks[].command` in `docs/dev/project-management/autopilot/reports/00015-procedure-delivery-receipts.json` and write its counts, exit code and duration, set its `package_revision` to that commit, then run `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json`. (guess: the 00015 receipt takes the procedure that PRD 00113 gives for the 00018 receipt.) Change a digest constant in `tests/autopilot/test_helper_provenance_real.py` only when the pin test names it as stale after the map refresh, change no assertion, and name each changed constant in the commit message. Premise: `rg -c "skills/work/references/style-gate.md" docs/dev/project-management/autopilot/reports/00015-procedure-delivery-receipts.json` prints 1. If it prints nothing, a later receipt owns the file: re-seal that receipt by the same steps and report it. (depends on: the task above) - Acceptance: `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json --check` exits 0; `python -m pytest tests/autopilot/test_helper_map_procedure.py tests/autopilot/test_helper_provenance_real.py tests/autopilot/test_package.py -q` passes after the commit (`test_package.py` reads `git archive HEAD`, so it sees only committed bytes).

## Success Criteria

- `test_split_hygiene_never_deletes_a_name_another_file_imports` passes, and fails when text block A or text block B is removed.
- The pin tests of the re-seal task pass on the committed bytes.
- Exit gate, once, after the last task: `python3 scripts/validate.py` exits 0, `python3 -m unittest discover -s scripts` passes, and `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q` exits 0.
