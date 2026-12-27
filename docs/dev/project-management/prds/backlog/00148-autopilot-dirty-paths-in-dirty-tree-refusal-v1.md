---
design: skip
default_model: sonnet
model_tier_rationale: transcription - the code expression, each text and each test assertion is given, and the expected values were measured; the classifier can still raise the re-seal task.
---
# Dirty paths in the dirty-tree refusal of the verify call

Source: `docs/dev/project-management/intake/processed/00148-dirty-paths-in-dirty-tree-refusal/discovery.md`
Scope: repo

## Overview

### Problem Statement
`python3 plugins/autopilot/scripts/autopilot.py --verify ...` refuses a dirty work tree with `{"schema_version": 1, "ok": false, "error": "dirty-tree"}`. The helper knows the paths that block the run and drops them: `plugins/autopilot/scripts/verification.py:508-509` reads only the flag that `_dirty_check` returns. An agent must then run `git status --short --untracked-files=all` and `git ls-files -v` to find the paths. The second command is easy to forget, and only it shows the index entries that `git status` hides. Review 4 of PRD 00015 (row R13) found this. PR #41 changed the text only.

### Target Users
An agent in the `work` or `review-work-completion` skill, on a tree that holds edits it must not touch. It needs the dirty paths to report an uncertified run or to clean its own dirt.

### Success Metrics
- The four tests in `tests/autopilot/test_verify_dirty_paths.py` pass.
- `test_a_symlink_target_modified_before_the_run_is_never_reusable_evidence` and `test_the_uncertified_run_says_where_the_dirty_paths_of_a_refusal_come_from` pass with their new assertions.
- `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json --check` and `python3 tools/autopilot/export-controller-contract.py --check` exit 0 on the committed bytes.

Decisions on the open questions of the discovery document:
- This is its own PRD. Backlog PRD 00021 ports the controller-run gate and hold PRD 00096 covers the skill call sites. Neither names the dirty paths, and this change needs neither.
- The list has no cap. The run record already prints the same list without a cap (`"dirty_paths": dirty_paths` at `plugins/autopilot/scripts/verification.py:286`).
- The re-seal covers the three chained receipts, the source map and its pin (Phase 2). The 00013 helper receipt is a frozen historical file: commit `7d873016` re-sealed after the last change of `verification.py` and did not touch it.

## Functional Decomposition

### Capability: Refusal with dirty paths
The `dirty-tree` refusal of the verify call names the paths that block the run.

#### Feature: List the dirty paths in the refusal
- **Description**: The `dirty-tree` refusal of `run_verification` carries the field `dirty_paths`.
- **Inputs**: The pair `(dirty, dirty_paths)` that `_dirty_check(root, excluded)` returns in `_verify_in_context`.
- **Outputs**: `{"schema_version": 1, "ok": false, "error": "dirty-tree", "dirty_paths": [...]}`. The list holds the sorted paths outside the store, relative to the top of the work tree. It is empty when the git probe failed.
- **Behavior**: Replace the two lines at `plugins/autopilot/scripts/verification.py:508-509` (the `_dirty_check` call and its return) with the block below. Change nothing else in the file. Every other refusal keeps its shape.
- The facade prints the report with `json.dumps`, so the refusal stays one line with exit code 1.

```python
    dirty, dirty_paths = _dirty_check(root, excluded)
    if dirty:
        return {
            "schema_version": 1,
            "ok": False,
            "error": "dirty-tree",
            "dirty_paths": dirty_paths,
        }
```

