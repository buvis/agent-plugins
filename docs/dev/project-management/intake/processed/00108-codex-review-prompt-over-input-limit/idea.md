# Idea: Codex review route refuses prompts over its input limit

Status: processed, specced as PRD 00108. Recorded 2026-11-30.

[Review prompt limits and subtest evidence](../../../prds/backlog/00108-autopilot-review-input-and-evidence-v1.md)

Recorded 2026-11-30 from the AP 00014 v2 attempt-3 review (batch 202611291453). Not a code change in the frozen buvis/claude-autopilot: fix it in the port, with the review-route work of PRD 00015.

## Problem

The installed autopilot 0.10.0 inlines the whole review context into the Codex prompt (`skills/run-autopilot/scripts/codex_review_run.py`, `codex exec --json`). The AP 00014 context was 2.76 MB. Codex refuses any input over 1,048,576 characters, so the Bob lens could not run on Codex. The operator ran Bob on Claude, and Carl on Gemini kept a non-Anthropic voice. The user rules allow that only as a recorded fallback.

## Proposed change

- Measure the prompt before launch. Over the Codex limit, write the context to a file in the review scratch directory and give Codex a short prompt that names the file, under the read-only sandbox.
- Record the route used (inline or file) in the review metadata.
- Add a regression case: a context over 1,048,576 characters still launches Codex, and the argv and stdin stay under the limit.

## Code findings

- AP 00015 task 5 ports `codex-run.sh`. Its plan does not port `codex_review_run.py`. The source map assigns the full-review wrapper's replacement regressions to AP 00016.
