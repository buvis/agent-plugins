---
prd: docs/dev/project-management/prds/wip/00015-autopilot-workflow-parity-v1.md
review: 2
date: 2026-12-06
head_sha: ef5e661509e0c5bb63849a1ceca2542c224f688e
codex_thread_id: 01a24bb4-8798-70c0-bad4-9b6d48518ca0
reviewers: alice,blake,bob,carl
agents:
  alice: available
  blake: available
  bob: available
  carl: available
dispatch_rows:
  bob: 4f18772d
  carl: eff15593
---

# Review: 00015-autopilot-workflow-parity-v1

Diff range: `b2ab8f9cb05adc92b4eb7e0f25ced7bddb732623..ef5e661509e0c5bb63849a1ceca2542c224f688e`

codex_rung_guard: not fired

Scope: incremental review (cycle 2) of the cycle-1 rework, tasks 18-20 (commits `cf060e6`..`ef5e661`), 20 of 20 tasks completed, all implemented by Claude. Consensus engine: legacy. Doubt reviewer: codex. Prior findings and their dispositions were passed with `--prior-findings`; the settled ledger with `--settled-ledger`.

## Review Summary

Reviewed: 3 rework tasks (18, 19, 20) against the 10 cycle-1 rows sent to rework
PRDs checked: 00015-autopilot-workflow-parity-v1.md

### Agent Status

- Alice: ✅ Available (Claude subagent, legacy engine). All ten cycle-1 rework rows verified fixed.
- Blake: ✅ Available (blind lens, PRD only).
- Bob: ✅ Available (codex, inlined prompt of 493,208 bytes, resumed thread `01a24bb4-…`, first dispatch, no refusal).
- Carl: ✅ Available (backend copilot, model gemini-3.8-flash). His copilot shell ran the suite without `PYTHONDONTWRITEBYTECODE`; the `__pycache__` directories it left under `plugins/`, `scripts/`, `tests/` and `tools/` were removed with `git clean -X`.

Notes:

