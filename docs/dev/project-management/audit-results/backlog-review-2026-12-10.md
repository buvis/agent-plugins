# Backlog review - agent-plugins - 2026-12-10

Verdict: NO-GO (1 Blocking open: the 00015 half of Blocking 1). The 00016 half of Blocking 6 closed 2026-12-10: master's 00016 `eligibility:` line now carries `done/00111-*`, the same one-line change as `feature/00020` at 30d0d1e (the branch's other two hunks revert master's 6f0c37f explicit-PRD edit, so they were not copied). The text synced from `feature/00020` is not reviewed. Do not run a loop on master until `feature/00020` lands: master's `wip/00020` would be resumed while its worktree builds it.

Mode: report-only at first. Steps 8-9 did not run in the review session. The user walked the decisions later on 2026-12-10; see "Decisions applied".
Measured on `master` at `6f0c37f`, 2026-12-10. The working tree is dirty (see Blocking 1).

Only 00113 and 00119 are selectable today. The other six wait on `eligibility` gates
(00015 and 00020 are in `wip/` on feature branches, not in `done/`).
After the decision walk, 00119 is the only selectable backlog PRD, but a loop on master now picks `wip/00020-*` first (see "Decisions applied").

## Map

| # | PRD | template | lines | subsystems | depends on | verdict |
|---|---|---|---:|---|---|---|
| 00016 | Controller integration | standard | 127 | skills, scripts, tools, hooks | 00015, 00020, 00021 (branch adds 00111) | FIX (branch edit not synced) |
| 00017 | Profile conformance | standard | 130 | tools, CI, package docs | 00016 | READY (gated) |
| 00021 | Controller records | standard | 147 | controller, contracts, tools | 00020 | branch text synced, not reviewed (gated) |
| 00094 | Triage registry tests | standard | 109 | tests only | 00111, 00016, installed `ovcaq` | branch text synced, not reviewed (gated) |
| 00096 | Verify verb call sites | standard | 126 | skill text, one test | 00021 | HOLD (in `hold/`) |
| 00108 | Review input and subtests | standard | 117 | review scripts, use-codex | 00015, 00016 | READY (gated) |
| 00113 | Controller ruff clean-up | standard | 149 | `ruff.toml`, controller, pins | 00097 (done) | HOLD (in `hold/`) |
| 00119 | Select skips done upstream | standard | 145 | controller lifecycle, delivery pins | none | READY |

Synced from `feature/00020-autopilot-controller-review` on 2026-12-10 and not reviewed: 00111, 00112, 00114, 00116, 00117, 00118 (all gate on `done/00020-*`), and `wip/00020-*`.

## Findings

### Blocking