#### Feature: Texts name the new field
- **Description**: The packaged texts say that the refusal lists the paths, and keep the two git commands for an empty list.
- **Inputs**: Three text files, with the exact replacements below.
- **Outputs**: Changed text inside existing lines. No line is added or removed, except one new changelog entry.
- **Behavior**:
  1. `plugins/autopilot/skills/work/references/final-verification.md`, in the bullet "Uncertified run": replace ``(a refusal before the run carries only `error`: list the paths with`` by ``(the refusal lists them in `dirty_paths`; when that list is empty the git probe failed, so list the paths with``. The rest of the line stays.
  2. The same file, last paragraph of that section: replace `that made a run dirty. Read it` by ``that made a run dirty, and a `dirty-tree` refusal before the run carries the same field. Read it``.
  3. `plugins/autopilot/README.md`, paragraph on `--verify`: replace `Edits to tracked files still refuse the record.` by ``Edits to tracked files still refuse the record. In every mode a `dirty-tree` refusal lists the paths that block the run in `dirty_paths`; the list is empty when the git probe itself failed.``
  4. `plugins/autopilot/CHANGELOG.md`: add below `### Changed` of `## [Unreleased]` the entry ``- **autopilot**: A `dirty-tree` refusal of `--verify` now lists the paths that block the run in `dirty_paths`. Before, an agent had to find them with two git commands.``
  5. The same file. Premise: the entry that starts with `` - **autopilot**: `work` says how to list the dirty paths of an uncertified run `` is below `## [Unreleased]`. Then replace its end ``, because a `dirty-tree` refusal before the run lists none.`` by `` when a `dirty-tree` refusal lists none.`` If a release moved the entry below a version heading, do not change it, and report that.

### Capability: Delivery evidence
The delivery receipts and the source map name the new package bytes.

#### Feature: Re-seal the delivery pins
- **Description**: Bind the three chained receipts and the source map to the commit that holds the final package bytes.
- **Inputs**: The commit of Phases 0 and 1, the three receipts, `tools/autopilot/update_helper_map.py`.
- **Outputs**: Changed JSON files and, when its value changes, the pin `OTHER_ASSETS_SHA`.
- **Behavior**: Two commits, as `7e42344c` and `34eabf08` did. A receipt must name a commit at which its own commands pass, and the commit of Phase 1 is not one: its seal is stale.
  1. Seal 1 names the commit of Phase 1 (call it C). In the 00018, 00014 and 00015 receipts set the top-level `package_revision` to the full id of C. Set `supersedes.artifact_sha256` of the 00014 receipt to the SHA-256 of the 00018 receipt file. Then set `supersedes.artifact_sha256` of the 00015 receipt to the SHA-256 of the 00014 receipt file. Run `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json`. Run each `tasks[].command` of the 00015 receipt and write `passed`, `failed`, `skipped`, `exit_code` and `duration_seconds` of each row. Run the map command again. If `test_unrelated_arrays_and_original_owners_stay_byte_semantic` then fails on `OTHER_ASSETS_SHA` only, set the pin to the digest that the test computes. Commit.
  2. Seal 2 names seal 1. Repeat the `package_revision` and `supersedes` edits with the id of seal 1, run the map command, re-pin `OTHER_ASSETS_SHA` if it changed, and commit.
  3. Do not change the `tasks` rows of the 00018 and 00014 receipts. The scope note in each of those two files (key historical_observations) says that they are kept observations. Do not edit `docs/dev/project-management/autopilot/reports/00013-helper-delivery-receipts.json`.

## Structural Decomposition

### Repository Structure

```text
plugins/autopilot/scripts/verification.py                         # the refusal carries dirty_paths
plugins/autopilot/skills/work/references/final-verification.md    # text: the refusal lists the paths
plugins/autopilot/README.md                                       # text: the verify paragraph
plugins/autopilot/CHANGELOG.md                                    # Changed entry, reworded Fixed entry
tests/autopilot/test_verify_dirty_paths.py                        # new tests
tests/autopilot/test_cycle1_boundaries_verify.py                  # whole-refusal assertion
tests/autopilot/test_procedures_review_c4.py                      # text pin
docs/dev/project-management/autopilot/reports/00018-v2-controller-delivery-receipts.json   # re-sealed pin
docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json         # re-sealed pin
docs/dev/project-management/autopilot/reports/00015-procedure-delivery-receipts.json       # re-sealed pin, new counts
tools/autopilot/source-map.json                                   # regenerated helper map
tests/autopilot/test_helper_provenance_real.py                    # OTHER_ASSETS_SHA, only if it changes
```

### Module: Verification helper
- **Maps to capability**: Refusal with dirty paths
- **Location**: `plugins/autopilot/scripts/verification.py`
- **Responsibility**: Return the dirty paths with the `dirty-tree` refusal.
- **Exports**:
  - `run_verification(...)` - unchanged signature. Its `dirty-tree` refusal gains `dirty_paths`.

### Module: Refusal tests
- **Maps to capability**: Refusal with dirty paths
- **Location**: `tests/autopilot/test_verify_dirty_paths.py`, `tests/autopilot/test_cycle1_boundaries_verify.py`
- **Responsibility**: Pin the new field through the library call and through the facade, and pin that another refusal has no such field.
- **Exports**: the four tests below.
- **New symbols**: `test_dirty_tree_refusal_lists_tracked_untracked_and_hidden_paths`, `test_facade_prints_the_dirty_tree_refusal_as_one_json_line`, `test_dirty_tree_refusal_after_a_failed_git_probe_has_an_empty_list`, `test_head_moved_refusal_keeps_its_shape`

### Module: Packaged texts
- **Maps to capability**: Refusal with dirty paths
- **Location**: `plugins/autopilot/skills/work/references/final-verification.md`, `plugins/autopilot/README.md`, `plugins/autopilot/CHANGELOG.md`, `tests/autopilot/test_procedures_review_c4.py`
- **Responsibility**: Say where the dirty paths come from, and pin that text.
- **Exports**: Text only.

### Module: Delivery pins
- **Maps to capability**: Delivery evidence
- **Location**: `docs/dev/project-management/autopilot/reports/00018-v2-controller-delivery-receipts.json`, `docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json`, `docs/dev/project-management/autopilot/reports/00015-procedure-delivery-receipts.json`, `tools/autopilot/source-map.json`, `tests/autopilot/test_helper_provenance_real.py`
- **Responsibility**: Name the new package bytes. The source map digests `verification.py` from its current bytes, and the 00015 receipt lists `final-verification.md`, `README.md` and `CHANGELOG.md`.
- **Exports**: Updated JSON files and one pin.

## Dependency Graph

### Foundation Layer (Phase 0)
No dependencies - built first.

- **Refusal tests**: the four new tests. Three fail until Phase 1.

### Core Layer (Phase 1)
- **Verification helper**: Depends on [Refusal tests].
- **Packaged texts**: Depends on [Verification helper].

### Integration Layer (Phase 2)
- **Delivery pins**: Depends on [Verification helper, Packaged texts]. The re-seal closes the PRD.

## Implementation Phases

In the commands below, the word PYTEST means `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest`.

### Phase 0: Tests first
**Goal**: Tests that fail on the old refusal.

**Tasks**:
- [ ] Add `tests/autopilot/test_verify_dirty_paths.py` (no deps). Import `World`, `git`, `library`, `make_world`, `one_json` and `run_cli` from `test_local_boundary`, and build the `world` fixture with `make_world(tmp_path.resolve())`, as `tests/autopilot/test_cycle1_boundaries_verify.py` does. Call the library as its `verify_call` does. The four tests:
  1. `test_dirty_tree_refusal_lists_tracked_untracked_and_hidden_paths`: commit a second tracked file `src/lib.py`. Then edit `src/app.py`, create `src/new.py`, and run `git update-index --skip-worktree src/lib.py`. Assert that the report equals `{"schema_version": 1, "ok": False, "error": "dirty-tree", "dirty_paths": ["src/app.py", "src/lib.py", "src/new.py"]}`, that the command did not start (its marker file is absent), and that no artifact and no log exist.
  2. `test_facade_prints_the_dirty_tree_refusal_as_one_json_line`: create the untracked file `src/a\nb.py` (a line break in the name). Run `--verify` through `run_cli`. Assert return code 1, `proc.stdout.count(b"\n") == 1`, and `one_json(proc) == {"schema_version": 1, "ok": False, "error": "dirty-tree", "dirty_paths": ["src/a\nb.py"]}`.
  3. `test_dirty_tree_refusal_after_a_failed_git_probe_has_an_empty_list`: on a clean tree, `monkeypatch.setattr(library("verification"), "_dirty_check", lambda root, excluded: (True, []))`. Assert that the report equals `{"schema_version": 1, "ok": False, "error": "dirty-tree", "dirty_paths": []}`.
  4. `test_head_moved_refusal_keeps_its_shape`: on a clean tree, call with `head_sha="0" * 40`. Assert that the report equals `{"schema_version": 1, "ok": False, "error": "head-moved"}`.
  - Acceptance: `PYTEST tests/autopilot/test_verify_dirty_paths.py -q -p no:cacheprovider` exits 1 with `3 failed, 1 passed`. The three failures are the `dirty-tree` tests.

**Exit Criteria**: The new file is committed, and its three `dirty-tree` tests fail for the missing field only.

### Phase 1: Refusal and texts
**Goal**: The refusal lists the paths, and the texts say so.

**Tasks**:
- [ ] Apply the code block of "List the dirty paths in the refusal" (depends on: Phase 0). In `tests/autopilot/test_cycle1_boundaries_verify.py`, premise: `rg -c '"error": "dirty-tree"\}' tests/autopilot/test_cycle1_boundaries_verify.py` prints `1`. Change that one assertion to `assert report == {"schema_version": 1, "ok": False, "error": "dirty-tree", "dirty_paths": ["src/notes-link.md"]}`. If the count is not 1, change nothing in that file and report it. - Acceptance: `PYTEST tests/autopilot/test_verify_dirty_paths.py tests/autopilot/test_cycle1_boundaries_verify.py tests/autopilot/test_verification.py tests/autopilot/test_verify_bare_worktree.py tests/autopilot/test_helper_recovery_v2_sinks.py tests/autopilot/test_local_boundary_verify.py -q -p no:cacheprovider` passes.
- [ ] Apply text replacements 1 and 2 of "Texts name the new field" to `plugins/autopilot/skills/work/references/final-verification.md` (depends on: the task above). In `tests/autopilot/test_procedures_review_c4.py`, add to `test_the_uncertified_run_says_where_the_dirty_paths_of_a_refusal_come_from` the line ``assert "the refusal lists them in `dirty_paths`" in bullet.group(1)`` and keep its two existing assertions. - Acceptance: `rg -c "carries only .error." plugins/autopilot/skills/work/references/final-verification.md` finds no match (exit 1), and `PYTEST tests/autopilot/test_procedures_review_c4.py tests/autopilot/test_procedures_work.py tests/autopilot/test_procedures_work_refs.py tests/autopilot/test_procedures_work_runtime.py -q -p no:cacheprovider` passes.
- [ ] Apply text replacements 3, 4 and 5 to `plugins/autopilot/README.md` and `plugins/autopilot/CHANGELOG.md` (depends on: the first task of this phase) - Acceptance: `rg -c "lists the paths that block the run in .dirty_paths." plugins/autopilot/README.md` prints `1` and the same search in `plugins/autopilot/CHANGELOG.md` prints `1`.

**Exit Criteria**: The four new tests pass, and `python3 scripts/validate.py` exits 0.

### Phase 2: Integration
**Goal**: Keep provenance green on the committed bytes.

**Tasks**:
- [ ] Re-seal the delivery pins in two commits, exactly as "Re-seal the delivery pins" gives the steps (depends on: Phase 1) - Acceptance: `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json --check` exits 0; `python3 tools/autopilot/export-controller-contract.py --check` exits 0; `PYTEST tests/autopilot/test_helper_provenance_real.py tests/autopilot/test_helper_provenance.py tests/autopilot/test_package.py -q -p no:cacheprovider` passes after the last commit; and `git diff --quiet <package_revision of the 00015 receipt> HEAD -- plugins/` exits 0.

**Exit Criteria**: `PYTEST tests/autopilot -q` and `python3 scripts/validate.py` pass. The pull request of this PRD merges with a merge commit (`AGENTS.md`, section Verification), because the receipts name a commit of the branch.

## Test Strategy

### Critical Scenarios
- **Happy path**: a tree with a modified tracked file, an untracked file and an index entry hidden with `--skip-worktree` → Expected: the refusal lists the three paths in sorted order, and no child starts.
- **Edge case**: an untracked file whose name holds a line break → Expected: the facade prints one line, and the JSON string holds the name.
- **Edge case**: a tracked product symlink to a modified store file → Expected: `dirty_paths` is `["src/notes-link.md"]`.
- **Error case**: the git probe fails → Expected: `dirty_paths` is `[]`, and the refusal is still `dirty-tree`.
- **Error case**: the head moved on a clean tree → Expected: `{"schema_version": 1, "ok": false, "error": "head-moved"}`, with no `dirty_paths`.

The expected values above were measured on master at `137b9275` on 2026-12-23, with `_dirty_check` and the facade of that commit.

## Risks

- **A caller compares the whole refusal**: in this repository only `tests/autopilot/test_cycle1_boundaries_verify.py` does, and Phase 1 changes it. The skill texts read the code `dirty-tree` only.
- **A very dirty tree gives a long line**: accepted. The run record prints the same list without a cap, and the list holds only paths outside the store.
- **A path holds a line break**: `json.dumps` writes it as an escape inside the string. Test 2 pins the one-line output.
- **Another PRD re-seals the same pins first**: the re-seal is the last task and starts from the receipts as they are then. Backlog PRDs 00119, 00144 and 00146 also re-seal these delivery pins.
