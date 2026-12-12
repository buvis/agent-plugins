---
name: use-codex
description: Use when running OpenAI Codex via the codex CLI (copilot CLI fallback) for code analysis, refactoring, or editing. Triggers on "run codex", "codex analyze", "ask codex", "copilot with codex".
compatibility: "Host-independent dispatch recipe requiring the codex or copilot CLI and the bundled codex runner."
---
## Portable entry point

Paths have three bases. Packaged files (helpers, contracts, references)
are relative to this skill's folder; resolve them to absolute paths before
you run them. Project artifacts this skill writes are relative to the
project root (`git rev-parse --show-toplevel`). Paths the caller gives you
(PRD, task file, card, review file) are used as given, relative to the
current directory. Command availability is declared in
`../../contracts/capabilities.json` (skill `use-codex`).

- `local`: run the command as written.
- `controller-required`: run
  `python3 <absolute path of ../../scripts/autopilot.py> --controller-action <command id>`,
  print its JSON line, and stop before you read or write any workflow state.
- `ovcaq-required`: print the command's `refusal` string and stop.
- `unavailable`: run the command's `fallback` instead and record the route.

> **Paths in this pack.** Packaged paths here and in `references/` are relative
> to this skill's folder, as the portable entry point above says. Resolve each
> one to an absolute path before running anything.

# Codex Skill Guide

Always run Codex through the `codex-run.sh` helper. The helper auto-detects its backend: it uses the native `codex` CLI when installed, and falls back to the `copilot` CLI otherwise. Always invoke the helper - never call `codex` or `copilot` directly - so backend detection and flag mapping stay correct.

- **codex backend** (preferred): OpenAI ChatGPT subscription, no per-request billing multiplier. Uses codex's own configured default model unless `-m` is passed.
- **copilot backend** (fallback): GitHub Copilot, billed with a per-request multiplier - see below.

## Dependencies

- CLIs: `codex` (preferred) or `copilot` (fallback) - the helper fails if
  neither resolves; `mise` for PATH resolution of either.
- Dependency hub: this skill's `references/dispatch-contract.md` is the shared
  contract that `use-gemini`, `use-qwen`, and `use-sonnet` read verbatim. Do not
  move, rename, or narrow it without updating those three skills.

## Dispatch Contract (shared)

Background dispatch and waiting (TaskOutput-only waiting), following up, error handling, and the always-use-`-f` prompt rule are defined once in `references/dispatch-contract.md`. Read it before dispatching; it applies verbatim to this skill.

Codex-specific delta: each run is independent by default; `--resume-thread` (codex backend only, requires `-o`) continues a prior codex session so its context carries over.

## Multiplier Policy (copilot backend only)

This applies only when the helper falls back to `copilot`. GitHub Copilot bills models with a per-request multiplier. The CLI does not expose multipliers locally, so the helper hardcodes a curated 1x default rather than auto-picking the highest version (which silently lands on premium tiers - `gpt-5.5` once burned 25% of a monthly quota in one run).

- **copilot default:** `gpt-5.4` (1x). Always use unless the user has explicitly approved a different model.
- **Before passing `-m` to opt into a higher-multiplier model** (e.g. `gpt-5.5` for harder reasoning), confirm with the user via `AskUserQuestion`. State the model name and that it carries a higher Copilot multiplier.
- Verify current multipliers in the GitHub Copilot dashboard if unsure - they change.
- The codex backend has no multiplier, so `-m` on codex needs no quota confirmation.

## Running a Task

Every run is non-interactive. By default each call is a fresh, one-shot Codex session; `--resume-thread` continues a prior codex session (codex backend only).

1. Select the permission mode required for the task; default to no special flags (read-only) unless edits are necessary.
2. Assemble the `codex-run.sh` command with appropriate helper flags:
   - `-m, --model MODEL` to override the model; on the copilot backend, ask the user first if the override is a higher-multiplier model
   - `-f, --file FILE` to pass the prompt (preferred - avoids shell escaping)
   - `-a, --allow-tools` to auto-approve tool use (codex: workspace-write sandbox)
   - `-y, --yolo` for full permissions (codex: bypass approvals and sandbox)
   - `-d, --dir DIR` to allow access to a specific directory (repeatable)
   - `-o, --output FILE` to capture output to a file
   - `-s, --silent` for clean scripting output (copilot backend only; ignored on codex)
   - `--emit-thread-id FILE` to capture the codex thread id from the JSON path (codex backend only; requires `-o`)
   - `--resume-thread VALUE` to resume a codex thread (VALUE is the thread id, or a file whose first line is the id; codex backend only; requires `-o`)
