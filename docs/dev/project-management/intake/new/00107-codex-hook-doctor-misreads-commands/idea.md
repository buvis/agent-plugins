# Idea: the codex hook doctor reads a hook command's last word as its script

Recorded 2026-11-30 from the gems PRD 00158 batch (branch `bugfix/empty-path-setting`), where the codex batch probe came back `unhealthy`. Not a code change in the frozen buvis/claude-autopilot: fix it in the port. The port documents the doctor (`plugins/autopilot/skills/use-codex/SKILL.md` § Hook doctor, `skills/work/references/codex-implementor.md`) but does not ship `skills/use-codex/scripts/codex_hook_doctor.py` yet.

## Problem

`_resolve_target` (installed autopilot 0.10.0, `skills/use-codex/scripts/codex_hook_doctor.py:44`) takes `shlex.split(command)[-1]` as the hook target and resolves it against `~/.codex`. Two real `~/.codex/hooks.json` commands break that rule:

- `'/Users/bob/.local/bin/moshi-hook' codex-hook` gives `missing /Users/bob/.codex/codex-hook`. The last word is an argument; the target is a Mach-O binary.
- `bash -lc 'exec node "$HOME/.config/herdr-app/mods/revive/revive.mjs" hook'` gives `missing /Users/bob/.codex/exec node ...`. The last word is an inline shell script.

Each false `missing` row counts as broken, so `check` exits 1, the batch probe forces `verdict: unhealthy`, and every batch skips the Codex rung (measured 2026-11-30: `9 ok, 2 stale, 2 broken`, both broken rows are these two).

The doctor also does not expand environment variables. On 2026-12-01 the dotfiles changed every `hooks.json` command to `python3 "$HOME/.codex/hooks/<name>.py"` (buvis 33dcd71b, ac79944a). Codex runs the command through a shell, so the hooks work. `shlex.split` keeps `$HOME` literal, so the doctor resolves `/Users/bob/.codex/$HOME/.codex/hooks/<name>.py` and reports each one `missing` (measured 2026-12-05: `11 ok, 2 stale, 10 broken`).

The herdr revive installer (`revive.mjs install`, `HOOK_TARGETS.codex`) also adds its own `node ".../revive.mjs" hook` entry again when it does not find it. That entry duplicates `herdr_revive.py` and gives another `missing` row (`~/.codex/hook`).

`_verdict_for` also compiles every target as Python, so taking `tokens[0]` instead would report a binary as `syntax_error`.

A second gap: `repair` would copy the canonical `enforce_prd_location.py` (it imports `resolve_toplevel` and `capture_main`) into a `~/.codex/hooks` whose `_common.py` lacks both names. The `_common` import check runs only in the other direction (siblings against the canonical `_common`), so the repaired hook would fail on import for every Codex edit and Bash call.

Confirmed 2026-12-05 (gems batch 202612051216): `repair` did copy the autopilot `enforce_prd_location.py` into `~/.codex/hooks`. Then the hook failed on every call with `ImportError: cannot import name 'resolve_toplevel'`, but `check` reported it `ok`, because `check` compiles a hook and does not verify its imports. The root cause: `KNOWN_HOOKS` maps `_common.py` to the aegis copy and `enforce_prd_location.py` to the autopilot copy, and only the autopilot `_common.py` defines `resolve_toplevel` and `capture_main`. The sibling scan also follows the `notify.py` symlink into `~/.claude/hooks`, so it requires `log_path` from `_common`, but that hook loads its own `_common`.

## Proposed change

- Expand `$HOME`, `${HOME}` and `~` (`os.path.expandvars`, `expanduser`) before resolving the target.
- Resolve the target by command shape: `python`/`python3 <script>` checks the script as Python; a bare executable checks that it exists and is executable, not that it compiles; a `bash -c`/`sh -c` inline script is skipped (or reported `ok` with a note), not `missing`.
- Before `repair` writes a canonical hook, check that every name it imports from `_common` exists in the target directory's `_common.py`; report `unrepairable` otherwise.
- Map `_common.py` to the `_common.py` that each canonical hook is written for (today the autopilot copy is a superset of the aegis copy). Or check the imports of each hook against the `_common.py` it will run with.
- Make `check` verify every `from _common import` name, so that a hook that cannot import is reported as `broken`, not `ok`.
- In the sibling scan, skip symlinked hooks that resolve their own directory.
- Regression cases: the two commands above and a `python3 "$HOME/.codex/hooks/x.py"` command give no broken row; a repair of `enforce_prd_location.py` against a `_common.py` without `resolve_toplevel` is refused.

## Stopgap to remove when the port is finished

On 2026-11-30 the operator chose a stopgap so the Codex rung works until the doctor is ported and fixed. It is a hack, meant to be removed once this port lands:

- `~/.codex/hooks/moshi_hook.py` and `~/.codex/hooks/herdr_revive.py` are Python launchers that `exec` the real commands. The doctor sees them as Python files and reports `ok`.
- `~/.codex/hooks.json` calls `python3 '/Users/bob/.codex/hooks/moshi_hook.py'` (PermissionRequest, SessionStart, Stop, UserPromptSubmit) and `python3 '/Users/bob/.codex/hooks/herdr_revive.py'` (SessionStart, SessionEnd).
- On 2026-12-05 the operator chose a second stopgap for the `$HOME` paths: a one-line patch of the installed cache, `~/.claude/plugins/cache/buvis-plugins/autopilot/0.10.0/skills/use-codex/scripts/codex_hook_doctor.py` `_resolve_target`, now expands `$HOME` and `~` (`ponytail:` comment). A plugin update drops it. After an update, the check shows the `$HOME` rows as `missing` again until the port lands.
- On 2026-12-05 the operator's agent replaced `~/.codex/hooks/_common.py` with the autopilot plugin copy, so that the repaired `enforce_prd_location.py` can import. After this change, `check` gives `12 ok, 1 stale, 0 broken`, and `_common.py` stays `stale` against the aegis copy. Remove the stale row when the mapping is fixed.
- Removal, after the fixed doctor ships and its `check` gives no broken row for the original commands: put back `'/Users/bob/.local/bin/moshi-hook' codex-hook` and `bash -lc 'exec node "$HOME/.config/herdr-app/mods/revive/revive.mjs" hook'` in `hooks.json`, delete both launchers, and commit both in the buvis dotfiles repo. Both launchers carry a `ponytail:` comment that points here.

## Open questions

- Port the doctor as is and fix it in the port, or redesign the probe? Check PRD 00015 (workflow parity) before you start.
