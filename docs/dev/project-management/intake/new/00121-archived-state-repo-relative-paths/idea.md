# Idea: keep every path in the archived batch state repo-relative

Recorded 2026-12-10. Moved from ovcaq PRD 00060 (Test Strategy scenario `archived_state_has_no_home_paths`) by the ovcaq backlog review of 2026-12-10 (ovcaq `audit-results/backlog-review-2026-12-10.md`, Decision walk D3). The scenario was deleted from ovcaq 00060 on the same day.

## Problem

Rule: the archived `reports/<batch>-state-final.json` stores `applied_review_batches` and every other path repo-relative.

Source autopilot 0.10.0 stored absolute home paths there. After the drain commit, that failed the public-path test in agent-skills, and the file was fixed by hand (agent-skills 930db94).

Why it moved: ovcaq PRD 00058 hands the workflow writer to the external controller here, and the archive writer (ovcaq `src/ovcaq/workflow/reports.py`) is in 00058's source retirement list. ovcaq 00060 runs after 00058, so it would test a writer that OVCAQ no longer owns.

## Proposed change

- The controller writes the archived batch state with every path repo-relative, `applied_review_batches` included.
- Regression case `archived_state_has_no_home_paths`: archive the state of a batch run from a project under a home directory, and assert that the archived file holds no absolute path.

## Open questions

- Which controller PRD takes this rule? Decide at intake triage. This item does not create a PRD.