- Engram pack: ok.
- Consolidation by `consolidate_findings.py`. It merged two Blake rows on `integrations.py` after suffix stripping (`:32` auth markers ~ `:67` negative `retries_left`). They are two defects, so the lead split them: R4 keeps `:32`, R15 restores `:67`.
- Mechanical test checks absorbed: the `test_reports_rework_c1.py` replay line joins R12 (Bob's duplicate constants test) as `mech-check`; the `test_codex_run_watchdog_drain.py` and `test_procedures_rework_c1_prose.py` replay lines are R16 and R17.
- R18-R20 came from the PRD 00015 build session (f2), sent at the user's request during this cycle, read-only at `ef5e661`. The lead verified R18 and R19 against the files (README headings at lines 226, 250, 333, 396; CHANGELOG Fixed lines 15-23 against Added lines 28-33) and widened R19 from the four lines named to every Fixed bullet that fixes a feature this same `[Unreleased]` block adds.
- Single-voice HIGH rows were each sent to an adversarial verifier (Victor). R1 CONFIRMED (reproduced: fake codex failing `resume` then sleeping 25 s, `AUTOPILOT_CODEX_TIMEOUT=2`, exit 124 after 26 s; the control on the fresh path stopped at 2.03 s). R2 REFUTED: `review_stage.stage_review` never returns a null prompt (a failed persona preflight refuses the whole call, `review_stage.py:641-644`; every roster prompt is written or the call refuses, `:553-569`), and SKILL.md:281 and :345 already route a null prompt to the failed-reviewer path before step 4.
- Bob's VERIFY bucket is empty, so nothing was queued to a checks file.
- `review-stage` could not parse pytest counts (`counts unavailable`, exit 0). The `Tests:` line below comes from its own gate log for this cycle, `docs/dev/tmp/gate-00015c2.log`: `3917 passed, 1 skipped, 1 xfailed in 656.17s`.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [1/4] | 🟠 | F01. A failed Codex resume leaves `child_exited` in the shared capture directory. If the fresh retry hangs, its watchdog sees that stale marker and skips both TERM and KILL. The runner can wait indefinitely. | plugins/autopilot/skills/use-codex/scripts/codex-run.sh:236 | 19 | BOB |
| R2 | [1/4] | 🟠 | F02. Blake can be in the roster with a `null` staged prompt. Step 4 calls `stage_blind_inputs` before step 5 handles that failure, so `Path(None)` aborts the review before the lens failure can be recorded. | plugins/autopilot/skills/review-work-completion/SKILL.md:312 | 18 | BOB |
| R3 | [1/4] | 🟡 | `stage_blind_inputs` now sorts named rows by path length at line 136, but the global longest-first sort at line 141 makes that sort redundant. It now only fixes the order of `files`. Iterate `named` directly, or drop the key if the order is not a contract. | plugins/autopilot/scripts/reports.py:136 | 20 | ALICE |
| R4 | [1/4] | 🟡 | Auth detection recognises only two strings, both from the sonnet runner ("Failed to authenticate", "OAuth session expired") (`plugins/autopilot/scripts/integrations.py:32-35`). The PRD says "a provider runner that fails on authentication". Codex and gemini lanes classify through the same function (`plugins/autopilot/skills/fast-track/SKILL.md:473`, `plugins/autopilot/skills/fast-track/references/lane-dispatch.md:252-256`), and their own login failures would not match. Those lanes would spend the retry and then count as failed instead of routing to the native agent. | plugins/autopilot/scripts/integrations.py:32 | 3 | BLAKE |
| R5 | [1/4] | 🟡 | The same defect that task 4 fixes for fast-track is left in `review-work-completion`. `plugins/autopilot/skills/review-work-completion/SKILL.md:379` and :384 still call the consensus workflow by absolute `scriptPath` and say "never by `name`". Fast-track now calls it by `name: review-fanout` because the Workflow tool refuses `scriptPath`. The PRD's acceptance names only fast-track, so this is not a spec violation, but the two skills now contradict each other. | plugins/autopilot/skills/review-work-completion/SKILL.md:379 | 4 | BLAKE |
| R6 | [1/4] | 🟡 | F03. Blind staging still uses substring matching. A staged path written with a redundant `./` segment escapes both forms of the check. A longer filename that starts with a non-blind artifact path can also trigger a false refusal. | plugins/autopilot/scripts/reports.py:116 | 20 | BOB |
| R7 | [1/4] | 🟡 | F04. The basename check permits `Spec.md` and `spec.md`. On a case-insensitive volume, the second copy can overwrite the first, and both rewritten references then point to the same content. | plugins/autopilot/scripts/reports.py:125 | 20 | BOB |
| R8 | [1/4] | 🟡 | F05. Carl’s new fallback omits the route evidence and the `failed: model_unavailable` outcome. When the host cannot run Carl’s assigned model, the procedure gives no instruction to record the incomplete review. | plugins/autopilot/skills/fast-track/references/lane-dispatch.md:252 | 18 | BOB |
| R9 | [1/4] | 🟡 | F06. The byte pre-check now groups read-only tests and support files, then creates one implementation task per group. A group can contain only support files, or separate an implementation task from the tests it must pass. | plugins/autopilot/skills/plan-tasks/SKILL.md:181 | 18 | BOB |
| R10 | [1/4] | 🟡 | F07. The moved fast-track instructions tell a local run to close rows it never opened. The paragraph immediately above says local runs open and close no rows. | plugins/autopilot/skills/fast-track/references/lane-dispatch.md:330 | 18 | BOB |
| R11 | [1/4] | 🟡 | F08. The relined fast-track dispatch-close edge points to a prose pointer that contains no `record_dispatch.py` reference. The moved command lives in the marked lane-dispatch reference. | tools/autopilot/source-map.json:277689 | 18 | BOB |
| R12 | [2/4] | 🟡 | F09. The new prompt-cap constants test duplicates `test_prompt_and_budget_constants_match_the_design` and passed against the base. The optimized-mode test already pins the new cap behavior. | tests/autopilot/test_reports_rework_c1.py:42 | 20 | BOB, mech-check |
| R13 | [1/4] | ⚪ | The item-row section now holds two near-identical `record_item.py` forms: the usage line at line 363 and the concrete command added at line 381. Fold the added command into the usage line, or drop the usage line, so one form remains. | plugins/autopilot/skills/fast-track/references/lane-dispatch.md:381 | 18 | ALICE |
| R14 | [1/4] | ⚪ | `stage_blind_inputs` finds named artifacts by raw byte-substring match of the path in Blake's prompt (`plugins/autopilot/scripts/reports.py:116`). A bare relative path such as `x.md` also matches inside `prefix-x.md` and is rewritten there. | plugins/autopilot/scripts/reports.py:116 | 3 | BLAKE |
| R15 | [1/4] | ⚪ | `next_action` only tests `retries_left == 0` (`plugins/autopilot/scripts/integrations.py:67`). A negative `retries_left` returns a retry that spends a retry, and the argument is not validated. | plugins/autopilot/scripts/integrations.py:67 | 1 | BLAKE |
| R16 | [1/4] | 🟡 | 3 touched test(s) pass against the pre-change code: test_subprocess_that_releases_the_output_before_the_deadline_keeps_codex_code_and_output, test_codex_whose_subprocess_detaches_from_the_output_finishes_at_once_with_its_own_code | tests/autopilot/test_codex_run_watchdog_drain.py | general | mech-check |
| R17 | [1/4] | 🟡 | 2 touched test(s) pass against the pre-change code: test_section_stops_at_level_two_or_three_headings_outside_fences_only, test_gate_failure_holds_no_task_set_write_outside_a_marked_section | tests/autopilot/test_procedures_rework_c1_prose.py | general | mech-check |
| R18 | [2/4] | 🟡 | README line 3 is false. It says that only "the two local facade operations under Current local facade" and the `local` skill commands are current. But the README also documents as runnable: Local helper operations (line 250), Host adapters and guards (line 333), and the controller commands under Controller contract bundle (line 396, with scope show/add/remove). Name all current sections, or say "the operations documented from Current local facade onward". | plugins/autopilot/README.md:3 | 17 | BUILD-F2, LEAD |
| R19 | [2/4] | 🟡 | The CHANGELOG has Fixed bullets for features this same [Unreleased] block adds, and the file has no released section. Lines 15 (codex-run.sh exits 3/4) and 21 (codex runner stops at its deadline) repeat Added line 32, which ships that runner and already states both. Lines 22 and 23 (blind-root name clash, byte split over the cap) fix behavior that Added line 33 introduces. Lines 16-20 likewise fix behavior of the local review, fast-track Carl lane, plan byte check, local gate-failure path and design-review classifier that Added lines 28-31 introduce. A reader sees one feature as both new and fixed. Fold these facts into the Added bullets and drop those Fixed bullets. | plugins/autopilot/CHANGELOG.md:15 | 17 | BUILD-F2, LEAD |
| R20 | [2/4] | ⚪ | Readability. CHANGELOG bullets on lines 11, 27 and 28 each pack five or more changes into one bullet. Internal terms like "AP00015 procedure delivery receipts", "OVCAQ" and "seam" mean nothing to a plugin user. | plugins/autopilot/CHANGELOG.md:27 | 17 | BUILD-F2, LEAD |

### Auto-dismissed (ledger)

- [BLAKE] 🟡 Doc/helper contradiction on auth failures. `work/references/per-task-review.md:174` says `route_unavailable` covers "an authentication failure at any exit status". `integrations.classify_runner_result` (`plugins/autopilot/scripts/integrations.py:43-56`) detects the auth markers only on a non-zero exit other than 124. Exit 0 returns `ok` (pinned at `tests/autopilot/test_integrations.py:76`), and exit 124 returns `failed` (`tests/autopilot/test_integrations.py:65`). The fast-track text says "non-zero exit". An expired-OAuth runner that exits 124 would spend a retry and could be recorded as `review: failed:<cause>`, which the PRD forbids. | File: plugins/autopilot/skills/work/references/per-task-review.md:174 — single-voice
- [BLAKE] ⚪ `codex-run.sh` treats a quoted `sandbox_apply: Operation not permitted` in a zero-exit review as a sandbox failure and exits 4. A codex review of this very diff would quote that marker. `check_sandbox_marker` greps the whole `-o` file as well as the first 1 MiB of stdout and stderr (`plugins/autopilot/skills/use-codex/scripts/codex-run.sh:253-266`). This matches the PRD wording, but the lane would be substituted as `route_unavailable` and the real review lost. | File: plugins/autopilot/skills/use-codex/scripts/codex-run.sh:253 — single-voice
- [BLAKE] ⚪ The PRD lists `fast_track_dispatch_defects` under "New symbols", and the acceptance sections name `provider_runner_auth_expired` and `controller_entry_not_yet_wired`. No test or symbol carries those names. `fast_track_dispatch_defects` appears only in comments (`tests/autopilot/test_procedures.py:272`, `tests/autopilot/test_procedures_fast_track.py:2`). The behavior is covered by differently named tests, such as `tests/autopilot/test_integrations.py:121` and `tests/autopilot/test_procedures_review.py:482`. | File: tests/autopilot/test_procedures_fast_track.py:2 — single-voice

## Alice

Two findings (1 Medium, 1 Low), in the table above (R3, R13). She verified every cycle-1 rework row (R1, R2, R3, R6, R8, R9, R11, R12, R14, R16) as fixed and found no regression. Narrow runs: 429 passed; 178 passed, 1 skipped (`test_helper_provenance_real.py:627` needs `AUTOPILOT_SOURCE_ROOT`).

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

## Blake

Seven findings (3 Medium, 4 Low): four in the table above (R4, R5, R14, R15), three auto-dismissed by the ledger. He confirmed the four fast-track dispatch defects fixed, the replan floor and byte split, the 23-command capability map, auth-expired routing, and a passing `scripts/validate.py` (4 plugins, 16 skills). Narrow runs: 599 and 217 passed.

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

Nine findings (2 High, 7 Medium), in the table above (F01-F09 as R1, R2, R6-R12). Buckets: FIX F01-F09; VERIFY none; KNOWN none.

R1: fail
R2: fail
R3: pass
R4: fail
R6: pass
R7: fail
R8: pass
R9: fail
R10: fail
R11: pass
R12: pass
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

Verdict: 20 findings
Tests: 3917 passed, 1 skipped, 1 xfailed (suite run this cycle)
