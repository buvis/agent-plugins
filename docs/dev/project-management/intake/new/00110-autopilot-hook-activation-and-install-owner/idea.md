# Idea: give hook activation and installation an owner

Recorded 2026-11-30 from the AP 00014 v2 closeout (`reviews/00014-autopilot-host-execution-v2-closeout.md`).

## Problem

AP 00014 ships the host hook assets with `activated: false`. Every autopilot PRD in the backlog (00015, 00016, 00017) excludes publication, live installation and hold activation. So no PRD turns the hooks on, installs the plugin from this repo, or retires the installed 0.10.0 copy.

Review-1 R20 adds a known defect for that step: the Codex hook asset resolves `${AUTOPILOT_PLUGIN_ROOT}`, which no real Codex session sets (Codex exports `PLUGIN_ROOT` and `CLAUDE_PLUGIN_ROOT`). Intake 00107 records the doctor side of the same hook commands.

## Proposed change

- Write one release PRD after AP 00017 certifies the package: activate the hook registrations, fix the Codex plugin-root variable (R20), install from the marketplace on each host, run the real host probes outside the agent sandbox, and retire the installed 0.10.0 copy.

## Open questions

- One PRD, or one per host? Decide when AP 00017 is done.
- The user owns the publication decision. This idea does not authorize it.
