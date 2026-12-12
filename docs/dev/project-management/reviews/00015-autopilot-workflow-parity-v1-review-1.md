---
prd: docs/dev/project-management/prds/wip/00015-autopilot-workflow-parity-v1.md
review: 1
date: 2026-12-06
head_sha: b2ab8f9cb05adc92b4eb7e0f25ced7bddb732623
codex_thread_id: 01a24bb4-8798-70c0-bad4-9b6d48518ca0
reviewers: alice,blake,bob,carl
agents:
  alice: available
  blake: available
  bob: available
  carl: available
dispatch_rows:
  bob: bcf44192
  carl: 830e4736
---

# Review: 00015-autopilot-workflow-parity-v1

Diff range: `25d44959a0e528e3ee5039f27d895df83b921161..b2ab8f9cb05adc92b4eb7e0f25ced7bddb732623`

codex_rung_guard: not fired

Scope: full review (cycle 1), 17 of 17 tasks completed, all implemented by Claude. Consensus engine: legacy. Doubt reviewer: codex.

## Review Summary

Reviewed: 17 completed tasks
PRDs checked: 00015-autopilot-workflow-parity-v1.md

### Agent Status

- Alice: ✅ Available (Claude subagent, legacy engine)
- Blake: ✅ Available (blind lens, PRD only)
- Bob: ✅ Available on the retry (codex). The first dispatch failed: the inlined prompt held 1,496,349 characters and codex refused it at its 1,048,576-character input cap (exit 1, `input_too_large`). The retry inlined the diff without `tests/` and without the generated data files (`tools/autopilot/source-map.json`, `source-inventory.json`, `owner-classes.json`, `docs/dev/project-management/`). Bob judged R1-R3 from the context's mechanical blocks and test results; Alice, Blake and Carl read the test diff directly.
- Carl: ✅ Available (backend copilot, model gemini-3.8-flash)

Notes:

