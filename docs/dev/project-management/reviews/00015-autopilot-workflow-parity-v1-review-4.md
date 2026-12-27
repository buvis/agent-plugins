---
prd: docs/dev/project-management/prds/done/00015-autopilot-workflow-parity-v1.md
review: 4
date: 2026-12-13
head_sha: 84cd633e286485d18604a27f5207c412b602f034
codex_thread_id: 01a24bb4-8798-70c0-bad4-9b6d48518ca0
reviewers: alice,blake,bob,carl
agents:
  alice: available
  blake: available
  bob: available
  carl: available
---

# Review: 00015-autopilot-workflow-parity-v1

Diff range: `745a52304967a4ad7640871d167a73228d0fa6dd..84cd633e286485d18604a27f5207c412b602f034`

codex_rung_guard: not fired

Scope: standalone incremental review (cycle 4) of the commits made after the cycle-3 close. The PRD is closed (`prds/done/`, three cycles) and PR #32 is merged into `master` as `7d0ceda6`, so no autopilot state names it: the run passed `--prd`, `--design-doc` and a hand-written task list, wrote no workflow state, opened no dispatch row and queued no verification check. The reviewed commits are `28fb23c` (re-seal at the master merge), `b0fa6cc` (fix of cycle-3 R3 and R4), `29fb2c2` (re-mint), `df76188` and `0625674` (fixes for the nine Copilot comments C1-C9 on PR #32) and `84cd633` (re-mint). Consensus engine: legacy. Doubt reviewer: codex. Every fix commit was made in a Claude session, so the guard did not fire.

Scope decision by the lead: the range starts at the master merge commit `745a523`, not at the cycle-3 `head_sha` `ef3cd00`. The literal range from `ef3cd00` has 97 files, most of them work of other PRDs that the merge brought in. Not in the range: the cycle-3 tail sweep (`0997a09`, `7c10081`, task 24, patch-reviewed when it was made). The package, test and tool bytes of the reviewed head `84cd633` equal those of `master` at `42b3045e` (`git diff --stat` over `plugins`, `tests`, `tools` and `scripts` is empty), so every finding below applies to `master` as it is.

## Review Summary

Reviewed: 6 post-close commits against the cycle-3 rows R1-R4 and the Copilot comments C1-C9
PRDs checked: 00015-autopilot-workflow-parity-v1.md

### Agent Status

- Alice: ✅ Available (Claude subagent, legacy engine, effort high). Five findings. She found cycle-3 R1-R4 and C1, C6, C7 and C9 sound.
- Blake: ✅ Available (blind lens, PRD only, effort high). Eight findings, of which the ledger filter dismissed four and the lead restored one.
- Bob: ✅ Available (codex, inlined prompt of 349,021 bytes, resumed thread `01a24bb4-…`, first dispatch, no refusal). Seven findings.
- Carl: ✅ Available (backend copilot, model gemini-3.8-flash, 70 Copilot AI credits). No findings.

Notes:

