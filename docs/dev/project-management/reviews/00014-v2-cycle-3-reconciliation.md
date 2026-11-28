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
