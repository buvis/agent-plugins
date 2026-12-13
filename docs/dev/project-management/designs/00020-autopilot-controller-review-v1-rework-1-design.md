# Rework design: 00020-autopilot-controller-review-v1 (cycle 1)

Source review: docs/dev/project-management/reviews/00020-autopilot-controller-review-v1-review-1.md (head_sha 30d0d1e116ca7da50f95e24f0364d46ac86bdbb7)

## Architecture fit

Prior fix: none - there was no prior rework fix. This is cycle 1, so every
CRITICAL row below was introduced by the PRD's own build phase, not by an
earlier rework.

The three CRITICAL rows land in two layers of the same package:

- `plugins/autopilot/contracts/` - the frozen AP00012 contract pair
  (`review-policy-v1.json`, the normative reference; `review-fixtures-v1.json`,
  the frozen source-equivalence evidence). R3 is a split between them.
- `plugins/autopilot/controller/autopilot_state/` - the controller modules
  `lane.py` (lane classification), `lifecycle.py` (transition effects) and
  `files.py` (the file-moving sagas). R2 is a `lane.py`/`lifecycle.py` contract
  break; R4 is a stale test caller of `files.py`.

Provenance of each CRITICAL, from the cycle-1 diff range
`e3ee56662c309c6342a2d25ac95e74be945a1478..30d0d1e116ca7da50f95e24f0364d46ac86bdbb7`:

- R3 was introduced by task 12, commit `8ad636c`, which flipped the solo lane's
  `fresh_coordinator_review` from `false` to `true` in `review-policy-v1.json`
  and recomputed `policy_digest` (`cfd9fd5aa477a211973cc6449fb31f901ad3fa06e534132a5d141c00295f5afc`
  -> `1b7fe6d6418d72c47320a3c80de0c36681983c7c11e2eeacf31d228ce647e8c2`) without
  re-freezing the fixtures. `review-fixtures-v1.json` still carries `false` and
  the old digest in 112 places.
- R2 was introduced by task 4, which implemented `lane.classify` with an int
  `cards` instead of the design's list, and by the `lifecycle._code_lane`
  adapter that papers over the mismatch.
- R4 was introduced by task 12's new `admit` seal on `files.complete_prd`,
  which did not update `tests/autopilot/test_controller_recovery.py`.

All three are regressions inside this PRD's work range. The suite is red at
head: 356 failed, 2901 passed, 1 skipped, 12 xfailed - itself a PRD
exit-criterion failure.

## Module placement

Edits only; no new files.

| Path | Change |
|------|--------|
| `plugins/autopilot/contracts/review-policy-v1.json` | revert the solo lane's `fresh_coordinator_review` to `false`; restore `policy_digest` `cfd9fd5a…` |
| `tools/autopilot/source-map.json` | revert the policy row's `destination_blob_sha256` to the pre-flip blob |
| `tests/autopilot/test_helper_provenance_real.py` | recompute `OTHER_ASSETS_SHA` for the reverted policy bytes |
| `tests/autopilot/test_controller_rework13_lifecycle_guards.py` | split the guard classes so the fresh-coordinator case runs on the `full` lane |
| `plugins/autopilot/controller/autopilot_state/lane.py` | `classify` returns `cards` as the design's list of card refs |
| `plugins/autopilot/controller/autopilot_state/lifecycle.py` | `_code_lane` stops fabricating `card-N`; `_work_metadata` carries the PRD stem |
| `tests/autopilot/test_controller_lane.py` | update the `classify` call shape and the `cards` expectations |
| `tests/autopilot/test_controller_review.py` | pass the stem in the controller-equivalence call; drop the stale strict xfail |
| `tests/autopilot/test_controller_recovery.py` | git-init `make_project`; add a project-derived seal factory and default it in `run_kind`; add the seal-recheck case |

## Interfaces & contracts

### Entry 1 - the frozen contract pair agrees again

Closes: `| R3 | [2/4] | 🔴 | Phase 0 review_policy_equivalence is broken, with 67 failures in tests/autopilot/test_controller_review.py. The embedded fixture policies "v1" and "v1-alt" in plugins/autopilot/contracts/review-fixtures-v1.json no longer pass policy_valid against the packaged plugins/autopilot/contracts/review-policy-v1.json. The fixture digests are cfd9fd5a... and 1a97019a..., and the packaged digest is 1b7fe6d6.... Every evidence fixture case, including the accepted full-clean case, now returns schema_invalid instead of its expected defect or acceptance. The frozen source-equivalence evidence was never re-frozen after the review-policy repin (git log shows the policy last touched by task 12 commit 8ad636c). | plugins/autopilot/contracts/review-fixtures-v1.json | 1 | BLAKE, CARL |`

`plugins/autopilot/contracts/review-policy-v1.json` is restored to:

