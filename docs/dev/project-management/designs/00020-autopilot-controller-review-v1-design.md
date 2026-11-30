# Design: Autopilot controller review, lanes and evidence guards (AP00020)

## Architecture fit

Targets `plugins/autopilot/controller/autopilot_state/`, the controller kernel
AP00018 built and AP00019 extended (lifecycle, tasks, policy, jobs; done). The
contract `plugins/autopilot/contracts/controller/workflow-v1.json` reserves
`review.record_stage`, `review.close` (`workflow.reviews.v1`),
`custody.record`, `custody.discharge` (`workflow.custody.v1`) and
`verification.record` (`workflow.verification.v1`) under
`/x-controller/reserved_operations`; those three capabilities and
`workflow.waves.v1` sit in `/x-controller/unavailable_capabilities`. This PRD
implements those five reserved operations plus four new wave operations and
moves the four capabilities to available. `workflow.records.v1`
(`artifact.record`, `records.commit`) stays reserved and unavailable for
AP00021.

Layering (from `designs/00011-autopilot-standalone-design.md` § Ownership and
§ Contract A): the controller owns lanes, required reviews, escalation,
custody and verification acceptance; helpers under `plugins/autopilot/scripts/`
(AP00012 policy and evidence contracts, AP00013 helpers) own semantic
classification and staging; OVCAQ owns processes, worktrees and wave
mechanics; hosts own pre-action interception (push refusal); AP00016 owns
controller-issued job credentials (`prds/backlog/00016-...-v1.md:39`, "Bind
manually started sessions to controller-issued job credentials"). The
controller never launches a reviewer, never runs the verification command and
never creates a wave worktree. It runs bounded read-only `git` queries
(precedent: `lifecycle._head_commit`, `lifecycle.py:350`) and, only in the
separate `mint-stubs` CLI command, the git writes the default-branch registry
needs.

Current gaps this PRD closes, verified in code:

- `lifecycle.TRANSITIONS[("review", "converged")]` (`lifecycle.py:111`)
  accepts a convergence claim with no evidence. The strict xfail
  `tests/autopilot/test_controller_rework13_lifecycle.py:130` pins it, and
  `test_controller_schema_lifecycle.py:461-469` depends on the bypass.
- `("review", "rework")` (`lifecycle.py:110`) changes nothing: no `cycle`
  field exists and `work.rework_cap` (`lifecycle.py:365`) is never enforced.
- `policy.bind` (`policy.py:152`) accepts any lane in any phase.
- `task.replace` (`protocol.py:326`) has no phase guard and accepts
  `status: "completed"`.
- Task-derived job specs take their role from the phase
  (`policy.job_requirements`, `policy.py:143`), so rework builders planned in
  the review phase are labelled `reviewer`.
- `jobs.claim` (`jobs.py:76`) does not check dependencies.
- `schema._workflow` (`schema.py:372-375`) freezes `workflow.review` at
  `{"cap": 2}`.

Deployment fact that shapes migration and rollback: the controller package is
not published or installed anywhere (`plugins/autopilot/README.md:328`, "This
package is not published to any marketplace"; the installed plugin cache
`~/.claude/plugins/cache/buvis-plugins/autopilot/0.10.0` holds no
`controller/`). Every existing controller store lives in a temporary test
root.

## Module placement

New files (all under `plugins/autopilot/controller/autopilot_state/`):

- `review.py` - `review.record_stage` and `review.close` reducers; the
  expected-context builder; the helper loader; the pure evidence seam
  `check_staged_evidence`; the attempt ledger; the outcome tables.
- `lane.py` - code lane classification and the solo diff check, both ports
  of the source predicates; lane order; the escalation effect.
- `custody.py` - `custody.record` and `custody.discharge` reducers, the
  pending-custody guard, and the default-branch registry `mint_stubs`
  (CLI-121..125, intake 00094).
- `verification.py` - `verification.record` reducer, the bounded git runner,
  tree observation and the same-code rules.
- `waves.py` - the four wave reducers. Pure semantics: no worktree, process
  or merge action.

Edited files:

- `protocol.py` - nine new operations join `REDUCER_OPERATIONS`;
  `validate_reducer_payload` gains one branch each; `reduce_workflow`
  dispatches them and gains keyword arguments `actor_id`, `actor_role`,
  `revision`, `owner` (`apply_reducer` passes them from `request` and
  `current`); `apply_reducer` maps `review.HelperError` to
  `incompatible_contract` and `verification.GitError`/`BudgetError` to
  `rejected_evidence` (`BudgetError` with `retryable: true`); the
  `job.claim` branch refuses a review job whose dependencies have not exited;
  the `job.record_exit` branch calls `review.after_exit` only when the row
  actually changed; task-derived job specs get `role: "builder"` in every
  phase; `public_contract()` lists grow.
- `tasks.py` - phase guards (below).
- `schema.py` - `workflow.review` validator unfrozen (optional keys);
  optional `workflow.custody`, `workflow.verification`, `workflow.wave`;
  optional work keys `prd_sha256`, `code_lane`, `consensus_engine`,
  `doubt_reviewer`, `codex_implemented`, `gate_argv`, `lane_escalated`,
  `stage_seq`; optional `batch.accepted_reviews`; one `_workflow_result`
  branch per new result shape.
- `lifecycle.py` - `enter` captures PRD identity and lane; guarded `rework`
  and `converged` effects; `reset_prd_fields` resets review state;
  `complete` rechecks acceptance; `enter` refuses a PRD with pending custody.
- `policy.py` - `bind` enforces the build phase and the code floor, and
  sets `review.cap`.
- `files.py` - `prd.stall` with site `cap_critical` requires custody proof.
- `plugins/autopilot/controller/main.py` - new `mint-stubs` subcommand.
- `plugins/autopilot/contracts/controller/workflow-v1.json`,
  `fixtures-v1.json`, `provenance.json` (the 40 `workflow.reviews.v1` rows
  and the custody and verification rows move from `deferred` to targets);
  the `runtime_validation` text "workflow reserves are immutable" becomes
  "each workflow reserve is owned by its capability; owners add optional
  keys only".
- Delivery evidence, regenerated last (PRD Phase 2 task 2), following the
  recipe of the AP00019 close-out (`e3cd8d4`) and AP00085 (`52f54ce`):
  `tools/autopilot/export-controller-contract.py` (literal `OPERATIONS`,
  `:32`, and `CAPABILITIES`, `:54`, gain the new names) regenerates
  `plugins/autopilot/contracts/controller-v1.json`; the README sha256 pin
  (`README.md:405`) and operation prose (`:485-495`);
  `plugins/autopilot/CHANGELOG.md`; the living successor receipt
  `docs/dev/project-management/autopilot/reports/00018-v2-controller-delivery-receipts.json`
  gets the new `package_revision`, `paths` (new controller files are under
  `CONTROLLER_PREFIXES`, so `validate_successor_receipts` accepts them
  unchanged) and task rows; the AP00014 host receipt
  (`reports/00014-v2-host-delivery-receipts.json`) gets its `supersedes`
  refreshed to the new successor bytes, exactly as `52f54ce` did; then
  `tools/autopilot/update_helper_map.py` regenerates
  `tools/autopilot/source-map.json` (new files get asset and
  `authored_file_owners` rows). The AP00013 receipts and every archived
  receipt stay byte-identical. No generator change is needed.

Tests (PRD Structural Decomposition): new `tests/autopilot/test_controller_review.py`,
`test_controller_lane.py`, `test_controller_custody.py`,
`test_controller_evidence.py`, `test_controller_waves.py`; updated, not
deleted: `test_controller_protocol.py:187-218`,
`test_controller_bootstrap.py:262-277`, `test_controller_lifecycle.py`
(`TransitionRow.effect` gains `repo_root`), `test_controller_tasks.py` (phase
guards), `test_controller_jobs.py` (builder role, claim dependencies),
`test_controller_rework13_lifecycle.py` (the xfail becomes a passing test),
`test_controller_schema_lifecycle.py:461-469` (runs a real review before
`converged`).

## Interfaces & contracts

### Shared rules

- All nine operations are reducers: `protocol.authorize` (receipt cache by
  `request_id`, credential, `expected_revision`), a reducer over a deepcopy
  of `workflow`, one `_transaction_locked` commit of state plus receipt. A
  rejection leaves state byte-identical.
- Payload shape errors are `invalid_request`; workflow-level refusals are
  `rejected_evidence` with a note naming the rule; a missing or invalid
  packaged policy or helper is `incompatible_contract`.
- While `workflow.pause` is set (terminal by contract, `files.py:311`) or
  recovery is active, `review.*`, `verification.record` and `wave.*` are
  refused; `custody.record` and `custody.discharge` stay available so an
  obligation can always be discharged.
- Budgets (all work runs under the exclusive state lock, so every cost is
  bounded):
  - every git call goes through `verification.git(repo_root, *args,
    deadline)`: `subprocess.run(["git", *args], cwd=repo_root,
    capture_output=True, timeout=min(30, remaining))`, stdout capped at
    16 MiB; timeout, non-zero exit or over-cap output raises `GitError`;
  - one operation has a 120-second monotonic deadline shared by all its git
    calls and file reads; exceeding it raises `BudgetError`
    (`rejected_evidence`, `retryable: true`, nothing written);
  - file reads (`verification.read_bounded(repo_root, rel, limit)`) accept
    only a relative path without `..`, refuse any symlink component (lstat
    walk), require a regular file and read at most `limit` bytes (64 MiB for
    logs, 16 MiB for artifacts, 1 MiB for PRDs); over limit is a refusal;
  - `review.close` accepts at most 256 evidence artifacts and 512 findings.
- Helper loader `review.helpers() -> types.SimpleNamespace` imports, once and
  lazily, from `Path(__file__).resolve().parents[2] / "scripts"` exactly
  `review_evidence`, `evidence_shapes`, `cap_check`, `findings`,
  `dirty_tree`, and `verification` under the alias `scripts_verification`.
  It never imports `roles`, `guards`, `jobs`, `hosts` or `custody` from
  `scripts/`. Any failure raises `review.HelperError`. Both trees ship inside
  `plugins/autopilot`, so package containment holds. The controller calls no
  helper function that runs git itself except `cap_check.classify_findings`,
  which carries its own 30-second per-call timeout (`cap_check.py:22`).
- `review.load_policy() -> dict`: `review_evidence.load_policy()` then
  `evidence_shapes.root_valid(policy, policy)` (self-consistent
  `policy_digest`); failure raises `HelperError`.
- Record-only rule: `dirty_tree.STORE_PREFIX`
  (`docs/dev/project-management/`) for committed diffs and
  `dirty_tree.STORE_PREFIXES` (adds `docs/dev/tmp/`) for working-tree dirt,
  the same split `dirty_tree` uses; the controller defines no prefix of its
  own. Status records are parsed with `dirty_tree._iter_porcelain_z_records`
  and judged with `dirty_tree._dirty_path_is_in_store` (rename sources
  included), after prefixing with `git rev-parse --show-prefix` when
  `repo_root` is below the toplevel.

### verification.py

```python
class GitError(RuntimeError): ...
class BudgetError(RuntimeError): ...
def git(repo_root: str, *args: str, deadline: float) -> str: ...
def read_bounded(repo_root: str, rel: str, limit: int, *, deadline: float) -> bytes: ...
def observe_tree(repo_root: str, *, deadline: float) -> dict:
    """{"head": hex40, "tree": hex40, "clean": bool}; clean = every
    `git status --porcelain=v1 -z --untracked-files=all` record is in
    STORE_PREFIXES."""
def store_only_between(repo_root: str, old: str, new: str, *, deadline: float) -> bool:
    """old == new, or `git merge-base --is-ancestor old new` exits 0 and
    every path of `git diff --name-only --no-renames -z old new` starts with
    STORE_PREFIX."""
def same_code(repo_root: str, recorded_head: str, *, deadline: float) -> bool:
    """observe_tree clean and store_only_between(recorded_head, HEAD)."""
def parse_counts(text: str) -> dict | None:
    """Last match wins over the helper line scripts_verification.SUMMARY_RE
    (PASS n FAIL n SKIP n EXIT n) and the pytest summary
    r"^(?:=+ )?((?:\d+ (?:passed|failed|errors?|skipped|xfailed|xpassed|warnings?|deselected)(?:, )?)+) in [0-9.]+s"
    (multiline; matches -q and bannered output). Returns {"passed",
    "failed", "skipped", "exit": int|None}; errors add to failed; exit is
    the helper line's EXIT field, else None."""
def current_row(workflow: dict) -> dict | None:
    """The newest workflow["verification"] row."""
```

`verification.record` -> `workflow.verification.v1`.

- Payload: `{"artifact": {"path": str, "sha256": hex64}}` - the
  `verification-artifact-v1` JSON the AP00013 helper
  `scripts/verification.run_verification` wrote.
- Checks: active PRD in phase `build` or `review`; the artifact and its
  `log.path` read through `read_bounded` and hash to their declared digests;
  the artifact has exactly `scripts_verification._ARTIFACT_KEYS`, `kind ==
  "verification-artifact-v1"`, `schema_version == 1` and the helper's field
  types (`argv` non-empty list of str, `exit_code` int, booleans for
  `timed_out`, `output_limit_exceeded`, `head_moved`, `reusable`,
  `dirty_paths` list).
- Command binding: the first record of a PRD sets `work.gate_argv =
  artifact.argv`; every later record must have the same argv ("verification
  command changed"). Callers choose the gate once per PRD; it cannot be
  swapped for a weaker command later.
- Code binding: `observe_tree` clean, and either `artifact.head_sha == HEAD`
  (`reused: false`), or `scripts_verification.reuse_verdict(prior=artifact,
  argv=work.gate_argv, project_root=Path(repo_root), head_sha=HEAD)` returns
  a tuple whose first item is `"reused"` (`reused: true`). Anything else is
  "verification is not for the current code".
- Consistency, else rejected ("inconsistent verification artifact"):
  `timed_out`, `output_limit_exceeded`, `head_moved` all false;
  `dirty_paths == []`; counts = `parse_counts(<log tail, last 2,000,000
  bytes>)` is not None; `(exit_code == 0) == (counts.failed == 0)`; when
  `counts.exit` is not None, `counts.exit == exit_code`.
- Outcome: `"passed"` iff `exit_code == 0`, else `"failed"`. This matches
  the AP00012 rule that a `ran` verification's outcome follows its exit code
  (`review_evidence.verification_defects`, `:449-469`).
- Effect: append to `workflow["verification"]` (max 16, oldest dropped)
  `{"code_identity": HEAD, "ran_at": artifact.head_sha, "reused": bool,
  "argv", "exit_code", "output_path": log.path, "output_sha256":
  log.sha256, "counts", "outcome", "revision"}`. When `work.lane == "solo"`
  and the outcome is `"failed"`, also `lane.escalate(workflow, "suite_red")`.
- Result: `{"code_identity": hex40, "outcome": "passed"|"failed",
  "reused": bool, "escalated": bool}`.

Reuse is only what the helper's `reuse_verdict` grants (a green
PASS/FAIL/SKIP/EXIT artifact of the same argv, ancestor with store-only
changes). A `pytest -q` artifact is never reusable under that helper; it is
still accepted at its own HEAD.

### lane.py

Ported from the frozen source (`buvis/claude-autopilot`, pin `e960ef1`,
read-only): `cli/lane.py` (`is_hook_path`, `is_production_path`,
`security_triggered`, named-path and card extraction) and
`cli/lane_check.py` (`diff_signal`). The Phase 0 characterization confirms
the decision table `policy.route` already ports (pin `f40004a`) equals the
table at `e960ef1`; a difference is reported, not silently merged.

```python
LANE_ORDER = {"solo": 0, "fast-track": 1, "full": 2}
SOLO_SIGNALS = ("unnamed_path", "security_diff", "check_failed",
                "critical_finding", "high_unresolved", "suite_red",
                "review_failed")

def prd_inputs(text: str) -> dict:
    """{"lane", "named_paths", "production_paths", "design", "plan_cards",
    "cards"}; "cards" lists the card ids the source extraction yields."""
def classify(text: str) -> dict:
    """{**policy.route(prd_inputs(text)), "named_paths", "cards"}."""
def floor(work: dict) -> str:
    """"full" when work has lane_escalated, else work["code_lane"]["lane"]."""
def diff_signal(repo_root: str, start: str, head: str, *, deadline: float) -> str | None:
    """Source lane_check semantics over `git diff --name-only --no-renames -z
    start..head` and `git diff start..head` minus STORE_PREFIX paths: any
    changed hook or production path -> "unnamed_path" (a solo PRD named
    none); security_triggered(patch, files) -> "security_diff" (fires on
    paths and on added or removed lines; doc files never fire); GitError ->
    "check_failed"; else None."""
def escalate(workflow: dict, signal: str) -> dict:
    """Only from lane "solo" and only with a SOLO_SIGNALS value:
    work.lane = "full", work.lane_reason = f"escalated:{signal}",
    work.lane_escalated = {"from": "solo", "signal": signal},
    review.cycle = 1, review.stage = None, review.rework_task_ids = [],
    review.cap = work.rework_cap if present else 2. Job rows stay; the next
    stage takes a new stage_seq, so ids never collide."""
```

`prd.enter` (edited, `lifecycle.enter`) stores, from the PRD bytes it moves
(read through `read_bounded`): `work.prd_sha256`, `work.code_lane =
{"lane", "reason", "named_paths", "cards"}` from `lane.classify`,
`work.consensus_engine` (frontmatter `consensus_engine` via
`frontmatter.declarations`, one of `legacy|workflow|shadow`, else
`"legacy"`), `work.doubt_reviewer` (`fable|codex`, else `"codex"`),
`work.codex_implemented = False`, `work.stage_seq = 0`.

PRD identity is rechecked (sha256 of the wip PRD bytes equals
`work.prd_sha256`) by `review.record_stage`, `review.close`,
`phase.handoff (review, converged)` and `prd.complete`; a mismatch is "PRD
bytes changed since entry", remedy: stall and re-enter.

`policy.bind` (edited): refused unless `work.phase == "build"`; refused
("lane weaker than code classification") when
`LANE_ORDER[payload.lane] < LANE_ORDER[lane.floor(work)]`. Sets
`review.cap`: `"full"` -> `work.rework_cap` if present else 2;
`"fast-track"`/`"solo"` -> the lane's `rework_policy.cycle_cap_default`
(1). Result unchanged: `{"lane", "lane_reason"}`. `lane.route` is unchanged.

### tasks.py guards

- `task.replace`: refused unless `work.phase == "build"`.
- `task.start`/`task.finish`/`task.attempt` in phase `review`: only ids in
  `review.rework_task_ids`.
- `task.attempt` with `implementor.casefold() == "codex"` sets
  `work.codex_implemented = True`; nothing resets it within a PRD.

### review.py

State: `workflow["review"]` keeps required `cap`; optional (default in
brackets): `cycle` [1], `stage` [None], `closes` [[]] (max 8),
`rework_task_ids` [[]].

```python
class HelperError(RuntimeError): ...
def helpers() -> types.SimpleNamespace: ...
def load_policy() -> dict: ...
def review_job_id(seq: int, job_ref: str, attempt: int) -> str:
    return f"review-s{seq}-{job_ref}-a{attempt}"
def codex_present(workflow: dict) -> bool:
    """work.codex_implemented, or any completed task with an empty attempts
    list (unknown implementor fails toward the larger roster)."""
def resolve_roster(policy: dict, lane: str, review_pass: str,
                   facts: dict) -> tuple[list[dict], list[dict]]:
    """(resolved_roster, excluded_jobs). Initial pass: each
    required_reviewer_jobs id as {"job_id", "role_id", "required": True,
    "activation": None}; conditional_reviewer_jobs rows are evaluated in
    policy row order against facts (keyed by the predicates' capability
    names); a job joins once, "required": False, "activation":
    {"predicate_id": <first holding row>, "observed": {"capability",
    "value"}}. excluded_jobs holds {"job_id", "predicate_id", "observed":
    {"capability", "value"}} for each row whose job did not join. Delta pass:
    the lane's delta_reviewer_jobs, all required. role_id from
    policy["reviewer_jobs"]. Matches review_evidence.valid_exclusions
    (:83-97) and the accepted fixtures full-eve-guard and full-carl-activated."""
def check_staged_evidence(policy: dict, context: dict, evidence: dict,
                          ledger: dict[str, list[dict]],
                          artifact_bytes: Callable[[str], bytes | None],
                          forbidden_sessions: set[str]) -> list[str]:
    """Pure seam: review_evidence.check_evidence defects plus the controller
    binding defects below, sorted. No git and no store, so all 55 AP00012
    fixture cases run through it with their own context and policy."""
def record_stage(workflow, payload, repo_root, *, deadline) -> tuple[dict, dict]: ...
def close(workflow, payload, repo_root, *, owner, revision, deadline) -> tuple[dict, dict]: ...
def after_exit(workflow: dict, job_id: str) -> dict: ...
```

`review.record_stage` -> `workflow.reviews.v1`.

- Payload: `{"execution_profile": str, "gemini_cli_available": bool,
  "allowed_inputs": <the allowed_inputs object of review-evidence-v1
  $defs.expected_context>, "builder_session_refs": [str]}`.
- Preconditions: `work.phase == "review"`; PRD identity; `work.start_commit`
  set; `observe_tree` clean; no pending custody for `work.prd`; when
  `review.cycle > 1`, the last close is for `cycle - 1` with outcome
  `"rework"` and every `rework_task_ids` task is `"completed"`; no closed
  stage with a terminal outcome (`cap_pause`, `cap_regression`,
  `cap_critical`, `park_required`); a stage already open for this cycle may
  be replaced only while none of its jobs is claimed (its unclaimed rows are
  dropped).
- Solo diff check first: lane `"solo"` and `lane.diff_signal(repo_root,
  work.start_commit, HEAD)` non-None -> `lane.escalate`, then the stage is
  built for `"full"` in the same commit.
- `work.stage_seq += 1`; `seq = work.stage_seq`.
- Facts (go only into `resolve_roster`): `{"gemini_cli":
  payload.gemini_cli_available, "doubt_reviewer": work.doubt_reviewer,
  "implementor_codex_present": codex_present(workflow)}`.
- The context has exactly the ten keys `evidence_shapes.context_valid`
  accepts, all computed here: `lane = work.lane`; `review_pass = "delta"`
  iff `review.cycle > 1` and the lane's `delta_reviewer_jobs` is non-empty,
  else `"initial"`; `execution_profile = payload.execution_profile` (must
  exist in `policy.execution_profiles`); `consensus_engine =
  work.consensus_engine`; `policy_digest`; `source_bindings =
  {"prd_sha256": work.prd_sha256, "base_sha": work.start_commit,
  "head_sha": HEAD, "tree_sha": TREE, "scope": {"kind": "prd", "refs":
  [work.prd[:5]]} for full and solo, {"kind": "card", "refs":
  work.code_lane.cards} for fast-track, "allowed_input_manifest_sha256":
  allowed_inputs.manifest_sha256, "prior_evidence_sha256": <last close
  evidence_sha256 for delta, else None>}`; `resolved_roster` and
  `excluded_jobs` from `resolve_roster`; `allowed_inputs`;
  `session_identities = {"builder_session_refs": sorted({payload refs} |
  {exit_fact.native_session_id of every job row with spec.role ==
  "builder"} - {None}), "independent_contexts_required":
  lane.independent_contexts}`.
- Input grants: every roster job's `allowed_inputs.per_job[J]` is
  non-empty and contains a `prd:` ref (the PRD grant the AP00013
  `stage_review` helper requires, `review_stage.py:632-640`).
- The context must pass `context_valid` and `not context_invalid(policy,
  context)`; failure is `rejected_evidence` ("expected context invalid:
  roster, exclusions or input grants").
- Review jobs: for each roster job J, one row `review_job_id(seq, J, 1)`
  through `jobs.plan`, spec `{"job_id", "role": "reviewer", "depends_on":
  [], "input_digests": [evidence_shapes.digest(allowed_inputs.per_job[J])],
  "isolation": "fresh-session", "tier": "policy", "effort": "high",
  "source_digest": context_sha256, "resource_digest": policy_digest,
  "permitted_operations": ["job.record_exit"]}`.
- Effect: `review.stage = {"seq", "cycle", "lane", "review_pass",
  "context", "context_sha256": evidence_shapes.digest(context), "jobs":
  {J: [<attempt-1 id>]}, "closed": False}`. Callers read the context from
  `snapshot` and pass it to `stage_review`; staging follows `record_stage`.
- Result: `{"cycle": int, "seq": int, "lane": str, "review_pass": str,
  "context_sha256": hex64, "required_jobs": [str], "escalated": bool}`.

`review.after_exit(workflow, job_id)` (only for a row of the open stage,
only when `job.record_exit` changed the row): the exit fact must have
`outcome` in `clean|findings|failed|unavailable`; for `failed` or
`unavailable`, while `len(stage.jobs[J]) < (reviewer_retry_limit + 1) *
(1 + <1 if the profile's role binding for J has a fallback, else 0>)`,
append the next attempt row (`depends_on` = the exited row) to
`stage.jobs[J]` and `workflow.jobs`. An identical replayed exit changes
nothing and plans nothing.

`review.close` -> `workflow.reviews.v1`.

- Payload: `{"evidence": <review-evidence-v1 record>, "rework_group_ids":
  [str], "rework_tasks": [{"group_id": str, "id": str, "subject": str}],
  "deferred_finding_ids": [str], "dismissed": [{"finding_id": str,
  "reason": str}]}`. No payload field carries a context, a session mode or
  a regression list.
- Checks, in order, each failure `rejected_evidence`:
  1. An open, unclosed stage for `review.cycle` (one close per stage); PRD
     identity; `observe_tree` clean with `HEAD == stage head`.
  2. `check_staged_evidence(...) == []`. Exception: lane `solo` with every
     defect in `{"required_job_failed", "retry_limit_exceeded"}` and the
     attempt ledger exhausted -> outcome `escalated` (`review_failed`),
     committed. Controller binding defects:
     - `attempt_history_mismatch` - for each roster job J, the evidence
       results for J are exactly one per row of `stage.jobs[J]`, attempt
       numbers `1..n` in order;
     - `reviewer_not_finished` - a row of `stage.jobs[J]` without an exit
       fact (unclaimed or still running); so a failure cannot close while a
       retry is pending;
     - `exit_outcome_mismatch` - a result outcome differs from its row's
       exit-fact outcome;
     - `session_not_bound` - a clean/findings result whose
       `native_session_ref != exit_fact.native_session_id`;
     - `session_forbidden` - a session ref in `forbidden_sessions`: every
       builder session the controller knows and, when `state.owner` is set,
       `owner.native_session_id` (the coordinator session bound at
       `owner.acquire`, `owner.py:55`, can never be a reviewer);
     - `artifact_bytes_mismatch` - an evidence artifact whose file
       (`read_bounded`) does not hash to its `sha256`.
  3. Verification: the gate result `G` is `evidence.verification`, which is
     either `{"status": "not-applicable", "reason"}` with `reason` in the
     lane's `verification_not_applicable_reasons` and every path of `git
     diff --name-only start_commit..HEAD` record-only or ending in `.md`
     (docs-only, decided by the controller), or equal to
     `verification.current_row(workflow)` (which must have `code_identity
     == stage head`) as `{"status": "ran", "argv", "exit_code",
     "output_artifact_id": <id of the evidence artifact whose sha256 ==
     row.output_sha256>, "code_identity", "outcome"}`.
  4. Dispositions: the finding ids of `rework_group_ids` (groups from
     `evidence.groups`), `deferred_finding_ids` and `dismissed` partition
     `evidence.findings` exactly; `dismissed` and `deferred_finding_ids`
     hold only `medium`/`low` findings (a severe finding is always rework);
     `rework_tasks` has exactly one row per rework group plus, when `G` is a
     failed run, exactly one row with `group_id: "verification"`; task ids
     unique and new in `workflow.tasks`.
- Derived facts: `session_mode = "loop"` iff `state.owner` is non-null with
  `mode == "supervised"`, else `"interactive"`. `R` = rework findings plus,
  when `G` failed, one synthetic `high` item `verification`. `regression`
  (full lane at the cap, non-critical `R` only): the controller renders a
  `## Consolidated Findings` table from the severe findings in `R` (columns
  in the layout `findings.reviewed_rows` parses; a round-trip test proves
  `reviewed_rows` returns exactly those rows) and calls
  `cap_check.classify_findings(repo_root=Path(repo_root),
  review_text=<that table>, previous_head=<previous close head_sha>,
  head=stage head)`; any row with `regression` True or None, a failed
  verification, or a `CapCheckError` counts as a regression (fail toward
  stall, as the source does).
- Outcome (`c = review.cycle`, `K = review.cap`, `severe` = `critical` or
  `high`; first matching row wins, top to bottom; the lane is `stage.lane`):

  | lane | condition | outcome |
  |---|---|---|
  | solo | initial, a critical finding | `escalated` (`critical_finding`) |
  | solo | initial, a severe finding whose `file` is outside `work.code_lane.named_paths` | `escalated` (`high_unresolved`) |
  | solo | delta, severe in `R` | `escalated` (`high_unresolved`) |
  | any | `R` empty | `converged` |
  | full | `c < K` | `rework` |
  | full | critical in `R` | `cap_critical` |
  | full | interactive | `cap_pause` |
  | full | loop, regression | `cap_regression` |
  | full | loop, no regression | `converged` (all of `R` deferred) |
  | fast-track | initial | `rework` |
  | fast-track | delta, severe in `R` | `park_required` |
  | fast-track | delta | `converged` (`R` deferred) |
  | solo | initial | `rework` |
  | solo | delta | `converged` (`R` deferred) |

  `converged` additionally requires no pending custody for `work.prd`, and
  `G` passed or docs-only not-applicable; a converged row with a failed `G`
  cannot occur because a failed `G` makes `R` non-empty.
- Effects, one commit: `stage.closed = True`; append to `review.closes`
  `{"seq", "cycle", "lane", "outcome", "evidence_sha256":
  evidence_shapes.digest(evidence), "context_sha256", "prd_sha256",
  "head_sha", "tree_sha", "verification_revision": <row revision or None>,
  "results": [{"job_ref", "attempt", "outcome", "native_session_ref"}],
  "deferred": [<full finding record for every deferred id, evidence field
  cut to 2000 characters>], "custody_op_id"}`; then: `rework` -> one
  pending task per `rework_tasks` row (`{"id", "subject", "status":
  "pending", "depends_on": [], "attempts": []}`) and
  `review.rework_task_ids`; `converged` -> append `{"prd", "cycle",
  "head_sha", "tree_sha", "prd_sha256", "evidence_sha256",
  "verification_revision", "wave_id": <wave id when work.prd is the
  wave's assembly PRD, else None>}` to `batch.accepted_reviews` (max 64,
  oldest dropped); `cap_critical` -> `custody.open_entry`; `escalated` ->
  `lane.escalate`; `cap_pause`, `cap_regression`, `park_required` record the
  close only. After a terminal outcome the only exits are `prd.stall`
  (sites `cap_pause`, `cap_regression`, `cap_critical`,
  `fast_track_blocked`) or `prd.park`; raising the cap means editing
  `rework_cap` in the PRD after the stall and re-entering.
- Durability: deferred findings live in the committed close row, so a crash
  after close loses nothing. Copying them into the plugin's batch deferred
  ledger (the file `mint-stubs` reads) is the plugin layer's job today and
  AP00021's `records.commit` later; both read the close row.
- Result: `{"cycle": int, "outcome": str, "task_ids": [str],
  "custody_op_id": str|None}`.

### lifecycle.py edits

- `TransitionRow.effect(workflow, repo_root)`.
- `("review", "rework")`: requires the last close is for `review.cycle`
  with outcome `"rework"` and every `rework_task_ids` task `"completed"`;
  then `review.cycle += 1`, `review.stage = None`, `review.rework_task_ids =
  []`.
- `("review", "converged")`: requires the last close is for `review.cycle`
  with outcome `"converged"`; PRD identity; no pending custody for
  `work.prd`; `verification.same_code(repo_root, close.head_sha)`; and the
  newest verification row is the close's `verification_revision` row or a
  later passed row for the same code (a later failed row revokes the
  acceptance). Then the existing `_converged`.
- `reset_prd_fields` also sets `review = {"cap": 2}` and `verification =
  []`; `custody`, `wave` and `batch.accepted_reviews` are batch-level and
  survive.
- `complete` re-runs the converged-handoff checks against the PRD's
  `batch.accepted_reviews` row before starting the move saga ("code, PRD
  or verification changed after review acceptance").
- `enter` refuses a candidate with pending custody and captures the work
  keys listed under lane.py.
- `prd.stall` with `site == "cap_critical"` requires a pending custody row
  for the PRD whose `op_id` equals the last close's `custody_op_id`.

### custody.py

State: `workflow["custody"]` (optional, default `[]`): `{"op_id": str,
"prd": str, "site": "cap_critical", "commit_range": "<hex40>..<hex40>",
"branch": str|None, "findings": [<full critical finding records>],
"ledger_keys": [str], "cycle": int, "follow_up": None | {"kind": "stub",
"name": str, "number": int, "commit": hex40, "ledger_key": str,
"default_branch": str} | {"kind": "deferred", "reason": str,
"ledger_key": str}, "discharge": None | {"choice":
"revert"|"branch-and-revert"|"accept", "head_sha": hex40, "actor_id": str,
"revision": int}}`. Bound: 64 rows; a new row first drops the oldest
discharged row, and is refused ("custody ledger full") when all 64 are
pending - a pending obligation is never dropped.

```python
MAX_RANGE = 500
DEFER_REASONS = ("remote_unreachable", "push_rejected", "retries_exhausted",
                 "default_branch_busy", "default_unsafe",
                 "no_default_branch", "scan_budget_exceeded")
def pending(workflow: dict, prd: str | None = None) -> list[dict]: ...
def open_entry(workflow: dict, *, prd: str, cycle: int, start: str,
               head: str, branch: str | None, findings: list[dict],
               revision: int) -> str:
    """op_id = f"{prd[:-3]}-r{revision}-custody"; commit_range =
    f"{start}..{head}"; ledger_keys = [triage.ledger_key(finding_text(f))
    for each finding], the same key mint-stubs computes for that finding."""
def default_branch(repo_root: str, *, deadline: float) -> tuple[str, bool] | None:
    """(name, has_remote) per the registry rule below."""
def record(workflow, payload, repo_root, *, deadline) -> tuple[dict, dict]: ...
def discharge(workflow, payload, repo_root, *, actor_role, actor_id,
              revision, deadline) -> tuple[dict, dict]: ...
def mint_stubs(project_root: Path, *, ledger: Path, batch_id: str,
               prds_dir: Path, retries: int = 3) -> dict: ...
```

`branch` is `git symbolic-ref --short -q HEAD` (None when detached).

`custody.record` -> `workflow.custody.v1`: attaches follow-up identity.

- Payload: `{"op_id": str, "follow_up": <stub or deferred object>}`.
- Checks: the row exists, is pending, has no follow-up (an identical replay
  is a no-op); `follow_up.ledger_key` is in the row's `ledger_keys`. Stub:
  `default_branch` must equal the controller's `default_branch(...)`;
  `<commit>` is an ancestor of `refs/remotes/origin/<default>` (remote) or
  `refs/heads/<default>`; `git cat-file -e
  <commit>:docs/dev/project-management/prds/hold/<name>` succeeds; the
  blob's first 20 lines carry that key as `ledger_key:` or in
  `ledger_keys:`. Deferred: `reason` in `DEFER_REASONS` (a retryable
  registry deferral; a later `custody.record` cannot replace it, but
  discharge still requires the follow-up to exist).
- Result: `{"op_id": str, "follow_up": "stub"|"deferred"}`.

`custody.discharge` -> `workflow.custody.v1`.

- Payload: `{"op_id": str, "choice": "revert"|"branch-and-revert"|"accept",
  "head_sha": hex40}`.
- Checks: row pending with a follow-up; `head_sha == HEAD`; range at most
  `MAX_RANGE` commits; `accept` requires `actor_role == "operator"` (the
  attended decision). `revert` and `branch-and-revert` (source
  `cli/custody.py` `_refuse_unless_clean`, `_reverted_targets` semantics):
  the current branch equals the row's `branch`; `observe_tree` clean; every
  commit `C` of `git rev-list <range>` has a commit in `<range end>..HEAD`
  whose message contains `This reverts commit <C>.`;
  `branch-and-revert` also requires `refs/heads/custody/<prd stem>` to equal
  the range end. A partial revert is refused.
- Effect: sets `discharge`. Result: `{"op_id": str, "choice": str}`.

Protected actions refused while custody is pending: `converged` close and
handoff, `prd.complete` and `prd.enter` for that PRD; `wave.plan` naming
that PRD; `wave.authorize_land` while any row is pending. The push refusal
stays a host hook; the controller exposes `workflow.custody` through
`snapshot`.

### Default-branch registry (`custody.mint_stubs`, CLI-121..125)

CLI: `python3 controller/main.py --json mint-stubs [--project-root PATH]
[--state STATE] --batch BATCH [--prds PRDS]`; the `mint-stubs` subparser has
`add_help=True`, so `-h` works (CLI-122). Meanings preserved: `--state`
(CLI-123) is the autopilot `state.json` path whose directory holds
`deferred/<batch>-deferred.json` (default
`<project-root>/docs/dev/project-management/autopilot/state.json`);
`--batch` (CLI-124) names that ledger; `--prds` (CLI-125) is the PRD root
(default `<project-root>/docs/dev/project-management/prds`). The ledger is
the plugin's deferred JSON; the controller only reads it. Exit 0 (nothing
deferred), 3 (a deferral, retryable), 2 (usage or ledger error, as in the
source), 9 (I/O). The source recorded minted names in
`state.batch.minted_stubs`; the controller does not write plugin state, so
the caller records them from the result and binds a stub to custody with
`custody.record`.

Ported unchanged in meaning from the source `cli/triage.py` (pin
`e960ef1`): `LedgerError`, `ledger_key` (with `render_report._normalize`),
`load_ledger`, `qualifies`, `finding_text`, `slugify`, `render_stub`, the
folding of related keys into one stub (`mint_stubs`, `:374-417`, which
writes every folded key under `ledger_keys:`), file name
`hold/<NNNNN>-triage-<slug>-v1.md`. The ledger is never written.

New behavior (intake 00094 Must have):

- Default branch: `git symbolic-ref --short refs/remotes/origin/HEAD`;
  with a remote but that ref unset, the `ref: refs/heads/<x> HEAD` line of
  `git ls-remote --symref origin HEAD`; with no remote, local `master`, else
  `main`; else defer `no_default_branch`.
- Remote: `git fetch origin` (timeout 120 s) before each attempt; failure
  defers `remote_unreachable`.
- Reservations: five-digit `^(\d{5})-` basenames under
  `prds/{backlog,wip,hold,done}`, `intake/*/` item directories and
  `discovery/`, from the caller worktree, every ref (`git for-each-ref`,
  then `git ls-tree -r --name-only <ref> -- <dirs>`), and history (`git log
  --all --name-only --format= -- <dirs>`). Next = max + 1. Historical and
  unrelated refs reserve numbers, never ownership. Each attempt has a
  300-second deadline; overrun defers `scan_budget_exceeded`.
- Ownership: a key is owned iff the first 20 lines of a PRD in the caller
  worktree or at the default tip (`git show <tip>:<path>`) carry it as
  `ledger_key:` or in `ledger_keys:`. A stub's whole folded key set is
  rechecked after every refetch; one owned key skips the stub.
- Publication, one stub at a time: `git worktree add --detach <mkdtemp>
  <tip>`; write the stub; `git add`; `git commit` (hooks run); require
  `git rev-parse HEAD^@` to print exactly `<tip>` and `git diff
  --name-status <tip> HEAD` to be exactly one `A` line for the stub; remote
  -> `git push origin HEAD:refs/heads/<default>`, then `git ls-remote
  origin refs/heads/<default>` equals the commit. The temporary worktree is
  removed in a `finally` (`git worktree remove --force`, `git worktree
  prune`). The caller's checkout, index, refs and files are never written.
- Retry: only a non-fast-forward rejection (`[rejected]` with
  `non-fast-forward` or `fetch first`) retries, at most `retries` (3) times
  after the initial rejection, each time refetching, rescanning numbers and
  rechecking ownership at the new tip. Any other push failure defers
  `push_rejected` at once with git's stderr; exhaustion defers
  `retries_exhausted`.
- No remote: when the caller's checkout has the default branch checked out,
  defer `default_branch_busy` before writing. Otherwise commit in the
  detached worktree on the local tip, then: default checked out in another
  worktree -> that checkout's `HEAD` must still equal `<tip>` and its
  `docs/dev/project-management/` must be clean, then `git -C <that> merge
  --ff-only <commit>`; checked out nowhere -> `git update-ref
  refs/heads/<default> <commit> <tip>` (compare-and-swap); otherwise defer
  `default_unsafe`.
- Result JSON: `{"minted": [{"name", "number", "ledger_keys", "commit"}],
  "skipped": int, "deferred": [{"ledger_keys", "reason", "detail"}],
  "default_branch": str|None, "default_tip": hex40|None, "awaiting_sync":
  [name]}`. `default_tip` is the committed tip for the post-loop
  synchronization AP00016 owns; `awaiting_sync` lists stubs the caller's
  branch lacks.

### waves.py (`workflow.waves.v1`)

State: `workflow["wave"]` (optional, default None): `{"wave_id": str,
"lanes": [{"lane_id": str, "prds": [str], "paths": [str], "member": None |
{"outcome": "drained"|"unfinished"|"stalled", "head_sha": hex40,
"completed_prds": [str]}}], "assembly": None | {"lane_ids": [str],
"member_heads": {lane_id: hex40}, "assembly_prd": str, "revision": int},
"landing": None | {"assembly_head": hex40}, "closed": bool}`.

- `wave.plan` `{"wave_id", "lanes": [{"lane_id", "prds", "paths"}]}` (1..3
  lanes): refused while an unclosed wave exists; prds non-empty, unique
  across lanes, each in `prds/backlog/` or `prds/wip/`, none with pending
  custody; paths relative; no path of one lane equal to or a directory
  prefix of a path of another. Result `{"wave_id", "lane_count"}`.
- `wave.record_member` `{"wave_id", "lane_id", "outcome", "head_sha",
  "completed_prds"}`: `completed_prds` within the lane's prds; outcome
  `"drained"` needs a non-empty `completed_prds`; an identical replay is a
  no-op, a different second record is refused. Result `{"wave_id",
  "lane_id", "outcome"}`.
- `wave.authorize_assembly` `{"wave_id", "lane_order": [str],
  "assembly_prd": str}`: every lane recorded; `lane_order` is a permutation
  of the `"drained"` lanes; `assembly_prd` is a PRD in `prds/backlog/`
  outside every lane; records the immutable `lane_ids`, the member heads and
  the revision. With no drained lane the wave closes instead. Result
  `{"wave_id", "lane_ids": [str], "closed": bool}`.
- `wave.authorize_land` `{"wave_id", "assembly_head": hex40}`: assembly
  authorized; no pending custody anywhere; every recorded member head of
  `assembly.lane_ids` is an ancestor of `assembly_head`; a
  `batch.accepted_reviews` row with `prd == assembly.assembly_prd`,
  `wave_id` equal to this wave, acceptance revision after
  `assembly.revision`, and `verification.store_only_between(repo_root,
  row.head_sha, assembly_head)` (the accepted review is of exactly this
  assembly, or a record-only descendant). The assembly PRD is reviewed the
  way the source does it (`wave_review.py`): entered and taken through build
  and review in this workflow. Effect: `landing`, `closed = True`. Result
  `{"wave_id", "assembly_head", "authorized": true}`.

### Contract, schema, versioning, migration and rollback

- `workflow-v1.json`: `/x-controller/implemented_operations` += the nine
  names; `/x-controller/capabilities` += `workflow.reviews.v1`,
  `workflow.custody.v1`, `workflow.verification.v1`, `workflow.waves.v1`;
  `/x-controller/reserved_operations` keeps `artifact.record`,
  `records.commit`; `/x-controller/unavailable_capabilities` =
  `["workflow.records.v1"]`; one `/$defs/<name>_payload` and one
  `/$defs/request/allOf` entry per operation; the envelope operation enum,
  `/$defs/bundle/properties/operations` (`maxItems` 29) and the capability
  enum updated; the state `$defs` drop `cap const 2` and add the optional
  keys.
- `fixtures-v1.json`: per operation one valid and one invalid request case
  (`test_controller_protocol.py:81-87`), plus scenarios for each named
  acceptance case.
- `schema._workflow_result`: one branch per new result key set.
- Versioning: `protocol_major` stays 1; clients discover the new behavior
  through the advertised capabilities (`designs/00011` § Contract A).
  `SCHEMA_VERSION` stays 1: every new key is optional, so every AP00019
  state still validates.
- Migration: none is needed for data; behavior on old work is defined and
  fail-closed. A PRD entered by an AP00019 controller has no `prd_sha256`
  or `code_lane`: `review.record_stage`, `policy.bind` and `prd.complete`
  refuse it ("PRD entered before review acceptance existed; stall and
  re-enter"), and a PRD already in `done` phase without an
  `accepted_reviews` row cannot complete without a fresh review. No live
  store exists today (see Architecture fit), so this only governs test and
  canary roots.
- Rollback: revert this PRD's commits. Because no live store exists, no
  state needs restoring today. For any store created later, the AP00018
  operator archive procedure (`designs/00018-...-v2-design.md`, "Operator
  exit procedure": take the workflow offline, archive the whole private
  controller directory with verified hashes, restore by putting the original
  directory back) is the restore path; the operator also moves PRD files
  back to the buckets the archived state names and resolves pending custody
  by hand first. An AP00019 controller given a state with AP00020 keys
  fails closed (`SchemaError` -> `recovery_required`, nothing written), so
  a premature downgrade cannot corrupt a store. Publication PRDs (AP00017,
  held OV 00010) must add a versioned migration before the first real store.

## Data flow

1. `prd.enter` captures PRD sha256, code lane and frontmatter facts;
   `policy.bind` (build only, at or above the floor) sets the cap.
2. Build ends with `phase.handoff (build, tasks_done)`.
3. The AP00013 helper runs the gate and writes its artifact;
   `verification.record` binds it to the PRD's gate command and HEAD.
4. The caller chooses input grants and calls `review.record_stage`; the
   controller computes the context, escalates solo on a diff signal and plans
   `review-s<seq>-<job>-a1` rows. The caller reads the context from
   `snapshot` and runs `stage_review` with it.
5. OVCAQ or the standalone user claims each review job, runs the isolated
   reviewer and records the exit and native session; the controller plans a
   retry attempt after a failed exit.
6. The caller assembles the evidence and calls `review.close`; the
   controller validates and commits one outcome with its effects.
7. `rework` -> rework tasks -> `phase.handoff (review, rework)`;
   `converged` -> `phase.handoff (review, converged)` -> `prd.complete`
   (both recheck code, PRD and verification); `cap_critical` -> `prd.stall
   site cap_critical` -> `mint-stubs` -> `custody.record` -> attended
   `custody.discharge`.
8. Waves: `wave.plan` -> members report -> `wave.authorize_assembly`
   (names the assembly PRD) -> OVCAQ assembles -> assembly PRD reviewed
   through steps 1-7 -> `wave.authorize_land`.

## Reuse inventory

- `plugins/autopilot/scripts/review_evidence.py`: `load_policy` (`:31`),
  `check_evidence` (`:47`, `{ok, defects}`), `context_invalid` (`:170`,
  boolean), `valid_exclusions` (`:83-97`).
- `plugins/autopilot/scripts/evidence_shapes.py`: `digest` (`:24`),
  `context_valid` (`:308`), `root_valid(policy, reference)` (`:364`).
- `plugins/autopilot/scripts/dirty_tree.py`: `STORE_PREFIX` (`:15`),
  `STORE_PREFIXES` (`:19`), `_dirty_path_is_in_store` (`:61`),
  `_iter_porcelain_z_records` (`:74`); its git-running functions are not
  called, because `dirty_tree._git` (`:47`) has no timeout.
- `plugins/autopilot/scripts/verification.py`: `KIND`, `_ARTIFACT_KEYS`
  (`:32-49`), `SUMMARY_RE` (`:33`), `reuse_verdict` (`:547`, returns a
  `(verdict, prior)` tuple).
- `plugins/autopilot/scripts/cap_check.py`: `classify_findings` (`:262`);
  `findings.reviewed_rows` (`:144`) for the round-trip check.
- `plugins/autopilot/contracts/review-fixtures-v1.json`: all 55 cases (9
  accepted, 46 rejected; codex confirmed the helper reproduces every
  outcome) through `check_staged_evidence` with their own context and policy
  (`v1-alt` included); the reproducible ones also end to end.
- Controller: `jobs.plan`/`claim`/`record_exit`; `policy.route`, `LANES`;
  `frontmatter.declarations` (`:57`); the `lifecycle._head_commit` git
  pattern; `protocol.authorize`/`apply_reducer`.
- Source (frozen `buvis/claude-autopilot`, pin `e960ef1`, read-only):
  `cli/lane.py`, `cli/lane_check.py`, `cli/triage.py`,
  `cli/render_report._normalize`, `cli/custody.py` revert semantics.
- Not reused: `scripts/roles.py` (its import pulls `guards`, `jobs`, `hosts`
  and reads `hosts.json`; `resolve_roster` is a few lines over policy data);
  `scripts/custody.py` (writes the legacy marker and journal files the push
  hook reads); `scripts/review_close.py` and `rework_groups.py` (callers use
  them to build the close payload).
- Nothing found for a default-branch registry, push retry or reservation
  scan in `plugins/autopilot/` (greps: `mint`, `minted_stubs`,
  `reservation`, `registry`, `ledger_key`).

## Alternatives considered

1. Smallest diff: accept a caller-built `expected_context` in `review.close`
   and gate `converged` on `check_evidence` alone. Rejected: the caller would
   choose lane, roster, PRD/tree identity and builder sessions, which the PRD
   forbids, and nothing binds results to exited jobs.
2. Re-implement the AP00012 checks in the controller. Rejected: about 450
   lines duplicated, two authorities that drift, fixtures testing only one.
3. Chosen: the controller computes the context, plans jobs and derives the
   outcome facts (session mode, regressions, severity rules), reuses the
   AP00012 and AP00013 helpers unchanged, and adds only what a helper cannot
   know (job exits and attempt ledger, bytes on disk, verification binding,
   custody, lane floor, PRD identity). Larger than option 1; the size buys
   the PRD's own guarantees.

Job credentials in this PRD instead of AP00016: rejected. AP00016 owns them
(`prds/backlog/00016-...-v1.md:39`), and they need AP00018's credential
intent and publication saga for a third actor role. This PRD makes the
binding point single (`check_staged_evidence`) and adds the one controller-
issued identity that exists today, the owner session bound at
`owner.acquire`.

Registry publication: `git commit-tree` plumbing would avoid a temporary
worktree but skips commit hooks, which intake 00094 requires; the detached
temporary worktree keeps hooks and never touches the caller's checkout.

Rollback by schema bump: a `SCHEMA_VERSION` bump would turn a downgrade into
`incompatible_contract`, but forces every fixture pinned at version 1 to
change and still needs a data restore path; with no live store, the
documented archive procedure is enough until publication adds a migration.

## Risks & edge cases

- Session proof is claimant-reported until AP00016 issues job credentials:
  the actor holding a claim records its exit. Mitigations here: attempt
  ledger, exited-job requirement, owner and builder sessions forbidden,
  artifact bytes hashed. `gemini_cli_available`, `execution_profile` and
  `allowed_inputs` are caller facts, recorded in the stage; the helper and
  the input-grant rule reject a blind job given diff or plan inputs.
- Semantic correctness of findings still needs independent reviewers (PRD
  Risks): a caller can omit one finding of several;
  `outcome_findings_mismatch` only catches an emptied result.
- Verification proves bytes, counts, exit consistency and command
  constancy, not that the command ran; running it (`autopilot verify`,
  CLI-074) is AP00021's. The first gate command of a PRD is the caller's
  choice.
- A claimed review job whose claimant dies blocks the stage: `record_exit`
  needs the claim's epoch, `owner.recover` refuses while jobs are claimed.
  Remedy: `prd.stall` and re-entry.
- The controller imports `scripts/`; a helper change changes acceptance. The
  fixtures run through the seam, and helper files are digest-pinned in the
  source map.
- Lane cap asymmetry is deliberate and from source: full reworks while
  `cycle < cap`; fast-track and solo get one fix then a delta pass.
- `batch.accepted_reviews` keeps 64 rows; an older acceptance can fall off
  before a long-running wave lands, which then needs a fresh assembly review.
- Next likely changes: AP00016 job credentials (tighten
  `check_staged_evidence` only) and standalone sync (consumes
  `default_tip`/`awaiting_sync`); AP00021 records (reuse
  `verification.same_code`, copy close-row deferrals into the ledger); OVCAQ
  00061 wave mechanics (no abort operation here: a wave closes only when no
  lane drained).

## Test strategy outline

- Phase 0 characterization (`test_controller_review.py`,
  `review_policy_equivalence`): source decision tables frozen as fixtures
  (lane classification at both pins, transition rows, cap branches, solo
  signals), asserted against the controller functions.
- `test_controller_review.py`: `full_roster`, `fast_track_complete_roster`,
  `solo_requires_review`, `clean_review_results`, `cap_two`,
  `no_review_bypass` (handoff converged without close, second close of one
  stage, `prd.complete` in review, `task.replace` in review, mid-review
  `policy.bind`, later failed verification revokes acceptance, PRD edited
  after close), the rework13 xfail passing, Eve via one predicate and Carl
  unavailable, lazy retry and failed-attempt close refused while a retry is
  pending, escalation without job id collision, regression table round trip.
- `test_controller_lane.py`: `solo_escalates` (each signal, including a
  named production edit and a removed security check), bind floor, legacy
  PRD without `prd_sha256` refused.
- `test_controller_custody.py`: open/record/discharge, ledger key binding,
  accept needs operator, revert on the custody branch, partial revert, range
  bound, discharge during pause, protected-action refusals, ledger full, and
  every intake 00094 case with temporary local repositories and a local bare
  remote (stale worktree numbering, intake reservations, unmerged ref, ahead
  and divergent default, competing advance, same-key and folded-key race,
  repeat call, hook rejection without retry, one injected rejection then
  retry from the same checkout and ledger, exact old-to-new remote range and
  sole parent, unreachable remote, unset `origin/HEAD`, local-only default
  busy then retry after exit, moved local checkout; caller branch, index and
  files unchanged).
- `test_controller_evidence.py`: `stale_code_rejected`,
  `stale_prd_same_policy_rejected`, `evidence_cannot_choose_context`,
  `blind_input_rejected`, artifact byte mismatch, `parse_counts` on
  `pytest -q`, banner output and the PASS line, inconsistent artifact,
  changed gate command, red suite closes as rework, docs-only
  not-applicable, budget overrun leaves state unchanged, all 55 AP00012
  cases through `check_staged_evidence`.
- `test_controller_waves.py`: `wave_land_requires_accepted_review`
  (unrelated acceptance refused, member head not in assembly refused),
  overlap and custody refusals, member replay.
- Phase 2 CLI scenarios through `main.py apply`: `forged_job_identity`
  (unplanned job ref, owner session as reviewer, mismatched session),
  `live_reviewer_rejected`, `missing_lens_rejected`.
- All roots temporary; git tests use `git init` repos; no test reads this
  batch's state. Gates: full `tests/autopilot` suite, `scripts/validate.py`,
  and `test_package.py`/`test_helper_provenance_real.py` against the resealed
  bytes.

## Review log

- Non-blocker (dispatch 1): rework jobs planned in the review phase got role `reviewer` from `policy.job_requirements`. Fixed in passing by dispatch 2's fix (task-derived specs are always `builder`).
- Non-blocker (dispatch 1): no recovery for a stuck review claim (claimant died). Recorded in Risks with the stall remedy. Not fixed.
- Non-blocker (dispatch 1): `batch.accepted_reviews` drops the oldest of 64 rows. Recorded in Risks. Not fixed.
- Non-blocker (dispatch 1): all git work runs under the exclusive state lock. Bounded by dispatch 2's budget fix.
- Question (dispatch 1): the lane extraction pins `e960ef1` while `policy.route` was ported at `f40004a`; the Phase 0 characterization task confirms the table at both pins.
dispatch 1 (claude): cardinal-sin 1, blocker 9, non-blocker 12, question 5
- Dispatch 2 note: codex's read-only sandbox cannot start under the host Seatbelt profile (`sandbox_apply: Operation not permitted`); the dispatch ran with `-y` and the working tree was verified unchanged by status and sha256 before and after.
- Rejected (dispatch 2, blocker 4 "reviewer exit depends on the submitting actor"): job-scoped credentials belong to AP00016 (`prds/backlog/00016-autopilot-controller-integration-v1.md:39`); this PRD keeps one binding point and adds the owner-session exclusion. Recorded in Alternatives and Risks.
- Non-blocker (dispatch 2): helper reporting details (`root_valid` arity, boolean `context_invalid`, defect names). Fixed in the text.
- Question (dispatch 2): custody discharge during a terminal pause. Answered: `custody.*` stays available during pause.
dispatch 2 (codex): cardinal-sin 3, blocker 14, non-blocker 1, question 1
- Dispatch 3 note: ran with `-y` under the same Seatbelt limit; working tree verified unchanged by status and sha256 before and after. Dispatch 3 confirmed dispatch-2 items 6 (`observed` on exclusions) and 12 (regression input) resolved and item 4 validly rejected. Every item below is OPEN: it was found by the last allowed dispatch, so no fix in this doc has been verified.
- OPEN cardinal sin (d3-1): rollback restores only the private controller directory; PRD bytes and buckets, the plugin ledger and published registry commits are not covered, and no restore is tested beyond the AP00018 archive round trip.
- OPEN cardinal sin (d3-2): the lock budget is not enforced end to end: `capture_output` buffers before the 16 MiB cap, stderr is uncapped, `scripts_verification.reuse_verdict` calls the timeout-free `dirty_tree._git`, and `cap_check` loops git calls and expands finding-supplied line ranges.
- OPEN blocker (d3-3): legacy AP00019-era work has no complete route back to review; stall moves the PRD to `hold/`, which selection excludes, and no requeue or interrupted-move reconciliation is defined.
- OPEN blocker (d3-4): caller facts still shape the roster and inputs: `gemini_cli_available: false` drops Carl, a bare `prd:` grant satisfies every lens, and reviewer outputs are not bound to the staged input digests.
- OPEN blocker (d3-5): the retry ledger counts attempts by profile fallback, but AP00012 counts retries per adapter and lets native Alice follow an unavailable workflow adapter although her profile has `fallback: null` (`review_evidence.py:243-296`, `review-policy-v1.json:608-616`); planned attempts need their adapter.
- OPEN blocker (d3-6): on the first `verification.record` of a PRD, `work.gate_argv` comes from the same artifact, so the reuse argv check is still circular there.
- OPEN blocker (d3-7): a non-zero exit without a parseable summary (for example a pytest usage error) is rejected instead of recorded as a failed run, so it cannot drive rework or escalation.
- OPEN blocker (d3-8): acceptance has stale paths: docs-only `not-applicable` can be chosen while a failed row is current, the docs-only diff omits `--no-renames`, `same_code` drops `dirty_tree`'s store-symlink check, and `files.complete_prd` plus its recovery path do not run the acceptance predicate.
- OPEN blocker (d3-9): `lane.diff_signal` still differs from pinned `lane_check.py:64-82` (patch also without renames) and `lane.py:224-233` (doc paths are still checked for security terms; only doc prose is excluded).
- OPEN blocker (d3-10): revert discharge accepts commit-message markers without provenance or tree effect; the source used them only to resume a journaled revert with `head_before`. Needs a recorded revert intent and a tree check, or attended `accept` only.
- OPEN blocker (d3-11): deferred findings live in close rows that are capped and cleared at PRD reset; with no acknowledged transfer to the registry ledger they can be lost before minting.
- OPEN blocker (d3-12): wave landing uses a close-time acceptance row with no revision field, written before handoff and completion; a later revocation is not consulted.
- OPEN blocker (d3-13): registry publication does not enforce the scanned tip at update time: a plain push accepts a fast-forward from a remote ref that moved backward, the checked-out local route has no atomic update, and the post-push `ls-remote` equality races. A conditional ref update (for example a lease on the expected tip) is a design decision for the user, because it uses `git push --force-with-lease` semantics.
- OPEN blocker (d3-14): the reseal recipe refreshes AP00014's `supersedes` but not its `package_revision`; `52f54ce` updated both.
- OPEN blocker (d3-15): a second stage can open after a closed `rework` stage in the same cycle and converge without the rework tasks; only one closed stage per cycle may exist.
- OPEN blocker (d3-16): fresh-session checks are per stage; a later stage can reuse an earlier stage's reviewer session. Admitted reviewer sessions must be retained per PRD.
- OPEN blocker (d3-17): an explicit `lane: fast-track` with zero extracted cards yields an empty card scope that AP00012 rejects; the shipped runbook falls back to full (`lane-fast-track.md:22-31`).
- OPEN blocker (d3-18): `retryable: true` with `rejected_evidence` violates the v1 response schema (`workflow-v1.json:1029-1050`, `true` only for `revision_conflict`), and `protocol.execute` drops refusal notes.
dispatch 3 (codex): cardinal-sin 2, blocker 16, non-blocker 0, question 0
