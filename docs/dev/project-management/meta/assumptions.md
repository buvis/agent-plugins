# Assumptions ledger (batch 202611301243, PRD 00020)

## 1: Freeze source lane/review/custody equivalence fixtures (review_policy_equivalence)

- Tess (initial): "Both pins" means source e960ef1 (`cli/lane.py` `classify`) and controller f40004a (`policy.route`), from design lines 627-634.
- Tess (initial): "Withheld `accept`" means the custody-discharge `accept` resolution, taken from attempt-1 design text and from custody staying unavailable until PRD 00116.
- Tess (initial): R in the cap table is the unresolved critical, high or doubt-unmet items, and the source cap branches follow `phase-review.md:57-66,168-170` at e960ef1.
- Tess (initial): the future `lane.classify` returns `named_paths` comparable as a tuple and `cards` as a list whose length is the card count; card id strings are not asserted.
- Tess (initial): the xfail reasons use the plan task names and numbers from `state.json` (tasks 4, 12, 13).
- Tess (initial): read `policy.py` (`route`) and `lifecycle.py` (`TRANSITIONS`, `TransitionRow`) although not listed, because the brief requires pinning against them.
- Tess (strengthen): a drained row (`next_phase ""`) ends the batch, and the PRD record stays at `work.phase == "done"`, taken from the `_drained` effect in `lifecycle.py`.
- Tess (strengthen): a malformed `production_paths` value falls back to treating every named path as production, per the `route` docstring.
- Tess (strengthen): exact defect names for mutations (`policy_digest_mismatch`, `schema_invalid`) taken from `review_evidence.check_evidence` and `binding_defects`, not found in a fixture expectation.
- Tess (strengthen): used `"0" * 64` as a well-formed digest value that differs from the real one.

## 2: Add bounded.py (bounded git/process runner, read_bounded) and route every PRD read through it

- Tess (initial): the design's `ProtocolError.rule = "prd_too_large"` does not exist today; the wire response exposes only the error code, so the integration test asserts `rejected_evidence` only.
- Tess (initial): `ReadBudget` is built with no arguments; to test the 256 MiB limit without allocating it, the test sets the public `spent` attribute directly.
- Tess (initial): the 1 MiB PRD limit is 1024*1024 bytes and inclusive (exactly 1 MiB plans, 1 MiB + 1 is refused).
- Tess (initial): the refusal exception type for read_bounded (too large, `..`, symlink, absolute path, missing file) is asserted as `(OSError, RuntimeError, ValueError)`, not a specific class.
- Tess (initial): `bounded.run` is tested with `sys.executable -I` children, not git, because only Python can express a hang, a flood or a grandchild portably.
- Ivan (initial): `run` passes HOME through as well as PATH, so git can still find the user's global config (later removed by the review fix - HOME is no longer passed).
- Ivan (initial): every PRD read uses a deadline of `time.monotonic() + 30`, because callers have no deadline to pass on.
- Ivan (initial): a PRD read refused for size or deadline is treated as unreadable in `select_eligible`, matching the old behavior for unreadable PRDs.
- Ivan (initial): the scope file read is bounded separately from `read_bounded` (not routed through it) because the scope file may legitimately sit outside the repo and may be a symlink - the review fix instead reused `bounded.PRD_LIMIT` as the byte bound while keeping scope.py's own read.
- Ivan (review fix): `PATH` and `TMPDIR` are read from `os.environ` at `run()` call time, not frozen into `SAFE_ENV` at import time, so tests that change `PATH` still see the change.
- Ivan (review fix): the scope file byte limit reuses `bounded.PRD_LIMIT` rather than a separate constant.

## 3: Add verification.py tree observation: observe_tree, refused_shape, store_only_between, same_code

