# Design: Autopilot controller review, lanes and evidence guards (AP00020)

Scope after the 2026-12-03 split: review acceptance, lanes, custody and
verification. The triage-stub registry (CLI-121..125) is PRD 00111 and the
semantic wave guards are PRD 00112. The earlier full-scope design and its
failed review are kept in `00020-autopilot-controller-review-v1-design-pre-split.md`;
this design answers every open item there that is still in scope (d3-1..d3-10,
d3-14..d3-18, and d3-11 for review deferrals). The first design for the
split scope failed its review (`00020-autopilot-controller-review-v1-design-split-attempt-1.md`,
open items d3s-1..d3s-10); this design answers those too. On 2026-12-05 the
user moved proof of the actual gate run to PRD 00021 (d3s-1): verification
here is `caller-reported`, like review origin.

Core scope after the second split (2026-12-05, user option 1): the third
design attempt (`00020-autopilot-controller-review-v1-design-split-attempt-2.md`,
open items v3-1..v3-13) failed. Custody discharge, the deferral drain and
ledger capacity moved to PRD 00116 (v3-5 goes there); the cap regression
check and AP00019 legacy adoption moved to PRD 00114 (v3-1..v3-4, v3-10,
v3-12 go there). This core opens custody, keeps deferrals in state, stalls
at the cap instead of judging regressions (`cap_unjudged`), and refuses
legacy work (`legacy_work`). It answers the remaining v3-6..v3-9, v3-11
and v3-13 below.

Seventh attempt (2026-12-06, user option "refuse rare cases"): the
sixth review's dispatch 3 blockers a6-d3-1..10 are closed by refusing
unsupported shapes instead of handling them: any submodule and any
tracked symlink into, under or out of the store, or with an absolute or
escaping target, makes the tree unclean (`refused_shape`); re-entry
refuses a diverged base and always reviews in the full lane; the
docs-only waiver covers only `docs/**.md|.rst`; every reviewer attempt
needs a session no other review row used; every build session is
forbidden for review; the delta reviewer gets the prior findings
(`sibling-findings:`); a receiptless park replay is refused. Tags
"attempt 7" mark these edits.

Sixth attempt (2026-12-06, user option "split receipts out, then
plan"): the fifth review's open items d3-1..d3-3 and the d2-12 limit move
to PRD 00117 (saga receipt and replay recovery, for every saga) and are
recorded limits here (`## Risks & edge cases`); d3-4 bounds `argv` at
`verification.record`; d3-7 checks store links at both commits; d3-8 is
a recorded claimant-reported limit; d3-5 and d3-6 keep their
post-dispatch fixes. Tags "attempt 5 d3-N" refer to that review.

Fifth attempt (2026-12-05). The fourth attempt (this file at commit
`b4d4df0`, open items d3-1..d3-10 of that review) failed because each fix
added a special case. This revision answers them by removing special
cases: one reviewer envelope bound at exit (d3-2, d3-3), unresolved
findings derived instead of partitioned (d3-4), every capacity reserved
before the review starts (d3-5), exhaustion judged by the normal outcome
table (d3-6, d3-7), review rows identified by the controller's own id
namespace (d3-8), one freeze rule after convergence (d3-9), the summary
searched in the hashed log (d3-10) and one read rule for the package
(d3-1). Tags `d3-N` below that carry "attempt 4" refer to that review;
older untagged `d3-N` marks refer to the pre-split review.

## Architecture fit

Targets `plugins/autopilot/controller/autopilot_state/`, the controller kernel
AP00018 built and AP00019 extended. `contracts/controller/workflow-v1.json`
reserves `review.record_stage`, `review.close` (`workflow.reviews.v1`),
`custody.record`, `custody.discharge` (`workflow.custody.v1`) and
`verification.record` (`workflow.verification.v1`) under
`/x-controller/reserved_operations`, and lists those three capabilities in
`/x-controller/unavailable_capabilities`. This PRD implements
`review.record_stage`, `review.close` and `verification.record` and makes
`workflow.reviews.v1` and `workflow.verification.v1` available.
`workflow.custody.v1` (`custody.record`, `custody.discharge`, PRD 00116),
`workflow.waves.v1` (PRD 00112) and `workflow.records.v1` (AP00021) stay
reserved and unavailable. The `workflow.custody` state rows this PRD opens
are internal state, read through `snapshot`.

Layering (`designs/00011-autopilot-standalone-design.md` § Ownership): the
controller owns lanes, required reviews, escalation, custody and
verification acceptance; the AP00012 contracts and AP00013 helpers under
`plugins/autopilot/scripts/` own semantic classification; OVCAQ owns
processes and worktrees; hosts own push interception; AP00016 owns
controller-issued job credentials (`prds/backlog/00016-...-v1.md:39`). The
controller never launches a reviewer, never runs the verification command and
never writes git. It runs bounded read-only git queries only.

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
session reused); artifact and log bytes on disk; verification command
constancy and exit/summary consistency. What stays claimant-reported until
AP00016: that a reported native session and its output really came from
the named provider, and what content a reviewer's prompt held beyond the
bound refs. What stays caller-reported until PRD 00021 (user decision
2026-12-05): that the verification command actually ran with the recorded
exit and output; each verification row says `"proof": "caller-reported"`.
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
  context builder, the helper loader, the pure seam `check_staged_evidence`.
- `custody.py` - `open_entry` and `pending` only (the internal custody
  record a `cap_critical` close opens, and the guards that read it).

Edited files:

- `protocol.py` - three operations (`review.record_stage`,
  `review.close`, `verification.record`) join `REDUCER_OPERATIONS`;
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
  `validate_reducer_payload` (`protocol.py:157-163`) accepts the payload
  keys `{"job_id", "exit_fact"}` plus optional `"envelope"` (an object),
  and the exit-fact keys `{"outcome", "native_session_id"}` plus optional
  `"provider"`, `"adapter"` (each non-empty text of at most 512 UTF-8
  bytes), `"reason"` (null, or such text) and `"envelope_sha256"` (null
  or hex64); a review-row exit must carry all six keys, null where a key
  does not apply, so one fact has one encoding (d1-q2 of attempt 5);
  `workflow-v1.json` `$defs/job_exit_payload` (`workflow-v1.json:828-863`)
  gets the same optional properties (attempt 4 d3-2: the closed wire
  schema must admit them), so an exit of a non-review row without them
  still validates and a review exit with them is well-formed;
  `job.record_exit` calls `review.after_exit` for review rows, inside the
  same reducer, so a refused exit commits nothing; `_resource_digest`
  (`protocol.py:375-382`) reads the PRD through `bounded.read_bounded`
  (Shared rules, file reads); `job.plan` applies the freeze (Shared
  rules); task-derived specs get `role: "builder"` in every phase (a
  label only; no rule in this PRD reads a caller-supplied role);
  `public_contract()` lists grow.
- `tasks.py` - phase guards and the freeze (below).
- `scope.py` - `read_scope` reads under a 1 MiB limit (Shared rules, file
  reads); `lifecycle.select_eligible` reads backlog PRDs through
  `bounded.read_bounded`. The PRD's file list does not name `bounded.py`,
  `policy.py`, `files.py` or `scope.py`; planning must add them to the
  PRD's Repository Structure before the plan gate checks module drift.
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
  (checked in `protocol.run_saga` before the saga starts); the complete
  saga's `admit`/`seal`, resume location check and post-rename check;
  `batch.last_complete` written by the complete commit step.
- `schema.py` also accepts optional `batch.last_complete` and the
  optional `seal` key of a recovery operation descriptor.
- `plugins/autopilot/contracts/controller/workflow-v1.json`,
  `fixtures-v1.json`, `provenance.json` (the `workflow.reviews.v1` and
  `workflow.verification.v1` rows move from `deferred` to targets; custody
  rows stay deferred for PRD 00116);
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
  `delivery_prd: "00111"`, CLI-119, CLI-120, CLI-177..184 and BEH-398
  (custody journal) get `delivery_prd: "00116"`, and CLI-066..070
  (`autopilot cap-check`, the regression check) and BEH-377 (tail
  sweep; review.close, "No tail sweep") get `delivery_prd: "00114"`
  (d1-3, attempt 5 d2-13), all staying `planned`;
  `tests/autopilot/test_helper_provenance_real.py:251` allows `"00111"`,
  `"00114"` and `"00116"` (the PRD task asks for this; that assertion
  covers `regression_cases` rows only, `:242-251`, so it does not guard
  the moved rows, which are `behaviors` rows). The guard for the move is
  this: the same test pins the digest of the whole `behaviors` array
  (`test_helper_provenance_real.py:41-43,264-267`); the reseal task first
  asserts that exactly those twenty-two rows changed (owner field
  only, status still `planned`, every other behavior byte-identical; since
  the landing on master also the case id, which names the delivery PRD), then
  updates that pin, so the aggregate check still catches unrelated drift.
  Archived receipts stay byte-identical.

Tests: new `tests/autopilot/test_controller_review.py`,
`test_controller_lane.py`, `test_controller_custody.py`,
`test_controller_evidence.py`; updated, not deleted:
`test_controller_protocol.py`, `test_controller_bootstrap.py`,
`test_controller_lifecycle.py` (`TransitionRow.effect` gains `repo_root`,
`deadline` and `owner`), `test_controller_recovery.py` (complete saga
`admit`),
`test_controller_tasks.py`, `test_controller_jobs.py`,
`test_controller_rework13_lifecycle.py` (the xfail passes),
`test_controller_schema_lifecycle.py:461-469` (real review before
`converged`).

## Interfaces & contracts

### Shared rules

- All three operations are reducers: `protocol.authorize`, the reducer over a
  deepcopy of `workflow`, one `_transaction_locked` commit of state plus
  receipt. A refusal leaves state byte-identical.
- Payload shape errors are `invalid_request`. Workflow refusals are
  `rejected_evidence` with `ProtocolError.rule` set to the rule name used in
  this doc (for example `"prd_changed"`). A missing or invalid packaged
  policy or helper is `incompatible_contract`.
- While `workflow.pause` is set or recovery is active, `review.*` and
  `verification.record` are refused.
- Collection bounds (refuse, never drop, unless a row says otherwise):
  `review.closes` 16 per PRD, `review.reviewer_sessions` 512 per PRD
  (a duplicate-free list; room is reserved at `review.record_stage`),
  `workflow.verification` 16 (oldest dropped; only the newest row is ever
  consulted), `workflow.custody` 64, `batch.review_deferrals` 1024,
  `review.close` evidence at most 256 artifacts, one reviewer envelope at
  most 64 findings and 256 KiB. Every row a close can need is reserved
  before the review starts (the custody slot at `prd.enter`, job rows,
  session rows and deferral rows at `review.record_stage`), so a valid
  close is never
  refused for a capacity this PRD adds (attempt 4 d3-5).