```
"procedure": {"lanes": {
  "full":       {..., "fresh_coordinator_review": true},
  "fast-track": {..., "fresh_coordinator_review": true},
  "solo":       {..., "fresh_coordinator_review": false}}}
"policy_digest": "cfd9fd5aa477a211973cc6449fb31f901ad3fa06e534132a5d141c00295f5afc"
```

No other key of that file changes, and `review-fixtures-v1.json` is **not**
edited: the packaged policy is the side that drifted.

**The policy bytes are pinned twice downstream, and both pins revert with
them.** Task 14 re-pinned each one for this flip (commits `9d0a9aa` and
`7857543`), so a revert that touches only the contract file leaves two
provenance tests red:

- `tools/autopilot/source-map.json`, the row whose
  `destination_path` is `plugins/autopilot/contracts/review-policy-v1.json`:
  its `destination_blob_sha256` goes from
  `c56f2268c9be826f5983fa98e41e7047fd40e2c4fbd09bea87399d157dffdd62` back to
  `33035b1bb649e3abac69a847780509fd912feb2f56e794faff181bc481115cd6`.
  `tests/autopilot/test_helper_provenance_real.py:558` asserts the row equals
  `sha256` of the file on disk.
- `tests/autopilot/test_helper_provenance_real.py:95`,
  `OTHER_ASSETS_SHA = "5149f6e010a23f0ad8adaf2204d30479b6dff6ef124848a9d3fa48dcd3e5605d"`:
  recomputed for the reverted bytes.
  `test_helper_provenance_real.py:324` asserts the canonical other-assets digest
  equals it.

Both values are **recomputed from the reverted tree, never pasted**; the
`33035b1b…` value above is the verified expectation (`git show
8ad636c^:plugins/autopilot/contracts/review-policy-v1.json | shasum -a 256`),
not the source of truth.

Authority for `false`: `tests/autopilot/test_contract.py:153` asserts
`self.assertIs(lane["fresh_coordinator_review"], name != "solo")`, and the
design records solo as having no fresh-coordinator rule (a7-d1-q1). The digest
is the sha256 of the policy body with `policy_digest` removed
(`evidence_shapes.root_valid`, `plugins/autopilot/scripts/evidence_shapes.py:371-373`);
it is recomputed from the reverted body, not pasted, and must equal the value
above.

Consequent test change. `evidence_shapes.lanes_valid`
(`plugins/autopilot/scripts/evidence_shapes.py:395`) requires the fixture
lane's flag to equal the packaged reference's, so the revert restores every
fixture case. It also re-disarms the solo fresh-coordinator rule:
`review._coordinator_refusal`
(`plugins/autopilot/controller/autopilot_state/review.py:205-215`) returns
`None` early when the bound lane's flag is `false`. Therefore
`tests/autopilot/test_controller_rework13_lifecycle_guards.py` is split:

```python
class _GuardBase(ReviewStageCLITest):
    """The shared request helpers; holds no test case of its own."""

    def handoff_request(self, phase: str, next_phase: str, outcome: str) -> dict:
        ...  # moved unchanged from BuildGuardTest

    def stage_payload(self) -> dict:
        return self.payload(self.grants(self.stage_roster(), self.lane,
                                        self.entry, self.head()))

    def stage_roster(self) -> list[str]:
        return ["alice"]


class BuildGuardTest(_GuardBase):
    """`tasks_done` needs a bound lane and records the build coordinator."""

    lane = "solo"
    prd_text = PRD_TEXTS["solo"]
    # owns exactly three cases: test_tasks_done_records_the_build_coordinator,
    #   test_tasks_done_refused_while_the_lane_is_unbound,
    #   test_review_required_refused_after_a_drained_done


class FreshCoordinatorGuardTest(_GuardBase):
    """A full-lane build owner cannot stage its own review."""

    lane = "full"
    prd_text = PRD_TEXTS["full"]

    def stage_roster(self) -> list[str]:
        return expected_roster("full", fable=True, codex=True)

    # owns exactly one case: test_build_owner_returns_after_handoff_refused
```

`expected_roster` must be added to the
`from controller_review_support import ...` line
(`tests/autopilot/test_controller_rework13_lifecycle_guards.py:15`); it is not
in scope there today.

`_GuardBase` subclasses `ReviewStageCLITest` directly, so neither guard class
inherits the other's cases: after the split `BuildGuardTest` runs three cases
on the solo lane and `FreshCoordinatorGuardTest` runs one on the full lane,
four in total, the same number as before.
`test_build_owner_returns_after_handoff_refused` moves unchanged into
`FreshCoordinatorGuardTest`; it still asserts the refusal set
`{"coordinator_not_fresh"}`, now on the lane whose policy carries the rule.

The `stage_roster` hook exists because that case does not only assert a
refusal - its last lines stage successfully as `session-review`
(`tests/autopilot/test_controller_rework13_lifecycle_guards.py:188-190`). A
one-job `["alice"]` grant is solo-only: on the `full` lane
`review._check_grants` (`plugins/autopilot/controller/autopilot_state/review.py:283-285`)
raises `grant_not_allowed` unless the grant's job set equals the resolved
roster. `expected_roster` is the existing helper at
`tests/autopilot/controller_review_support.py:98`. Both conditional predicates
are **true** for this case, so both conditional jobs are on the roster:

