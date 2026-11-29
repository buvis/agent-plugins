---
prd: docs/dev/project-management/prds/wip/00014-autopilot-host-execution-v2.md
review: 1
date: 2026-11-29
head_sha: ece41b9bb0cc9cd5327da127672f73f8dfe3e550
agents:
  alice: available
  blake: available
  bob: available
  carl: available
dispatch_rows:
  bob: 0d4bf741
  carl: 2c01ff9d
---

# Review: 00014-autopilot-host-execution-v2

Diff range: `3a2c5a1a79534b10cf047b3a4016cb70731630b3..ece41b9bb0cc9cd5327da127672f73f8dfe3e550`

codex_rung_guard: not fired

## Review Summary

Reviewed: 3 completed tasks (attempt 3 of AP 00014 v2 — a verification lifecycle
over an implementation that already existed at `925a5ac`).
PRDs checked: 00014-autopilot-host-execution-v2.md

### Agent Status

- Alice: ✅ Available (consensus lens, native Claude subagent)
- Blake: ✅ Available (blind lens, PRD-only)
- Bob: ✅ Available (doubt + de-slop lens) — **ran on the Claude fallback lane, not codex.**
  The codex dispatch failed with exit 1: `input_too_large`, 2,759,947 chars against
  codex's hard 1,048,576-char server maximum. The inlined prompt cannot be made to
  fit without dropping either this PRD's own 823 KB code/test diff or the 324 KB
  review context, so codex is structurally unavailable for this cycle's prompt
  rather than transiently failing; a same-shape CLI retry could only be rejected
  identically. Per the roster rule that the doubt lens never silently drops, Bob's
  exact assembled prompt was dispatched to a Claude subagent with Read/`rg` access,
  which produced the full `[BOB]` issue lines, the R and D verdict lines and the
  FIX/VERIFY/KNOWN buckets. Lens status is `done`, rescued by fallback.
- Carl: ✅ Available (UI & design lens) — backend `copilot`, model `gemini-3.8-flash`

### Test gate

Tests ran green at the reviewed revision. `review-stage`'s parser did not
recognise pytest's summary line (it carries a `subtests passed` clause), so the
counts below are read from the gate log it wrote,
`docs/dev/tmp/gate-20261129v2c1.log:36`, rather than re-running the suite:

```
2281 passed, 1 skipped, 1 xfailed, 49068 subtests passed in 730.65s (0:12:10)
```

Gate command: `uv run --no-project --with pytest --with jsonschema --with PyYAML python -m pytest tests/autopilot -q`.
The one skip is `test_source_audit_accepts_the_generated_map`, which skips unless
`AUTOPILOT_SOURCE_ROOT` names the frozen source checkout; Alice re-ran that file
with the variable set and reports 17 passed, 0 skipped. The one strict xfail is
`test_controller_rework13_lifecycle.py:130`, a recorded deferral of closed PRD
00019 to AP 00020.

pack: ok

## Alice (consensus lens)

[ALICE] 🟡 `is_git_push` is 51 lines (def to last return, mechanical count) and breaks the 50-line limit. The cycle-3 R11 repair added the `_split_segments`, `_is_push_like` and early-return code to it. Move the per-segment tokenize and `git ... push` scan (lines 572-589) into a helper such as `_segment_names_git_push(segment)`. That leaves `is_git_push` as split, then loop, then indirect-marker fallback, and changes no behavior. | File: plugins/autopilot/scripts/guards.py:546 | Task: general
[ALICE] 🟡 The R11 repair leaves the old indirect-marker fallback only partly needed. The early return at line 567 now catches every `$(` or backtick command that contains `push`. `_is_push_like` also covers `eval`, `xargs`, `sh -c` and the other push-capable executables. The comment "a substitution's own segments are split apart above" reads backwards, because the check runs after the split. Fold the early return into `_is_push_like`, or drop the markers it already covers from `_INDIRECT_MARKERS`. Reword the comment either way. | File: plugins/autopilot/scripts/guards.py:567 | Task: general
[ALICE] ⚪ The handler in `main` catches every `OSError` from the pinned writes and unlinks, then prints "refusing to write outside the validated tree". A disk-full, permission or EIO error gets the same label, which hides the real cause and mislabels it. Print the exception class or errno for the non-symlink cases, or catch only the ELOOP/ENOTDIR/ENOENT cases the swap produces. | File: tools/autopilot/build-compatibility.py:311 | Task: general
[ALICE] ⚪ A failure partway through the write loop leaves earlier bundles already replaced, so the tree is half-regenerated. `_write_pinned` cleans up only its own temp file. The no-partial-write test covers planning-time aborts only. Record this as a known limit, or plan all writes before replacing any. | File: tools/autopilot/build-compatibility.py:303 | Task: general