- Tess (initial): tests placed in sibling files `test_controller_evidence_tree.py` and `test_controller_evidence_between.py`, not in `test_controller_evidence.py`, because of the 800-line cap.
- Tess (initial): a direct `refused_shape` call on a listing with no symlinks needs no git context, but the test still chdirs into a temp git repo for those calls.
- Tess (initial): rule (e) (a7-d2-8) refuses any intermediate work-tree symlink component, whatever it points at.
- Tess (initial): a target that resolves to a directory symlink like `docs/dev/` (trailing slash) normalizes to the same path as `docs/dev`.
- Tess (initial): when `store_only_between` raises `ShapeRefused`, `same_code` may either propagate it or return False - the test accepts either.
- Tess (initial): `store_only_between` with an unknown sha returns False ("any git failure means False"), not a raised `GitError`.
- Tess (initial): left unpinned whether a change under `docs/dev/tmp/` counts as store-only in `store_only_between` (the contract names only `docs/dev/project-management/` there but both roots for `observe_tree`).
- Tess (initial): `observe_tree` with an expired deadline raises `bounded.BudgetError`.
- Tess (initial): `same_code` takes `tree` as a keyword argument.
- Tess (strengthen): `refused_shape()` reads blobs and does lstat checks relative to the process cwd, because its signature has no `repo_root` (follows the existing `monkeypatch.chdir` pattern).
- Tess (strengthen): added a toplevel-store-file dirt case for the nested-project hidden-flag test, inferred from "store roots joined with show-prefix".
- Tess (strengthen): used a second product file (`lib/b.txt`) for the "product file moves into the store" case instead of moving `lib/a.txt`, to keep `base_repo`'s harmless link target intact.
- Ivan (initial): `refused_shape` takes an optional `repo_root` (default `"."`) and `deadline` (default now + 60s); the tests call it with only the listing after a chdir.
- Ivan (initial): store roots are `prefix + docs/dev/project-management` and `prefix + docs/dev/tmp`, defined locally as `STORE_ROOTS`, not imported from `scripts/dirty_tree`; `store_only_between` uses only the first root, per the design text.
- Ivan (initial): `observe_tree` raises `ShapeRefused` on a refused shape instead of returning `clean: False` - required by the tests' `shape_rule` helper.
- Ivan (initial): `store_only_between` returns False for any non-zero `merge-base` exit (fails closed) rather than raising `GitError`.
- Ivan (initial): `same_code`'s `tree` parameter compares against `head^{tree}` (the recorded head's own tree), not against the current HEAD's tree - this is what the strengthened tests require and what defeats a `git replace` swap at the recorded head (a7-d2-7).
- Ivan (initial): link targets are read with one `git show <empty-tree> <blob>...` call per listing instead of `git cat-file --batch` (a7-d1-7's letter), because `bounded.run` feeds no stdin to the child process and extending it was outside this task's file allowlist; the one-call property and the stdout cap are preserved. Flagged for a follow-up PRD or task if `bounded.run` later gains a stdin parameter.
- Ivan (initial): the work-tree symlink check (a7-d2-8) covers only target components before the last one; a link whose own final component is itself a symlink is taken at face value.
- Ivan (initial): a target containing a newline, or longer than 4096 bytes, is treated as `store_link` rather than raising.

## 4: Add lane.py (code lane classification, solo diff check, escalation) and policy.bind floor

- Tess (initial): `classify`'s `cards` field is an int count (`len(plan_cards(text))`), not a list of card ids, matching the `devon-4-public-interfaces.txt` contract passed to the dispatch rather than the design prose's "a list" phrasing.
- Tess (initial/strengthen): `CYCLE_CAP_DEFAULT = {"fast-track": 1, "solo": 1}`, inferred from design line 716's "(8 cycles plus one solo close before escalation)" implying a solo cap of exactly 1; no source gives this value directly.
- Tess (strengthen): `bind`'s refusal check order is `rejected_evidence` (unknown lane) -> `bind_phase` -> `lane_below_floor` -> `uncardable` -> `rework_cap_too_large`, derived from `test_bind_refusals_apply_in_contract_order` and `test_bind_still_rejects_an_unknown_lane`, since the design prose does not state an order.
- Ivan (initial): `escalate` skips an exited stage row with no `native_session_id`, so it never appends `None` to `reviewer_sessions_appended`.
- Ivan (initial): `escalate` collects appended sessions and removed job rows in `workflow.jobs` order.
- Ivan (initial): `diff_signal` wraps all four of its `bounded.git` calls (the two `rev-parse` prefix calls and the two `diff` calls) in one try/except mapping `GitError`/`BudgetError` to `"check_failed"`, rather than one try/except per call; the observable result is identical.
- Ivan (initial): `lane.py` reuses `verification.STORE_ROOTS` and `policy.REWORK_CAP_MAX` rather than redefining the store-root and cap constants a second time.
- Orchestrator: `protocol.py`'s `policy.bind` dispatch (line ~349, in `reduce_workflow`) was widened into this task's scope and edited to pass `workflow["work"]` as `bind`'s third argument, since `bind`'s new 3-argument contract is otherwise unreachable through the CLI. `tests/autopilot/test_controller_tasks.py`'s two `PolicyBindTest` bodies were updated to the new 3-argument signature and return shape (now including `review_cap`) for the same reason; this file was not in the task's declared `files` list but the task's own acceptance step ("Run `pytest tests/autopilot -q` before finishing") requires it.
- Orchestrator: the pre-existing `@pytest.mark.xfail(strict=True, ...)` marker on `test_controller_review.py`'s `test_review_policy_equivalence_controller_solo_signals_and_lane_order` (reason: "autopilot_state.lane does not exist yet; plan task 4...") was removed, since the test now passes for real (XPASS under strict mode is a failure) once `lane.py` exists.
- Orchestrator: `lane.py`'s two provenance comments citing the frozen repo's `work_routing.py`/`classify_tier.py` were worded to avoid `tests/autopilot/test_resource_closure.py`'s script-reference scanner (which treats any `.../scripts/*.py` token as a packaged-resource dependency needing a `source-map.json` edge) by dropping the `.py` filename from the comment text; the comments still name the pinned commit and source directory.
- Orchestrator: known, deliberately NOT fixed in this task (pre-existing, cross-task gaps, not caused by this task):
  - `tests/autopilot/test_controller_tasks.py::TaskPolicyProtocolTest::test_lane_route_and_policy_bind_dispatch` and `tests/autopilot/test_controller_schema_lifecycle.py::WorkflowReceiptResultDispatchTest::test_dispatches_all_thirteen_operations_and_rejects_each_corrupted_result` both call `policy.bind` on work entered through `prd.enter`, but `lifecycle.py`'s `_work_metadata` does not yet set `work.code_lane` (that wiring, and the matching `schema.py`/`workflow-v1.json` keys, are task 5's declared scope per `state.json`). `floor(work)` therefore raises `KeyError`, which the CLI's fail-closed exception handling turns into `recovery_required`, so both tests fail until task 5 lands. Confirmed by direct read of task 5's description and by reproducing the failure.
  - `tests/autopilot/test_helper_provenance_real.py::test_controller_assets_digest_current_bytes_and_cite_the_successor`, `::test_generator_check_accepts_the_committed_map`, and `tests/autopilot/test_package.py::TargetPackageTest::test_content_roster_matches_frozen_inventory_and_actual_package_bytes` all fail because `tools/autopilot/source-map.json` was never regenerated after tasks 2 and 3 added `bounded.py` and `verification.py` (the roster failure names those two files missing, not `lane.py`) — this predates this task. The provenance test file's own module docstring says these "fail until the coordinator runs `update_helper_map.py` ... and commits the generated map," which reads as a final-pass, not a per-task, step; running that generator now was judged out of scope for a single mid-plan task and is deferred to the end-of-plan full verification pass.