- `fable=True`: `PRD_TEXTS["full"]` declares `doubt_reviewer: fable`
  (`tests/autopilot/controller_review_close_support.py:21-22`), and
  `record_stage` feeds that value into the `doubt_reviewer_fable` predicate
  (`review.py:369`). `controller_review_close_support.py:97` already passes
  `fable=self.lane == "full"` for the same reason.
- `codex=True`: `review.codex_present` (`review.py:70-78`) returns true for "a
  completed task with no attempts (unknown implementor fails toward the larger
  roster)", which is exactly what `reach_review()` without an `implementor`
  produces (`controller_review_support.py:266-274`).
  `tests/autopilot/test_controller_review.py:741-745` pairs a bare
  `reach_review()` with `expected_roster("full", fable=False, codex=True)`,
  and `:759-763` needs `reach_review(implementor="claude")` to get
  `codex=False`.

The refusal half needs no roster at all -
`_coordinator_refusal` runs at `review.py:357`, before `resolve_roster`
(`review.py:371`) and `_check_grants` (`review.py:376`).

### Entry 2 - `lane.classify` returns real card refs

Closes: `| R2 | [2/4] | 🔴 | lane.classify returns cards as an int count (lane.py:343, lane.py:360). The design (design:643) specifies the list [f"{prd_stem}#card-{i}" ...]. lifecycle._code_lane (lifecycle.py:470) then invents card-N strings with no PRD stem. Those fake refs become card: input grants and the fast-track scope refs in review._check_grants (review.py:277) and review._context (review.py:294). tests/autopilot/test_controller_lane.py:218 pins the int shape, so the lane tests pass while the design contract is broken. Fix: have classify return the design's list and drop the _code_lane adapter. | plugins/autopilot/controller/autopilot_state/lane.py:360 | 4 | ALICE, CARL |`

```python
# plugins/autopilot/controller/autopilot_state/lane.py
def classify(text: str, prd_stem: str) -> dict:
    """The source ordered rules, first match wins, failing toward full; then
    a fast-track without exactly one card becomes full ("uncardable" for
    none, "multi_card" for two). `cards` is the design's list of card refs,
    `[f"{prd_stem}#card-{i}" for i in 1..len(plan_cards(text))]`."""
```

- Return value: `{"lane": str, "reason": str, "named_paths": tuple[str, ...],
  "cards": list[str]}`. `named_paths` **keeps its tuple type** - it is
  `named_paths(text)`'s own return (`lane.py:166`), and five assertions in
  `tests/autopilot/test_controller_lane.py` compare against tuples
  (lines 212, 218, 232, and the two at 238-243).
  `tests/autopilot/test_controller_review.py:213` wraps with `tuple(...)` and
  so does **not** bind the type. Only `cards` changes shape.
- `cards` is built as `[f"{prd_stem}#card-{index}" for index in
  range(1, len(plan_cards(text)) + 1)]`.
- `prd_stem` is the PRD filename minus its `.md` extension, e.g.
  `00020-autopilot-controller-review-v1`. It is a required positional
  parameter: no default, so no call site can silently produce a stem-less ref.
- The internal routing decisions still read the card **count**
  (`len(plan_cards(text))`), so the `uncardable` / `multi_card` reasons are
  unchanged.

```python
# plugins/autopilot/controller/autopilot_state/lifecycle.py
def _code_lane(text: str, prd_stem: str) -> dict:
    """`lane.classify` adapted to the JSON-safe, schema-validated work shape."""
    classified = lane.classify(text, prd_stem)
    return {"lane": classified["lane"], "reason": classified["reason"],
            "named_paths": list(classified["named_paths"]),
            "cards": list(classified["cards"])}
```

`_code_lane` no longer fabricates `card-N`; it passes the stem through and
copies the list. `list(classified["named_paths"])` stays - the tuple still has
to become JSON data.

The stem reaches it through one more frame:

```python
# plugins/autopilot/controller/autopilot_state/lifecycle.py
def _work_metadata(text: str, raw: bytes, repo_root: str, prd_stem: str) -> dict:
```

`_work_metadata` is `_code_lane`'s only caller (`lifecycle.py:473`, call at
`lifecycle.py:488`) and holds no PRD name today. Its own caller,
`lifecycle.enter`, does: the local `prd` from `_select_candidate`
(`lifecycle.py:641`), passed at `lifecycle.py:648`. That call becomes
`_work_metadata(raw.decode("utf-8"), raw, current["repo_root"], Path(prd).stem)`.
`prd` there is already a bare basename (enforced by `files._require_basename`),
so no directory component and no `wip/` prefix can enter a card ref.

`schema.py:476-480`
already validates `cards` as a list of text, and
`lane.valid` (`lane.py:373`) already reads `len(work["code_lane"]["cards"])`,
so neither changes.

