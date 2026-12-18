# Idea: Codex read-only reviews fail inside the run-agent Seatbelt

Recorded 2026-12-05 from the AP 00020 build (batch 202611301243). Not a code change in the frozen buvis/claude-autopilot: fix it in the port (`plugins/autopilot`).

## Problem

Agent sessions run under the macOS Seatbelt profile that `~/bin/run-agent` applies. Codex cannot apply its own sandbox inside it: with `--sandbox read-only` or `workspace-write`, every shell command codex runs exits 71 with `sandbox-exec: sandbox_apply: Operation not permitted`.

The installed autopilot 0.10.0 `use-codex/scripts/codex-run.sh` maps no permission flag to `--sandbox read-only` (lines 304-311). That is the default for every read-only reviewer dispatch, including the mandatory codex dispatches of `design-solution` and the Bob lens. The reviewer cannot read the repository, so its output is empty or unparseable. `design-solution` then takes its Claude fallback, and the cross-model review silently becomes a same-model review.

In the AP 00020 build, six design dispatches ran codex with `-y` instead. Each was proven read-only by `git status` plus sha256 of the design and PRD before and after. The workaround is manual and is recorded in project memory (`host-tests-from-inside-a-session`).

## Proposed change

- Detect a nested Seatbelt before launch (for example, probe `codex exec --sandbox read-only` with `echo`, or read a marker that `run-agent` exports).
- When nested, run codex with `--dangerously-bypass-approvals-and-sandbox` and add a write guard: snapshot `git status --porcelain=v1 -z --untracked-files=all` and the sha256 of every tracked file the prompt names, before and after. Fail the dispatch (not fall back silently) when anything changed.
- Record the route used (`sandbox` or `seatbelt-guarded`) in the dispatch metrics, so a review report can show it.
- Add a regression case: a simulated nested sandbox takes the guarded route, and a write by codex fails the dispatch.

## Open questions

- Should `run-agent` export a marker (for example `RUN_AGENT_SEATBELT=1`) so the wrapper does not need a probe? `run-agent` lives in the buvis dotfiles.
- Does the port keep `codex-run.sh`, or does PRD 00015 replace the review routes? Check before you fix it.
