# Split-hygiene step reports a name that another test file imports

Status: processed, specced as PRD 00144. Recorded 2026-12-13.

Draft, no number claimed. The save waits for the end of the autopilot run of PRD 00020 in the worktree `feature-00020-autopilot-controller-review`.

## Idea (from a file)

Source file: `docs/dev/project-management/reviews/00020-autopilot-controller-review-v1-fix-pass-1.md`, open item 3, on branch `feature/00020-autopilot-controller-review` (commit `24abcd8`).

Extracted points:

- On 2026-12-13, in task 18 of PRD 00020, the split-hygiene check printed `UNUSED | tests/autopilot/controller_review_support.py:171 | PRD_SCOPE | module-level binding never read in this file` and gave exit code 1.
- `tests/autopilot/test_controller_review.py:452` imports `PRD_SCOPE` and reads it at lines 475 and 676. The report was false.
- The check is `check_split_hygiene.py` of the installed autopilot 0.10.0 (`skills/work/scripts/`). Its function `unused_bindings` counts a read in the same file only. It skips `conftest.py`, but not a shared support module below `tests/`.
- The step that follows sends a fix agent that can only delete. That deletion breaks the importer. The session saw the false report and dispatched no fix. It recorded `split_hygiene: failed:... (false positive ...)`.
- The source repository `buvis/claude-autopilot` is frozen. The repair belongs to the port in `buvis/agent-plugins`.