Consequent test changes:

- `tests/autopilot/test_controller_lane.py` passes a stem to every
  `lane.classify` call and expects `cards` as the matching list of
  `"<stem>#card-<i>"` refs instead of an int.
- `tests/autopilot/test_controller_review.py:203-214`: the strict
  `xfail(reason="autopilot_state.lane does not exist yet; …")` marker is
  removed - `lane.py` exists - and the call becomes
  `lane.classify(prd(declared, locations, body), PRD_STEM)`, where `PRD_STEM`
  is a **new** module-level constant in that test file,
  `PRD_STEM = "00020-autopilot-controller-review-v1"`. Any stem works: the only
  card assertion there is `len(verdict["cards"]) == cards`
  (`test_controller_review.py:214`). Note that
  `test_controller_review.py:146` calls the *source-pin* module's `classify`
  with `declared` as its second argument and is **not** touched.  Its existing
  assertion `len(verdict["cards"]) == cards` then holds against the list, which
  is what makes the equivalence check real instead of permanently xfailed.

### Entry 3 - the recovery tests seal their own completion

Closes: `| R4 | [2/4] | 🔴 | Five tests in tests/autopilot/test_controller_recovery.py fail with TypeError: complete_prd() missing 1 required keyword-only argument: 'admit'. They cover test_complete_refuses_before_accepted_review and the complete-saga replay and crash-boundary cases. The no_review_bypass acceptance scenario ("direct completion/recovery cannot skip the gate") therefore has no passing test. The test at tests/autopilot/test_controller_recovery.py:110 is stale against the new admit seal in complete_prd. | plugins/autopilot/controller/autopilot_state/files.py:773 | 2 | BLAKE, CARL |`

`files.complete_prd`'s signature is **unchanged** - `admit` stays required and
keyword-only:

```python
def complete_prd(store: StateStore, *, project_root: Path, prd: str,
                 admit: Callable[[dict], dict],
                 prd_root: Path = PRD_ROOT, boundary_hook: BoundaryHook | None = None,
                 operation_id_factory: OperationIdFactory = _new_operation_id,
                 now: TimestampFactory = _utc_now,
                 expected_revision: int | None = None) -> SagaResult:
```

The stale caller is the test helper, and a constant placeholder seal will not
do: the complete saga validates the staged seal against the real tree.
`files._run_move` calls `_check_seal(move, operation["seal"], project)` on every
complete run (`files.py:574-578`), and `_check_seal` (`files.py:548-562`)
demands **both** `sha256(moved bytes) == seal["prd_sha256"]` **and**
`verification.same_code(project, seal["head_sha"])`, raising
`RecoveryRequiredError` otherwise. So the seal must carry the PRD's real digest
and the project's real HEAD, and the project must be a git repo.

Two edits to `tests/autopilot/test_controller_recovery.py`:

```python
def make_project(tmp_path: Path, *, parks: int = 0, phase: str = "build",
                 completed_phases: tuple[str, ...] = ()) -> Project:
    ...  # unchanged body, then, before `return Project(root, store)`:
    (root / ".gitignore").write_text(".autopilot/\n")
    git(root, "init", "-q", "-b", "master")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "project base")
```

`verification.same_code` needs `observe_tree(...).clean` and
`store_only_between(seal["head_sha"], HEAD)`
(`plugins/autopilot/controller/autopilot_state/verification.py:209-220`), and
"clean" means dirty **only** under `verification.STORE_ROOTS`
(`verification.py:24`: `docs/dev/project-management`, `docs/dev/tmp`). Both
conditions then hold: `files.PRD_ROOT` is
`docs/dev/project-management/prds` (`files.py:49`), so the saga's wip->done
rename stays inside a store root, and `.gitignore` keeps the out-of-store
`.autopilot/` directory from making the tree dirty. This is the same shape
`ReviewStageCLITest.setUp` already uses
(`tests/autopilot/controller_review_support.py:225-227`), whose `git` helper
this module imports.

```python
def seal_for(project: Project) -> Callable[[dict], dict]:
    """The `admit` for this project: a stand-in for
    lifecycle._admit_completion's seal (lifecycle.py:750-757). It must be
    invariant under a revision bump, not merely deterministic in `state`: the
    saga stages the seal from the state read at files.py:638, then rechecks
    `admit(state) == operation["seal"]` (files.py:704) after _stage has already
    committed a revision bump (files.py:695). A seal keyed on
    state["revision"] would miscompare there and raise RecoveryRequiredError
    (files.py:709-711), so the replay cases would never reach their
    `replayed is True` assertion. Both values below are revision-independent,
    and both are what files._check_seal actually compares."""
    prd_bytes = (project.root / files.PRD_ROOT / "wip" / PRD).read_bytes()
    digest = hashlib.sha256(prd_bytes).hexdigest()
    head = git(project.root, "rev-parse", "HEAD")

    def admit(_state: dict) -> dict:
        return {"close_seq": 1, "prd_sha256": digest, "head_sha": head,
                "request_digest": "test"}

    return admit


def run_kind(project: Project, kind: str, **extra: object) -> files.SagaResult:
    ...
    if kind == "complete":
        extra.setdefault("admit", seal_for(project))
        return files.complete_prd(project.store, project_root=project.root, prd=PRD,
                                  **extra)
```

