# Assumptions ledger (batch 202611282319, PRD 00014 v2 readmission)

> Tasks 1 and 2 are post-hoc records of the attended recovery (ac421b8, aa7814e, f578bbd); no implementor dispatch ran for them in this plan, so they carry no `ASSUMPTIONS:` lines. The previous ledger (batch 202611242306, PRD 00019) is in git history.

## 8: [D2] plugins/autopilot/scripts/

- Finding 1 (document_location command mode): tested the exact command examples given plus one contrasting "still denied" pair (a file under a non-store directory, and a PRD file with no lifecycle stage) to Devon-proof against an over-broad fix.
- Finding 2 (gemini `-p` prompt / `--bind-job`): placed the bind-job test in the existing `BuildJobArgvTest` class; the inputs-listing consistency test passes before the fix too since the two listing-text sites already match — it exists to lock the invariant through the refactor. Ivan's fix adds a plain instruction sentence ("bind this session to the job with --bind-job") rather than reproducing the exact runnable command jobs.py builds elsewhere, since `build_job_argv` doesn't receive `project_root`/`request_file`.
- Finding 3 (duty coverage gating): inferred the unguarded case from the existing capability-gating pattern in roles.py (`make_row`'s required-capability blockers) and codex.py/gemini.py/claude.py's `IMPLEMENTED_CAPABILITIES` sets (only claude.py implements `"delegation"`); built a concrete case (`implementor_duties = ["delegation"]` on the default codex-gemini profile). Ivan's fix gates on duty names that also match a known capability name (`hosts.CAPABILITY_NAMES`); duties outside that vocabulary (`custody_push`, `document_location`, `state_integrity`) are unaffected.
- Finding 4 (session-var scrub): inferred the exact symbol (`HOST_SESSION_ENV` in tools/autopilot/probe-host.py) and its consumer (`launch()`'s env-scrub) from the file at the finding's line; wrote a direct behavioral test plus controls (primary var stays scrubbed, an unrelated var is not).
- Finding 6/7 (`is_git_push` superset + line continuation): placed both in test_interception_push_grammar.py's existing/new classes matching its docstring convention; added one negative control (`"git pu sh"`, two genuinely separate words) for finding 6. Ivan's fix splices the continuation out entirely and adds a broadened per-segment fallback: any wrapper-command segment containing the word `push` (even with no `git` token) is now push-like, exempting only `echo`/`printf` leaders.
- Finding 5 (`implementor_duties_from_contract` internals): the task asked for a behavior test (not an internals test) on a pure refactor that preserves observable behavior for valid inputs, so the new test passes against both the unfixed and fixed code — expected and intentional, not a red-check miss. Correction (pre-cycle-3 repair, P7): that refactor did not land in task 8; `roles.py` kept `GuardDuty._value2member_map_` until the P7 repair replaced it with `{d.value for d in GuardDuty}`.
- `_store_dir_allowed`'s rule for `meta` (bare directory only) wasn't directly exercised by any failing test; Ivan kept it symmetric with the `prds` branch rather than inventing broader behavior.
- Step 5.7 Pat per-task review could not run (sonnet-run.sh OAuth auth failure, twice) — recorded `review: "failed:auth_failed"` on the attempt; the mandatory PRD-level review lenses (this review cycle) still cover this diff.

## 3: [R3] Archive the prior v2 review cycle files and verify the sealed recovery at final HEAD

- Ivan placed the new capsule sentence directly after the sentence that holds the changed review-3 reference. The task said only "there".
- Ivan ran the validator by its absolute path. Bash does not keep the working directory, and the script does not depend on it.
- MOVED.md uses repository-relative paths in the table, from `docs/dev/project-management/` down.
