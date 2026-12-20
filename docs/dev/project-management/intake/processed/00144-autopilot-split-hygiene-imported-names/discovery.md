# Discovery: Split-hygiene step keeps a name that another file imports

## Classification
Depth: standard | Date: 2026-12-13

Source: `idea.md` beside this file.

## Problem
The split-hygiene check of the work skill reports a module-level name as unused when no code in the same file reads it. A shared test support module holds names that other test files import, so the check reports them falsely. On 2026-12-13 it reported `PRD_SCOPE` in `tests/autopilot/controller_review_support.py:171`, while `tests/autopilot/test_controller_review.py:452` imports that name. The step then sends a fix agent that can only delete, and the deletion breaks the importer. Only an operator who reads the report can stop it.

## Requirements

### Must have
- Before the outcome ladder acts on an `UNUSED` line, the step searches the other Python files in the test paths for an importer of the reported name.
- An importer is a file, other than the reported one, that imports the name from the reported module (`from <module> import <name>`), or that imports the whole module (`import <module>` or `from <module> import *`). The module matches when its last segment is the stem of the reported file.
- A line with an importer is a false report. It leaves the list before any dispatch.
- When no line stays, the step records `split_hygiene: clean` and dispatches no fix.
- When lines stay, the fix dispatch gets those lines only, and its file list names only the files of those lines.
- The rule applies to both routes: the host checker `check_split_hygiene.py` and the reading check of a host without that checker.
- `SHADOWED` lines are not changed by this rule.

### Nice to have
- The task evidence names each removed line and the importer that removed it.

### Out of scope
- A change to `check_split_hygiene.py`. It is the checker of the host, and its source repository `buvis/claude-autopilot` is frozen.
- A checker script inside the `autopilot` package.
- The shadowed-assignment rule and the style-limit gate.
- The existing `conftest.py` exclusion. It stays.

## Constraints
- The text stays host-neutral, as AP 00015 wrote it: a host without the helper does the same step by reading.
- The set of `split_hygiene` values in `attempt-logging.md` does not change.
- The search uses tools the step already uses (`rg` or reading). No new dependency.
- The change edits package bytes. The delivery receipts and `tools/autopilot/source-map.json` need the re-seal that the repository uses, and `plugins/autopilot/CHANGELOG.md` gets a `Fixed` line.

## Codebase Context
- **Relevant code** (master): `plugins/autopilot/skills/work/references/style-gate.md`, sections "Split hygiene", "Split-hygiene outcome ladder" and "Split-hygiene fix dispatch"; `plugins/autopilot/skills/work/SKILL.md:529` (the step 5.65 summary line); `plugins/autopilot/skills/work/references/attempt-logging.md:73` (the `split_hygiene` values).
- **Host checker** (reference only, not in this repository): `skills/work/scripts/check_split_hygiene.py` of the installed autopilot 0.10.0. `unused_bindings` builds the set of loaded names from one file and skips `conftest.py`.
- **Conventions**: prose pins live in `tests/autopilot/test_procedures_work_refs.py` (lines 67 to 84 pin strings of `style-gate.md`). `tests/autopilot/frozen_edges.txt` lists the reference edges of the source text. The port inventory `tools/autopilot/source-inventory.json` holds the rows BEH-532, BEH-533, BEH-534 and UTIL-016 for this step.
- **Integration points**: the exit 1 branch of the outcome ladder, and the fix file list `docs/dev/tmp/ivan-<task-id>-hygiene-files.txt`.

## Success Criteria
- A prose test in `tests/autopilot/test_procedures_work_refs.py` pins the importer rule in "Split-hygiene outcome ladder". The test fails when the rule text is removed.
- A second pin proves that the rule also sits in the reading route of "Split hygiene".
- The repository checks pass: `python3 scripts/validate.py`, `python3 -m unittest discover -s scripts`, and the pytest gate of `tests/autopilot`.

## Risks
- **The port differs from the source procedure (BEH-533)**: record the difference where the port records its deliberate changes. The PRD must name that place.
- **A loose match hides a dead name**: a name that counts as imported is not reported. This is the safe direction, because no gate depends on this check and a `failed:` value never blocks a task.
- **Cost**: one search per `UNUSED` line, in the test paths only.

## Open Questions
- Where does the port record a deliberate difference from the source procedure: in the inventory row of BEH-533, or only in the reference file?
- Does the importer search cover the test paths only, or the whole repository? Proposed: the test paths, because only test code imports a test support module.

## Discovery Log

No question was asked. The follow-up skill started this run, and the context answers each standard question.

### Q1: What triggers this need?
**Answer** (inferred): a specific pain point. Task 18 of PRD 00020 hit the false report on 2026-12-13.

### Q2: What is explicitly out of scope?
**Answer** (inferred): the host checker itself, a checker inside the package, the shadowed rule and the style-limit gate. AP 00015 decided that the checker is a host tool.

### Q3: How will you know this works?
**Answer** (inferred): a behavioral test. Prose pins in `tests/autopilot/test_procedures_work_refs.py`, as for the other rules of this file.

### Q4: Which existing components does this touch?
**Answer** (from the scan): `style-gate.md`, the step 5.65 line of `work/SKILL.md`, the prose pin test, the delivery pins and the changelog.

### Q5: Any hard constraints?
**Answer** (inferred): host-neutral text, the same `split_hygiene` values, no new dependency.

### Q6: When does this need to land?
**Answer** (inferred): no rush. A `failed:` value never blocks a task, and no PRD waits for this one.

### Approach (decided by the agent, reversible)
- Chosen: a guard in the skill text that removes an `UNUSED` line when another file imports the name. It covers both routes and needs no script in the package.
- Rejected: ship a repaired checker in the package. AP 00015 made the checker a host tool, and a script adds tests, an inventory change and more package bytes.
- Rejected: skip each file that is not named as a test module, as for `conftest.py`. It misses a constant that one test file imports from another, and it hides dead names in support modules.