- Engram pack: ok.
- Consolidation by `consolidate_findings.py`. Two rows merged after suffix stripping (`fast-track/SKILL.md:835` with `:831`, `reports.py:125` with `:127`). Both pairs describe one defect, so the merges stand.
- Mechanical test checks absorbed: the `test_dependency_mutations` no-assertion line (R30, also R33 and R36), the `test_inventory.py` replay line (R31) and the `test_provenance.py` replay line (R32). Each row carries `mech-check` among its finders.
- Bob's VERIFY bucket (F22, F23) names no exact runnable command, so nothing was queued to a checks file.
- `review-stage` could not parse pytest counts (`counts unavailable`, exit 0). The `Tests:` line below comes from its own gate log for this cycle, `docs/dev/tmp/gate-00015c1.log`: `3850 passed, 1 skipped, 1 xfailed in 594.11s`. `autopilot verify` was not re-run, because it uses the same parser and would return the same unparsed line.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [3/4] | 🟡 | `fast-track/SKILL.md` now has 835 lines, over the 800-line limit. It had about 705 lines at the base (835 − 249 added + 119 removed). Move the dispatch or ledger detail into `references/` (`lane-dispatch.md` is the natural home). The skill also has to keep passing the `test_procedures_fast_track.py` checks, so move prose rather than headings. | plugins/autopilot/skills/fast-track/SKILL.md:835 | 12 | ALICE, BOB, CARL |
| R2 | [2/4] | 🟡 | `reports.stage_blind_inputs` copies each blind artifact to `blind_root/<basename>`. Two named blind artifacts with the same basename overwrite each other with no error. I reproduced it in a scratch dir: a `prd` at a/spec.md and a `rubric` at b/spec.md both mapped to one `spec.md` holding the rubric text, so Blake would read the rubric as the PRD. The path-substring match also does not catch non-blind artifacts that the prompt names in a different path form. | plugins/autopilot/scripts/reports.py:125 | 3 | BLAKE, CARL |
| R3 | [2/4] | ⚪ | `split_by_prompt_bytes` ends with a bare `assert size(group) <= PROMPT_CAP_BYTES`. The design asks for this check, but `python -O` strips it, and a caller who passes `limit` above the cap then gets no protection. Use an explicit `raise ValueError` instead. | plugins/autopilot/scripts/reports.py:60 | 4 | ALICE, BLAKE |
| R4 | [2/4] | ⚪ | `check_sandbox_marker` scans the whole `-o` file for the marker string. The design allows this. A codex reviewer that quotes `sandbox_apply: Operation not permitted` in its findings (for example when reviewing this very plugin, which contains the string) would exit 4. The caller then routes the lens to the native fallback instead of accepting the result. Narrowing the check would need a design decision, so this is only a note. | plugins/autopilot/skills/use-codex/scripts/codex-run.sh:257 | 5 | ALICE, BLAKE |
| R5 | [1/4] | 🟠 | F01. A local `work.task` can write dispatch records. Pat’s unmarked render command passes `--dispatch-kind` and `--dispatch-task` to the host renderer. The telemetry reference states that these flags open a ledger row. | plugins/autopilot/skills/work/SKILL.md:554 | 9 | BOB |
| R6 | [1/4] | 🟠 | F02. After two gate failures, the local REPAIR path instructs the agent to run `task-set-body` against the canonical task store. An explicit task should retry with the repaired description in memory. | plugins/autopilot/skills/work/references/gate-failure.md:41 | 9 | BOB |
| R7 | [1/4] | 🟠 | F03. Staging overrides the policy roster. Its `--roster` instructions always include Alice, Blake and Bob, and add Eve only for `fable`. This adds reviewers to solo and can omit mandatory Eve from fast-track or an OpenAI-implemented full review. | plugins/autopilot/skills/review-work-completion/SKILL.md:217 | 11 | BOB |
| R8 | [1/4] | 🟠 | F04. A correct Alice-only solo roster still reaches unconditional Blake staging. `stage_blind_inputs` indexes `prompts["blake"]`, and the final gate requires a blind-isolation line even when Blake never ran. | plugins/autopilot/skills/review-work-completion/SKILL.md:312 | 11 | BOB |
| R9 | [1/4] | 🟠 | F05. Step 4 selects Blake’s rewritten prompt, but step 5 sends every reviewer except Bob the original path from the shared staging summary. Following the dispatch step gives Blake the shared directory and leaves the isolation record inaccurate. | plugins/autopilot/skills/review-work-completion/SKILL.md:342 | 11 | BOB |
| R10 | [1/4] | 🟠 | F06. Bob’s invocation reference tells the caller to retry every nonzero exit. An exit-1 authentication failure therefore consumes the retry on the same runner, contrary to the same-model fallback rule. | plugins/autopilot/skills/review-work-completion/references/agent-invocation.md:47 | 11 | BOB |
| R11 | [1/4] | 🟠 | F07. The fast-track fallback rule covers Codex only. When Carl’s runner passes the availability probe and then fails authentication, his dispatch falls through to the generic retry and failed-lens rule. | plugins/autopilot/skills/fast-track/references/lane-dispatch.md:243 | 12 | BOB |
| R12 | [1/4] | 🟠 | F08. The runner cancels its watchdog as soon as the direct child exits, before waiting for its output readers. If a surviving subprocess retains an output descriptor, the readers can wait indefinitely after the deadline has been disarmed. | plugins/autopilot/skills/use-codex/scripts/codex-run.sh:229 | 5 | BOB |
| R13 | [1/4] | 🟠 | F09. A failed thread resume triggers a fresh Codex call for any nonzero exit other than a watchdog timeout. An authentication failure on resume repeats the same unavailable route before the caller can classify it. | plugins/autopilot/skills/use-codex/scripts/codex-run.sh:403 | 5 | BOB |
| R14 | [1/4] | 🟠 | F10. The plan byte check measures the writable `files` and task description. Ivan’s actual prompt embeds failing tests and architecture context, including Tess-owned tests explicitly excluded from `files`. A plan can pass 45,000 bytes and still dispatch the oversized prompt that D1–D3 was meant to prevent. | plugins/autopilot/skills/plan-tasks/SKILL.md:181 | 8 | BOB |
| R15 | [1/4] | 🟠 | F11. The local plan is an advertised completion-review handoff, but it contains no completion status. Step 2 reads each task’s `status` and staging asks for status-bearing task rows. A fresh reviewer given the plan alone cannot distinguish completed work from planned work. | plugins/autopilot/skills/review-work-completion/SKILL.md:146 | 11 | BOB |
| R16 | [1/4] | 🟠 | F12. The design-review classifier interpolates the output path and scripts directory directly into Python source inside a shell-quoted `-c` argument. A valid checkout path containing a quote can break the invocation or change the code executed. | plugins/autopilot/skills/design-solution/SKILL.md:257 | 7 | BOB |
| R17 | [1/4] | 🟠 | F13. The local task commit has no pathspec. Staging only task paths leaves unrelated entries already in the index, and the subsequent `git commit -m` includes them. The fast-track implementation commit already shows the path-scoped form. | plugins/autopilot/skills/work/SKILL.md:447 | 9 | BOB |
| R18 | [1/4] | 🟡 | `stage_blind_inputs` has two refusal guards with no test: "blind root already exists" and "blind root lies inside the shared artifact root". The design (§7) requires both. The only refusal test is for a non-blind artifact kind. Add one case for each guard, since either guard can regress without any test failing. | plugins/autopilot/scripts/reports.py:119 | 4 | ALICE |
| R19 | [1/4] | 🟡 | `update_helper_map.py` is now 791 lines, 9 under the limit. The diff also collapses the `unavailable = {...}` dict and an `upsert(...)` call onto single lines of about 120 characters. Those lines are unrelated to the receipt feature and are style churn, so restore the multi-line form. | tools/autopilot/update_helper_map.py:661 | 16 | ALICE |
| R20 | [1/4] | 🟡 | Scope creep in the ported codex runner: it adds a watchdog (`AUTOPILOT_CODEX_TIMEOUT`, default 1800 s, exit 124), a 1 MiB capture cap with a fifo and tee plumbing, `AUTOPILOT_NO_MISE`, and `AUTOPILOT_SANDBOX_EXEC` (a swap-in for the preflight probe binary). The PRD asks only for exit 3 (probe fails) and exit 4 (marker after a zero exit). I rg-checked the pinned source runner, which has none of these names, so they are new behavior and new knobs. CHANGELOG.md:24 advertises them as features. | plugins/autopilot/skills/use-codex/scripts/codex-run.sh:173 | 4 | BLAKE |
| R21 | [1/4] | 🟡 | The per-task review procedure says `route_unavailable` covers "an authentication failure at any exit status". `integrations.classify_runner_result` only treats auth text as unavailable on a non-zero exit. Exit 0 returns `ok` (test_integrations.py pins this), and exit 124 returns `failed` even with auth text. The prose and the code disagree about the spec'd auth-expired route. | plugins/autopilot/skills/work/references/per-task-review.md:174 | 2 | BLAKE |
| R22 | [1/4] | 🟡 | The native-fallback route that the spec requires (`autopilot:pat`, `autopilot:alice`, `autopilot:blake`, `autopilot:eve`) names agent types this package never registers. There is no `agents/` directory and plugin.json and compatibility/claude.json declare none. The personas sit under `references/personas/`, and README.md:20 says they are not agent registrations. agent-registry.md:100 still says the harness registers them under the `autopilot:` namespace. As written, "run the same role on the native agent" has no registered target in this package. | plugins/autopilot/skills/review-work-completion/references/agent-registry.md:100 | 3 | BLAKE |
| R23 | [1/4] | 🟡 | F14. `render_local_plan` silently drops `est_context_peak`, `qwen_eligible`, and `qwen_excluded_reason`, although planning computes these fields and tells downstream users they are recorded. | plugins/autopilot/scripts/reports.py:69 | 8 | BOB |
| R24 | [1/4] | 🟡 | F15. The plan renderer protects only LF continuations in field values and leaves task names verbatim. The checker uses `splitlines()`, so a multiline name or a carriage return in a description can introduce a task heading or fabricate a required field. | plugins/autopilot/scripts/reports.py:67 | 4 | BOB |
| R25 | [1/4] | 🟡 | F16. The Codex capture path discards errors from `wait` on the output jobs. The marker check also treats a `grep` read error as a clean scan. A capture failure can therefore return success with incomplete evidence. | plugins/autopilot/skills/use-codex/scripts/codex-run.sh:236 | 5 | BOB |
| R26 | [1/4] | 🟡 | F17. `relines` identifies overrides by source line across an entire skill. Two reference files with an edge on the same source line cannot receive different explicit mappings. | tools/autopilot/map_slice.py:165 | 6 | BOB |
| R27 | [1/4] | 🟡 | F18. Restoring a previously removed reference sets its `destination_line` but retains `status: "adapted-out"`. The generated row then says both that the reference exists and that adaptation removed it. | tools/autopilot/map_slice.py:178 | 6 | BOB |
| R28 | [1/4] | 🟡 | F19. The capability contract declares the completion-review output as `<prd-stem>-review.md`, while the procedure discovers prior cycles with `<prd-name>-review-*.md`. A consumer following the contract writes a review that the next cycle misses. | plugins/autopilot/contracts/capabilities.json:143 | 2 | BOB |
| R29 | [1/4] | 🟡 | F20. The shared dispatch contract says a direct `codex-run.sh` caller never sees exit 4. The shipped runner explicitly returns 4 on a sandbox marker, so callers following this reference can misclassify that result. | plugins/autopilot/skills/use-codex/references/dispatch-contract.md:61 | 7 | BOB |
| R30 | [1/4] | 🟡 | F21. The mechanical check found no assertion in `test_dependency_mutations`. A mutation that stops producing its expected closure error can leave the test green. | tests/autopilot/test_resource_closure.py:188 | 6 | BOB, mech-check |
| R31 | [1/4] | 🟡 | F22. The replay found 34 inventory tests green on the base revision. They provide no fail-first evidence for the repin. The group includes existing reconciliation invariants that can legitimately hold on both revisions. | tests/autopilot/test_inventory.py:249 | 2 | BOB, mech-check |
| R32 | [1/4] | 🟡 | F23. The resource-edge provenance test also passes on the base revision. Its replay result alone does not demonstrate coverage of the new destination-line contract. | tests/autopilot/test_provenance.py:226 | 6 | BOB, mech-check |
| R33 | [1/4] | 🟡 | The [MECH] line "test_dependency_mutations has no assertion" is a false positive: line 188 aliases the asserts (eq, yes = self.assertEqual, self.assertTrue), hiding them from static detectors. Call self.assertEqual and self.assertTrue directly and drop the alias line | tests/autopilot/test_resource_closure.py:188 | general | CARL |
| R34 | [1/4] | 🟡 | solo_escalation hardcodes "review_invalid" at line 112 rather than reading the action from matching policy rules, so non-escalate_full policy actions on other signals return none | plugins/autopilot/scripts/integrations.py:112 | 3 | CARL |
| R35 | [1/4] | ⚪ | About 46 stale "Red today" comments sit in the new procedure tests. They describe pre-change behavior and are false now that the adapted skills exist. Drop or reword them. | tests/autopilot/test_procedures_review.py:538 | general | ALICE |
| R36 | [1/4] | ⚪ | The `[MECH]` "no assertion" finding for `test_dependency_mutations` is a false positive. The test asserts through the aliases `eq` and `yes`, which the finder does not follow. The 35 base-passing tests in `test_inventory.py` and `test_provenance.py` exercise in-memory reconciliation helpers that do not depend on the repin, so they are acceptable. | tests/autopilot/test_resource_closure.py:188 | 17 | ALICE |
| R37 | [1/4] | ⚪ | The PRD "New symbols" lists `fast_track_dispatch_defects`, but no test or symbol has that name. It appears only in comments (tests/autopilot/test_procedures.py:272, tests/autopilot/test_procedures_fast_track.py:2). The behavior is covered by differently named tests, and the 351 tests in the five narrow files I ran passed. The scenario ids `provider_runner_auth_expired` and `controller_entry_not_yet_wired` also have no literal-named test. | tests/autopilot/test_procedures_fast_track.py:2 | 4 | BLAKE |
| R38 | [1/4] | ⚪ | `PRD fast-track` sends a consensus verdict mismatch: `integrations.OPTIONAL_INTEGRATIONS["gemini"]` says "skip the carl lane", while capabilities.json says `use-gemini.run` falls back to `native-agent-same-model`. The two fallback rules for the same integration differ. | plugins/autopilot/contracts/capabilities.json:1 | 5 | BLAKE |