1. [backlog] Inventory: `git status` on master shows ` D prds/backlog/00015-autopilot-workflow-parity-v1.md` and ` D prds/backlog/00020-autopilot-controller-review-v1.md`. HEAD still tracks both in `backlog/`; the moves to `wip/` exist only on `feature/00015-*` (`be356ac`) and `feature/00020-*` (`39f843f`). Any restore of the tree (checkout, stash pop, reset) puts both files back in `backlog/`, and 00015 is then eligible -> fails as: selection break (the loop on master enters a PRD that a worktree is already building; 00119 does not guard this, the PRD is not in `done/` upstream). Fix: the user decides. Option A (recommended): merge the two rename commits to master so HEAD matches the tree. Option B: do not run a loop on master until both branches land.
2. [00113] B, Module "Ruff config" and Risks line "`ruff.toml` is protected ... the user applies the two lines": verified that aegis 0.4.1 `hooks/protect_config.py` blocks every Edit/Write to `ruff.toml` that holds more than a `target-version` pin. Phase 0 task 2 adds `per-file-target-version` and `[lint.per-file-ignores]`, so the block is certain, not possible -> fails as: unattended hang (a human must apply the config mid-PRD; Phases 1-2 cannot reach `ruff check` exit 0 without it). Fix: HOLD until the user applies the `ruff.toml` change attended (or merges `e8555d2`, see Question 2). Then replace Phase 0 task 2's edit with a premise: "`ruff.toml` already holds the py312 entry and the UP036 ignore; re-check, stop and report if absent", and delete the Risks line.
3. [00119] C, Phase 0 task: "add `test_select_eligible_selects_normally_without_an_origin` and `test_select_eligible_checks_the_existing_ref_when_fetch_fails` ... asserts that the skip note contains `fetch failed`". The skip note comes from `select_eligible`, which Phase 1 task 1 wires. Phase 0 adds only `done_upstream`. The fetch-fails test cannot pass in Phase 0, and the no-origin test passes before any change -> fails as: wrong-TDD lock-in (the Phase 0 implementor must do Phase 1 work or weaken the test). Fix: move the fetch-fails test and its fixture text to Phase 1 task 1, with the filter `-k "done_on_origin or fetch_fails"`. Change Phase 0 Acceptance to: "`python -m pytest tests/autopilot/test_controller_lifecycle.py -k without_an_origin -q` passes; the test also asserts `done_upstream(root, fetch=True) == (frozenset(), "")` in a repo without origin".
4. [00119] G, Repository Structure (three paths) and Phase 1: the PRD changes `plugins/autopilot/controller/autopilot_state/lifecycle.py` and `plugins/autopilot/CHANGELOG.md` and has no re-seal task. Controller bytes are pinned: `docs/dev/project-management/autopilot/reports/00018-v2-controller-delivery-receipts.json` and `tests/autopilot/test_helper_provenance_real.py` name `lifecycle.py`; 00113 and 00021 each carry a re-seal task for the same reason; CI went red on 2026-11-24 from one unsealed controller file. -> fails as: stall (the final full suite goes red on the provenance tests, and the fix needs files outside the declared tree). Fix: add to the tree `docs/dev/project-management/autopilot/reports/00018-v2-controller-delivery-receipts.json`, `docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json`, `tools/autopilot/source-map.json`. Add a Phase 2 task with the text of 00113's "Re-seal the delivery pins" task and its Acceptance (`update_helper_map.py --map tools/autopilot/source-map.json --check` exits 0; `test_helper_provenance_real.py` and `test_package.py` pass after the commit).
5. [00096] B/C, Phase 0 and Phase 1 Acceptance lines. (a) Task 1 and task 2 each say the filter "passes for these two files", but `test_skills_name_no_verb_the_package_lacks` scans all four files, so it stays red until both tasks are done. (b) Task 2 says "the same filter", which means nothing to a test author who sees only that task. (c) Task 3 says `rg -c "sole writer of .docs/dev/project-management/autopilot/last-verification.json" <each file>` "prints 0": `rg -c` prints nothing on zero matches, and the pattern matches only `skills/work/SKILL.md:469` today. The other three files write "sole writer of `last-verification.json`", "**sole writer** of", or split the phrase over two lines, so the check passes with no edit. (d) Phase 0 is a task whose only deliverable is a red test. -> fails as: rework thrash (per-task gates cannot go green; reviewer and implementor disagree on done). Fix: merge Phase 0 and Phase 1 tasks 1-3 into one task over the four call-site files. Acceptance: "`python -m pytest tests/autopilot/test_skill_verify_calls.py -k "verb or pair" -q` passes; `rg -c "sole writer" <file>` exits 1 for each of the four files; `rg -c "verification.record" <file>` prints 1 or more for each". Keep the `state-schema.md` task as is.
6. [00016, 00021, 00094] E/D, frontmatter `eligibility` and the "Verification record" feature: `feature/00020-autopilot-controller-review` changes these three backlog PRDs and adds 00111, 00112, 00114, 00116, 00117, 00118 to its own `backlog/`. None of it is on master. On the branch, 00016 and 00094 wait for `done/00111-*`, and 00021's "Verification record" feature is replaced ("AP 00020 owns the operation `verification.record` ... The 2026-11-28 version of this feature ... is superseded", user decision 2026-12-05). The master copies gate on 00020 only -> fails as: order break (00016 and 00094 depend on 00111, a higher number that master cannot see); for 00021 the master text defines an operation another PRD now owns. Fix: the user merges the branch's `docs/` PRD commits to master (create-prd step 6: PRDs are saved on the default branch). The merge is clean today (master has not edited those three files since the branch point). Until then, treat this review's text findings on 00016, 00021 and 00094 as findings on superseded text.

### Non-blocking

