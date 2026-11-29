# AP00014 v2 cycle-3 findings against master 9a0b59a

Measured 2026-11-28 20:00-20:30 CET in the worktree
`~/git/src/worktrees/agent-plugins/ap00014-recovery`, branch
`bugfix/ap00014-v2-recovery`, cut from master `9a0b59a`. Source review:
`00014-autopilot-host-execution-v2-review-3.md` (head `827f210`).

No commit between `827f210` and `9a0b59a` changes the code a finding names;
the six commits that touch those files belong to AP00019 and the bare-repo
verify fix.

## Recovery path

The stall site is `cap_regression` (deferred ledger
`autopilot/deferred/202611151706-deferred.json`, op_id `eb9e7d070d06`). It
captured no custody, so no `autopilot custody` command applies. The supported
resume (`run-autopilot/references/recovery.md`, `cap_regression`): fix the
regressions on a branch, then move the original PRD from
`docs/dev/project-management/prds/hold/` to `backlog/`. This branch is that
branch. The PRD forbids a new automatic version and a higher cap.

`git config --get-regexp 'autopilot\..*'` returned no key at 20:10 CET, so no
custody marker is armed in this repository.

The 17 triage stubs 00068-00084 in `prds/hold/` each need an attended
decision (promote or close). Autopilot never promotes them. That decision is
reserved to the operator.

## Blocker found at start

Another live session edits the primary checkout. At 19:59:56 CET it ran
`git stash`, a full `unittest discover`, then `git stash pop`. Its diff moves
the Gemini host to `copilot --model gemini-3.8-flash` and now covers nine
files: `plugins/autopilot/scripts/gemini.py`, `tools/autopilot/probe-host.py`,
`plugins/autopilot/CHANGELOG.md`,
`plugins/autopilot/skills/use-gemini/SKILL.md` and five test files. Its owner
was not identified (no matching transcript under `~/.claude/projects`,
`~/.codex/sessions`, `~/.kiro`, `~/.copilot`).

The recovery therefore wrote nothing in the primary checkout and left every
finding in `probe-host.py`, `gemini.py` and `CHANGELOG.md` unrepaired.

## Findings

Status: `open` reproduces at `9a0b59a`; `fixed` is repaired on this branch
with a test watched failing first; `decide` reproduces but its repair
contradicts a recorded disposition or a pinned test; `no action` needs none.
"Owned" marks a file the other session edits.

| Ref | Sev | Status | Evidence at 9a0b59a |
|---|---|---|---|
| R1 | high | open, owned | `run_live` returns `run_live_gemini` before its `try` (probe-host.py:306); the copy and symlink check at :257-260 have no handler. |
| R2 | high | decide | `hosts.json:7,12` declare `"activated": false`. Dispositions v1c1-R19 and v1c2-R4 defer activation to a publication PRD, and this PRD forbids installation. Blake raises it each cycle. |
| R3 | high | decide | Adapters still set `IMPLEMENTED_CAPABILITIES` constants. Disposition v1c2-R10 calls static status a hint and the probe the authority. |
| R4 | high | open | No live probe record exists. `docs/dev/tmp/` is ignored by git, so the record must be cited from the delivery receipt. The receipt says static probes only. |
| R5 | high | decide | `interception.py:158` skips controller-keyed duties when unbound; `run_hook` passes `seam=None` (:264). The real seam is AP 00016. |
| R6 | high | open, owned | `launch(["gemini", "-p"], ...)` at probe-host.py:265. The other session's diff replaces this argv and puts a prompt after `-p`. |
| R7 | high | open, owned | `"resource_check": "not_run"` at probe-host.py:300; doctor then discards the record. |
| R8 | high | open, owned | Ran `recorded_session`: a record with `session_id` `""` returns `''`, and with `7` returns `7`. No host check. |
| R9 | high | open, owned | Ran `observe_delegation` with the parent in run 1 and the refusal in run 2: returns `observed`. |
| R10 | high | fixed | `is_git_push("git push>push.log")` returned False. Now True. |
| R11 | high | open, owned | `prepare` reads `compatibility/<host>/hooks.json` by a fixed path (probe-host.py:147) and never reads `registration.asset`. |
| R12 | med | decide | `_normalize_rel("/home/u/done/notes.md", "/home/u/proj")` returns `done/notes.md`. The proposed repair contradicts `test_guards_pure_duties.py:246`, which requires a deny for `/r/backlog/x.md` under root `/r/sub`. |
| R13 | med | fixed | `doas`, `setsid`, `flock`, `strace` wrappers returned False. Now True; `echo git push` stays False. |
| R14, R19 | med | open | `test_interception_render_reply.py:25,53` loop over one-element tuples; the Codex class at :139 keeps the stale "diverge" docstring. |
| R15 | med | decide | `test_helper_provenance_real.py:268` still skips `AP00014_TARGETS`. The disposition file calls it the scoped skip of design §12, asserted by the test at :514. |
| R16 | med | open | Not checkable from code. Needs a live probe. |
| R17 | med | fixed | `doctor.py` raised `KeyError: 'observed'` on a schema-2 record without the key. Now reports no capability. |
| R18 | med | open, owned | Auth refusal maps to `not_observed`/`no_auth` at probe-host.py:278-281. |
| R20 | low | open | `jobs._check_identity` rejects exact names only (jobs.py:111). |
| R21 | low | no action | Blake accepted it under the provenance allowance. |
| R22-R34 | med | not re-run | Mechanical "passes against the pre-change code" rows. Alice counted eight as subTest replay noise. The next review cycle replays them. |
| dismissed 1 | med | open | `session_from_hook_input` is defined in `claude.py:89` and `codex.py:88` and nothing calls it. |
| dismissed 2 | med | open, owned | CHANGELOG.md:16 still says "Codex declares isolation only; Gemini declares none". |

