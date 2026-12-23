# Plan for bugfix/autopilot-inactive-reviewers-retry

Scope: PRD 00146 only.
- [ ] Re-seal pins if PR #41 merges first (waiting for PR #41 or this branch to merge)
  PR #41 (`bugfix/00015-review-4`) edits the same review skill, delivery receipt and `source-map.json`.
  The branch that merges second refreshes the receipt and runs `tools/autopilot/update_helper_map.py`.
  Line references that moved need new `destination_line` values. See `autopilot/reports/00146-build-progress.md`.
  Use a merge commit for the pull request of this branch.
