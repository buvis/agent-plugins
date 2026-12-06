# Assumptions ledger (batch 202611301243, PRD 00015)

## 1: Repin source to 7e17947b and land the post-pin drift ledger rows

- Initial Ivan: killed after hanging (no transcript progress for 25 min); its ASSUMPTIONS footer was lost. Work on disk was verified by the orchestrator, then whole-file ruff reflow from the stop-time formatter was reverted and only the semantic edits re-applied.
- Orchestrator: the two drift-ledger behavior rows take the expanded BEH series as BEH-567 (loop_act batch-close headline, ovcaq 00060) and BEH-568 (wave.json dual-layout path check, ovcaq 00061), parent R02.
- Continuation Ivan: row titles "Backlog blocked when every pick failed eligibility" and "`wave.json` worktree path accepts both layouts" were authored, not copied.
- Continuation Ivan: each discovery-doc row links its first anchor line (loop_act.py:223, wave.py:425).
- Continuation Ivan: map rows copy sibling BEH-088 (00060) and BEH-420 (00061) for reason, procedure, profiles and related deliveries.
- Continuation Ivan: expected_outcome reuses the sibling suffix "Preserve the complete pinned section..." although these are line anchors.
- Continuation Ivan: shifted inventory_anchor.line by +2 for UTIL rows below the inserted discovery-doc lines (nothing checks it).
- Continuation Ivan: edited the discovery inventory doc although the task allowlist does not name it (the brief did).

## 2: capabilities.json, owner classes and source_behavior_coverage

- Tess: regression scenario convention is `<repo>-<prd>-regression-<source_path>::<test_identity>`, not the design section 10 formula (14 whole-script rows break it).
- Tess: "never a path under prds/" means any `prds` path part (case-folded) or a glob matching a sample `prds/wip/` path; globs tied only to backlog/hold/done could still pass.
- Tess: commands carry exactly the 9 section-2 keys; mutates, writes and integrations are duplicate-free; refusal needs a non-blank reason after the prefix.
- Tess: an owned behavior's command skill must equal the skill directory in its `destination_procedure` (411 of 417 rows; 6 README rows and all regressions are exempt).
- Tess: an unavailable command's fallback may be any non-empty string (design allows "the command or native route that replaces it").
- Ivan: classified rows from id, anchor path and acceptance title only, without reading source sections.
- Ivan: plan-tasks lifecycle rows BEH-041, BEH-046, UTIL-077 -> persist-tasks; BEH-039 -> replan; umbrella R04, SK-03 stay local plan.
- Ivan: work.queue takes SK-04, BEH-129/131/133/134/135/144/151/438/439/440/481, OPT-022, OPT-051; work.handoff takes BEH-152, BEH-549, BEH-550, OPT-011; umbrella R06, P06 stay local.
- Ivan: dispatch-telemetry rows (BEH-544..548) and test_record_dispatch* regressions stay local work.task (ledger treated as an artifact, not lifecycle).
- Ivan: run-autopilot has no local command; session/relaunch env vars -> loop, review effort/model vars -> review-batch, the rest -> run.
- Ivan: inputs, writes, integrations and refusal wording in capabilities.json are his choices; the contract fixes only ids, availability and mutates.
- Ivan: new map asset row uses planned evidence and case id `asset-new-contracts/capabilities.json`; relines skipped (does not exist until task 6; the file has no edges).
- Orchestrator: test_package.py gains AP00015_OWNED for capabilities.json (design section 13).

## 3: integrations.py with runner classification, lens routing and solo escalation

- Orchestrator: verdict lines are `R<n>: pass` / `R<n>: fail` (review-work-completion/references/output-formats.md:51-53).
- Orchestrator: ROLE_INTEGRATION = {alice: consensus-workflow, bob: codex, carl: gemini}; a routed lens keeps its integration provider whatever the host; integration-less roles are native with provider native_provider and fallback_used False.
- Tess: a missing model raises KeyError whose message names the job; a model for a job outside the roster is ignored.
- Tess: OPTIONAL_INTEGRATIONS word checks are case-insensitive substrings; "no-op", "task tier", "alice", "carl", "predicate" belong to one rule each; the notification rule names neither claude nor native.
- Tess: with escalate_full, `signals` holds only escalating signals; a non-escalating matched rule with no review_invalid gives "none".
- Ivan: a verdict is a whole stripped line matching `R\d+: (pass|fail)` exactly; auth markers match case-sensitively.
- Ivan: diversity_gap needs implementor_diversity_guard true and every lens provider equal to implementor_provider.
- Orchestrator (Pat LOW, fixed): next_action raises ValueError for an unknown result; a negative retries_left stays unspecified.

