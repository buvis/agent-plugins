---
prd: docs/dev/project-management/prds/wip/00146-autopilot-report-inactive-reviewers-v1.md
review: 1
date: 2026-12-24
head_sha: 9973f31c7da6c4a0bc5deee25b3882bdfeed52fa
codex_thread_id: 01a2a87b-8864-7242-874c-0c4696d19708
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
  eve: disabled
dispatch_rows:
  bob: b11b5484
  carl: efbf561d
---

# Review: 00146-autopilot-report-inactive-reviewers-v1

Diff range: `419cbeea4327eb32cccef116279a4370fe0abbe4..9973f31c7da6c4a0bc5deee25b3882bdfeed52fa`

codex_rung_guard: not fired

## Review notes

- Carl: unavailable. Both runs exited 1 with `Model "gemini-3.8-flash" is not available` (backend copilot). Not latched for the batch (not exit 4).
- Merges by hand: consolidate_findings.py left three pairs of the same defect apart (test pin, dispatch regression, provenance file size). They are merged in the table below.
- A first staging (cycle id 00146c1) used a python3 without pytest, so its gate did not run. The cycle was staged again as 00146c1b.
- The gate log summary (`4596 passed, 1 skipped`) was not parsed by review-stage. The Tests line is composed from `docs/dev/tmp/gate-00146c1b.log`; no last-verification record was written. The gate ran pytest on tests/autopilot under Python 3.12. `python3 scripts/validate.py` passed (4 packages, 16 skills).
- Mechanical checks: no tautological test shape. The one touched test fails against the base.
- Lead check of the contract card item: the 8 moved `destination_line` values in `tools/autopilot/source-map.json` point at the lines that hold their references.
- Bob's VERIFY item (rerun the generator alone) is not queued: command shape (two commands in a disposable checkout).

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Found By |
|-----|-----------|----------|-------|------|----------|
| R1 | [3/3] | 🟡 | The regression test does not pin the second half of Must-have 3 (active timeout, exhausted retry, substitute, still-lost dispatched reviewer). Its Carl check is met by the first sentence alone, so deleting those sentences from either document leaves the test green. | tests/autopilot/test_procedures_review.py:753 | ALICE, BLAKE, BOB |
| R2 | [2/3] | 🟡 | The dispatch-rows assertion only requires a non-empty block with no eve row. A generic persona row, a missing bob or carl row, or invented alice or blake rows still pass. | tests/autopilot/test_procedures_review.py:761 | BOB, BLAKE |
| R3 | [1/3] | 🟡 | The new section_of helper with its fence/comment strip and paragraph split duplicates helpers the test module already uses (blocks, sections, marker_rows). | tests/autopilot/test_procedures_review.py:736 | ALICE |
| R4 | [1/3] | 🟡 | Both participating reviewers in the example have the same literal dispatch-id placeholder, while the PRD asks for real dispatch IDs only. | plugins/autopilot/skills/review-work-completion/references/output-formats.md:271 | BOB |
| R5 | [1/3] | 🟡 | The build used a scratch script to move eight map entries outside the generator. Generator-only reproducibility is not shown. | docs/dev/project-management/autopilot/reports/00146-build-progress.md:21 | BOB |
| R6 | [1/3] | 🟡 | Replacing the assumptions ledger removes historical entries from PRDs 00015 and 00020. | docs/dev/project-management/meta/assumptions.md:1 | BOB |
| R7 | [1/3] | 🟡 | The nested list comprehension obscures the single-reviewers-field requirement. | tests/autopilot/test_procedures_review.py:760 | BOB |
| R8 | [1/3] | ⚪ | The review-file example says eve is disabled but its body still shows the guard as fired, which adds eve to the roster. | plugins/autopilot/skills/review-work-completion/references/output-formats.md:293 | ALICE |
| R9 | [2/3] | ⚪ | The provenance test file is over the 800-line limit. It was over before this change (848 lines, 851 now). | tests/autopilot/test_helper_provenance_real.py:115 | ALICE, BOB |
| R10 | [1/3] | ⚪ | Pre-existing: a check_review_file.py resource edge has destination_line 553, a paragraph that does not name that script. | tools/autopilot/source-map.json | ALICE |
| R11 | [1/3] | ⚪ | The rule covers only optional personas and does not define the term. A solo-lane writer can leave blake and bob out of agents, and the reader then reports them lost. PRD wording gap. | plugins/autopilot/skills/review-work-completion/SKILL.md:559 | BLAKE |
| R12 | [1/3] | ⚪ | The format text says every opened dispatch must be listed, not that only opened dispatches may be listed, or that the block is omitted when none opened. | plugins/autopilot/skills/review-work-completion/references/output-formats.md:277 | BLAKE |

## Alice

Seven rubric rules on tests, security and domain behavior passed; the file-size rule failed. Findings are in R1, R3, R8, R9, R10.

R1: pass
R2: pass
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: pass
R10: pass
R11: pass
R12: pass
R13: fail

## Blake

Blind lens, spec only. Findings are in R1, R2, R11, R12.

B1: pass
B2: pass
B3: pass
B4: pass
B5: pass
B6: pass
B7: pass
B8: pass
B9: pass
B10: pass
B11: pass
B12: pass
B13: pass
B14: pass
B15: pass
B16: pass
B17: pass
B18: pass
B19: pass

## Bob

Codex, doubt and de-slop lens. Findings are in R1, R2, R4, R5, R6, R7, R9.

R1: fail
R2: fail
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: fail
R10: pass
R11: fail
R12: pass
R13: fail

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Outcome

Converged at cycle 1: no critical or high finding. Dispositions:

- R1, R2: swept in `c0cb1dba` (task 4). Pat closed both and raised one low nit (a repeated join), not changed. Full suite after the sweep: 4596 passed, 1 skipped (`docs/dev/tmp/gate-bf4d91b.log`); validate.py and its 59 tests passed.
- R9: deferred to batch end (pre-existing file size).
- R3 to R8 and R10 to R12: discarded as single-voice, reasons in the ledger. R6 is also a false positive: the assumptions ledger is per plan.

Verdict: 12 findings

Tests: 4596 passed, 0 failed, 1 skipped (suite run this cycle)
