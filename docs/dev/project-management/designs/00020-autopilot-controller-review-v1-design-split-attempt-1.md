# Design: Autopilot controller review, lanes and evidence guards (AP00020)

Scope after the 2026-12-03 split: review acceptance, lanes, custody and
verification. The triage-stub registry (CLI-121..125) is PRD 00111 and the
semantic wave guards are PRD 00112. The earlier full-scope design and its
failed review are kept in `00020-autopilot-controller-review-v1-design-pre-split.md`;
this design answers every open item there that is still in scope (d3-1..d3-10,
d3-14..d3-18, and d3-11 for review deferrals).

## Architecture fit

Targets `plugins/autopilot/controller/autopilot_state/`, the controller kernel
AP00018 built and AP00019 extended. `contracts/controller/workflow-v1.json`
reserves `review.record_stage`, `review.close` (`workflow.reviews.v1`),
`custody.record`, `custody.discharge` (`workflow.custody.v1`) and
`verification.record` (`workflow.verification.v1`) under
`/x-controller/reserved_operations`, and lists those three capabilities in
`/x-controller/unavailable_capabilities`. This PRD implements the five
operations and makes the three capabilities available. `workflow.waves.v1`
(PRD 00112) and `workflow.records.v1` (AP00021) stay unavailable.

Layering (`designs/00011-autopilot-standalone-design.md` § Ownership): the
controller owns lanes, required reviews, escalation, custody and
verification acceptance; the AP00012 contracts and AP00013 helpers under
`plugins/autopilot/scripts/` own semantic classification; OVCAQ owns
processes and worktrees; hosts own push interception; AP00016 owns
controller-issued job credentials (`prds/backlog/00016-...-v1.md:39`). The
controller never launches a reviewer, never runs the verification command and
never writes git. It runs bounded read-only git queries and one bounded
read-only helper child process (the regression check).

Gaps this PRD closes, verified in code:

- `lifecycle.TRANSITIONS[("review", "converged")]` (`lifecycle.py:111`)
  accepts convergence with no evidence (strict xfail
  `tests/autopilot/test_controller_rework13_lifecycle.py:130`;
  `test_controller_schema_lifecycle.py:461-469` relies on the bypass).
- `("review", "rework")` (`lifecycle.py:110`) changes nothing;
  `work.rework_cap` (`lifecycle.py:365`) is never enforced.
- `policy.bind` (`protocol.py:345-350`) accepts any lane in any phase.
- `task.replace` (`protocol.py:326`) has no phase guard.
- Task-derived job specs take their role from the phase
  (`policy.job_requirements`), so rework builders in review are labelled
  `reviewer`.
- `jobs.claim` does not check dependencies.
- `schema._workflow` freezes `workflow.review` at `{"cap": 2}`.
- `lifecycle.complete` (`lifecycle.py:485-510`) checks only
  `phase == "done"` and `"review" in completed_phases`.