3. Run the command, capture output, and summarize the outcome for the user.

### Quick Reference (helper flags)

| Use case | Key flags |
| --- | --- |
| Read-only analysis | `-f prompt.txt` |
| Auto-approve tools | `-a -f prompt.txt` |
| Full auto (edits + tools) | `-y -f prompt.txt` |
| Allow specific directory | `-d <DIR> -f prompt.txt` |
| Scripting (clean output) | `-s -f prompt.txt` |

## Helper Script

```bash
CODEX_RUN=<absolute path of scripts/codex-run.sh>

# Write prompt to temp file (see the shared dispatch contract), then run
bash "$CODEX_RUN" -f /tmp/codex-prompt.txt

# With auto-approve tools
bash "$CODEX_RUN" -a -f /tmp/codex-prompt.txt

# Override model (on copilot backend, only after user approval - higher multiplier may apply)
bash "$CODEX_RUN" -m gpt-5.5 -f /tmp/codex-prompt.txt

# Full permissions
bash "$CODEX_RUN" -y -f /tmp/codex-prompt.txt

# Capture output to file
bash "$CODEX_RUN" -a -o /tmp/result.txt -f /tmp/codex-prompt.txt
```

Run `bash "$CODEX_RUN" --help` for all options.

## Hook doctor

The source host's codex hook doctor verdicts
every hook target registered in a codex `hooks.json` against the canonical
plugin source that owns it. It also treats every `*.py` file sitting
directly in the hooks directory as an implicit target, registered in
`hooks.json` or not, so unregistered zero-byte strays are surfaced too, not
just registered hooks that went missing or stale. The scan does not recurse,
so files under `hooks/tests/` are never picked up.

```bash
# Read-only: the ported diagnosis (the source doctor's `check` verb)
python3 <absolute path of ../../scripts/autopilot.py> --diagnose --project-root <project root>
```

`--project-root` is required; the facade exits 2 without it. Pass the project
root (`git rev-parse --show-toplevel`).

The source `repair` verb is not ported (intake 00107): it restored
missing/empty/stale/syntax-broken known hooks from their canonical source and
removed orphaned zero-byte placeholders (`--dry-run` reported without writing).

Exit codes of the source doctor (both subcommands; `repair`'s reflects the post-repair state, or
the pre-repair state unchanged under `--dry-run`):

- `0` — every target verdicts `ok`.
- `1` — one or more targets verdict `missing`/`empty`/`syntax_error` (broken).
- `2` — the doctor itself could not run (config not found, invalid JSON, no
  `hooks` key, or a root it could not resolve).
- `3` — nothing broken, but one or more targets verdict `stale`/`no_canonical`.

**`repair` is operator-only — never run it from a batch.** The unattended
write fence denies writes under `~/.codex`, and rewriting hook files is
exactly the kind of high-impact unattended action the fence exists to block.
Run the `--diagnose` doctor and fix by hand what it (or the codex batch health probe,
`work/references/codex-implementor.md` § Codex batch health probe) reports
as broken or stale; `repair` is not ported (intake 00107).

The doctor's tests are split across four files, all under
the source's `use-codex/scripts/` folder (not shipped here), to stay within the project's
file-length limit: `test_codex_hook_doctor.py` (the `check` verb's return-value
contract and CLI defaults), `test_codex_hook_doctor_extra.py` (`check` edge
cases and the doc-sync prose pins), `test_codex_hook_doctor_repair.py` (the
`repair` verb), and `test_codex_hook_doctor_repair_cycle.py` (the full
check -> repair -> check operator cycle). Running only the first file exercises
no repair-mode behaviour, so verify against the whole `scripts/` directory.