- Engram pack: ok.
- Consolidation by `consolidate_findings.py`, with four rows changed by hand. The script merged Alice's and Bob's rows on the stale step-3 text (`SKILL.md:169` and `:219`) after suffix stripping; the lead read both and the merge stands (R1). The ledger filter dismissed Blake's finding on the `INLINED BELOW` preflight skip as "single-voice", but no ledger entry covers it (a same-file match on `codex-run.sh`). The lead restored it as R16. R17-R19 are the mechanical test checks, added by hand as the skill requires.
- The settled ledger went to staging and consolidation without its two cycle-3 entries for R3 (`reports.py:66`) and R4 (`CHANGELOG.md:34`). Both say "discarded: single-voice", but `b0fa6cc` fixed both after the close, so they would have told the reviewers not to check the fix. This commit removes them from the ledger.
- Mechanical test checks: one tautological shape in the touched tests (R17). The fail-first replay against the base `745a523` ran 29 touched tests: 22 failed at the base and 7 passed (R12, R18, R19).
- No verification-check queue and no carry-forward: both are autopilot-only. Bob's VERIFY bucket is empty.
- Carl's own shell saw one failure, `test_a_probe_failure_that_is_not_an_absent_work_tree_is_refused[probe-answers-false]` in `tests/autopilot/test_helper_map_refresh_agreement.py`. His environment carried `GIT_` variables. The lead ran that file again: 30 passed. It is not a finding.
- `review-stage` could not parse pytest counts (`counts unavailable`, exit 0). The `Tests:` line below comes from its own gate log for this cycle, `docs/dev/tmp/gate-00015c4.log`: `3967 passed, 1 skipped, 1 xfailed in 675.58s`.
- `__pycache__` directories under `plugins/autopilot`, `tests/autopilot` and `tools/autopilot`, and `tools/autopilot/source-map.json.lock`, are dated 2026-12-10 and 2026-12-11. They are older than this review and stay where they are.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/4] | 🟡 | The C3 rewrite of step 3 is partial. Stale text still describes the old CLI. Line 169 says `gather-context.sh` runs inside `review-stage` and is refused with exit 3 on an empty diff. Lines 171 and 177 say to pass `--since` to `review-stage`. Line 223 says to pass the ledger path straight to the call, and line 224 then says to pass the content. Line 220 keeps a `--since` entry although the JSON request takes `diff_text`. The packaged helper gathers no diff and takes `settled_text`. The step-6 `Tests:` composition at line 511 still reads `gate.tests_line` "computed by review-stage's reuse_verdict". That value now comes from the `test_gate_text` the caller passes. A fresh reviewer gets contradictory instructions inside one step. | plugins/autopilot/skills/review-work-completion/SKILL.md:169 | general | ALICE, BOB |
| R2 | [1/4] | 🟠 | C1 remains open. After TERM, the runner waits for the child and capture jobs, then cancels the watchdog before its delayed KILL. A tool subprocess that ignores TERM can survive exit 124 if the backend exits and the watchdog closes the capture pipes. The new tests use TERM-responsive subprocesses. | plugins/autopilot/skills/use-codex/scripts/codex-run.sh:261 | PC4 | BOB |
| R3 | [1/4] | 🟠 | The completion-review request puts staged artifacts directly in `docs/dev/tmp`, which also contains Blake's separate staging directory. `stage_blind_inputs` refuses a blind root inside the shared artifact root, so a review with Blake cannot stage his inputs as documented. | plugins/autopilot/skills/review-work-completion/SKILL.md:215 | PC4 | BOB |
| R4 | [1/4] | 🟡 | The C3 fix describes the `--stage-review` request as shipped but omits its required `schema_version: 1` key. `autopilot.py _request` raises a usage error (exit 2) without it. A caller who follows the keyword-field list at line 215 verbatim fails on the first call. The exit-code note at line 220 also names only `persona-unavailable` for exit 1. `invalid-expected-context` (review_stage.py:165) also maps to exit 1 and is missing. | plugins/autopilot/skills/review-work-completion/SKILL.md:215 | general | ALICE |
| R5 | [1/4] | 🟡 | `capture_run` now starts each run in its own session (`os.setsid`) but installs no TERM or INT trap. If the caller kills the runner (Bash-tool timeout or Ctrl-C), the EXIT trap only removes the capture dir. The codex or copilot session, with `-a` or `-y` write access, outlives the runner. Before this change it shared the caller's process group and died with it. Add a TERM/INT trap that calls `stop_run TERM` and then `stop_run KILL` on the live child. | plugins/autopilot/skills/use-codex/scripts/codex-run.sh:236 | general | ALICE |
| R6 | [1/4] | 🟡 | Four Copilot fixes ship prose only, with no test that binds them: C2 (plan-tasks honours `prd_path`), C4 (generic-agent fallback in the review, fast-track and work skills), C5 (`--diagnose --project-root`) and C8 (uncertified dirty-tree run). Reverting any of them leaves the suite green. A scan like the existing `test_procedures_*` prose checks would pin each token. | tests/autopilot/test_procedures.py | general | ALICE |
| R7 | [1/4] | 🟡 | The skill text and the classifier disagree on auth failures. per-task-review.md says an "authentication failure at any exit status" is route_unavailable. integrations.classify_runner_result only checks the auth markers when the exit code is non-zero. An exit-0 run whose output is the auth error classifies as ok, and test_integrations.py:76 pins that. The auth error text would then be taken as a review reply. In the same function, exit 124 with auth markers is classed failed, not route_unavailable. | plugins/autopilot/scripts/integrations.py:41 | Phase 1 task 2 | BLAKE |
| R8 | [1/4] | 🟡 | The branch carries features that this PRD's text does not describe. The CHANGELOG lists controller `scope show/add/remove`, per-worktree scope files, controller lifecycle/tasks/policy/jobs capabilities, host adapters and `--request-job/--bind-job/--close-child`. It also lists generated hook assets, and a codex-run.sh process-group watchdog with a 1 MiB capture cap. New runner knobs appear too: AUTOPILOT_SANDBOX_EXEC, AUTOPILOT_CODEX_TIMEOUT and AUTOPILOT_NO_MISE. Some of these may belong to other PRDs on the same branch. I cannot attribute them from the spec alone. | plugins/autopilot/CHANGELOG.md:11 | general | BLAKE |
| R9 | [1/4] | 🟡 | The generic-agent fallback tells the dispatcher to use the persona body as the prompt. That replaces the cycle-specific prompt and drops its input manifest. For Blake, it also bypasses the rewritten prompt in his blind staging directory. | plugins/autopilot/skills/review-work-completion/references/agent-registry.md:113 | PC4 | BOB |
| R10 | [1/4] | 🟡 | A suite that starts clean and introduces only foreign edits can return `dirty-tree` after execution. The new fallback branches on `dirty-tree` and path ownership alone, so it can run the suite a second time and replace the first run's evidence. | plugins/autopilot/skills/work/references/final-verification.md:126 | PC4 | BOB |
| R11 | [1/4] | 🟡 | The new changelog bullet combines caller-path selection, hook diagnostics, review staging and agent fallback. Split it into one bullet per user-visible change. | plugins/autopilot/CHANGELOG.md:12 | PC4 | BOB |
| R12 | [1/4] | 🟡 | The plan-rendering regression omits `\x1d` and `\x1e`, both boundaries recognized by `str.splitlines()`. The supplied replay also shows two cases already passed on the base. | tests/autopilot/test_reports_rework_c1.py:299 | PC2 | BOB, mech-check |
| R13 | [1/4] | ⚪ | The uncertified-run text tells the caller to report `<dirty paths>` and refers to `dirty_paths`. The `dirty-tree` refusal that `run_verification` returns carries only `error`, so the caller has to run `git status` for the paths. | plugins/autopilot/skills/work/references/final-verification.md:109 | general | ALICE |
| R14 | [1/4] | ⚪ | The auth-marker match is a plain substring test over the whole output on any non-zero exit. A reviewer that exits non-zero for another reason while quoting "Failed to authenticate" or "OAuth session expired" is routed native with no retry. Context-free markers cannot tell the two apart. | plugins/autopilot/scripts/integrations.py:48 | Phase 1 task 2 | BLAKE |
| R15 | [1/4] | ⚪ | The fast-track Bash dispatch commands use a skill-relative `../use-codex/scripts/codex-run.sh` and a bare `gemini-run.sh`. The bare gemini runner is not shipped, and the relative path fails from the project-root cwd unless the model resolves it by hand. The doc states the path bases once, but the dispatch snippets are not absolute. | plugins/autopilot/skills/fast-track/SKILL.md:440 | Phase 1 task 4 | BLAKE |
| R16 | [1/4] | 🟡 | The exit-3 preflight is skipped for any prompt that contains the text "INLINED BELOW". The check is a bare substring match on the whole prompt. A non-inlined prompt that merely embeds that phrase, such as a diff of retry-policy.md, skips the sandbox probe. Codex then runs unprobed, and only the after-the-fact exit-4 check is left. | plugins/autopilot/skills/use-codex/scripts/codex-run.sh:490 | Phase 1 task 4 | BLAKE |
| R17 | [1/4] | 🟡 | `test_dependency_mutations` has no assertion: it only proves the code does not raise. | tests/autopilot/test_resource_closure.py:188 | general | mech-check |
| R18 | [1/4] | 🟡 | 4 touched tests pass against the pre-change code: `test_codex_usage_errors_exit_1_without_running_codex`. | tests/autopilot/test_procedures.py | PC4 | mech-check |
| R19 | [1/4] | 🟡 | 1 touched test passes against the pre-change code: `test_relines_still_keeps_an_adapted_out_edge_dropped_with_an_explicit_null`. | tests/autopilot/test_resource_closure.py | PC4 | mech-check |