## 4: reports.py with local plan, rendered-byte split, replan budget, path bases and blind root

- Orchestrator: render_dispatch joins fixed_text, each `FILE <path>\n<content>` block and context_text with "\n".
- Orchestrator: local plan = header, blank, not-persisted line, then `## Task <n>: <name>` with `- <field>: <value>` lines (lists as JSON); the not-persisted line is not checked.
- Orchestrator: stage_blind_inputs validates every named artifact (BLIND_KINDS allow-list) and the blind root location before writing anything.
- Orchestrator (Pat LOW, fixed): continuation lines of multi-line plan text are indented two spaces so they never start a task or field line.
- Tess: "Blake's prompt names an artifact" means its absolute path string appears in the prompt; the refusal message names the artifact path.
- Tess: split_by_prompt_bytes returns [] for no files and asserts (AssertionError) a group over PROMPT_CAP_BYTES when limit is higher.
- Ivan: no blank line between task sections; one trailing newline; the header must be line 1.
- Ivan: split is first-fit over existing groups, not last-group only.
- Ivan: the shared artifact root is the parent of Blake's prompt; copies go to blind_root/<basename>; `files` comes back longest path first.
- Ivan: resolve_paths("artifact") returns git toplevel / path unresolved; git runs with check=True and no timeout.

## 5: codex-run.sh with the sandbox preflight, capped capture and watchdog

- Orchestrator: the port's asset row has source_asset_id null and names the source in adaptation_reason, because the frozen inventory pins exactly 92 source-id assets; owner rows never carry source ids.
- Orchestrator: the 32 resource edges whose reference is codex-run.sh are packaged-resource rows pointing at the plugin copy; identity fields unchanged.
- Orchestrator: the preflight skips on any prompt containing `INLINED BELOW`; the marker check reads the capped stdout and stderr captures and the whole -o file in every mode.
- Orchestrator (Pat MEDIUM, fixed): after a watchdog timeout the capture jobs are killed rather than waited on, so a codex subprocess holding the fifos cannot delay exit 124.
- Tess: the preflight condition is about the prompt text; `INLINED BELOW` is a case-sensitive literal; the copilot backend runs no preflight; an invalid timeout's message text is not pinned.
- Tess: the 1 MiB cap is exactly 1048576 bytes per stream; a marker ending at that byte counts as inside; a nonzero codex exit passes through even with the marker.
- Tess: the watchdog KILL 10 s after TERM, the cap on the resume path and a successful resume are untested.

## 6: closure and package tests for the header, markers and destination lines; relines