Verification notes (no defects): the nine cap-overflow repair commits
(`5bd09f4`, `72c5f45`, `06b4f0b`, `c8e459c`, `38585d2`, `9d96656`, `63fc135`,
`77f511f`, `925a5ac`) are all ancestors of HEAD, and `git diff --stat 77f511f HEAD`
shows only documentation, ledger metrics and review-file moves. The `MOVED.md`
sha256 values for the three archived attempt-2 reviews match the files on disk.
`python3 scripts/validate.py` passes (4 plugins, 16 skills). `python3
tools/autopilot/build-compatibility.py --check` exits 0. About 30 hand-written
`is_git_push` probes (quoted separators, comments, `$'..'`, `${IFS}`, wrappers,
subshells, unterminated quotes, `xargs`) were all classified correctly; the
fail-closed true positives `git stash push` and `git log --grep push` are
pre-existing and intended. The R10 `_existing_dir` change and the R4
`host_duty_coverage -> None` change have no other callers to break.

R1: pass
R2: pass
R3: pass
R4: pass
R5: fail
R6: pass
R7: pass
R8: pass
R9: pass
R10: pass
R11: pass
R12: fail
R13: pass

Note on `R5: fail` — the consensus rubric supplied to Alice numbers its rules
R1-R4 and R6-R13 and defines no R5. Her line is the retry-policy's "a rule you
cannot evaluate counts as fail" applied to a rule that does not exist in the set.
It is a verdict-set artifact, not a finding, and raises no issue row.

## Blake (blind lens, PRD-only)

[BLAKE] 🟠 Phase 2 task 1 acceptance is not met. The newest probe evidence (receipt package_revision 63fc135) shows Claude and Codex ended in `preparation_failed`, so no host was invoked. Both Copilot-Gemini runs got `shell_execution_denied`. Every capability is `not_observed`, so identity, isolation, interception and resource containment were never shown on a real host. | File: tools/autopilot/probe-host.py:436 | Task: Phase 2 task 1
[BLAKE] 🟠 Role resolution and `--resolve-roles` credit capabilities from adapter constants. `resolve_profile` builds `implemented` from each adapter's `IMPLEMENTED_CAPABILITIES`. `--resolve-roles` passes `observed=None`. Doctor reported both profiles `resolvable` with no probe evidence at all. | File: plugins/autopilot/scripts/roles.py:132 | Task: Phase 1 task 3
[BLAKE] 🟠 Duty coverage says "intercepted" for Claude (all nine duties) and Codex (seven). It is derived from HOOK_REGISTRATIONS, not observed. The bundles also say `activated: false`, and plugin.json has no hooks field. `host_duty_coverage` uses these strings to unblock implementor roles. The PRD says to retain Claude hooks through supported packaging and prove interception. Nothing shipped registers the hooks, and no real run proved interception. | File: plugins/autopilot/compatibility/claude.json:12 | Task: Phase 1 task 2
[BLAKE] 🟡 Reviewer roles on Gemini and Codex resolve with only identity and isolation as requirements. The PRD asks for "input/guard requirements" for the Claude-free profile. Gemini has no guard registration surface, and the doubt reviewer on Gemini resolves anyway. The Gemini guard gap is not reported as a role blocker. | File: plugins/autopilot/contracts/hosts.json:21 | Task: Phase 1 task 3
[BLAKE] 🟡 `run_hook` always passes `seam=None`. In a bound session, Skill, Stop, SessionStart and every push therefore refuse with `missing_controller_seam`. In an unbound session the stateful and controller-keyed duties are skipped, so a push there is not guarded by the hook. | File: plugins/autopilot/scripts/interception.py:268 | Task: Phase 1 task 2
[BLAKE] 🟡 `--request-job` picks the host by looping over every adapter, which imports claude.py first. That weakens the shared-core-without-Claude claim for the CLI path. A stray CLAUDE_CODE_SESSION_ID in a Codex session also selects claude. `--close-child` hardcodes the "claude" parent. | File: plugins/autopilot/scripts/autopilot.py:240 | Task: Phase 1 task 1
[BLAKE] 🟡 test_helper_provenance_real.py still subtracts `AP00014_TARGETS` from the "other assets" hash (line 268). The PRD says no "AP00014 exclusions". The rows are checked separately at lines 525-556, so this looks like a legitimate partition rather than a blanket exemption. A strict reading could still object. | File: tests/autopilot/test_helper_provenance_real.py:268 | Task: Phase 2 task 3
[BLAKE] ⚪ `--record-session` and `--resolve-roles` are added to the production CLI mainly to serve the probe harness and doctor. The PRD names no flags. | File: plugins/autopilot/scripts/autopilot.py:101 | Task: general
[BLAKE] ⚪ The Gemini adapter hardcodes the model `gemini-4-neon` and the session variable COPILOT_AGENT_SESSION_ID. I could not verify either against a real host. | File: plugins/autopilot/scripts/gemini.py:37 | Task: Phase 1 task 3
[BLAKE] ⚪ `is_git_push("git commit -m push")` returns True. This is a conservative false positive that only costs a seam call, so it is acceptable. | File: plugins/autopilot/scripts/guards.py:588 | Task: Phase 1 task 2