Contract of the stub: `admit(state) -> dict` returning the same four keys on
every call, independent of the state's revision, with `prd_sha256` the digest
of the wip PRD's bytes and `head_sha` the project's HEAD. It does **not** need
to raise: `test_complete_refuses_before_accepted_review`
(`tests/autopilot/test_controller_recovery.py:380-387`) is refused by
`files._check_fresh` (`files.py:261-263`) for `phase != "done"`, before the
seal is taken at `files.py:655-656`, so the non-raising default is sufficient
for every case in the file. A future case that wants a refusing admit passes
its own `admit=` through `**extra`, which `setdefault` leaves intact.

The five failing cases
(`test_complete_refuses_before_accepted_review` plus the complete-saga replay
and crash-boundary cases) keep their current assertions; only the missing
argument is supplied.

**One new case, because an always-succeeding stub proves nothing about the
seal.** With `seal` constant, `admit(state) == operation["seal"]` always holds,
so the recheck's refusing branch
(`files.py:704-711`, `RecoveryRequiredError`) stays unexercised - the saga would
pass these tests even if it never called `admit` on resume. Add to
`tests/autopilot/test_controller_recovery.py`:

```python
def test_complete_resume_refuses_when_the_admission_seal_changed(tmp_path) -> None:
    """The resume recheck really re-admits: a seal that no longer matches the
    staged one raises RecoveryRequiredError and leaves the PRD unmoved."""
    project = make_project(tmp_path, phase="done", completed_phases=("review",))
```

The module has **no** pytest fixtures - every case takes `tmp_path` and calls
`make_project` (`tests/autopilot/test_controller_recovery.py:325,354,367,380`),
so the signature is `(tmp_path)`, not `(project)`.

The case crashes the complete saga with
`crash_at(SagaBoundary.PRD_COMPLETE_MOVE_STAGED)` - the only **pre-rename**
boundary of the two in `COMPLETE_BOUNDARIES`
(`test_controller_recovery.py:39-42`); it trips at `files.py:576`, before
`_rename` at `files.py:577`, and so leaves `step == "intent"` with the PRD in
`wip` only, which is the precondition of the recheck branch
(`files.py:698-702`). It then resumes with an `admit` that returns a
**different** dict and asserts `files.RecoveryRequiredError` plus that the PRD
file is still in `wip/`. `test_complete_replay_resumes_after_rename_landed_before_commit`
(`test_controller_recovery.py:367-371`) is the pattern to copy.

Scope note on R4's wording: the `no_review_bypass` scenario is **not** without
coverage overall - `tests/autopilot/test_controller_rework13_lifecycle_guards.py`
holds seven passing `test_no_review_bypass_*` cases that exercise the
production `_admit_completion` through `lifecycle`. What R4 actually broke is
the saga-level layer: five `test_controller_recovery.py` cases error before
asserting anything. This entry restores that layer and adds the recheck case
above; it does not duplicate the lifecycle-level coverage.

