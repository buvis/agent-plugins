---
prd: docs/dev/project-management/prds/wip/00015-autopilot-workflow-parity-v1.md
review: 3
date: 2026-12-10
head_sha: ef3cd00c87add94b9ea465530362b78f0b90f4ee
codex_thread_id: 01a24bb4-8798-70c0-bad4-9b6d48518ca0
reviewers: alice,blake,bob,carl
agents:
  alice: available
  blake: available
  bob: available
  carl: available
dispatch_rows:
  bob: cc2cd99f
  carl: ad846d2f
---

# Review: 00015-autopilot-workflow-parity-v1

Diff range: `ef5e661509e0c5bb63849a1ceca2542c224f688e..ef3cd00c87add94b9ea465530362b78f0b90f4ee`

codex_rung_guard: not fired

Scope: incremental review (cycle 3) of the cycle-2 rework, tasks 21-23 (commits `f0c442a`..`d7bd26e`; `acbed7a` and `ef3cd00` record review and autopilot state only), 23 of 23 tasks completed, all implemented by Claude. Consensus engine: legacy. Doubt reviewer: codex. Prior findings and their dispositions were passed with `--prior-findings`; the settled ledger with `--settled-ledger`.

## Review Summary

Reviewed: 3 rework tasks (21, 22, 23) against the 5 cycle-2 rows sent to rework (R1, R12, R18, R19, R20)
PRDs checked: 00015-autopilot-workflow-parity-v1.md

### Agent Status

- Alice: ✅ Available (Claude subagent, legacy engine). R1, R12 and R18 verified fixed; R19 and R20 partly resolved.
- Blake: ✅ Available (blind lens, PRD only). All 19 blind rules pass.
- Bob: ✅ Available (codex, inlined prompt of 405,245 bytes, resumed thread `01a24bb4-…`, first dispatch, no refusal).
- Carl: ✅ Available (backend copilot, model gemini-3.8-flash). No findings.

Notes:

- Engram pack: ok.
- Consolidation by `consolidate_findings.py`. It merged Alice's and Bob's R19 rows (`CHANGELOG.md:21` ~ `:19`) and their R20 rows (`:47` ~ `:32`) after suffix stripping. The lead read both pairs: each pair names the same open cycle-2 item, so the merges stand.
- Mechanical test checks: no tautological test shape in 50 test functions; the fail-first replay ran 2 touched tests and both failed against the base (`ef5e661`), so nothing to absorb.
- No cycle-2 verification-check queue exists, so nothing carries forward. Bob's VERIFY bucket is empty, so nothing was queued this cycle.
- R7 restates the cycle-1 settled deferral on `check_sandbox_marker` (design text). It reached the table because its citation is `:260`, not `:257`.
- After the reviewers, `git status --ignored` showed `__pycache__` directories under `plugins/autopilot/scripts`, `tests/autopilot` and `tools/autopilot`; they were removed with `git clean -X`.
- `review-stage` could not parse pytest counts (`counts unavailable`, exit 0). The `Tests:` line below comes from its own gate log for this cycle, `docs/dev/tmp/gate-00015c3.log`: `3917 passed, 1 skipped, 1 xfailed in 621.33s`.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [2/4] | 🟡 | R19 is only partly resolved. One bullet under `### Fixed` is still a feature that this Unreleased block adds under `### Added`. The Fixed bullet "The `use-codex` runner now checks the sandbox before it starts codex... exits 3... exits 4" covers the new `codex-run.sh`, which the Added bullet "Ship the `use-codex` runner `codex-run.sh`" already describes with the same exit 3/4 behavior. Fold it into the Added bullet and re-pin the KEPT_BULLETS digest (one entry would drop, so 91 bullets instead of 92). | plugins/autopilot/CHANGELOG.md:21 | 22 | ALICE, BOB |
| R2 | [2/4] | 🟡 | R20 is only partly resolved. Several bullets still pack five or more changes. The `design-solution`/`review-plan`/`use-codex` Added bullet (CHANGELOG.md:47) holds about six changes. The reports-helper Added bullet (CHANGELOG.md:50) grew by two more clauses in this rework, joined with semicolons. The `fast-track` Fixed bullet (CHANGELOG.md:19) gained a Carl clause. Split these the way the `work` and `review-work-completion` bullets were split. Low priority, since only wording is involved. | plugins/autopilot/CHANGELOG.md:47 | 22 | ALICE, BOB |
| R3 | [1/4] | 🟡 | Local plan renderer lets a multi-line task `name` forge task and field lines. I ran `render_local_plan` with name "a\n## Task 2: fake\n- model: opus\n- tier_reason: x\n- estimated_tokens: 1" and got a forged Task 2 section. The code comment says free text can never start a field or task line, but only field values are indented. A name that carries only `- model:`, `- tier_reason:` and `- estimated_tokens:` lines makes `check_local_plan` pass while the plan carries duplicate, forged fields. | plugins/autopilot/scripts/reports.py:66 | 1 | BLAKE |
| R4 | [1/4] | 🟡 | CHANGELOG claims the local plan's "multi-line text can never fake a task or field line". The `name` injection above contradicts it. | plugins/autopilot/CHANGELOG.md:34 | 1 | BLAKE |
| R5 | [1/4] | 🟡 | Attempt-record schema has no field for the recorded route. per-task-review.md:174 says to record `route: pat native <model>` "on the attempt record", but attempt-logging.md defines no `route` field. Its `review` field (line 80) still lists "runner unavailable" under `failed:<cause>`, with no carve-out for the auth-unavailable route that the spec says must never be recorded as `failed:<cause>`. | plugins/autopilot/skills/work/references/attempt-logging.md:80 | 2 | BLAKE |
| R6 | [1/4] | ⚪ | Local review flow records `route:` lines when the roster is built, from `available`. The runtime fallback text (`route_unavailable` leads to the native agent) never says to rewrite the lens's `route:` line, so the review file can name `codex` or `gemini` for a lens that actually ran native. The spec requires recording "the route used". | plugins/autopilot/skills/review-work-completion/SKILL.md:195 | 3 | BLAKE |
| R7 | [1/4] | ⚪ | `codex-run.sh` exits 4 if the sandbox marker appears anywhere in the `-o` file after a zero exit. This is what the spec literally asks for. A legitimate codex review that quotes the marker, for example a review of this port's own diff or tests, is misclassified `route_unavailable` and sent to the substitute, losing the codex lens. | plugins/autopilot/skills/use-codex/scripts/codex-run.sh:260 | 4 | BLAKE |
| R8 | [1/4] | ⚪ | `--controller-action NAME` accepts any string, including unknown ids and `local` or `ovcaq-required` ids, and always prints `controller-required` with exit 3. The refusal text is not checked against `capabilities.json`. It fails closed and writes nothing. | plugins/autopilot/scripts/autopilot.py:405 | 5 | BLAKE |
| R9 | [1/4] | ⚪ | `resolve_paths` does no containment check. An absolute or `..` path for kinds `packaged`, `artifact` or `caller` resolves outside its base. `stage_blind_inputs` copies whatever `row["path"]` names. Callers are trusted, so this is low risk. | plugins/autopilot/scripts/reports.py:95 | general | BLAKE |
| R10 | [1/4] | ⚪ | The acceptance name `provider_runner_auth_expired` and the scenario names `controller_entry_not_yet_wired` and `local_design_plan_artifacts` map to no test id. The checks exist under other names: `test_pat_runner_auth_failure_routes_to_the_native_agent_at_the_same_model`, `test_exit_one_auth_failure_routes_native_without_retry`, and the prose scans in `test_procedures_fast_track.py`. Most checks are regex scans over prose, so they bind documentation wording, not behavior. | tests/autopilot/test_integrations.py:120 | general | BLAKE |
| R11 | [1/4] | ⚪ | F03. `KEPT_BULLETS` still says its digests come from `5eb0de9`, but the tuple now includes digests for the cycle-2 rewrite. The comment gives future maintainers the wrong revision for reproducing the fixture. | tests/autopilot/test_procedures_exit_gate.py:392 | 22 | BOB |