- [00096] E, Feature "One documented verify invocation" ("is `verification.record` of PRD 00021") and Risks line 1: after the 2026-12-05 decision, 00020 owns `verification.record` and 00021 projects `last-verification.json`. The branch did not update 00096. Fix: write "`verification.record` (AP 00020), projected to `last-verification.json` by AP 00021"; keep `eligibility` on 00021.
- [00113 x 00119] E: both edit `lifecycle.py`. 00113 adds `check=False` to make PLW1510 clean; 00119 then adds three `subprocess.run` calls with no `check=` named. Nothing runs ruff in CI (`rg ruff .github/workflows` finds nothing; control patterns matched). Fix: in 00119 "Read the done list on origin" add "each call passes `check=False`", and add `uvx ruff check plugins/autopilot/controller/autopilot_state/lifecycle.py` to the Phase 1 Exit Criteria.
- [00113] B, Phase 0 task 1: Acceptance "the list is in the commit message" gives a commit with no file change and no command check. Fix: fold the re-measure into task 2 as its Premise line.
- [00113] B, Success Metrics: "`uvx ruff check --target-version py310 plugins/specflow` reports the same findings as before the change" names no baseline, and `uvx ruff` is unpinned (the PRD measured 0.17.6). Fix: write `uvx ruff@0.17.6` in every command; record the specflow baseline count in the metric.
- [00016] C, Repository Structure: `plugins/autopilot/contracts/capabilities.json` does not exist, is not on a `New symbols:` line and no task names it. `tools/autopilot/compatibility.py` is new while `tools/autopilot/build-compatibility.py` exists. Fix: see Question 4.
- [00016] C, Phase 2 task 2: the "compatibility diagnostics" task has no Feature, and its Acceptance also carries the intake 00094 handoff assertions. Fix: add a Feature for diagnostics, or move the handoff assertions to Phase 2 task 1.
- [00016, 00017, 00021] F: 4-5 coarse task lines each ("wire all persistent workflow paths"; 00017 Phase 2 is one task that builds candidates, wires CI, adds the certification command and edits three docs). Sibling PRDs planned to 9, 11, 13 and 47 tasks. Without `plan_expansion: allow`, 16 or more tasks (13 for 00017) stall at `check-plan`. Fix: split the coarse task lines so the plan ratio stays under 3.0; do not set `plan_expansion: allow` to hide it.
- [00017] C, Repository Structure: `docs/dev/tmp/autopilot/` is a directory under `docs/dev/tmp/`, not a file (Path rule). Harmless with `lane: full`. Fix: drop it from the tree; the Behavior line already names the output folder.
- [00021] A, Feature "Verification record": one `(guess: the payload keys are `artifact` and `head_sha`.)` marker. Under the create-prd limit of 2. Moot once Blocking 6 is merged.
- [00021] B, "Controller artifact for OVCAQ": `source_pin (str, the OVCAQ commit the extraction was verified against)` names no commit, and "any 00062 reversion changes available at integration" leaves scope to execution time. Fix: pin the OVCAQ commit in the PRD.
- [00108] B/D, Module "Gate and replay evidence" ("The file tree names the candidate replay helper path if AP 00016 delegates to a package-local parser") and Phase 0: the PRD is written against code that 00015 and 00016 have not landed. `codex-run.sh` and `replay_tests_against_base.py` do not exist; `_parse_summary` and `stage_review` do. The Phase 0 exit ("The plan identifies the active ... paths") has no command check. Fix: set `catchup: force`; re-run this gate on 00108 after 00016 is in `done/`.
- [00108] B, Phase 2 Exit Criteria: `AUTOPILOT_SOURCE_ROOT=~/git/src/github.com/buvis/claude-autopilot` is a host path outside the repo. No other PRD sets it. Fix: drop the variable or state why this PRD needs the frozen source.
- [00096, 00113, 00119, 00094] E, terminology: task lines use `python -m pytest` or `python3 -m pytest`; 00016, 00017, 00021 and CI use `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest`. Fix: use the uv form in every Acceptance line.
- [00096, 00016, 00108] E, same-file contention: all three rewrite `skills/work/SKILL.md` or `skills/review-work-completion/SKILL.md`. 00096 runs first in practice (it needs only 00021). Fix: add `catchup: force` to 00016 and 00108.
- [backlog] Inventory: PRD numbers 00111-00118 are held only on an unmerged branch. No collision today (00119 was allocated above them; the one clash, 00113, was renumbered to 00116 on the branch in `49fbffa`). Closed by the merge in Blocking 6.

### Questions