**Erratum (fix pass, 2026-12-13, commit `6aa83da`).** The `seal_for` sample
above does not run as written. The implementation differs in two places, and
the stub contract ("the same four keys on every call, independent of the
state's revision") still holds:

- `"request_digest": "test"` is refused by the schema. The saga copies the
  seal's `request_digest` into `batch.last_complete`, which `schema.py:590-593`
  checks as 64 lowercase hex characters. The stub returns `"0" * 64`.
- The eager read of the wip PRD and of HEAD fails in
  `test_complete_replay_resumes_after_rename_landed_before_commit`, which
  renames the PRD out of `wip/` before its second `run_kind` call. The stub
  reads both values inside `admit`. Production calls `admit` on resume only
  while the source still exists (`files.py:698-702`).

## Data flow

1. **Lane classification.** PRD text + PRD stem -> `lane.classify` ->
   `{"lane", "reason", "named_paths", "cards": ["<stem>#card-1", …]}` ->
   `lifecycle._code_lane` -> `work["code_lane"]` in `state.json` ->
   `review._check_grants` / `review._context`, which turn each card ref into a
   `card:<ref>` input grant for a fast-track lane. After this change those
   grants name a resolvable PRD card instead of a stem-less `card-N`.
2. **Policy validation.** `review-fixtures-v1.json`'s embedded policies are
   checked against the packaged `review-policy-v1.json` by
   `evidence_shapes.policy_valid` (root keys + digest, then per-lane flags).
   With the revert both sides read `false` for solo and the digest matches, so
   each fixture case returns its own expected defect or acceptance instead of
   `schema_invalid`.
3. **Coordinator freshness.** `review._coordinator_refusal` reads the bound
   lane's `fresh_coordinator_review`. For solo it now returns `None` before
   touching the session identity; for `full` and `fast-track` it still refuses
   a build-coordinator session with `coordinator_not_fresh`.
4. **Completion seal.** `lifecycle.prd.complete` -> `_admit_completion` ->
   `files.complete_prd(admit=…)`, which calls `admit(state)` once to stage the
   seal and again on replay to prove the same round is still accepted. The test
   helper now feeds the same shape through that path.

## Reuse inventory

- `plugins/autopilot/scripts/evidence_shapes.py:350-406` -
  `policy_valid` / `root_valid` / `lanes_valid` already encode the invariant
  R3 violates. Reused as the oracle; no new validation code.
- `plugins/autopilot/controller/autopilot_state/lane.py:plan_cards` - already
  parses the PRD's plan cards. Reused for the card list; nothing new parses
  cards.
- `plugins/autopilot/controller/autopilot_state/schema.py:476-480` - already
  validates `code_lane["cards"]` as a list of text. No schema edit needed.
- `tests/autopilot/controller_review_support.py:214-305` -
  `ReviewStageCLITest` already defaults to `lane = "full"` and supplies
  `grants`/`payload`/`stage`. Reused by `FreshCoordinatorGuardTest`; no new
  harness.
- `plugins/autopilot/controller/autopilot_state/lifecycle.py:747-759` -
  `_admit_completion` is the production `admit`. Its return shape is the model
  for the test stub; the stub stays in the test module because the production
  one needs a repo root and a request digest.
- Greps run: `rg -n 'fresh_coordinator_review'`, `rg -n 'policy_digest'`,
  `rg -n 'lane.classify|classify\('`, `rg -n 'admit'`,
  `rg -ln 'def policy_valid'`, `jq '.procedure.lanes'`. Nothing found that
  already builds stem-qualified card refs or that seals a test completion -
  both are written here for the first time.

## Alternatives considered

**R3: revert the policy (chosen).** Restore `false` and the old digest.
Good: it is the smallest diff that agrees with the design (a7-d1-q1) and with
the pinned `test_contract.py:153`, and it unblocks ~356 tests at once. Bad: it
discards task 12's intent, so the one solo-lane guard case it added must move
lanes. Ugly: the real cost is that task 12 edited a frozen contract without
re-freezing its evidence, and only a convention - not a check - stopped it; the
risks section records that gap.

**R3 alternative A: re-freeze the fixtures.** Regenerate
`review-fixtures-v1.json`'s 112 digest occurrences against the new policy.
Good: keeps the solo fresh-coordinator rule. Bad: it also needs
`test_contract.py:153` changed and the design amended, so it edits the
authority to match the accident. Ugly: re-freezing frozen source-equivalence
evidence destroys the very thing that caught this regression.

**R3 alternative B: make the fixture policies lane-flag-agnostic.** Relax
`lanes_valid` to skip `fresh_coordinator_review`. Good: no contract file moves.
Bad: it deletes a real invariant to silence a real mismatch. Ugly: the next
policy drift lands undetected.

**R2: required `prd_stem` parameter (chosen).** Good: no call site can produce
a stem-less ref, and the design's formula is implemented where the design puts
it. Bad: touches three call sites and two test modules. Ugly: nothing hidden -
the signature change is the point.

**R2 alternative A (smallest diff): keep the int, build refs in
`_code_lane`.** Good: `lane.py` and its tests stay untouched. Bad: it leaves
`classify` contradicting `design:643` and leaves the equivalence test's
`len(verdict["cards"])` assertion broken, so R2 is only half closed. Ugly: the
adapter that caused the fake refs survives as the place real refs are made.
The chosen option is larger by one signature and two test modules; what the
extra size buys is that the design contract and the Phase-0 equivalence test
both become true, rather than one of them being re-worded.

**R2 alternative B: optional `prd_stem: str = ""`.** Good: no call site has to
change. Bad: an omitted stem silently yields `#card-1`, exactly the class of
defect R2 reports. Ugly: the default makes the bug permanent and untestable.

**R4: supply `admit` in the test helper (chosen).** Good: production code is
correct as written; the stale caller is the test. Bad: adds a stub to the test
module. Ugly: none - the stub is five lines and deterministic.

**R4 alternative A: default `admit=None` in `complete_prd`.** Good: zero test
edits. Bad: `files.py:655` already treats `admit=None` as "no seal", so a
production caller that forgot it would complete a PRD unsealed. Ugly: it
re-opens the `no_review_bypass` hole task 12 closed.

**R4 alternative B: export the production `_admit_completion`.** Good: the
tests seal exactly as production does. Bad: it needs a repo root and a request
digest the recovery tests do not have, so each case would need new fixtures.
Ugly: couples crash-boundary tests to acceptance evaluation they are not
testing.

## Risks & edge cases

- **The revert must be a recomputed digest, not a pasted one.** If the body
  differs anywhere else from the pre-`8ad636c` state, sha256 will not be
  `cfd9fd5a…` and `root_valid` fails. Verify by recomputing from the reverted
  body and by `git show 8ad636c^:plugins/autopilot/contracts/review-policy-v1.json`.
- **The moved guard case must still fail for the right reason.** On the `full`
  lane the refusal set must be exactly `{"coordinator_not_fresh"}`; a different
  refusal (for example a grant mismatch from the lane change) would make the
  test pass for the wrong reason. Assert the set, never just "refused".
- **The revert moves three files' bytes, two of them pinned.** Entry 1 names
  the source-map row and `OTHER_ASSETS_SHA`; a revert that forgets either leaves
  `tests/autopilot/test_helper_provenance_real.py` red for a reason unrelated
  to R3, which is easy to misread as the revert having failed.
- **In-flight work entries keep their stem-less `card-N` refs** for the rest of
  their PRD. No migration: `schema.py` validates `cards` as a list of text
  either way, and `review._check_grants` (`review.py:277`) and
  `review._context` (`review.py:294`) both derive from the same stored list, so
  an old entry stays self-consistent.
- **A round already staged under `1b7fe6d6…` cannot resume after the revert.**
  `review.record_stage` copies the packaged `policy_digest` into
  `review.stage.context` (`review.py:299`), and
  `review_evidence.context_invalid` (`plugins/autopilot/scripts/review_evidence.py:170-175`)
  later compares that stored value against the packaged policy. After the
  revert the stored `1b7fe6d6…` no longer matches, so such a round is refused
  and must be staged again. No in-flight round exists in this repo (the
  controller is not the running autopilot here), so this is a note for anyone
  deploying the revert, not a migration step.
- **Solo-lane freshness is a real design gap, not a bug.** After the revert a
  solo build coordinator may stage its own review. That is what a7-d1-q1
  decided; if it is wrong, it is a PRD-level change, not a rework fix.
- **Likely next changes this boxes in.** (1) A future lane with its own
  freshness rule must edit the policy *and* re-freeze the fixtures - this
  design does not add a check that forces that, so the next drift looks like
  R3 again. (2) Card refs becoming globally addressable (a wave or
  cross-PRD card) would want a repo-relative PRD path rather than a stem;
  `classify`'s parameter would then change meaning, not shape. (3) A second
  saga needing an `admit` seal would want the test stub promoted to the shared
  support module.
- **The suite is red for more than these three rows.** Closing R2-R4 is
  expected to clear the dominant cluster, but the remaining fix rows (R1, R5,
  R6, R7, R8, R9, R28) and the 47 deferred rows are not addressed here. Green
  is the gate, not these three fixes.

## Test strategy outline

- **R3:** `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_contract_fixtures.py tests/autopilot/test_contract.py tests/autopilot/test_controller_review.py -q`
  must be green, with
  `test_fixture_policies_differ_only_by_description_and_restamped_digest` and
  `test_accepted_reviews_are_revision_bound_with_own_outputs_and_all_required_verdicts`
  specifically passing (both fail at head on the digest pair).
- **R3 provenance pins:** `tests/autopilot/test_helper_provenance_real.py`
  green, specifically the source-map blob assertion
  (`test_helper_provenance_real.py:558`) and the other-assets digest assertion
  (`:324`), both of which fail if only the contract file is reverted.
- **R3 guard move:** `tests/autopilot/test_controller_rework13_lifecycle_guards.py`
  green with **four** collected cases - three on solo, one on full - the
  fresh-coordinator case running on the `full` lane, still asserting
  `{"coordinator_not_fresh"}` and still staging successfully afterwards as
  `session-review`.
- **R2:** `tests/autopilot/test_controller_lane.py` green against the list
  shape, and `test_review_policy_equivalence_controller_classify_keeps_source_or_named_deviation`
  passing **without** the xfail marker for all 12 parametrized rows (today it
  xfails, and with `--runxfail` it errors with
  `TypeError: object of type 'int' has no len()`).
- **R4:** the five `tests/autopilot/test_controller_recovery.py` cases pass,
  including `test_complete_refuses_before_accepted_review`, so the saga layer
  of the `no_review_bypass` scenario has passing tests again - plus the new
  `test_complete_resume_refuses_when_the_admission_seal_changed`, which must
  fail if `admit` is not re-called on resume.
- **R2 stem binding:** one new case in
  `tests/autopilot/test_controller_review.py`'s fast-track `ReviewStageCLITest`
  class (`lane = "fast-track"`, the class whose `roster` is at
  `test_controller_review.py:561`) asserts both the stored ref
  `00002-b#card-1` in `work["code_lane"]["cards"]` and the resulting
  `card:00002-b#card-1` input grant - that harness's `PRD` is
  `00002-b.md` (`tests/autopilot/controller_review_support.py:28`) and its
  `cards()` helper
  (`tests/autopilot/controller_review_support.py:283-284`, used by `grants` at
  `:296`) already reads the stored list. Without it, `lifecycle.enter` passing the wrong stem at
  `lifecycle.py:648` would go undetected: the classifier unit tests and the
  equivalence test's `len(verdict["cards"])` both pass with any stem.
- **Regression binding:** each fix is bound by a test that fails against the
  current head. R2 and R4 fail today by error, R3 by assertion; none of the
  three can pass on the old code, so no separate fail-first replay is needed
  beyond re-running them before the fix.
- **Gate:** the PRD's bound command,
  `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q`,
  must reach 0 failures. Report the counts verbatim; a red suite is never a
  pass.

## Review log

Non-blockers and questions recorded, not fixed in the draft (both were in fact
absorbed into the entries above, so nothing is left open):

- non-blocker: no note on `state.json` entries already carrying stem-less
  `card-N` refs (`## Data flow` item 1) - now covered in `## Risks & edge cases`.
- non-blocker: Entry 3 implied the stub drives the refuse-before-accepted path;
  `files._check_fresh` (`files.py:261-263`) refuses first - now stated in
  Entry 3.
- question: `PRD_STEM` did not exist anywhere in the tree (`rg -n PRD_STEM`
  matched only this doc) - Entry 2 now declares it as a new constant with a
  value.

dispatch 1 (claude): cardinal-sin 0, blocker 6, non-blocker 2, question 1

Dispatch 2 (codex, `gpt-6.2-sol`, session `01a24f77-f01e-7963-a1f2-214599012f00`)
reviewed the inlined doc only: its local file reads failed in the sandbox
("The local sandbox failed before opening repository files"), so its pin,
caller and collection-count checks are unverified against source. Its three
findings are doc-anchored and all three were resolved in the doc:

- blocker: an always-succeeding seal stub leaves the resume recheck's refusing
  branch unexercised - Entry 3 now adds
  `test_complete_resume_refuses_when_the_admission_seal_changed`, and records
  that R4's "no passing test" wording overstates the gap (seven passing
  `test_no_review_bypass_*` cases cover the lifecycle layer).
