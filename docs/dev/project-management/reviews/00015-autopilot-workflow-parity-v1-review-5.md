---
prd: docs/dev/project-management/prds/done/00015-autopilot-workflow-parity-v1.md
review: 5
date: 2026-12-13
head_sha: 9598867a8f31980be4390d7c121532f61986fefc
codex_thread_id: 01a24bb4-8798-70c0-bad4-9b6d48518ca0
reviewers: alice,blake,bob,carl
agents:
  alice: available
  blake: available
  bob: available
  carl: available
---

# Review: 00015-autopilot-workflow-parity-v1

Diff range: `84cd633e286485d18604a27f5207c412b602f034..9598867a8f31980be4390d7c121532f61986fefc`

codex_rung_guard: not fired

Scope: standalone incremental review (cycle 5) of the cycle-4 rework on branch `bugfix/00015-review-4` (PR #41): `3c4f770f` (runner R2, R5), `62211a2f` (skill text, tests, changelog), `06b0ecc8` and `c973f857` (patch reviews of those two), `eaae2810` (receipt and source-map re-seal) and `9598867a` (outcome record). The PRD is closed (`prds/done/`), so no autopilot state names it: no workflow state, no dispatch row, no verification-check queue. Consensus engine: legacy. Doubt reviewer: codex. Every fix commit was made in a Claude session, so the guard did not fire.

## Review Summary

Reviewed: 6 rework commits against cycle-4 rows R1-R6, R9, R11-R13
PRDs checked: 00015-autopilot-workflow-parity-v1.md

### Agent Status

- Alice: ✅ Available (Claude subagent, legacy engine, effort high). Three findings. All nine fixed rows hold at HEAD; she ran the four touched test files (125 passed, 1 skipped).
- Blake: ✅ Available (blind lens, PRD only, effort high). Six findings, five dismissed by the ledger. He ran 714 tests in seven files and `scripts/validate.py` (passes).
- Bob: ✅ Available (codex, inlined prompt of 421,353 bytes, resumed thread `01a24bb4-…`, first dispatch, no refusal). Seven findings.
- Carl: ✅ Available (backend copilot, model gemini-3.8-flash). No findings.

Notes:

- Engram pack: ok.
- Staging needed two re-runs: the gate command first lacked `jsonschema`, then `pyyaml` (`uv run --no-project --with pytest --with jsonschema --with pyyaml`). Each failed in about 40 s with a collection error and wrote no counts.
- `review-stage` could not parse pytest counts (`counts unavailable`, exit 0). The `Tests:` line below comes from the gate log `docs/dev/tmp/gate-00015c5.log`: `3998 passed, 1 skipped, 1 xfailed, 49288 subtests passed in 756.39s`.
- Consolidation by `consolidate_findings.py`. The script did not merge Alice's and Bob's `capture_run` size rows (R2 and R7 in its output); the lead merged them by hand (new R2). The mechanical test checks are added by hand as R11 and R12.
- Mechanical test checks: two replay lines (34 tests in `test_inventory.py` and 1 in `test_provenance.py` pass at the base). Neither file is in this diff.
- Carl's own shell failed one probe test and one config probe; the lead did not re-run them (cycle 4 showed the same `GIT_` environment effect). Not a finding.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [1/4] | 🟡 | Signal window in `capture_run`. Between the backend launch (line 287) and `arm_abort` (line 307) no trap is set, so a TERM to the runner's group in that window ends the runner and leaves the backend, which has its own session. Bob rated it 🟠; the lead downgraded it (see adjudication). | plugins/autopilot/skills/use-codex/scripts/codex-run.sh:271 | RW1 | BOB |
| R2 | [2/4] | 🟡 | `capture_run` is 61 lines (271-331), over the 50-line function limit. The rework grew it from about 42. The same file splits `finalize_codex_json_run` to stay under 50. Move the post-wait block, or the watchdog body, into a named helper. | plugins/autopilot/skills/use-codex/scripts/codex-run.sh:271 | RW1 | ALICE, BOB |
| R3 | [1/4] | 🟡 | `dispatch-contract.md:56` says an auth-expired failure (`not logged in`, `401`) must be marked FAILED with no fallback, and `use-sonnet/SKILL.md:45` applies that contract verbatim. The runner-auth route text says an auth failure is `route_unavailable`. The two disagree. | plugins/autopilot/skills/use-codex/references/dispatch-contract.md:56 | general | BLAKE |
| R4 | [1/4] | 🟡 | `abort_run` keeps `left=child` through the grace period. After bash reaps the child, the last `kill -0` or `kill -KILL` on the numeric pid could reach an unrelated process if the pid is reused. | plugins/autopilot/skills/use-codex/scripts/codex-run.sh:239 | RW4 | BOB |
| R5 | [1/4] | 🟡 | Step 3 calls the local verification the only suite run; step 6 runs it again on `counts unavailable` and calls the facade the sole writer of `last-verification.json`. | plugins/autopilot/skills/review-work-completion/SKILL.md:511 | RW2 | BOB |
| R6 | [1/4] | 🟡 | The new test keeps the obsolete imperative source lines (`--since`, `--settled-ledger`) next to their corrections, so step 3 still tells the caller to pass unsupported flags first. | tests/autopilot/test_procedures_review_c4.py:87 | RW2 | BOB |
| R7 | [1/4] | 🟡 | No `authored_file_owners` row for the new test file `test_procedures_review_c4.py` in the re-sealed source map. | tests/autopilot/test_procedures_review_c4.py:1 | RW5 | BOB |
| R8 | [1/4] | 🟡 | The AP00119 backlog PRD's re-seal task omits AP00015's procedure receipt, which pins the changelog it changes. | docs/dev/project-management/prds/backlog/00119-autopilot-select-skips-prds-done-upstream-v1.md:128 | general | BOB |
| R9 | [1/4] | ⚪ | On the codex route `capture_run` runs in a pipeline element, so a group signal ends the main shell at once and only the subshell runs `abort_run`. The runner can exit up to 10 s before codex is dead; exits 143/130/129 are reachable only on the copilot route without `-o`. A caller cannot take runner exit as proof the backend is dead. Say so in a comment or the changelog. | plugins/autopilot/skills/use-codex/scripts/codex-run.sh:232 | general | ALICE |
| R10 | [1/4] | ⚪ | `LINE_BREAKS` dropped the space after the comma and holds literal U+2028 and U+2029 characters in invisible strings. Use escapes with normal spacing. | tests/autopilot/test_reports_rework_c1.py:299 | general | ALICE |
| R11 | [1/4] | 🟡 | 34 touched tests pass against the pre-change code: `test_inventory_reconciles_with_source` and 33 more. | tests/autopilot/test_inventory.py | general | mech-check |
| R12 | [1/4] | 🟡 | 1 touched test passes against the pre-change code: `test_resource_edges_declare_packaged_external_or_informational_obligations`. | tests/autopilot/test_provenance.py | general | mech-check |

### Auto-dismissed (ledger)

- [BLAKE] 🟡 `AUTH_FAILURE_MARKERS` holds only two strings, narrower than the lane text. (integrations.py:32; single-voice, the PRD specifies a plain marker match)
- [BLAKE] ⚪ per-task-review.md says auth failure "at any exit status", the classifier checks markers at non-zero exit only. (integrations.py:47; settled in cycle 3 and 4)
- [BLAKE] ⚪ review-work-completion still invokes the consensus workflow by `scriptPath`. (SKILL.md:383; single-voice, PRD 00122 owns the call by name)
- [BLAKE] ⚪ `AUTOPILOT_SANDBOX_EXEC` and the watchdog machinery are extra surface the PRD does not name. (codex-run.sh:553; single-voice)
- [BLAKE] ⚪ `check_sandbox_marker` can false-positive into exit 4 on a quoted marker. (codex-run.sh:336; settled deferral of cycle 1, design text)

## Lead adjudication

Result: 0 Critical, 0 High after adjudication. All nine cycle-4 fixes (R1-R6, R9, R11-R13) are confirmed in place by Alice, with tests that fail on the old code. The new rows concern code size, a narrow race, and prose consistency. The cycle is not clean (12 rows), but nothing blocks a merge on correctness.

- R1: confirmed by reading `codex-run.sh:287-307`. Real but narrow: a few lines of shell between the backend fork and `arm_abort`. Before `3c4f770f` no trap existed at all, so this is a residue, not a regression, and the child's own session keeps it alive only if the signal lands in that window. Downgraded from 🟠 to 🟡. Fix when touched: arm the traps before the launch with a deferred pid.
- R2: confirmed by counting lines (271 to 331 is 61). Two voices. Fix: extract the post-wait block (Alice) or the watchdog body (Bob). Fail-first is not needed (no behavior change); the existing four watchdog tests guard it.
- R3: confirmed by reading. The text predates this PRD's rework and is not in this diff (`7d0ceda6`). Follow-up: reconcile `dispatch-contract.md:56` with the `route_unavailable` rule.
- R4: real in principle (the cycle-4 outcome already lists the untested reaped-pid guard as a limit). Pid reuse inside 10 s is not realistic on macOS. Stays a limit.
- R5: single voice, Low in effect: the second run happens only on `counts unavailable`. Follow-up wording fix.
- R6: by design. The guard test `test_each_local_review_step_keeps_most_of_its_base_lines_unmarked` forces the source flag lines to stay verbatim (cycle-4 outcome, R1 limit).
- R7: refuted. Only 9 of 147 files under `tests/autopilot` have an `authored_file_owners` row, none of them a test added by this PRD (`test_reports_rework_c1.py`, `test_procedures_exit_gate.py` have none), and `test_package.py` passes. The design line applies to the files the map seal covers.
- R8: not this PRD. The cited file is another backlog PRD (00119). Follow-up for that PRD's author: add AP00015's receipt to its re-seal task.
- R9 and R10: confirmed, Low. A comment and a formatting fix.
- R11 and R12: facts, not defects. Neither test file is in this diff; the replay base differs.

Dispositions: fix now (small, one commit): R2. Fix with R2 if cheap: R9, R10. Follow-up: R1, R3, R5, R8. Settled, to the ledger: R4, R6, R7, R11, R12.

## Outcome (2026-12-13, fixes after the review)

R2, R9 and R10 are fixed on branch `bugfix/00015-review-4`. The full roster did not review these fixes; they are a text and structure change with no behavior change.

| Commit | Content |
|--------|---------|
| `c622ff78` | R2: the post-wait block of `capture_run` moves to `finish_capture` (61 lines become 41 and 22). R9: `abort_run` says the runner can exit up to 10 s before the backend is dead on the codex route. R10: `LINE_BREAKS` uses ` ` and ` ` with normal spacing. |
| `b2223164` | Re-seal: receipt at `c622ff78`, source map, `OTHER_ASSETS_SHA` (twice: the codex-run.sh blob, then the receipt hash in the evidence). |

Patch review: one run of the native `autopilot:pat` agent on a `git format-patch` file of `c622ff78`. No findings. It confirmed the marker order, `shift 2; wait "$@"` and the 11 line breaks. The pipeline claim in the new comment I checked myself: `codex-run.sh` pipes into `capture_run` at lines 439 and 499.

No new fail-first test: the change moves code without changing behavior, and the four runner watchdog tests (TERM ignored, signal in grace, traps) guard it. `LINE_BREAKS` has the same 11 values as before.

Checks on `b2223164`: `pytest tests/autopilot` 3998 passed, 1 skipped, 1 xfailed (764 s). Receipt tasks, each on its own: 809, 312 and 187 passed. `update_helper_map.py --check`, `export-controller-contract.py --check`, `scripts/validate.py`, `generate_marketplace.py --check` and `unittest discover -s scripts` (59 tests) pass.

Still open (follow-ups in the plan): R1, R3, R5, R8; ledger rows for R4, R6, R7, R11, R12.

## Alice

Three findings (1 Medium, 2 Low): R2, R9, R10. She verified R2, R5, R3, R1, R4, R9, R13, R6, R11 and R12 of cycle 4 as fixed.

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
R12: fail
R13: pass

## Blake

Six findings (2 Medium, 4 Low): R3 in the table, five dismissed by the ledger. He confirmed the fast-track dispatch fixes, the runner exits 3 and 4, the replan fix and the capability gating.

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

Seven findings (1 High as rated, 6 Medium): R1, R2, R4, R5, R6, R7, R8. Buckets: FIX six; VERIFY none; KNOWN one (R8).

R1: fail
R2: fail
R3: pass
R4: fail
R6: pass
R7: pass
R8: pass
R9: fail
R10: fail
R11: pass
R12: fail
R13: pass
D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Carl

No findings. Backend copilot, model gemini-3.8-flash.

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
R13: pass

Verdict: 12 findings
Tests: 3998 passed, 1 skipped, 1 xfailed (suite run this cycle)