- File reads (attempt 4 d3-1, fixed as a class): no module of
  `autopilot_state` reads a repository file without a byte limit. PRD
  files are read only through `bounded.read_bounded` with a 1 MiB limit:
  `lifecycle.py:277` (`select_eligible`), `:392` (`_verify_entered`),
  `:446` (`enter`) and `protocol.py:378` (`_resource_digest`, the
  task-derived `job.plan`); a larger file is refused (`prd_too_large`;
  `select_eligible` treats it like an unreadable PRD, as today).
  `scope.read_scope` (`scope.py:62-63`) reads at most 1 MiB + 1 bytes in
  binary mode, raises `ScopeError` above 1 MiB, then decodes UTF-8. Test `no_unbounded_reads` parses
  every module of the package with `ast` and fails on an attribute call
  named `read_bytes` or `read_text`, and on a zero-argument `.read()`
  call whose receiver is not the name `store` (`StateStore.read`,
  `store.py:123`, is the state API and reads under its own limit),
  outside `bounded.py`, `store.py`, `actors.py` (these read under
  explicit limits) and `files._read_ledger` (the private deferred ledger;
  its capacity is PRD 00116's, v3-5). The test has a positive control: a
  planted module with one unbounded read must be reported. Test `prd_enlarged_after_entry_refused`: a wip PRD
  grown to 2 MiB after entry makes a task-derived `job.plan` fail
  `prd_too_large` through `main.py apply`.
- Review rows and non-review rows (attempt 4 d3-8): `review.is_review_row
  (row)` is `row["spec"]["job_id"].startswith("review-")`. Only
  `review.record_stage` and `review.after_exit` create such ids; `job.plan`
  refuses them from a caller and `task.replace` refuses task ids with that
  prefix. Every other job row is a non-review row, whatever its `role`
  says. The session, settlement and freeze rules below read this
  provenance, never the caller's role label.
- Freeze after convergence (attempt 4 d3-9): `review.frozen(workflow)` is
  true when `work.phase == "done"`, or the last close of the current round
  `(generation, lane, cycle)` is `converged`. While frozen, `job.plan` (any
  row), `task.replace`, `task.start`, `task.finish` and `task.attempt` are
  refused (`acceptance_frozen`). So no task fact that feeds the roster
  (`codex_present`) and no non-review job can change after an accepting
  close; a reopened review (`review_required`, or the revoked-acceptance
  path in `review.record_stage`) starts a new generation, which is not
  frozen. Test `late_codex_attempt_refused`: a full close without Eve,
  handoff to `done`, then `task.attempt` with implementor `codex` is
  refused and `prd.complete` succeeds.

### bounded.py (d3-2)

```python
class GitError(RuntimeError): ...
class BudgetError(RuntimeError): ...
STDOUT_LIMIT = 16 * 1024 * 1024
STDERR_LIMIT = 64 * 1024
def run(argv: list[str], cwd: str, *, deadline: float,
        stdout_limit: int = STDOUT_LIMIT) -> tuple[int, bytes, bytes]:
    """Only `git` is ever run (no Python child: the regression check is
    in-process). Popen(argv, cwd=cwd, stdin=DEVNULL,
    stdout=PIPE, stderr=PIPE, start_new_session=True, env = SAFE_ENV) where
    SAFE_ENV is built from an allowlist, never by subtracting from
    os.environ (d3s-3 and its class: inherited `GIT_LITERAL_PATHSPECS`,
    `GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE`, `GIT_OBJECT_DIRECTORY`,
    `GIT_CONFIG_PARAMETERS`, `GIT_CONFIG_COUNT`/`KEY_n`/`VALUE_n` and the
    like could redirect or fake every observation): `PATH`, `HOME`,
    `TMPDIR` from the parent, plus `LC_ALL=C`, `GIT_CONFIG_NOSYSTEM=1`,
    `GIT_OPTIONAL_LOCKS=0`, `GIT_TERMINAL_PROMPT=0`. Git therefore finds the
    repository from `cwd=repo_root` alone. No global pathspec mode: fixed
    store exclusions use `:(exclude,top)` magic and every repository file
    name passed as a pathspec is written `:(literal)<path>`, as
    dirty_tree.py:272 does. Any `SubprocessError` or `OSError` from Popen
    becomes BudgetError. Controller memory is bounded because every caller
    passes a stdout cap sized to what it parses (64 KiB to 16 MiB).
    One selectors loop drains stdout and stderr in chunks,
    all under the deadline. Kills the process group (os.killpg SIGKILL) and
    raises BudgetError when time.monotonic() passes `deadline` or stdout
    exceeds `stdout_limit`; stderr beyond STDERR_LIMIT is read and
    discarded. Returns (returncode, stdout, stderr[:STDERR_LIMIT]) after the
    child exits. No buffering beyond the caps."""
def git(repo_root: str, *args: str, deadline: float, ok: tuple[int, ...] = (0,)) -> bytes:
    """run(["git", "-c", "core.fsmonitor=false", "-c",
    "core.untrackedCache=false", "-c", "core.hooksPath=/dev/null", "-c",
    "diff.external=", "-c", "diff.relative=false", *args]) (attempt 5
    d2-8: with `diff.relative=true` and a `repo_root` below the toplevel,
    a name-only diff hides every path outside that directory; all diff
    paths in this PRD are toplevel-relative, as `store_roots` expects;
    test `nested_project_sees_outside_change`); a return code outside
    `ok` raises GitError
    carrying stderr. Every `git diff` this PRD runs also passes
    `--no-ext-diff --no-textconv`, so repository or global config cannot
    run a command or change the text read. Bare-repo-backed projects (git
    dir outside the work tree, found only through `GIT_DIR`) are not
    supported by this PRD: `rev-parse --show-toplevel` from `repo_root`
    fails, every observation raises GitError, and acceptance fails closed
    (recorded in Risks; an explicit recorded git dir is a later change)."""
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
called in-process. `lifecycle._head_commit` (`lifecycle.py:350-358`,
inherited environment) is replaced: `prd.enter` captures `start_commit`
with `bounded.git(repo_root, "rev-parse", "--verify", "HEAD^{commit}",
deadline=monotonic() + 30)` under SAFE_ENV, so the base of the solo diff,
the grants and the docs-only check comes from the same repository as every
later observation (a GitError leaves `start_commit` None, as today, and
`record_stage` then refuses).

Review base across re-entry (attempt 6 d2-2): the first `prd.enter` of a
PRD in the workflow also records `batch.prd_bases[<prd>] = start_commit`
(a map, never reset by a PRD transition, at most 256 entries; `prd.enter`
of a PRD not yet in a full map is refused `bases_full`, remedy operator
reconciliation). A later `prd.enter` of the same PRD (after `prd.stall`
or `prd.park` and a return from hold) sets `work.start_commit` to the
recorded base, and is refused (`base_diverged`, remedy operator
reconciliation) when that base is not an ancestor of HEAD (`git
merge-base --is-ancestor`; attempt 7, a6-d3-3: no merge-base fallback,
which could hide a file present only in the base). A re-entered PRD
(any PRD already in `batch.prd_bases`) always reviews in the full lane:
`prd.enter` sets `work.lane_escalated = {"from": <code lane>, "signal":
"reentry"}` (attempt 7, a6-d3-4: an escalation committed before the
stall is never lost, and no lane memory is kept). Re-entry state
(attempt 7 a7-d2-1..3): `prd.stall` and `prd.park` copy into the PRD's
`batch.prd_bases` entry, in the same commit that clears `work`,
`{"base", "legacy": <work is AP00019 work>, "codex_implemented",
"gate_argv", "verification_required": <any verification row exists>}`;
an AP00019 PRD gets the entry at that point (its base is the recorded
`work.start_commit`, or none, and `legacy: true`). Re-entry restores
those fields: legacy work stays `legacy_work` until PRD 00114,
`codex_implemented` keeps Eve in the roster, `work.gate_argv` stays
bound, and with `verification_required` the docs-only waiver is refused.
Tests `legacy_stall_reentry_stays_legacy`,
`reentry_keeps_codex_participation`,
`reentry_keeps_gate_command_and_waiver_refusal`. So commits the PRD made
before the stall stay inside the diff, the grants and the docs-only
check. A completed PRD's entry is kept (PRD ids are not reused). Tests
`reentry_keeps_pre_stall_production_commit`,
`reentry_at_older_commit_refused`, `reentry_reviews_full_lane`.

### Helper loader

`review.helpers() -> types.SimpleNamespace` imports once, lazily, the
helper modules the way the helpers import each other: it inserts
`Path(__file__).resolve().parents[2] / "scripts"` at `sys.path[0]` (the
helpers use top-level imports, for example `review_evidence.py:14`
`import evidence_shapes`) and calls `importlib.import_module` for
`review_evidence`, `evidence_shapes`, `findings`, `dirty_tree`,
`rework_groups` and `verification` (bound as `scripts_verification`; transitively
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
    bounded git. Verification artifacts, logs and reviewer artifacts must
    live under a store root (the helper itself excuses its own untracked
    files anywhere, `verification.py:76-87`; this controller has no such
    exception): one outside makes the tree unclean and the call is refused
    (`dirty_tree`). Scope (attempt 6 d2-7, d2-9): every git listing in
    this module runs at the git toplevel (`git rev-parse
    --show-toplevel`), never at a nested project root, with `ls-tree
    --full-tree` and toplevel-relative paths, so a sibling product link
    into a nested project's store is seen.
    Unsupported shapes are refused, not handled (attempt 7, user decision
    2026-12-06 "refuse rare cases"; a6-d3-6..8). Over a listing of
    tracked entries (the index here, `ls-tree -r -z --full-tree <commit>`
    in store_only_between), `refused_shape(listing)` names the first of:
    - `submodule_unsupported`: any gitlink (mode 160000) anywhere;
    - `store_link`: any mode-120000 entry under a store root, or whose
      target (`git cat-file -p <blob>`, at most 4096 bytes) is absolute,
      or, resolved against the link's directory and normalized, leaves
      the toplevel, lies under a store root, or is a directory above a
      store root (the toplevel itself included). At most 1024 symlinks
      are read; more is `store_link`.
    This is unconditional (it does not depend on which paths changed), so
    a product link to a store file blocks staging, lane routing and the
    docs-only waiver too, since `record_stage` and `review.close` require
    `observe_tree` clean. This repository has no tracked symlink or
    gitlink (checked 2026-12-06), so nothing here is refused; a later PRD
    may lift a refusal with its own review. Tests
    `product_link_to_store_file_refused`, `absolute_link_refused`,
    `submodule_refused`, `intermediate_store_dir_link_refused`.
    clean = all three hold:
    (1) every record of `git status --porcelain=1 -z --untracked-files=all`
        (_iter_porcelain_z_records, rename sources included) is in
        store_roots (_dirty_path_is_in_store);
    (2) hidden-flag dirt, port of _hidden_flag_edits (:213-235): no entry of
        `git ls-files -v -s -z` (run at the toplevel) outside store_roots has
        tag "S" or a lowercase tag (skip-worktree, assume-unchanged);
    (3) `refused_shape(git ls-files -s -z --full-name)` is None."""
def store_only_between(repo_root: str, old: str, new: str, *, deadline: float) -> bool:
    """old == new, or `git merge-base --is-ancestor old new` exits 0 and
    every path of `git diff --no-ext-diff --no-textconv --name-only
    --no-renames -z old new` is under the STORE_PREFIX store root, and
    `refused_shape` is None for the full tree of `old` AND of `new` (a
    store-only change can then reach no product file through a link, and
    no submodule hides product bytes; attempt 5 d3-7, attempt 6 d2-6,
    attempt 7). Test
    `store_link_removed_between_commits_not_same_code`."""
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
    verification row exists; and (d2-8, attempt 4 d3-8) jobs_settled:
    every non-review job row in workflow.jobs (review.is_review_row is
    False, whatever its role label) has an exit fact and no such row's
    exit native_session_id is in review.reviewer_sessions
    (builders_unsettled, session_conflict); and (attempt 5 d2-5) every
    review row has an exit fact too, so a claimed row of a dropped or
    replaced stage cannot still be running when the PRD completes. The
    freeze (Shared rules) stops new rows after a converged close; this
    predicate catches a row planned before the close and still
    unexited. Test
    `relabelled_job_blocks_completion`: a caller job with role
    "implementor", planned before the close and unexited, blocks the
    accepting close and prd.complete; the same plan after a converged
    close is refused (acceptance_frozen)."""
```

`verification.record` -> `workflow.verification.v1`.

- Payload: `{"artifact": {"path": str, "sha256": hex64}}`, the
  `verification-artifact-v1` JSON `scripts/verification.run_verification`
  wrote.
- Checks: active PRD in phase `build` or `review`; artifact and `log.path`
  read through `read_bounded` (16 MiB, 64 MiB) hash to the declared and the
  artifact's `log.sha256` digests (`artifact_bytes_mismatch`); keys equal
  `_ARTIFACT_KEYS`, `kind == KIND`, `schema_version == 1`, helper field
  types, and (attempt 5 d3-4) `argv` a list of 1 to 64 strings of at most
  4096 UTF-8 bytes each and at most 16 KiB together, so the recorded
  `argv` and every close that copies it stay small (`invalid_artifact`);
  `head_moved` false and `dirty_paths == []`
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
- Proof level (d3s-1, d3s-2; user decision 2026-12-05): every row is
  `"proof": "caller-reported"`. The controller proves the bytes on disk,
  the command constancy, the code identity and the exit/summary
  consistency below; it does not prove that the command ran, and it does not
  re-parse the log (the helper parses only the stdout tail while the log
  interleaves stdout and stderr, `scripts/verification.py:111-143,245-253`,
  so a merged-log parse would disagree with the helper on real runs).
  Proof of the actual run is PRD 00021's controller-run gate (CLI-074),
  which will write rows with `"proof": "controller-run"`. Ownership (user
  decision 2026-12-05): this PRD owns `verification.record`, its rows and
  `workflow.verification.v1`; PRD 00021 extends the operation with the
  `last-verification.json` projection the skills read and with the
  controller-run gate. This PRD does not write `last-verification.json`;
  until 00021 lands, the skills keep the file their own helper writes
  today.
- Outcome (d3-7), first match wins:
  1. `timed_out` -> `"failed"`, `exit_code = 124`; `output_limit_exceeded`
     -> `"failed"`, `exit_code = 125` (the helper writes `exit_code: null`
     for a killed run, `scripts/verification.py:205`, while the AP00012
     `ran` shape needs an integer that is non-zero exactly when failed;
     the row keeps the helper value as `raw_exit_code`).
  2. `exit_code != 0` -> `"failed"`, with or without a summary.
  3. `exit_code == 0` with
     `scripts_verification._reusable_shape(artifact, work.gate_argv)`
     true (`scripts/verification.py:518-544`: green summary and the
     helper's own `reusable` verdict, for a first record at the current
     HEAD too) and the summary found in the log (below) -> `"passed"`.
     Attempt 5 d2-10: the helper sets `reusable: false` when its
     post-run dirt probe fails, with `dirty_paths == []`
     (`scripts/verification.py:270-276`), so `dirty_paths` alone does not
     prove a clean run. Test `failed_dirt_probe_not_passed`.
  4. Any other `exit_code == 0` (no summary, a summary with failures or
     another exit, a run the helper did not mark reusable, or a summary
     the log does not hold) is refused
     (`unproven_green`): the run contradicts itself, and the AP00012 rule
     `exit_code == 0 iff passed` (`review_evidence.py:458`) leaves no
     valid row for it.
- Summary in the log (d2-10, attempt 4 d3-10): the helper parses the last
  `PASS n FAIL n SKIP n EXIT n` line of stdout
  (`scripts/verification.py:33,245-253`) and writes every stdout byte it
  parses into the log (`:132-138`), so the log of a real run holds that
  line. In every non-null `artifact.summary`, each of the four values
  must be an integer in `0..10**9 - 1` (`invalid_artifact`). For row 3
  (the only row that records `"passed"`; a failed row keeps its summary
  as information only), the log bytes already read for the hash must match
  `verification.summary_pattern(summary)`, the bytes regex
  `PASS 0*<passed> FAIL 0*<failed> SKIP 0*<skipped> EXIT 0*<exit_code>(?![0-9])`
  (`re.search`, literal single spaces); no match is `unproven_green`.
  The check is one-sided on purpose: it does not find the last line or
  separate stdout from stderr, so it never disagrees with the helper
  about which line won; it only proves the claimed numbers exist in the
  hashed bytes. Known fail-closed gap: a stderr chunk interleaved inside
  the summary line (the helper reads the pipes in 64 KiB chunks,
  `:127`), or non-ASCII digits, makes a real run fail the search; the
  remedy is a new gate run. Negative fixtures `empty_log_with_summary`
  and `one_byte_log_with_summary` (correctly hashed logs without the
  line); positive fixture `summary_with_interleaved_stderr` (stderr lines
  before and after the summary line).
- Effect: append `{"code_identity": HEAD, "ran_at": artifact.head_sha,
  "reused", "argv", "exit_code", "raw_exit_code", "summary",
  "output_path": log.path, "output_sha256": log.sha256, "outcome",
  "proof": "caller-reported", "revision"}`. Lane `"solo"` with outcome `"failed"` in phase `review`
  also runs `lane.escalate(workflow, "suite_red")`; in phase `build` a red
  row only records (the source fixes red in the build session first,
  `lane-solo.md` step 3); a row that is still the newest and still
  failed when the solo review is staged escalates there
  (`review.record_stage`, solo check).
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
    """Only from lane "solo", or from "fast-track" when
    work.code_lane.lane == "solo" (d2-4), only a SOLO_SIGNALS value:
    work.lane = "full", work.lane_reason = f"escalated:{signal}",
    work.lane_escalated = {"from": <the lane left>, "signal": signal}, review.cycle = 1, review.stage =
    None, review.rework_task_ids = [], review.cap = min(work.rework_cap
    or 2, 8) (d1-q1: the 8-cycle bound holds on every path to full).
    Before the stage is dropped, the exit native_session_id of every
    exited row of that stage is appended to review.reviewer_sessions
    (d1-9), and its unclaimed rows are removed from workflow.jobs."""
```

PRD reads are bounded (d2-1; every site is listed under Shared rules, file
reads): `prd.enter` replaces both whole-file reads (`lifecycle.py:392`
after the backlog rename and `lifecycle.py:446`) with
`bounded.read_bounded(path, 1 MiB)`, before any decode, classification or
move; a larger PRD is refused (`prd_too_large`) and nothing is renamed. The
post-rename check uses the same call. Test `oversized_prd_refused`: a 2 MiB
backlog PRD is refused and stays in `backlog/`.

Work keys captured by `prd.enter` (`_work_metadata` reads the bounded bytes
it already parses): `prd_sha256`, `code_lane` (from
`lane.classify`), `consensus_engine` (frontmatter `consensus_engine` in
`legacy|workflow|shadow`, else `"legacy"`), `doubt_reviewer` (`fable|codex`,
else `"codex"`), `codex_implemented: False`, `stage_seq: 0`. PRD identity
(sha256 of the wip PRD read through `read_bounded`, 1 MiB, equals
`work.prd_sha256`) is rechecked by `review.record_stage`, `review.close`,
`verification.accepted`.

Legacy work (d3-3, v3-10; adoption is PRD 00114). A `work` without
`prd_sha256` (entered by an AP00019 controller) is refused, fail closed,
by `policy.bind`, `verification.record`, `review.record_stage`,
`phase.handoff` rows `tasks_done`, `converged` and `review_required`, and
`prd.complete` (`legacy_work`). Its exits stay `prd.stall` and `prd.park`.
No such work exists in a live store (README.md:328); PRD 00114 adds the
adoption and the recovery transition.

Lane invariant (d3s-7), one predicate used at `policy.bind`,
`(build, tasks_done)` and `review.record_stage`: `lane.valid(work, lane) =
LANE_ORDER[lane] >= LANE_ORDER[floor(work)] and (lane != "fast-track" or
len(work.code_lane.cards) == 1)`. `record_stage` refuses an invalid bound
lane (`lane_invalid`).

`policy.bind` (edited): refused unless `work.phase == "build"`
(`bind_phase`); refused when `LANE_ORDER[lane] < LANE_ORDER[floor(work)]`
(`lane_below_floor`); `"fast-track"` is refused unless
`len(work.code_lane.cards) == 1` (`uncardable`), so a solo classification
cannot be promoted into an empty or multi-card fast-track scope. Sets `review.cap`: full -> `work.rework_cap` or 2;
fast-track and solo -> the lane's `rework_policy.cycle_cap_default`.
`review.cap` is at most 8: a larger frontmatter `rework_cap` is refused at
bind (`rework_cap_too_large`), so one generation holds at most 9 closes
(8 cycles plus one solo close before escalation). The 16-close bound is
not sized to hold two full generations (d1-8): a stage or reopening that
would pass it is refused with `closes_full` (remedy `prd.stall`), fail
closed.

### tasks.py guards

- `task.replace`: refused unless `work.phase == "build"`.
- `task.start`/`finish`/`attempt` in phase `review`: only ids in
  `review.rework_task_ids` (empty from the `(review, rework)` handoff
  until the next `rework` close, so no task fact changes while a stage is
  open).
- Every task operation is refused while `review.frozen(workflow)` (Shared
  rules; this covers phase `done`, where `tasks.py:104-110` today still
  appends attempts).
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
    """work.codex_implemented, or any task attempt with implementor
    "codex" (casefold), or a completed task with no attempts (unknown
    implementor fails toward the larger roster)."""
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
    """Pure seam: result = review_evidence.check_evidence(policy, context,
    evidence); helper = set() if result["ok"] else set(result["defects"])
    (the helper omits "defects" on success, review_evidence.py:22-43);
    return sorted(helper | binding_defects(...)). A valid fixture runs
    through this seam too, not only through the helper."""
def binding_defects(context, evidence, stage_rows, artifact_bytes,
                    forbidden_sessions) -> set[str]:
    """The controller binding defects listed under review.close. Tested on
    its own: the 55 AP00012 fixture cases carry no stage rows or bytes, so
    they run through check_evidence with their own policy and context and
    must reproduce each case's expected outcome; separate cases build stage
    rows, exit facts and bytes for every binding defect."""
def is_review_row(row: dict) -> bool:
    return row["spec"]["job_id"].startswith("review-")
def frozen(workflow: dict) -> bool:
    """Shared rules, freeze after convergence."""
ENVELOPE_LIMIT = 256 * 1024      # canonical bytes of one envelope
ENVELOPE_FINDINGS = 64           # findings in one envelope
ENVELOPE_ARTIFACTS = 32          # artifact rows in one envelope
ENVELOPE_ARTIFACT_BYTES = 24 * 1024 * 1024  # file bytes behind them
ROSTER_MAX = 6                   # roster jobs in one stage (policy: 5)
FINDING_LIMIT = 3072             # canonical bytes of one finding row
DEFERRALS_MAX = 1024             # rows in batch.review_deferrals
def envelope_of(evidence: dict, result_id: str) -> dict:
    """The one canonical per-attempt record (attempt 4 d3-2). Exactly
    {"result": <the reviewer_results row with that result_id>,
     "findings": [<findings rows with that result_id>, by finding_id],
     "rubric_verdicts": [<rubric_verdicts rows with that result_id>, by
                         (namespace, rule_id)],
     "artifacts": [<artifacts rows with that result_id>, by artifact_id]}.
    Severity, verdicts and artifact hashes are inside it, so its digest
    binds them; the reviewer_result row alone holds only ids
    (review-evidence-v1.json:90-121)."""
def envelope_sha256(envelope: dict) -> str:
    return evidence_shapes.digest(envelope)
def exhausted(policy, stage: dict, jobs: list[dict]) -> set[str]:
    """Roster jobs J of the stage whose rows all have an exit fact with
    outcome failed or unavailable and for which allowed_attempts over
    those rows is empty. Controller rows only."""
def record_stage(workflow, payload, repo_root, *, owner, deadline) -> tuple[dict, dict]: ...
def after_exit(workflow, job_id, payload, policy, repo_root, *, deadline) -> dict: ...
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
- Preconditions: phase `review`; `work.lane` bound (`lane_unbound`) and
  `lane.valid(work, work.lane)` (`lane_invalid`);
  PRD identity (`prd_changed`);
  `work.start_commit` set; `observe_tree` clean (`dirty_tree`); no pending
  custody for `work.prd`; `len(review.closes) < 16`; no closed stage for the
  current round `(generation, work.lane, cycle)` (d3-15, `cycle_closed`: a round has at
  most one closed stage; after a `rework` close the next stage needs
  `phase.handoff (review, rework)`, which raises the cycle); when
  `review.cycle > 1`, the last close has outcome `rework` for `cycle - 1`
  and every `rework_task_ids` task is completed; no terminal close
  (`cap_pause`, `cap_unjudged`, `cap_critical`, `park_required`,
  `reviewer_unavailable`, `rework_overflow`); coordinator (v3-9), evaluated
  against the EFFECTIVE lane, meaning the lane after the solo diff check
  below (so a solo PRD that escalates here is checked as `full`): when the
  effective lane's policy has `fresh_coordinator_review: true`, `owner` must be
  present with a non-null `native_session_id` different from a non-null
  `work.build_coordinator` (`coordinator_not_fresh`, `coordinator_unknown`),
  and also (attempt 7 a7-d2-4, source `phase-review.md:4-9`: a fresh
  session after rework) different from the `stage.coordinator` session
  of every earlier stage of this PRD entry, kept as
  `review.coordinator_sessions` (sorted, at most `review.cap + 1`
  entries; test `cycle_two_same_coordinator_refused`, also through a
  new lease with the same native session),
  and the stage binds `stage.coordinator = {"actor_id", "lease_epoch",
  "native_session_id"}` of that owner; and (d2-7) the authenticated
  request actor (`protocol.py:292-315`) must be that owner actor with the
  current `lease_epoch` (`coordinator_not_caller`), so an operator actor
  cannot stage while a fresh owner lease sits unused; `review.close` on
  such a stage applies the same caller check. Test
  `operator_cannot_stage_for_fresh_owner`; an open
  stage for this cycle is replaced only while none of its rows is claimed,
  and its unclaimed rows are removed from `workflow.jobs` in the same
  commit; capacity is reserved for every legal retry: the stage is refused
  (`jobs_full`) unless `len(workflow.jobs) + sum over roster jobs J of
  max_attempts(J) <= 256` (the `workflow-v1.json` maxItems), where
  `max_attempts(J) = (reviewer_retry_limit + 1) * |primary adapters ∪
  fallback adapters of J's binding|`; so `after_exit` never needs a row past
  256. The reservation is held, not checked once (d3s-10):
  `review.reserved_jobs(workflow)` = for the open, unclosed stage, the sum
  over roster jobs J of `max_attempts(J) - len(stage.jobs[J])` (0 with no
  open stage). Every other job append (`job.plan` with caller specs and
  task-derived specs) is refused (`jobs_full`) unless `len(workflow.jobs) +
  new rows + reserved_jobs(workflow) <= 256`; `after_exit` consumes its own
  reservation. `job.plan` applies this bound, and
  `task.replace` refuses task ids starting with `review-` (task-derived job
  ids reuse task ids, `protocol.py:402`).
- Deferral reservation (attempt 4 d3-5), checked after the roster is
  resolved: a roster of more than `ROSTER_MAX` jobs is refused
  (`roster_too_large`; the close budgets under `review.after_exit`
  check 2 are sized for it); the stage is refused (`deferrals_full`) unless
  `len(batch.review_deferrals) + ENVELOPE_FINDINGS * len(roster) + 2 <=
  DEFERRALS_MAX`. One close retains at most that many rows: a roster job
  has at most one completed attempt (a retry is planned only after
  `failed` or `unavailable`), a completed attempt holds at most 64
  findings, a finding attributed to an unsuccessful attempt is a defect
  (`unsuccessful_result_mismatch`, helper attribution), and there are two
  synthetic items. Only `review.close`
  appends to the list, so a close of this stage always has room. A
  refused stage has reviewed nothing, so nothing is lost; the PRD leaves
  through `prd.stall` or `prd.park`. Session rows the same way
  (`sessions_full`): refused unless `len(review.reviewer_sessions) + sum
  over roster jobs J of max_attempts(J) <= 512`; one stage adds at most
  one session per row. Byte and receipt headroom
  (`capacity_low`): the stage is also refused unless the state this
  operation commits is at most `actors.NORMAL_STATE_LIMIT - 4 MiB` as
  `actors.admit` encodes it (`actors.py:329-331`) and holds at most
  `4094 - 256` receipts. The rows of one close are at most 386 * 4 KiB
  (`ENVELOPE_FINDINGS * ROSTER_MAX + 2`; a6-d1-5),
  so an ordinary review (at most 20 job rows, two requests each) closes
  inside that headroom. The kernel limit itself (`actors.admit`) stays
  the last backstop for every operation; a caller that burns the
  headroom between staging and close is the operator, who can also stall
  without closing (Risks).
- Solo diff check first (computed before the coordinator precondition
  above): `work.code_lane.lane == "solo"` and `work.lane != "full"` (d2-4:
  a solo-classified one-card PRD bound to fast-track is checked too) and
  a signal -> effective lane `full`. The signal is
  `lane.diff_signal(repo_root, work.start_commit)` when non-None, else
  `"suite_red"` when `verification.current_row(workflow)` exists with
  outcome `"failed"` (attempt 5 d2-11: a suite that stays red goes to
  the full lane, `lane-solo.md:92-94,128`; without this a red build row
  became one synthetic `high` and a solo rework). Tests
  `solo_promoted_to_fast_track_escalates`,
  `red_build_row_escalates_solo_at_staging`. When the coordinator precondition then
  passes for `full`, `lane.escalate` and the `full` stage commit together
  and `stage.coordinator` is bound. When it fails, the operation commits
  only `lane.escalate` (an accepted, partial effect, result `{"escalated":
  true, "staged": false, "refused": "coordinator_not_fresh"}`) and plans no
  stage, so a fresh owner stages the full review. Test
  `solo_escalation_needs_fresh_coordinator`: solo PRD, diff with an
  unnamed path, owner session equal to `work.build_coordinator` -> lane
  becomes `full`, no stage, and a later stage by the same owner is refused
  `coordinator_not_fresh`.
- `work.stage_seq += 1`; `seq = work.stage_seq`.
- Context (the ten keys `evidence_shapes.context_valid` accepts, all
  computed here): `lane`; `review_pass` = `"delta"` iff `cycle > 1` and the
  lane has `delta_reviewer_jobs`, else `"initial"`; `execution_profile`
  (must be a policy profile); `consensus_engine = work.consensus_engine`;
  `policy_digest`; `source_bindings` = `{"prd_sha256", "base_sha": B,
  "head_sha": HEAD, "tree_sha": TREE, "scope": {"kind":
  "prd", "refs": [work.prd[:5]]}` for full and solo, `{"kind": "card",
  "refs": work.code_lane.cards}` for fast-track,
  `"allowed_input_manifest_sha256": allowed_inputs.manifest_sha256,
  "prior_evidence_sha256": <last close evidence_sha256 for delta, else
  None>}`; `resolved_roster`, `excluded_jobs`; `allowed_inputs`;
  `session_identities = {"builder_session_refs": sorted(payload refs ∪
  exit native_session_id of every non-review job row - {None}),
  "independent_contexts_required": lane.independent_contexts}`.
- Review base `B` (d2-5, AP00012 contract
  `00012-autopilot-package-contract-v1-design.md:516-521`): for
  `review_pass == "initial"`, `B = work.start_commit`; for `"delta"`, `B`
  = the `head_sha` of the last close of this generation and lane (the
  reviewed head the rework started from). Test `delta_base_is_prior_head`
  with distinct entry, initial-review and rework commits.
- Input grants (d3-4), `inputs_insufficient`: for every roster job J,
  `per_job[J]` contains `prd:docs/dev/project-management/prds/wip/<work.prd>`;
  when `"diff"` is not in J's `input_exclusions`, also
  `diff:<B>..<HEAD>`; for fast-track, `card:<ref>` for every
  card ref; for `review_pass == "delta"` and when `"sibling-findings"`
  is not in J's `input_exclusions`, also
  `sibling-findings:<prior_evidence_sha256>`, which names the retained
  rework rows of that close in `batch.review_deferrals` (attempt 7,
  a6-d3-1: the delta reviewer must see the findings it verifies,
  `skills/fast-track/SKILL.md:566-572`; the blind job excludes the kind,
  so it never gets them). Test `delta_reviewer_gets_prior_findings`.
  No extra grants (attempt 6 d2-4): `per_job[J]` must EQUAL
  that computed set (`grant_not_allowed`), because the helper checks only
  a ref's kind prefix and manifest membership
  (`review_evidence.py:140-158`), so a second `prd:` ref could hand a
  blind reviewer an earlier review file. Test
  `blind_second_prd_ref_refused`.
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
  "required_jobs": [str], "escalated": bool, "staged": true}`; the
  escalate-only result above carries `"staged": false` and no stage keys.

`review.after_exit(workflow, job_id, payload, policy, repo_root, *,
deadline)` (d3-5), for a row of the open stage, only when
`job.record_exit` changed the row. The row is attempt `n` of roster job
`J`.

A review row that is no longer part of the open stage (its stage was
dropped by `lane.escalate` or replaced while the row was claimed) can
still exit: the exit fact is stored, a non-null `native_session_id` is
appended to `review.reviewer_sessions`, any `envelope` is ignored and
nothing is planned. So that session stays forbidden for later stages.
Test `orphan_reviewer_session_forbidden`.

- Exit fact, stored exactly as submitted (so the kernel's
  identical-replay rule, `jobs.py:99-102`, is unchanged): `{"outcome":
  clean|findings|failed|unavailable, "provider": str, "adapter": str,
  "native_session_id": str|None, "reason": str|None, "envelope_sha256":
  hex64|None}`. The outcome set is AP00012's
  (`review-evidence-v1.json:119`); there is no `invalid` outcome and the
  controller never rewrites what the claimant reported (attempt 4 d3-3).
  `(provider, adapter)` must be in `allowed_attempts(...)` computed over
  the earlier rows of J (`adapter_not_allowed`); else the exit is refused.
- Completed exit (`clean` or `findings`; attempt 4 d3-2): the payload
  carries `"envelope"`, the per-attempt record `envelope_of` defines, and
  the exit fact carries its digest. The envelope is checked and not
  stored; its digest is stored. The exit is refused (`invalid_envelope`,
  nothing committed) unless all of these hold:
  1. `envelope_sha256(envelope) == exit_fact.envelope_sha256`;
     `native_session_id` is non-null; `reason` is null. The envelope is
     in canonical form: exactly the four keys, its three lists sorted as
     `envelope_of` sorts them, so the digest taken here equals the digest
     `review.close` recomputes from the evidence. Test
     `unsorted_envelope_refused`.
  2. Size: the canonical envelope (`actors.canonical`) is at most
     `ENVELOPE_LIMIT` bytes; at most `ENVELOPE_FINDINGS` findings; every
     finding row at most `FINDING_LIMIT` canonical bytes; every `file`,
     `title` and `task_ref` at most 512 UTF-8 bytes; every `finding_id`
     and `artifact_id` at most 128; at most `ENVELOPE_ARTIFACTS`
     artifact rows, whose files total at most `ENVELOPE_ARTIFACT_BYTES`
     (check 5). The close budget is the sum of these per-envelope
     budgets (attempt 5 d2-4): a stage holds at most `ROSTER_MAX` jobs
     (`roster_too_large` at `review.record_stage`) with one completed
     attempt each, so reviewer rows need at most 192 of the 256
     evidence artifacts and 144 MiB of the 256 MiB `ReadBudget`; the
     rows the close caller adds (`result_id` null: the verification
     log, at most 64 MiB, and the shared review file) are limited to
     64 artifacts and are the caller's to trim. So exits that were each
     accepted can always be closed together. Test
     `max_envelopes_close_with_critical`. These bounds also make the
     deferral row bound and the grouping cost below hold, and six
     envelopes (`ROSTER_MAX`; a6-d1-5) at the limit fit the 2 MiB request of `review.close`
     (`protocol.py:15`).
  3. Shape and attribution, by the AP00012 helper on a wrapped record
     `W = {"schema_version": 1, "lane", "review_pass", "policy_binding":
     {"policy_digest", "execution_profile"}, "source_bindings",
     "reviewer_results": [envelope.result], "artifacts":
     envelope.artifacts, "findings": envelope.findings, "groups": [],
     "rubric_verdicts": envelope.rubric_verdicts, "verification":
     {"status": "not-applicable", "reason": "exit"}}`, the first four
     values taken from the stage context: `evidence_shapes.evidence_valid
     (W)` holds, and `review_evidence.duplicate_defects(W)`,
     `attribution_defects(W)`, `input_session_defects(policy, context, W,
     lane)` and `rubric_output_defects(policy, W, lane) -
     {"missing_required_artifact"}` are all empty (that one defect is
     about the whole record, not one attempt). So J's required rubric set
     is complete and a `reviewer-output` artifact exists
     (`review_evidence.py:391-409`).
  4. Identity: `result.result_id == job_id` (the row's own id, unique
     in the workflow), and every `finding_id` and `artifact_id` of the
     envelope starts with `job_id + "/"`. The controller owns the id
     namespace, so isolated reviewers, who cannot coordinate ids, can
     never collide in the merged record (`duplicate_defects`,
     `review_evidence.py:217-232`), and no reviewer id can equal a
     synthetic id (`verification`, `doubt-unmet`). Row ids the close
     caller chooses (group ids, the verification-log artifact id) are
     bound by no digest, so a collision there is the caller's to rename.
     Test
     `same_local_ids_from_two_reviewers_close`: Alice and Blake both
     use the local name `F1`; both exits are accepted and the close
     succeeds; an unprefixed id is refused at exit.
     `result.job_ref == J`; `result.attempt == n`;
     `result.role_id` is J's role in `policy.reviewer_jobs`;
     `result.outcome`, `provider` and `adapter` equal the exit fact;
     `result.native_session_ref == exit_fact.native_session_id`, and
     (attempt 7, a6-d3-9) that non-null session is not the exit session
     of any other review row of this PRD's workflow, failed attempts and
     other jobs included (`session_reused`; the helper groups sessions by
     job only, `review_evidence.py:430-445`); a replay of the same row is
     unchanged and not compared. A claimant with a reused session records
     the attempt `failed` with reason `session_reused`, as for
     `invalid_output`. Test `retry_reusing_failed_attempt_session_refused`;
     `result.source_binding_digest == evidence_shapes.digest
     (context.source_bindings)`; every finding, verdict and artifact row
     of the envelope carries `result.result_id`; `set(result.artifact_ids)`
     equals the envelope's artifact ids; `set(result.received_input_refs)
     == set(per_job[J])` (d3-4).
  5. Bytes: every envelope artifact, read through `read_bounded` under
     the operation's `ReadBudget`, hashes to its `sha256`; the files
     total at most `ENVELOPE_ARTIFACT_BYTES`; and every artifact of kind
     `reviewer-output` is non-empty (attempt 5 d2-12: an empty output
     file has a valid digest, and the source treats empty reviewer
     output as a failed attempt, `lane-solo.md:153-163`; whether
     non-empty output is well-formed stays the claimant's report,
     `invalid_output` above). Test `empty_reviewer_output_refused`.
     Recorded limit (attempt 5 d3-8, user decision 2026-12-06): the
     controller ships no adapter output parser, so a non-empty but
     malformed solo output (for example one newline) is accepted as the
     claimant reports it, where the source would parse it and fail the
     attempt (`lane-solo.md:152-165`). This is `claimant-reported` like
     reviewer origin; AP00016's job credentials and a packaged parser are
     the remedy, not this PRD.
- Invalid output (d2-11, attempt 4 d3-3): a claimant whose output fails
  these checks cannot record a completed exit; it records the attempt as
  `failed` with reason `invalid_output`. That is an ordinary failed
  attempt, so the policy's retry applies
  (`review-policy-v1.json:465-467`: solo retries once) and the evidence
  row for it is a valid AP00012 `failed` result. Test
  `solo_invalid_output_retries_then_escalates`: refused completed exit,
  `failed` exit, retry row planned, second failure, close `escalated`.
  Tests `invalid_then_clean_closes` and `unavailable_then_clean_closes`
  run through public `review.close`.
- Unsuccessful exit (`failed` or `unavailable`): no `envelope` key,
  `envelope_sha256` null, `reason` non-empty; `native_session_id` may be
  null.
- On `failed` or `unavailable`, when `allowed_attempts` over the history
  including this row is non-empty, plan the next attempt row
  (`depends_on` = this row). The next attempt may use any listed pair, so
  native Alice after an unavailable `review-fanout-workflow` is planned
  exactly when AP00012 allows it. An identical replay plans nothing.

`review.close` -> `workflow.reviews.v1`.

- Payload: `{"evidence": <review-evidence-v1 record>, "rework_group_ids":
  [str], "rework_tasks": [{"group_id", "id", "subject"}],
  "deferred_finding_ids": [str], "dismissed": [{"finding_id", "reason"}]}`.
- No separate exhaustion close (attempt 4 d3-6). `X = exhausted(policy,
  stage, workflow.jobs)`. An exhausted job changes two things only: which
  helper defect check 2 tolerates, and the outcome rows that name `X`.
  The findings the other reviewers returned are validated, judged and
  retained like any others; a missing lens is never waived (`converged`
  needs `X` empty).
- Checks, in order:
  1. An open stage for the current round `(generation, lane, cycle)`; PRD identity;
     `observe_tree` clean with `HEAD == stage head`.
  2. Evidence: `check_staged_evidence(...)` must return `[]`, except that
     with `X` non-empty the helper defect `required_job_failed` is
     tolerated (`review_evidence.py:320-324` reports it for exactly this
     case), and `missing_required_artifact` too when no roster job has a
     completed row. Binding defects are never tolerated:
     `attempt_history_mismatch` (results of J are exactly one per row of
     `stage.jobs[J]`, attempts `1..n`); `reviewer_not_finished` (a row
     without an exit fact, so a planned retry blocks the close);
     `result_not_bound` (attempt 4 d3-2: for a completed row,
     `envelope_sha256(envelope_of(evidence, result_id))` differs from the
     row's exit `envelope_sha256`; the envelope holds the result, its
     findings with their severity, its verdicts and its artifact hashes,
     so this one comparison binds them all and covers outcome, provider,
     adapter, session and finding coverage for completed rows);
     `unsuccessful_result_mismatch` (attempt 4 d3-3: for a `failed` or
     `unavailable` row, the result's `result_id` is not the row's job id,
     its `outcome`, `provider`, `adapter`, `native_session_ref` or
     `reason` differs from the exit fact, or its `finding_ids` is not
     empty; no digest is compared for these rows, and
     verdict or artifact rows attributed to them carry no acceptance
     weight because the helper reads only the highest completed attempt,
     `review_evidence.py:391-396`);
     `session_forbidden` (d3-16: a session in the forbidden set known AT
     CLOSE, meaning the staged list plus the exit `native_session_id` of
     every non-review job row in `workflow.jobs` now, so an exit recorded
     after staging still counts; `owner.native_session_id`;
     `work.build_coordinator`; every session in `work.build_sessions`
     (attempt 7, a6-d3-2: an earlier build owner cannot report as a
     reviewer; test `earlier_build_owner_as_blake_refused`); or
     `review.reviewer_sessions` of earlier
     stages of this PRD); `coordinator_changed` (v3-9: when the stage bound
     `stage.coordinator`, the current owner's `actor_id`, `lease_epoch` and
     `native_session_id` must equal it; a lease change after staging needs a
     new stage, which replaces the open one only while none of its rows is
     claimed, else the remedy is `prd.stall`); `builders_unsettled` (v3-8,
     attempt 5 d2-5, accepting outcomes only: every job row in
     `workflow.jobs` must have an exit fact, non-review rows and review
     rows of dropped or replaced stages alike; an orphaned reviewer
     therefore reports its session, which joins
     `review.reviewer_sessions`, before any accepting close, and
     `session_forbidden` compares against it whatever the exit order;
     test `live_orphan_blocks_accepting_close`);
     `artifact_bytes_mismatch` (every evidence
     artifact read through `read_bounded` under the operation's
     `ReadBudget`). Tests `changed_severity_refused`,
     `changed_verdict_refused` and `changed_artifact_hash_refused` each
     alter one envelope part between exit and close.
  3. Verification `G` = `evidence.verification` (d3-8): either `ran` and
     matching `row = current_row(workflow)`, which must have `code_identity
     == stage head`: `G.argv == row.argv`, `G.exit_code ==
     row.exit_code`, `G.code_identity == row.code_identity`, `G.outcome ==
     row.outcome`, and the evidence artifact named by
     `G.output_artifact_id` has kind `verification-log` and `sha256 ==
     row.output_sha256` (`verification_not_bound`); or `not-applicable`
     with reason in the lane's `verification_not_applicable_reasons`,
     allowed only when `workflow.verification` holds no row for this PRD
     and every path of `git diff --no-ext-diff --no-textconv --no-relative
     --name-only --no-renames -z work.start_commit HEAD` is under a store
     root, or (attempt 7, a6-d3-5: known documentation location only)
     is a toplevel-relative path under `docs/` that ends in `.md` or
     `.rst`. Nothing else is exempt: not a shipped `SKILL.md` or
     reference (runtime procedure), not a root `README.md`, not `.txt`
     (a build input, `tools/autopilot/requirements-test.txt`). Tests
     `requirements_txt_change_needs_verification`,
     `skill_md_change_needs_verification`.
  4. Dispositions (attempt 4 d3-4). `dismissed` and
     `deferred_finding_ids` name two disjoint sets of findings of
     `evidence.findings`, medium or low only (`disposition_invalid`); on a
     solo `initial` close a medium finding whose file is in
     `work.code_lane.named_paths` may be neither dismissed nor deferred
     (attempt 7 a7-d2-9, source `lane-solo.md:209-228`: one fix and a
     delta; test `solo_in_scope_medium_requires_rework`, while an
     out-of-scope medium may be deferred). `U`,
     the unresolved findings, is every other finding. `U` is derived,
     never submitted, so a critical or high finding always has a legal
     place on every outcome. `R = U` plus the synthetic items below. The
     outcome is computed from `R` and `X` by the table below BEFORE any
     grouping (d2-2).
     When the table says `rework`, the controller decides overflow from
     its own numbers, never from the payload (attempt 5 d2-7): it
     computes the groups itself (below) and `required` = the number of
     groups, plus one when `G` failed, plus one for the `doubt-unmet`
     item. With more than 64 distinct non-critical file keys in `U`, or
     `len(workflow.tasks) + required > 256` (the tasks maxItems), the
     final outcome is the terminal `rework_overflow` (no tasks are
     added; exit through `prd.stall`); otherwise it is `rework`.
     Only when the final outcome is `rework`: the groups of
     `evidence.groups` named by `rework_group_ids` must partition `U`,
     and `rework_tasks` has one row per group, plus one with `group_id:
     "verification"` when `G` failed and one with `group_id: "doubt"`
     for the `doubt-unmet` item; ids unique, new, and not starting with
     `review-`. For every other final outcome, `rework_overflow`
     included, `rework_group_ids` and `rework_tasks` must be empty
     (`grouping_mismatch`), and the outcome's own effect disposes of `U`
     (Effects). So every state has exactly one legal payload shape. Test
     `task_overflow_closes_with_empty_rework_fields` (256 tasks, one
     group).
     Grouping is the controller's, not the caller's: it runs the
     packaged `rework_groups.group` (`rework_groups.py:102`, pure) over
     `U`, mapped as severity critical/high/medium/low ->
     🔴/🟠/🟡/⚪ and a null `file` -> `"N/A"`, and the set of finding-id sets
     of the payload's rework groups must equal the set the helper returns
     (`grouping_mismatch`): each critical finding alone, at most four
     non-critical groups. Input bound (d1-2): `file`, `title` and
     `task_ref` are at most 512 UTF-8 bytes because exit check 2 refused
     longer ones, so `rework_groups.file_key` (`_LINE_SUFFIX`,
     `rework_groups.py:24`, loop at `:30-39`, quadratic over a whitespace
     run) costs well under a millisecond per key. Test
     `long_finding_field_refused`: an exit whose finding `file` is 20,000
     spaces plus `x` is refused. Grouping budget (v3-13): the helper's `_cap`
     scans every pair per merge (`rework_groups.py:54-98`), so the
     controller calls it only when `U` has at most 64
     distinct non-critical file keys (`rework_groups.file_key`); with more,
     the outcome is `rework_overflow` without grouping, as above (at
     most 64 keys means at most about 60 merges of at most 2016 pairs each,
     a few hundred thousand comparisons).
- Derived: `session_mode = "loop"` iff `owner.mode == "supervised"`, else
  `"interactive"`. Synthetic items, each a finding row `{"finding_id",
  "result_id": None, "severity", "title", "file": None, "task_ref": None,
  "evidence": <the title>}`: `verification` (`high`, title
  `verification_failed`) when `G` failed; `doubt-unmet` (`critical`, title
  `doubt_constraint_unmet`) when the doubt constraint is unmet, meaning
  all three hold: the lane's `rework_policy.escalation_rules` hold the
  signal `doubt_constraint_unmet` (`review-policy-v1.json:198-200`, the
  full lane), `codex_present(workflow)`, and `eve` is in `X`. This is the
  source's "constraint UNMET" case, where neither Eve nor her fallback
  produced output (`skills/review-work-completion/SKILL.md:410`); Eve's
  fallback adapter is part of her profile binding, so `allowed_attempts`
  has offered it before she counts as exhausted.
- No regression judgment in this PRD (v3-1..v3-4, v3-12 moved to PRD
  00114): a full-lane loop review at the cap with a non-empty,
  non-critical `R` ends `cap_unjudged`, a terminal stall, where the source
  would defer the findings when none regressed. This fails toward the
  stall the source itself takes on an indeterminate regression
  (`cap_check.py:7-8`). No git blame, no `cap_check` import or child.
  A roster that omits the doubt job is a roster defect
  (`missing_required_job`) that `check_evidence` refuses.
- No tail sweep in this PRD (deliberate deviation, attempt 5 d1-2). After
  a converged review the source turns the medium and low tail into work
  tasks and finalizes without another review
  (`skills/run-autopilot/references/phase-review.md:191-205`; source-map
  row BEH-377, `tools/autopilot/source-map.json:55645-55672`, today
  `delivery_prd: "00020"`). Here a `converged` close accepts
  no rework tasks and the freeze stops task and job changes, so that tail
  has one legal place: `deferred_finding_ids` (or `dismissed`), retained
  in `batch.review_deferrals`. A commit after acceptance revokes it
  (`verification.accepted`), which is the stricter result: no code
  changes after the last review. The obligation moves with the row
  (attempt 5 d2-13): the reseal task sets BEH-377 to `delivery_prd:
  "00114"`, and PRD 00114 (the controller review follow-up that already
  takes the cap regression rows) gains the feature "Tail sweep": tasks
  created by the converged close, a freeze exemption for those task
  ids, and an acceptance rule for their commits. Row OPT-031 (the
  `--default-tier` option of the sweep's call, `:27543-27571`) stays
  with AP00016. Pinned in `review_policy_equivalence` as a deviation.
- Outcome (`c = review.cycle`, `K = review.cap`, severe = critical or high,
  first match wins, lane = `stage.lane`):

  | lane | condition | outcome |
  |---|---|---|
  | solo | `X` non-empty | `escalated` (`review_failed`) |
  | solo | initial, a critical finding | `escalated` (`critical_finding`) |
  | solo | initial, a severe finding outside `work.code_lane.named_paths` | `escalated` (`high_unresolved`) |
  | solo | delta, severe in `R` | `escalated` (`high_unresolved`) |
  | any | `X` empty and `R` empty | `converged` |
  | full, fast-track | `X` non-empty, no critical in `R` | `reviewer_unavailable` |
  | full | `c < K` | `rework` |
  | full | interactive | `cap_pause` |
  | full | critical in `R` | `cap_critical` |
  | full | otherwise (loop, no critical) | `cap_unjudged` (PRD 00114 adds the regression split) |
  | fast-track | initial | `rework` |
  | fast-track | delta, severe in `R` | `park_required` |
  | fast-track | delta | `converged` (`R` deferred) |
  | solo | initial | `rework` |
  | solo | delta | `converged` (`R` deferred) |

  `converged` also requires no pending custody for `work.prd`.
  Delta convergence needs a complete initial roster (attempt 6 d2-1): a
  `delta` close (fast-track or solo) may end `converged` only when the
  `initial` close of the same generation and lane had `X` empty (every
  initial roster job, the blind one included, produced a completed
  result). Otherwise the delta close ends `park_required` (fast-track)
  or `escalated` (`review_failed`, solo), so a lens the delta roster
  omits can never be skipped by exhausting it first. Test
  `exhausted_blind_initial_blocks_delta_convergence`.
  Exhaustion in this table (attempt 4 d3-6, d3-7): with a critical item
  in `R` (a sibling reviewer's finding or `doubt-unmet`) an exhausted
  roster is judged like a complete one, so below the cap the PRD reworks
  and the next cycle stages the full roster again; at the cap a loop
  session opens custody (`cap_critical`) and an interactive session
  pauses (`cap_pause`), as the source routes both
  (`skills/run-autopilot/references/phase-review.md:59,66,170`; policy
  signals `critical_unresolved_at_cap` and
  `high_unresolved_at_cap_interactive`, `review-policy-v1.json:172-181`).
  Without a critical item the close is `reviewer_unavailable` (policy
  rule `reviewer_failed_after_retry -> mark_unavailable`), which accepts
  nothing. Tests: `sibling_critical_with_exhausted_reviewer_at_cap`
  (loop: custody; interactive: `cap_pause`),
  `doubt_exhausted_at_cap_loop` (custody holds `doubt-unmet` and the
  sibling findings), `doubt_exhausted_at_cap_interactive` (`cap_pause`),
  `doubt_exhausted_below_cap` (`rework` with the `doubt` task),
  `exhausted_without_critical` (`reviewer_unavailable`, findings
  retained).
- Effects, one commit: `stage.closed = True`; append to `review.closes`
  `{"seq", "revision", "generation", "cycle", "lane", "outcome", "proof":
  "claimant-reported", "evidence_sha256", "context_sha256",
  "prd_sha256", "head_sha", "tree_sha", "verification_revision": <row
  revision, or None for not-applicable>, "results": [{"job_ref",
  "attempt", "outcome", "native_session_ref"}], "custody_op_id"}`; append
  every non-null result session not already listed to
  `review.reviewer_sessions`.
- Retention (one rule for every outcome; attempt 4 d3-4, d3-5, d3-6):
  the close appends to `batch.review_deferrals` one row per retained
  finding: the `deferred_finding_ids` findings (disposition `deferred`),
  and every item of `R`, synthetic items included (disposition = the
  close outcome), on EVERY outcome, `rework` included (attempt 5 d2-6:
  the PRD keeps "deferred and unresolved findings durably in workflow
  state", `prds/wip/00020-...-v1.md:33`, and a fresh rework worker must
  find its findings in the snapshot, since the envelope is not stored).
  So every outcome keeps every finding that was not dismissed, critical
  ones included, and the source rule "preserve every unresolved finding
  before the stall"
  (`e960ef1:skills/run-autopilot/references/phase-review.md:59`) holds
  after the stall resets review history, also for a stall in the middle
  of rework. Row: `{"deferral_id":
  f"{prd_stem}-r{revision}-d{i}", "prd", "close_seq", "close_revision":
  revision, "disposition": {"outcome", "task_id"}, "finding": <the whole
  finding row>}`; `task_id` is the rework task of the finding's group on
  a `rework` close (the `verification` and `doubt` tasks for the
  synthetic items) and None otherwise, so the assignment of every
  finding to its task is in state. Superseded rework rows: the same
  commit first removes the rows that an earlier `rework` close of this
  entry appended for its rework tasks, meaning rows whose own
  disposition outcome is `rework` (never a `deferred` row of the same
  close) and whose `(prd, close_revision)` equals a row of the current
  `review.closes` with outcome `rework` and the same `generation` and
  `lane` as the stage now closing (each close row stores its
  `revision`; after a lane escalation the earlier lane's rework rows
  stay, because no review of that lane judged them), and only when the
  stage now closing has `X` empty (attempt 6 d2-3: every roster job
  produced a completed result; an exhaustion close such as
  `reviewer_unavailable` judged nothing, so it removes nothing; test
  `unavailable_close_keeps_rework_findings`); those findings were reworked and the
  review now closing has judged the result, and what it still finds is
  retained as its own rows. `review.closes` is reset by a stall, so the
  rows of a stalled entry are never removed. This is the only removal
  from the list in this PRD; it never raises the row count the
  reservation assumed. Test `rework_findings_in_snapshot_and_superseded`
  (rework close, snapshot holds findings with task ids; next close
  removes them; stall in between keeps them). `i` counts from 0 within
  this close (d3s-5: `revision` is the
  revision this close commits, unique for the life of the workflow, so a
  re-entered PRD whose `stage_seq` restarted cannot reuse an id). The
  finding is stored whole, never cut: exit check 2 bounds it to
  `FINDING_LIMIT`, so one row is at most 4 KiB canonical and 1024 rows
  stay far below the 14 MiB state admit limit (`actors.py:23`). The list
  is batch-level (d3-11): never reset by a PRD transition and shortened
  only by the superseded-rework rule above; moving rows to the deferred
  ledger is PRD 00116.
  Capacity was reserved at `review.record_stage`, so this append cannot
  fail for row count; there is no `deferrals_full` close refusal. Test
  `full_deferrals_cannot_drop_custody`: with the list filled to the
  reservation limit, staging is refused and no review runs; one row
  below it, an at-cap close with one critical and one high opens custody
  and retains both.
- Outcome effects, same commit: `rework` -> pending task rows `{"id",
  "subject", "status": "pending", "depends_on": [], "attempts": []}` and
  `review.rework_task_ids`; `cap_critical` -> `custody.open_entry`;
  `escalated` -> `lane.escalate`, with the deferral ids of this close
  stored in `work.lane_escalated.finding_refs` (d2-9), so the first full
  stage's coordinator can read the findings that triggered it and they
  survive a later stall. Test `escalation_keeps_findings`; test
  `critical_closes_on_every_path`: one critical finding closes through
  solo escalation, full-lane `cap_critical` and interactive `cap_pause`
  with empty rework fields. After a terminal outcome the only exits
  are `prd.stall` (sites `cap_pause`, `cap_unjudged`, `cap_critical`,
  `fast_track_blocked`, `reviewer_unavailable`, `rework_overflow`) or
  `prd.park`.
- Custody record (internal; discharge is PRD 00116). `custody.open_entry`
  appends to `workflow["custody"]` (default `[]`) `{"op_id":
  f"{prd_stem}-r{revision}-custody", "prd", "site": "cap_critical",
  "commit_range": "<start_commit>..<stage head>", "branch": <git
  symbolic-ref --short -q HEAD, or None>, "cycle", "close_seq": <this
  close's seq>, "close_revision": revision, "follow_up": None,
  "discharge": None}`. The row holds no finding copies: its findings are
  the `batch.review_deferrals` rows with the same `prd` and
  `close_revision` (critical and other), so the row has a fixed small
  size. `custody.pending(workflow, prd)`
  is every row with `discharge` None. Rows are never removed in this PRD.
  Capacity is reserved at admission, not checked at close (d2-2): a PRD
  can open at most one pending row (`cap_critical` is terminal and pending
  custody refuses that PRD's re-entry), so `prd.enter` is refused
  (`custody_full`) while `len(workflow.custody) >= 63`, and every admitted
  PRD keeps one free slot of the 64-row bound (`len(custody)` counts all
  rows, discharged or not, because none is removed in this PRD). A
  `cap_critical` close therefore always has room; there is no
  `custody_full` close outcome. A critical finding at the cap also takes
  precedence over the grouping and task-capacity limits: the outcome table
  is evaluated before the grouping call, and only the outcome `rework`
  runs grouping or can become `rework_overflow`, so a critical finding
  that a loop session closes at the cap can never become a plain stall
  without a custody row. Test
  `custody_survives_stall`: an at-cap critical close with more than 64
  non-critical file keys opens custody, and after `prd.stall` the PRD is
  refused by `prd.enter` (`custody_pending`).
  Pending custody refuses that PRD's `converged` close and handoff,
  `prd.complete` and `prd.enter`; the host keeps refusing the push.
- Result: `{"cycle", "outcome", "task_ids": [str], "custody_op_id":
  str|None}`.

### lifecycle.py edits (d3-8)

- `TransitionRow.effect(workflow, repo_root, deadline, owner)` (the one
  signature used everywhere in this doc; v3-9: `lifecycle.phase_complete`
  passes `state["owner"]` from the same transaction's state, `schema.py:417-420`).
- `("build", "tasks_done")` additionally requires `work.lane` bound and
  `lane.valid(work, work.lane)` (legacy work is refused), so no PRD
  reaches review with an unbound or invalid lane. It also records
  `work.build_coordinator = owner.native_session_id` (None without an
  owner) for the fresh-coordinator rule in `review.record_stage`.
- Build sessions (attempt 6 d2-5): every committed workflow operation
  (reducer or saga) while `work.phase == "build"` adds the current
  owner's non-null `native_session_id` to `work.build_sessions` (a set
  kept as a sorted list, at most 64 entries; a 65th distinct session
  sets `work.build_sessions_overflow = true` instead). The
  fresh-coordinator rule in `review.record_stage` then refuses an owner
  whose session is in `work.build_sessions` (`coordinator_not_fresh`),
  and refuses every stage while `build_sessions_overflow` is set
  (`coordinator_unknown`, remedy `prd.stall`), so a build coordinator
  that released the lease before `tasks_done` and reacquired it cannot
  coordinate the review. `work.build_coordinator` stays (it is in this
  set). Test `build_owner_returns_after_handoff_refused` (A builds,
  releases, B runs `tasks_done`, A reacquires and stages).
- `("done", "more_prds")` is refused whenever `work` is active
  (`work_active`; v3-11 and dispatch 2: today it resets the still-active
  PRD and drops its tasks, jobs and builder exits, `lifecycle.py:57-68,112`,
  and `apply` already requires active work, `lifecycle.py:125-126`, so
  the row can only ever do that). An active PRD leaves only through
  `prd.complete`, `prd.stall` or `prd.park`; the next PRD starts with
  `prd.enter`. The row stays in `TRANSITIONS` for contract stability.
- Revoked acceptance before handoff (dispatch 2): in phase `review`, when
  the current round's close is `converged` but `verification.accepted`
  returns a rule (a commit landed between close and handoff),
  `review.record_stage` opens a new generation itself (generation += 1,
  cycle = 1; closes, sessions and `start_commit` kept), the same reset as
  `review_required`, so the PRD is reviewed again instead of stranded.
- `("review", "rework")`: the last close is `rework` for the current
  round `(generation, lane, cycle)` and every `rework_task_ids` task is completed; then
  `cycle += 1`, `stage = None`, `rework_task_ids = []`.
- `("review", "converged")`: `verification.accepted(...)` is None; then
  `_converged`.
- `("done", "review_required")` -> `review`: allowed only when
  `"review" in work.completed_phases` (a `done` reached through review,
  including the AP00019 converged bypass; a `done` reached by `(build,
  drained)` never qualifies, so the `tasks_done` guard cannot be skipped,
  d3s-8) and `accepted` returns a rule; removes `"review"` from `completed_phases`; sets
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
    which returns the seal `{"close_seq", "prd_sha256", "head_sha",
    "request_digest"}` (the digest of the request being served, passed in
    by `lifecycle.complete`) when
    `accepted(...)` is None, else raises `PreconditionError` with the rule
    (deferrals stay in the batch; PRD 00116 may later require them
    drained).
  - Fresh path: `_run_saga_body` calls `admit(state)` after
    `_check_fresh`, on the same state read, and stores the seal in the
    operation descriptor as a new optional key `"seal"` (`_OPERATION_KEYS`
    gains it; stall, park and defer keep `"seal": null`).
  - Resume path (pending complete marker; v3-7): the saga first locates
    the staged file with the existing `_Move.locate` (`files.py:137-141`).
    In `wip/` only: `admit` runs again (it reads `wip/`) and its seal must
    equal the stored seal, then the rename proceeds. Already in `done/`
    (the rename landed before the crash, the case
    `test_controller_recovery.py:367-377` builds): `admit` is not run;
    the post-rename check below verifies the file against the stored seal
    and bookkeeping finishes. In both or neither: `RecoveryRequiredError`,
    as today.
  - Post-rename check, on BOTH the fresh and the resumed path (d3s-4):
    after the rename has landed and before the commit step
    (`_bookkeeping`), the controller checks sha256 of `done/<prd>`
    (through `read_bounded`) equals `seal.prd_sha256` and
    `same_code(seal.head_sha)`. Any mismatch, and any complete marker
    without a seal, raises `RecoveryRequiredError` (operator reconciles; no
    live store has unsealed markers today).
  - Public resume through `main.py apply` (d3s-4): the complete saga's
    operation id is the request's `request_id` (the same
    `operation_id_factory` `run_saga` uses for stall, park and defer,
    `protocol.py:454-455`). `protocol.proven_replay` admits a stale
    `prd.complete` request in two cases: a pending complete marker whose op
    id equals the request_id (resume), or `batch.last_complete` with
    `op_id == request_id` (committed before its receipt). The complete
    commit step writes `batch.last_complete = {"op_id", "prd",
    "request_digest"}` in the same transaction that clears `work`, so the
    PRD name survives the reset.
    The receipt is written after the saga, by the existing
    `record_receipt` (`protocol.py:470-487`), exactly as for stall, park
    and defer. It is NOT stored in the commit step (attempt 5 d2-1, d2-2:
    the follow-up fix of attempt 4's d2-12 did that, and a crash before
    the marker was cleared then made a retry return the cached receipt
    with the marker still pending, `protocol.py:302-309`, and the receipt
    needed capacity after the rename; both are gone with this revert).
    d2-12 itself stays a recorded limit: `batch.last_complete` proves
    only the most recent completion, so a completion whose receipt was
    never recorded cannot be replayed after a later PRD completes; the
    retry gets `rejected_evidence` while `batch.completed_prds` shows
    the PRD done. A receipt that cannot be recorded for capacity leaves
    the state consistent (marker cleared, PRD done) and the retry path
    open.
    Request binding (attempt 5 d2-3): the seal and `batch.last_complete`
    both carry `"request_digest"`, the digest `record_receipt` stores
    (`actors.digest(actors.canonical(request))`, which covers the actor
    id). A resume or a committed replay is admitted only when the
    request's digest equals the stored one (`invalid_request`
    otherwise, as for a receipt, `protocol.py:306-307`), so another
    actor reusing the request id cannot take over the completion or
    its receipt. Test `foreign_actor_cannot_resume_completion`.
    Receipt shape (dispatch 2): `apply_unlocked` adds `"replayed": true` to
    a replayed saga result before storing the receipt
    (`protocol.py:521-524`), and the runtime validator accepts only known
    result keys (`schema.py:220-236,263-283`). The `prd.complete` result
    branch of `schema._workflow_result` is extended to accept `{"prd"}`
    and `{"prd", "replayed": bool}`. In `workflow-v1.json` (v3-6) no such
    branch exists: a stored receipt's `result` leads to `core_result`
    (`workflow-v1.json:932-943,1054-1079`). The contract adds
    `$defs/workflow_result`, an `anyOf` (d2-13: not `oneOf`, because
    several operations return the same shape, for example `job.claim` and
    `job.record_exit`, and three task operations, `protocol.py:339-342,
    363-372`, and `oneOf` would reject a receipt that matches two equal
    branches) of one closed object per distinct result shape, each shape
    listed once, covering every workflow operation result this controller
    stores (the existing AP00019 saga and
    reducer results, the `prd.complete` shapes above, and the new
    `review.*` and `verification.record` results). The edit is made in
    `$defs/response`, which both a live response and a stored receipt
    reach (`receipt.response -> core_response -> response`,
    `workflow-v1.json:1054-1079`): its `properties.result` and the
    `then.result` of its `ok` branch (`:954-963,997-1001`) both become
    `anyOf: [core_result, workflow_result]` (plus null in `properties`,
    as today). So the public response schema takes the union too; its
    keys, error codes and `retryable` rule do not change. An export
    test validates a state holding every kind of receipt against the
    exported schema. So a fresh call, a resumed
    call and a committed replay all store a valid receipt and a second
    identical retry returns it.
    `lifecycle.complete` checks the cached receipt, then these two replay
    cases, BEFORE `require_recovery_idle` and the active-work check: a
    resume calls `files.complete_prd` with the marker's PRD and no
    `expected_revision`; a committed replay returns `{"prd":
    last_complete.prd}` without running the saga. Each crash boundary is
    tested through `main.py apply`. Mechanics: `lifecycle._replay` is split
    into (a) the receipt lookup, (b) the two complete replay cases, (c) the
    existing `expected_revision` check (`lifecycle.py:310-311`), in that
    order. The pending-marker match for complete reads the PRD from the
    marker's operation, not from the request payload (the `prd.complete`
    payload is `{}`, so `files.pending_request`, which reads
    `payload["prd"]`, `files.py:382`, is not used for it). `_pending`
    accepts an operation whose keys are `_OPERATION_KEYS` with or without
    `seal`; a complete operation without `seal` is refused as above.
  - `lifecycle.complete` is the only protocol caller (`lifecycle.py:504`);
    the existing tests that call `files.complete_prd` directly pass an
    `admit` built from a real converged close.
- `enter` refuses a candidate with pending custody and captures the work
  keys above.
- `prd.stall` with site `cap_critical` requires a pending custody row for
  the PRD whose `op_id` equals the last close's `custody_op_id`.

### Contract, schema, versioning, migration and rollback (d3-1)

- `workflow-v1.json`: `implemented_operations` += `review.record_stage`,
  `review.close`, `verification.record`; `capabilities` +=
  `workflow.reviews.v1`, `workflow.verification.v1`;
  `reserved_operations` keeps `custody.record`, `custody.discharge`,
  `artifact.record`, `records.commit`; `unavailable_capabilities` =
  `["workflow.custody.v1", "workflow.records.v1", "workflow.waves.v1"]`;
  the stored-receipt `workflow_result` union (above); one `$defs/<op>_payload`
  and one `request/allOf` entry per operation; operation enum and bundle
  `maxItems` updated; state `$defs` drop `cap const 2` and add the optional
  keys; the response schema changes only in its `result` union (above;
  `retryable` stays `false` for every new refusal, d3-18).
- `fixtures-v1.json`: one valid and one invalid request per operation, plus
  a scenario per named acceptance case.
- Versioning: `protocol_major` stays 1; clients discover behavior through
  capabilities. `SCHEMA_VERSION` stays 1: every new key is optional.
- Migration: none for data. Old (AP00019) work is refused for review
  (`legacy_work`) and can leave through `prd.stall` or `prd.park`; PRD
  00114 adds adoption. No live store exists (README.md:328).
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
5. Reviewers run isolated; each exit records provider, adapter, session
   and, for a completed attempt, the digest of its checked envelope; the
   controller plans allowed retries.
6. `review.close` validates and commits one outcome with its effects;
   deferrals land in `batch.review_deferrals` (drained by PRD 00116).
7. `rework` -> rework tasks -> `phase.handoff (review, rework)`;
   `converged` -> `phase.handoff (review, converged)` -> `prd.complete`
   (both run `verification.accepted`); `cap_critical` -> pending custody
   row -> `prd.stall site cap_critical` (discharge is PRD 00116); other
   terminal outcomes -> `prd.stall` with their site.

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
- `scripts/cap_check.py`: not used in this PRD (regression is PRD 00114).
- `scripts/rework_groups.py` `group` (`:102`, pure): the controller runs it
  to check the caller's rework grouping.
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
  `scripts/custody.py` (writes legacy marker files); `review_close.py`
  (callers build the close payload with it).

## Alternatives considered

1. Smallest diff: accept a caller-built context in `review.close` and gate
   `converged` on `check_evidence` alone. Rejected: the caller would choose
   lane, roster, identity and sessions, which the PRD forbids.
2. Re-implement the AP00012 checks in the controller. Rejected: duplicated
   rules drift and the fixtures would test only one copy.
3. Chosen: the controller computes context and facts, plans jobs and
   attempts, derives outcomes, and reuses the AP00012/AP00013 pure functions
   unchanged; process-running helpers are never called, and their git
   decisions are ported over `bounded.git`. The extra size buys the PRD's
   guarantees.

Scope split (user decision 2026-12-05, after three failed design runs):
keep the core here and move custody discharge plus the deferral drain
(PRD 00116) and the cap regression check plus legacy adoption (PRD 00114).
Alternatives weighed by the user: plan from the larger design carrying
its open items as tasks (overrides the design gate), or a fourth full
attempt (the last three found 18, 30 and 30 serious items). The core fails
closed where the moved parts would judge: `cap_unjudged`, `legacy_work`,
pending custody without discharge, deferrals kept in state.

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

Fast-track with two cards routes full: per-card stages would need a card
key on rounds, closes and acceptance; routing to full reviews more, never
less, and keeps one scope per stage.

Fresh coordinator via a bound owner lease: the policy asks for a review
coordinator distinct from the build coordinator; the only coordinator
identity the controller records today is the owner lease
(`owner.py:55`), so the build coordinator is taken at `tasks_done` and the
review coordinator is bound at staging and rechecked at close.

## Open items for planning (attempt 7, user decision 2026-12-06)

The user chose "plan, one task per item" after the seventh review. Each
item below becomes one plan task with the named test; the fix is the
rule stated here, and it binds like the rest of this design.

- a7-d2-5 one commit per decision: `review.record_stage`,
  `review.close` and `verification.record` resolve HEAD once
  (`rev-parse --verify HEAD^{commit}`), derive its tree from that sha,
  and pass the sha to every diff, lane and waiver check; the stage-head
  comparison uses that sha. Test `head_moves_between_checks_refused`.
- a7-d2-6 every patch read for lane signals passes `--no-color
  --no-ext-diff --no-textconv --no-relative`, and SAFE_ENV sets
  `GIT_CONFIG_NOSYSTEM=1` and `GIT_CONFIG_GLOBAL=/dev/null`; a changed
  non-document file whose patch cannot be read escalates. Test
  `color_ui_always_still_escalates`.
- a7-d2-7 SAFE_ENV sets `GIT_NO_REPLACE_OBJECTS=1` for every controller
  git call, and `same_code` also compares the current tree with
  `close.tree_sha`. Test `replace_ref_cannot_keep_acceptance`.
- a7-d2-8 `refused_shape` also refuses a product link whose target has
  an intermediate component that is a symlink in the work tree
  (`os.lstat` per component under the toplevel, tracked or not). Test
  `ignored_dir_link_into_store_refused`.
- a7-d1-1 `after_exit` checks every exit with a non-null session, any
  outcome, against the forbidden set known at exit (`session_reused`,
  `session_forbidden`); a claimant records such a failure with a null
  session. Tests `failed_exit_with_reused_session_refused_then_null_session_closes`,
  `reviewer_reporting_build_session_refused_at_exit`.
- a7-d1-2 owner sessions are recorded in `work.build_sessions` in every
  phase of the entry (rework included). Test
  `rework_coordinator_as_delta_reviewer_refused`.
- a7-d1-3 the store-link comparison is by path components: equal to,
  under, or an ancestor of a store root. Test
  `link_to_store_root_itself_refused`.
- a7-d1-4 the park replay refusal applies only when a later non-defer
  ledger entry follows the park's entry; keep
  `test_cycle2_replay_pause.py:149-153` and add
  `receiptless_park_replay_refused_after_later_park`; list the change in
  the CHANGELOG.
- a7-d1-5 `prd.complete` removes the PRD's `batch.prd_bases` entry in
  its commit step. Tests `completed_prd_base_removed`,
  `enter_after_256_completions_allowed`.
- a7-d1-6 schema and `workflow-v1.json` gain `batch.prd_bases` (map,
  max 256, entry shape above), `work.build_sessions` (max 64),
  `work.build_sessions_overflow`, `review.coordinator_sessions`, and the
  `reentry` escalation signal; the AP00019 rollback test covers them.
- a7-d1-7 `refused_shape` reads link targets with one `git cat-file
  --batch` call per listing (stdout cap 1024 * 4 KiB).
- a7-d1-q1 the `build_sessions_overflow` refusal applies in every lane.
  Test `solo_stage_refused_on_build_session_overflow`.
- a7-d1-q2 `prd.enter` records a base only when `start_commit` is
  non-null. Test `enter_with_git_failure_records_no_base`.
- a7-d2-10 a PRD basename must match the input-ref grammar
  (`evidence_shapes.py:16`) at `prd.enter` (`prd_name_invalid`). Test
  `prd_name_with_space_refused_at_entry`.

Attempt-6 dispatch-1 items, bound to tasks 2026-12-06 (they stayed only
in the Review log until then):

- a6-d1-1 `review.after_exit` sets `review.stage.critical_exited = true`
  when an accepted exit envelope holds a `critical` finding. `prd.stall`
  with an open stage that has `critical_exited` opens the custody record
  (site `cap_critical`) in the stall commit, at any cycle, so a stall
  cannot drop a critical finding. Test
  `stall_with_exited_critical_at_cap_opens_custody`.
- a6-d1-3 `lifecycle.handoff` checks `phase` and `next_phase` against
  `next_phase()` and runs the transition effect once, inside
  `phase_complete`; the pre-check `apply` call (`lifecycle.py:473`) is
  removed. Test `handoff_runs_transition_effect_once`.
- a6-d1-5 the capacity figures are for `ROSTER_MAX = 6`: 386 rows per
  close and six envelopes per `review.close` request (fixed in place).
- a6-d1-q1 after a converged close, a PRD edit makes the
  revoked-acceptance path fail its `prd_changed` precondition; `prd.stall` is the only
  remedy (fail closed), and the re-entry records the new PRD identity.
  The generation bump runs in `phase.handoff`, before any
  `review.record_stage` check, so the new round has no `cycle_closed` or
  terminal close. Test `prd_edit_after_converged_close_requires_stall`.
- a6-d1-2 and a6-d1-4 are recorded limits under `## Risks & edge cases`.

