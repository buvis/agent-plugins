---
design: skip
model_tier_rationale: default_model omitted on purpose - one ledger section transcribed from exact text, haiku is enough; acceptance is rg plus the repo validator
---
# Record the sonnet runner setup-token fix in the port drift ledger

Source: follow-up of PRD 00165-bim-naive-timezone-v1 in buvis/gems (its build saw Pat per-task reviews fail with "OAuth session expired"; recorded in the gems follow-up brief). Ship gate: branch feature/bim-naive-timezone does not ship until this PRD is done.

## Problem

The installed autopilot 0.10.0 runs Pat per-task reviews through `skills/use-sonnet/scripts/sonnet-run.sh`. Claude Code strips `CLAUDE_CODE_OAUTH_TOKEN` from tool subprocesses, so the nested `claude -p` falls back to the shared Keychain login and fails with "OAuth session expired". The fix exists only in a separate copy of the runner: buvis/agent-skills commit `26960be` (pushed to origin/master) loads the long-lived setup token from a file when the caller's environment lacks it.

That installed 0.10.0 comes from the buvis/claude-plugins marketplace, which points at the frozen buvis/claude-autopilot. Neither the frozen source nor the cached copy has the fix (checked 2026-11-29 with rg for the setup-token file name). This repo's autopilot port is a hand port of the pinned source e960ef1c (`tools/autopilot/source-pin.json`), with no build or sync step that copies helper scripts. It ships no `use-sonnet` scripts at all: `plugins/autopilot/skills/use-sonnet/SKILL.md` refuses as unavailable, and the source map gives the sonnet runner's launch argv and environment to `buvis/ovcaq#00059` (row `CODE-R31`). AP 00015 already routes a runner auth failure to the native agent (its scenario provider_runner_auth_expired). What is missing is the record that the Claude provider child must get the setup token: the planned repin to the frozen tip `7e17947b` cannot bring in a commit from another repo, so the port would lose the fix.

## Solution

Use the existing mechanism for fixes the repin cannot bring in: the drift ledger `docs/dev/project-management/reviews/00012-post-pin-source-drift.md`. Add one section with one row that names the commit, the behavior, its owner and the planned rows, in the same column layout as the "Post-pin commits" table. No code changes here: the plugin never spawns a provider CLI (`plugins/autopilot/scripts/claude.py` module docstring), so the runtime fix belongs to the OVCAQ provider driver. No change to the frozen buvis/claude-autopilot. No CHANGELOG entry: maintainer record only, nothing ships.

## Requirements

### Must have
- The ledger gains the section below, placed after the paragraph that starts "Port of `9dba4206`" and before "## Uncommitted claude-autopilot edits".
- The row names the owner `buvis/ovcaq#00059` and says the token value must never be written to a request file, launch instruction or log.
- No other file changes.

### Nice to have
- None.

## Implementation

### Module: drift-ledger
- **Location**: `docs/dev/project-management/reviews/00012-post-pin-source-drift.md`
- **Responsibility**: Record post-pin and out-of-repo fixes with their owners until the repin.
- **Exports**: section "Fixes made outside the source repo"
New symbols: `CLAUDE_SETUP_TOKEN_FILE`, `RUN_AGENT_CLAUDE_LOGIN`, `T15`

### Dependencies
- drift-ledger: No dependencies (foundation)

## Tasks

### Phase 0: Foundation
- [ ] Re-check the premises. Premise 1: `rg -n "26960be" docs/dev/project-management/reviews/00012-post-pin-source-drift.md` finds nothing. Premise 2: `plugins/autopilot/skills/use-sonnet/scripts/` does not exist (the runner is still unported). If either premise is false, stop and report; do not edit. - Acceptance: both checks run and their results are in the task report.

### Phase 1: Core
- [ ] Insert the section below into the ledger at the place given in Requirements (depends on: Phase 0) - Acceptance: `rg -c "buvis/agent-skills@26960be" docs/dev/project-management/reviews/00012-post-pin-source-drift.md` prints 1, and `git diff --stat` lists only the ledger. Exact text:

```markdown
## Fixes made outside the source repo

claude-autopilot is frozen, so a fix to a copied helper that landed in another
buvis repo never reaches the pin or the repin target `7e17947b`. Each row is an
open obligation for its owner, like the rows above.

| Commit | Change | Disposition | Owner (per existing map rows) | Planned rows at repin |
| --- | --- | --- | --- | --- |
| `buvis/agent-skills@26960be` | Its copy of `sonnet-run.sh` loads `CLAUDE_CODE_OAUTH_TOKEN` from `CLAUDE_SETUP_TOKEN_FILE` (default `$HOME/.local/secrets/claude-setup-token`) when the caller's environment lacks it and `RUN_AGENT_CLAUDE_LOGIN` is unset; a caller's own token is kept. Claude Code strips the token from tool subprocesses, so a nested `claude -p` fell back to the shared Keychain login and failed ("OAuth token revoked" 2026-11-15, "OAuth session expired" in Pat per-task reviews 2026-11-25). The frozen source and the installed 0.10.0 copy lack it. | port, provider environment | `buvis/ovcaq#00059` (owns the sonnet runner launch rows, `CODE-R31`: argv, environment and isolated job launch) | configuration rows `environment:CLAUDE_SETUP_TOKEN_FILE` and `environment:RUN_AGENT_CLAUDE_LOGIN`; behavior row for the token fallback; regression rows for the four `T15` cases of the agent-skills `test_sonnet_run.sh` (loaded from file when unset, caller value kept, Keychain opt-out honoured, missing file leaves it unset), `replaced`, OVCAQ 00059. The launch reads a secret file: it must never write the token value into a request file, launch instruction or log. AP 00015's `provider_runner_auth_expired` route stays the fallback when no token is available. |
```

## Success Criteria

- `rg -c "buvis/agent-skills@26960be" docs/dev/project-management/reviews/00012-post-pin-source-drift.md` prints 1.
- `rg -c "buvis/ovcaq#00059" docs/dev/project-management/reviews/00012-post-pin-source-drift.md` prints at least 1.
- Full gate at the end: `python3 scripts/validate.py` passes.