- non-blocker: nothing bound the selected PRD filename to the card grant - a
  stem-binding row was added to `## Test strategy outline`.
- question: no disposition for a round staged under the superseded digest -
  answered in `## Risks & edge cases`: `review_evidence.context_invalid`
  (`review_evidence.py:170-175`) compares the stored digest against the
  packaged one, so such a round is refused and must be staged again.

dispatch 2 (codex): cardinal-sin 0, blocker 1, non-blocker 1, question 1

dispatch 3: codex unavailable, Claude fallback. The codex verification run
(`gpt-6.2-sol`, session `01a24f7c-10b5-7641-8fd5-2a32d37ce782`) exited 0 after
its tool-use phase and emitted **no findings at all** - its `-o` file ends with
the hook trace and no answer, so the output was unparseable as findings. Per
the skill's codex-outage rule the dispatch degraded to a fresh Claude reviewer
with the identical prompt. Its findings, all applied:

- blocker: `TEST_SEAL` could never satisfy `files._check_seal`
  (`files.py:548-562`, called on every complete run at `files.py:574-578`),
  which compares `sha256(moved bytes)` against `seal["prd_sha256"]` **and**
  `verification.same_code(project, seal["head_sha"])`. Supplying the constant
  would have turned five `TypeError`s into five `RecoveryRequiredError`s, and
  `make_project` is not even a git repo. Entry 3 now git-inits `make_project`
  and replaces the constant with a project-derived `seal_for(project)` factory.