## Risks & edge cases

- Session proof is claimant-reported until AP00016: mitigated by exited
  jobs, adapter binding, forbidden sessions and hashed artifacts.
  Forbidden reviewer and builder sessions of a stalled entry are not
  carried across the stall into the re-entry (a6-d1-2); a re-entered
  PRD therefore relies on the same claimant-reported limit for them.
- New reducers hold the store's exclusive lock during bounded git and
  read work, up to the 120 s `bounded.py` budget (a6-d1-4). A concurrent
  request gets `revision_conflict`; the client re-reads the state and
  retries, as for any other compare-and-set conflict.
- Verification is caller-reported until PRD 00021 runs the gate (user
  decision 2026-12-05): a caller can supply a green artifact and log for a
  command that did not run. Mitigated by command constancy, code identity
  and exit/summary consistency; every row is labelled so.
- Saga receipt and replay recovery is PRD 00117 (user decision
  2026-12-06; attempt 5 d3-1..d3-3 and d2-12). Recorded limits of this
  PRD, shared with the AP00019 stall, park and defer sagas: (a) with the
  receipt list at its normal limit, `record_receipt` after a committed
  `prd.complete` fails on every retry (`protocol.py:470-486`,
  `actors.py:327-335`); the state stays consistent (PRD done, marker
  cleared) and only the receipt is missing; (b) another operation can
  record a receipt under a pending completion's request id
  (`protocol.py:228-265,302-317`), after which the completion retry
  fails; (c) after an owner release removes the original actor, no
  other actor matches the stored `request_digest`, so a sealed
  completion waits for operator reconciliation (`owner.py:252-281`);
  (d) `batch.last_complete` proves only the most recent completion
  (d2-12). Each fails closed: no saga runs twice and no result changes;
  the cost is a retry that cannot finish until PRD 00117 or the
  operator reconciles. This PRD adds no new saga kind, so it widens none
  of them. (e) (attempt 7, a6-d3-10) the existing receiptless replay of
  a park (`files._replay_committed`, `files.py:557-566`) recomputes
  `systemic_halt` from the CURRENT `parks_consecutive`, so after a later
  park it can return a different flag than the original. This PRD makes
  that path fail closed: `_replay_committed` refuses a receiptless park
  replay (`RecoveryConflictError`, reason `replay_unprovable`, remedy
  operator reconciliation); stall and defer replays, whose result does
  not depend on later state, are unchanged. PRD 00117 stores the
  original flag and lifts the refusal. Test
  `receiptless_park_replay_refused`.