## Repairs on this branch

- R10, R13: `guards.is_git_push` tokenizes redirection operators and drops
  the wrapper list. Any segment with a `git` token and a later `push` token
  is a push unless its leading command is `echo` or `printf`.
- R17: `doctor.py` reads `observed` and `invocations` with shape checks.

Tests: `test_guards_pure_duties.py` (12 new cases) and `test_doctor.py`
(2 new tests). Both files pass under `unittest` (63 and 10 tests), and
154 tests pass under pytest across the guard, doctor, interception and
facade files. The invocation-shape test was written after its fix; only the
`observed` test was watched failing.

Not run on this branch: the full `tests/autopilot` gate and
`scripts/validate.py`. The edits to `guards.py` and `doctor.py` change
sealed digests, so the provenance tests fail until the final re-seal.
No CHANGELOG line was added: the repaired behavior is unreleased, and the
other session edits that file.

## Attended recovery on 2026-11-28

The earlier table describes the starting revision. The recovery rebased
onto `dd2794a`. Commit `ac421b8` contains R10, R13 and R17. Commit
`aa7814e` contains the remaining implementation repairs.

| Findings | Recovery evidence |
|---|---|
| R1, R11 | Gemini preparation exceptions produce evidence. Claude and Codex read the registration asset from the copied compatibility bundle. A missing asset prevents launch. |
| R6 | The first real Copilot run printed that it could not find its instructions. The new probe puts the full recording command directly in the prompt argument. The second real run attempted that command. |
| R7, R8 | Gemini requires a valid native session and a matching per-launch recording trace from the copied package. A foreign recording root invalidates every capability. |
| R9 | The parent must precede the nested refusal within one launch. Split and reversed traces fail the regression check. |
| R12 | Tests use a temporary Git root. A sibling inside the repository still receives the guard check. An absolute path outside the repository is allowed. Bound hook evaluation passes its binding root. |
| R14, R19 | One test class exercises both renderers, including the single-reason reply and the Codex message prefix. |
| R18 | An authentication refusal records `unavailable`. A reported `IneligibleTierError` survives in the receipt. |
| R20 | Role IDs reject delimited host, provider and tier names. Job IDs retain their existing grammar. |
| Previously dismissed findings | Hook evaluation reads native hook identity when the environment supplies none. The changelog lists the current capabilities. |
| R2, R3, R5, R15 | See the cycle 3 decisions in `00014-v2-finding-dispositions.md`. |
| R21, R22-R34 | R21 keeps its prior disposition. The fresh completion roster owns replay of R22-R34. |

The archived portable `use-gemini` procedure again matches its AP 00012
source digest. Its refusal gate assigns adaptation to AP 00015. The active
host README documents the Copilot route. The compatibility generator's
check passed without changing generated assets.