- Orchestrator: test helpers moved verbatim to tests/autopilot/procedure_checks.py to keep test_procedures.py under 800 lines; test node ids unchanged.
- Orchestrator: an invalid relines --map entry (bad line, extra nulls, shared target, unknown or repeated key) exits 2, names the source line, leaves the map byte-unchanged.
- Orchestrator: relines --write writes with encode() under the map lock with an atomic replace, and sets status adapted-out on each null line.
- Orchestrator: fenced code lines are scanned for lifecycle tokens and placeholders; a `#` line inside a fence is not a heading.
- Orchestrator: a gated SKILL.md keeps the old gate check until task 17; the 7 whole-tree closure defects predate the task.
- Tess: relines CLI is `--map <file> relines --skill <name> --package-root <root> [--map <src>=<dst|null>] [--write]`; occurrences are substring matches.
- Tess: a section marker covers its subsections; the first non-blank body line is the marker line; markers may name another skill's id.
- Tess: HOST_PATH_ALLOWLIST keys are paths relative to plugins/autopilot/skills; a whole skill directory is skipped while its SKILL.md is gated.
- Tess: the rule that unshipped skills/*/scripts/ helpers appear only in marked sections has no test.
- Ivan: relines handles only edges with an int source_line; a --map key applies across the skill's groups; a non-int --map value exits 1.
- Ivan: an edge passes the marker check when any marker in its enclosing section stack is valid.

## 7: design-solution, review-plan, use-codex, use-sonnet and use-gemini

- Orchestrator: in these five skills every marker names a command of the same skill; a marker under an H1 does not count (whole-file marker).
- Orchestrator: each adapted file keeps every gated heading and >= 70% of its other non-blank lines verbatim; HTML comments never satisfy a required literal.
- Orchestrator: every file under skills/<s>/ is adapted (edges matched by destination_line) once skills/<s>/SKILL.md is ungated.
- Orchestrator: a new edge has source_line null and an int destination_line >= 1; test_provenance.py updated to that (design section 13).
- Orchestrator: design-solution waits for codex with one bounded 570 s poll on `{out}.exit` (the runner's exit code); a missing `{out}` reads as empty output.
- Orchestrator (open, task 17): entry_point_gate and evidence of adapted asset rows still describe the old refusal gate; the re-seal must set them truthfully.
- Orchestrator (open): `relines --map` keys are skill-wide source lines and collide across files or edges on one line; adaptation scripts call reline_group directly.
- Ivan: section_plan keeps one entry per source section; unchanged sections say "Retained".
- Ivan: cardinal-sins.md, question-examples.md and host-markers.md needed no change and stay preserved.
- Ivan: two null placements (design-solution:225 codex-run.sh, use-gemini:9 gemini-run.sh) use the file-wide count drop, not relines' per-group count.
- Ivan: use-codex names its runner once through a CODEX_RUN variable.
- Tess: "names the fallback" = `native-agent-same-model` plus `route: <role> native <model>`; review-plan's frontmatter is byte-identical.

## 8: plan-tasks

- Orchestrator: tests live in tests/autopilot/test_procedures_plan_tasks.py (test_procedures.py is at the 800-line limit).
- Orchestrator: step 5.5 keeps its stall rules (`planned > 15`, `expansion > 3.0`, unlisted modules) unmarked as the local plan-expansion recommendation; the controller check-plan run, its exit codes and `--ceiling` sit in a marked `####` subsection.
- Orchestrator: step 2.5 (replan) uses the Policy reference form so a local run skips it instead of stopping.
- Tess: `plans/<prd-stem>-tasks.md` must appear as its own token; a longer prefixed path fails the regex, so step 6 names the base directory separately.
- Tess: any unmarked line naming `replan-context`, `state file` or a `docs/dev/project-management/autopilot` path fails; `45000`/`55000` must be written digit-bounded.
- Tess: the only helper-scan exemption is the ```json `files` array example.
- Ivan: a local run takes the design doc path from the caller, then the designs/ glob; `state.design_doc` is no longer read.
- Ivan: the local plan file goes under `docs/dev/project-management/plans/` (capabilities.json `writes`).
- Ivan: on a local run an unsplittable task is reported in the step-6 summary, not written to state.
- Ivan: edges are placed on the new line that still holds the old source line verbatim; 8 edges are adapted-out (list-prds.sh, rules/tools.md, cli/routing.py, cli/policy.py, the ~/.claude transcript path, classify_tier.py x4).

## 9: work

- Orchestrator: task 9 ran as pieces 9b/9c/9d/9a and fix rounds 9f/9g/9h (one implementor could not fit the 189 KB of target files); docs/dev/tmp/ivan9_generate.py places every map edge, one PIECES block per piece, merged by merged_pieces().
- Orchestrator: the 18 work references outside task 9's files stay in procedure_checks.PENDING_ADAPTATION until task 10.
- Orchestrator: unshipped helpers (render_prompt.py, sonnet-run.sh, parse_review.py, check_qwen_output.py, check_reflow.py, check_split_hygiene.py, diagnose_task.py, record_dispatch.py) run only in `work.queue` subsections; only the controller loop runs them. The local path builds prompts by hand, runs Pat natively, checks Pat's reply against the reporting contract, counts reflow hunks and reads split test files by hand, and does not route to Qwen.
- Orchestrator: in SKILL.md steps 2.7, 3 and 5.7 the render fence stays unmarked with `<prompt renderer>` as its first word; marking it would drop step 2.7 below its 60% local share.
- Orchestrator: the helper scan counts a bare script that is a line's first word, or that prose tells the agent to run within 40 characters, as an unshipped helper; the step-share count drops lifecycle, queue and handoff token lines.
- Orchestrator: a local run records skips, stalls and causes in the task's evidence and the run report; stall_reason, attempt entries and autonomous_decisions are controller writes.
- Ivan: a section marked `work.queue` inside the `work.handoff` step 6.5 procedure (step h) is accepted, because step h writes state through statectl.
- Ivan: the evidence sentence names `../../scripts/verification.py` with a new packaged-resource edge.
- Deferred LOW (Pat cycle 1): test_procedures_work_runtime.py imports helpers from test_procedures_work.py; move shared checks into procedure_checks.py or a work_checks.py.
- Deferred LOW (Pat cycle 1): the unmarked-line scans repeat; one predicate helper would remove it.
- Deferred LOW (Pat cycle 2): per-task-review.md's local malformed-reply branch points at the marked § Parsed result for its correction text.
- Deferred LOW (Pat cycle 2): per-task-review.md's runner-failure bullet says "on the attempt record" where its neighbours say "the task's evidence"; "attempt record" is not a queue token.
- Deferred LOW (Pat cycle 2): the step-share count dropping queue-token lines lets a step mark such a line without losing share; cover_errors still guards the marker.

## 10: work references

- Orchestrator: task 10 ran as pieces 10a (providers), 10b (rationale, deslop, style gate, test author, rework) and 10c (the rest plus emptying PENDING_ADAPTATION); docs/dev/tmp/ivan10_generate.py places every map edge, one PIECES block per piece, plus an optional "preserved" list for unchanged files with edges.
- Orchestrator: test_procedures_work.gated_lines() now covers every work reference, so a base line kept verbatim is exempt from the line bans; this let the style-gate "do NOT dispatch Ivan" rule be pinned in KEPT_RULES.
- Orchestrator: a host without Qwen, Gemini or Codex runs the task on Claude at the task's tier (codex-integration's reviewer role as the native agent at the same model) and drops no mandatory review lens.
- Orchestrator: a host without the style-limit checker takes the exit-2 path (`failed:`, no fixer); without the shape detector or split-hygiene checker it checks by reading; without `prompts/de-sloppify.md` it fills the catalog with `(no catalog on this host)`.
- Orchestrator: task splitting records subtasks and the original task's state in the task's evidence; `task-add`, `blocked_by` and the status write sit under `work.queue`.
- Orchestrator: the step-5.6 deslop pass hung with no edits and was killed after two no-progress probes; self_deslop is `timeout`, Pat reviewed the same lines.
- Ivan: unchanged files with edges (pat-rerun-prompt.md, tess-prompt.md) keep `disposition: preserved`, with destination_line equal to source_line.
- Ivan: `place_edges` takes an int needle for an explicit line, because test-author-prompt.md line 8 is a substring of line 96.
- Rejected LOW (Pat cycle 1): `../use-codex/scripts/codex-run.sh` is correct; work/SKILL.md line 9 states every packaged path is relative to the skill folder.
- Rejected LOW (Pat cycle 1): design-rationale.md row 18 sits in a marked copy of the table header; the controller row must be marked and the split table stays valid.
- Deferred LOW (Pat cycle 1): unmarked prose in gemini-integration.md, qwen-integration.md and self-deslop-prompt.md still names `state.tasks[i].model`, `state.qwen_preflight` and `state.batch.id`; say "the task's tier" and mark the batch-cache intro.
- Deferred LOW (Pat cycle 1): qwen-integration.md states the post-exit output guard twice (unmarked reading check and the marked helper section); keep one rule and a pointer.
- Deferred LOW (Pat cycle 1): the LENS_KEPT and LENS_BAN regexes in test_procedures_work_refs.py are hard to read; comment them or use phrase lists.

## 11: review-work-completion and review-blindly

- Orchestrator: task 11 ran as pieces 11a-1, 11a-2, 11b-1 and 11b-2; docs/dev/tmp/ivan11_generate.py places every map edge in PIECES blocks 11a (SKILL.md), 11b (references) and 11c (review-blindly).
- Orchestrator: every dispatch carries a SHELL RULE (no backtick or `$(` in a Bash command); two Tess runs and one deslop stalled on an approval nobody saw.
- Orchestrator: the package ships no `consolidate_findings.py`, `check_review_file.py` or `sonnet-run.sh`; the local review consolidates findings by hand, checks the review file by reading it against output-formats.md, and runs Blake as the native agent at Sonnet (`route: blake native sonnet`).
- Orchestrator: the local roster takes `implementor_provider` from the caller or the task files and treats an unknown implementor as the native provider; `codex_rung_guard: fired (N ...)` takes N from the caller or the task files, else 1.
- Ivan: bare helper names on unmarked explanatory lines are allowed when the closure scan does not treat them as a dependency; their unavailable edges stay placed.
- Ivan: agent-invocation.md line 44 says `<the cycle-1 command above> --resume-thread`, to avoid two edges with the same identity.
- Ivan: Blake's prompt file stays at `docs/dev/project-management/reviews/.blind-reviewer-prompt.md`, read only by the staging step; the staged copy in the blind root is the only one he gets.
- Ivan: the review-blindly asset row keeps its `entry_point_gate` as is; task 17 sets it.
- Rejected LOW (Pat cycle 1): renaming the review-blindly heading "(Sonnet, direct foreground CLI)"; the preservation guard requires base headings verbatim and the body states the native route.
- Rejected LOW (Pat cycle 1): cutting the override, undoing and exposure heuristics in test_procedures_review.py; they close Devon's five exploit variants (the cumulative variant fails 13 tests).
- Deferred LOW (Pat cycle 1): test_procedures.py imports `RWC` and `entry_errors` from test_procedures_review.py; move `entry_errors` into procedure_checks.py.
- Deferred nit (deslop): a double blank line near line 62 of review-blindly/SKILL.md.

## 12: fast-track and intake 00086

- Orchestrator: the new fast_track_dispatch_defects parts (1), (2) and (4) live in tests/autopilot/test_procedures_fast_track.py, because test_procedures.py is at 790 of 800 lines; part (3) stays in test_procedures.py.
- Orchestrator: task 12 ran as pieces 12a (SKILL.md, intake status) and 12b (lane-dispatch.md, spec-card.md); docs/dev/tmp/ivan12_generate.py places every map edge.
- Orchestrator: the base files disagreed on a loop session (lane-dispatch.md "the lane refuses", SKILL.md dispatches a Watcher); SKILL.md is the main procedure and holds the newer Watcher rule, so lane-dispatch.md now points at it.
- Orchestrator: a host without Python classifies a codex result by reading: exit 0 with every R{n} fail and a "cannot verify" line is refusal_shape; exit 3, exit 4, or non-zero with an auth failure is route_unavailable.
- Ivan: a local run keeps no dispatch or item ledger; row sentences with no lifecycle token stay unmarked, and one local sentence per file covers them.
- Ivan: unshipped helpers are named by placeholder (<prompt renderer>, <card parser>, <lane planner>, <mechanical-facts helper>) with a by-hand route; their host commands sit once in SKILL.md § Controller helpers.
- Ivan: the local worktree check is `git status --porcelain` (paths outside docs/dev/); the controller's dirty check sits in § Controller loop session.
- Ivan: no edge for `../../references/personas/<persona>.md`, a placeholder template that cannot resolve.
- Rejected LOW (Pat cycle 1): naming `_AUTOPILOT_LOOP` in the unmarked precondition; the flag is controller state and a plain host has no loop session.
- Rejected LOW (Pat cycle 1): placeholders for `gemini-run.sh` and `consolidate_findings.py`; the CLI-lane guard keeps the base gemini dispatch block, and the prose beside each command gives the by-hand route.
- Deferred LOW (Pat cycle 1): test_procedures_fast_track.py word-list heuristics and line-wrap-dependent KEPT_RULES needles (whitespace-normalise the match); the design test-plan row (line 900) still names test_procedures.py for parts (1), (2), (4).

## 13: run-autopilot and its phase gates

- Orchestrator: run-autopilot has no local command, so the adaptation marks every section with its command and keeps every base body line verbatim in its section; Devon's correct `base` variant (scratchpad gen13.py) was the starting point.
- Tess: `# Autopilot`'s two-line summary is exempt from coverage; `.wave` and `.review-batch` may use the Policy reference form, `.run` and `.status` must use Requires; `### Batch-End Review` may carry `.review-batch` but need not.
- Ivan: the compatibility line names no file path and says run, status and review-batch print the controller action while loop and wave need OVCAQ; the review-batch marker uses the Requires form.
- Ivan: SKILL.md edges are placed by a computed base-to-new line mapping (difflib blocks, verbatim-line check); one new edge for `../../scripts/autopilot.py` on the header, none for `../../contracts/capabilities.json`, as in the other ungated skills.
- Ivan: each phase file's H1 paragraph moves under a new marked `## Overview`; its H1 section_plan entry explains that.
- Fixed LOW (Pat cycle 1): `### Batch preflight` is `run-autopilot.loop` (ovcaq-required) and is pinned in LOOP_SECTIONS.
- Rejected LOW (Pat cycle 1): no review-batch marker on Batch-End Review, because it also runs at the end of every interactive run; no split of the Entry Points list, because its bullets must stay verbatim; QUEUE and BATCH are used by fixture tests.

## 14: recovery, state-schema and the replan floor (D1-D3)

- Orchestrator: the D1-D3 tests live in tests/autopilot/test_procedures_recovery.py, because test_procedures.py is at 790 of 800 lines.
- Orchestrator: the task-13 pending test now compares skill_files with every run-autopilot Markdown file that is not pending, so each later adaptation task needs no edit to it; the PENDING literal stays the pin.
- Tess: the replan text is checked only in recovery.md's work-phase abort section and the state-schema `replan_count` row; the 40K, `max(40000` and "30K overhead" bans apply to the whole file.
- Tess: the loop stall section's two subsections inherit its `run-autopilot.loop` marker; the text under each H1 sits in a new marked section, with no coverage exemption.
- Ivan: the re-split sentence sits inside step 3 of the Budget floor guard (design line 461), before the `replan_count > 5` rule, not after "Interactively, PAUSE:".
- Ivan: the new section under each H1 is `## Overview`, as in the task-13 phase gates.
- Fixed MEDIUM (Pat cycle 1): the replan directive's "Budget halves each replan attempt." now says `reports.replan_budget` sets the budget (75000, then 65000); no base halving line is exempt from the schedule scan.
- Rejected LOW (Pat cycle 1): an explicit per-task file list in the pending test; it would make every adaptation task edit a task-13 test.
- Deferred LOW (Pat cycle 1): test_procedures_recovery.py's overlapping scanners (replan_prose_errors and schedule_errors, BUDGET_ONLY and HALVE) and its imports of private helpers from other test files; move the shared scanners to procedure_checks.py and merge them.

## 15: the remaining run-autopilot references

- Orchestrator: the tests live in tests/autopilot/test_procedures_run_autopilot_refs.py; PENDING_ADAPTATION is now empty, and the task-14 pin of the scanned files became a subset check so later adaptations do not break it.
- Tess: the loop-body check triggers on `autoclaude`, `_AUTOPILOT_LOOP`, `tracon`, "loop mode" and "the loop"; headless and unattended sections were pinned to loop by reading their bodies.
- Tess: dashboard-format.md routes to `run-autopilot.loop` as a whole (tracon is the loop's front end), except `## State contract`, which is Requires run.
- Tess: lane-fast-track and lane-solo are Requires files (both open with "The procedure Phase 0 step 5.5 follows"); waves.md uses the Policy reference form, as SKILL.md's wave marker does; `## Alice` / `## Blake` in the lane files sit inside code fences and are not sections.
- Tess: the only new heading allowed is one `## Overview` directly after each H1; no section needed a split.
- Deslop: 11 H3 markers that repeated their parent's marker were removed; those subsections inherit the parent's marker, and their map reasons say so.
- Data note (Ivan): six waves.md edges record a source_line 3 lower than their reference in the package base 6c26674 (recorded lines 132, 181, 243, 248 twice, 249); they are placed by needle and their identity fields are unchanged. Task 17 checks them against the upstream source.
- Fixed LOW (Pat cycle 1): audit-log-format's decisions.md projection and decision-framework's Decision Logging and Presenting Escalated Issues are Requires run, not prose; the pending test's name now says no file is pending.
- Rejected LOW (Pat cycle 1): dashboard-format's `## Overview` stays loop (its `autopilot status` pointer is a cross-reference); `numbers` and `line_no` are both needed (every occurrence vs one).
- Kept LOW (Pat cycle 1): test_a_loop_or_wave_reference_pins_the_command_of_every_section duplicates the route scan's pins for ovcaq files; it stays as a table self-check.

## 16: the procedure receipt kind in the helper map generator

- Tess: "one named problem" means exactly one string per broken rule, naming the field or the bad path; a procedure receipt that lists a HELPER_TARGETS file is refused, not ignored, because is_procedure_path is false for it.
- Tess: a re-listed README or CHANGELOG takes the file-self evidence form refresh_listed_rows writes ({status passed, artifact_id path, artifact_sha256 file sha, tested_package_revision of the 00015 receipt}); other listed rows cite the receipt.
- Tess: new 00015 asset rows have the asset_row key set with source_asset_id None; owner rows are added only for listed paths that had no asset row; existing owner rows (CHANGELOG, 00012) keep their delivery_prd.
- Tess: the probe showed the 00018 successor check also flagged README when the host listed it, so the exemption applies to every earlier check (successor skips host-listed and procedure-listed paths; host skips procedure-listed paths).
- Tess: acceptance criterion 5 (no supervisor, no helper-owned writer) is pinned by test_inventory.py::test_source_behavior_coverage and test_helper_provenance.py::test_writers_and_supervisors_stay_controller_only; no new test.
- Ivan: the procedure wiring lives in the new tools/autopilot/helper_map_procedure.py; update_helper_map.py loads helper_map_successor through it (one module object) and sits at exactly the 800-line cap. Further growth goes into helper_map_procedure.py, or update_helper_map.py is split first.
- Ivan: the default receipt is used only when the file exists under --root (as the 00018 and 00014 defaults); an explicit missing path fails (pinned after Pat's review).
- Fixed LOW (Pat cycle 1): a test for the explicit missing receipt; the duplicate revision constant replaced by the existing inline pattern. Fixed LOW (rerun): the test comment states only the rule.
- Rejected LOW (Pat cycle 1): the joined long lines in update_helper_map.py (at most 120 characters) keep the 800-line cap and apply() under 50 lines.
- Deferred LOW (Pat cycle 1): validate_procedure_receipts repeats the schema, revision, tasks and real_host rules of validate_receipts (list return vs raise); merging them means list-returning shared helpers and a change to the AP00013 validator.

## 17: capabilities docs, inventory, re-seal and exit gate

- Tess: every test-strategy row was already covered except no_plugin_supervisor (new, in tests/autopilot/test_procedures_exit_gate.py) and the gated-skill allowances (removed: procedure_checks.adapted_skill_dir asserts, test_package drops the GATE_SIZE/GATE_SHA restore, closure_errors checks every SKILL.md header). optional_integrations_absent names each fallback; the Qwen, engram, catchup and notification outcomes have no code interface, so no outcome test was invented.
- Tess: the supervisor scan is lexical; a claude -p argv built in a helper that a loop elsewhere calls is not detected.
- Tess: the README and CHANGELOG baselines are digests from 5eb0de9 (README_SURFACE_SHA, HISTORICAL_BODIES, KEPT_BULLETS: 83 bullets, the two script-path bullets excluded). A later correct edit to the README outside the section or to an old [Unreleased] bullet must re-pin them (deferred to the PRD review, Pat LOW).
- Ivan A: the `## Skill command capabilities` section sits at the end of the README so no README resource edge moves; controller rows drop the "local procedure only" half of their refusal, because "local" on a non-local row fails the availability check.
- Orchestrator: five packaged-resource edges (tasks 11-12) name the references/personas/ directory; test_package now accepts a reference ending in / when its path is a non-empty directory inside the package (Pat LOW kept: members are not listed).
- Ivan B: the receipt lists the 63 package files changed since 03cbea7 and records three real runs; it was re-minted at 09dca1f after the README line 3 fix (763, 312, 185 passed). Only the 63 rows' evidence changed in the map; FROZEN behaviors changed by 20 anchor-only rows plus 3 added (task-1 source re-pin), resource_edges by the relines destination_line work and 78 new null-source_line edges, regression_cases by 27 removed and 33 added re-pin rows; REFRESHED_STABLE unchanged.
- Ivan B: six waves.md edges keep source_line values that count the pre-task-1 source pin (e960ef1); one is in frozen_edges.txt, so none was changed.
- Pre-existing: test_resource_closure.py::test_dependency_mutations has no assertion (tautology detector); not this task's change.
- Rejected MEDIUM (Pat): `git show d2070148` in two tests; CI's autopilot job checks out with fetch-depth 0 and four other test files already read old commits (a history rewrite that drops them breaks all alike).
- Rejected LOW (Pat rerun): "Current local facade" in README line 3 names an existing heading (README line 226).
- Fixed LOW (Pat): README line 3 wording; ADDED needles bound to "reports helper"/"integrations helper"; the provenance test requires the receipt the map cites. Kept LOW: the duplicate codex-run facts (Added ships the runner, Fixed records the 00086 fix), the exit-gate file's regex weight, the re-pin comment without a row-level test.

## 18: cycle-1 prose fixes (R1, R6, R8, R9, R11, R14, R16)

- Orchestrator: `state.tasks` stays out of LIFECYCLE_TOKENS (the R6 finding asked for it); it matches 31 read-only lines across work/, plan-tasks and review-work-completion, and it is not a write token. `task-set-body` and `task-set-meta` flag exactly the four unmarked lines of the finding.
- Orchestrator: Devon skipped as `skipped:prose`; the only non-`_prose.py` test change is the two-token tuple edit, which the prose file pins.
- Orchestrator: split hygiene reported 13 UNUSED bindings in `procedure_checks.py`; false positive (a shared helper whose names other test modules import), no deletion dispatched.
- Tess: the R8 staging pin reads the first paragraph that names `reports.stage_blind_inputs`; the gate pin requires "when Blake ran" in every clause that names the `blind_isolation` line; the R11 Carl section includes its `#### Controller row: carl` subsection.
- Ivan: `map_slice.py relines` refused every skill in preview (ambiguous pre-existing edges), so a scratch script moved each row to the one new line with its HEAD text and updated seven asset digests; five rows were set by hand (fast-track SKILL.md 769/781/793 to the § Controller ledgers pointer lines 761/762, 627 to 622; review SKILL.md 343 to 345).
- Ivan: the R16 one-liner writes its arguments as `<shell-quoted ...>` placeholders; the fast-track kinds list (`fast-track:tess` ... `fast-track:delta`) moved out of SKILL.md with the controller ledgers text and now lives only in the per-lane controller rows.

## 19: codex-run.sh drain deadline (R12)

- Tess: the upper bounds keep the 10 s TERM-to-KILL grace (timeout + 12) where codex itself hangs; a codex that already exited gets no grace, so its drain bound is timeout + 2. Late output from a holder that lets go before the deadline must reach the caller. Thread mode is not covered (its fake needs THREAD_BODY and the timeout behavior there is unspecified).
- Devon broke the first tests 8 ways (fixed drain delay, drain restarted at codex exit, no end-of-output watch, lost or delayed output); Tess strengthened all 8.
- Ivan: no source-map `destination_line` points into codex-run.sh, so only its asset digest changed; the main path's post-timeout reader kill was removed because the watchdog now kills the readers.
- Pat: MEDIUM (watchdog could signal a reaped, reused pid) fixed with a `child_exited` marker; a tiny check-then-kill window remains. LOW (orphaned sleep) rejected: the watchdog's TERM trap kills its jobs.

## 20: reports.py blind staging and byte split (R2, R3), and the cycle re-seal

- Tess: a group of exactly 50000 bytes is allowed; above the cap with a higher caller limit, files pack into groups of at most 50000 bytes instead of raising; an artifact the prompt does not name never causes a basename clash; the `-O` probe uses `sys.executable -O`. Bodies for card, repo-tree and test-results are invented test text.
- Devon broke the first tests 8 ways (limit honoured only at 45000/60000, one unchecked group, ignored fixed text, 2999 bytes of slack, first-row clash check, kind-limited resolved-path matching, hardcoded prompt name); Tess strengthened all 8.
- Ivan: the clash check runs after the non-blind refusal; two map rows naming reports.py carry SKILL.md line numbers, so only the reports.py asset digest moved.
- `test_procedures.py::test_a_limit_above_the_cap_still_never_returns_a_group_over_the_cap` pinned the old AssertionError; it now expects ValueError (the R3 contract).
- Re-seal: `test_resource_closure` found that task 18 moved the fast-track item-row and count commands to lane-dispatch.md:381/389 without map edges. The SKILL.md rows (source lines 646, 658) are now `adapted-out` and two package-added rows (`source_line: null`) cover the new lines, the same form the lane-dispatch persona edges use. FROZEN `resource_edges` and OTHER_ASSETS_SHA were re-pinned; REFRESHED_STABLE did not change.
