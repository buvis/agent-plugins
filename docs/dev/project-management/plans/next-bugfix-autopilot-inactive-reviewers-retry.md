# Plan for bugfix/autopilot-inactive-reviewers-retry

Scope: PRD 00146 only.
>>> 1a. [ ] Run the completion review of PRD 00146 until it passes
- [ ] Merge master and re-seal the delivery pins (waiting for the completion review)
  PR #41 merged on 2026-12-23 (`137b9275`). It edits the same review skill, delivery receipt and `source-map.json`.
  After the merge, re-run the receipt commands and set `package_revision`.
  Then run `tools/autopilot/update_helper_map.py`.
  Line references that moved need new `destination_line` values. See `autopilot/reports/00146-build-progress.md`.
  Run the full suite and `python3 scripts/validate.py` again.
- [ ] Open the pull request and merge it with a merge commit