- Fail-closed gaps until the follow-ups land: a full loop review at the
  cap with only non-critical findings stalls (`cap_unjudged`, PRD 00114);
  AP00019 work cannot be reviewed (`legacy_work`, PRD 00114); a
  `cap_critical` PRD stays held with pending custody (PRD 00116);
  `batch.review_deferrals` and `workflow.custody` grow until PRD 00116
  drains them; staging is refused when a worst-case close would pass 1024
  deferral rows (`deferrals_full`) and entry at 63 custody rows
  (`custody_full`), always before a review runs, never at its close.
- Kernel capacity is not this PRD's to guarantee: `actors.admit` refuses
  any reducer commit above 14 MiB or 4094 receipts (AP00018). Staging
  keeps 4 MiB and 256 receipts of headroom so an ordinary review closes;
  a caller that fills that headroom between staging and close gets the
  close refused, the same result as stalling without closing, which the
  operator may always do. Custody exists only for a close the controller
  accepted.
- Custody is opened only by a loop-session `cap_critical` close. An
  interactive session at the cap pauses (`cap_pause`) with every finding
  retained and no custody row, as the source does
  (`phase-review.md:66`); a critical finding below the cap is reworked.
- No tail sweep: the medium and low tail of a converged review is
  deferred, not fixed, until PRD 00114 delivers BEH-377 with a freeze
  exemption (review.close, "No tail sweep").