Proof boundary (decided; alternatives in `## Alternatives considered`).
What the controller proves itself: lane, roster, facts and context (computed,
not supplied); PRD bytes, code and tree identity; that every required job
was planned, claimed under an authenticated actor and exited; per-adapter
attempt rules; distinct sessions (no builder, owner or earlier-reviewer
session reused); artifact and log bytes on disk; verification summaries
recomputed from the log. What stays claimant-reported until AP00016: that a
reported native session and its output really came from the named
provider, and what content a reviewer's prompt held beyond the bound refs.
AP00016 owns that proof ("Bind manually started sessions to
controller-issued job credentials", `prds/backlog/00016-autopilot-controller-integration-v1.md:39`);
the pre-split design's dispatch 3 confirmed this split as valid. Every close
row records `"proof": "claimant-reported"`, and the exported contract says
so, so no consumer (AP00017 conformance included) may present an acceptance
as host-certified. In-process Python callers that import
`autopilot_state` directly are inside the trust boundary (they can write
`state.json` too); the protected surface is the `main.py` protocol.

Deployment fact: the controller package is not published or installed
(`plugins/autopilot/README.md:328`; the installed plugin cache holds no
`controller/`). Every existing store is a temporary test root.

## Module placement

New files under `plugins/autopilot/controller/autopilot_state/`:

- `bounded.py` - the one process runner with a deadline and output caps
  (`run`), `git`, `read_bounded`, `BudgetError`, `GitError`.
- `verification.py` - `verification.record`, tree observation, same-code
  rules, acceptance predicate shared by handoff and completion.
- `lane.py` - code lane classification and the solo diff check (ports of the
  pinned source), lane order, escalation.
- `review.py` - `review.record_stage`, `review.close`, `after_exit`, the
  context builder, the helper loader, the pure seam `check_staged_evidence`,
  the regression check.
- `custody.py` - `custody.record`, `custody.discharge`, `open_entry`,
  `pending`.

Edited files:

- `protocol.py` - five operations join `REDUCER_OPERATIONS`;
  `validate_reducer_payload` gains one branch each; `reduce_workflow`
  dispatches them and takes `actor_id`, `actor_role`, `revision`, `owner`,
  `deadline` keywords (`apply_reducer` passes them from `request`,
  `current` and `time.monotonic() + 120`); `apply_reducer` maps
  `review.HelperError` to `incompatible_contract` and `bounded.GitError` /
  `bounded.BudgetError` to `rejected_evidence`, and `apply_unlocked`
  (`protocol.py:490`, the saga path that runs `phase.handoff` and
  `prd.complete`) maps the same three exceptions the same way before its
  generic handlers, so a budget or git refusal on a saga path still returns
  a schema-valid JSON response; `ProtocolError` gains an
  optional `rule: str | None`; `execute` writes `refused: <rule>` as one
  line to `sys.stderr` when set (the JSON response stays schema-valid; no
  new response field, `retryable` stays `false`); `job.claim` refuses a job
  whose `depends_on` rows have no exit fact; `job.plan` refuses a caller
  spec whose `job_id` starts with `review-` or whose role is `reviewer`
  (the namespace is the controller's); the `job.record_exit` branch of
  `validate_reducer_payload` (`protocol.py:160`) accepts the exit-fact
  keys `{"outcome", "native_session_id"}` plus optional `"provider"` and
  `"adapter"` (each non-empty text), and `workflow-v1.json`
  `$defs/job_exit_payload` gets the same two optional properties, so a
  builder exit without them still validates and a review exit with them is
  well-formed; `job.record_exit` calls
  `review.after_exit` for review rows, inside the same reducer, so a refused
  exit commits nothing; task-derived specs get `role: "builder"` in every
  phase; `public_contract()` lists grow.
- `tasks.py` - phase guards (below).
- `schema.py` - `workflow.review` gains optional keys; optional
  `workflow.custody`, `workflow.verification`; optional work keys (below);
  optional `batch.review_deferrals`; one `_workflow_result` branch per new
  result shape.
- `lifecycle.py` - `_work_metadata(text, raw, repo_root)` captures PRD
  identity and lane; guarded `rework` and `converged` effects; new row
  `("done", "review_required")`; `reset_prd_fields` resets review state;
  `complete` runs the acceptance predicate; `enter` refuses a PRD with
  pending custody.
- `policy.py` - `bind` enforces the build phase and the code floor and sets
  `review.cap`.
- `files.py` - `stall` with site `cap_critical` requires custody proof
  (checked in `protocol.run_saga` before the saga starts); `_bookkeeping`
  for kind `defer` removes the matching `batch.review_deferrals` row
  (Deferral drain below).
- `plugins/autopilot/contracts/controller/workflow-v1.json`,
  `fixtures-v1.json`, `provenance.json` (the `workflow.reviews.v1`, custody
  and verification rows move from `deferred` to targets);
  `runtime_validation` text "workflow reserves are immutable" becomes "each
  workflow reserve is owned by its capability; owners add optional keys
  only".
- Delivery evidence, regenerated last (PRD Phase 2 task 2), following
  `e3cd8d4` (AP00019 close-out) and `52f54ce` (AP00085):
  `tools/autopilot/export-controller-contract.py` (literal `OPERATIONS` and
  `CAPABILITIES` gain the new names) regenerates
  `plugins/autopilot/contracts/controller-v1.json`; the README sha256 pin
  and operation prose; `plugins/autopilot/CHANGELOG.md`; the successor
  receipt `docs/dev/project-management/autopilot/reports/00018-v2-controller-delivery-receipts.json`
  (new `package_revision`, `paths`, task rows); the AP00014 host receipt
  `reports/00014-v2-host-delivery-receipts.json` gets BOTH its
  `package_revision` and its `supersedes` refreshed to the new successor
  bytes, exactly as `52f54ce` did (d3-14); then
  `tools/autopilot/update_helper_map.py` regenerates
  `tools/autopilot/source-map.json`. In the source map, CLI-121..125 get
  `delivery_prd: "00111"` and stay `planned`;
  `tests/autopilot/test_helper_provenance_real.py:251` allows `"00111"`.
  Archived receipts stay byte-identical.

Tests: new `tests/autopilot/test_controller_review.py`,
`test_controller_lane.py`, `test_controller_custody.py`,
`test_controller_evidence.py`; updated, not deleted:
`test_controller_protocol.py`, `test_controller_bootstrap.py`,
`test_controller_lifecycle.py` (`TransitionRow.effect` gains `repo_root`),
`test_controller_tasks.py`, `test_controller_jobs.py`,
`test_controller_rework13_lifecycle.py` (the xfail passes),
`test_controller_schema_lifecycle.py:461-469` (real review before
`converged`).

## Interfaces & contracts

### Shared rules

- All five operations are reducers: `protocol.authorize`, the reducer over a
  deepcopy of `workflow`, one `_transaction_locked` commit of state plus
  receipt. A refusal leaves state byte-identical.
- Payload shape errors are `invalid_request`. Workflow refusals are
  `rejected_evidence` with `ProtocolError.rule` set to the rule name used in
  this doc (for example `"prd_changed"`). A missing or invalid packaged
  policy or helper is `incompatible_contract`.
- While `workflow.pause` is set or recovery is active, `review.*` and
  `verification.record` are refused; `custody.*` stays available.
- Collection bounds (refuse, never drop, unless a row says otherwise):
  `review.closes` 16 per PRD, `review.reviewer_sessions` 256 per PRD,
  `workflow.verification` 16 (oldest dropped; only the newest row is ever
  consulted), `workflow.custody` 64, `batch.review_deferrals` 1024,
  `review.close` evidence at most 256 artifacts and 512 findings.

### bounded.py (d3-2)

```python
class GitError(RuntimeError): ...
class BudgetError(RuntimeError): ...
STDOUT_LIMIT = 16 * 1024 * 1024
STDERR_LIMIT = 64 * 1024
STDIN_LIMIT = 1024 * 1024
CHILD_MEMORY_LIMIT = 1024 * 1024 * 1024
def run(argv: list[str], cwd: str, *, deadline: float, stdin: bytes = b"",
        stdout_limit: int = STDOUT_LIMIT,
        memory_limit: int | None = None) -> tuple[int, bytes, bytes]:
    """Refuses stdin above STDIN_LIMIT. Popen(argv, cwd=cwd, stdin=PIPE,
    stdout=PIPE, stderr=PIPE, start_new_session=True, env={**os.environ,
    "GIT_OPTIONAL_LOCKS": "0", "GIT_EXTERNAL_DIFF": ""}; no global
    pathspec mode: fixed store exclusions use `:(exclude,top)` magic and
    every repository file name passed as a pathspec is written
    `:(literal)<path>`, as dirty_tree.py:272 does), preexec_fn sets RLIMIT_AS and RLIMIT_DATA to
    `memory_limit` when given). One selectors loop writes stdin
    (non-blocking, then closes it) and drains stdout and stderr in chunks,
    all under the deadline. Kills the process group (os.killpg SIGKILL) and
    raises BudgetError when time.monotonic() passes `deadline` or stdout
    exceeds `stdout_limit`; stderr beyond STDERR_LIMIT is read and
    discarded. Returns (returncode, stdout, stderr[:STDERR_LIMIT]) after the
    child exits. No buffering beyond the caps."""
def git(repo_root: str, *args: str, deadline: float, ok: tuple[int, ...] = (0,)) -> bytes:
    """run(["git", *args]); a return code outside `ok` raises GitError
    carrying stderr. Every `git diff` this PRD runs passes `--no-ext-diff
    --no-textconv`, so repository config cannot change the text read or run
    a command."""
def store_roots(repo_root: str, *, deadline: float) -> tuple[str, ...]:
    """`git rev-parse --show-prefix` + each of dirty_tree.STORE_PREFIXES, as
    dirty_tree._store_roots does; `store_root` is the STORE_PREFIX entry.
    Every store comparison in this PRD (status, diffs, docs-only, symlink and
    flag checks) uses these toplevel-relative roots."""
def read_bounded(repo_root: str, rel: str, limit: int, *, deadline: float,
                 budget: "ReadBudget") -> bytes:
    """Relative path without `..`. Opens each component relative to the
    previous directory descriptor with O_NOFOLLOW (directories with
    O_DIRECTORY), the last with O_RDONLY | O_NOFOLLOW | O_NONBLOCK, so a
    symlink, a swapped component or a FIFO cannot be followed or block; then
    fstat on the opened descriptor must show a regular file. Reads in 1 MiB
    chunks, checking the deadline between chunks (local regular-file reads
    do not block indefinitely), at most limit + 1 bytes, refusing above
    `limit`, and charges every byte to `budget`."""
class ReadBudget:
    """One per operation: 256 MiB of file reads in total; exceeding it
    raises BudgetError."""
```

Every git call and helper child of every operation in this PRD goes through
`bounded.run`; one operation gets one 120-second deadline: reducers get it
from `apply_reducer`, and the saga-side callers of
`verification.accepted` (`lifecycle.handoff` for the `converged` and
`review_required` rows, `lifecycle.complete`) compute
`time.monotonic() + 120` themselves and pass it through
`TransitionRow.effect(workflow, repo_root, deadline)`.
The controller calls no helper function that itself runs git or a process:
`dirty_tree._git`, `verification.reuse_verdict` and `cap_check` are never
called in-process. `lifecycle._head_commit` stays as is for `prd.enter`.

### Helper loader

`review.helpers() -> types.SimpleNamespace` imports once, lazily, the
helper modules the way the helpers import each other: it inserts
`Path(__file__).resolve().parents[2] / "scripts"` at `sys.path[0]` (the
helpers use top-level imports, for example `review_evidence.py:14`
`import evidence_shapes`) and calls `importlib.import_module` for
`review_evidence`, `evidence_shapes`, `findings`, `dirty_tree` and
`verification` (bound as `scripts_verification`; transitively
`log_sink_refusal`). The controller's own modules are imported as
`autopilot_state.<name>`, so a top-level `verification` cannot collide with
`autopilot_state.verification`. Before importing, the loader refuses
(`HelperError`) when `sys.modules` already holds any of those top-level
names from another file. It never imports `roles`, `guards`, `jobs`,
`hosts`, `custody`, `cap_check`. Any import failure raises
`review.HelperError`.
Only pure functions and constants are used: `review_evidence.check_evidence`,
`context_invalid`, `profile_mismatch`; `evidence_shapes.digest`,
`context_valid`, `root_valid`; `dirty_tree.STORE_PREFIX`, `STORE_PREFIXES`,
`_iter_porcelain_z_records`, `_dirty_path_is_in_store`;
`scripts_verification._ARTIFACT_KEYS`, `_reusable_shape`, `KIND`;
`findings.reviewed_rows`. `review.load_policy()` =
`review_evidence.load_policy()` then `evidence_shapes.root_valid(policy,
policy)`; failure raises `HelperError`.

### verification.py

```python
def observe_tree(repo_root: str, *, deadline: float) -> dict:
    """{"head": hex40, "tree": hex40, "clean": bool}, a port of
    dirty_tree._dirty_outside_store_paths (dirty_tree.py:188-210) over
    bounded git. clean = all three hold:
    (1) every record of `git status --porcelain=1 -z --untracked-files=all`
        (_iter_porcelain_z_records, rename sources included) is in
        store_roots (_dirty_path_is_in_store);
    (2) hidden-flag dirt, port of _hidden_flag_edits (:213-235): no entry of
        `git ls-files -v -s -z` (run at the toplevel) outside store_roots has
        tag "S" or a lowercase tag (skip-worktree, assume-unchanged);
    (3) symlink dirt, port of _store_symlink_hits (:155-185): no tracked
        mode-120000 entry of `git ls-files -s -z --full-name` OUTSIDE
        store_roots whose target (`git cat-file -p <blob>`, at most 4096
        bytes, resolved against the link's directory) names a dirty store
        path from (1) or a directory above one; at most 1024 such symlinks
        are read, more is not clean."""
def store_only_between(repo_root: str, old: str, new: str, *, deadline: float) -> bool:
    """old == new, or `git merge-base --is-ancestor old new` exits 0 and
    every path of `git diff --no-ext-diff --no-textconv --name-only
    --no-renames -z old new` is under the STORE_PREFIX store root, and no
    tracked symlink outside the store roots at `new` (`git ls-tree -r -z
    new`, mode 120000, same 1024 and 4096 bounds) targets one of those
    changed store paths or a directory above one (a store-only commit can
    otherwise change a product file through a link)."""
def same_code(repo_root: str, head: str, *, deadline: float) -> bool:
    """observe_tree(...).clean and store_only_between(head, HEAD)."""
def current_row(workflow: dict) -> dict | None: ...
def accepted(workflow: dict, repo_root: str, *, deadline: float) -> str | None:
    """None when the active PRD's review acceptance still holds, else the
    rule name. Holds iff: the last review.closes row has outcome
    "converged" for the current round (generation, lane, cycle); PRD identity (prd_changed);
    no pending custody for work.prd (custody_pending); same_code(close
    head_sha) (code_changed); and verification_holds(close) (verification
    _changed): when the close recorded verification_revision R, the newest
    verification row has revision R, or is passed with code_identity ==
    close head_sha; when the close was docs-only not-applicable, no
    verification row exists."""
```

`verification.record` -> `workflow.verification.v1`.

- Payload: `{"artifact": {"path": str, "sha256": hex64}}`, the
  `verification-artifact-v1` JSON `scripts/verification.run_verification`
  wrote.
- Checks: active PRD in phase `build` or `review`; artifact and `log.path`
  read through `read_bounded` (16 MiB, 64 MiB) hash to the declared and the
  artifact's `log.sha256` digests (`artifact_bytes_mismatch`); keys equal
  `_ARTIFACT_KEYS`, `kind == KIND`, `schema_version == 1`, helper field
  types (`invalid_artifact`); `head_moved` false and `dirty_paths == []`
  (`incomplete_run`). A run with `timed_out` or `output_limit_exceeded` is
  accepted only at the current code (`artifact.head_sha == HEAD`, never
  reused) and always records as `"failed"` (a hanging or flooding suite is a
  red suite, as in the source).
- Command binding (d3-6): when `work.gate_argv` is unset, the artifact must
  be at the current code (`artifact.head_sha == HEAD`, `reused: false`) and
  `work.gate_argv = artifact.argv`; no reuse is possible on a first record.
  When set, `artifact.argv == work.gate_argv` (`gate_changed`).
- Code binding: `observe_tree` clean, and either `artifact.head_sha == HEAD`
  (`reused: false`), or (only with `work.gate_argv` already set)
  `scripts_verification._reusable_shape(artifact, work.gate_argv)` and
  `store_only_between(artifact.head_sha, HEAD)` (`reused: true`). Else
  `not_current_code`.
- Log binding (dispatch 2): the controller recomputes the summary from the
  verified log, `scripts_verification._parse_summary(<last 2,000,000 bytes
  of the log>)` (pure, `verification.py:245`), and requires it to equal
  `artifact.summary` (both None, or equal dicts) (`summary_not_in_log`).
  A green row therefore needs a log whose own last PASS/FAIL/SKIP/EXIT line
  reports `EXIT 0` and no failures.
- Outcome (d3-7), first match wins:
  1. `timed_out` -> `"failed"`, `exit_code = 124`; `output_limit_exceeded`
     -> `"failed"`, `exit_code = 125` (the helper writes `exit_code: null`
     for a killed run, `scripts/verification.py:205`, while the AP00012
     `ran` shape needs an integer that is non-zero exactly when failed;
     the row keeps the helper value as `raw_exit_code`).
  2. `exit_code != 0` -> `"failed"`, with or without a summary.
  3. `exit_code == 0` with `artifact.summary` a dict, `failed == 0` and
     `summary.exit_code == 0` -> `"passed"`.
  4. Any other `exit_code == 0` (no summary, or a summary with failures or
     another exit) is refused (`unproven_green`): the run contradicts
     itself, and the AP00012 rule `exit_code == 0 iff passed`
     (`review_evidence.py:458`) leaves no valid row for it.
- Effect: append `{"code_identity": HEAD, "ran_at": artifact.head_sha,
  "reused", "argv", "exit_code", "raw_exit_code", "summary",
  "output_path": log.path, "output_sha256": log.sha256, "outcome",
  "revision"}`. Lane `"solo"` with outcome `"failed"` in phase `review`
  also runs `lane.escalate(workflow, "suite_red")`; in phase `build` a red
  row only records (the source fixes red in the build session first,
  `lane-solo.md` step 3), and the review stage then needs a later row.
- Result: `{"code_identity": hex40, "outcome": "passed"|"failed",
  "reused": bool, "escalated": bool}`.

### lane.py (d3-9, d3-17)

Ported from the frozen source `buvis/claude-autopilot` pin `e960ef1`
(read-only): `cli/lane.py` (`named_paths`, `is_hook_path`,
`is_production_path`, `securityish`, `security_triggered`, `plan_cards`,
`classify`) and `cli/lane_check.py` (`diff_signal`), with the path
predicates `work_routing.is_test_path` and `classify_tier.is_packaging_path`
copied from their pinned sources into `lane.py` with a provenance comment
(the plugin ships no copy). Phase 0 confirms `policy.route` (ported at
`f40004a`) equals the `e960ef1` table; a difference is reported, not merged.

```python
LANE_ORDER = {"solo": 0, "fast-track": 1, "full": 2}
SOLO_SIGNALS = ("unnamed_path", "security_diff", "check_failed",
                "critical_finding", "high_unresolved", "suite_red",
                "review_failed")
def classify(text: str) -> dict:
    """Source classify(text, frontmatter.declarations(text)) ->
    {"lane", "reason", "named_paths", "cards"}; cards = [f"{prd_stem}#card-{i}"
    for i in 1..len(plan_cards(text))]. Deviations, both toward the
    larger review: (d3-17, matching the shipped runbook
    lane-fast-track.md:22-31) lane "fast-track" with zero cards becomes
    {"lane": "full", "reason": "uncardable"}; (dispatch 2) lane
    "fast-track" with two cards becomes {"lane": "full", "reason":
    "multi_card"}, because the source reviews each card with its own lens
    results (lane-fast-track.md:57-70) and this PRD binds one stage to one
    scope. Fast-track therefore always has exactly one card."""
def floor(work: dict) -> str:
    """"full" when work.lane_escalated is set, else work.code_lane.lane."""
def diff_signal(repo_root: str, start: str, *, deadline: float) -> str | None:
    """Exactly source lane_check.diff_signal over start..HEAD: `git diff
    --no-renames --name-only start..HEAD -- <exclude pathspecs>` and `git
    diff --no-renames start..HEAD -- <exclude pathspecs>`, where the
    excludes are `:(exclude,top)<show-prefix><root>` for each of
    dirty_tree.STORE_PREFIXES (the source's store_tree.STORE_PREFIXES).
    Any changed hook or production path -> "unnamed_path"; else
    security_triggered(diff, changed) -> "security_diff" (a security-ish
    changed path, doc paths included, fires; only added or removed lines of
    doc files are skipped); GitError or BudgetError -> "check_failed"; else
    None."""
def escalate(workflow: dict, signal: str) -> dict:
    """Only from lane "solo", only a SOLO_SIGNALS value: work.lane = "full",
    work.lane_reason = f"escalated:{signal}", work.lane_escalated =
    {"from": "solo", "signal": signal}, review.cycle = 1, review.stage =
    None, review.rework_task_ids = [], review.cap = work.rework_cap or 2."""
```

Work keys captured by `prd.enter` (`_work_metadata` reads the bytes it
already parses, `lifecycle.py:446`): `prd_sha256`, `code_lane` (from
`lane.classify`), `consensus_engine` (frontmatter `consensus_engine` in
`legacy|workflow|shadow`, else `"legacy"`), `doubt_reviewer` (`fable|codex`,
else `"codex"`), `codex_implemented: False`, `stage_seq: 0`. PRD identity
(sha256 of the wip PRD read through `read_bounded`, 1 MiB, equals
`work.prd_sha256`) is rechecked by `review.record_stage`, `review.close`,
`verification.accepted`.

Legacy work (d3-3). A `work` without `prd_sha256` (entered by an AP00019
controller) is adopted on its first `policy.bind`, `verification.record` or
`review.record_stage`: the controller computes the same keys from the
current wip bytes and sets `work.adopted = True`. Adoption also binds a
valid lane in any phase: when `work.lane` is None or below
`floor(work)`, it sets `work.lane = floor(work)` (raise only, never lower;
`fast-track` only under the one-card rule, else `full`), `work.lane_reason
= "adopted"` and `review.cap` by the `policy.bind` rule. This is no weaker
than entry capture (both read bytes the caller controls) and needs no hold/
round trip. A legacy PRD already in phase `done` fails
`verification.accepted` (no close); `phase.handoff (done,
review_required)` moves it back to `review` and starts a new review
generation (below), so it is reviewed, not stranded.

`policy.bind` (edited): refused unless `work.phase == "build"`
(`bind_phase`); refused when `LANE_ORDER[lane] < LANE_ORDER[floor(work)]`
(`lane_below_floor`); `"fast-track"` is refused unless
`len(work.code_lane.cards) == 1` (`uncardable`), so a solo classification
cannot be promoted into an empty or multi-card fast-track scope. Sets `review.cap`: full -> `work.rework_cap` or 2;
fast-track and solo -> the lane's `rework_policy.cycle_cap_default`.

### tasks.py guards

- `task.replace`: refused unless `work.phase == "build"`.
- `task.start`/`finish`/`attempt` in phase `review`: only ids in
  `review.rework_task_ids`.
- `task.attempt` with `implementor.casefold() == "codex"` sets
  `work.codex_implemented = True`.

### review.py

State `workflow["review"]`: required `cap`; optional (default):
`generation` (0), `cycle` (1), `stage` (None), `closes` ([]),
`rework_task_ids` ([]), `reviewer_sessions` ([]). A review round is keyed
by `(generation, work.lane, cycle)`; every close row and stage records all
three. `generation` rises only on `phase.handoff (done, review_required)`
(a revoked acceptance), which keeps `closes` and `reviewer_sessions` (old
reviewer sessions stay forbidden) and resets `cycle = 1`.

```python
class HelperError(RuntimeError): ...
def review_job_id(seq: int, job_ref: str, attempt: int) -> str:
    return f"review-s{seq}-{job_ref}-a{attempt}"
def codex_present(workflow: dict) -> bool:
    """work.codex_implemented, or a completed task with no attempts."""
def resolve_roster(policy, lane, review_pass, facts) -> tuple[list[dict], list[dict]]:
    """As AP00012 valid_exclusions (review_evidence.py:83-97) expects:
    required jobs {"job_id", "role_id", "required": True, "activation":
    None}; conditional rows in policy order, a job joins once with
    "required": False and "activation": {"predicate_id", "observed":
    {"capability", "value"}}; excluded_jobs rows {"job_id",
    "predicate_id", "observed"}; delta pass uses delta_reviewer_jobs."""
def allowed_attempts(policy, context, job_ref, history) -> list[tuple[str, str]]:
    """(provider, adapter) pairs of the profile binding and its fallback for
    which review_evidence.profile_mismatch(policy, context, candidate,
    history) is False and the adapter has fewer than reviewer_retry_limit + 1
    rows in history (AP00012 counts retries per adapter,
    review_evidence.py:288-292)."""
def check_staged_evidence(policy, context, evidence, stage_rows,
                          artifact_bytes, forbidden_sessions) -> list[str]:
    """Pure seam: sorted(set(review_evidence.check_evidence(policy, context,
    evidence)["defects"]) | binding_defects(...))."""
def binding_defects(context, evidence, stage_rows, artifact_bytes,
                    forbidden_sessions) -> set[str]:
    """The controller binding defects listed under review.close. Tested on
    its own: the 55 AP00012 fixture cases carry no stage rows or bytes, so
    they run through check_evidence with their own policy and context and
    must reproduce each case's expected outcome; separate cases build stage
    rows, exit facts and bytes for every binding defect."""
def regression(repo_root, findings, previous_head, head, *, deadline) -> bool: ...
def record_stage(workflow, payload, repo_root, *, deadline) -> tuple[dict, dict]: ...
def after_exit(workflow, job_id, policy) -> dict: ...
def close(workflow, payload, repo_root, *, owner, revision, deadline) -> tuple[dict, dict]: ...
```

Facts (d3-4): `{"gemini_cli": shutil.which("gemini") is not None,
"doubt_reviewer": work.doubt_reviewer, "implementor_codex_present":
codex_present(workflow)}`, all observed by the controller in its own
process; no payload field feeds them. Each excluded row records the
observed value.

`review.record_stage` -> `workflow.reviews.v1`.

- Payload: `{"execution_profile": str, "allowed_inputs": <allowed_inputs
  object of review-evidence-v1 $defs.expected_context>,
  "builder_session_refs": [str]}`.
- Preconditions: phase `review`; `work.lane` bound and
  `LANE_ORDER[work.lane] >= LANE_ORDER[floor(work)]` (`lane_unbound`);
  PRD identity (`prd_changed`);
  `work.start_commit` set; `observe_tree` clean (`dirty_tree`); no pending
  custody for `work.prd`; `len(review.closes) < 16`; no closed stage for the
  current round `(generation, work.lane, cycle)` (d3-15, `cycle_closed`: a round has at
  most one closed stage; after a `rework` close the next stage needs
  `phase.handoff (review, rework)`, which raises the cycle); when
  `review.cycle > 1`, the last close has outcome `rework` for `cycle - 1`
  and every `rework_task_ids` task is completed; no terminal close
  (`cap_pause`, `cap_regression`, `cap_critical`, `park_required`,
  `reviewer_unavailable`); an open
  stage for this cycle is replaced only while none of its rows is claimed,
  and its unclaimed rows are removed from `workflow.jobs` in the same
  commit; capacity is reserved for every legal retry: the stage is refused
  (`jobs_full`) unless `len(workflow.jobs) + sum over roster jobs J of
  max_attempts(J) <= 256` (the `workflow-v1.json` maxItems), where
  `max_attempts(J) = (reviewer_retry_limit + 1) * |primary adapters ∪
  fallback adapters of J's binding|`; so `after_exit` never needs a row past
  256. `job.plan` (caller and task-derived) applies the same 256 bound, and
  `task.replace` refuses task ids starting with `review-` (task-derived job
  ids reuse task ids, `protocol.py:402`).
- Solo diff check first: lane `solo` and `lane.diff_signal(repo_root,
  work.start_commit)` non-None -> `lane.escalate`, and the stage is built for
  `full` in the same commit.
- `work.stage_seq += 1`; `seq = work.stage_seq`.
- Context (the ten keys `evidence_shapes.context_valid` accepts, all
  computed here): `lane`; `review_pass` = `"delta"` iff `cycle > 1` and the
  lane has `delta_reviewer_jobs`, else `"initial"`; `execution_profile`
  (must be a policy profile); `consensus_engine = work.consensus_engine`;
  `policy_digest`; `source_bindings` = `{"prd_sha256", "base_sha":
  work.start_commit, "head_sha": HEAD, "tree_sha": TREE, "scope": {"kind":
  "prd", "refs": [work.prd[:5]]}` for full and solo, `{"kind": "card",
  "refs": work.code_lane.cards}` for fast-track,
  `"allowed_input_manifest_sha256": allowed_inputs.manifest_sha256,
  "prior_evidence_sha256": <last close evidence_sha256 for delta, else
  None>}`; `resolved_roster`, `excluded_jobs`; `allowed_inputs`;
  `session_identities = {"builder_session_refs": sorted(payload refs ∪
  exit native_session_id of every builder job row - {None}),
  "independent_contexts_required": lane.independent_contexts}`.
- Input grants (d3-4), `inputs_insufficient`: for every roster job J,
  `per_job[J]` contains `prd:docs/dev/project-management/prds/wip/<work.prd>`;
  when `"diff"` is not in J's `input_exclusions`, also
  `diff:<work.start_commit>..<HEAD>`; for fast-track, `card:<ref>` for every
  card ref. Extra grants are allowed; the helper rejects excluded kinds.
- `context_valid` and `not context_invalid` must hold
  (`context_invalid`).
- Jobs: per roster job J one row `review_job_id(seq, J, 1)` via
  `jobs.plan`, spec `{"job_id", "role": "reviewer", "depends_on": [],
  "input_digests": [evidence_shapes.digest(sorted(per_job[J]))],
  "isolation": "fresh-session", "tier": "policy", "effort": "high",
  "source_digest": context_sha256, "resource_digest": policy_digest,
  "permitted_operations": ["job.record_exit"]}`.
- Effect: `review.stage = {"seq", "cycle", "lane", "review_pass",
  "context", "context_sha256", "jobs": {J: [<row ids>]}, "closed": False}`.
- Result: `{"cycle", "seq", "lane", "review_pass", "context_sha256",
  "required_jobs": [str], "escalated": bool}`.

`review.after_exit(workflow, job_id, policy)` (d3-5), for a row of the open
stage, only when `job.record_exit` changed the row:

- The exit fact must be `{"outcome": clean|findings|failed|unavailable,
  "provider": str, "adapter": str, "native_session_id": str|None}`, and
  `(provider, adapter)` must be in `allowed_attempts(...)` computed over the
  earlier rows of J (`adapter_not_allowed`); else the exit is refused.
- On `failed`/`unavailable`, when `allowed_attempts` over the history
  including this row is non-empty, plan the next attempt row
  (`depends_on` = this row). The next attempt may use any listed pair, so
  native Alice after an unavailable `review-fanout-workflow` is planned
  exactly when AP00012 allows it. An identical replay plans nothing.

`review.close` -> `workflow.reviews.v1`.

- Payload: `{"evidence": <review-evidence-v1 record>, "rework_group_ids":
  [str], "rework_tasks": [{"group_id", "id", "subject"}],
  "deferred_finding_ids": [str], "dismissed": [{"finding_id", "reason"}]}`.
- Exhaustion close (checked first, non-accepting, needs no valid evidence):
  when some roster job J of the open stage has every row exited with
  outcome `failed` or `unavailable` and `allowed_attempts` over those rows
  is empty, `review.close` commits without evaluating `evidence` (it may be
  any review-evidence-v1 record; it is not stored as acceptance): lane solo
  -> outcome `escalated` (`review_failed`); full and fast-track -> terminal
  outcome `reviewer_unavailable` (policy rule `reviewer_failed_after_retry
  -> mark_unavailable`), which accepts nothing and exits only through
  `prd.stall` (site `reviewer_unavailable`) or `prd.park`. The decision uses
  controller rows only, so a missing `reviewer-output` artifact cannot block
  it, and no lens is waived.
- Checks, in order:
  1. An open stage for the current round `(generation, lane, cycle)`; PRD identity;
     `observe_tree` clean with `HEAD == stage head`.
  2. `check_staged_evidence(...) == []`, with binding defects:
     `attempt_history_mismatch` (results of J are exactly one per row of
     `stage.jobs[J]`, attempts `1..n`); `reviewer_not_finished` (a row
     without an exit fact, so a planned retry blocks the close);
     `exit_outcome_mismatch`, `exit_adapter_mismatch` (result outcome,
     provider or adapter differ from the row's exit fact);
     `session_not_bound` (`native_session_ref != exit native_session_id`);
     `session_forbidden` (d3-16: a session in builder sessions,
     `owner.native_session_id`, or `review.reviewer_sessions` of earlier
     stages of this PRD); `inputs_not_received` (d3-4: a result's
     `received_input_refs` set differs from `per_job[J]`);
     `artifact_bytes_mismatch` (artifact files read through
     `read_bounded` under the operation's `ReadBudget`).
  3. Verification `G` = `evidence.verification` (d3-8): either `ran` and
     matching `row = current_row(workflow)`, which must have `code_identity
     == stage head`: `G.argv == row.argv`, `G.exit_code ==
     row.exit_code`, `G.code_identity == row.code_identity`, `G.outcome ==
     row.outcome`, and the evidence artifact named by
     `G.output_artifact_id` has kind `verification-log` and `sha256 ==
     row.output_sha256` (`verification_not_bound`); or `not-applicable`
     with reason in the lane's `verification_not_applicable_reasons`,
     allowed only when `workflow.verification` holds no row for this PRD
     and every path of `git diff --no-ext-diff --no-textconv --name-only
     --no-renames -z work.start_commit HEAD` is under a store root or ends
     in `.md`, `.txt` or `.rst`.
  4. Dispositions: rework groups, deferred ids and dismissed ids partition
     `evidence.findings`; dismissed and deferred hold only medium/low;
     `rework_tasks` has one row per rework group, plus one with `group_id:
     "verification"` when `G` failed; ids unique, new, and not starting with
     `review-`. Capacity: when the outcome would be `rework` and
     `len(workflow.tasks) + len(rework_tasks) > 256` (the tasks maxItems),
     the outcome becomes the terminal `rework_overflow` instead (no tasks
     are added; exit through `prd.stall`), so valid evidence never leaves
     the stage unclosable.
- Derived: `session_mode = "loop"` iff `owner.mode == "supervised"`, else
  `"interactive"`. `R` = rework findings plus a synthetic `high`
  `verification` item when `G` failed.
- Regression (d3-2), full lane at the cap, loop mode, non-critical `R`:
  `regression(...)` renders a `## Consolidated Findings` table of the severe
  findings in `R` (layout `findings.reviewed_rows` parses; a round-trip test
  proves it) and runs the fixed child program `review._REGRESSION_CHILD`
  (`[sys.executable, "-I", "-c", _REGRESSION_CHILD]`, stdin JSON
  `{"scripts": <scripts dir>, "repo_root", "review_text",
  "previous_head", "head"}`, stdout JSON of
  `cap_check.classify_findings`) through `bounded.run` under the
  operation deadline, a 1 MiB stdout cap and `memory_limit =
  CHILD_MEMORY_LIMIT`. The controller renders each File cell itself, so no
  caller text reaches cap_check's line-range parser (`cap_check.py:72-94`):
  the cell is the finding's `file` value only when it is at most 512
  characters of `[A-Za-z0-9._/-]` with no `..` segment, followed, when the
  value ends in `:N` or `:N-M` with `M - N < 200`, by that range; any other
  `file` (null, longer, other characters, wider range) makes that finding a
  regression without running the child. The rendered table is at most
  64 KiB. A row with `regression` True or
  None, a non-zero exit, unparseable output, a failed `G`, or a
  BudgetError counts as regression (fail toward stall, as the source does).
  More than 64 severe rows counts as regression without running the child.
- Outcome (`c = review.cycle`, `K = review.cap`, severe = critical or high,
  first match wins, lane = `stage.lane`):

  | lane | condition | outcome |
  |---|---|---|
  | solo | initial, a critical finding | `escalated` (`critical_finding`) |
  | solo | initial, a severe finding outside `work.code_lane.named_paths` | `escalated` (`high_unresolved`) |
  | solo | delta, severe in `R` | `escalated` (`high_unresolved`) |
  | any | `R` empty | `converged` |
  | full | `c < K` | `rework` |
  | full | critical in `R` | `cap_critical` |
  | full | interactive | `cap_pause` |
  | full | loop, regression | `cap_regression` |
  | full | loop, no regression | `converged` (`R` deferred) |
  | fast-track | initial | `rework` |
  | fast-track | delta, severe in `R` | `park_required` |
  | fast-track | delta | `converged` (`R` deferred) |
  | solo | initial | `rework` |
  | solo | delta | `converged` (`R` deferred) |

  `converged` also requires no pending custody for `work.prd`.
- Effects, one commit: `stage.closed = True`; append to `review.closes`
  `{"seq", "generation", "cycle", "lane", "outcome", "proof":
  "claimant-reported", "evidence_sha256", "context_sha256",
  "prd_sha256", "head_sha", "tree_sha", "verification_revision": <row
  revision, or None for not-applicable>, "results": [{"job_ref",
  "attempt", "outcome", "native_session_ref"}], "custody_op_id"}`; append
  every result session to `review.reviewer_sessions`; append every deferred
  finding, meaning the `deferred_finding_ids` findings plus, on a
  `converged (R deferred)` row, every finding of `R` (the high findings the
  cap defers, as the source's cap-overflow records do), with the evidence
  text cut to 2000 characters, as `{"deferral_id": f"{prd_stem}-s{seq}-
  {finding_id}", "prd", "close_seq", "finding"}` to
  `batch.review_deferrals` (d3-11: batch-level, never reset by a PRD
  transition; a close that would pass 1024 rows is refused with
  `deferrals_full`). Then `rework` ->
  pending task rows `{"id", "subject", "status": "pending", "depends_on":
  [], "attempts": []}` and `review.rework_task_ids`; `cap_critical` ->
  `custody.open_entry`; `escalated` -> `lane.escalate`; the other terminal
  outcomes record the close only. After a terminal outcome the only exits
  are `prd.stall` (sites `cap_pause`, `cap_regression`, `cap_critical`,
  `fast_track_blocked`, `reviewer_unavailable`, `rework_overflow`) or
  `prd.park`.
- Result: `{"cycle", "outcome", "task_ids": [str], "custody_op_id":
  str|None}`.

### Deferral drain (existing `prd.defer` saga)

A row leaves `batch.review_deferrals` only by being written to the
controller's file-based deferred ledger through the existing `prd.defer`
saga (`files.defer_record`, `files.py:664`; steps intent, recorded,
committed). The caller sends `prd.defer` with `{"prd": row.prd, "record":
{"type": "review_deferral", "deferral_id": row.deferral_id, "close_seq":
row.close_seq, "finding": row.finding}}`. Changes to `files.py`, in saga
order:

1. Replay first: `_run_saga_body` already runs `_replay_committed`
   (`files.py:587`) before `_check_fresh`, so an exact committed drain is
   recognized as a replay before any row check.
2. Admission: `_check_fresh` for kind `defer` with `record.type ==
   "review_deferral"` does not require `work.prd == request.prd` (the PRD
   may be stalled, parked or inactive); it requires a batch row whose
   `deferral_id` equals the record's and whose `{prd, close_seq, finding}`
   equal the request (`deferral_unknown`). Other defer records keep the
   active-PRD rule.
3. Size preflight: before `_stamp`, the ledger's current size plus the
   encoded record must stay under the reader's limit, else
   `PreconditionError("deferred ledger full")` and nothing is stamped.
4. Bookkeeping: `_bookkeeping(operation, request)` receives the request
   (today it gets only the operation, `files.py:320`); for a
   `review_deferral` record it removes the row with that `deferral_id` if
   present, in the same transaction that commits the saga (a row already
   gone is not an error: the ledger holds it).

A crash leaves the finding in the state, in the ledger, or in both, never
in neither. `prd.complete` is
refused while any row has `prd == work.prd` (`deferrals_undrained`), so a
completed PRD's deferrals are in the ledger; `prd.stall` and `prd.park`
are not refused (the rows stay in the batch, durable). The 1024 bound then
holds at most the open deferrals of stalled or parked PRDs plus the
active one; it refuses a close, never drops a row.

### lifecycle.py edits (d3-8)

- `TransitionRow.effect(workflow, repo_root)`.
- `("review", "rework")`: the last close is `rework` for the current
  round `(generation, lane, cycle)` and every `rework_task_ids` task is completed; then
  `cycle += 1`, `stage = None`, `rework_task_ids = []`.
- `("review", "converged")`: `verification.accepted(...)` is None; then
  `_converged`.
- `("done", "review_required")` -> `review`: allowed only when `accepted`
  returns a rule; removes `"review"` from `completed_phases`; sets
  `review.generation += 1`, `cycle = 1`, `stage = None`,
  `rework_task_ids = []`; keeps `closes` and `reviewer_sessions`. When
  `len(review.closes) >= 16` the row is refused (`closes_full`) and the
  remedy is `prd.stall`.
- `reset_prd_fields` sets `review = {"cap": 2}`, `verification = []`;
  `custody` and `batch.review_deferrals` survive.
- Completion is sealed inside the saga, not only in `lifecycle.complete`
  (dispatch 2: `files.complete_prd` resumes a pending intent itself,
  `test_controller_recovery.py:354-374`):
  - `files.complete_prd` gains a required keyword `admit: Callable[[dict],
    dict]`. `lifecycle.complete` passes `verification.admit_completion`,
    which returns the seal `{"close_seq", "prd_sha256", "head_sha"}` when
    `accepted(...)` is None and no `batch.review_deferrals` row names the
    PRD, else raises `PreconditionError` with the rule.
  - Fresh path: `_run_saga_body` calls `admit(state)` after
    `_check_fresh`, on the same state read, and stores the seal in the
    operation descriptor as a new optional key `"seal"` (`_OPERATION_KEYS`
    gains it; stall, park and defer keep `"seal": null`).
  - Resume path (pending complete marker): before the rename, `admit` runs
    again and its seal must equal the stored seal; after the rename (the PRD
    is already in `done/`), the controller checks sha256 of
    `done/<prd>` (through `read_bounded`) equals `seal.prd_sha256` and
    `same_code(seal.head_sha)`. Any mismatch, and any complete marker
    without a seal, raises `RecoveryRequiredError` (operator reconciles; no
    live store has unsealed markers today).
  - `lifecycle.complete` is the only protocol caller (`lifecycle.py:504`);
    the existing tests that call `files.complete_prd` directly pass an
    `admit` built from a real converged close.
- `enter` refuses a candidate with pending custody and captures the work
  keys above.
- `prd.stall` with site `cap_critical` requires a pending custody row for
  the PRD whose `op_id` equals the last close's `custody_op_id`.

### custody.py (d3-10)

State `workflow["custody"]` (default `[]`): `{"op_id", "prd", "site":
"cap_critical", "commit_range": "<start>..<head>", "branch": str|None,
"findings": [<critical finding records>], "cycle", "follow_up": None |
{"kind": "stub", "name", "commit"}, "discharge": None | {"choice",
"head_sha", "actor_id", "revision"}}`. At most 64 rows. A discharge moves
the row's full finding records into `batch.review_deferrals` (one row
each, `deferral_id = f"{op_id}-{finding_id}"`, drained to the ledger by
the Deferral drain below) in the same commit, and keeps only their
`finding_id`s in the custody row; a discharge that would overflow the
deferrals is refused (`deferrals_full`). A new row past 64 first drops the
oldest discharged row (its findings are already in the deferrals or the
ledger); a pending row is never dropped, so only 64 simultaneously
pending custody rows refuse a new one (`custody_full`; the close fails
closed and the remedy is to discharge or stall).

```python
MAX_RANGE = 500
def pending(workflow: dict, prd: str | None = None) -> list[dict]: ...
def open_entry(workflow, *, prd, cycle, start, head, branch, findings, revision) -> str:
    """op_id = f"{prd[:-3]}-r{revision}-custody"."""
def record(workflow, payload, repo_root, *, deadline) -> tuple[dict, dict]: ...
def discharge(workflow, payload, repo_root, *, actor_role, actor_id, revision, deadline) -> tuple[dict, dict]: ...
```

`custody.record` -> `workflow.custody.v1`. Payload `{"op_id", "follow_up":
{"kind": "stub", "name", "commit"}}`. The row exists and has no follow-up
(an identical replay is a no-op); `git cat-file -e
<commit>:docs/dev/project-management/prds/hold/<name>` succeeds; the
commit is an ancestor of HEAD, of `refs/remotes/origin/HEAD`'s target when
set, or of local `master`/`main`; the blob's first 20 lines contain the
line `custody_op_id: <op_id>` (binding the stub to this row without a
per-finding key scheme; ledger keys are PRD 00111's). The follow-up is
optional for discharge in this PRD; PRD 00111 may make it required. Result
`{"op_id", "follow_up": "stub"}`.

`custody.discharge` -> `workflow.custody.v1`. Payload `{"op_id", "choice":
"revert"|"branch-and-revert", "head_sha"}`.

- Every choice requires `actor_role == "operator"`, a pending row,
  `head_sha == HEAD`, and a range of at most `MAX_RANGE` commits.
- `accept` (land the critical range unchanged) is not offered in this PRD:
  it is the one choice whose safety rests on a human decision, and the
  controller cannot tell a human from the loop (the owner credential is
  the operator credential, `owner.py:20-28`, and a supervised lease can be
  released). It is refused (`accept_needs_attended_credential`) until
  AP00016 issues an attended credential. Both offered choices are proven
  by the tree, so they are safe even when the loop performs them; a human
  who wants the work kept uses `branch-and-revert` and lands it later
  through a new reviewed PRD. Recorded as a deviation from source
  `cli/custody.py` in Alternatives.
- `revert` and `branch-and-revert` prove the tree effect, not commit
  messages: `observe_tree` clean; current branch equals the row's branch;
  `F` = `git diff --no-ext-diff --no-textconv --name-only --no-renames -z
  <start> <head>` (the files the range changed); `git diff --no-ext-diff
  --no-textconv --quiet --no-renames <start> HEAD -- <each path of F as
  :(literal)<path>>` exits 0 (every file the critical range touched is back
  to its pre-range bytes);
  more than 2000 files in `F` is refused (`range_too_wide`).
  `branch-and-revert` also requires `refs/heads/custody/<prd stem>` to
  equal `<head>`, so the reverted work survives on a branch.
- Effect: `discharge` set; findings moved to `batch.review_deferrals` (see
  State). Result `{"op_id", "choice"}`.

Refused while custody is pending: the `converged` close and handoff,
`prd.complete`, and `prd.enter` for that PRD. Push refusal stays a host
hook; `snapshot` exposes `workflow.custody`.

### Contract, schema, versioning, migration and rollback (d3-1)

- `workflow-v1.json`: `implemented_operations` += five names;
  `capabilities` += `workflow.reviews.v1`, `workflow.custody.v1`,
  `workflow.verification.v1`; `reserved_operations` keeps
  `artifact.record`, `records.commit`; `unavailable_capabilities` =
  `["workflow.records.v1", "workflow.waves.v1"]`; one `$defs/<op>_payload`
  and one `request/allOf` entry per operation; operation enum and bundle
  `maxItems` updated; state `$defs` drop `cap const 2` and add the optional
  keys; the response schema is unchanged (`retryable` stays `false` for
  every new refusal, d3-18).
- `fixtures-v1.json`: one valid and one invalid request per operation, plus
  a scenario per named acceptance case.
- Versioning: `protocol_major` stays 1; clients discover behavior through
  capabilities. `SCHEMA_VERSION` stays 1: every new key is optional.
- Migration: none for data; old work is adopted on first use (Legacy work
  above), and an old `done` PRD is routed back to review.
- Rollback: the change writes three things. (1) Code: revert this PRD's
  commits. (2) The private controller directory (`state.json` with the new
  keys, the deferred ledger, receipts): the AP00018 operator exit procedure
  (`designs/00018-...-v2-design.md`, "Operator exit procedure": take the
  workflow offline, archive the whole directory with verified hashes,
  restore by putting it back) is the restore path; an AP00019 controller
  given AP00020 keys fails closed (`SchemaError` -> `recovery_required`,
  nothing written), proven by a test. (3) PRD buckets: this PRD adds no new
  bucket move; the existing AP00019 sagas journal every move in the
  recovery marker and deferred ledger, and the archived state names the
  bucket of every PRD (`work.prd` in `wip/`, `batch.completed_prds` in
  `done/`), so the operator moves PRD files back to match before restoring.
  No plugin ledger, registry commit or remote ref is written by this PRD.
  No live store exists today; publication (AP00017, OV 00010) must add a
  versioned migration before the first real store.

## Data flow

1. `prd.enter` captures PRD sha256, code lane and frontmatter facts;
   `policy.bind` (build only, at or above the floor) sets the cap.
2. Build ends with `phase.handoff (build, tasks_done)`.
3. The AP00013 helper runs the gate; `verification.record` binds the
   artifact to the PRD's gate command and HEAD.
4. The caller grants inputs and calls `review.record_stage`; the controller
   observes facts, computes the context, escalates solo on a diff signal and
   plans `review-s<seq>-<job>-a1` rows. The caller stages the review from
   `snapshot`.
5. Reviewers run isolated; each exit records provider, adapter and session;
   the controller plans allowed retries.
6. `review.close` validates and commits one outcome with its effects;
   deferrals land in `batch.review_deferrals`, and the caller drains each
   into the deferred ledger with `prd.defer` before `prd.complete`.
7. `rework` -> rework tasks -> `phase.handoff (review, rework)`;
   `converged` -> `phase.handoff (review, converged)` -> `prd.complete`
   (both run `verification.accepted`); `cap_critical` -> `prd.stall site
   cap_critical` -> optional `custody.record` -> attended
   `custody.discharge`.

## Reuse inventory

- `scripts/review_evidence.py`: `load_policy`, `check_evidence`,
  `context_invalid`, `profile_mismatch` (`:243`), `valid_exclusions`
  (`:83-97`, the shape `resolve_roster` must produce).
- `scripts/evidence_shapes.py`: `digest`, `context_valid`, `root_valid`.
- `scripts/dirty_tree.py`: `STORE_PREFIX`, `STORE_PREFIXES`,
  `_iter_porcelain_z_records`, `_dirty_path_is_in_store` (pure only;
  `_git` at `:47` has no timeout and is never called).
- `scripts/verification.py`: `KIND`, `_ARTIFACT_KEYS`, `_reusable_shape`
  (`:518`, pure); `reuse_verdict` (`:547`) is not called because it reaches
  `dirty_tree._git`. Its stream-drain pattern (`_drain`, `:111`, selectors
  with a deadline) is the model for `bounded.run`.
- `scripts/cap_check.py` `classify_findings` (`:262`), run only as a
  bounded child; `scripts/findings.py` `reviewed_rows` for the round trip.
- `contracts/review-fixtures-v1.json`: all 55 cases through
  `check_staged_evidence`.
- `contracts/review-policy-v1.json`: lanes, conditional predicates,
  execution profiles, `rework_policy.reviewer_retry_limit`.
- Controller: `jobs.plan`/`claim`/`record_exit`; `policy.route`;
  `frontmatter.declarations`; `files.complete_prd` and the recovery marker;
  `protocol.authorize`/`apply_reducer`.
- Frozen source (pin `e960ef1`, read-only): `cli/lane.py`,
  `cli/lane_check.py`, `work/scripts/work_routing.is_test_path`,
  `plan-tasks/scripts/classify_tier.is_packaging_path`.
- Not reused: `scripts/roles.py` (imports `guards`, `jobs`, `hosts`);
  `scripts/custody.py` (writes legacy marker files); `review_close.py`,
  `rework_groups.py` (callers build the close payload with them).

## Alternatives considered

1. Smallest diff: accept a caller-built context in `review.close` and gate
   `converged` on `check_evidence` alone. Rejected: the caller would choose
   lane, roster, identity and sessions, which the PRD forbids.
2. Re-implement the AP00012 checks in the controller. Rejected: duplicated
   rules drift and the fixtures would test only one copy.
3. Chosen: the controller computes context and facts, plans jobs and
   attempts, derives outcomes, and reuses the AP00012/AP00013 pure functions
   unchanged; process-running helpers run only as bounded children. The
   extra size buys the PRD's guarantees.

Regression check in-process vs child: in-process `cap_check` cannot be
bounded (its `_git` buffers whole outputs and has a per-call, not
per-operation, timeout). A child under `bounded.run` reuses it unchanged.

Revert proof by commit messages (source `_reverted_targets`) vs tree
effect: messages prove nothing without the source's revert journal; the
tree comparison proves the critical change is gone (d3-10).

Deferral durability via a `prd.defer` saga per finding vs a batch list:
the saga would make `review.close` a multi-step saga; a batch-level state
list commits atomically with the close and survives PRD resets.

Job credentials here instead of AP00016: rejected; AP00016 owns them
(`prds/backlog/00016-...-v1.md:39`), and they need AP00018's credential
intent and publication saga for a new actor role. Options weighed: (a)
host receipts per attempt in this PRD (duplicates AP00016 and needs host
adapters this PRD does not touch); (b) keep acceptance unavailable until
AP00016 (blocks AP00016 itself, which depends on this PRD); (c) chosen:
one binding point (`check_staged_evidence`), every controller-observable
fact proven, the claimant-reported remainder labelled `proof:
"claimant-reported"` on every close and in the exported contract, so the
limit is visible and AP00016 tightens one seam.

Custody `accept` deferred to AP00016: the source offers revert,
branch-and-revert and accept (`cli/custody.py`). Without an attended
credential, `accept` would let the loop land a critical range. Options: a
supervised-lease check (defeated by releasing the lease), a typed
confirmation (an agent can type it), or withholding `accept` (chosen;
branch-and-revert keeps the work).

Fast-track with two cards routes full: per-card stages would need a card
key on rounds, closes and acceptance; routing to full reviews more, never
less, and keeps one scope per stage.

## Risks & edge cases

- Session proof is claimant-reported until AP00016: mitigated by exited
  jobs, adapter binding, forbidden sessions and hashed artifacts.
- `gemini_cli` is observed in the controller's own environment; a host that
  runs reviewers elsewhere may differ until AP00016 host capabilities.
- Semantic correctness of findings still needs independent reviewers.
- Verification proves bytes, counts and command constancy, not that the
  command ran; the first gate command of a PRD is the caller's choice.
- A claimed job whose claimant dies blocks the stage; remedy `prd.stall`
  and re-entry.
- A tracked symlink under the store makes the tree unclean (fail closed).
- `batch.review_deferrals` full (1024) refuses closes until `prd.defer`
  drains rows (Deferral drain); `custody` full refuses new critical
  custody.
- Next likely changes: AP00016 credentials (tighten
  `check_staged_evidence`); PRD 00111 registry (reads custody rows and
  `batch.review_deferrals`, may require a stub before discharge); PRD 00112
  waves (reads `review.closes` acceptance through `verification.accepted`);
  AP00021 records (consumes the deferred ledger the drain writes).

## Test strategy outline

- Phase 0 (`test_controller_review.py`, `review_policy_equivalence`):
  source lane table at both pins, transition rows, cap branches, solo
  signals, frozen as fixtures.
- `test_controller_review.py`: `full_roster`, `fast_track_complete_roster`,
  `solo_requires_review`, `clean_review_results`, `cap_two`,
  `no_review_bypass` (converged handoff without close, second close in one
  cycle, second stage after a rework close in the same cycle,
  `prd.complete` in review, `task.replace` in review, mid-review
  `policy.bind`, later failed verification revokes acceptance, PRD edited
  after close, pending complete saga resumes), rework13 xfail passing, Eve
  via one predicate, Carl excluded with observed value, per-adapter retry
  (native Alice after unavailable fanout; no fallback attempt for blake),
  reviewer session reused across stages refused, `inputs_not_received`,
  regression child round trip, budget overrun leaves state unchanged,
  deferrals survive completion, legacy work adoption and
  `review_required`.
- `test_controller_lane.py`: `solo_escalates` (each signal; renamed file;
  security-ish doc path fires, doc prose does not), bind floor,
  fast-track override with zero cards routes full.
- Dispatch 2 cases: forged green artifact with a red log refused; solo
  diff signal fires through the real runner on a production change and not
  on a store-only change; complete saga crash before and after the rename
  with code changed in between refuses (`RecoveryRequiredError`) and with
  unchanged code finishes; drain of a stalled PRD's row, drain replay after
  commit, ledger-full preflight; `review_required` opens generation 1 and a
  stage; exhaustion close with no artifacts; retry capacity at 256;
  `rework_overflow`; `accept` refused; FIFO and symlink-swap artifact paths
  refused; budget error on `prd.complete` returns a JSON response.
- `test_controller_custody.py`: open, record, discharge; operator only;
  revert proven by tree; partial revert refused; message-only revert
  refused; branch-and-revert; range bound; discharge during pause;
  protected-action refusals; ledger full.
- `test_controller_evidence.py`: `stale_code_rejected`,
  `stale_prd_same_policy_rejected`, `evidence_cannot_choose_context`,
  `blind_input_rejected`, artifact byte mismatch, first record cannot
  reuse, non-zero exit without summary records failed, zero exit without
  summary refused, changed gate command, docs-only not-applicable refused
  after a failed row, `bounded.run` kills on deadline and output cap, all
  55 AP00012 cases through `check_staged_evidence`, rollback archive
  round trip and AP00019 schema fail-closed.
- Phase 2 CLI scenarios through `main.py apply`: `forged_job_identity`,
  `live_reviewer_rejected`, `missing_lens_rejected`; refusal rule on
  stderr with a schema-valid response.
- All roots temporary; git tests use `git init`; no test reads this batch's
  state. Gates: `tests/autopilot` suite, `scripts/validate.py`,
  `test_package.py` and `test_helper_provenance_real.py` against resealed
  bytes.

## Review log

- Fixed (dispatch 1, blocker 1): review exit facts need `provider`/`adapter`, which `protocol.py:160` and `job_exit_payload` rejected. Both now accept them as optional keys.
- Fixed (dispatch 1, blocker 2, d3-8): `observe_tree` had the symlink check inverted and missed hidden-flag dirt. It now ports `_store_symlink_hits` and `_hidden_flag_edits`, and `store_only_between` checks symlinks into changed store paths.
- Fixed (dispatch 1, blocker 3): `batch.review_deferrals` had no drain. The existing `prd.defer` saga now drains rows atomically, and `prd.complete` requires the PRD's rows drained.
- Fixed (dispatch 1, blocker 4, d3-2): the regression child had unbounded memory. File cells are rendered and bounded by the controller, the child gets RLIMIT_AS/RLIMIT_DATA, and stdin is written under the deadline.
- Fixed (dispatch 1, blocker 5): `accept` depended only on the operator credential, which the loop also holds. Discharge is refused under a supervised owner lease; the residual risk is assigned to AP00016.
- Fixed (dispatch 1, blocker 6, d3-7): timed-out or output-capped runs could not be recorded. They now record as failed with exit codes 124/125.
- Answered (dispatch 1, questions): pending complete saga (no resume path exists, the claim is removed); unbound lane (`lane_unbound`); replaced stage rows (removed); fixture seam (`binding_defects` split out); outcome conflict (exit 0 with failures refused, G-to-row field map defined); deferred highs at the cap (appended to the deferrals).
- Fixed in passing (dispatch 1, non-blockers 8, 9, 11, 12, 14, 15): show-prefix store roots everywhere; literal pathspecs and `--no-ext-diff --no-textconv`; jobs maxItems refusal; `review-` job namespace reserved; helper loader mechanism; saga-side deadline.
- Non-blocker (dispatch 1, 7): differences from source outcomes are not all recorded: (a) interactive critical at cap pauses in source, the table gives `cap_critical`; (b) cap rows key on `R` non-empty rather than unresolved CRITICAL/HIGH; (c) fixed: exhausted reviewers close as terminal `reviewer_unavailable` instead of blocking; (d) addressed: solo red in build no longer escalates; (e) fast-track red suite reworks instead of stalling; (f) interactive entry halts on any pending custody in source, here only the same PRD. To be pinned as deviations or fixed by the Phase 0 `review_policy_equivalence` fixtures.
- Non-blocker (dispatch 1, 10): the caller still picks the first gate command; a typo locks it until reset.
- Non-blocker (dispatch 1, 13): `lane.route` (policy.route over caller fields) stays advisory and lacks the zero-card rule; `lane.classify` binds.
dispatch 1 (claude): cardinal-sin 0, blocker 6, non-blocker 9, question 6
- Dispatch 2 note: codex's read-only sandbox cannot start under the host Seatbelt profile; the dispatch ran with `-y`, and `git status` plus sha256 of the design and PRD were identical before and after.
- Rejected (dispatch 2, cardinal sin 1 "reviewer authentication deferred"): job-scoped reviewer credentials are AP00016's scope (`prds/backlog/00016-autopilot-controller-integration-v1.md:39`); the pre-split dispatch 3 confirmed this rejection as valid. The decision is now recorded with alternatives (Proof boundary in Architecture fit; Alternatives), and every close carries `proof: "claimant-reported"` so no consumer can present it as host-certified.
- Rejected in part (dispatch 2, blocker 2 "input content caller-controlled"): the same proof boundary; prompt content is claimant-reported until AP00016. The controller still binds every grant to content-addressed refs (`prd:` path with `prd_sha256`, `diff:<base>..<head>`) and checks received refs equal grants.
- Fixed (dispatch 2, blocker 3): verification summary is recomputed from the verified log with `_parse_summary` and must equal the artifact's.
- Fixed (dispatch 2, blocker 4): no global literal-pathspec mode; store exclusions keep `:(exclude,top)` magic and file names use `:(literal)`.
- Fixed (dispatch 2, blocker 5, d3-8): completion acceptance is sealed in the complete saga (`admit` callback, `seal` in the intent, rechecked on resume before and after the rename).
- Fixed (dispatch 2, blocker 6, d3-11): drain admission works for inactive PRDs, replay is recognized first, bookkeeping gets the request, ledger size is preflighted.
- Fixed (dispatch 2, blocker 7, d3-3): `review.generation` opens a fresh round after a revoked acceptance; adoption binds a valid lane and cap in any phase.
- Fixed (dispatch 2, blocker 8): custody rows are not evicted with findings; discharge moves findings into the deferrals; stubs bind by `custody_op_id`; `accept` is withheld until AP00016.
- Fixed (dispatch 2, blocker 9): stage admission reserves every legal retry; a rework close over the task bound becomes terminal `rework_overflow`.
- Fixed (dispatch 2, blocker 10): exhaustion close is decided from controller rows only, before evidence checks.
- Fixed (dispatch 2, blocker 11, d3-2): descriptor-relative no-follow reads with a per-operation read budget; GitError/BudgetError/HelperError mapped on the saga path too.
- Fixed (dispatch 2, blocker 12, d3-17): bind refuses fast-track without exactly one card; two cards route full.
- Non-blocker (dispatch 2, 13): source outcome differences (medium/low sweep, interactive pause on severe at cap, fast-track red stall, branch preservation on `park_required`) to be pinned in Phase 0 fixtures with rationale.
- Non-blocker (dispatch 2, 14): rollback needs a pre-upgrade PRD bucket and hash inventory archived with the private directory; PRD buckets are tracked in git, so `git log` of `docs/dev/project-management/prds/` is the fallback inventory.
dispatch 2 (codex): cardinal-sin 1, blocker 11, non-blocker 2, question 0
- Dispatch 3 note: ran with `-y` under the same Seatbelt limit; sha256 of the design and PRD and `git status` were identical before and after. Dispatch 3 confirmed dispatch-2 items 1 and 2 validly rejected (proof boundary) and item 10 resolved. Every item below is OPEN: the last allowed dispatch found it, so no fix is verified.
- OPEN blocker (d3s-1): verification still trusts caller-authored artifact and log; parsing the log proves only that two caller files agree. The PRD's "actual command exit/output" needs a trusted runner receipt (the controller runs the gate, or a runner it trusts signs the result). This is a scope question: running the gate is `autopilot verify` (CLI-074, AP00021).
- OPEN blocker (d3s-2): the helper parses only the stdout tail, while the log interleaves stdout and stderr; recomputing from the merged log can refuse real green runs and lets stderr supply the summary.
- OPEN blocker (d3s-3): an inherited `GIT_LITERAL_PATHSPECS=1` still disables the `:(exclude,top)` store exclusions; the runner must clear Git pathspec variables.
- OPEN blocker (d3s-4): the public CLI cannot resume a sealed completion: `proven_replay` excludes `prd.complete`, `lifecycle.complete` refuses while a marker is set, and bookkeeping clears `work`; the seal must also be checked after a fresh rename before bookkeeping.
- OPEN blocker (d3s-5): deferral ids reuse `stage_seq`, which resets at re-entry, so a re-entered PRD can collide with an undrained row; ids need a workflow-unique close identity and removal must match the exact row.
- OPEN blocker (d3s-6): the shared deferred ledger can still overflow on `prd.stall`/`prd.park` (rename before append; the reader reads before its limit); every append path needs a size preflight and an operator capacity path.
- OPEN blocker (d3s-7): legacy adoption keeps an AP00019 fast-track lane with zero or two cards; the one-card lane rule must hold at bind, adoption and stage admission.
- OPEN blocker (d3s-8): `review_required` admits a `done` reached by `(build, drained)` with unfinished tasks, bypassing the `tasks_done` guard; restrict it to a previously reviewed `done`.
- OPEN blocker (d3s-9): evicting a discharged custody row drops the verified stub association; persist the follow-up with the transferred findings.
- OPEN blocker (d3s-10): later `job.plan` calls can spend retry slots reserved at stage admission; every job append must respect outstanding reservations.
dispatch 3 (codex): cardinal-sin 0, blocker 10, non-blocker 0, question 0

