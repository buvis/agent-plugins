# Idea: plugin version drift needs a safe re-pin command

Status: new. Recorded 2026-12-24.

Source: follow-up of the buvis gems branch `bugfix/dot-root-shell-quoting` (PRD 00275, batch 202612201530).

## Problem

The loop pins the version of each enforcement plugin (aegis, warden) at batch selection, in `state.batch.plugin_versions`. When a plugin updates itself during the batch, the loop halts. This is by design: the batch must not run on unpinned enforcement code.

The only way forward today is by hand. The operator reads the plugin changelog, then writes the new version into `state.batch.plugin_versions` with `statectl set`. Nothing shows what changed between the old and new version. The command has the full JSON of the field, so a typo in it is easy.

## Evidence

- `autoclaude` stopped with: `plugin version drift (aegis@buvis-plugins pinned=0.4.1 now=0.5.0)`.
- `autopilot review-once` runs the same preflight, so it stopped the same way.
- The agent read the aegis 0.5.0 changelog (only added or tightened checks), then re-pinned aegis to 0.5.0 with `statectl`. The run then finished.
- The code of the guard (`plugin_drift` in `cli/loop.py`) is not in this repository yet.

## Open questions

- Shape of the fix. Options: (a) a verb `autopilot repin-plugins` that prints old and new version and the changelog path, and writes the pin only on an explicit `--yes`; (b) re-pin only at a session boundary when the loop is idle, never mid-session; (c) leave the halt as is and only print the exact `statectl` command in the halt message.
- A re-pin that needs no operator is not an option: it would remove the purpose of the guard.
- Should the re-pin refuse a downgrade, or a major-version change?

## Where it belongs

The port of `cli/loop.py` into `plugins/autopilot`. Do not patch the frozen `buvis/claude-autopilot` repository.