### Auto-dismissed (ledger)

- [BLAKE] 🟡 The codex sandbox-marker check can false-positive into exit 4. check_sandbox_marker greps the first 1 MiB of stdout and stderr, and all of the caller's -o file, for "sandbox_apply: Operation not permitted". A review whose transcript quotes that string exits 4 and is classed route_unavailable. | File: plugins/autopilot/skills/use-codex/scripts/codex-run.sh:183 (settled deferral from cycle 1, design text; the dismissal is correct)
- [BLAKE] 🟡 review-work-completion still invokes the consensus workflow by `scriptPath` and says "never by `name`". | File: plugins/autopilot/skills/review-work-completion/SKILL.md:382 (single-voice in cycle 3; the dismissal is correct, and backlog PRD 00122 now owns the call by name)
- [BLAKE] ⚪ `--controller-action <id>` prints controller-required and exits 3 for any string. | File: plugins/autopilot/scripts/autopilot.py:405 (single-voice in cycle 3; the dismissal is correct)
- The script also listed Blake's `INLINED BELOW` finding here. That dismissal was wrong, and the finding is row R16.

## Lead adjudication

The cycle did not converge: R2 and R3 are High and the lead confirmed both. This run is standalone, so the findings are reported here and to the developer. They were not written as autopilot tasks.