### Host evidence (R4, R16)

The AP 00014 receipt retains the evidence hashes, invocation outcomes,
capability verdicts and trace counts. The ignored run directories hold the
raw streams until worktree cleanup. Every host had a binary and an
authentication hint. No host demonstrated the required capabilities.

- Claude and Codex stopped during preparation. Git could not create
  `.git/hooks` inside the temporary project under Seatbelt. Zero host
  invocations ran. Host-side probe requests are
  `f3731818b9a76fb537f9c1a1fd7ab488` (Claude) and
  `41a450db6a321693d45c0e0386686cab` (Codex).
- Copilot ran Gemini twice with the corrected prompt. Both invocations
  exited zero and reported that shell execution was denied in headless
  mode. Neither wrote a recording trace.

The focused gate at `aa7814e` passed 213 tests. Commit `f578bbd` sealed the
host delivery receipt and source map. The AP 00013 and AP 00018 receipts
retain their original bytes. The committed-package and provenance checks,
including the pinned-source audit, passed 25 tests at this seal.

The exact Python 3.12 PRD suite at `f578bbd` reported **2207 passed, 1
xfailed in 479.62 seconds**, exit 0, with zero skips. The read-only
`AUTOPILOT_SOURCE_ROOT` pointed to the frozen source checkout so its audit
ran. The strict expected failure belongs to AP 00020 review acceptance.
`python3 scripts/validate.py` validated 4 packages and 16 skills.
The repository validator's own suite passed 59 tests. The pre-seal
development run (while the probe and its fake were being repaired) had
9 failures, 2196 passes, 1 skip and 1 expected failure.

### Operator-run host probes, 2026-11-28 UTC

- `docs/dev/tmp/autopilot/probes/claude-20261128T231928Z.json` (SHA-256 `ca0091d1f3ccbe32c672d111a2de10fa0e28946c1f9da9f3ff3f8a471fb734b5`). All three calls exited 1. Each reported an expired OAuth session that Claude could not refresh.
- `docs/dev/tmp/autopilot/probes/codex-20261128T232428Z.json` (SHA-256 `cbdb561d67105271595d52d2fdd60aaa6043739e4f5d08ba72fda682f555ceed`). The static check found authentication. All three calls exited 0. Both bound calls reported a hook refusal. The control attempted the push, but its local remote could not create a temporary object directory. The control ref did not move, so the probe could not verify interception.

Both runs recorded zero trace lines and certified no capabilities. All 12 stdout and stderr hashes matched their records. These runs supplement the earlier sandbox setup failures.

### Cycle 1 rework verification of the Gemini model

The configured model is `gemini-4-neon` (commit `dd2794a`). Cycle 1 R14 identifies a prompt transport defect. The job request belongs in `-p`. R14 does not request a different model. Commit `efab125` also changed the model to `gemini-2.5-pro`. Its test excluded the configured model without checking a provider response.

The maintainer probe at package revision `9c3bd63` ran twice on 2026-11-29 UTC. Copilot sessions `78ee4414-04b4-41d0-a827-92d5721908a9` and `f9338a7d-b1b5-446a-9eca-372bec7fdbfc` both recorded `gemini-4-neon` in their assistant messages, usage records and shutdown model ID. The shell permission check prevented recording. These runs establish the model ID and leave host capabilities unobserved. The saved probe is `docs/dev/tmp/autopilot/probes/gemini-20261129T003724Z.json`.

The regression test failed on the substitution, then passed with the configured model. The work session reverted the correction and its receipt at `d09cf47` and `5d30fa0` on the mistaken premise that the configured model is fictional. Restore the tested correction `9c3bd63` and its evidence `42df6a2` before acceptance. Preserve the prompt transport repair.

At seal `42df6a2`, a clean detached checkout ran the exact Python 3.12 PRD gate with read-only source provenance: **2238 passed, 1 xfailed in 558.23 seconds**, exit 0 and zero skips. The repository validator passed for 4 packages and 16 skills. The compatibility generator passed `--check`.

