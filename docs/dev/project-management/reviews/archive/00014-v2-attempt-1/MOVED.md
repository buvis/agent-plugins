# AP 00014 v2 attempt-1 review history (moved 2026-11-28)

These files moved here from their original paths. Each file is byte-identical: the sha256 is the same before and after the move.

| Old path | New path | sha256 (same before and after the move) |
| --- | --- | --- |
| `docs/dev/project-management/reviews/00014-autopilot-host-execution-v2-review-1.md` | `docs/dev/project-management/reviews/archive/00014-v2-attempt-1/00014-autopilot-host-execution-v2-review-1.md` | `8b89f5e6ef3a026d0c18aa18d3604785568bb098a6b2ea85cc8528393653cc62` |
| `docs/dev/project-management/reviews/00014-autopilot-host-execution-v2-review-2.md` | `docs/dev/project-management/reviews/archive/00014-v2-attempt-1/00014-autopilot-host-execution-v2-review-2.md` | `e53ca8fef6c2accdd683f8579415c805c0a9130c7b0439f44eb40527fc0b2325` |
| `docs/dev/project-management/reviews/00014-autopilot-host-execution-v2-review-3.md` | `docs/dev/project-management/reviews/archive/00014-v2-attempt-1/00014-autopilot-host-execution-v2-review-3.md` | `25440ccb4a40bba48346a6cb7d27647d9fe879effe87d707a2d62ee498ac37b6` |
| `docs/dev/project-management/designs/00014-autopilot-host-execution-v2-rework-2-design.md` | `docs/dev/project-management/reviews/archive/00014-v2-attempt-1/00014-autopilot-host-execution-v2-rework-2-design.md` | `7d8c12a7333af1e5e48c05d455462de70eeab78e6b1b2f21f8489e19a031f577` |

## Batch identity

- Original attempt: batch `202611151706`. It ran cycles 1-3. Cycle 3 stalled at `cap_regression`. The deferred op_id is `eb9e7d070d06`.
- Readmission: batch `202611282319`.

## Why the files moved

1. The installed review gate (autopilot 0.10.0, `phase-review.md` Phase 4) skips a cycle when `reviews/<prd-stem>-review-<cycle>.md` already exists. A fresh cycle 1 would have skipped its full roster.
2. `scripts/review_coverage_hook.py` gates the highest-numbered `reviews/<prd-stem>-review-*.md` (non-recursive). The old review-3 would have been gated instead of the new cycle's file.
3. A cycle-2 CRITICAL rewrites `designs/<prd-stem>-rework-2-design.md` when its "Source review:" line names another review. That would have overwritten the old rework-2 design.

## The v2 ledger stays in place

`reviews/00014-autopilot-host-execution-v2-ledger.json` stays at its path, so review-work-completion still reads its settled decisions. At move time it held 42 entries, all from cycles 1 and 2 of attempt 1. Entries appended later belong to the readmission.

## Old path text in historical documents

Historical documents keep their original path text. These include the reconciliation, the dispositions, the `202611151706` state-final report, older capsule entries, and the rework-2 design itself. Use the table above to resolve those paths.

## Reviewer access

Implementation-aware reviewers may read this directory. It is prior review history. Keep it out of the blind lens (Blake) inputs.

## Verification

The build session records verification of the final HEAD after this move, in a later section of this file.

Measured 2026-11-28 by the readmission build session at `76bd9bf` (task 3 commit `545ed0c` plus the assumptions ledger):

- `git diff --exit-code f578bbd HEAD -- plugins tools tests scripts` exited 0. The code bytes equal the seal.
- Exact PRD suite, `AUTOPILOT_SOURCE_ROOT` read-only at the frozen source checkout: `2207 passed, 1 xfailed in 570.77s`, exit 0, no skips. The strict xfail belongs to AP 00020. Raw log: `docs/dev/tmp/gate-76bd9bf.log` (ignored scratch).
- `autopilot verify` (0.10.0) exited 3 on that run: the gate exited 0, but the verb parsed no summary line, so it wrote no `last-verification.json` record. The review session runs the suite itself.
- `python3 scripts/validate.py`: 4 plugin packages and 16 skills. `python3 -m unittest discover -s scripts`: 59 tests OK.
- Host probes were not re-run. Their unavailable results stand (`reviews/00014-v2-cycle-3-reconciliation.md`, Host evidence).
