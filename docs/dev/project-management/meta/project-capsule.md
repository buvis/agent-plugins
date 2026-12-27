# Project Capsule: buvis agent-plugins

Generated: 2026-12-19

## 2026-12-22 PRD 00146 retry catchup (current; extends the 2026-12-19 entry below)

Branch `bugfix/autopilot-inactive-reviewers-retry` contains origin/master (AP00020 landed, PR #42) and holds only workflow records; no implementation yet. Local `master` ref is stale, compare with `origin/master`. Never run catchup's `branch-diff.sh` here (over 1M tokens). Open PR #41 (AP00015 review 4) also edits the review skill, receipts and source map: the second to land re-seals. Both procedure files are pinned by `reports/00015-procedure-delivery-receipts.json`. Each worker needs a route with an observed served model. Related context: repo hits `tests/autopilot/test_review_close_helpers.py:59` (0.0164) and engram-plugin review 00067 (0.0161), generic only; portfolio query and status not re-run (same topic). GitHub: 15 open issues, PRs #43, #41, #37, #36, #23, #17-#15, no releases.

## 2026-12-19 PRD 00146 catchup

### Key invariants and component boundaries

Inactive optional personas must be explicit `disabled` agent entries, absent from `reviewers` and dispatch rows. Missing results do not prove inactivity: a rostered reviewer with no status must remain detectable as lost. This is a producer instruction/example fix, not a close-reader algorithm change. The two procedure files feed review frontmatter consumed by the installed close reader and the packaged review-close proposal; their changed bytes also affect the AP00015 procedure receipt, source map and provenance gates. Inactive Carl includes batch skips with their recorded reason; timeout, retry exhaustion and successful substitution preserve actual outcomes.

### Architecture decisions

PRD 00146 reuses the already-defined disabled state. It follows AP00020 because both touch delivery pins. Refresh the receipt owning the procedure only after committing package bytes; never rewrite historical evidence or claim the legacy frozen repo as an implementation target. Receipt-changing PRs require merge commits so package revisions remain reachable.

### Active work and blast radius

Measured 2026-12-19T09:37:51Z: `bugfix/autopilot-inactive-reviewers`, fork `8821d6cf`, three branch commits, nine changed files (+394 lines). Changes are workflow reports/transcripts and the PRD backlog-to-wip move, with no implementation changes. The full diff is dominated by a 97K-token embedded session transcript, so catchup used the prescribed stat fallback. Only PRD 00146 is in scope and is the sole WIP PRD. Its three tasks remain unchecked: fail-first producer regression, instruction/example/changelog fix, committed-package receipt refresh. No branch worktree plan exists. Existing uncommitted metrics/session records predate this catchup and were left alone. End the batch after 00146; preserve the full lane and fresh completion-review session boundary.

### Related context

Topic: `autopilot inactive reviewers Report inactive reviewers as skipped at review close`.
Repo results: `tests/autopilot/test_review_close_helpers.py:59` (0.0164), relevant close-test helper; `reviews/00067-engram-plugin-v1-review-2.md:46` (0.0161) and copies in AP00014, AP00085 and feature-00020 worktrees (0.0159/0.0156/0.0154), generic verification history rather than this defect.
Portfolio results: frozen claude-autopilot `prds/done/00175-restore-the-gemini-reviewer-lane-v1.md:23` (0.0164), historical reviewer availability; engram `reviews/00001-engram-core-v1-review-1.md:22` (0.0161), failed optional reviewer example; three cellar transcripts (0.0159/0.0156/0.0154), weak context only. No frozen source was edited.
`engram index` exited 1 (`sqlite3.OperationalError: database is locked`), so query freshness is not guaranteed. Both queries exited 0. Portfolio status exited 1: memory stale=20/dead=1; transcripts stale=2/dead=28093; PRD stale=80/dead=741; code stale=245/dead=690; findings/discovery/decision stale=0/dead=0. Harvest completed with valid reviews upserted and legacy frontmatter-less files reported `parse_failed`. Task discovery returned `no_project_data`, so no restoration was needed; native Task tools are unavailable on this host.

### GitHub state and project health

GitHub gather completed on 2026-12-19. Fifteen open issues, eight open PRs, no releases, no failure runs on this branch. Latest master Validate and CodeQL succeeded 2026-12-18. Renovate PR17 Validate failed 2026-12-19; historical November master failures report stale controller digest/provenance pins, not a current master failure. Open PR41 overlaps review-work-completion/SKILL.md, plugin changelog, AP00015 receipt, source map and provenance tests; account for this overlap when landing. Issues #39 (map relines ambiguity), #40 (stale contract card), #35 (duplicate terminal metrics), #34 (missing rework changelogs) remain separate work. Repository validator passed after this capsule refresh (4 packages, 16 skills). Package tests did not run in this read/context catchup; the build must run its required gates before handoff.

## 2026-12-05 AP00020 catchup (fourth design attempt)

Split again 2026-12-05 by risk: custody discharge and the deferral drain moved to backlog PRD 00116 (first numbered 00113, renumbered at this catchup because origin/master `cccd16e` already took 00113 for `00113-autopilot-controller-ruff-clean-v1.md`; the 00111 eligibility glob `done/00113-*` would have matched the wrong PRD; 00115 went to intake `00115-codex-read-only-sandbox-under-seatbelt` at `d682b7c`); the cap regression check and AP 00019 legacy adoption moved to backlog PRD 00114. The core design (`designs/00020-...-design.md`, attempt 3 kept as `-design-split-attempt-2.md`) was drafted but its review never ran, so `autopilot enter` stopped at `design_review_log_empty`; this session runs the design-solution review on that draft. Branch is 12 commits behind origin/master (docs, AP 00017 probes, 00104 done, intake 00107); no merge yet, branch diff is docs-only. GitHub: issues #22, #20, #19, #18; PRs #23, #17, #16, #15; master `Validate` green on latest runs. Related context: repo engram hits only AP00018 review files (0.016); portfolio query not run this time. Task restore: `no_tasks_dir`.

Design status (2026-12-05, fourth attempt): the core design's review ran (claude, codex, codex) and failed: dispatch 1 found 2 blockers, dispatch 2 found 1 cardinal sin and 10 blockers, dispatch 3 found 1 cardinal sin and 9 blockers (d3-1..d3-10 in its Review log, most saying the dispatch-2 fixes were wrong or incomplete). The batch is PAUSED at `sub_skill_fail`. Codex dispatches ran with `-y` plus `git status` and sha256 checks (intake 00115). The deepest open item is d3-2: AP00012 review evidence has no per-attempt record that binds findings, verdicts and artifact hashes, so the controller cannot bind what a reviewer reported without a new envelope contract. Follow-up pass the same day: merged origin/master (`205a859`; branch now level), fixed non-blockers d1-3 and d2-13 in the design and PRDs 00020/00114/00116 (the d2-12 fix was reverted in the fifth attempt because it stranded the recovery marker; d2-12 is a recorded limit again). The merge exposed an ownership clash over `verification.record`, settled by the user on 2026-12-05: AP00020 owns the operation, its `workflow.verification` rows and `workflow.verification.v1`; PRD 00021 extends it with the `last-verification.json` projection the skills read and the controller-run gate (`6745c1e`). PRD 00108 (master) changes `scripts/verification._parse_summary`, which bears on d3-10.

## 2026-11-30 AP00020 build catchup (read this first; older entries are history)

Batch `202611301243` (fresh mint) runs AP00020 (controller review, lanes, evidence guards) in worktree `~/git/src/worktrees/agent-plugins/feature-00020-autopilot-controller-review` on `feature/00020-autopilot-controller-review`, fast-forwarded at catchup to origin/master `831c602` (picked up `d3bf21a` AP00014 R9/R10 receipt-task tests in `tools/autopilot/helper_map_successor.py`, and intakes 00108-00110). Branch diff vs origin/master is empty apart from the uncommitted backlog->wip PRD move. Full lane, `rework_cap: 3`, `default_model: opus`, design run (no design doc yet). custody_pending 0, catchup-probe skip list empty.

Invariants for this PRD:
- The suite carries one strict xfail that belongs to AP00020 review acceptance; this PRD must turn it green, not relabel it.
- Any byte change under `plugins/autopilot/controller/` or the contracts stales `contracts/controller-v1.json`, its README digest, the successor receipt and the source map (the 2026-11-24 red). Re-seal last, never edit historical receipts.
- All workflow, process and git tests use temp roots, never this batch's own `state.json`.
- The registry task ports CLI-121..125 per `intake/processed/00094-triage-stub-numbers-on-default-branch/discovery.md`; AP00016 owns the post-loop handoff.

GitHub (2026-11-30): open issues #22 (autoclaude loop resumed onto an interactive session's state after a memory wait; new), #20, #19, #18; open PRs #21 (00104 drift row), #17, #16, #15; no releases. Master `Validate` green on latest runs, one in progress. Related context (topic `autopilot controller review lanes and evidence guards`): repo hits are generic guard functions (`actors.py:448`, `owner.py:200`, `test_interception_push_grammar.py:88`) and `discovery/00011-autopilot-agent-plugins-port.md:96` (inventory matrix, 0.0161); portfolio adds only cellar transcripts. Portfolio `engram status` (exit 1, expected): memory stale=6/dead=0, transcripts stale=8/dead=14307, prd stale=3/dead=117, code stale=19/dead=66. Task restore not run (autopilot owns the task list). Review harvest exit 1 (the usual frontmatter-less legacy files).

Split (2026-12-03, user chose option 1): the registry (CLI-121..125, intake 00094) moved to backlog PRD 00111 and the semantic wave guards to backlog PRD 00112; 00020 keeps review, lanes, custody and verification, and its reseal task reassigns the CLI-121..125 source-map rows to 00111. 00094 and 00016 now wait on 00111. The failed design is kept as `designs/00020-autopilot-controller-review-v1-design-pre-split.md`; the design step reruns on the narrowed PRD. Open for 00111: whether the conditional publish may use `--force-with-lease` (force push needs user approval).

Design status (2026-12-04): the narrowed design failed its 3-dispatch review too (dispatches found 6, 12 and 10 serious items; d3s-1..d3s-10 stay open in its Review log); the batch is PAUSED at `sub_skill_fail` again. The deepest open item, d3s-1, is a scope question: the PRD asks for "actual command exit/output", but the controller never runs the gate and only checks caller-written artifacts; running the gate is `autopilot verify` (CLI-074, AP00021). Reviewer origin and prompt content are accepted as claimant-reported until AP00016 (codex confirmed that rejection twice).

Design status (2026-12-05): user chose to move gate-run proof to AP00021 (PRD 00020 line 40, PRD 00021 new feature). The third design run (`designs/00020-...-design.md`, attempt 2 kept as `-design-split-attempt-1.md`) also failed: rounds found 3, then 14, then 13 serious items; v3-1..v3-13 stay open. The design has grown to about 1,300 lines; each fix exposes new edge cases in recovery, regression parity and coordinator binding. The batch is PAUSED at `sub_skill_fail`.

Design status (2026-11-30): `designs/00020-autopilot-controller-review-v1-design-pre-split.md` (then `-design.md`) failed its 3-dispatch review (dispatch 3 left 2 cardinal sins and 16 blockers, listed d3-1..d3-18 in its Review log); the batch is PAUSED at `sub_skill_fail`. Codex read-only sandbox cannot start under Seatbelt here; dispatches 2 and 3 ran with `-y` and the tree was verified unchanged. Key facts for the next attempt: the controller package is unpublished (README:328), AP00016 owns job credentials, the controller reuses `scripts/review_evidence.check_evidence` (codex reproduced all 55 AP00012 fixture outcomes with it), and `dirty_tree._git` has no timeout.

## 2026-12-03 AP00015 work-start catchup (history; AP00015 is done on master)

Full catchup (cache 3 days old). Same batch `202611301243`, same worktree and branch. Design (`designs/00015-autopilot-workflow-parity-v1-design.md`, 978 lines) and the 17-task plan are committed (`be356ac`, `25d4495`); no task started, `work_start_sha` unset. `origin/master` is now three commits past the fork point `03cbea7`: `d3bf21a`, `831c602`, `2664db6` (docs: verification.record task in PRD 00021). None touches files this PRD's tasks list. GitHub (2026-12-03): issues #22, #20, #19, #18 unchanged; PRs #23 (dependabot setup-python 7.1.0, new), #21, #17, #16, #15; no releases. Master `Validate` green (2026-12-01); the dependency branches fail CI (routine, pre-merge). Related context: repo hits AP00016 (0.0164), specflow discovery 00001:310 (0.0161), AP00017 (0.0159), AP00019 done (0.0156), AP00014 v2 done (0.0154) - nothing new. Portfolio stamp (exit 1): memory stale=8/dead=0, transcripts stale=8/dead=17324, prd stale=4/dead=162, code stale=25/dead=99. Index and harvest not re-run this refresh.

## 2026-11-30 AP00015 build catchup (history)

Batch `202611301243` (freshly minted; no prior state.json in this worktree) selects AP00015 (skill procedures and runtime boundaries) on `feature/00015-autopilot-workflow-parity` in worktree `~/git/src/worktrees/agent-plugins/feature-00015-autopilot-workflow-parity`. Fork point `03cbea7`; `origin/master` is two commits ahead (`d3bf21a` AP00014 R9/R10 tests, `831c602` intakes 00108-00110). Branch diff empty apart from the backlog→wip PRD move. Full lane, `rework_cap: 3`, `default_model: opus`, `plan_expansion: allow`; eligibility (00013 and 00014 in `done/`) holds. No design doc yet (`design: run`). custody_pending 0; catchup-probe skip list empty.

AP00015 invariants (from the PRD):
- Before any mapped edit: repin the source and land the open rows in `reviews/00012-post-pin-source-drift.md`; fix replan budget defects D1-D3 from `plans/00018-replan-3.md` (40000 floor below the 55000 estimator overhead) when adapting `recovery.md`, `plan-tasks/SKILL.md`, `state-schema.md`.
- Local skills produce artifacts only; stateful commands stay gated (refuse before state mutation) until AP00016 wires the controller. Never advertise a lifecycle capability as local.
- Keep every lens (Alice/Blake/Bob, fast-track Alice/Blake/Eve/Bob + conditional Carl, solo consensus); tool absence never drops a lens. Runner auth failure = unavailable route: run the same role natively at the same model, record route, spend no retry.
- Close intake 00086 fast-track dispatch defects in the port (`name: review-fanout`, read-by-reference prompts, codex runner exit 3/4 sandbox checks, codex all-R-failed retry with inlined prompt).
- Any byte change to packaged files stales the delivery receipt and source map (`tools/autopilot/update_helper_map.py`); re-seal last.

GitHub (2026-11-30): issues #22 (autoclaude loop resumes onto an interactive session's state after memory wait, new), #20, #19, #18; PRs #21 (00104 drift row), #17, #16, #15; no releases. Master `Validate` green on latest completed runs; one in progress. The 2026-11-24 red stays historical.

Related context (topic `autopilot workflow parity Autopilot skill procedures and runtime boundaries`): repo hits are the PRD itself (0.0164), AP00016 controller integration (0.0161, the PRD that un-gates stateful commands), specflow discovery `00001-specflow-port-autopilot-phases.md:310` (0.0159), AP00017 conformance (0.0156), AP00019 (0.0154). Portfolio adds a cellar transcript, a braid transcript and claude-autopilot review 00208 (hand-off re-entry, Bob). `engram index` failed (sqlite UNIQUE constraint on chunks), so repo hits may be stale. Portfolio stamp (exit 1): memory stale=6/dead=0, transcripts stale=8/dead=14307, prd stale=3/dead=197, code stale=27/dead=66. Harvest exit 1 on the usual frontmatter-less files. Task restore not run (autopilot owns the task list).

## AP00085 build handoff history (2026-11-29)

Branch feature/ap00085-worktree-prd-scope contains only AP00085 work. All five tasks are complete; PRD 00085 remains in wip for a fresh completion review. Package revision d5177a1, passing exact delivery gate at 1ef15b8 (25 passed, no failures/skips/xfails), final receipt commit 95f30c0. Full suite at 95f30c0: 2460 passed, 1 strict xfailed (existing AP00020 acceptance), zero failed/skipped, 564.39 seconds. Validator unit suite 59 passed; repository 4 packages/16 skills; marketplace current. The installed verify wrapper exited 3 because its PASS/FAIL/SKIP/EXIT regex does not parse pytest summaries; no cached verification record was fabricated. See reports/00085-build/verification-record-gap.md.

Original controller/host receipt bytes and observation objects are archived unchanged; current links are separate delivery pins. Original 990 resource edges and all old owners remain unchanged. Portable README examples reuse the documented installed argv. Generator, package/provenance test gates, runtime tooling and AP00014 implementation are unchanged. Full failed/final map diffs and all rejected/aborted evidence remain available. Model audit validates 19 contributing native OpenAI dispatches (gpt-6.1-sol and gpt-6-astra); next review requires independent Anthropic Alice/Blake/Bob, full rubrics and receipts. Recompute the audit if review initializes cycle 1. See reports/00085-build-completion.md and per-task evidence. Finalization must drain after AP00085 without selecting another PRD; supervisor owns AP00014 merge and combined reseal.
## 2026-11-29 AP00014 v2 attempt-3 build catchup (read this first; older entries are history)

Batch `202611291453` (freshly minted; the prior readmission batch `202611282319` capped out at cycle 3 and was never closed, so it has no `-state-final.json`). Work runs in the worktree `~/git/src/worktrees/agent-plugins/ap00014-v2-cap-recovery` on `bugfix/ap00014-v2-cap-recovery`, 10 commits above master `7a68da0`. `origin/master` is one docs commit ahead (`87973ef`, a PRD 00104 row); nothing is pushed from this branch. Only AP 00014 v2 is in scope; the 00085 lane owns its own worktree. Full lane, `rework_cap: 3`, `design: reuse` (`designs/00014-autopilot-host-execution-v2-design.md`, its `## Review log` gate passes). `catchup-probe` skip list empty. custody_pending 0.

The branch carries the nine cycle-3 cap-overflow repairs (`5bd09f4` R10/R11, `72c5f45` R3/R8, `06b4f0b` R4, `c8e459c` R5, `38585d2` R9, `9d96656` R1, `63fc135` changelog wording, `77f511f` R2 receipt reseal, `925a5ac` dispositions). Branch diff vs master: 19 files, +748/-143 - production bytes only in `plugins/autopilot/scripts/{guards,jobs,roles}.py`, `tools/autopilot/{build-compatibility,probe-host}.py`, the changelog, the receipt, the source map and eight test files. The recovery measured the full PRD suite at `925a5ac`: 2282 passed, 1 xfailed (the AP 00020 strict case), zero skips; `37803bb` on top is docs only.

Attempt-3 invariants:
- **The build is already implemented.** This lifecycle verifies and reviews; it does not re-plan or re-implement the 9 PRD tasks. Attempt 2 did the same (its `review-1.md` records three post-hoc record tasks and "no code was written in this build").
- `work_start_sha` is `3a2c5a1a` (2026-11-15, the v2 task-plan commit), the same base attempt 2 reviewed from, so the fresh roster sees the whole v2 delivery and the range never shrinks.
- Attempt 2's review satellites (`-review-1/2/3.md`, `00014-v2-cycle-2-pat-reviews.md`) move to `reviews/archive/00014-v2-attempt-2/`. Left in place they make Phase 4 skip cycle 1 as already reviewed, and they leak prior findings into Blake's blind lens. Attempt 1 is already under `reviews/archive/00014-v2-attempt-1/`.
- Still rejected, not open: R2, R3, R5, R15 (`reviews/00014-v2-finding-dispositions.md`). Still true: no host is certified (Claude and Codex `preparation_failed` under Seatbelt, Copilot-routed Gemini exits 0 with `shell_execution_denied` and no trace).
- The Pat per-task route needs the native `autopilot:pat` agent: `sonnet-run.sh` loses setup-token auth in a tool subprocess (now filed as issue #20).
- `engram harvest` of the reviews now succeeds, including all three v2 cycle files (190/304/277 chunks); the 2026-11-28 note that cycle-3 findings are not in engram is stale.

GitHub (2026-11-29): open issues #20 (sonnet-run.sh setup-token drift, new), #19 (`render audit` ignores the resolved block on deferred items, new), #18 (autopilot skill text names moved rule files); open PRs #17, #16, #15, all routine dependency/config work; no releases. Master `Validate` is green on its latest completed runs with one run in progress; the 2026-11-24 red (AP00019 `schema.py` digest drift) stays resolved. This branch has no failed run.

Related context (topic `ap00014 v2 cap recovery Autopilot host execution and enforcement`, repo and portfolio returned the same rows): only this PRD's own review files, in the main checkout and in the 00085 worktree copy - nothing externally actionable. Portfolio `engram status` (exit 1, expected): memory stale=9/dead=0, transcripts stale=7/dead=14300, prd stale=4/dead=102, code stale=19/dead=66, findings and discovery fresh. Task restore not run (autopilot owns the task list).

## 2026-11-28 AP00014 v2 readmission catchup (history)

Commit `c930af6` admitted only AP 00014 v2 to the full lane on master. It stalled 2026-11-15 at `cap_regression` after cycle 3 (`reviews/archive/00014-v2-attempt-1/00014-autopilot-host-execution-v2-review-3.md`, 11 HIGH rows). The prior v2 review files and the rework-2 design moved to `reviews/archive/00014-v2-attempt-1/` (see its MOVED.md) so the fresh cycle 1 runs its full roster. Recovery ran attended on `bugfix/ap00014-v2-recovery` and landed on master as `ac421b8` (R10 push grammar, R13 wrappers, R17 doctor shape) and `aa7814e` (R1/R11 prep evidence, R6 Copilot prompt, R7-R9 Gemini trace checks, R12, R14/R19, R18, R20, dismissed items). `f578bbd` sealed the host delivery receipt and source map; `a9ac129`/`d69c92d` recorded verification and returned the PRD to backlog. Read `reviews/00014-v2-cycle-3-reconciliation.md` (per-finding status) and `reviews/00014-v2-finding-dispositions.md` (cycle 3 table: R2, R3, R5, R15 rejected with owners) before any review.

Measured at `f578bbd`: exact Python 3.12 PRD suite **2207 passed, 1 xfailed, 0 skipped** (479.62 s); the strict xfail belongs to AP00020 review acceptance, not this PRD. `scripts/validate.py` 4 packages/16 skills; validator suite 59 tests. Focused gate at `aa7814e`: 213 passed. The catchup-probe skip list is empty.

Invariants for this readmission:
- **No host is certified.** Claude and Codex stopped in preparation (Git cannot create `.git/hooks` in the temp project under Seatbelt; zero invocations; host-side probe requests `f3731818...`, `41a450db...`). Copilot-routed Gemini exited 0 twice but reported shell execution denied in headless mode and wrote no recording trace. The completion roster assesses the unavailable results for R4/R16; the receipt keeps hashes and counts, raw streams sit in ignored run dirs and vanish at worktree cleanup.
- Gemini host now routes through the Copilot CLI (`gemini-4-neon`, `dd2794a`); the reconciliation's older "gemini-3.8-flash" note describes a superseded diff.
- Rejected, not open: R2 (`activated: false` until a publication PRD), R3 (static capability constants are hints, probe is authority), R5 (unbound hooks skip controller duties; AP00016 owns the seam), R15 (scoped `AP00014_TARGETS` skip; AP00013/AP00018 receipts keep original bytes). Do not let reviewers re-open them without new evidence; Blake raised R2 every cycle.
- R22-R34 were never re-run (mechanical "passes against pre-change code" rows; Alice counted eight as subTest noise). The fresh completion roster owns their replay.
- PRD forbids a new automatic version and a higher cap: bounded recovery, `rework_cap: 3`. Exhaustion parks with evidence.
- Seal order: any later byte change to `guards.py`, `doctor.py`, `probe-host.py`, README or CHANGELOG stales the receipt and source map; re-seal last.
- After acceptance, the operator has authorized closure of each repaired or dispositioned triage stub in 00068-00084. No custody marker is armed (`git config autopilot.*` empty).
- Keep v1 and prior v2 review history away from Blake's blind lens.

GitHub (2026-11-28): issue #18 (autopilot skill text names rule files moved into AGENTS.md; out of scope here); open PRs #17 (setup-python 7.1/python 3.15), #16 (shared renovate preset), #15 (pytest v9), all routine; no releases. Master `Validate` is green on the latest five runs (2026-11-28). The 2026-11-24 red (AP00019 `schema.py` digest drift) is resolved: AP00019 is in `done/`. Backlog now: 00015, 00016, 00017, 00020, 00021, 00085, 00094.

Related context (topic `Autopilot host execution and enforcement`, repo and portfolio returned identical hits): `reviews/00014-autopilot-host-execution-v1-review-1.md:149` 0.0299 (Blake v1, history: keep from blind lens); `prds/wip/00014-autopilot-host-execution-v2.md:9` 0.0298 (the PRD); `reviews/00014-...-v1-review-1.md:18` 0.0164; `reviews/00014-...-v2-review-1.md:18` 0.0161; `discovery/00011-autopilot-agent-plugins-port.md:42` 0.0159 (recommended ownership). Nothing new. Portfolio `engram status` (exit 1, expected): memory stale=8/dead=0, transcripts stale=7/dead=13324, prd stale=2/dead=126, code stale=12/dead=166, findings and decision fresh. Harvest: `00014-...-v2-review-3.md` fails (`frontmatter must contain reviewers`), so cycle-3 findings are not in engram; reconciliation and dispositions files lack frontmatter too. Task restore not run (nothing to restore for a caller-driven catchup).

## 2026-11-24T23:0xZ AP00019 build catchup (read this first; older entries are history)

Batch 202611242306 (freshly minted; prior batch 202611160843 closed drained after AP00067) selects AP00019 (autopilot controller lifecycle, tasks, job plans) from `wip/` — full lane, `design: reuse` (a design doc already exists and will be reused as-is). GitHub: issue #18 (new 2026-11-17: autopilot skill text still names rule files that moved into AGENTS.md — not this PRD's scope, flag separately) plus the routine #12 Renovate dashboard; open PRs #17 (setup-python 7.1/python 3.15, routine), #16 (shared renovate preset, routine), #15 (pytest v9, routine); no releases. **Master `Validate` is RED on the latest three runs** (2026-11-24, commits 5e446ed/54e32dc/0f18b50, all docs-only PRD-review commits) with 3 failures, all in the same family this PRD's own Phase 2 task 2 exists to fix: `test_controller_assets_digest_current_bytes_and_cite_the_successor`, `test_generator_check_accepts_the_committed_map`, and `test_content_roster_matches_frozen_inventory_and_actual_package_bytes` all report that `plugins/autopilot/controller/autopilot_state/schema.py`'s current bytes (digest `7aaedd12...`) no longer match the pinned successor receipt/package map (digest `8ef20175...`) — i.e. `schema.py` was edited after the last provenance/receipt regeneration. This is exactly the staleness PRD 00019's Phase 2 task 2 ("Refresh delivery evidence for final package bytes") targets; do not treat it as unrelated pre-existing noise to defer past this PRD. custody_pending: 0. Related-context query on this PRD's own topic returns only itself (repo and portfolio scope) plus `test_controller_schema_lifecycle.py` and the AP00014 v2 hold stub and AP00085 (worktree PRD scope, backlog) — nothing externally actionable beyond the schema/provenance drift already flagged above. Portfolio `engram status` exit 1 (expected): memory stale=5/dead=0, code stale=9/dead=0, prd stale=6/dead=70, decision stale=0/dead=0 — nothing alarming.

## 2026-11-16T08:4xZ AP00067 build catchup (read this first; older entries are history)

Batch 202611160843 (freshly minted; prior batch 202611151706 closed drained) selects AP00067 (engram plugin: recall skill, MCP server, per-host nudge hooks) from `wip/` — it was already moved there, no `select` needed. Its `eligibility: engram nudge --help` gate passes now (`engram` CLI on PATH, `nudge {claude,codex,copilot,plain}` subcommand exists), so the batch-report note "00067 waits for engram nudge" is resolved. No design doc yet (`design_mode` unset, defaults to `run`); `default_model: sonnet` floors tasks, rationale "transcription" (every shipped file's content is given verbatim in the PRD). GitHub: issue #12 (Renovate dashboard, routine) unchanged; PR #17 (setup-python 7.1.0 + python 3.15, new today) joins #16 (shared renovate preset), #15 (pytest v9) — all routine, plus #14/#13 superseded by #17's combined bump (check for closure later). No releases. Master `Validate` green on latest two runs (2026-11-15/16); the one failure shown is on the renovate branch itself (routine, pre-merge). custody_pending: 0. Related-context query on this PRD's own topic returned only itself (repo scope) and, in portfolio scope, the source `buvis/engram` repo's own done PRD 00012 (`engram mcp`/`engram nudge`, the companion this PRD's eligibility check depends on) plus `engram/src/engram/cli.py:117` (`_add_agent_parsers`) — worth reading if the exact `engram nudge <host>` argument shape needs confirming during planning. Portfolio `engram status`: all rows stale=0/dead=0, fully fresh.

## 2026-11-16T05:0xZ AP00019 build catchup (read this first; older entries are history)

Batch 202611151706 continues: AP00014 v2 is stalled in `hold/` (cap_regression, 11 unresolved HIGH rows from cycle 3, `reviews/00014-autopilot-host-execution-v2-review-3.md`) and is not resumed here — a human resolves it. `select` picked AP00019 (autopilot controller lifecycle, tasks, job plans) next from `backlog/`; its `eligibility:` gate (`ls prds/done/00018-*`) passed since AP00018 v2 closed 2026-11-15. No design doc yet (`design_mode: run`). `default_model: opus` floors every task. GitHub unchanged: issue #12 (Renovate dashboard, routine), four open Renovate/chore PRs (#13 setup-python 7.1.0, #14 python 3.15, #15 pytest v9, #16 shared renovate preset — all routine); no releases; custody_pending: 0. Master `Validate` is green on the latest two runs (2026-11-15); the historical red runs below (AP00018 controller suite, provenance README pin) are resolved. Related-context query on this PRD's own topic returned only itself and the AP00014 v2 hold stub — nothing externally actionable; portfolio query likewise returned unrelated cellar/claude-autopilot transcripts.

## 2026-11-15T17:1xZ AP00014 v2 build catchup (historical)

Batch 202611151706 selects AP00014 v2 (autopilot host execution and enforcement) from backlog into wip; no design doc yet (`design_mode: run`). Found and reverted stray uncommitted ruff-reflow churn on `actors.py`/`protocol.py`/three controller test files/`update_helper_map.py` (loupe's known revert-on-stop quirk, formatting only, tests still passed before revert) left over from the prior AP00018 v2 session that never got swept into a commit — working tree is clean again except the PRD's own backlog→wip move. Master Validate is green now (two successful runs 2026-11-15); the historical red entries below (AP00018 controller suite, provenance README pin) are resolved as of AP00018 v2's close (`5b37dd0`). GitHub: issue #12 (Renovate dashboard, routine) and three open Renovate PRs (#13 setup-python 7.1.0, #14 python 3.15, #15 pytest v9, all routine) plus new #16 (shared renovate preset, routine); no releases; custody_pending: 0. PRD 00014 v2 carries a Problem Statement custody paragraph about the v1 cap_critical cycle (R1-R7 findings) — informational record of the superseded v1 attempt, not an active custody entry to resolve; this v2 is a fresh recovery revision per its frontmatter.

## 2026-11-15T17:5xZ AP00014 v2 planned (13 tasks)

Design doc (3/3 reviewer dispatches, 0 open blockers) is reviewed and committed. Planned 13 tasks in strict dependency order: T1 characterization+disposition doc, T2 hosts.py (§1), T3 jobs.py (§4/§5, FakeSeam moves to tests/autopilot/host_fakes.py), T4 guards.py (§7), T5 interception.py new (§8), T6 claude/codex/gemini.py adapters (§2, correlated 3-file task, irreducible coupling — reports above Qwen), T7 contracts/hosts.json schema v2 + build-compatibility.py (§3/§9), T8 roles.py new (§6), T9 probe-host.py + doctor.py (§10), T10 autopilot.py CLI (§11), T11 README/CHANGELOG (§14, must land immediately before T12), T12 receipt mint + source-map regen (§12, the AP00018-closeout pattern — mint last, pinned to T11's commit), T13 final gate + disposition closure. `check-plan` exit 0 (`plan_expansion: allow` skips the ceiling; `unfiled=0`). PRD frontmatter `default_model: opus` floors every task to opus/contract (or opus/floor for T1/T11/T13) regardless of the classifier's own tier — `qwen_eligible: false` / `qwen_excluded_reason: "tier"` on all 13. Next: `/autopilot:work` starts at T1.

## 2026-11-15 backlog unblocked (read this first; older entries are history)

AP00018 v2 is in `done/` after an attended close-out (`reviews/00018-autopilot-controller-kernel-v2-closeout.md`): its queued cycle 3 tail sweep ran, the delivery receipt pins `1d83b89`, the full suite is 1634 passed at `01fd160`, and master `Validate` is green (run 43707393873) with origin level with local. `prds/hold/` is empty (`reviews/2026-11-15-hold-triage.md`): the 27 AP00014 v1 stubs are input to AP00014 v2 Phase 0 task 2. Backlog order for one loop on master: 00014 v2, 00015, 00019, 00020, 00021, 00016, 00017; 00067 waits for `engram nudge`. 00019-00021 now list the pinned delivery files and end with a re-seal task; 00016, 00017 and 00021 carry `rework_cap: 3`. Run loops with `_AUTOPILOT_PRD_BUDGET_USD=450`. Plan: `plans/backlog-drain.md`. Carl (Gemini) is still unavailable on this host. Loupe reflows whole Python files at agent stops; revert any reflow outside your own hunks.

## Current AP 00012 handoff

Completed and moved to done: 47/47 tasks, two review cycles and the completed Tail sweep. Model provenance and independent review receipts passed the host completion gate. AP00013 starts in a fresh build session. Earlier build and recovery notes below are historical.

## 2026-10-27 AP 00012 normal planning

The operator restored AP 00012 to normal planning (150,000-token estimates),
retaining completed inventory/map commits and review base `b1e05c7`. No replan
context applies. Each task copies only its own contract entries and must keep
persona, body and tests below 50,000 bytes. Review policy, evidence schema and
fixtures are separate tasks. Existing contract tests retain their intent.

GitHub: no open issues, PRs or releases; latest master Validate succeeded.
Related context: repo query hits AP 00012 (0.0328), port discovery (0.0161);
portfolio adds historical cellar transcripts. Topic: Autopilot package and
review artifact contracts. Repository indexing succeeded; portfolio still
reports memory stale=24/dead=1, code stale=61/dead=1466 and PRD dead=3079.
Review harvest completed; task restoration reports `no_tasks_dir`.

## Key Invariants

- specflow is dogfooded on itself: nine specs (00001-00009) under `docs/dev/project-management/specs/`, the folder `.agents/specflow.json` names. Since 2026-10-16, 00002-00006 record approvals in `.specflow.json`, written by recovery mode from the `qa-log.md` receipts after the developer confirmed them, with values copied from `validate_spec.py hash --json`. 00001 and 00007-00009 still hold receipts only; recover each before its work starts.
- A criterion has one home spec; other specs cite it as `00004 WF-004 criterion 8` (decision 2026-10-04 #9). Pointer lines ("Criterion 6: see 00006.") are not gaps.
- Editing an approved `requirements.md`/`design.md` stales its approval: needs a new receipt in `qa-log.md` (precedent: 2026-10-09 #2, #3). `tasks.md` gaining only `Outcome:` lines does not.
- Shipped code under `plugins/specflow/` is stdlib-only Python 3.10 and cannot import repo code (`scripts/validate.py`); copy patterns as ideas. Tests live in `tests/specflow/`, never in the package; the release check forbids it.
- Maintainer skills only in `.agents/skills/`, support files in `tools/<plugin>/`; no committed `.claude/`, `.kiro/`, `.codex/`.

## Architecture Decisions

- Spec work runs one branch per spec (`feature/specflow-0000N`), merged by PR; each closes with a completion review file `reviews/0000N-<slug>-review-01.md` and a decisions.md section.
- The helper (00004) is an optimization, not the source of meaning: an agent without Python reads files but records no approval.

## Component Boundaries

- 00004 builds `plugins/specflow/skills/spec-workflow/{templates,schemas,scripts,references}`; 00005 (T-071) and 00006 (T-039) register more checks into its `CHECKS` registry.
- 00005 builds the maintainer-only rule inventory (`tools/specflow/rules/`, `tools/specflow/check_rules.py`) and the eval formats (`tests/specflow/evals/`). Each reference task of 00006 and 00007 writes its tagged rule texts and evals and adds its area to the CI step `check_rules.py --area VAL,...`.

## Active Work

### Batch 202612191034 (AP00146, 2026-12-27)
- [x] 00146-autopilot-report-inactive-reviewers-v1.md (done, 1 cycle, 4/4 tasks on `bugfix/autopilot-inactive-reviewers-retry`; 1 low deferred item)

Observations: the batch was scoped to PRD 00146 and ends without selecting another PRD. The branch still needs a merge of master and a re-seal of the delivery pins before its pull request (plan `plans/next-bugfix-autopilot-inactive-reviewers-retry.md`).

### Batch 202611301243 (AP00020, 2026-12-13)
- [x] 00020-autopilot-controller-review-v1.md (done, 3 cycles, 21/21 tasks; 49 deferred items, 25 hold stubs minted: 00119-00143)

Observations: cycle 3 hit the rework cap, then converged; the remaining deferred items are in `autopilot/deferred/202611301243-deferred.json`. A deferred record needs `issue` text or `render report` exits 12.

### Batch 202611301243 (AP00015, 2026-11-30)
- [x] 00015-autopilot-workflow-parity-v1.md (done, 3 cycles; converged at cycle 3 with tail sweep task 24 on `feature/00015-autopilot-workflow-parity`; 1 low deferred note on codex-run.sh sandbox-marker scan scope)
- [ ] backlog: 00016, 00017, 00021, 00094, 00096, 00097, 00104

Observations: the 14 MB source map must be edited through map_slice.py or scratch scripts; the procedure receipt must be re-minted after the last package byte change.

### Batch 202611291453 (AP00014 v2 attempt 3, 2026-11-29)
- [x] 00014-autopilot-host-execution-v2.md (done, 1 cycle; nine cycle-3 repairs plus a converged D1 tail sweep (guards.py R1/R3/R8) verified and completed on `bugfix/ap00014-v2-cap-recovery`; 3 deferred decisions on hook-interception proof, one minted as hold stub 00104)

Observations: attempt 3 planned and ran three verification tasks over the nine already-implemented cycle-3 repairs instead of re-planning the PRD, since Phase 3's work_start_sha stayed pinned to the original 2026-11-15 base so the completion review's diff still covered the whole v2 delivery.

### AP00014 v2 readmission (2026-11-28, batch 202611282319, capped at cycle 3)
- [ ] 00014-autopilot-host-execution-v2.md (superseded by the attempt-3 entry above)

### Batch 202611291426 (AP00085)

- [x] AP00085 worktree PRD scope (1 cycle, 9/9 tasks)

Observations: AP00085 is complete on feature/ap00085-worktree-prd-scope.
The original three-lens review and completed Tail sweep retain all receipts.
Full verification: 2641 passed, one expected AP00020 xfail, no failures or skips.
The current package pin is 8efdec4ed3009a13f2878959e1d728386e748fdb.
This scoped run ends drained without selecting or evaluating another PRD.
The supervisor owns the coordinated AP00014 merge and combined evidence refresh.
See autopilot/reports/00085-closeout.md. Older build and pause entries are history.

## 2026-11-08T16:39Z AP00014 build catchup

AP00014 (autopilot host execution and enforcement) selected into wip, no design doc yet. GitHub: 1 open issue (#12 Renovate dashboard, routine), 3 open Renovate PRs (#13 setup-python v7.1.0, #14 python 3.15, #15 pytest v9 — all routine dependency bumps). **Master Validate stays RED** (latest run 42124079804, 2026-11-05: 22 failed, 1167 passed, 11 skipped) — the known AP00018 controller suite (`test_controller_capacity.py`, `test_controller_owner.py`, `test_controller_owner_recovery.py`) plus two newly-failing package-provenance tests (`test_package.py::test_content_roster_matches_frozen_inventory_and_actual_package_bytes` — a blob-hash mismatch on a packaged asset, `test_helper_provenance_real.py::test_new_helper_files_are_owned_and_digested_from_current_bytes` and `test_generator_check_accepts_the_committed_map` — `log_sink_refusal.py` digest drift and an unregenerated `tools/autopilot/source-map.json`). These three are new since the 2026-11-02/05 entries above and are NOT part of AP00014's scope (host execution/enforcement adapters) — flag for the next source-map/provenance-owning PRD rather than fix here. Local master is 141+ commits ahead of origin; nothing pushed.

Related context: topic "autopilot host execution enforcement" not yet queried this session (engram query deferred; no new hits recorded). Task restore: not re-run.

## 2026-11-03T00:45Z AP00013 v2 task-2 Devon-gate build catchup

Full catchup again (cache 29m old, but two commits past `catchup_head_sha` carry committer `Agent ran by Tomáš Bouška`, so the delta condition failed). Only two content commits are new since the 00:15Z entry: `1c6212f` (the committed sink/artifact-byte test file `tests/autopilot/test_helper_recovery_v2_sinks.py`) and `f0b2e04` (the task-2 scope-recovery report plus the preserved incomplete-Devon patch); `03d4e47` and `c00f784` are state/metrics commits. No project fact changed.

Standing position for task 2: the accepted Tess correction is committed and gated; the immediate gate is ONE complete fresh Opus Devon pass using the prepared prompt at `docs/dev/tmp/ap00013-v2/task2c/devon-complete-prompt.md`. No valid Devon verdict exists yet (rows `ef85cc76` and `af622d15` were interrupted). Selection must span BOTH `test_helper_recovery_v2.py` and `test_helper_recovery_v2_sinks.py` (21 cases). Neither `00013-v2-invalid-work-attempt.patch`, the lower-tier Tess draft, nor `00013-v2-task2-incomplete-devon.patch` may reach a worker.

GitHub unchanged: 1 open issue (#12 Renovate dashboard), 3 routine renovate PRs (#13 setup-python v7.1.0, #14 python 3.15, #15 pytest v9), no releases, remote branch `docs/ap00015-verification-counts` still present. **Master Validate stays RED** (latest run 41516085734: 20 failed, 898 passed, 1 skipped) - the known AP00018 controller suite plus the `test_helper_provenance_real.py` README pin. Both pre-existing and separately tracked; the provenance node belongs to task 4.

Related context: repo query re-run this session on topic `autopilot session helpers v2 host-neutral session helpers` - top five hits are all v1 review history (`reviews/00013-autopilot-session-helpers-v1-review-0{2,1,3}.md` at 0.0164/0.0161/0.0159, `docs/dev/tmp/00013-review-01-by-agent-plugins-6d.md` at 0.0156), which must stay away from Blake's blind lens. Repo index refreshed clean. Portfolio query not re-run (identical topic); fresh portfolio stamp: memory stale=5/dead=0, transcripts stale=6/dead=1513, prd dead=105, code stale=34/dead=1232, 6098 code rows skipped (exit 1, unchanged shape). Review harvest re-run: 23 frontmatted review files upserted, 25 pre-00002/scratch files still `parse_failed` (missing frontmatter). Native task restore: `no_tasks_dir`; the authoritative autopilot task list is intact at 1/4.

## 2026-11-03T01:40Z AP00013 v2 task-2 verification-correction build catchup

Full catchup again (cache 1h 4m old, under the 4h window, but commits past `catchup_head_sha` `c00f784` include committer `Agent ran by Tomáš Bouška`, so the delta condition failed). New content commits since the 00:45Z entry: `964faee` (Tess strengthening), `4a93821` (initial Ivan sink-openable implementation), `c5ab4ea` (de-slop, later reverted), `8262193` (partial Pat review preserved), `43789d8` (revert of the de-slop pipe-close removal), `60eb370` (controlled result-artifact sink errors), `d00e130` (the task-2 scope-recovery report); `f8e810a` is a state commit.

Standing position for task 2 (authoritative: `autopilot/reports/00013-v2-task2-review-scope-recovery.md`): Devon `103d2c13`, one Tess strengthening pass, initial Ivan and a partial Pat review all ran and must NOT be repeated. The remaining work is (a) one isolated Opus Tess verification correction - replace the denied-`ps` observation with a real owned-child handle, arm cleanup before `run_gate`, add the missing result-artifact preflight and controlled-failure regressions - then (b) continue the single interrupted MEDIUM fix with isolated Opus Ivan so both verification sinks and their parent descent are validated before spawning, and (c) complete Pat's omitted scope by resuming session `29c0b516-5d37-4c52-939e-289e4bf0523c` with `-R` (cycle 2), supplying `docs/dev/tmp/ap00013-v2/task2d/previously-omitted-tests.diff` first. De-slop is not rerun; its pipe-close removal was refuted against CPython source. Last actual full six-file Verify result: **145 passed, 1 failed** (the denied `ps` call) - no all-green claim applies.

GitHub unchanged: 1 open issue (#12 Renovate dashboard), 3 routine renovate PRs (#13 setup-python v7.1.0, #14 python 3.15, #15 pytest v9), no releases, remote branch `docs/ap00015-verification-counts` still present. **Master Validate stays RED** (latest run 41516085734: 20 failed, 898 passed, 1 skipped) - the known AP00018 controller suite plus the `test_helper_provenance_real.py` README pin. Both pre-existing and separately tracked; the provenance node belongs to task 4. No push until those and required checks pass.

Related context: repo index refreshed clean; repo query on the unchanged topic `autopilot session helpers v2 host-neutral session helpers` returned the same five v1 review-history hits (`reviews/00013-autopilot-session-helpers-v1-review-0{2,1,3}.md` at 0.0164/0.0161/0.0159, `docs/dev/tmp/00013-review-01-by-agent-plugins-6d.md` at 0.0156, review-01:24 at 0.0154) - keep all of it away from Blake's blind lens. Portfolio query not re-run (identical topic); fresh portfolio stamp (exit 1, unchanged shape): memory stale=5/dead=0, transcripts stale=6/dead=1578, prd dead=105, code stale=34/dead=1232, 6109 code rows skipped. Review harvest not re-run this refresh (last run 00:45Z upserted 23 frontmatted files; 25 pre-00002/scratch files stay `parse_failed`). Native task restore: `no_tasks_dir`; the authoritative autopilot task list is intact at 1/4.

## 2026-11-03T02:2xZ AP00013 v2 task-2 cleanup-containment build catchup

Full catchup again (cache 42m old, inside the 4h window, but four commits past `catchup_head_sha` `f8e810a` carry committer `Agent ran by Tomáš Bouška`, so the delta condition failed). New content commits since the 01:40Z entry: `2e3dba5` (observe owned children by handle, pin artifact pre-spawn validation), `71fb60d` (prove the result-artifact sink openable before the spawn), `7c031f7` (preserved interrupted style correction), `42a9172` (the cleanup-containment recovery report); `eb6494a` and `6c9b230` are state commits. No project fact changed.

Standing position for task 2 (authoritative: `autopilot/reports/00013-v2-task2-cleanup-recovery.md`): the process-list test correction and the artifact preflight are committed and the complete six-file Verify passed 151 tests twice; neither is redone. The open defect is the new preflight cleanup, which follows a re-resolved parent pathname (deleting an outside sentinel) and lets its unlink `OSError` mask the original controlled failure. Remaining work: bounded regression coverage from an isolated Opus Tess (parent-symlink swap, leaf-directory replacement, same-parent replacement-file preservation, no-swap control) in the existing sibling recovery test file, then an isolated Opus Ivan fix in `verification.py`/the sink helpers, then the mandatory Pat follow-up that completes its omitted scope by resuming session `29c0b516-5d37-4c52-939e-289e4bf0523c` with `-R`. No Devon rerun, no repeated de-slop, no replan, no v3.

GitHub unchanged: 1 open issue (#12 Renovate dashboard), 3 routine renovate PRs (#13 setup-python v7.1.0, #14 python 3.15, #15 pytest v9), no releases, remote branch `docs/ap00015-verification-counts` still present. **Master Validate stays RED** (latest run 41516085734: 20 failed, 898 passed, 1 skipped) - the known AP00018 controller suite plus the `test_helper_provenance_real.py` README pin. Both pre-existing and separately tracked; the provenance node belongs to task 4. No push until all 19 controller tests and required checks pass.

Related context: repo index refreshed clean; repo query on topic `autopilot session helpers v2` returned the PRD itself (0.0307), its Risks section (0.0161) and the three v1 review-history files (`reviews/00013-autopilot-session-helpers-v1-review-0{1,2}.md` 0.0164/0.0161, `docs/dev/tmp/00013-review-01-by-agent-plugins-6d.md` 0.0159) - keep all v1 review history away from Blake's blind lens. Portfolio query returned the same four plus one cellar transcript; portfolio stamp (exit 1, unchanged shape): memory stale=5/dead=0, transcripts stale=6/dead=1618, prd dead=105, code stale=34/dead=1232, 6101 code rows skipped. Review harvest re-run: 23 frontmatted review files upserted, 25 pre-00002/scratch files still `parse_failed`. Native task restore: `no_tasks_dir`; the authoritative autopilot task list is intact at 1/4.

## 2026-11-03T21:0xZ AP00013 v2 task-3 build catchup

Full catchup (cache 18h 45m old, past the 4h window, so the delta condition failed outright). New content commits since the 02:2xZ entry: `0239445` (cleanup-containment tests), `30e5c5e` (the bounded cleanup fix), `cea8fa9` (Pat scope completion report), `2c3b21e` (task-2 assumptions + catchup refresh), `b7c5124` (retained task-2 findings for completion rework); `ee342b8`, `ac05426` and `bc1627a` are state commits. Task 2 is COMPLETE; this session starts task 3.

Standing position: tasks 3 and 4 run through the normal work loop at opus (`tier_reason: floor`, `qwen_eligible: false`), full lane, `work_start_sha` `316557e` preserved. Nothing from task 2 is re-run (no Tess, Devon, Ivan, de-slop or Pat; no cycle or counter reset). Task 2's three deferred findings (the `_open_result_sink` ownership window, the `drop = art is None` partial-artifact case, the missing `reason` key on the unsafe-path refusal) are in scope for the fresh completion review, not for a per-task redo. Closeout goes to a fresh completion-review session (Alice, Blake, Bob, Carl, Eve) with all v1 review history and the 6d duplicate kept away from Blake.

GitHub unchanged: 1 open issue (#12 Renovate dashboard), 3 routine renovate PRs (#13 setup-python v7.1.0, #14 python 3.15, #15 pytest v9), no releases; remote branches now also include `docs/codex-force-copilot-backend`. **Master Validate stays RED** (latest run 41516085734: 20 failed, 898 passed, 1 skipped) - the 19 known AP00018 controller tests plus the `test_helper_provenance_real.py` README pin, whose cause was corrected locally in `cce5dad` and is not re-verified here. No push until all 19 controller tests and required checks pass.

Related context: repo index refreshed clean; repo query on topic `autopilot session helpers v2` returned the same five hits as the prior refresh (PRD 0.0307, v1 review-01 0.0164, PRD Risks 0.0161, v1 review-02 0.0161, `docs/dev/tmp/00013-review-01-by-agent-plugins-6d.md` 0.0159) - all v1 review history stays away from Blake's blind lens. Portfolio query and `engram status` not re-run this refresh (identical topic), so no fresh staleness stamp is claimed; the prior stamp stands. Review harvest not re-run. Native task restore not run; the authoritative autopilot task list is intact at 2/4.

## Related context

- `meta/decisions.md:291` — 0.016, discovery-additions doubt review (drift baseline, spec-dependency contract, both built in 00004).
- `meta/decisions.md:372` — 0.016, the nine-spec split and cite-upstream rule.
- `discovery/00001-specflow-bugfix-workflow.md:252` — 0.016, bugfix shape decisions T-027 compares captures against.
- `discovery/00001-specflow-aidlc-workflows.md:136` — 0.015, A1 state/approvals/invalidation notes.
- Portfolio: only cellar transcript hits, not relevant.
- 2026-11-03 topic `autopilot session helpers v2 host-neutral session helpers` (repo scope): top hits are the three `reviews/00013-autopilot-session-helpers-v1-review-0{1,2,3}.md` files and `docs/dev/tmp/00013-review-01-by-agent-plugins-6d.md` (~0.016). That is v1 cap-regression review history: keep it away from Blake's blind lens. Portfolio scope not re-queried this run (no new portfolio topic); stamp below is the prior run's.
- Topic: `specflow 00004 artifact state contract`. Portfolio stamp: memory stale=23 dead=1, code stale=105 dead=805, prd dead=5259 (exit 1). Harvest: 12 of 14 review files lack frontmatter (`parse_failed`).

## GitHub State

- Refreshed 2026-11-28. 1 open issue (#18, skill text names moved rule files). Open PRs: #15 pytest v9, #16 shared renovate preset, #17 setup-python 7.1/python 3.15. No releases. Remote branches: master, `renovate/all-non-major-dependencies`, `feature/specflow-00009`, `bugfix/autopilot-cli-on-path`.
- `Validate` is green on master (latest five runs, 2026-11-28).

## Project Health

- CI green on master as of 2026-11-28 (latest five `Validate` runs succeeded). The 2026-11-24 `schema.py` digest-drift red was fixed by AP00019's close-out. Local suite at `f578bbd`: 2207 passed, 1 strict xfail (AP00020). Review files predating 00002 and several recent ones lack frontmatter, so engram cannot harvest them.
- AP00014 v2 risk: no live host evidence exists (Seatbelt blocks `.git/hooks` creation for Claude/Codex probes; Copilot-Gemini denies shell in headless mode). Live certification is AP00017's work.

## Project Memories

- Fix misfiring buvis guard hooks at their source repo with a test, never bypass.
- Check `~/.kiro/crew/workspace/ai-age-repo-structure.md` before recommending homes for skills, links, or agent-private dirs.

## Historical Autopilot foundation context (superseded)

Active work: AP 00012 package and review contracts on master; seven ordered tasks. Pinned source exists; no package is present. Superseded test_contract.py needs reconciliation against amended design; scratch-v1 is quarantined. Source inventory must precede destination mapping.

GitHub: no issues or PRs; latest master Validate succeeded.

Related context: engram repo hits AP 00012 and discovery inventory; portfolio adds historical session evidence. Topic: Autopilot package and review artifact contracts. Existing specflow memory loaded.

Catchup gap: engram index failed with read-only SQLite; existing query results may be stale. Portfolio status reports stale/dead rows (including 61 stale code rows); no fresh index is claimed.

## 2026-10-26 build resume

AP 00012 Task 1 committed source inventory and map. Normative wire shapes were reviewed and committed in 199b00a. Task 2 replaces superseded schema tests before defining the three review contracts. Review base b1e05c7 remains unchanged.

GitHub: no open issues, PRs or releases; latest master Validate succeeded. PR #6 is merged. Related context: repo/portfolio query returned AP 00012 and inventory/port discovery. Engram index failed (read-only SQLite); portfolio reports memory stale=24/dead=1 and code stale=61/dead=1466. Native Claude task restore has no task directory; authoritative autopilot tasks remain intact.

## 2026-10-26 replan budget check

AP 00012's 75,000-token replan budget cannot admit the required 110,179-byte
state-schema reference under the installed estimator (82,545 tokens before
task prose). File/capability splitting cannot retain its single-file byte-copy
acceptance criterion. See `autopilot/reports/00012-replan-1-budget.md` for the
measurement and mandatory oversized-task recovery. Existing inventory, partial
tests and archived attempt provenance remain available.

GitHub refresh: no issues, PRs or releases; latest master Validate succeeded.
Engram repository index succeeded this session. Repo query hits: AP 00012
`prds/wip/00012-autopilot-package-contract-v1.md:8` (0.0328), inventory discovery
`discovery/00011-autopilot-agent-plugins-port.md:96` (0.0161), and AP 00013
`prds/backlog/00013-autopilot-session-helpers-v1.md:42` (0.0161). Portfolio
adds historical cellar transcripts. Topic: Autopilot package and review
artifact contracts. Portfolio stamp: memory stale=24/dead=1, code
stale=61/dead=1466, PRD stale=9/dead=3079. Review harvest partially succeeded;
older reviews without frontmatter remain parse failures. Task restore reports
no_tasks_dir; no native task restoration was needed.

## 2026-10-27 task 4 build resume

AP 00012 resumes at 3/16 completed, task 4 golden fixtures in progress.
The package stays gated; inventory/map and original review base remain fixed.
GitHub refresh: zero open issues/PRs, no releases, latest master Validate passed.
Related context: repository AP 00012 (0.0328), port retirement/inventory
(0.0161/0.0159); portfolio additionally returns historical cellar transcripts.
Topic: Autopilot package and review artifact contracts. Repository index refreshed.
Portfolio staleness: memory 24/dead 1, code 66/dead 1466, PRD 1/dead 3079.
Review harvest partially succeeded; older files lack frontmatter.
Native task restoration returned no_tasks_dir; canonical workflow tasks stay intact.

## 2026-10-29 AP 00013 build catchup

AP00013 is active on master; AP00012 remains complete. Session helpers accept explicit inputs and emit reports/proposals; the future controller alone owns persistent workflow effects. Existing facade exposes policy only, so helper APIs require a reviewed design before implementation. No publication or installation is authorized.

GitHub refresh: zero open issues or PRs, no releases, latest master Validate succeeded; no failed master runs. Related-context topic: Autopilot session-local helpers. Repo hits: current PRD (0.0328), Helpers module (0.0161), resource closure tests (0.0156), AP00014 adapters (0.0154). Portfolio adds legacy wrappers and transcripts. Portfolio stamp: memory stale24/dead1, PRD stale1/dead3133, code stale73/dead1466. Review harvest is best effort. Task restore: no_tasks_dir; no native tasks restored.

## AP00013 planning stall handoff

AP00013 is in hold after the mandatory check-plan exited 3 for module_drift. The 11-task plan is below the count ceiling and has expansion 2.20; four module groups contain paths not explicitly listed in the PRD. File-only tree entries grant exact paths, not their implicit parent directories. No implementation started and no package code changed. The completed three-dispatch design, raw failed external dispatch, native fallback findings, final external findings and complete task snapshot remain durable. No gate override or cap increase occurred. The canonical stall leaves phase/next_phase build, allowing a fresh session to select the next eligible backlog PRD.

Repository validation passed: 3 plugin packages and 15 skills. Recovery evidence: reviews/00013-plan-gate-stall.md; autopilot/reports/00013-plan-before-stall.json; autopilot/split-notes/00013-autopilot-session-helpers-v1.md.

## 2026-10-30 AP00018 build catchup

AP00018 is selected in wip on master; no implementation tasks exist. AP00013 remains held. The kernel must extract pinned OVCAQ workflow transactions without process/TUI dependencies; later lifecycle/review/records families stay unavailable until implemented. Contract A and the immutable bundle are producer-owned. All canaries use temporary roots.

GitHub: zero open issues/PRs, no releases; latest recorded master Validate succeeded, no failed master runs. Related-context topic: Autopilot canonical controller kernel and protocol. Repo/portfolio hits point to AP00018 overview (0.0328), integration (0.0304/0.0311), Kernel (0.0161), Protocol (0.0159). Index refresh failed with database locked; queries may be stale. Portfolio memory stale24/dead1, code stale80/dead1466, PRD dead3115. Review harvest partially succeeded; older/scratch files lack frontmatter. Task restore: no_tasks_dir.

## 2026-10-30 AP00018 replan build

Preserve completed characterization and 44 retained kernel tests. Remaining work is split into API-isolated test files, schema, store, paths, bootstrap, owner lease, export, provenance registration and docs. No cap changes or completion review. GitHub has no open issues/PRs/releases; latest master Validate passed. Engram repository index succeeded; related topic returns AP00018 overview/kernel/protocol. Portfolio: memory stale24/dead1, code stale82/dead1466, PRD dead3151. Review harvest partially failed on old frontmatter; task restore no_tasks_dir.

## 2026-10-30 AP00018 task 3 recovery build

Task 3 resumes after an operator-scoped Claude Devon round proved eight schema test gaps. Exactly one GPT Tess strengthen pass precedes standard GPT Ivan implementation; no Devon rerun is authorized for task 3. Later tasks retain their original gates. The original work start and prior attempt evidence remain intact.

GitHub refresh: zero open issues/PRs/releases; latest master Validate succeeded and no failed master runs. Related-context topic: Autopilot canonical controller kernel and protocol. Repo/portfolio hits: AP00018 overview (0.0328), integration (0.0311/0.0304), protocol (0.0290/0.0159), kernel (0.0161). Engram indexing failed; queries may be stale. Portfolio stamp: memory stale24/dead1, code stale57/dead21, PRD dead3115. Task restoration returned no_tasks_dir; authoritative workflow tasks remain intact.

Review harvest completed with parse failures on old files without frontmatter.

## 2026-11-01 AP00013 resume build catchup

AP00013 back in wip after AP00018 hold. Two autocodex sessions made no progress on a stale `--scope` (AP00018 task 3, already done); that directive is obsolete. AP00018 task-3 exception stays historical only. GitHub: 0 issues; open PRs #7 (specflow-00010 validator refactor, green) and #8 (dependabot setup-python 7.1.0); no master failures. Related topic: Autopilot session-local helpers; repo hits AP00013 PRD (0.0328), resource-closure helpers test (0.0156), AP00014 adapters (0.0154). Engram index succeeded; portfolio stamp: memory stale24/dead1, code stale52/dead21, PRD dead3031 (exit 1).

## 2026-11-01 AP00013 mid-build catchup (tasks 1-4 done)

AP00013 resumes at task 5 (review_stage.py) of 11; tasks 1-4 committed (characterization, finding groups, evidence checker, dirty-tree/log-sink). work_start_sha 843e6e7. AP00018 stays on hold. GitHub: 0 issues; open PRs #9 (specflow-00008 host integration) and #8 (dependabot setup-python 7.1.0); latest Validate runs green, no master failures, no releases. Related context: engram queries skipped this refresh (cache expired mid-build; topic unchanged: Autopilot session-local helpers), so no new hits are claimed. Review harvest and task restore not re-run.

## 2026-11-02 AP00013 v2 full catchup

AP00013 v1 is now held (cap_regression) with review-03 settled; v2 selected explicitly to correct only T1-T4 (staging/sink/evidence/delivery), no design doc yet. GitHub: 1 open issue (#12, Renovate dashboard), 2 open renovate PRs (#13 setup-python 7.1.0, #14 python 3.15 — both routine dependency bumps, not blocking). **Master Validate is currently RED** (runs 41516085734, 41511458941, both 2026-11-02): `tests/autopilot/test_helper_provenance_real.py` fails because `plugins/autopilot/README.md` is missing from the tested package revision tree (git show 128), and `tests/autopilot/test_controller_capacity.py` / `test_controller_owner.py` / `test_controller_owner_recovery.py` (the AP00018 controller suite) show 19-20 failures — consistent with the session-brief's "known 19 AP00018 controller tests" deferred-failure note. 20 failed, 898 passed, 1 skipped on the latest run. Treat this as the pre-existing red gate the PRD already flags (Success Metrics: "the known AP18 controller failures remain separate... never mask/relabel") — v2's T4 exit criteria explicitly require recording red controller nodes rather than fixing them. The provenance/README failure is new since the last green run (2026-11-01) and needs checking at T4 (source-map/receipt refresh) since it concerns `plugins/autopilot/README.md`, one of T4's own writable paths.

Related context: repo hits are the PRD itself (0.0328), the hold-30 cap stall stub (0.0161), `test_cap_custody_helpers.py` (0.0159), the v1 PRD (0.0156), `test_local_paths.py` (0.0154); portfolio adds historical claude-autopilot park-cap-regressions review and cellar transcripts, nothing new actionable. Topic: "Autopilot session-local helpers v2 cap regression recovery". Portfolio stamp: memory stale=5/dead=0, code stale=34/dead=1232, prd stale=0/dead=105 (exit 1, same as always — stale/dead rows exist, not a new problem). Review harvest upserted the repo's frontmatted review files; everything under `docs/dev/tmp/` and the pre-00002 review files remain `parse_failed` (no frontmatter), as before — no regression there.

## 2026-11-02 AP00013 v2 task-1 recovery build catchup

Full catchup re-run (cache 20m old, but HEAD moved past `944f900` with a non-loop committer, so the delta condition failed). Only three content commits are new since the 22:00 refresh: `18ca409` (v2 design preserved), `f5bfc2e` (interrupted-workflow violation evidence), `7ff920e` (rejected abort provenance), plus two state commits. The invalid direct-edit attempt by a Sonnet coordinator is reverted; its patch is kept as evidence in `autopilot/reports/00013-v2-invalid-work-attempt.patch` and must never reach Tess. Task 1 is pending with no valid worker attempt; `tasks[0].attempts` is deliberately absent because the installed attempt writer rejects an `orchestrator` implementor, and no stamp was forged.

GitHub unchanged from the 22:00 entry: 1 open issue (#12 Renovate dashboard), 2 routine renovate PRs (#13 setup-python 7.1.0, #14 python 3.15), no releases, plus one extra remote branch `docs/ap00015-verification-counts`. **Master Validate stays RED** — latest run 41516085734: 20 failed, 898 passed, 1 skipped. The failures are the known AP00018 controller suite (`test_controller_capacity.py`, `test_controller_owner.py`, `test_controller_owner_recovery.py`) plus `test_helper_provenance_real.py`, which still fails because `plugins/autopilot/README.md` is absent from the tested package revision `527d880c`. Both are pre-existing and separately tracked; neither is this task's to mask or relabel. The provenance failure touches `plugins/autopilot/README.md`, one of T4's own writable paths, so T4 is where it gets checked.

Related context: engram queries were NOT re-run this refresh (identical topic, hits recorded three hours earlier in the entry above: PRD 0.0328, hold-30 cap stall stub 0.0161, `test_cap_custody_helpers.py` 0.0159). No new hits and no fresh staleness stamp are claimed for this session. Review harvest and native task restore were not re-run either (historically `no_tasks_dir`); the authoritative autopilot task list is intact at 0/4.

## 2026-11-02T22:45Z AP00013 v2 task-1 build catchup

Full catchup again (cache 20m old, HEAD moved past `381b1bd` with a non-loop committer, so the delta condition failed). Exactly one content commit is new since the entry above: `24a08a7`, which added `autopilot/reports/00013-v2-self-debug.md` plus the preserved lower-tier Tess draft `00013-v2-lower-tier-tests.py.txt` and wrote that entry itself; `372ef47` is a state commit. So no project fact changed in this refresh.

Standing position for task 1: all four tasks are pending with `model: opus`, `tier_reason: floor`, `qwen_eligible: false`, `qwen_excluded_reason: tier`, verified directly from `state.json` this session. The self-debug report records the root cause (the planner omitted `--default-model opus`, so all four task records compiled to Sonnet) and the bounded recovery. Neither the invalid patch (`00013-v2-invalid-work-attempt.patch`) nor the lower-tier draft may reach Tess.

GitHub unchanged: 1 open issue (#12 Renovate dashboard), 2 routine renovate PRs (#13 setup-python 7.1.0, #14 python 3.15), no releases; remote branch `docs/ap00015-verification-counts` still present. **Master Validate stays RED** (latest run 41516085734, 2026-11-02: 20 failed, 898 passed, 1 skipped): the known AP00018 controller suite (`test_controller_capacity.py`, `test_controller_owner.py`, `test_controller_owner_recovery.py`) plus `test_helper_provenance_real.py`, whose failure is the historical README pin (`git cat-file -e` at the current receipt pin `cce5dad` returns 0), not a new defect. Both are pre-existing and separately tracked; task 4 checks the provenance node, nothing masks or relabels either.

Related context: engram not re-run (identical topic, hits unchanged from the two entries above); no new hits or staleness stamp claimed. Review harvest not re-run. Native task restore: `no_tasks_dir`; the authoritative autopilot task list is intact at 0/4.

## 2026-11-09 AP00018 v2 recovery catchup

Batch 202611090642 selects AP00018 v2 first; AP00014 v2 remains dependency-blocked. Held v1 records and pending critical custody remain intact. Master local HEAD dacba71 includes authorized recovery admission and measured baseline: 20 failed, 1433 passed (19 controller owner/capacity/recovery; one shared CHANGELOG provenance mismatch). No baseline exemption. Current protocol only executes workflow.open; owner payload/schema/test scaffolding exists but the owner dispatcher is absent. Existing store/bootstrap must be characterized and reused. Final suite and successor evidence must cover current bytes. All changes remain local.

GitHub refresh: issue 12 dependency dashboard; Renovate PRs 13/14/15 remain open. Latest master Validate 42124079804 failed with 22 failures, including controller and provenance/roster mismatches at historical 584c42c2. No releases.

Related context: repo and portfolio query Autopilot canonical controller kernel and protocol return held 00018 v1 and current v2 (scores 0.0328 and 0.0323); remaining hits include integration requirements and AP00014 v2 dependency. Portfolio stamp: memory stale=7; transcripts stale=6/dead=4894; code stale=91/dead=1232; PRD dead=140. Review harvest partly succeeded; unstructured historical review files report missing frontmatter. Task restoration no_tasks_dir.

AP00018 v2 build paused at host_per_task_review_transport. Required Pat review cannot currently combine explicit high effort, disabled tools and print-session resume in either available Sonnet wrapper. Gap report and hashes: reports/00018-v2-review-transport-gap.{md,json}. Source characterization task 9 completed (22 schema tests passed, 15 hashes/37 symbols/144 ownership fields verified); task 1 abort retained, split task 10 pending; 1/10 complete. No production edits or PRD completion. Validator 3 packages/15 skills passed. Custody unchanged.


## 2026-11-09 AP00018 v2 transport recovery catchup

Current batch 202611090642 retains exact work base dacba71638e04269e9370a1765adf1cd58b57027. Source characterization task 9 is complete and its outstanding canonical tool-less/high Pat review returned NO FINDINGS, supported by recorded 22-passed schema verification. Task 10 checks missing fixture characterization sections; original owner/capacity repair tasks remain pending. AP00014 v1 critical custody is retained; no push, installation or publication authorized. Current product is unfinished.

GitHub remains one dependency dashboard and three routine dependency PRs (#13, #14, #15), no releases. Latest master Validate run 42124079804 remains red: 22 failed, 1167 passed, 11 skipped (2026-11-05); owner crashes fail to reach intent_dir_fsynced and helper/package digests drift. Current operator baseline (2026-11-09) is 20 failed, 1433 passed; no exemption applies. Related context query autopilot controller kernel v2 recovery returned AP00014 v2 foundation scope at line 98 (0.0325), AP00014 v1 review line 369 (0.0164), AP00013 v3 line 10 (0.0159), AP00018 v2 line 9 (0.0156), and AP00013 v2 review line 19 (0.0154), identical repo/portfolio hits. Repo index refreshed. Task restore: no_tasks_dir; workflow state remains authoritative.

Catchup completion: portfolio status exit 1, memory stale=7/dead=0, transcripts stale=6/dead=5000, findings fresh, PRD dead=140, code stale=93/dead=1232 and 6804 skipped code rows. Review harvest ran best-effort; exit 1 with legacy/scratch missing-frontmatter parse failures retained.

## 2026-11-09T12:2xZ AP00018 v2 Task 4 Claude-host resume catchup

The Codex host paused Task 4 when OpenAI's `cyber_policy` filter ended the mandatory Devon dispatch (adversarial review of the staging-limit tests). The operator moved the resume to the Claude host: the logical opus tier now runs native Claude opus via `autopilot:worker-opus`; Devon's procedure and limits are unchanged, the two consumed Tess calls stay consumed. 6/11 tasks done (1, 2, 3, 9, 10, 11); Task 4 tests committed `d90cb97` (5 failed, 3 passed). Task 4 may need a deliberate change to `StateStore._cleanup_stale_temps`, which today deletes matching publication temps while the contract forbids automatic orphan deletion. AP00014 v1 custody was accepted in `3270459`; custody list is now empty.

Build completed 2026-11-09 (same session): tasks 4-8 done on the Claude host, 11/11; phase review, cycle 1 in a fresh session. Full suite at f5df0f0: 1554 passed, 0 failed, 0 skipped. New: staging budget in actors/owner (store no longer deletes publication orphans), `tools/autopilot/export-controller-contract.py` + committed `contracts/controller-v1.json` (sha256 pinned in the plugin README), README controller docs, successor delivery receipts in `update_helper_map.py`, receipt `reports/00018-v2-controller-delivery-receipts.json` at 50c8c2f and a regenerated source map. Any later README/CHANGELOG/controller byte change needs a new receipt and map regeneration. Host quirks: loupe ruff-formats queued Python files at agent stops (revert reflow on committed files); concurrent `openat(O_CREAT)` can return ENOENT on this host (store-guard initializer race test flakes ~1/3).

GitHub: local master equals origin/master (pushed by the operator ~13:15 local); Validate on master is running for that push; last finished master run 42124079804 red (22 failed). Issue #12 Renovate dashboard; PRs #13/#14/#15 routine. No releases.

Related context: topic `autopilot controller kernel v2 staging artifact budget`. Repo hits: `reviews/00014-autopilot-host-execution-v1-review-2.md:18` (0.0164), `prds/backlog/00021-autopilot-controller-records-v1.md:34` (0.0161), AP00013 v2 reviews 1 and 2 (0.0159/0.0156), AP00012 review 01 (0.0154); none bears on staging limits. Portfolio adds cellar transcripts and an old claude-dev review only. Portfolio stamp (exit 1): memory stale=9/dead=0, transcripts stale=6/dead=5748, PRD dead=140, code stale=91/dead=1232, 8121 skipped. Harvest exit 1 on the usual frontmatter-less files. Task restore: `no_tasks_dir`.

## 2026-11-29 AP00085 catchup

GitHub: issues 18 (stale rule paths), 19 (audit render ignores resolved), 20 (Sonnet wrapper auth loss). PRs 15 pytest 9, 16 shared Renovate preset, 17 non-major dependency updates. Latest master Validate succeeded 2026-11-29. Historical 2026-11-24 red run: 3 failed, 1936 passed, 11 skipped, caused by stale controller/source-map digests. Current work must reseal final bytes and run all gates; no exemption. No releases.

Related context topic: ap00085 worktree prd scope Autopilot worktree PRD scope. Repo hits: AP00085 PRD (0.0164), AP00013 scratch review (0.0161), AP00013 v3 review 2 (0.0159), review 1 (0.0156), AP00019 review 2 (0.0154). Portfolio adds old state-machine-core review (0.0161). Repo index refreshed. Portfolio stamp: memory stale6/dead0; transcripts stale8/dead14300; findings fresh; PRD stale3/dead102; code stale19/dead66; decisions stale1/dead0. Native task restore: no_project_data. Branch diff empty; no changed-symbol consumers yet. Scope integration consumers remain lifecycle.select_eligible callers.

Review harvest 2026-11-29: exit 1; frontmatted reviews upserted, legacy files without frontmatter parse_failed.

## 2026-11-29 AP00085 bounded recovery catchup

Measured this session: branch changes contain planning/lifecycle records only; huge raw transcripts inspected by stat-only fallback. No production changes yet. Latest master Validate succeeded; open issues 18-20 and PRs 15-17 unchanged. Task restore: no_tasks_dir. Related context query ap00085 worktree prd scope Autopilot worktree PRD scope: AP00085 PRD and AP00013 reviews; portfolio adds old state-machine review. Portfolio stale/dead rows remain (memory 9/0, transcripts 8/14300, PRD 4/102, code 19/66). No new relevant architecture fact.

Catchup gap: engram harvest exceeded the 60000 ms inspection budget; retried once at 300000 ms, result recorded below when complete.

Harvest retry result: exit 1, frontmatted reviews imported; legacy missing-frontmatter rows parse_failed. No task restoration occurred.

## 2026-11-29 AP00085 attended build recovery catchup

Scope verified: feature/ap00085-worktree-prd-scope and state PRD 00085. Task 1 complete; task 2 tests committed at dbbfb96. Operator authorized retry of the independent Devon gate with apply_patch for temporary source edits and restoration. Keep prior aborted evidence and all caps. Controller selection consumers include lifecycle and integration tests; their exact-result assertions already retain old fields and add scope. Main checkout has advanced AP00014 work; this branch does not merge or modify it.

Fresh GitHub query: issues 18-20, PRs 15-17, no releases; latest master Validate successful. Historical digest failures remain historical. Branch context uses the skill's large-branch stat fallback for retained raw sessions; production scope module and caller diffs inspected separately. Related repo query: AP00085 capability/title/module/scenarios (scores 0.0164 to 0.0154). Portfolio adds old transcript and policy references. Topic: ap00085 worktree prd scope. Portfolio stamp: memory stale6/dead0, transcripts stale8/dead14300, PRD stale4/dead102, code stale19/dead66, decisions stale1/dead0. Harvest exit 1 on legacy missing-frontmatter files; other reviews imported. Task restore: no_tasks_dir; existing workflow tasks remain authoritative.
