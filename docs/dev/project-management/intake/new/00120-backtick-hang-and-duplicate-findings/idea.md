# Idea: background agents hang on a backtick, and review-close cannot close a duplicate finding

Status: new. Recorded 2026-12-10 by the agent that ran the cycle 1 rework of agent-skills PRD 00182 (installed autopilot 0.10.0).

This is an intake item and not a PRD on purpose, for the same reason as intake 00086. Every prompt file that defect 1 changes is pinned byte for byte by `tools/autopilot/source-map.json`. The developer decided on 2026-11-26 to port and fix here, not to hotfix the frozen `buvis/claude-autopilot`. Spec defect 1 with the PRD that adapts the pinned work and persona prompts. Spec defect 2 with the port of the decision gate.

## Defect 1: a background agent hangs on a backtick in a Bash command

- Observed 2026-12-10: the last call of Ivan (`autopilot:worker-sonnet`, run in the background) was
  ``rg -n "use-qwen\*\*: `vet` runs a `coverage`" <repo>/CHANGELOG.md``.
  Inside double quotes the shell reads each backtick pair as a command substitution. The call stopped at a permission check, and no tool result came back. The agent changed no file. Two watchdog probes found no progress, and the orchestrator stopped the agent.
- The orchestrator hit the same trap in the same session (`rg -n -F "runs a `coverage` check"` printed `coverage: command not found`). In the foreground the call fails fast. In a background agent it hangs.
- Text: the dispatch prologue (`plugins/autopilot/skills/work/SKILL.md` § Dispatch prologue, repeated verbatim in `skills/work/references/tess-prompt.md`, `skills/work/references/tess-retry-prompt.md` and `references/personas/ivan.md`) and the shell rule in `references/personas/{alice,blake,eve,victor}.md` ban coreutils and require timeouts. They say nothing about a backtick or `$(`.
- Proposed change: add one sentence to the prologue and to each shell rule: "Never put a backtick or `$(` inside double quotes in a Bash command: the shell runs it, and a background agent waits for an approval that nobody can give. Put such text in single quotes, or search for a shorter literal without it." Change the source-map entries of the edited files from `preserved` to `adapted` and state the reason.

## Defect 2: review-close cannot close a duplicate of a two-voice fix row

- Text: `plugins/autopilot/scripts/review_close.py` `_single_voice_refusal` refuses, at the decision gate, a `fix` row with severity medium or low and fewer than two finders (`single_voice_fix`). `skills/run-autopilot/references/phase-review.md` § Settled-decisions ledger appends every discard to `{prd-stem}-ledger.json`, and review step 6 dismisses a later re-raise that the ledger settles.
- Observed 2026-12-10: R3 (one finder, Medium) reported the same defect as R1 (two finders, Medium): `vet` crashed on a missing mutant file. Consolidation did not merge the two rows. `review-close` refused R3 as `fix`. The only legal classifications left were `verify`, `discard`, `defer` and `carry`. A discard enters the ledger, so if the R1 fix had failed, the next cycle would have dismissed a re-raise of R3 as settled. The driver entered R3 as a discard, kept it out of the ledger by hand, and wrote the duplicate into the review file.
- Proposed change, option A: a `duplicate_of: <ref>` field on a row. `review-close` accepts it only when `<ref>` names a `fix` row in the same batch. The row joins that task, skips the single-voice count, and stays out of the ledger.
- Proposed change, option B: make consolidation merge findings that name the same file and symbol. Option A is deterministic. Option B is a heuristic and can still miss a pair.

## Not a defect here

The installed 0.10.0 `review-close` writes `"fable": "lost"` into `state.review_lenses` when Eve was never on the roster, and it ends dispatch rows that were already ended. This repo's `scripts/review_close.py` writes neither lenses nor dispatch rows today. When a later port adds them, write only the lenses on the roster and end each row once.

## Evidence

- agent-skills, branch `feature/qwen-eval-vet-checks`: `docs/dev/project-management/reviews/00182-qwen-eval-vet-side-effects-v1-review-1.md` (R1, R3 and the duplicate note) and `docs/dev/project-management/reviews/00182-qwen-eval-vet-side-effects-v1-ledger.json` (nine discards, R3 absent).

## Open questions

- Does a backtick inside single quotes pass the permission check with no prompt? Test it in a background agent before the sentence recommends single quotes.
- Option A, option B, or both for defect 2?
