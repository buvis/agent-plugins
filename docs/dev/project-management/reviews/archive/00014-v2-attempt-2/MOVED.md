# AP 00014 v2 attempt-2 review history (moved 2026-11-29)

These files moved here from their original paths. Each file is byte-identical: the sha256 is the same before and after the move.

| Old path | New path | sha256 (same before and after the move) |
| --- | --- | --- |
| `docs/dev/project-management/reviews/00014-autopilot-host-execution-v2-review-1.md` | `docs/dev/project-management/reviews/archive/00014-v2-attempt-2/00014-autopilot-host-execution-v2-review-1.md` | `12f7b4e029457cdb3e127aacea47e29840b664ac379d7295b46b6c2096c86c41` |
| `docs/dev/project-management/reviews/00014-autopilot-host-execution-v2-review-2.md` | `docs/dev/project-management/reviews/archive/00014-v2-attempt-2/00014-autopilot-host-execution-v2-review-2.md` | `16fd5b744b355279c964d3bc8ea5a4bde7b2e8f717641b5610786143a20b69ae` |
| `docs/dev/project-management/reviews/00014-autopilot-host-execution-v2-review-3.md` | `docs/dev/project-management/reviews/archive/00014-v2-attempt-2/00014-autopilot-host-execution-v2-review-3.md` | `18e7e8cf216430a9aa6456b2a6d156f410f91a097d0511b09025129db82bfcf9` |

## Batch identity

- Attempt 1: batch `202611151706`, cycles 1-3, stalled `cap_regression`, op `eb9e7d070d06`. Its files are in `../00014-v2-attempt-1/`.
- Attempt 2 (this directory): batch `202611282319`, cycles 1-3, stalled `cap_regression`, op `990968dc58b8`. The batch was never closed, so it has no `reports/<batch>-state-final.json`.
- Attempt 3: batch `202611291453`, on branch `bugfix/ap00014-v2-cap-recovery`.

## Why the files moved

The same three reasons as attempt 1, which this move repeats:

1. The installed review gate (autopilot 0.10.0, `phase-review.md` Phase 4) skips a cycle when `reviews/<prd-stem>-review-<cycle>.md` already exists. Attempt 3's cycle 1 would have skipped its full roster.
2. `scripts/review_coverage_hook.py` gates the highest-numbered `reviews/<prd-stem>-review-*.md` (non-recursive). Attempt 2's review-3 would have been gated instead of the new cycle's file.
3. The prior findings must stay out of the blind lens. Blake raised R2 in every cycle of attempt 1.

The readmission commit `37803bb` returned the PRD to `backlog/` but left these three files at their original paths. This move completes that readmission.

## What stays in place

- `reviews/00014-autopilot-host-execution-v2-ledger.json` stays, so `review-work-completion` still reads its settled decisions. At move time it held 130 entries, from attempts 1 and 2. Later entries belong to attempt 3.
- `reviews/00014-v2-cycle-3-reconciliation.md`, `reviews/00014-v2-finding-dispositions.md` and `reviews/00014-v2-cycle-2-pat-reviews.md` stay: the first two are the live per-finding record attempt 3 reads, and none of the three is read by the gate or the coverage hook.
- No attempt-2 rework design exists, so nothing moved from `designs/`.

## Old path text in historical documents

Historical documents keep their original path text: the reconciliation, the dispositions, the cycle-2 Pat reviews and older capsule entries. Use the table above to resolve those paths.

## Reviewer access

Implementation-aware reviewers may read this directory. It is prior review history. Keep it out of the blind lens (Blake) inputs.

## Verification at the move

Measured 2026-11-29 by the attempt-3 build session, worktree `~/git/src/worktrees/agent-plugins/ap00014-v2-cap-recovery`, HEAD `37803bb`:

- All nine cap-overflow repair commits are ancestors of HEAD: `5bd09f4`, `72c5f45`, `06b4f0b`, `c8e459c`, `38585d2`, `9d96656`, `63fc135`, `77f511f`, `925a5ac`.
- `git diff --name-status 925a5ac..HEAD` names only a PRD rename (`hold/` to `backlog/`) and the reconciliation note. The code bytes equal the gated revision `925a5ac`, whose full PRD suite the recovery measured at 2282 passed, 1 xfailed, zero skips.
- The eight test files the nine repairs own: `228 passed, 1 skipped in 2.14s`; the skip is `test_source_audit_accepts_the_generated_map`, which needs `AUTOPILOT_SOURCE_ROOT`. Re-run with that variable set to the frozen source checkout: `tests/autopilot/test_helper_provenance_real.py` is `17 passed`, zero skips.
- `tests/autopilot/test_package.py`: 9 passed. `python3 scripts/validate.py`: 4 plugin packages, 16 skills. `python3 tools/autopilot/build-compatibility.py --check`: exit 0.
- Host probes were not re-run. Their unavailable results stand (`reviews/00014-v2-cycle-3-reconciliation.md`, Host evidence, re-measured at `63fc135`).