- blocker: `expected_roster("full", fable=False, codex=False)` is the wrong
  roster - `PRD_TEXTS["full"]` declares `doubt_reviewer: fable` and
  `review.codex_present` treats a completed task with no attempt as
  codex-present. Entry 1 now specifies `fable=True, codex=True` with both
  reasons.
- blocker: the new recheck case was written against a `project` fixture that
  does not exist in that module. Entry 3 now uses `(tmp_path)` plus
  `make_project`.
- non-blocker: `expected_roster` is not imported in the guard module - Entry 1
  now names the import line.
- non-blocker: the tuple-type justification miscounted (five binding
  assertions in `test_controller_lane.py`, and `test_controller_review.py:213`
  does not bind the type) - Entry 2 corrected.
- question: the recheck case named no crash boundary - Entry 3 now pins
  `SagaBoundary.PRD_COMPLETE_MOVE_STAGED` and says why it is the only
  pre-rename one.
- question: the stem-binding row named no module or case - the row now names
  the fast-track `ReviewStageCLITest` class and the literal
  `00002-b#card-1`. (The reviewer's suggested literal `00042-sample#card-1`
  was wrong: that is `test_controller_recovery.py`'s `PRD`;
  `controller_review_support.py:28` sets `PRD = "00002-b.md"`.)

dispatch 3 (claude-fallback): cardinal-sin 0, blocker 3, non-blocker 2, question 2

No cardinal sin was found in any dispatch, and no blocker remains open: every
blocker from all three dispatches was fixed in the sections above.

result: ok