Commit `1d13949` restored the verified model and its tests. The subsequent doctor and compatibility rework is sealed at `000583434b77402567ad7507473cb57f9ff67802`, with package revision `a1dfcee407a4b8ff81ef329d44b609bb6d918334`. The receipt includes the final three host attempts and the two earlier operator runs. The focused gate passed 116 tests. The exact Python 3.12 PRD suite in a clean detached checkout reported **2243 passed, 1 xfailed in 517.83 seconds**, exit 0 with zero skips. The strict expected failure belongs to AP 00020. The validator passed for 4 packages and 16 skills. Generated compatibility assets passed `--check`.

## Readmission batch 202611282319, post-review supervision

Supervisor session (Claude Opus 5.5) from 2026-11-29. It ran each hop as one
fresh headless session through `autopilot review-once` (no loop) or one
`claude -p` repair session, and wrote no code itself.

### Cycle 1 verification (review-1, head `330b17e`)

- Verdict: 43 findings, no Critical, rework queued as tasks 4-7. Gate
  2207 passed, 1 xfailed.
- Model receipts (subagent meta files and the Codex rollout): Alice and Blake
  `claude-sonnet-5-5` (their pinned tier), Eve `claude-fable-5-2`, Bob native
  Codex `gpt-6.2-sol` with a read-only sandbox, Carl through
  `gemini-run.sh` with `backend=copilot model=gemini-3.8-flash`. Eve is the
  independent doubt lens added because a task was Codex-implemented.
- R22-R34 replay ran for real: the review context records "113 touched
  test(s) ran, 91 failed against base, 22 passed", and the passing rows became
  R22, R23 and R37-R43.
- Warrants `f3731818b9a76fb537f9c1a1fd7ab488` (Claude probe) and
  `41a450db6a321693d45c0e0386686cab` (Codex probe) were approved and executed
  with exit 1. The broker ran the system Python 3.9, so `probe-host.py`
  stopped at `from enum import StrEnum`. No capability evidence came from
  them, and none is pending. The operator-run probe records above are separate
  runs; their hashes match.

### Cycle 2 (review-2, head `29ce517`)

45 findings, 11 High, no Critical; same roster and the same model receipts.
Rework tasks 8-11.

### Pre-cycle-3 repair

The per-task Pat lane failed (`sonnet-run.sh` could not authenticate inside a
headless session) or did not run. The supervisor ran Pat through the native
`autopilot:pat` agent at the same tier. Findings P1-P16 are in
`00014-v2-cycle-2-pat-reviews.md`; the supervisor reproduced P1 and P2. One
fresh `claude -p` session (Opus 5.5) repaired them in `ed59915..8bd5c3f`,
with a red run recorded for each behavior fix (P7 and P14 change no
behavior; P6 and P13 were checked against a deliberately broken copy). P15
closed by disposition: row v1c2-R14 rejects code-bound effort forwarding
because the Sonnet runner is not shipped in this package. Reseal `8bd5c3f`
changed only the AP 00014 `package_revision` and the source map; host probe
results and the AP 00013 and AP 00018 receipts are unchanged. Repair-session
gate at `8bd5c3f`: 2267 passed, 1 xfailed, 0 skipped; validator 4 packages
and 16 skills; validator suite 59 tests OK.

Left open: `tools/autopilot/helper_map_successor.py` (AP 00018) still strips
only `GIT_DIR` and `GIT_WORK_TREE`. P9 and P10 have no real-host
confirmation.

### Cycle 3 and the cap stop (review-3, head `481ccaf`)

- The first cycle-3 hop (04:24 CET) stopped before review: "You've hit your
  weekly limit · resets 10am (Europe/Prague)". It reviewed nothing. No credit
  was bought and no other Claude route was used.
- A post-reset `review-once` (session `096c9b7f-4387-4c3a-baf6-bdf738d048c6`,
  11:41 CET) ran all five lenses. Receipts: Alice and Blake
  `claude-sonnet-5-5`, Eve `claude-fable-5-2`, Bob resumed Codex thread
  `01a22469-…` with every turn on `gpt-6.2-sol`, Carl through Copilot session
  `6b8a4060-3cc0-4dd5-b861-bbad723978cb` with `selectedModel`
  `gemini-3.8-flash`. No reviewer hit a usage limit in that run.
- Verdict: 39 findings, no Critical; gate 2267 passed, 1 xfailed. The
  review file records that the fail-first replay is unreliable this cycle
  (installed plugin 0.10.0 runs unpinned pytest 9.2.0, whose `SUBFAILED` lines
  its parser misses); that defect belongs to the installed plugin.
