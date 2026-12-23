# Dirty paths in the dirty-tree refusal of the verify call

Status: processed, specced as PRD 00148. Recorded 2026-12-23.

Drafted 2026-12-13 by `/follow-up` from the final report of review cycle 4 of PRD 00015 (row R13 of
`docs/dev/project-management/reviews/00015-autopilot-workflow-parity-v1-review-4.md`). The save waited for the merge of
PR #41 (merge commit `137b9275`, 2026-12-23).

## Idea (from the follow-up list of review 4)

The `dirty-tree` refusal of the autopilot verify call carries no `dirty_paths`; a test pins its exact shape. PR #41 only
documents how to list the paths. Proposed: a small PRD for that contract change.

## Extracted points

- `python3 plugins/autopilot/scripts/autopilot.py --verify ...` refuses a dirty work tree with
  `{"schema_version": 1, "ok": false, "error": "dirty-tree"}` and gives no path.
- `plugins/autopilot/scripts/verification.py:508-509` drops the list that `_dirty_check` returns.
- `tests/autopilot/test_cycle1_boundaries_verify.py:152` pins the exact refusal.
- PR #41 changed the text only: `plugins/autopilot/skills/work/references/final-verification.md` names the two git
  commands that list the paths (`git status --short --untracked-files=all`, and `git ls-files -v` for entries tagged `S`
  or with a lowercase letter).
- Proposed change: add a `dirty_paths` field to the `dirty-tree` refusal, so that an agent needs no second command.
- It changes the contract of the packaged helper, so the delivery pins need a re-seal.
- Scope: repo. It is not tied to a branch.