1. [00096] After AP 00021 (branch text) makes the controller run the gate ("Port CLI-074 so the controller runs the bound gate command ... writes the log and artifact itself"), should the skill call sites name the helper `autopilot.py --verify`, or the controller operation? If the controller, 00096 rewrites text that 00021 and 00016 make obsolete, and belongs in `hold/` or inside 00016.
2. [00113] Branch `bugfix/ruff-autopilot-target` (`e8555d2`, unmerged) already sets `[per-file-target-version]` to py312 for `plugins/autopilot/**`, `tests/autopilot/**` and `tools/autopilot/**`. 00113 specifies the controller folder only, as an inline table. Which scope wins? Both forms in one file are a duplicate key.
3. [00113] With the wider scope of `e8555d2`, do findings outside `plugins/autopilot/controller` become part of 00113, or stay with the "own PRD" named in its Risks?
4. [00016] Is `plugins/autopilot/contracts/capabilities.json` a new file, or does the tree mean `contracts/hosts.json` or the `plugins/autopilot/compatibility/` folder?

## Reshapes

- Merge the PRD commits of `feature/00020-autopilot-controller-review` to master (Blocking 6). Reason: master's backlog is not the real backlog; six PRDs and three edits are invisible to it.
- 00113: HOLD until the `ruff.toml` change is applied attended (Blocking 2). Reason: the loop cannot write that file.
- 00096: HOLD or fold into 00016 if Question 1 answers "controller". Reason: three review surfaces for skill text that two later PRDs rewrite.
- 00016: candidate split into "controller client and skill wiring" and "manual sessions and diagnostics" if the task lines cannot be made finer. Reason: plan-expansion risk; two capabilities over skills, scripts, tools and hooks.

## Gaps

- No selectable PRD moves the port forward. 00015 and 00020 are in flight on branches; everything else on master waits for them. A loop on master today can run only 00113 (blocked) and 00119.
- Between 00096 and 00016 no skill text tells the agent to call `verification.record`, so `last-verification.json` is not written and each review re-runs the suite.
- No PRD adds a ruff step to CI or cleans the repo outside the controller (00113 Risks: "need their own PRD"). Strategic; consider `/assess-evolution`.
- `docs/dev/project-management/autopilot/state.json` on master still names `00014-autopilot-host-execution-v2.md` in phase `build`, batch `202611282319`. That PRD is in `done/`. The effect on a new loop's Phase 0 was not verified.
- The installed plugin (cache `autopilot/0.10.0`) is the old source, so no backlog PRD edits the machinery that runs the batch. No loop self-harm found.

## End state after this batch

A loop on master today, after fixes, lands 00119 (selection and entry refuse a PRD that origin already holds in `done/`) and, once `ruff.toml` is applied by hand, a ruff-clean controller. The port itself (records, integration, conformance, triage registry tests, review input limits) does not move until 00015 and 00020 land from their branches. Still open after the batch: two ruff scopes (branch `e8555d2` and 00113), skill text that names a verb the package lacks (00096 waits on 00021), no CI ruff step, and a backlog split between master and one feature branch.

## Frontmatter tuning

| PRD | suggestion | why |
|---|---|---|
| 00016 | `catchup: force` | 00096 and 00021 change the same skill files and contracts first |
| 00108 | `catchup: force` | written against paths 00015 and 00016 have not created |
| 00016, 00094 | take the branch `eligibility` (adds `done/00111-*`) | dependency moved on 2026-12-03 |
| 00119 | none | `design: skip` and `sonnet` fit; contracts are exact |
| 00113 | none until the hold is lifted | |

All frontmatter keys and values in the eight PRDs are recognized ones.

## Checks run and not run

- Citation check (`check_links.py`): ran, exit 1, 1374 findings repo-wide, 0 in this repo's `prds/backlog/` or `prds/wip/`. One hit under `prds/backlog/` belongs to a different repo (`buvis/ovcaq`); the script scanned outside `--root`.
- Grounding check (`ground_prd.py`): ran, 147 rows: 103 `ok`, 44 `declared-new` or `waived`, 0 `missing`, 0 `unresolved`, 0 `unverified`.
- Lenses A-H: all applied inline (8 PRDs, no subagents).
- plan-tasks rules: read from the installed plugin (`cache/buvis-plugins/autopilot/0.10.0/skills/plan-tasks/SKILL.md`).
- Not verified: whether skill-text bytes (00096) are digest-pinned like controller bytes; how the planner estimates tasks that touch `tools/autopilot/source-map.json` (14.2 MB) and `source-inventory.json` (5.7 MB) against the 150K budget (four done PRDs re-sealed the map, so it has worked); whether bare `python` resolves on this host; the stale `state.json` effect; `wip/` copies of 00015 and 00020 on the feature branches were not reviewed (not in the target directory); the six branch-only PRDs 00111-00118 were not reviewed; external OVCAQ PRD references (00058, 00060, 00061, 00062) were not checked.