- The summary search in the log has a fail-closed gap (stderr interleaved
  inside the summary line, non-ASCII digits): such a real green run is
  refused and the gate must run again.
- Not changed here, recorded for a follow-up: `lifecycle.evaluate`
  (`lifecycle.py:234-244`, AP00019 eligibility commands) has a 30-second
  timeout and no output cap, and `scope._git_path` (`scope.py:29-41`,
  AP00085) runs git with a timeout outside `bounded.run`. Neither is on
  an operation this PRD adds; both belong to PRD selection.
- Full and fast-track reviews need an owner lease at `tasks_done` and at
  staging (fresh-coordinator rule); a build without an owner cannot reach
  an accepted full review (`coordinator_unknown`).
- Bare-repo-backed projects (git dir found only through `GIT_DIR`) fail
  closed: every git observation refuses. A recorded explicit git dir is a
  later change (AP00016 integration).
- Behavior changes under unchanged v1 capability names (`policy.bind`
  build-only, `converged` needs a close, `job.plan` namespace, `job.claim`
  dependencies, exit-fact keys, `more_prds` refused while work is active)
  are breaking; they are listed in `plugins/autopilot/CHANGELOG.md` and the
  contract's `runtime_validation` text. Nothing is deployed (README.md:328).
- `gemini_cli` is observed in the controller's own environment; a host that
  runs reviewers elsewhere may differ until AP00016 host capabilities.
