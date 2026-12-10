# AP 00012 post-pin source drift

Measured 2026-11-01 against `~/git/src/github.com/buvis/claude-autopilot`.
Pin: `e960ef1c` (`tools/autopilot/source-pin.json`). Source HEAD: `7e17947b`.

## Why a ledger, not a repin now

The AP 00012 design treats source changes after the pin as a deliberate repin:
regenerate `source-inventory.json` at the new commit, re-map rows, update
`PIN` in `tools/autopilot/check-source.py`, and pass the explicit audit
(design "Reuse and alternatives" and "Risks"). A repin moves every changed
source blob hash, the inventory digest and the preserved destination assets
(`waves.md` is byte-identical today). AP 00013 is mid-build (task 10 of 11,
uncommitted), so a repin now would churn its bindings under it.

Decision: record every post-pin change here with its planned row. Run the
repin as the first step of AP 00015 Phase 0, which already must "recheck
ownership/pin before edits". claude-autopilot is frozen as of 2026-11-01
(`~/.claude/AGENTS.md`; the user kept the freeze for this cleanup), so the
repin target is its final commit `7e17947b`. The uncommitted source edits
below will never land there. Until the repin, these rows are open
obligations, not passed evidence.

## Repin landed (AP 00015)

On 2026-12-03 AP 00015 repinned `tools/autopilot/source-inventory.json`,
`source-map.json`, `source-pin.json` and `check-source.py` to `7e17947b948375ac43c2ea6aacf4a2ec3a25d42a`.
The audit `python3 tools/autopilot/check-source.py --source-root ~/git/src/github.com/buvis/claude-autopilot`
passes: 681 files, 92 assets, 1384 behaviors, 4956 regression cases. The
Status column below records what landed per row.

## Post-pin commits

| Commit | Change | Disposition | Owner (per existing map rows) | Planned rows at repin | Status |
| --- | --- | --- | --- | --- | --- |
| `692d772c` | `loop_act.py`: a batch whose every pick failed `eligibility:` closes "Backlog blocked." and names the gated PRDs; a drain lists skipped PRDs after the count. | port, controller loop | `buvis/ovcaq#00060` (owns the other `test_loop_act.py` cases) | behavior row for the batch-close headline; regression rows `skills/run-autopilot/cli/test_loop_act.py::test_every_pick_gated_says_blocked_and_names_the_prds`, `::test_a_drain_with_some_picks_gated_still_lists_them`, `::test_gated_prds_ignores_malformed_entries_and_keeps_odd_names`, all `replaced`, OVCAQ 00060 | Regression rows landed. Behavior row landed as `BEH-567`. |
| `52fb6755` | Spec only: source PRD 00371 (hold pushes until an agoge run leaves the repo unchanged). No code. | informational, no row | `buvis/ovcaq#00060` if it ships (drain-time agoge run lives there) | none at repin unless 00371 is implemented in source first; then its tests get rows like any other change | Landed: no row. The PRD lives under `docs/`, outside the inventory scope. |
| `9dba4206` | `gather-context.sh` takes `PROJECT_ROOT` from `git rev-parse --show-toplevel`, falling back to `pwd`. | **ported now** | `buvis/agent-plugins#00016` (owns the other `test_gather_context_*.sh` cases) | regression row `skills/review-work-completion/scripts/test_gather_context_root.sh::script-or-module`, `replaced` by `tests/autopilot/test_review_helpers.py::test_subdirectory_project_root_stages_under_the_repo_toplevel` | Landed. |
| `7e17947b` | `AUTOPILOT_WORKTREE_ROOT` puts wave lane and assembly worktrees under `$AUTOPILOT_WORKTREE_ROOT/<repo>/`; the `wave.json` path check accepts both layouts. `cli/conftest.py` clears the variable for the suite. | port, wave behavior (waves not ported yet) | `buvis/ovcaq#00061` (owns `waves.md` rows and the other `test_wave_assemble.py` cases) | configuration row `environment:AUTOPILOT_WORKTREE_ROOT`; behavior row for the dual-layout path check; regression rows `skills/run-autopilot/cli/test_wave_assemble.py::test_worktree_root_setting_moves_lane_and_assembly_worktrees_under_it` and `::test_wave_planned_beside_the_repo_stays_valid_once_the_root_is_set`, `replaced`, OVCAQ 00061; `waves.md` asset re-copied (stays `preserved`) | Configuration row, regression rows and `waves.md` re-copy landed. Behavior row landed as `BEH-568`. |

Port of `9dba4206`: the ported gatherer is `plugins/autopilot/scripts/review_stage.py`.
It takes `project_root` from the request and joins a relative `artifact_root`
onto it, so a subdirectory root reproduced the bug. `stage_review` now swaps a
subdirectory root for its git toplevel. The new test failed before the fix.

## Fixes made outside the source repo