Confirmed, to fix on branch `bugfix/00015-review-4`:

- R2: confirmed by probe. A fake codex started a subprocess that ignores TERM. The runner returned 124 after 3 s, and the subprocess was still alive 18 s later. The main path stops the watchdog (`kill "$watchdog"`) before its KILL step runs.
- R3: confirmed by probe. `stage_blind_inputs` raised `ValueError` ("blind root ... lies inside the shared artifact root") for `artifact_root` `docs/dev/tmp` with the blind root `docs/dev/tmp/<prd-stem>-blind-<cycle>/`. The design (section 7) names the shared root `docs/dev/tmp/<prd-stem>-review-<cycle>/`.
- R5: confirmed by probe, and it is a regression from `df76188`. A TERM to the runner's process group stopped codex at the base `745a523`; at the head, codex kept running. The lead rates it High, not Medium: a killed review leaves an agent with write access alive.
- R4: confirmed by reading. `autopilot.py` `_request` requires the integer `schema_version` 1, and the skill never names it.
- R1: confirmed by reading (two voices).
- R9: confirmed by reading `agent-registry.md:110-118`. The text names the persona body as the prompt and says nothing about the staged prompt or Blake's blind copy.
- R13: confirmed by reading. The only `dirty-tree` return (`verification.py:508-509`) carries `error` alone.
- R12: confirmed. `LINE_BREAKS` has 9 of the 11 `str.splitlines()` breaks. The code is correct (it splits with `splitlines()`); only the test list is short.
- R6 and R11: accepted. The fixes above touch the same text, so each gets its scan, and the CHANGELOG bullet is split.

Not fixed, with the reason (each goes to the settled ledger):

- R10: refuted. `dirty-tree` is returned in one place only, before the suite starts (`verification.py:508-509`). A run that becomes dirty returns its result with `dirty: true`, not that error.
- R7: settled. It is the cycle-1 item on auth markers at exit 0, cited at another file. The classifier follows the PRD text.
- R8: not a defect of this PRD. The entries belong to other PRDs on `master`; the blind lens cannot attribute them.
- R14: single voice, Low. The PRD specifies a plain marker match.
- R15: single voice, Low. The skill states its path bases once, which is this package's convention for portable skills.
- R16: by design. The PRD (line 128) and the design (line 562) specify the `INLINED BELOW` marker as a substring.
- R17: false positive, already in the ledger. The test asserts through the aliases `eq` and `yes`.
- R18 and R19: facts, not defects. The seven tests guard behavior that the base already had.

## Outcome (2026-12-13, fixes after the review)

The confirmed rows are fixed on branch `bugfix/00015-review-4`. The full roster did not review these fixes. Cycle 5 must do that in a fresh session, with `--since 84cd633e`.

| Commit | Content |
|--------|---------|
| `3c4f770f` | Runner: R2 and R5. |
| `62211a2f` | Skill text: R1, R3, R4, R9, R13. Tests: R6, R12. Changelog: R11. |
| `06b0ecc8` | Patch review of `62211a2f`: 1 Medium and 6 Low, all fixed. |
| `c973f857` | Patch review of `3c4f770f`: 1 Medium and 4 Low, all fixed. |
| `eaae2810` | Re-seal: receipt at `c973f857`, source map, `OTHER_ASSETS_SHA`. |