- Semantic correctness of findings still needs independent reviewers.
- A claimed job whose claimant dies blocks the stage; remedy `prd.stall`
  and re-entry. The same holds for a claimed reviewer row of a dropped
  or replaced stage: it must exit before any accepting close.
- `batch.last_complete` proves only the most recent completion
  (attempt 4 d2-12, recorded): a completion whose receipt was lost
  cannot be replayed after a later PRD completes; the state itself is
  consistent.
- A tracked symlink under the store makes the tree unclean (fail closed).
- Rollback should also archive a pre-upgrade PRD bucket, basename and hash
  inventory with the private directory; PRD buckets are tracked in git, so
  `git log -- docs/dev/project-management/prds/` is the fallback.
- Next likely changes: PRD 00116 (custody operations, drain), PRD 00114
  (regression, adoption), AP00016 credentials (tighten
  `check_staged_evidence`), PRD 00111 registry, PRD 00112 waves (reads
  acceptance through `verification.accepted`).

## Test strategy outline

- Phase 0 (`test_controller_review.py`, `review_policy_equivalence`):
  source lane table at both pins, transition rows, cap branches, solo
  signals, frozen as fixtures; each deliberate deviation (`cap_unjudged`,
  multi-card full, withheld `accept`, terminal `reviewer_unavailable`, no
  tail sweep) pinned with its reason. Interactive and loop cap cases are pinned
  separately: interactive at the cap is `cap_pause` for every `R`, a
  critical or `doubt-unmet` item included, as in the source.