claude-autopilot is frozen, so a fix to a copied helper that landed in another
buvis repo never reaches the pin or the repin target `7e17947b`. Each row is an
open obligation for its owner, like the rows above.

| Commit | Change | Disposition | Owner (per existing map rows) | Planned rows at repin |
| --- | --- | --- | --- | --- |
| `buvis/agent-skills@26960be` | Its copy of `sonnet-run.sh` loads `CLAUDE_CODE_OAUTH_TOKEN` from `CLAUDE_SETUP_TOKEN_FILE` (default `$HOME/.local/secrets/claude-setup-token`) when the caller's environment lacks it and `RUN_AGENT_CLAUDE_LOGIN` is unset; a caller's own token is kept. Claude Code strips the token from tool subprocesses, so a nested `claude -p` fell back to the shared Keychain login and failed ("OAuth token revoked" 2026-11-15, "OAuth session expired" in Pat per-task reviews 2026-11-25). The frozen source and the installed 0.10.0 copy lack it. | port, provider environment | `buvis/ovcaq#00059` (owns the sonnet runner launch rows, `CODE-R31`: argv, environment and isolated job launch) | configuration rows `environment:CLAUDE_SETUP_TOKEN_FILE` and `environment:RUN_AGENT_CLAUDE_LOGIN`; behavior row for the token fallback; regression rows for the four `T15` cases of the agent-skills `test_sonnet_run.sh` (loaded from file when unset, caller value kept, Keychain opt-out honoured, missing file leaves it unset), `replaced`, OVCAQ 00059. The launch reads a secret file: it must never write the token value into a request file, launch instruction or log. AP 00015's `provider_runner_auth_expired` route stays the fallback when no token is available. |

## Uncommitted claude-autopilot edits (2026-10-27/28)

Not committed, not changed. Read only. The repo is frozen, so these edits
stay uncommitted there. Copies of the ones worth keeping are in
`00012-post-pin-source-drift/`.

| Path | What it is | Owner work | Disposition | Status |
| --- | --- | --- | --- | --- |
| `skills/work/references/subagent-dispatch.md` | Oversized-dispatch recovery sets `phase` and `next_phase` to `build` and drops the signal file. The old text sets `next_phase` to `planning`, which `statectl` rejects. | AP 00012 recovery, session `cdd23c1a` (`docs/dev/project-management/autopilot/reports/00012-state-write-recovery.md`): it fixed source and the installed 0.10.0 copy, and never committed source. | Real fix, saved as `00012-post-pin-source-drift/subagent-dispatch-fix.patch`. The repin cannot bring it in. The ported copy `plugins/autopilot/skills/work/references/subagent-dispatch.md` still has the `planning` text (byte-identical to the pin). It is not live: the package refuses execution until certified. Planned row: AP 00015 applies the patch to the ported copy and turns the asset row `adapted` for step 2-3 of the oversize handler (reason: the pinned text names a phase the state schema rejects), owner `buvis/agent-plugins#00015` (owns the file's behavior rows `OPT-015`, `OPT-141`, `BEH-535`, `BEH-536`). | Landed: patch applied; the asset row is `adapted`, with the `subagent-dispatch-budget` section plan entry and the new destination digest. |
| `CHANGELOG.md` | The fix's "oversized dispatch recovery uses the valid `build` phase" line, plus two stray blank lines. | Same as above. | AP 00015 writes the matching entry in `plugins/autopilot/CHANGELOG.md` when it applies the patch. No source action. | Landed under `[Unreleased]` `### Fixed`. |
| `skills/run-autopilot/cli/loop_act.py`, `cli/test_loop_act.py` | Formatter reflow only (lines joined past 88 columns, imports merged). No change in behavior. Made by the edit-time autofixer, which falls back to `~/.config/ruff` because that repo has no ruff config. | None. | Ignore. The user may discard them. No port row. | Landed: no row. |
| `docs/dev/project-management/prds/hold/00370-retire-source-package-v1.md` (untracked) | Source-side retirement PRD, sourced from discovery 00011 and the port completeness review here. | Port retirement plan (discovery 00011). | Copied verbatim to `00012-post-pin-source-drift/claude-autopilot-00370-retire-source-package-v1.md` (its relative links point from the source location). Where retirement runs under the freeze is the user's call when the readiness inputs exist. Its gate needs "the complete AP source inventory/map", so it also needs the repin above. No port row. | Landed: no row. The repin input now exists. |

## Ruff target

`ruff.toml` here sets `target-version = "py310"`, which matches the Python
3.10 `plugins` job. Ruff picks this project file over `~/.config/ruff`, so the
autofixer will not rewrite code to 3.11+ idioms. The one 3.11+ name in tree,
`StrEnum` in `plugins/autopilot/controller/autopilot_state/store.py`, is
hand-written and matches AP 00018's stated Python 3.12 controller target. Only
the 3.12 `autopilot` job imports it. No change needed.