### Auto-dismissed (ledger)

- [BLAKE] 🟡 Prose and classifier disagree on auth failures at exit 0. per-task-review.md says to route an "authentication failure at any exit status" to native `autopilot:pat`. `classify_runner_result` returns `ok` for exit 0 with an auth marker, and `tests/autopilot/test_integrations.py:76` pins that. A runner that prints the OAuth error and exits 0 is not caught by the classifier, so no native route is taken. | File: plugins/autopilot/skills/work/references/per-task-review.md:174 — single-voice
- [BLAKE] ⚪ Guidance conflicts across skills on how to call the consensus workflow. fast-track now says `name: review-fanout`, as spec (1) requires. review-work-completion still says "Invoke by absolute `scriptPath`, never by `name`" (SKILL.md:379-384) and ships `scriptPath` args. This is out of the strict PRD scope, but one plugin now tells operators opposite things. | File: plugins/autopilot/skills/review-work-completion/SKILL.md:379 — single-voice

## Alice

Two findings (1 Medium, 1 Low), merged into R1 and R2 above. She verified R1 (the `child_exited` reset at `codex-run.sh:218` and its regression test), R12 and R18 as fixed, and found the re-pins consistent. Narrow runs: 64 passed; 37 passed, 1 skipped (`AUTOPILOT_SOURCE_ROOT` unset).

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

Ten findings (4 Medium, 6 Low): eight in the table above (R3-R10), two auto-dismissed by the ledger. He confirmed spec items (1)-(4) of the fast-track dispatch defects, the D1-D3 replan floor and byte split, the three rosters, the capability map against the README, and a passing `scripts/validate.py`. Narrow runs: 125 and 589 passed.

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

Three findings (2 Medium, 1 Low): F01 and F02 merged into R1 and R2, F03 is R11. Buckets: FIX F01-F03; VERIFY none; KNOWN none.

R1: pass
R2: pass
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: fail
R10: pass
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

Verdict: 11 findings
Tests: 3917 passed, 1 skipped, 1 xfailed (suite run this cycle)