## Decisions applied

### Decision walk 2026-12-10

The user made each decision. A delegated session applied them on `master` (parent `92a605b`).

- AP1 (Blocking 1, 6), partly applied. Copied byte-identical from `feature/00020-autopilot-controller-review` at `30d0d1e`: `wip/00020-*` (and `backlog/00020-*` removed from the index), `backlog/00021-*`, `backlog/00094-*`, and the new `backlog/00111-*`, `00112-*`, `00114-*`, `00116-*`, `00117-*`, `00118-*`. No number collides with master (master holds 00113, 00119 and intake 00110, 00120, 00121).
- AP1, not copied: 00016. Master edited it after the branch point (`6f0c37f`, explicit-PRD entry) and the branch copy lacks that edit, so a byte copy reverts it. The branch changes only the `eligibility` line (adds `done/00111-*`). Closes when `feature/00020` merges (the hunks differ, so git merges them), or by a hand edit of that one line on master.
- AP1, not copied: 00015. `feature/00015-autopilot-workflow-parity` at `6e221c4` moves it from `backlog/` to `done/` ("record done state"), not to `wip/`. A move to `done/` is not copied. `backlog/00015-*` stays in HEAD and its work-tree deletion stays unstaged. Closes when `feature/00015` merges to master.
- AP1, new hazard: master now holds `wip/00020-*`. `select_eligible` returns a `wip/` PRD before any backlog check (`plugins/autopilot/controller/autopilot_state/lifecycle.py:273-275`), so a loop on the master checkout resumes 00020 while its worktree builds it. Run no loop on master until `feature/00020` lands.
- AP2 (Blocking 2): 00113 moved to `prds/hold/`, text unchanged. To revive it, the user applies two `ruff.toml` entries in an attended session: a per-file py312 target for `plugins/autopilot/controller/**`, and a UP036 per-file ignore for `plugins/autopilot/controller/main.py`. Alternative: merge `bugfix/ruff-autopilot-target` (`e8555d2`) and add the UP036 ignore. Then move 00113 back to `backlog/`, rewrite Phase 0 task 2 as a premise ("`ruff.toml` already holds the py312 entry and the UP036 ignore; re-check, stop and report if absent"), and delete the Risks line about `protect_config`.
- AP3 (Blocking 5, Question 1): 00096 moved to `prds/hold/`, text unchanged. After 00016 and 00021 are in `done/`, check whether the bare-repo verify bug still exists. Then revive 00096 with the task merge of Blocking 5, or delete it.
- 00119 C (Blocking 3): applied. The fetch-fails test and its fixture sentence moved to Phase 1 task 1, filter `-k "done_on_origin or fetch_fails"`. Phase 0 Acceptance now runs `-k without_an_origin` and asserts `done_upstream(root, fetch=True) == (frozenset(), "")` without an origin. Phase 0 Exit Criteria now match that test.
- 00119 G (Blocking 4): applied. The tree adds the 00018 and 00014 delivery receipts and `tools/autopilot/source-map.json`. New module "Delivery pins" and a Phase 2 task copied from 00113's "Re-seal the delivery pins" (its procedure and Acceptance), with 00113's Phase 2 Exit Criteria.
- Checks after the walk. `check_links.py`: in `backlog/` and `hold/`, 00119 keeps its 5 old rows (example names `00002-b.md`, `00005-x-*`, now lines 118 and 137); copied 00118 has 6 rows (lines 23, 112, example numbers), 00094 has 2 (line 4, `eligibility` targets), 00021 has 1 (line 41, `last-verification.json`); 00096 keeps 2. `ground_prd.py` on `backlog/`: 187 rows, 130 ok, 33 declared-new, 6 missing, 18 unresolved, 24 blocking; 0 in 00119, all 24 in copied PRDs (00114: 4, 00116: 5, 00117: 12, 00118: 3), mostly symbols that the 00020 branch code adds. Copied PRDs stay byte-identical to the branch, so these rows are not fixed here. Re-run this review after `feature/00020` lands.