## Alice

Seven findings (3 Medium, 4 Low), all in the table above. She read the new code (`integrations.py`, `reports.py`, `codex-run.sh`, `capabilities.json`, the helper-map modules, `map_slice.py` relines, `update_helper_map.py`) against design sections 4 to 9 and found no behavior deviation. She did not review the adapted skill prose line by line.

R1: fail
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

Eight findings (4 Medium, 4 Low), all in the table above. He confirmed the four fast-track dispatch defects are fixed, the replan floor of 65000 and the 45000-byte split, the auth route with no retry spent, the 23 commands with controller refusals at exit 3, the landed 00012 drift rows, and a passing `check-source.py` and `scripts/validate.py`.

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
B14: fail
B15: pass
B16: pass
B17: pass
B18: pass
B19: pass

## Bob

Twenty-four findings (13 High, 11 Medium), all in the table above (F01 to F24). Buckets: FIX F01-F21 and F24; VERIFY F22, F23; KNOWN none.

R1: fail
R2: fail
R3: pass
R4: fail
R6: pass
R7: fail
R8: fail
R9: fail
R10: fail
R11: pass
R12: pass
R13: fail
D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Carl

Four findings (3 Medium, 1 Low), all in the table above. Backend copilot, model gemini-3.8-flash.

R1: pass
R2: fail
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

Verdict: 38 findings
Tests: 3850 passed, 1 skipped, 1 xfailed (suite run this cycle)