Row results:

- R2: fixed. After a timeout the watchdog sends TERM, polls for at most 10 s, and sends KILL to what is left. The runner waits for a watchdog that has fired. A run that stops on TERM still returns at once.
- R5: fixed. The shell that starts the run traps TERM, INT and HUP and stops the run (TERM, at most 10 s, KILL). It exits 143, 130 or 129.
- R3: fixed. `artifact_root` is the shared root `docs/dev/tmp/<prd-stem>-review-<cycle>/`. A test stages with the two documented roots and runs `stage_blind_inputs`.
- R4: fixed. The field list names `schema_version`. The exit-code note names each refusal code under the exit code that the facade returns, and a test binds both.
- R1: fixed, with one limit. Two sentences are corrected in place. Two source flag lines (`--since`, `--settled-ledger`) stay verbatim, because the guard `test_each_local_review_step_keeps_most_of_its_base_lines_unmarked` holds step 3 at its floor (22 of 36 base lines). The list item after each line now says what the packaged call takes.
- R9: fixed. The fallback dispatches on the staged prompt (for Blake, the copy in his blind root).
- R13: fixed in the text only. The uncertified run names `git status --short --untracked-files=all` and `git ls-files -v`. The refusal still carries no `dirty_paths`: `test_cycle1_boundaries_verify.py:152` pins its exact shape, so a change there is a contract change and stays open as a follow-up.
- R6: fixed. Seven literal scans bind the Copilot review fixes that shipped as text.
- R11: fixed. One changelog entry for each change.
- R12: fixed. `LINE_BREAKS` has all 11 breaks.

Patch reviews: two runs of the native `autopilot:pat` agent, one for each fix commit, on a `git format-patch` file. The agent inherits the session model (Claude Fable 5.2). The Sonnet runner was not available in this session. Their two Medium findings were real:

- Runner: the traps were removed before the runner waited for a watchdog that had fired, so a signal in the 10 s grace cancelled the KILL. `test_a_signal_during_the_grace_after_the_deadline_still_ends_in_kill` failed before `c973f857` and passes after it.
- Text: `git status --short` does not show all that the dirty-tree check counts (untracked files in full, skip-worktree and assume-unchanged entries).

Fail-first evidence: the four runner tests of `3c4f770f` failed on the old runner (the survivor wrote its marker). Nine text tests of `62211a2f` failed on the old text. The grace-window test failed on `3c4f770f`.

Limits that stay:

- SIGKILL, or a signal to the runner's pid alone, still leaves the run alive. This was so before the port also.
- The guard that keeps `abort_run` from a reaped pid has no test, because a test needs a reused pid.

Checks on `eaae2810`: `pytest tests/autopilot` 3998 passed, 1 skipped, 1 xfailed (678 s). Receipt tasks, each on its own: 809, 312 and 187 passed. `update_helper_map.py --check`, `export-controller-contract.py --check`, `scripts/validate.py`, `generate_marketplace.py --check` and `unittest discover -s scripts` (59 tests) pass.

## Alice

Five findings (4 Medium, 1 Low): R1 (merged with Bob), R4, R5, R6 and R13. She verified cycle-3 R1-R4 as resolved, and C1, C6, C7 and C9 as sound, and found the receipt and map re-seals consistent with the gate result.

R1: fail
R2: pass
R3: pass
R4: fail
R6: pass
R7: pass
R8: pass
R9: pass
R10: pass
R11: pass
R12: pass
R13: pass

## Blake

Eight findings (5 Medium, 3 Low): R7, R8, R14, R15 and R16 in the table, three dismissed by the ledger. He confirmed the fast-track dispatch defects (1)-(4), the exit 3 and exit 4 paths of the codex runner, the replan floor and byte split, and that all 56 spec reference files exist. He did not run the suite again.

B1: pass
B2: pass
B3: pass
B4: pass
B5: pass
B6: fail
B7: fail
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

Seven findings (2 High, 5 Medium): R2, R3, R9, R10, R11 and R12, and one merged into R1. Buckets: FIX all seven; VERIFY none; KNOWN none.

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

Verdict: 19 findings
Tests: 3967 passed, 1 skipped, 1 xfailed (suite run this cycle)
