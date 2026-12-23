# Discovery: Dirty paths in the dirty-tree refusal of the verify call

## Classification
Depth: standard | Date: 2026-12-13

Source: `idea.md` beside this file. It is a follow-up of AP00015 review 4, row R13
(`docs/dev/project-management/reviews/00015-autopilot-workflow-parity-v1-review-4.md`).
Saved 2026-12-23. The file and line numbers below were checked on master at `137b9275` on that day.

## Problem

`python3 plugins/autopilot/scripts/autopilot.py --verify ...` refuses a dirty work tree with
`{"schema_version": 1, "ok": false, "error": "dirty-tree"}`. The helper knows the paths that block the run and drops
them. An agent must then run `git status --short --untracked-files=all` and `git ls-files -v` to find them, and the
second command is easy to forget: it is the only one that shows the index entries that `git status` hides.
The frozen source verb printed the paths.

## Requirements

### Must have
- The `dirty-tree` refusal of `run_verification` carries `dirty_paths`: the paths outside the store that `_dirty_check`
  returned, as a JSON list of strings.
- When the git probe fails, the refusal still has the field, with an empty list. The helper reports that case as dirty
  with no path.
- Every other refusal keeps its shape.
- A test fails on the old code. It covers a modified tracked file, an untracked file and an index entry hidden with
  `git update-index --skip-worktree`.
- The texts that say that the refusal lists no path change in the same PR.
- The delivery pins are re-sealed in the same PR.

### Nice to have
- The `work` report line `verification: uncertified (dirty tree: <paths>)` takes its paths from the refusal.

### Out of scope
- The controller-run gate of backlog PRD 00021 and the skill call sites of hold PRD 00096.
- A new facade flag that lists dirty paths without a run. The packaged facade has none today.
- Any change to what counts as dirty.

## Constraints
- The helper stays stdlib-only and read-only. The refusal stays one JSON line with exit code 1.
- `plugins/autopilot/scripts/verification.py` is listed in `00013-helper-delivery-receipts.json`.
  `final-verification.md` and `CHANGELOG.md` are listed in `00015-procedure-delivery-receipts.json`.
- A PR that re-seals a receipt merges with a merge commit (`AGENTS.md`, section Verification): the map check must
  resolve the commit that the receipt names.
- `review-work-completion/SKILL.md`: change text inside existing lines only, and do not reword a source line of step 3.
  Its base-share guard sits at the floor.

## Codebase Context
- **Relevant code**: `plugins/autopilot/scripts/verification.py:508-509` calls `_dirty_check(root, excluded)` and returns
  the refusal without the list. `plugins/autopilot/scripts/dirty_tree.py:250-256` returns `(dirty, dirty_paths)`; a
  failing git probe gives `(True, [])`. The run record already has `dirty_paths` (`verification.py:45`, `:286`).
- **Conventions**: a refusal with one extra field exists: `controller-required` carries `operation`
  (`plugins/autopilot/README.md:283`). `README.md:379` states the general shape
  `{"schema_version": 1, "ok": false, "error": CODE}`.
- **Integration points**: `tests/autopilot/test_cycle1_boundaries_verify.py:152` compares the whole refusal. These tests
  read `error` only: `test_verification.py:400`, `test_verify_bare_worktree.py:66`,
  `test_helper_recovery_v2_sinks.py:166`, `test_local_boundary_verify.py:158`. Text to change:
  `plugins/autopilot/skills/work/references/final-verification.md:125-129` and `:148`,
  `plugins/autopilot/CHANGELOG.md:17`, and its pin `tests/autopilot/test_procedures_review_c4.py:103`.
- **Source behavior**: `skills/run-autopilot/cli/test_cli_verify_verb.py::test_verify_prints_the_dirty_paths` at pin
  `e960ef1`. `tools/autopilot/source-map.json` maps it to delivery PRD 00019 with evidence `planned`. Row CLI-074
  (`autopilot verify`) is `redesign`, owner PRD 00021.

## Success Criteria
- On a tree with one modified tracked file, the `--verify` refusal is
  `{"schema_version": 1, "ok": false, "error": "dirty-tree", "dirty_paths": ["<that path>"]}` and no child starts.
- `python -m pytest tests/autopilot -q` passes.
- `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json --check` exits 0.

## Risks
- **A caller compares the whole refusal**: in this repository only `test_cycle1_boundaries_verify.py:152` does. The
  skill texts read the code `dirty-tree` only.
- **A very dirty tree gives a long refusal**: decide in the PRD whether the list needs a cap with a count.
- **A path holds a line break**: JSON encodes it, but the one-line `work` report must stay one line.

## Open Questions
- Is this its own PRD, or a task of backlog PRD 00021 (it ports CLI-074) or of hold PRD 00096 (the verify verb at the
  skill call sites)? Neither names the dirty paths today.
- Which re-seal does a byte change of `scripts/verification.py` need? The 00013 helper receipt lists the file; the map
  check with `git cat-file -e` covers the 00014, 00018 and 00015 receipts.
- Does the list need a cap?

## Discovery Log

No question went to the user: the caller said to ask only what the context cannot answer.

### Q1: What must the refusal carry?
**Answer (inferred)**: the list that `_dirty_check` already returns, under the name `dirty_paths` that the run record
uses. Source: the final report of review cycle 4 and `verification.py:45`.

### Q2: Who is affected?
**Answer (inferred)**: an agent in `work` or `review-work-completion` on a tree with edits that it must not touch
(`final-verification.md`, uncertified run).

### Q3: What stays out?
**Answer (inferred)**: the controller-run gate (PRD 00021), the call sites (PRD 00096) and the dirty rules themselves.

### Q4: Which scope does the PRD get?
**Answer (given by the caller)**: `Scope: repo`. It is not tied to a branch.
