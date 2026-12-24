# Idea: a review-once done session pushes to the remote

Status: new. Recorded 2026-12-24.

Source: follow-up of the buvis gems branch `bugfix/dot-root-shell-quoting` (PRD 00275, batch 202612201530).

## Problem

`autopilot review-once` runs one session for the `done` phase and exits. In that session the finalize step ran `git push` and updated the open pull request (gems PR 366). The operator did not ask for a push, and the pull request was already open for review.

The run-autopilot rules say a loop session defers pushes: a push is the operator's step, after the batch. `review-once` is not a loop. The loop-mode marker `_AUTOPILOT_LOOP` is probably unset in it, so the session took the interactive branch of the push rule. This cause is inferred from the rules text. It was not confirmed in code.

## Evidence

- The terminal output of the `review-once` run ended with a push and the line that the pull request already existed.
- `git fetch` and `git log` after that run showed the branch tip on the remote had moved.
- The operator converted the pull request back to a draft and left the remote as it was.
- The skill text for `review-once` is in `plugins/autopilot/skills/run-autopilot/SKILL.md`. The code that launches it (`cli/loop.py`) is not in this repository yet, so the fix cannot be built here until the port lands.

## Open questions

- Should `review-once` set the same marker as the loop, or a marker of its own that only blocks the push?
- Should the push be blocked in code (a hook) or only in the skill text? Text alone did not hold in this run.
- Should `review-once` print "not pushed" in its final line, so the operator sees the state without `git fetch`?

## Where it belongs

The port of `cli/loop.py` and the `review-once` verb into `plugins/autopilot`. Do not patch the frozen `buvis/claude-autopilot` repository.