Blake also verified, with no defect raised: no plugin script spawns a provider
CLI (only git probes and the caller-supplied `--verify` argv, pinned by
tripwires at `test_jobs.py:638`); job requests require tier and effort, bound
inputs by sha256 and carry ancestry, with the recursion bound enforced three
independent ways; native-child cleanup writes once with `O_NOFOLLOW`; guards
fail closed on malformed verdicts, a missing seam and mistyped context, and
absolute and relative document paths decide alike; the Claude-free resolver
adds a `claude_excluded` blocker; and the changelog is honest that no host is
certified.

B1: fail
B2: pass
B3: pass
B4: pass
B5: pass
B6: pass
B7: pass
B8: pass
B9: pass
B10: pass
B11: pass
B12: pass
B13: pass
B14: pass
B15: pass
B16: fail
B17: pass
B18: pass
B19: pass

## Bob (doubt + de-slop lens, Claude fallback lane)

Bob verified all three completed tasks hold: the nine repair commits are
ancestors of HEAD and `git diff --name-status 925a5ac..HEAD` names no code
bytes; all 18 paths the host receipt lists are byte-identical between its
`package_revision` and HEAD, with `assert_refreshed_evidence` enforcing that via
`git show <revision>:<path>`; and the three archived review files hash exactly to
the `MOVED.md` table and to `git show 37803bb:<old path>`, a byte-identical move
with no `00014-...-v2-review-*.md` left at the non-archive path.

