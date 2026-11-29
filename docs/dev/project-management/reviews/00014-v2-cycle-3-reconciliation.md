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