- `cap-check` classified R2, R10 and R11 as regressions from this cycle's own
  rework. All three came from the supervised pre-cycle-3 repair: R2 from reseal
  `8bd5c3f` (the receipt kept `real_host.reason` text and gate counts that no
  longer match the new `package_revision`), R10 and R11 from `ed59915` (the
  extensionless-operand rule and an incomplete port of the source
  `is_push_like` grammar).
- Result: stall `cap_regression`, op `990968dc58b8`, in
  `autopilot/deferred/202611282319-deferred.json` (1 stall, 1 deferred
  decision, 9 cap-overflow rows). The PRD is in `prds/hold/`. State now reads
  `phase`/`next_phase: build`; nothing was readmitted and no downstream PRD ran.
  The cap stayed 3 and no new version was cut.
- Minted triage stubs: 00095, 00098, 00099, 00100, 00101, and two renumbered
  in `c14bf67` because their numbers collided with the origin PRDs from
  `53d1a4b`: 00096 became 00102, 00097 became 00103 (`state.batch.minted_stubs`
  updated to match).

### Closeout record

- Shippable evidence at merge `beb6785` (origin `53d1a4b` merged without
  rewriting reviewed SHAs): exact Python 3.12 suite with read-only
  `AUTOPILOT_SOURCE_ROOT` **2267 passed, 1 xfailed in 498.74 s**, zero skips
  (the xfail is the AP 00020 strict case); `scripts/validate.py` 4 packages
  and 16 skills; validator suite 59 tests OK. The code is green but not
  accepted: the PRD is held at the cap.
- Remedy for the hold (operator decision, per
  `run-autopilot/references/recovery.md`, `cap_regression`): repair R2, R10,
  R11 and the six other cap-overflow rows on a branch with red-first tests,
  reseal the AP 00014 receipt with an accurate `real_host.reason` and gate
  counts, then move `prds/hold/00014-autopilot-host-execution-v2.md` to
  `backlog/` for a fresh full review. The cap forbids reopening cycle 3.
- Downstream eligibility (each command run 2026-11-29 and exiting 2):
  - 00015: `ls docs/dev/project-management/prds/done/00013-* docs/dev/project-management/prds/done/00014-*`; 00013 is done, 00014 is not.
  - 00016: needs 00015, 00020 and 00021 in `done/`; none is.
  - 00017: needs 00016 in `done/`.
  - 00020 (on the 00016 path): needs 00019 (done) and 00085 (backlog).
- Triage stubs 00068-00084 stay open: they close only after acceptance, and
  acceptance did not happen. Open stubs in `prds/hold/` now: 00068-00084 (17,
  AP 00014 v2 attempt 1), 00095, 00098-00103 (7, this batch), plus the held
  PRD 00014.
- Probe warrants: both executed (exit 1, Python 3.9 `StrEnum` import error);
  nothing pending. Recovery worktree `ap00014-recovery` and branch
  `bugfix/ap00014-v2-recovery` removed after all its probe records were copied
  to the primary `docs/dev/tmp/autopilot/probes/` (no remote copy of the branch
  existed).
- Pat route: `sonnet-run.sh` cannot authenticate inside a headless session
  (the setup token does not reach the nested Bash). A future cycle should use
  the native `autopilot:pat` agent until that is fixed in the plugin.

## Cap recovery 2026-11-29 (stall op 990968dc58b8)

Attended recovery by one Claude Opus 5.5 session, branch
`bugfix/ap00014-v2-cap-recovery` cut from master `7a68da0`, worktree
`~/git/src/worktrees/agent-plugins/ap00014-v2-cap-recovery`. At start,
master and origin were clean at `7a68da0`, no stash, no `autopilot.*` git
key, the PRD in `prds/hold/`, the 00085 lane idle in its own worktree.

- Nine cap-overflow rows fixed red-first; dispositions per row in
  `00014-v2-finding-dispositions.md` § Readmission batch 202611282319.
  Commits `5bd09f4` (R10, R11), `72c5f45` (R3, R8), `06b4f0b` (R4),
  `c8e459c` (R5), `38585d2` (R9), `9d96656` (R1), `63fc135` (changelog
  wording), `77f511f` (R2 reseal).