- `test_controller_review.py`: `full_roster`, `fast_track_complete_roster`,
  `solo_requires_review`, `clean_review_results`, `cap_two`,
  `no_review_bypass` (converged handoff without close, second close in one
  round, second stage after a rework close in the same cycle,
  `prd.complete` in review, `task.replace` in review, mid-review
  `policy.bind`, later failed verification revokes acceptance, PRD edited
  after close, `more_prds` on an active PRD), rework13 xfail passing, Eve
  via one predicate, Carl excluded with observed value, per-adapter retry
  (native Alice after unavailable fanout; no fallback attempt for blake),
  reviewer session reused across stages refused, non-review job exit after
  staging refused as reviewer, accepting close refused with an unexited
  non-review job (`relabelled_job_blocks_completion`), coordinator equal
  to the build coordinator refused, lease change
  after staging refused at close, exit with wrong `received_input_refs`
  refused, controller
  grouping (merged critical pair and five groups refused, 65 file keys ->
  `rework_overflow`), envelope binding (`changed_severity_refused`,
  `changed_verdict_refused`, `changed_artifact_hash_refused`,
  `invalid_then_clean_closes`, `unavailable_then_clean_closes`,
  `solo_invalid_output_retries_then_escalates`,
  `long_finding_field_refused`, `unsorted_envelope_refused`,
  `same_local_ids_from_two_reviewers_close`,
  `orphan_reviewer_session_forbidden`,
  `live_orphan_blocks_accepting_close`,
  `empty_reviewer_output_refused`, `max_envelopes_close_with_critical`,
  `roster_too_large`), retention
  (`rework_findings_in_snapshot_and_superseded`,
  `task_overflow_closes_with_empty_rework_fields`), solo staging
  (`red_build_row_escalates_solo_at_staging`), dispositions
  (`critical_closes_on_every_path`, `escalation_keeps_findings`),
  exhaustion (`sibling_critical_with_exhausted_reviewer_at_cap`,
  `doubt_exhausted_at_cap_loop`, `doubt_exhausted_at_cap_interactive`,
  `doubt_exhausted_below_cap`, `exhausted_without_critical`, exhausted
  solo reviewer with no artifacts escalates), retry capacity at
  256 with a `job.plan` in between, `cap_unjudged` with findings kept in
  the deferrals, `cap_critical` custody row with `close_seq` and
  `close_revision`, `prd.enter` refused
  `custody_full` at 63 rows, `custody_survives_stall`,
  `full_deferrals_cannot_drop_custody`, `capacity_low` staging refusal,
  the freeze (`late_codex_attempt_refused`, `job.plan` after a converged
  close), `no_unbounded_reads`, `prd_enlarged_after_entry_refused`, legacy
  work refused, code change between
  converged close and handoff opens a new generation, `review_required`
  only after review.
- `test_controller_lane.py`: `solo_escalates` (each signal; renamed file;
  security-ish doc path fires, doc prose does not; production change
  escalates with `GIT_LITERAL_PATHSPECS=1` and `GIT_DIR` in the parent),
  bind floor, fast-track with zero or two cards routes full, `rework_cap: 9`
  refused.
- `test_controller_custody.py` (core custody only): a `cap_critical` close
  opens one pending row with `close_seq` and `close_revision`, and its
  findings are the deferral rows of that close; pending
  custody refuses that PRD's converged close, handoff, completion and
  re-entry; `prd.stall site cap_critical` requires the matching row;
  `custody.record` and `custody.discharge` stay reserved and unavailable.
- `test_controller_evidence.py`: `stale_code_rejected`,
  `stale_prd_same_policy_rejected`, `evidence_cannot_choose_context`,
  `blind_input_rejected`, artifact byte mismatch, every row
  `caller-reported`, first record cannot reuse, non-zero exit without
  summary records failed, zero exit without summary refused,
  `empty_log_with_summary` and `one_byte_log_with_summary` refused,
  `summary_with_interleaved_stderr` passes,
  `failed_dirt_probe_not_passed`, `store_symlink_makes_tree_unclean`,
  `nested_project_sees_outside_change`, changed gate
  command, docs-only not-applicable refused after a failed row,
  `bounded.run` kills on deadline and output cap, FIFO and symlink-swap
  artifact paths refused, all 55 AP00012 cases through the helper and a
  valid one through `check_staged_evidence`, rollback archive round trip
  and AP00019 schema fail-closed.
- Completion (`test_controller_review.py` and `test_controller_recovery.py`
  updates): crash at each complete boundary resumed through `main.py
  apply`, including the rename-landed case and a committed completion whose
  receipt was lost; `foreign_actor_cannot_resume_completion`; seal mismatch after a fresh rename refuses before
  bookkeeping; every stored receipt validates against the exported
  `workflow_result` union; budget error on `prd.complete` returns a JSON
  response.
- Phase 2 CLI scenarios through `main.py apply`: `forged_job_identity`,
  `live_reviewer_rejected`, `missing_lens_rejected`; refusal rule on
  stderr with a schema-valid response.
- All roots temporary; git tests use `git init`; no test reads this batch's
  state. Gates: `tests/autopilot` suite, `scripts/validate.py`,
  `test_package.py` and `test_helper_provenance_real.py` against resealed
  bytes (twenty-two source-map rows moved, `behaviors` pin updated).

## Review log

Earlier attempts. Pre-split, split attempts 1 and 2: see the three
archived design files named at the top. Attempt 4 (this file at commit
`b4d4df0`, where its full log lives): three dispatches found 2, 11 and 10
serious items and ended failed with d3-1..d3-10 open. Attempt 5 revised
the design for those ten items before its own review; each is marked
"attempt 4 d3-N" where it is answered.

Carried from attempt 4, recorded and not fixed:
- d1-5 a lease bump strands claimed non-review job rows, so
  `builders_unsettled` can block acceptance; the remedy is `prd.stall`.
- d1-6 `execution_profile` is caller-chosen per stage;
  `implementor_diversity_guard` and `implementor_providers` (AP00012
  design :363-365, :925) are not consumed.
- d1-7 git hardening is partial: `.gitattributes` filter drivers from the
  repository's own config still run on status and diff.
- d1-10 `work.gate_argv` is bound by the first caller record with no
  rebind; PRD 00021 will run that command.
- d1-q2 which rule name do saga-path refusals (`lifecycle.handoff`,
  `lifecycle.complete`) report?
- d1-q3 what `native_session_id` does a native-subagent reviewer report?

Fixed after attempt 4 and first reviewed in attempt 5: d1-3 (source-map
owners, twenty-one rows then), d2-12 (receipt stored in the complete
commit step; reverted in attempt 5, see dispatch 2 below, so d2-12 is a
recorded limit again), d2-13 (`anyOf` of distinct result shapes), d1-8 (close-bound
wording), d1-9 (`lane.escalate` keeps reviewer sessions), d1-q1
(`review.cap` at most 8 on escalation), and the verification ownership
paragraph (user decision 2026-12-05).

Attempt 5 (2026-12-05 and 2026-12-06).

dispatch 1 (claude): cardinal-sin 0, blocker 2, non-blocker 5, question 3

