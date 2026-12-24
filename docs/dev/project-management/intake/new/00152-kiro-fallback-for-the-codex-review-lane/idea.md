# Idea: a Kiro fallback for the codex review lane

Status: new. Recorded 2026-12-24.

Source: follow-up of the buvis gems branch `bugfix/dot-root-shell-quoting` (PRD 00275, batch 202612201530). Extends backlog PRD 00147 (Kiro fallback for the Gemini lane), which keeps the codex lane out of scope.

## Problem

The Gemini lane reaches its model through Copilot. When the Copilot credits run out, that lane fails (PRD 00147 adds a Kiro fallback for it). The codex lane (Bob) runs the codex CLI first and falls back to Copilot. When the codex CLI is unavailable (exit 3) and the Copilot credits are gone, the lane has no route left. The standing rule is: provider quota exhaustion blocks that route, not the model family. Try another authorized route.

## Evidence

- `kiro-cli chat --list-models` (2026-12-24) lists GPT 5.6 in three variants (sol, terra, luna). The fallback id suggested in this item is `gpt-5.6-terra`. The exact id strings were not captured. Run the command again before use.
- The model id has not been run through Kiro. Two other ids (`grok-4.7`, `deepseek-3.2`) did run with `kiro-cli chat --no-interactive --model <id> "<prompt>"` and returned their answer on stdout.
- Intake item 00022 records that Kiro headless runs ignore `--effort`. A codex lane run at the wrong effort is a weaker review, and the lane would not know it.
- Intake item 00115 (seen on another branch, not on master) records that the codex lane fails to read files under the seatbelt sandbox. A Kiro route has a different file-access rule. Kiro refused to read the gitignored `docs/dev/tmp/` in the 00022 evidence.

## Open questions

- Can a headless Kiro run be held read-only and still read the staged review inputs? Needs a probe before a PRD can freeze the contract.
- How does the lane verify the effort it ran at (intake 00022: ACP, or read-back)?
- Does the credit cost of the GPT 5.6 variant justify it over a cheaper model for a lens that must stay in the OpenAI family?
- Does it reuse the `kiro` host adapter of PRD 00147, or does the codex lane need a second adapter? Build 00147 first.

## Where it belongs

`plugins/autopilot/scripts/` (host adapters and role routing), after PRD 00147. Needs `elicit-requirements`, and probably a spike, before `create-prd`.