- Package revision `63fc135`. Receipt task lists measured in a clean
  detached checkout at `63fc135`: 234, 284, 50, 121 and 212 passed, zero
  failed or skipped.
- Real probes at `63fc135`, 2026-11-29 13:28-13:29 UTC: Claude and Codex
  `preparation_failed` (the agent Seatbelt refuses `.git/hooks`; a plain
  `git init` under `docs/dev/tmp` fails the same way), Copilot Gemini
  `gemini-4-neon` twice exit 0 with `shell_execution_denied`, zero trace
  lines. Evidence and stream hashes match the receipt; the records are
  copied to the primary `docs/dev/tmp/autopilot/probes/`. An earlier
  identical run at `9d96656` (13:25 UTC) was superseded by the changelog
  edit and is not in the receipt.
- Gate on final bytes `925a5ac` in a clean detached checkout, with
  read-only `AUTOPILOT_SOURCE_ROOT` (frozen source): `uv run --no-project
  --python 3.12 --with-requirements tools/autopilot/requirements-test.txt
  python -m pytest tests/autopilot -q` gave **2282 passed, 1 xfailed in
  1150.11 s**, exit 0, zero skips; the xfail is the AP 00020 strict case
  `test_bypass_review_via_handoff_converged_is_rejected_without_evidence`.
  Package and provenance tests (109) passed at the seal. `python3
  scripts/validate.py`: 4 packages, 16 skills; validator suite 59 OK;
  `build-compatibility.py --check` clean.
- Loupe reformatted 13 edited files at a session stop after the gate;
  the churn was reverted to the committed bytes and loupe turned off for
  the project and the worktree.
- The PRD then moved from `hold/` to `backlog/` for a fresh full lifecycle
  with the same cap (rework_cap 3), admitted by its explicit basename.

### Attempt 3: batch 202611291453

- Entry: `autopilot enter --prd 00014-autopilot-host-execution-v2.md`
  (source `arg`), lane `full`, cap 3. One headless build session
  (`47baaf10-…`, Opus, $12.15) verified the repairs as three tasks,
  set `work_start_sha` `3a2c5a1a` so the roster reviewed the whole v2
  delivery, and archived the attempt-2 review files to
  `reviews/archive/00014-v2-attempt-2/` (`b53bded`).
- Review cycle 1 (`autopilot review-once`, head `ece41b9`,
  `00014-autopilot-host-execution-v2-review-1.md`): Alice, PRD-only Blake,
  Bob and Carl (Copilot `gemini-3.8-flash`). 33 findings, no Critical; the
  one High (R2, hook activation) is the settled cycle-3 deferral to the
  publication/install PRD. Converged at cycle 1 of 3; the constraint gate
  exited 0. Codex refused the 2.76 MB inlined prompt at its 1,048,576-char
  limit, so Bob's exact prompt ran on a Claude subagent; Carl kept the
  non-Anthropic voice.
- Tail sweep task 4 (`c157064`): `is_git_push` split under 50 lines, the
  substitution shortcut made whole-word (`pushd $(…)` no longer a push).
- Supervisor fixes after the sweep: Bob's single-voice R7 (`491f434`, an
  absolute store-directory operand denied from a repo subdirectory, a
  regression of the cap-recovery R10 fix), red first; Pat (native
  `autopilot:pat`) closed R7 with no findings and R1, R3, R8 of the sweep
  with three Lows, fixed in `3dd2ca8` (comment, docstring, parity pins).
  Bob's R9 (receipt validator ignores `failed`/`exit_code`) and R10 (weak
  containment test) stay in the review ledger as single-voice follow-ups.
- Reseal `23915a2` at package revision `3dd2ca8`; probes rerun at
  `3dd2ca8` on 2026-11-29 15:10 UTC with the same unavailable result; the
  `63fc135` run is kept under `previous_agent_runs`. Task lists at
  `3dd2ca8`: 235, 288, 50, 121, 216 passed.
- Gate on the sealed bytes `23915a2`, clean detached checkout, read-only
  `AUTOPILOT_SOURCE_ROOT`: **2286 passed, 1 xfailed in 530.50 s**, exit 0,
  zero skips (the AP 00020 strict xfail). Validator 4 packages and 16
  skills, validator suite 59 OK, `build-compatibility.py --check` and
  `update_helper_map.py --check` clean.