Dispatch 1 blockers, fixed:
- d1-1 isolated reviewers could pick the same finding or artifact id, so
  the merged record failed `duplicate_id` with envelopes that could no
  longer change: the controller owns the id namespace (`result_id` is the
  row's job id, finding and artifact ids carry that prefix).
- d1-2 the freeze removed the source's tail sweep without recording it:
  recorded as a deliberate deviation (review.close, "No tail sweep"),
  pinned in Phase 0 (owner corrected by d2-13 below).

Dispatch 1 non-blockers and questions. Fixed because the fix was one
rule each (unreviewed until dispatch 2): d1-3 `no_unbounded_reads`
matched `StateStore.read()` (exact match and positive control); d1-4
unsorted envelope (canonical form required at exit); d1-5 completion
receipt capacity (moot: the receipt left the commit step in dispatch 2's
fixes); d1-6 exit of an orphaned
review row (session kept forbidden); d1-7 `reviewer_sessions` not
reserved (512, reserved at staging); d1-q1 which schema definition takes
the result union (`$defs/response`); d1-q2 null or omitted `reason`
(all six keys, nullable). Recorded, not fixed:
- d1-q3 the `test_helper_provenance_real.py:251` widening is inert for
  the moved `behaviors` rows; kept because the PRD task names it, and
  the design now says which assertion guards the move.

dispatch 2 (codex): cardinal-sin 0, blocker 13, non-blocker 1, question 0

(Codex's own count line said 12 blockers; its list holds 13. No file
changed during the dispatch: design and PRD sha256 equal before and
after, `git status` unchanged.)

Dispatch 2 blockers, all verified against the code and fixed:
- d2-1 a receipt stored in the complete commit step could strand the
  recovery marker, and d2-2 it needed capacity after the rename: the
  receipt is written after the saga again, as for every other saga
  (lifecycle.py edits). Both came from the post-attempt-4 fix of d2-12.
- d2-3 a pending completion did not identify its request: the seal and
  `batch.last_complete` carry the request digest.
- d2-4 exits accepted one by one could exceed the close budget:
  per-envelope artifact and byte caps, `ROSTER_MAX`.
- d2-5 an orphaned reviewer could still run at an accepting close:
  every job row must have exited (`builders_unsettled`, `accepted`).
- d2-6 a `rework` close kept no findings: every outcome retains them,
  with the task id; superseded rework rows are removed at the next close.
- d2-7 task overflow had no legal payload: the controller decides
  overflow from its own group count.
- d2-8 relative diff output could hide product changes:
  `diff.relative=false` in `bounded.git`.
- d2-9 the store-symlink refusal named in Risks was not specified:
  `observe_tree` refuses tracked symlinks under a store root.
- d2-10 a run the helper marked not reusable could record as passed:
  a passed row needs `_reusable_shape`.
- d2-11 a red build row did not escalate solo at staging: `suite_red`
  signal in the solo check.
- d2-12 an empty reviewer output counted as completed: non-empty check.
- d2-13 the tail-sweep deviation named the wrong source-map row:
  BEH-377 moves to PRD 00114, which gains the feature and its task
  (PRDs 00020 and 00114 edited; twenty-two rows).

Dispatch 2 non-blocker, fixed (one word): d2-14 the scope-file limit
counted characters, not bytes.

dispatch 3 (codex): cardinal-sin 0, blocker 8, non-blocker 0, question 0

Dispatch 3 was a verification pass on the dispatch 2 fixes. It confirmed
d2-1, d2-5, d2-7, d2-8, d2-10, d2-11, d2-13 and d2-14 as correct. No
file changed during the dispatch (sha256 of design and both PRDs equal
before and after). Open after dispatch 3 (the review ends failed):
- d3-1 (d2-2 open) a completed move can lack a receipt for good: with
  the receipt list at its normal limit, `record_receipt` after the saga
  fails on every retry (`protocol.py:470-486`, `actors.py:327-335`).
  Author's note: the stall, park and defer sagas of AP00019 have the
  same property; it is kernel capacity, but the design does not say so.
- d3-2 (d2-3) another operation (`workflow.open`) can record a receipt
  under the pending completion's request id, and the completion retry
  then fails on that receipt (`protocol.py:228-265,302-317`).
- d3-3 (d2-3, new) the request digest strands a pending completion
  after an owner release: the original actor is gone from the registry
  and no other actor matches the digest (`owner.py:252-281`,
  `protocol.py:310-317`). The digest binding needs a rule for who may
  finish a sealed completion after a lease change.
- d3-4 (d2-4) the close request can still pass 2 MiB: five full
  envelopes plus a large recorded `argv` (`protocol.py:15`); `argv` has
  no size bound at `verification.record`.
- d3-5 (d2-6, new) the superseded-rework rule also removed rows a mixed
  close had explicitly deferred. Fixed after the dispatch, unverified:
  only rows with disposition `rework` are removed.
- d3-6 (d2-6, new) a lane escalation during rework let the next close
  remove rework rows whose tasks never finished. Fixed after the
  dispatch, unverified: removal needs the same generation and lane.
- d3-7 (d2-9) verification reuse does not check the OLD commit for
  tracked store symlinks, so removing a store directory link between
  the verified commit and HEAD can break a product link unseen.
- d3-8 (d2-12) a non-empty but malformed solo output (one newline)
  still completes as `clean`; the source parses the output
  (`lane-solo.md:152-165`). Author's note: the controller has no
  adapter output parser; this needs either a packaged pure parser or a
  recorded claimant-reported limit.

No dispatch was weak (every dispatch cited sections or `file:line`).

result: failed (open cardinal sins/blockers)

Sixth attempt (2026-12-06). Review of the revision after the PRD 00117
split.

Dispatch 1 (claude). Confirmed the attempt-6 fixes (d3-4 argv bound,
d3-7 links at both commits, d3-5/d3-6 removal rule) and that limits
(a)-(d) of the PRD 00117 split fail closed. No blockers. Non-blockers
(recorded, not fixed):
- a6-d1-1 a coordinator can `prd.stall` at the cap after a reviewer exit
  that held a critical finding, so no custody row opens and re-entry gets
  a fresh cap; record a stage flag `critical_exited` at `after_exit` and
  force site `cap_critical` with custody on such a stall, or name it a
  PRD 00116 limit (test `stall_with_exited_critical_at_cap_opens_custody`).
- a6-d1-2 forbidden reviewer and builder sessions are lost on stall and
  re-entry (`reset_prd_fields`); keep a bounded per-PRD batch list or
  record it as claimant-reported until AP00016.
- a6-d1-3 `lifecycle.handoff` runs the transition effect twice
  (`lifecycle.py:473` pre-check, `:147-153`), and only the inner run gets
  the new signature; thread one deadline or drop the pre-check effect.
- a6-d1-4 new reducers hold the exclusive lock for up to 120 s of git and
  bounded reads; record expected contention and the client retry rule on
  `revision_conflict`.
- a6-d1-5 capacity arithmetic mixes a roster of 5 with `ROSTER_MAX = 6`;
  restate the figures for 6 (386 rows, six envelopes) or set it to 5.

Dispatch 1 question:
- a6-d1-q1 after a PRD edit following a converged close, the
  revoked-acceptance path hits its own `prd_changed` precondition; is
  `prd.stall` the only remedy, and does the generation bump run before
  the `cycle_closed` and terminal checks?

dispatch 1 (claude): cardinal-sin 0, blocker 0, non-blocker 5, question 1

Dispatch 2 (codex, `-y`; `git status` clean and the design, PRD 00020 and
PRD 00117 sha256 unchanged before and after). Fixed:
- a6-d2-1 a fast-track delta could converge after the blind initial job
  exhausted: delta convergence needs an initial close with `X` empty.
- a6-d2-2 re-entry lost the original review base: `batch.prd_bases`
  keeps the first entry's base across stall and park.
- a6-d2-3 an exhaustion close removed prior rework findings: removal only
  when the closing stage has `X` empty.
- a6-d2-4 extra grants could hand Blake review history: `per_job[J]`
  must equal the computed set (`grant_not_allowed`).
- a6-d2-5 a build coordinator could return as review coordinator:
  `work.build_sessions` records every owner session of the build.
- a6-d2-6 a removed intermediate store directory link: no store-root
  symlink allowed at either commit of `store_only_between`.
- a6-d2-7 nested projects missed sibling links: every listing runs at
  the git toplevel with `--full-tree`.
- a6-d2-8 `.txt` build inputs waived verification: docs-only is `.md` or
  `.rst` outside production, hook, packaging and test paths.
- a6-d2-9 a dirty submodule with `ignore = dirty` kept acceptance:
  `--ignore-submodules=none` and a per-submodule status check.

Dispatch 2 non-blockers (recorded, not fixed):
- a6-d2-10 two reviewers can bind different bytes at one output path;
  give each attempt its own artifact directory.
- a6-d2-11 an empty `argv` element can bind a gate that no review
  evidence can match (`evidence_shapes.py:197-210`); refuse it at the
  first `verification.record`.
- a6-d2-12 the new custody precondition on `prd.stall` can refuse the
  replay of a receiptless `cap_critical` stall after another PRD enters;
  check durable replay proof first (PRD 00117 area).

dispatch 2 (codex): cardinal-sin 0, blocker 9, non-blocker 3, question 0

Dispatch 3 (codex, `-y`, verification pass; `git status` clean and the
three sha256 unchanged). Open blockers (not fixed; attempt failed):
- a6-d3-1 (a6-d2-4) exact grants deny the fast-track delta reviewer the
  prior findings it must verify (`skills/fast-track/SKILL.md:566-572`).
- a6-d3-2 (a6-d2-5) `work.build_sessions` checks only the coordinator;
  an earlier build owner can still report as Blake.
- a6-d3-3 (a6-d2-2) re-entry at an older commit picks the merge base and
  hides a production file present only in the original base.
- a6-d3-4 re-entry loses a committed solo-to-full escalation
  (`files.py:335-337`).
- a6-d3-5 (a6-d2-8) shipped `SKILL.md` files still count as docs-only.
- a6-d3-6 a product symlink to a store file: a committed store-only
  change bypasses escalation and the docs-only waiver.
- a6-d3-7 (a6-d2-7) absolute link targets are compared with relative
  paths (`dirty_tree.py:175-184`, `test_local_paths.py:400-419`).
- a6-d3-8 (a6-d2-9) hidden index flags inside a submodule are not
  checked.
- a6-d3-9 a reviewer retry can reuse the failed attempt's session
  (`review_evidence.py:430-445`).
- a6-d3-10 receiptless park replay recomputes `systemic_halt` from the
  current count, so replay can change the result
  (`files.py:558-566,627-631`); this contradicts the Risks claim that
  limits (a)-(d) never change a result.

dispatch 3 (codex): cardinal-sin 0, blocker 10, non-blocker 0, question 0

No dispatch was weak (every dispatch cited sections or `file:line`).

result: failed (open cardinal sins/blockers)

Seventh attempt (2026-12-06, user option "refuse rare cases").

Dispatch 1 (claude). No blockers. Non-blockers (recorded, not fixed):
- a7-d1-1 the `session_reused` failure the design prescribes still
  carries the session, so the helper's `shared_session_identity`
  (`review_evidence.py:433-445`) blocks the close forever; check every
  exit against the forbidden set at `after_exit` and record such
  failures with a null session.
- a7-d1-2 an owner who coordinated a rework cycle (phase `review`) is
  not in `work.build_sessions`; record owner sessions in every phase.
- a7-d1-3 a link to the store root itself is neither "under" nor
  "above"; compare by components, "equal to, under or ancestor of".
- a7-d1-4 the park replay refusal contradicts
  `test_cycle2_replay_pause.py:149-153` and is wider than needed;
  refuse only when a later non-defer ledger entry follows, and list
  the change in the CHANGELOG.
- a7-d1-5 `batch.prd_bases` is never drained; delete an entry on
  completion.
- a7-d1-6 schema edits omit `batch.prd_bases`, `work.build_sessions`,
  `work.build_sessions_overflow` and the `reentry` signal.
- a7-d1-7 `refused_shape` runs one `git cat-file` per link; use one
  `--batch` call.

Dispatch 1 questions:
- a7-d1-q1 is the `build_sessions_overflow` refusal lane-independent
  (solo has no fresh-coordinator rule)?
- a7-d1-q2 what does re-entry do when the first entry's
  `start_commit` was None?

dispatch 1 (claude): cardinal-sin 0, blocker 0, non-blocker 7, question 2

Dispatch 2 (codex, `-y`; `git status` clean and the three sha256
unchanged). Open blockers (not fixed; the stop rule asks the user first):
- a7-d2-1 an AP00019 PRD that stalls and returns has no
  `batch.prd_bases` entry, so it re-enters as new work and escapes
  `legacy_work`.
- a7-d2-2 re-entry resets `codex_implemented`, so Eve can drop out of
  a full roster for Codex-built work.
- a7-d2-3 re-entry clears `work.gate_argv`, so a stalled PRD can bind a
  different gate command or take the docs-only waiver after a failed
  gate.
- a7-d2-4 the coordinator of cycle 1 can stage and accept cycle 2; the
  source wants a fresh session after rework
  (`phase-review.md:4-9`; a7-d1-2 raised to blocker).
- a7-d2-5 lane routing and the waiver resolve live HEAD separately from
  the stage head; resolve one commit per decision.
- a7-d2-6 the diff scanner needs `--no-color` (and other forced patch
  options), or `color.ui=always` hides solo escalation signals.
- a7-d2-7 `refs/replace` can change the tree a recorded HEAD denotes;
  disable replacements (`GIT_NO_REPLACE_OBJECTS`) or refuse them.
- a7-d2-8 an ignored directory link in the work tree can route a
  tracked product link into the store.
- a7-d2-9 a caller can defer an in-scope medium solo finding and skip
  the required fix and delta (`lane-solo.md:209-228`).

Dispatch 2 non-blocker:
- a7-d2-10 a PRD file name with a space can enter but never gets a
  valid input ref (`evidence_shapes.py:16`).

dispatch 2 (codex): cardinal-sin 0, blocker 9, non-blocker 1, question 0

Dispatch 3 did not run. Stop rule (forwarded by session a4 at the
user's request): edge-case failures go to the user before another
attempt. User decision 2026-12-06: "Plan, one task per item". After the
dispatch, the design fixes a7-d2-1..3 (re-entry record), a7-d2-4 (fresh
coordinator per cycle) and a7-d2-9 (solo in-scope medium) in place, and
`## Open items for planning` binds the rest, each with a task and a
test. These fixes are not re-reviewed; the review rounds of the build
check them in code. The user decision of 2026-12-06 overrides this
attempt's failed result and supersedes the 2026-12-05 refusal of
plan-with-open-items for this narrowed design.

Stop-rule classification of the dispatch 2 blockers:

| item | class | evidence |
|---|---|---|
| a7-d2-1 | contradiction (PRD: legacy work refused) | `files.py:335-337` clears `work` |
| a7-d2-2 | contradiction (policy: Eve on Codex work) | `review-policy-v1.json:485-490` |
| a7-d2-3 | contradiction (PRD: command constancy) | `work.gate_argv` reset on entry |
| a7-d2-4 | contradiction (source: fresh session after rework) | `phase-review.md:4-9` |
| a7-d2-9 | contradiction (source: solo medium fix) | `lane-solo.md:209-228` |
| a7-d2-5 | test can pin it | `head_moves_between_checks_refused` |
| a7-d2-6 | test can pin it | `color_ui_always_still_escalates` |
| a7-d2-7 | test can pin it | `replace_ref_cannot_keep_acceptance` |
| a7-d2-8 | test can pin it | `ignored_dir_link_into_store_refused` |

Plan: 14 tasks in `state.json` (2026-12-06); each open item is named in
its task.

No dispatch was weak (every dispatch cited sections or `file:line`).

result: failed (open cardinal sins/blockers)