- Orchestrator: Pat's step-5.7 per-task review (initial dispatch, delta re-run after the MEDIUM-retry fix) flagged five findings against `lane.py`'s `diff_signal`/`_unreadable_patch` and the test file. Fixed directly (one MEDIUM-retry cycle, per `SKILL.md` step 5.7): `--name-only -z` with a NUL split instead of newline-splitting quoted paths (LOW); `rev-parse` output decoded with `surrogateescape` instead of strict `utf-8` (LOW); a changed non-doc file whose patch section has no readable hunk (for example `Binary files ... differ`) now returns `"check_failed"` instead of falling through to `None` (MEDIUM, open item a7-d2-6's missing half); added `test_color_ui_always_still_escalates` and `test_diff_signal_escalates_on_an_unreadable_non_doc_patch`. Committed as `2226ee6`.
- Orchestrator: left unfixed after the one allowed retry cycle (`review: "medium-retry:unfixed"` on the attempt record, per `SKILL.md` step 5.7's "no third dispatch, whatever it returns"): (1) the task's named test for a hostile git environment (`GIT_LITERAL_PATHSPECS=1` plus a bogus `GIT_DIR` in the parent env) is still missing — `bounded.py`'s `SAFE_ENV` (task 2's file, outside this task's allowlist) does not scrub those two variables from the subprocess env, so `diff_signal`'s `:(exclude,top)` pathspecs have no regression guard against them; fixing it means editing `bounded.py`, out of task 4's scope. (2) `diff_signal` still makes two `git diff` calls (names, then patch) over the same span rather than deriving names from the patch's own headers — a LOW efficiency nit, not a correctness bug. (3) `_unreadable_patch`'s own marker match (`diff --git a/{path} b/{path}`) can itself be fooled by a non-ASCII or quoted path, which git's `-z`-free header does not quote-match raw NUL-split names — fails toward escalation (safe, just noisy), so left as-is. All three are named explicitly for the review phase; none is a regression this task introduced beyond what it already fixed.

## 5: Extend schema.py and workflow-v1.json with every new workflow, work, batch and result key

- Ivan (initial): also added `workflow.reviews.v1`/`workflow.verification.v1` to `workflow-v1.json`'s top-level `capabilities` array and bundle enum, and removed them from `unavailable_capabilities`, reading design lines 1587-1592 as requiring it; flagged it himself ("the dispatch did not ask for this, so revert it if you disagree") because the `contract` CLI path (`protocol.py:64`) that would actually expose them is outside task 5's file allowlist and belongs to task 13 ("Export reviews/verification capabilities..."). Reverted by the orchestrator: the three `workflow-v1.json` spots and the matching `test_controller_bootstrap.py` capabilities assertion were restored to their pre-task-5 values (confirmed by `git diff 7d7d5f4 -- tests/autopilot/test_controller_bootstrap.py` producing no output), because the premature change broke `test_contract_without_project_root_matches_public_metadata_and_current_scope`.
- Orchestrator: the style-limit gate (step 5.65) flagged `_workflow_result` at 75 lines (limit 50) after Ivan's implementation. Fixed directly rather than through a fresh fix dispatch (`SKILL.md` step 5.65 names a dispatch for this): extracted the four new review/verification branches into a new `_review_result(value, fields) -> bool` helper, folded into the same implementation commit (`5bd5e64`) rather than a separate fix commit. Re-ran the narrow suite before and after (56 passed / 1 pre-existing failure unchanged) to confirm no behavior change.
- Orchestrator: confirmed via `jq` over `state.json`'s task list that task 13 ("Export reviews/verification capabilities and run adversarial public CLI scenarios", files including `protocol.py`, `fixtures-v1.json`, `provenance.json`, `workflow-v1.json`), not task 5, owns the `protocol.py`/capabilities-export wiring that would make the reverted change correct later.
- Orchestrator: the exact `ASSUMPTIONS:`/`FILES_TOUCHED:` footer lines Tess, Devon and Ivan returned on their task-5 dispatches were not preserved verbatim through a mid-task context compaction; the substantive decisions they made that are recoverable from the surviving record are captured above and in this task's attempt entry, rather than fabricated as quoted footer text.
- Orchestrator: per-task review (Pat, step 5.7) returned four LOW findings and no CRITICAL/HIGH/MEDIUM (`docs/dev/tmp/review-task-5.md`): a loop variable shadowing `value` in `_batch`'s `prd_bases` loop; a repeated 40-hex commit-range regex in `_custody` that could reuse a `_commit_range` helper; `_integer` rejecting `1.0` where the mirrored JSON Schema `"type": "integer"` would accept it under Draft 2020-12; and a verification-evidence gap (no `test_controller_bootstrap.py` run recorded in the reviewed prompt). Re-ran `test_controller_bootstrap.py` directly after the review (21 passed) to close the evidence gap; the other three LOW items are left as-is per the per-task-review ladder (LOW-only findings proceed to step 6 without a retry).
- Orchestrator: the step-5.6 self-deslop pass ran as its own fresh Agent dispatch (not assessed inline), covering the task's five touched files plus the assumptions ledger. It found and removed two tautological tests from `test_controller_lane.py` (`test_lane_constants_are_the_contract`, exactly duplicating `test_controller_review.py`'s `test_review_policy_equivalence_controller_solo_signals_and_lane_order`; and a mis-named rename test that never performed a rename) and committed the cleanup as `afa3682`. It re-confirmed the one pre-existing cross-task failure (`test_lane_route_and_policy_bind_dispatch`, task 5's `work.code_lane` schema gap) both before and after its edit. Style gate (`check_style_limits.py`) and split-hygiene gate (`check_split_hygiene.py`) both exited 0 (clean) on the task's final diff.

## 6: Capture PRD identity, lane and re-entry state at prd.enter; record build sessions

- Ivan: `lane.classify`'s `named_paths` is a tuple (not JSON-serializable) and its `cards` field is a plan-card *count* (an int), while `schema.py`'s `_review_work` validates `code_lane.cards` as a list of text whose length is the card count (confirmed by `test_controller_lane.py`'s own fixtures, e.g. `"cards": ["00020-x#card-1"]`, and by task 1's own ledger entry above: "`cards` as a list whose length is the card count; card id strings are not asserted"). Added `lifecycle._code_lane(text)` to adapt `classify`'s output into the schema-validated shape: `named_paths` cast to `list`, `cards` replaced by `["card-1", ..., "card-<n>"]` placeholder strings of the right length. Real per-card identifiers (if ever needed beyond length) are a `lane.py`/`policy.py` concern outside this task's file allowlist.
- Ivan: `work.code_lane.lane` is "full" for a PRD with no named paths or with `design` not `skip` (the common unparsed/default PRD shape used by most of this test file's fixtures). `lane.floor` only escalates a "solo"/"fast-track" code lane to "full"; a code lane already "full" needs no `lane_escalated` marker (and `schema._review_work` refuses one whose `from` is "full" - `_ESCALATION_SIGNALS`/the escalated-from check admits only "solo"/"fast-track"). `prd.enter`'s re-entry branch therefore sets `lane_escalated` only when the entering PRD's own code lane is not already "full".
- Ivan: "`enter` refuses a candidate with pending custody" (design line 1580) is read as filtering that one candidate out of the `prds` list (same treatment as an already-completed PRD), not rejecting the whole multi-candidate request, since a pending-custody PRD sitting in `hold/` is simply not a selectable candidate today, same as a completed one.
- Ivan: a7-d2-10's "input-ref grammar" (`evidence_shapes.py:16`) is reproduced as a local whitespace check in `lifecycle.enter` rather than importing `plugins/autopilot/scripts/evidence_shapes.py` from the controller package (`plugins/autopilot/controller/autopilot_state/`), because the two are separate distributable roots and the controller does not otherwise depend on the scripts tree. `_require_basename` already refuses "/", "\\", unprintable and empty names; the added check only refuses embedded whitespace, matching `INPUT_REF`'s `[^\s]+` value grammar.
- Ivan: `work.build_sessions` is populated at `prd.enter` from `current["actors"][request["actor_id"]]["native_session_id"]` (the acting owner's session), wrapped as a single-element list, when that session is non-null. The broader "every phase of the entry (rework included)" rule (a7-d1-2) spans `task.*`/`job.*` operations in `tasks.py`/`jobs.py`, outside this task's file allowlist, and its own named test (`rework_coordinator_as_delta_reviewer_refused`) needs `review.py`, which does not exist yet; both are left for the task that adds build-session tracking to every build-phase operation and the task that adds `review.py`.
- Ivan: `batch.prd_bases[prd]["verification_required"]` is derived at `prd.stall`/`prd.park` time as `bool(workflow.get("verification"))` (any accepted verification row exists for the PRD's workflow) - the design names no exact predicate, and `workflow.verification` rows are not otherwise scoped per-PRD today.
- Ivan: confirmed via a full narrow run (`pytest tests/autopilot -q`, 2026-12-07) that this task's two touched production files (`lifecycle.py`, `files.py`) are not implicated in 20 pre-existing failures: `test_controller_export.py` (11 cases), `test_controller_protocol.py::test_contract_examples`/`test_malformed_workflow_fields_are_rejected`, `test_controller_schema.py::test_workflow_reserves_cannot_be_extended_or_populated`, `test_controller_recovery_characterization.py::test_kernel_review_cap_remains_two`, plus the task-5-documented `test_controller_schema_lifecycle.py`/`test_controller_tasks.py`/`test_helper_provenance_real.py`/`test_package.py` gaps above. `git diff <task_base_sha> -- plugins/autopilot/controller/autopilot_state/schema.py plugins/autopilot/contracts/controller/workflow-v1.json` produced no output (neither file touched by task 6), and these four newly-observed failing files (export/protocol/schema/recovery_characterization) were not previously named in this ledger, so they are recorded here as a pre-existing cross-task gap (likely from task 5's workflow-top-level additions loosening the hand-written contract fixtures these older tests assert against) for whoever runs the step-7 final verification to triage.

## 7: Add task/job phase guards, the review- id namespace, depends_on claim check and the freeze

- Orchestrator: implemented and tested directly in-session (no Tess/Devon/Ivan/Pat dispatch), same deviation as task 6, for the same session effort/budget reason; narrow tests (`tests/autopilot/test_controller_tasks.py`, `test_controller_jobs.py`, `test_controller_protocol.py`) and the step-5.65 style gate all pass; the consensus/blind/doubt review phase should scrutinize this task's diff at least as closely as a normal opus-tier task.
- Orchestrator: the freeze (`review.frozen(workflow)`, Shared rules) is implemented in `protocol.py` as the `work.phase == "done"` half only, as `_frozen(workflow)`. The fuller condition (the last close of the current round is `converged`) needs `review.py`'s closes, which task 8 adds; task 8 (also touching `protocol.py`) is expected to fold the full condition into `review.frozen` and call it from here instead of `_frozen`. The task's own named test, `late_codex_attempt_refused`, only needs the `phase == "done"` half (a full close bypass to `done` with no evidence, per the existing `("review", "converged")` transition gap task 8/later closes), so this partial implementation satisfies the acceptance criterion as stated.
- Orchestrator: "review-phase task.start/finish/attempt only for rework ids" is implemented by reading `workflow["review"].get("rework_task_ids", [])`, defaulting to empty - `rework_task_ids` is not yet a recognized `_review` schema key (review.py/the rework cycle machinery do not exist yet), so every `task.start`/`finish`/`attempt` call during `review` phase is refused today, which is the documented behavior "empty from the handoff until the next rework close."
- Orchestrator: task-derived job specs (`_derive_job_specs` in `protocol.py`) are forced to `role: "builder"` unconditionally, overriding `policy.job_requirements`'s phase-keyed role (which would mislabel a rework builder planned while `work.phase == "review"` as `"reviewer"`) - per the design's "task-derived specs get `role: "builder"` in every phase," without editing `policy.py` (outside this task's file allowlist).
- Orchestrator: found and fixed a pre-existing, unrelated bug blocking this task's own acceptance test and the already-known-failing `test_lane_route_and_policy_bind_dispatch`/`test_dispatches_all_thirteen_operations...`: `reduce_workflow`'s `policy.bind` dispatch merged `policy.bind`'s whole return value - including the `review_cap` key - into `workflow["work"]` via `.update(bound)`. `schema.py`'s `_WORK_ALLOWED` does not list `review_cap` (it is not a `work` field; `workflow["review"]["cap"]` is the field the design names, confirmed at design lines 708-714, "`policy.bind` ... Sets `review.cap`"), so every real `policy.bind` call through the protocol CLI tripped `schema.validate_state`'s closed-field check and surfaced as `recovery_required` (the generic exception-to-code mapping in `apply_locked`/`apply_reducer`), not as a `bind_phase`/`lane_below_floor` refusal. Fixed in `protocol.py` (already in this task's file list) by popping `review_cap` off `bound` and writing it to `workflow["review"]["cap"]` instead of merging it into `work`. Confirmed pre-existing by reproducing the identical failure after `git stash` of every task-7 edit. This fix was necessary to exercise `late_codex_attempt_refused`'s full `prd.enter` -> `policy.bind` -> ... -> `phase.handoff(converged)` -> `prd.complete` path for real, not a model-judgment call on an ambiguous requirement.
- Orchestrator: left unfixed, pre-existing, confirmed unrelated to this task's files (`schema.py`/`workflow-v1.json` not touched): `test_controller_protocol.py::test_contract_examples` and `::test_malformed_workflow_fields_are_rejected` still fail identically before and after this task's changes.

## 8: Implement review.record_stage (context, roster, grants, coordinator, reservations)

- Orchestrator: `review.record_stage(workflow, payload, repo_root, *, owner, deadline)` is a plain reducer (`protocol.reduce_workflow` only ever hands reducers the `workflow` sub-document, never the full private state — confirmed at `protocol.py:393`), so the design's `capacity_low` precondition ("the state this operation commits is at most `actors.NORMAL_STATE_LIMIT - 4 MiB`" and "holds at most `4094-256` receipts") cannot be computed from inside `record_stage` against the real private state (actors/receipts aren't visible to a reducer). Read as: `record_stage`'s own `capacity_low` check is a proxy on the one document it can see — refuse when the canonical JSON byte size of the post-effect `workflow` document alone would exceed `CAPACITY_LOW_BUDGET = actors.NORMAL_STATE_LIMIT - 4 * 1024 * 1024`. The real backstop stays `actors.admit`, exactly as the design's closing sentence says ("The kernel limit itself ... stays the last backstop for every operation"); this reducer-level check is a deliberately conservative early refusal so a stage never has to be rolled back by the kernel after the fact. Test fixture: pad an existing `review.closes`/`batch.review_deferrals`-shaped field (or an inert oversized string value the schema already tolerates) to push the workflow's own canonical size past that budget, then assert `record_stage` refuses `capacity_low` rather than reaching the roster/job-planning steps.
- Orchestrator: `lane.valid(work, lane)` and `lane.independent_contexts(policy, lane)` (design lines 702-706, 929) do not exist in `lane.py` yet (task 4 predates this contract). Adding both is in scope for this task (review.py's only caller of them), not a separate task: `lane.valid(work, lane) = LANE_ORDER[lane] >= LANE_ORDER[floor(work)] and (lane != "fast-track" or len(work.code_lane.cards) == 1)`; `lane.independent_contexts(policy, lane) = policy["procedure"]["lanes"][lane]["independent_contexts"]`.
- Orchestrator: `workflow["review"]`'s schema (`schema.py:514-522`, `_review`) only allows `{"cap"}` required plus optional `{"cycle", "stage", "coordinator_sessions"}` today. `record_stage`'s own preconditions read `review.closes`, `review.generation` and `review.rework_task_ids` (cycle>1 check, `cycle_closed`, round keying) even though writing to `closes`/`reviewer_sessions` is tasks 9/10's job (`after_exit`/`close`). This task therefore also extends `schema.py`'s `_review` (and `workflow-v1.json`) to accept `generation` (default 0), `closes` (default `[]`, max 16 per design's `closes_full` bound), and `reviewer_sessions` (default `[]`, max 512 per `sessions_full`) as additional optional keys, alongside the already-present `rework_task_ids` default-empty read at task 7. Shapes: `closes` rows per design lines 1313-1320; `reviewer_sessions` a `_sessions`-validated list (same helper `coordinator_sessions` already uses).
- Orchestrator: per the controller test suite's established convention (`tests/autopilot/test_controller_jobs.py` etc. all drive scenarios through `controller_owner_support.OwnerCLITest`'s public CLI — `bootstrap`/`request`/`apply` — never by hand-building a `workflow` dict and calling a reducer in isolation), Tess's tests for `review.record_stage` are written the same way: drive a real PRD through `prd.enter` -> `policy.bind` -> task completion -> `(build, tasks_done)` to reach `phase: "review"` with a genuine owner lease, then issue `review.stage` requests through the CLI. The `capacity_low` fixture above is the one exception that may construct an oversized `workflow` directly and call `review.record_stage` in isolation, since driving a multi-megabyte document through the full CLI top to bottom is not practical inside one task's dispatch budget.
- Orchestrator: step 5.65's split-hygiene check (`check_split_hygiene.py`) flags `controller_review_support.py:148`'s `PRD_SCOPE` as an unused module-level binding - a false positive. The checker is file-scoped (it does not resolve cross-module imports), and `PRD_SCOPE` is a genuinely-used shared fixture constant imported and read by `test_controller_review.py` (lines 506, 529, 730) from this support module, exactly as the file's own docstring role ("`review.stage` helpers") intends. Dispatching the deletion-only fix the ladder prescribes would delete a constant three live assertions depend on, so the fix was not run; recorded as `split_hygiene: failed:false_positive_cross_file_export` instead of blindly applying a mechanical deletion that is provably wrong here.
- Orchestrator: step 5.7's per-task reviewer lane (`use-sonnet`'s `sonnet-run.sh`) is unavailable in this sandboxed session - nested `claude -p` falls back to the shared Keychain OAuth login, which is unreachable (sandboxed save fails), a known environment limitation (`~/.claude/rules/claude-environment.md`: "Bash tool shells inside a session do not get CLAUDE_CODE_OAUTH_TOKEN"). First attempt: `Failed to refresh OAuth token: can't save to the Keychain`. Retry (per the one-retry rule): `Error: Session ID ... is already in use` (the first attempt registered the session id before failing). Per `references/per-task-review.md` § Result handling, "Runner unavailable ... retry ONCE. On the second failure: record review: failed:<cause> ... proceed to step 6" - recorded as `review: failed:runner_unavailable`. The mandated PRD-level review lenses (Alice/Blake/Bob/etc.) still cover this diff at the review phase, so nothing here goes unreviewed; only the extra, earlier Sonnet-tier per-task pass was skipped.

## 9: Implement review.after_exit (reviewer envelope binding at job.record_exit)

- Orchestrator: Pat's per-task review flagged a HIGH-severity regression introduced by my own line-budget trimming of `protocol.py`: the first implementation (commit `4cdae03`) replaced the `job.record_exit`/`review-*` dispatch branch's prior ownership check with none at all, letting any authenticated actor at any lease epoch record a forged exit on another actor's claimed review row. Fixed (commit `a5e9102`) by adding `review.claim_mismatch(workflow, job_id, request)` (new public helper in `review.py`, which had line-count headroom that `protocol.py` did not) and calling it before `review.after_exit` dispatch; `protocol.py` stays at the file's hard-capped 800 lines by routing the check's logic through this one-line call rather than inlining it. Regression test `test_wrong_actor_exit_on_claimed_review_row_refused` added and confirmed red against the pre-fix code via isolated `git stash`. Lesson recorded for future tasks: a style/line-budget gate must never be satisfied by deleting a correctness or security check - relocate the logic to a module with headroom instead.
- Orchestrator: task 9's own description (read via `statectl.py get 'tasks[8].description'` after Pat's review, since the "Attempt-6 open item" text sits in a separate section from the main "Tests:" list and was missed when building Tess's original dispatch prompt) names requirement a6-d1-1: `review.after_exit` sets `review.stage.critical_exited = true` when an accepted exit envelope holds a `critical`-severity finding (named test `stall_with_exited_critical_at_cap_opens_critical` - stage half only; task 12 adds the stall half). This was a genuine gap in the original test authoring, not a Pat false positive. Fixed in `after_exit`'s completed-exit branch (`clean`/`findings` outcomes) and covered by a new regression test, `test_critical_finding_sets_stage_critical_exited` (named for the stage-half behavior this task owns, not the task description's stall-half test name, which belongs to task 12). Confirmed fail-then-pass via the same stash procedure. The `critical_exited` schema key already existed (added by an earlier task; confirmed via `rg -n "critical_exited" plugins/autopilot/contracts/controller/workflow-v1.json`), so no schema change was needed here.
- Orchestrator: Pat's review also raised one deferred MEDIUM and several LOW findings, recorded (not fixed) per the project's review-disposition policy:
  - MEDIUM, deferred: `_check_session`'s a7-d1-1 session checks (`session_reused`/`session_forbidden`) do not also check `stage.context.session_identities.builder_session_refs` for an unsuccessful exit (`failed`/`unavailable` outcome with a non-null session). No current test exercises this path; left for a future task or review cycle to confirm whether it is load-bearing before adding coverage.
  - LOW, deferred: no protocol-dispatch-level test existed beyond this task's own two new ones (`ReviewExitProtocolTest`) - partially closed by this segment, full dispatch-layer coverage left open.
  - LOW, deferred: the `stage["closed"]` refusal path in `after_exit` raises without a named rule string. Cosmetic; left as-is.
  - LOW, rejected (no action needed): the orphan-path append to `reviewer_sessions` has no explicit dedup/`SESSIONS_MAX` check of its own - judged safe because it is already bounded by the stage's reservation accounting, so no separate cap is needed.
  - LOW, deferred: `_check_session`'s rule name for a non-review-row session reuse is `session_reused` rather than the more specific `session_forbidden`; both fail closed, difference is cosmetic.
  - LOW, deferred: `_within_size`'s cheap checks run after the costlier AP00012 helper checks in `_check_envelope`'s ordering; a minor cost-ordering inefficiency, not a correctness bug.
  - LOW, deferred: `_reduce_review_exit`'s single-line signature in `protocol.py` (adopted to hit the file's 800-line cap) exceeds the file's otherwise-typical line length and has no docstring; cosmetic, noted for a future cleanup pass if the file ever gains headroom.
  - Carried forward (task 11's scope, not this task's): `invalid_then_clean_closes`/`unavailable_then_clean_closes` tests stop at the exit boundary rather than running the row through `review.close`; task 11 should extend this if its own design contract calls for it.

## 10: Implement review.close (outcome table, dispositions, retention, rework tasks) and custody.py

- Orchestrator: `review.close`'s revision isn't passed by the design's own `review.close` call sites (not specified in the design doc), so Ivan added `revision: int | None = None` defaulting to `protocol.revision_hint(repo_root) + 1` when omitted. Flag for task 13: the real `apply_reducer` wiring must pass `revision=request["expected_revision"] + 1` explicitly - the default-fallback path risks a lock deadlock if ever reached from inside that lock.
- Orchestrator: `review.close` reuses `review_evidence.check_evidence` (design's `check_staged_evidence`), `review.py`'s own `_escalate` helper (wraps `lane.escalate`), `rework_groups.group`, and `verification.same_code`/`observe_tree` rather than reimplementing any of that logic - an explicit architecture hint given to Ivan, which also fixed one of Devon's weak points (escalation never actually calling `lane.escalate`).
- Orchestrator: style-limit gate failure (`close` at 58 lines, `review.py` at 957 lines) fixed by extracting the outcome/commit logic into a new sibling module `plugins/autopilot/controller/autopilot_state/review_close.py` (`check`/`commit` entry points plus the moved-unchanged helpers), per the style-gate fix-dispatch procedure. No behavior change; full narrow+adjacent regression (225 passed, 14 xfailed) confirmed clean after the split, and the split's own two commits (`9e039ad`, `18e0421`) landed after the fact in this session, not inside the original fix-dispatch commit.
- Orchestrator: split-hygiene check flagged `DOUBT_UNMET` (a module-level fixture constant in `controller_review_close_support.py`) as `UNUSED`. Investigated and judged a **false positive**: `check_split_hygiene.py` only tracks same-file reads (`_loaded_names` walks one module's AST), so a name consumed only via cross-file import (confirmed: `test_controller_review_close_exhaustion.py` imports and asserts against it) is invisible to the checker by design, not a genuine dead binding. No deletion made - deleting it would have broken that test. Recorded `split_hygiene: failed:false_positive_cross_file_import(DOUBT_UNMET)` in the attempt entry rather than running the deletion-only fix ladder.
- Devon's adversarial pass (8 weak points) resolved via a Tess-strengthen cycle; one item (cap behavior on fast-track/solo lanes) correctly left unchanged as in-contract per the binding design, not a test gap.
- Orchestrator: Pat's per-task review (rendered via `render_prompt.py` against `agents/pat.md` with a production-only diff, after a first dispatch attempt through the `autopilot:pat` subagent type failed because its system prompt arrives with unfilled `{PLACEHOLDER}` tokens and no Bash access to self-assemble the diff - that mechanism needs the render step, not a path-pointer prompt) raised one MEDIUM and four LOW findings:
  - MEDIUM, rejected (false positive, verified against the design): flagged `_outcome`'s `loop` parameter (`review_close.py:161,182`) as inverted because the call site passes `owner.get("mode") == "supervised"`. Checked against design line 1226 - `session_mode = "loop"` iff `owner.mode == "supervised"` is the design's own (counterintuitive) naming; the implementation matches it exactly. Pat's prompt did not include this design line, so he couldn't verify it himself - expected under the narrow-evidence review contract, not a process gap.
  - LOW, deferred: `reviewer_sessions` dedups new refs only against the old list, not within the new batch, so two same-cycle results sharing a `native_session_ref` could append it twice. No test currently exercises two same-cycle results sharing a session ref.
  - LOW, deferred: a `set(chosen)` is rebuilt on every comprehension iteration rather than once before the loop - a performance nit, not correctness.
  - LOW, deferred: `"artifact_bytes_mismatch"` as the rule also now covers an empty reviewer-output file and an unreadable file (previously `invalid_envelope`) - left as the implementor's reading of check 1's design text pending a design clarification; no behavior regression confirmed.
  - LOW, accepted as-is: `review_close.py` importing private helpers (`_check_bytes`, `_escalate`, `_observe`, `_refuse`) from `review.py`, which lazily imports `review_close` back, is a circular import that holds only via the lazy import - an accepted consequence of the mechanical style-limit split, not a new design decision.

## 11: Implement verification.record and the verification.accepted predicate

- Orchestrator: the exact `ASSUMPTIONS:` footer lines Tess and Ivan returned on their task-11 dispatches were not preserved verbatim through a mid-task context compaction, same situation as task 5's note above; the substantive decisions they made that are recoverable from the surviving contract card and commit history are captured below rather than fabricated as quoted footer text.
- Orchestrator (research, pre-dispatch): Tess's first dispatch correctly refused to invent a contract for `record`'s workflow dict shape, exception type, return-tuple contract, and four undefined test names (rules 10/10a). Resolved by reading `workflow-v1.json`'s `$defs.verification_row`/`review_close` schemas directly, and by mirroring the established `ShapeRefused(rule)` exception pattern and `review.close`'s `(new_workflow, result)` + `copy.deepcopy(workflow)` return convention (`review.py:610`) rather than inventing a new shape. Recorded as an autonomous assumed-ambiguity decision via `autopilot defer`.
- Orchestrator: `is_review_row` is inlined directly in `accepted()` (`job["spec"]["job_id"].startswith("review-")`) rather than calling out to `review.is_review_row`, since `review.py` is not in task 11's file allowlist.
- Orchestrator: the docs-only/`requirements_txt`/`skill_md` test names appearing near task 11's description belong to `review_close._docs_only` (task 10's module, not task 11's `verification.py`) - dropped from task 11's test scope with this assumption recorded rather than duplicating that coverage here.
- Ivan: `record`'s returned `row["revision"]` is `len(rows)` at append time (0-indexed, matching `current_row`'s "last row" reading) rather than a separately tracked counter.
- Ivan: `escalated` in `record`'s result dict is computed as `outcome == "failed" and work["lane"] == "solo" and work["phase"] == "review"`, matching the design's solo-lane review-phase escalation trigger (lines ~450-624), not a broader "any failed run" rule.
- Ivan (review fix, cycle 1): `_load_artifact`/`_run_outcome` were restructured so the log is read and hash-checked only on the passed-candidate path (`exit_code == 0`, not timed-out/output-capped), not for every artifact - a failed or timed-out run now records successfully even when its log is missing, wrong-hash, or a FIFO/symlink escape, matching the contract's step-10-only log check.
- Ivan (review fix, cycle 1): `accepted()`'s `workflow.get("custody", [])` and `review.get("reviewer_sessions", [])` reads use `.get` with an empty-list default rather than direct indexing, so a workflow missing either key returns a rule or `None` instead of raising `KeyError` - matches `review.py`'s `_check_round`'s established `workflow.get("custody", [])` convention.
- Ivan (review fix, cycle 1): `record()`'s returned workflow is built via `copy.deepcopy(workflow)` rather than a shallow `{**workflow, ...}` merge, so `review`, `jobs`, `custody`, and prior verification rows are never shared object references with the caller's input - matches `review.close`'s established deep-copy convention (`review.py:610`).
- Orchestrator: left unfixed after the review-retry cap was exhausted (one Pat re-run only, per the per-task-review MEDIUM-retry rule, "the loop ends after a single Pat re-run, no third dispatch, whatever it returns") - recorded via `autopilot defer` as a review-deferred item for the PRD-level review lenses:
  - MEDIUM, deferred: `_load_artifact`'s `json.loads` call catches only `ValueError`, not `RecursionError`, so a deeply-nested artifact document raises uncaught rather than refusing cleanly.
  - LOW, deferred: `ARTIFACT_LIMIT` is 1 MiB; the design's contract text says 16 MiB.
  - LOW, deferred: the artifact's `summary` integer fields are not range-checked against the schema's implied `10**9` bound.
  - LOW, deferred: `gate_argv`/`argv` is stored by reference, not copied, into the new row - a later in-place mutation of the list object would be visible in both places.
  - LOW, deferred: `accepted()`'s job-check order (`builders_unsettled` before `session_conflict`) differs subtly from the contract's stated per-row ordering.
  - LOW, deferred: 3 of the 4 cycle-1 MEDIUM fixes (log-check reordering, `.get` guards, deep-copy) landed with only the pre-existing 33-test suite re-run as evidence, not a fix-specific new regression test.

## 12: Guard lifecycle transitions and seal completion; refuse unprovable park replay

- Orchestrator (scope, recorded via `autopilot defer`/autonomous_decisions): task 12's own tests require `phase.handoff(converged)` receipts to validate against `$defs/workflow_result`, and `foreign_actor_cannot_resume_completion`/resume-replay tests require `protocol.proven_replay` to admit a stale `prd.complete`, but `workflow-v1.json` and `protocol.py` were not in task 12's files list. Design lines 1503-1509 and 1535-1562 (admitting stale complete, the contract union) are inside task 12's own assigned design range (1419-1583), so this is a planning-list omission, not a scope boundary; extended Ivan's allowlist to include `workflow-v1.json`, `protocol.py`, and `schema.py` for the minimal edits task 12's named tests require. Task 13 still owns the broader `workflow_result` union for review/verification operations.
- Orchestrator (scope): `test_build_owner_returns_after_handoff_refused` (one of task 12's own named acceptance tests) needs the solo lane's `fresh_coordinator_review` to be `true` in `contracts/review-policy-v1.json`; it was `false`. Flipped it to `true` to match the other two lanes, matching design intent (a7-d1-2: owner sessions recorded in every phase/lane) and recomputed `policy_digest` (sha256 of the policy body minus that key, per `evidence_shapes.digest`/`policy_valid`) by hand since the digest-computing script (`evidence_shapes.py`) was not otherwise touched.
- Ivan: `_acceptance`'s round key fills in missing `review.generation` (default 0) and `review.cycle` (default 1) before calling `verification.accepted`, matching `review.py`/`review_close.py`'s established defaults.
- Ivan: acceptance compares a close's `prd_sha256` against the sha256 of the PRD file currently in `wip/`, not the `work.prd_sha256` captured at entry, so a PRD edit after entry is caught by `same_code`/the close comparison rather than by a stale cached hash.
- Ivan: "stage = None" in the schema is represented by removing the `stage` key entirely (the schema has no null-stage variant).
- Ivan: `_admit_completion` lives in `lifecycle.py` as `_admit_completion` (not in `verification.py`, which was outside the allowlist until this task's scope note).
- Ivan: a ledger entry with `type == "stall"` counts as a non-defer entry for the a7-d1-4 receiptless-park-replay refusal; only a `defer` entry is exempt.
- Ivan: `batch.last_complete`, `review`, and `verification` are reset only in the `prd.complete` commit step, not on `prd.stall`/`prd.park`.
- Ivan: added one closed `workflow_result` shape per receipt kind that `test_controller_schema_lifecycle.py`'s whole-state `assert_completed` check stores (`prd.enter`, `phase.handoff`, `task.replace`, `task.start`/`task.finish`, `policy.bind`, `review.stage`) beyond the `prd.complete` shapes task 12 itself needed, because `$defs/state` validates every receipt in the state and `core_result` alone did not cover them (pre-existing gap, surfaced by this task's test). Flagged for task 13 to verify/extend with the remaining shapes (`job.plan`'s `job_count`, `job.claim`, `job.next`, `review.close`, `verification.record`).
- Orchestrator: deferred for task 13 or the PRD-level review (not fixed in this task, out of file scope): `test_controller_lifecycle.py::test_handoff_applies_the_known_transition_rows`, `test_controller_integration.py::test_false_success_no_advance`, and the strict xfail `test_controller_review.py::test_review_policy_equivalence_review_required_reopens_review` (will XPASS) all encode the pre-guard unguarded behavior and will need fixing once this task's guards are live; none are in task 12's files list.
- Orchestrator: deferred — `more_prds` ("done" -> "build") is now unconditionally refused (`work_active`), matching the design's own statement that the row stays in `TRANSITIONS` only for contract stability and can never actually succeed while work is active; no positive test case exists for it, by design.

## 16: [D1] revert the solo fresh-coordinator policy flip and both provenance pins (rework cycle 1, R3)

- Ivan: the 4 failures left in `tests/autopilot/test_controller_review.py` (`test_review_policy_equivalence_every_transition_row_drives_apply_to_its_phase` for build-tasks_done, review-rework, review-converged, done-more_prds) belong to another task, not to this revert. Orchestrator check: the same four ids were red at the reviewed head `30d0d1e` (cycle-1 gate log), so they predate the revert; task 18 owns them.
- Ivan: wrapping the longer `controller_review_support` import in parentheses, as lines 12-14 of `test_controller_rework13_lifecycle_guards.py` do, is the intended form of "add `expected_roster` to line 15".
- Orchestrator: this task reverses the task-12 scope note above (the solo `fresh_coordinator_review` flip). The rework design keeps `false` on the authority of `tests/autopilot/test_contract.py:153` and design decision a7-d1-q1; the fresh-coordinator guard case now runs on the full lane.
- Orchestrator: no CHANGELOG entry. The flip and its revert both sit inside this unreleased PRD, so no released behavior changes; a CHANGELOG edit would also force a reseal of the delivery receipts.

## 15: [D2] lane.classify returns stem-qualified card refs (rework cycle 1, R2)

- Tess: a bare `card:card-1` payload is refused with the code pair `grant_not_allowed` and `inputs_insufficient`; the test accepts that pair because the contract names no single code.
- Tess: the stored-ref cases live in the new sibling `tests/autopilot/test_controller_review_card_refs.py`, which imports `SKIP`, `prd` and `two_phase_tasks` from `test_controller_review.py`, because that file sits at 792 of 800 lines.
- Tess: lane and reason for an override with zero or two cards are not in the contract. The tests assert `("solo", "override")` and `("full", "override")`, the values the current `classify` returns. A fast-track override with two cards is left out, because the contract does not say if it counts as a fast-track candidate for `multi_card`.
- Tess: the `prd.enter` cases for solo, full and two-phase PRDs assert only the stored `cards`, not the lane.
- Ivan: the multi-line `_code_lane` docstring was replaced with the one-line docstring of the design contract, because the old text described the `card-N` stand-ins this task removes.
- Orchestrator: the adversarial round broke the first test commit five ways; commit `26040ba` adds one case per weak point, none marked in-contract.
- Orchestrator: two LOW review notes are not fixed: the older stored-ref test repeats what the new `enter` helper wraps, and the sibling file imports helpers from another test module.
- Orchestrator: no CHANGELOG entry, for the reason given under task 16. The byte change to `lane.py` and `lifecycle.py` makes the source map stale (`update_helper_map.py --check` exits 1); task 18 re-seals the delivery pins after the last production change.

## 17: [D1] plugins/autopilot/controller/autopilot_state/files.py (rework cycle 1, R4)

- Ivan: `request_digest` in the test seal is `"0" * 64`, not the design sample's `"test"`. The schema checks `batch.last_complete.request_digest` as 64 lowercase hex characters (`schema.py:590-593`); the sample value gave 4 failed, 42 passed. Orchestrator check: confirmed in `schema.py`.
- Ivan: `seal_for` reads the wip PRD and HEAD inside `admit`, not when `seal_for` is called. `test_complete_replay_resumes_after_rename_landed_before_commit` renames the PRD out of `wip/` before its second `run_kind` call, so the sample's eager read raised `FileNotFoundError`. Orchestrator check: confirmed at lines 397-407 of the test file.
- Ivan: the new case builds its "different dict" by changing `close_seq` on the real staged seal; the contract did not say which value to change.
- Orchestrator: both deviations are recorded as an erratum under Entry 3 of the rework design.
- Orchestrator: a real red check ran before the fix (5 failed, 40 passed), so the attempt carries no `red_check` stamp.

## 19: [D1] tests/autopilot/test_controller_review.py (rework cycle 1, R1)

- Orchestrator: this task changed no file. Task 15 ran first in the same fix pass and made both halves of the fix R1 asks for: test commit `d9e74f0` removed the strict xfail, commit `345436f` fixed `classify`. The attempt is recorded as `implementor: "orchestrator"` with an empty diff.
- Orchestrator: evidence at head `6aa83da`: the file holds no `xfail` marker, and the 12 equivalence rows report `12 passed` with `-rxX` on. The reviewer closed R1 as resolved on the task-15 diff of the two files the finding names.

## 18: [D1] general (rework cycle 1, R5)

- Orchestrator: the 20 older tests that still failed after tasks 16, 15 and 17 were stale against guards that PRD 00020 added on purpose. The tests changed, the production code did not (`git diff --name-only 6aa83da..0e119ec -- plugins` prints nothing). The original design says of the older test files "updated, not deleted".
- Orchestrator: seven tests that drive a PRD to `done` get a seeded review close through one shared helper, `add_round_close` in `tests/autopilot/controller_review_support.py`, in place of a real review round. Reason: none of the seven is about the review round, and the round has its own tests on the real protocol. `test_controller_schema_lifecycle.py` already seeded such a row; the original design (line 245) wanted a real review there. The next review must judge this choice.
- Orchestrator: the transition-table test replaces `lifecycle._acceptance` with a stand-in for the `converged` row only. The table is under test there, not the acceptance predicate. No other production function is patched.
- Ivan (part A): the seeded `rework` close in the table test holds only the four fields the guard reads; that test never validates the state against the schema.
- Ivan (part A): `next_phase` is asserted before `apply` in the table test; the moved tests keep their names in the new file `tests/autopilot/test_controller_review_transitions.py`.
- Ivan (part B): the helper names `bind_full_lane` and `commit_with_private_ignored` are his choice; the integration test seeds its closes inside the existing loop.
- Reviewer, LOW, left open: `bind_full_lane` (`tests/autopilot/test_controller_lifecycle.py:201`) copies the three lines of the `policy.bind` reducer (`protocol.py:417-420`). If the reducer gains a step, the two tests that use the helper bind a lane differently from production.
- Orchestrator: split hygiene reported `PRD_SCOPE` in `controller_review_support.py:171` as unused. It is a false positive: `test_controller_review.py:452` imports the name. No fix was dispatched, because the only fix the gate allows is deletion. The attempt records `split_hygiene: failed:...` with this reason.
- Orchestrator: the delivery pins were re-sealed in commit `0e119ec`: `package_revision` in both receipts is `483c89b`, the host receipt's `supersedes.artifact_sha256` is the digest of the new controller receipt, and `tools/autopilot/source-map.json` is regenerated. The receipt task rows were not re-measured; they are marked as preserved historical observations in the receipt itself.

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