[BOB] 🟡 `_existing_dir` joins the normalized token to `project_root`, but `_normalize_rel` may have rebased that token on an ancestor git top-level, so an absolute store-directory operand (`git add /repo/docs/dev/project-management/prds/wip`) is denied whenever `project_root` is a subdirectory of the repo | File: plugins/autopilot/scripts/guards.py | Task: 1
[BOB] 🟡 `is_git_push`'s command-substitution shortcut tests `"push" in command.translate(_QUOTE_CHARS)` as a substring, so `pushd $(mktemp -d)` and an `echo` of a substitution piped to `rg pushed` are classified as pushes; with `run_hook` passing `seam=None` in a bound session that refuses unrelated Bash work | File: plugins/autopilot/scripts/guards.py | Task: 1
[BOB] 🟡 `is_git_push` is 51 lines, over the 50-line limit, and carries three overlapping detectors (the `$(`-anywhere shortcut, `_is_push_like`, the punctuation-aware token scan) in one function | File: plugins/autopilot/scripts/guards.py | Task: 1
[BOB] 🟡 `validate_host_receipts` checks only `passed > 0`, never `failed` or `exit_code`, although the §12 task shape carries both; this is the exact gap that let a receipt recording seven failures and exit 1 be cited as `passed` delivery evidence in an earlier cycle | File: tools/autopilot/helper_map_successor.py | Task: 2
[BOB] 🟡 `test_rejecting_a_later_bundle_leaves_no_partial_write_of_an_earlier_one` asserts only `returncode != 0` plus an intact victim, and the replay shows it passing against the pre-change code, so it does not pin the containment refusal it names | File: tests/autopilot/test_compatibility_path_containment.py | Task: 1
[BOB] ⚪ `MOVED.md` records the gated revision as "2282 passed, 1 xfailed, zero skips" without naming the `AUTOPILOT_SOURCE_ROOT` precondition, while this cycle's gate at identical code bytes reports 1 skipped | File: docs/dev/project-management/reviews/archive/00014-v2-attempt-2/MOVED.md | Task: 3
[BOB] ⚪ Every fail-first replay row this cycle names subTest-using tests, the already-refuted replay-tool artifact: `RESULT_RE` in the installed `replay_tests_against_base.py` has no `SUBFAIL` alternative, so a subtest failure at base reads as a pass | File: N/A | Task: general
[BOB] ⚪ `_run_saga_body` is 56 lines, over the 50-line limit | File: plugins/autopilot/controller/autopilot_state/files.py | Task: general
[BOB] ⚪ `NEW_MODULE_FILES` still lists the seven v1 modules only, so the `no_coordinator_runtime_in_plugin` scan never reads `interception.py` (the package's only `while True:`) or `roles.py` | File: tests/autopilot/test_compatibility.py | Task: general
[BOB] ⚪ The shipped Codex hook asset resolves `${AUTOPILOT_PLUGIN_ROOT}`, which no real Codex session sets; README states the launching environment must set it and the registration is `activated: false` | File: plugins/autopilot/compatibility/codex/hooks.json | Task: general
[BOB] ⚪ No real-host probe observed any capability at the tested revision; identity, isolation and interception are unobserved on every host and the receipt records `unavailable` honestly | File: docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json | Task: 2
[BOB] ⚪ The gate carries 1 skip (`test_source_audit_accepts_the_generated_map`, needs the frozen source checkout) and 1 strict xfail (`review acceptance deferred to AP 00020`, owned by closed PRD 00019) | File: tests/autopilot/test_helper_provenance_real.py | Task: general

### Doubt lens buckets

FIX:
- `_existing_dir` stats against the wrong root after an ancestor rebase — plugins/autopilot/scripts/guards.py:236 — have `_normalize_rel` return the root it rebased on and stat against that, or stat `cleaned` directly when `posixpath.isabs(cleaned)`; add a case with `project_root` set to a repo subdirectory and an absolute allowed store directory
- `is_git_push` substring shortcut flags `pushd`/`pushed` plus any substitution — plugins/autopilot/scripts/guards.py:567 — use `_WORD_PUSH.search(command.translate(_QUOTE_CHARS))` instead of the `in` test; the one source-parity case that needs this branch still matches `\bpush\b`, and a quote-split `push` still matches after quote stripping; add `pushd $(mktemp -d)` to the negative table in tests/autopilot/test_interception_push_grammar.py
- `is_git_push` is 51 lines with three detectors — plugins/autopilot/scripts/guards.py:546 — extract the per-segment token scan (lines 572-589) into `_segment_names_git_push(segment) -> bool`; behavior-preserving and brings the function under the limit
- Host-receipt validation ignores `failed` and `exit_code` — tools/autopilot/helper_map_successor.py:115 — add the check inside `validate_host_receipts` only, not in `validate_receipts`: the 00013 helper receipt legitimately records `failed: 24, exit_code: 1` and must stay byte-identical; every task in the current AP00014 receipt already has `failed: 0, exit_code: 0`, so the guard is non-breaking; add a reject test
- The partial-write containment test cannot distinguish a containment refusal from any other nonzero exit — tests/autopilot/test_compatibility_path_containment.py:125 — assert the refusal text as well, so the case fails if the build aborts for an unrelated reason

VERIFY:
- `MOVED.md` states "zero skips" for the gated revision while this cycle's gate at identical bytes reports 1 skipped — re-run the gate with `AUTOPILOT_SOURCE_ROOT` naming the frozen claude-autopilot checkout and confirm 2282 passed / 0 skipped; if that checkout is unavailable, amend `MOVED.md:46` to name the variable as the precondition for the zero-skip count. **Not queued: command shape** — the check's command carries an unresolved placeholder for the frozen checkout path, so it is not an exact runnable command line. It stays an ordinary finding (row R16) and is classified below.

KNOWN:
- All fail-first replay rows are the subTest artifact — out of scope: the defect is in the installed autopilot plugin's `replay_tests_against_base.py` (`RESULT_RE` lacks `SUBFAIL`), not in this repo; already refuted at the source in a prior cycle
- `_run_saga_body` at 56 lines — out of scope: settled single-voice in a prior cycle, and the file belongs to closed PRD 00019
- `NEW_MODULE_FILES` omits `interception.py` and `roles.py` — out of scope: settled single-voice in a prior cycle, and the widened scenario deliberately excludes `while True` as a bounded idiom with that reason written in the test
- The Codex asset's `${AUTOPILOT_PLUGIN_ROOT}` — out of scope: settled, and hook activation is assigned to the publication/installation PRD; both registrations declare `activated: false`
- No real-host capability observation — out of scope: settled-deferral; final-byte host certification belongs to AP 00017
- The 1 skip and 1 strict xfail — out of scope: the skip is environmental and was separately re-run green with the variable set; the xfail is PRD 00019's recorded deferral to AP 00020

R1: pass
R2: fail
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: pass
R10: pass
R11: pass
R12: fail
R13: pass

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Carl (UI & design lens)

Backend `copilot`, model `gemini-3.8-flash`. Carl read the review context and
pack, inspected `guards.py`, measured every changed Python and test file, and
ran `scripts/validate.py`, the validator unit tests, the full `tests/autopilot`
suite and several narrow file subsets. This diff has no user interface surface,
so his specialist lens found nothing to raise there; he reports one code-quality
finding.

[CARL] 🟡 Function is_git_push is 51 lines, exceeding the 50-line limit; extract segment token inspection into a helper | File: plugins/autopilot/scripts/guards.py:546 | Task: 1

R1: pass
R2: pass
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: pass
R10: pass
R11: pass
R12: fail
R13: pass

## Mechanical test checks (absorbed)

The staged context's two mechanical blocks (`detect_tautological_tests.py` and
`replay_tests_against_base.py`) contributed 12 `[MECH]` lines. Eleven enter the
table below as rows R23-R33; the twelfth (the
`test_compatibility_path_containment.py` replay row) names the same file and the
same test as Bob's row R10, so it folds into R10 and adds `mech-check` to that
row's finders rather than creating a duplicate row.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [3/4] | 🟡 | `is_git_push` is 51 lines (def to last return, mechanical count) and breaks the 50-line limit. The cycle-3 R11 repair added the `_split_segments`, `_is_push_like` and early-return code to it. Move the per-segment tokenize and `git ... push` scan (lines 572-589) into a helper such as `_segment_names_git_push(segment)`. That leaves `is_git_push` as split, then loop, then indirect-marker fallback, and changes no behavior. | plugins/autopilot/scripts/guards.py:546 | general | ALICE, BOB, CARL |
| R2 | [1/4] | 🟠 | Duty coverage says "intercepted" for Claude (all nine duties) and Codex (seven). It is derived from HOOK_REGISTRATIONS, not observed. The bundles also say `activated: false`, and plugin.json has no hooks field. `host_duty_coverage` uses these strings to unblock implementor roles. The PRD says to retain Claude hooks through supported packaging and prove interception. Nothing shipped registers the hooks, and no real run proved interception. | plugins/autopilot/compatibility/claude.json:12 | Phase 1 task 2 | BLAKE |
| R3 | [2/4] | 🟡 | The R11 repair leaves the old indirect-marker fallback only partly needed. The early return at line 567 now catches every `$(` or backtick command that contains `push`. `_is_push_like` also covers `eval`, `xargs`, `sh -c` and the other push-capable executables. The comment "a substitution's own segments are split apart above" reads backwards, because the check runs after the split. Fold the early return into `_is_push_like`, or drop the markers it already covers from `_INDIRECT_MARKERS`. Reword the comment either way. | plugins/autopilot/scripts/guards.py:567 | general | ALICE, BOB |
| R4 | [1/4] | 🟡 | Reviewer roles on Gemini and Codex resolve with only identity and isolation as requirements. The PRD asks for "input/guard requirements" for the Claude-free profile. Gemini has no guard registration surface (every duty is blocked in compatibility/gemini.json), and the doubt reviewer on Gemini resolves anyway. Eve is bound to gemini and resolves, while Carl is dropped silently by the `gemini_cli_available` predicate. Doctor still reports the profile `resolvable` in that case. The Gemini guard gap is not reported as a role blocker. | plugins/autopilot/contracts/hosts.json:21 | Phase 1 task 3 | BLAKE |
| R5 | [1/4] | 🟡 | `--request-job` picks the host by looping over every adapter, which imports claude.py first. That weakens the shared-core-without-Claude claim for the CLI path. A stray CLAUDE_CODE_SESSION_ID in a Codex session also selects claude. `--close-child` hardcodes the "claude" parent. | plugins/autopilot/scripts/autopilot.py:240 | Phase 1 task 1 | BLAKE |
| R6 | [1/4] | 🟡 | test_helper_provenance_real.py still subtracts `AP00014_TARGETS` from the "other assets" hash (line 268). The PRD says no "AP00014 exclusions". The rows are checked separately at lines 525-556, so this looks like a legitimate partition rather than a blanket exemption. A strict reading could still object. | tests/autopilot/test_helper_provenance_real.py:268 | Phase 2 task 3 | BLAKE |
| R7 | [1/4] | 🟡 | `_existing_dir` joins the normalized token to `project_root`, but `_normalize_rel` may have rebased that token on an ancestor git top-level, so an absolute store-directory operand (`git add /repo/docs/dev/project-management/prds/wip`) is denied whenever `project_root` is a subdirectory of the repo | plugins/autopilot/scripts/guards.py | 1 | BOB |
| R8 | [2/4] | 🟡 | `is_git_push`'s command-substitution shortcut tests `"push" in command.translate(_QUOTE_CHARS)` as a substring, so `pushd $(mktemp -d)` and an `echo` of a substitution piped to `rg pushed` are classified as pushes; with `run_hook` passing `seam=None` in a bound session that refuses unrelated Bash work | plugins/autopilot/scripts/guards.py | 1 | BOB, ALICE |
| R9 | [1/4] | 🟡 | `validate_host_receipts` checks only `passed > 0`, never `failed` or `exit_code`, although the §12 task shape carries both; this is the exact gap that let a receipt recording seven failures and exit 1 be cited as `passed` delivery evidence in an earlier cycle | tools/autopilot/helper_map_successor.py | 2 | BOB |
| R10 | [1/4] | 🟡 | `test_rejecting_a_later_bundle_leaves_no_partial_write_of_an_earlier_one` asserts only `returncode != 0` plus an intact victim, and the replay shows it passing against the pre-change code, so it does not pin the containment refusal it names | tests/autopilot/test_compatibility_path_containment.py | 1 | BOB, mech-check |
| R11 | [1/4] | ⚪ | The handler in `main` catches every `OSError` from the pinned writes and unlinks, then prints "refusing to write outside the validated tree". A disk-full, permission or EIO error gets the same label, which hides the real cause and mislabels it. Print the exception class or errno for the non-symlink cases, or catch only the ELOOP/ENOTDIR/ENOENT cases the swap produces. | tools/autopilot/build-compatibility.py:311 | general | ALICE |
| R12 | [1/4] | ⚪ | A failure partway through the write loop leaves earlier bundles already replaced, so the tree is half-regenerated. `_write_pinned` cleans up only its own temp file. The no-partial-write test covers planning-time aborts only. Record this as a known limit, or plan all writes before replacing any. | tools/autopilot/build-compatibility.py:303 | general | ALICE |
| R13 | [1/4] | ⚪ | `--record-session` and `--resolve-roles` are added to the production CLI mainly to serve the probe harness and doctor. The PRD names no flags. | plugins/autopilot/scripts/autopilot.py:101 | general | BLAKE |
| R14 | [1/4] | ⚪ | The Gemini adapter hardcodes the model `gemini-4-neon` and the session variable COPILOT_AGENT_SESSION_ID. I could not verify either against a real host. The probe evidence suggests Copilot is reachable but denied shell. | plugins/autopilot/scripts/gemini.py:37 | Phase 1 task 3 | BLAKE |
| R15 | [1/4] | ⚪ | `is_git_push("git commit -m push")` returns True. This is a conservative false positive that only costs a seam call, so it is acceptable. | plugins/autopilot/scripts/guards.py:588 | Phase 1 task 2 | BLAKE |
| R16 | [1/4] | ⚪ | `MOVED.md` records the gated revision as "2282 passed, 1 xfailed, zero skips" without naming the `AUTOPILOT_SOURCE_ROOT` precondition, while this cycle's gate at identical code bytes reports 1 skipped; the review context's own Test gate block says "counts unavailable" | docs/dev/project-management/reviews/archive/00014-v2-attempt-2/MOVED.md | 3 | BOB |
| R17 | [1/4] | ⚪ | Every fail-first replay row this cycle names subTest-using tests (test_doctor, test_compatibility, test_facade, test_guards_pure_duties, test_hosts_contract, test_compatibility_path_containment), the already-refuted replay-tool artifact: `RESULT_RE` in the installed `replay_tests_against_base.py` has no `SUBFAIL` alternative, so a subtest failure at base reads as a pass | N/A | general | BOB |
| R18 | [1/4] | ⚪ | `_run_saga_body` is 56 lines, over the 50-line limit | plugins/autopilot/controller/autopilot_state/files.py | general | BOB |
| R19 | [1/4] | ⚪ | `NEW_MODULE_FILES` still lists the seven v1 modules only, so the `no_coordinator_runtime_in_plugin` scan never reads `interception.py` (the package's only `while True:`) or `roles.py` | tests/autopilot/test_compatibility.py | general | BOB |
| R20 | [1/4] | ⚪ | The shipped Codex hook asset resolves `${AUTOPILOT_PLUGIN_ROOT}`, which no real Codex session sets (Codex exports `PLUGIN_ROOT` and `CLAUDE_PLUGIN_ROOT`); README states the launching environment must set it and the registration is `activated: false` | plugins/autopilot/compatibility/codex/hooks.json | general | BOB |
| R21 | [1/4] | ⚪ | No real-host probe observed any capability at the tested revision; identity, isolation and interception are unobserved on every host and the receipt records `unavailable` honestly | docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json | 2 | BOB |
| R22 | [1/4] | ⚪ | The gate carries 1 skip (`test_source_audit_accepts_the_generated_map`, needs the frozen source checkout) and 1 strict xfail (`review acceptance deferred to AP 00020`, owned by closed PRD 00019) | tests/autopilot/test_helper_provenance_real.py | general | BOB |
| R23 | [1/4] | 🟡 | test_finish_rejects_an_inprogress_status_from_an_earlier_lease_epoch has no assertion: it only proves the code does not raise | tests/autopilot/test_controller_rework13_recovery.py:158 | general | mech-check |
| R24 | [1/4] | 🟡 | test_enter_captures_the_head_commit_of_a_repository_whose_refs_are_packed hedges with `or`: either outcome satisfies it | tests/autopilot/test_cycle2_entry_tasks.py:120 | general | mech-check |
| R25 | [1/4] | 🟡 | 3 touched test(s) pass against the pre-change code: test_scrubbed_and_authenticated_envs_reach_the_child_process, test_aborting_build_leaves_no_bundle_behind_for_any_declared_host, test_readme_and_changelog_state_the_registration_is_not_activated | tests/autopilot/test_compatibility.py | general | mech-check |
| R26 | [1/4] | 🟡 | 2 touched test(s) pass against the pre-change code: test_malformed_workflow_fields_are_rejected, test_workflow_default_matches_frozen_initial_state | tests/autopilot/test_controller_protocol.py | general | mech-check |
| R27 | [1/4] | 🟡 | 5 touched test(s) pass against the pre-change code: test_bundle_schema_permits_every_runtime_capability, test_bundle_schema_permits_every_runtime_operation, test_workflow_schema_permits_an_empty_tasks_or_jobs_array_too, test_installed_bundle_capabilities_equal_runtime_discovery, test_installed_bundle_operations_equal_runtime_discovery | tests/autopilot/test_controller_rework13_contracts.py | general | mech-check |
| R28 | [1/4] | 🟡 | 2 touched test(s) pass against the pre-change code: test_evidence_with_a_missing_or_misshapen_field_reports_no_capability, test_gemini_evidence_without_a_usable_invocation_list_does_not_crash_diagnosis | tests/autopilot/test_doctor.py | general | mech-check |
| R29 | [1/4] | 🟡 | 1 touched test(s) pass against the pre-change code: test_diagnose_reports_simulation_apart_from_observation | tests/autopilot/test_facade.py | general | mech-check |
| R30 | [1/4] | 🟡 | 22 touched test(s) pass against the pre-change code: test_absolute_and_relative_spellings_decide_alike, test_an_absolute_path_outside_the_root_keeps_the_whole_path_check, test_an_equivalent_project_root_subdirectory_still_denies, test_command_mode_allows_a_command_that_touches_no_lifecycle_path, test_command_mode_allows_each_extensionless_meta_keeper, test_command_mode_allows_naming_a_store_directory_with_no_file_segment +16 more | tests/autopilot/test_guards_pure_duties.py | general | mech-check |
| R31 | [1/4] | 🟡 | 13 touched test(s) pass against the pre-change code: test_accepts_every_valid_name_status_reason_combination, test_rejects_a_name_outside_capability_names, test_rejects_a_reason_on_any_status_other_than_unavailable, test_rejects_a_status_outside_capability_statuses, test_rejects_an_unavailable_status_without_an_allowed_reason, test_accepts_every_host_source_and_boundary_session_id +7 more | tests/autopilot/test_hosts_contract.py | general | mech-check |
| R32 | [1/4] | 🟡 | 2 touched test(s) pass against the pre-change code: test_prepare_accepts_a_source_tree_whose_symlink_stays_inside_it, test_prepare_rejects_a_source_tree_whose_symlink_escapes_outside_it | tests/autopilot/test_probe_host_resource_containment.py | general | mech-check |
| R33 | [1/4] | 🟡 | 3 touched test(s) pass against the pre-change code: test_bare_backed_root_without_git_context_is_refused, test_git_dir_and_work_tree_come_as_a_pair | tests/autopilot/test_verify_bare_worktree.py | general | mech-check |

### Auto-dismissed (ledger)

The consolidator's `--ledger-dismiss BLAKE` filter removed three of Blake's rows
as settled. Reproduced here so a wrong dismissal is visible rather than silent;
all three are correct in substance, and the first one's stated reason is
imprecise and is restated below.

- [BLAKE] 🟠 Phase 2 task 1 acceptance is not met — the newest probe evidence shows Claude and Codex ended in `preparation_failed`, both Copilot-Gemini runs got `shell_execution_denied`, and every capability is `not_observed`. | File: tools/autopilot/probe-host.py:436 — **dismissal correct, reason restated.** The ledger labelled it "duplicate of R17", which names a prior cycle's ref and reads as a non-reason here. The real ground is a settled deferral: `990968dc58b8-dd0` in `00014-v2-finding-dispositions.md` records the real-host row as `D (live certification)` owned by **AP 00017**, with fresh evidence re-run at `63fc135` on 2026-11-29, and the PRD's own clause requires real-host unavailability to be *recorded explicitly*, which the receipt does (`real_host.status: unavailable`). Bob reaches the same conclusion independently at ⚪ (row R21).
- [BLAKE] 🟠 Role resolution and `--resolve-roles` credit capabilities from adapter constants. | File: plugins/autopilot/scripts/roles.py:132 — settled: ledger cycle-1 settled-deferral on `doctor.py:101` and cycle-2 on `hosts.py:146`; cycle-3 decision R3 plus v1c2-R10 make a static capability status a hint and the live probe the authority, and `certified` stays false.
- [BLAKE] 🟡 `run_hook` always passes `seam=None`, so a bound session refuses with `missing_controller_seam`. | File: plugins/autopilot/scripts/interception.py:268 — settled: cycle-3 decision R5; design §8 requires unbound hooks to skip controller-keyed duties and bound hooks to refuse without a seam, and AP 00016 owns the seam.

Verdict: 33 findings
Tests: 2281 passed, 0 failed, 1 skipped (suite run this cycle)
