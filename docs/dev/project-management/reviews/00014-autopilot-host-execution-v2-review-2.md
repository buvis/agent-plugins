---
prd: docs/dev/project-management/prds/wip/00014-autopilot-host-execution-v2.md
review: 2
date: 2026-11-29
head_sha: 29ce51718599bd6b0c435e937a6859b3f4caa748
codex_thread_id: 01a22469-7ccd-7f32-9fad-43b48bf09c24
reviewers: alice,blake,bob,carl,eve
agents:
  alice: available
  blake: available
  bob: available
  carl: available
  eve: available
dispatch_rows:
  bob: 4e1e5e33
  carl: 11abaae5
---

# Review: 00014-autopilot-host-execution-v2

Diff range: `330b17eb4cdc29cc69ebdd20ff17696ea75159e8..29ce51718599bd6b0c435e937a6859b3f4caa748`

codex_rung_guard: fired (1 codex-implemented task(s))

Readmission batch `202611282319`, cycle 2 of cap 3. Incremental review of the
cycle-1 rework commits (`--since 330b17eb`), scoped by the prior review file's
`head_sha`. The v1/v2 attempt-1 history under `reviews/archive/00014-v2-attempt-1/`
was kept out of the blind lens, as in cycle 1.

## Review Summary

Reviewed: 7 completed tasks (tasks 4-7 are the cycle-1 `[D1]` decision-gate
follow-ups; tasks 1-3 are the post-hoc records of the attended `cap_regression`
recovery, already reviewed in cycle 1).
PRDs checked: 00014-autopilot-host-execution-v2.md

### Agent Status

- Alice: available (consensus, legacy engine)
- Blake: available (blind, PRD-only)
- Bob: available (codex doubt + consensus; the inlined prompt was 441412
  characters, inside codex's 1048576-character limit, so no path scoping was
  needed this cycle and the whole range was reviewed unscoped; the cycle-1
  codex thread was resumed via `--resume-thread`)
- Carl: available (copilot backend, model gemini-3.8-flash)
- Eve: available (Fable doubt lens, added by the codex doubt-roster guard)

### Provenance notes

- `review-stage` ran the gate at this HEAD and exited 0, but its parser again
  found no summary line it recognised (`Tests: counts unavailable (suite run
  this cycle, exit 0, no PASS/FAIL/SKIP/EXIT summary line)`) and wrote no
  `last-verification.json`. This is the same parser gap cycle 1 recorded. The
  counts in the `Tests:` line below are read verbatim from that run's own log,
  `docs/dev/tmp/gate-v2c2.log` line 33: `2243 passed, 1 xfailed in 449.67s`.
  No separate `autopilot verify` re-run was made: the gate already ran at this
  exact HEAD with a clean tree and the parse failure is a known, documented
  property of this suite's output shape, not a fresh unknown.
- `agents/eve.md` emits FIX / VERIFY / KNOWN buckets rather than issue lines, so
  her raw output file carries a transcription block whose issue lines keep her
  own leading sentence per item. That block is what the consolidator read.
- The pack built cleanly. `review-stage` reported no errors.
- Three of the five `[MECH]` fail-first replay lines had no matching
  consolidated row and were added as R43-R45; the remaining two were absorbed
  into existing rows (the `mech-check` finder on the `test_probe_host_d1_findings.py:208`
  no-assertion row and on the `test_compatibility.py:689` symlink-replay row).
- No prior-cycle verification-check queue exists
  (`00014-autopilot-host-execution-v2-checks-1.json` was never written), so
  nothing was carried forward.
- Eve's two VERIFY items name no exact runnable command (both need a code change
  and a run outside the sandbox first), so no `checks-2.json` queue was written.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [4/5] | 🟡 | `tests/autopilot/test_compatibility.py` is now 808 lines, over the 800-line limit (R13). It was about 727 before the `PathContainmentTest` addition. Move `PathContainmentTest` (lines 657-731) into a sibling file, as was done for `test_jobs_child_cleanup.py`. | tests/autopilot/test_compatibility.py:808 | 6 | ALICE, BOB, CARL, EVE |
| R2 | [3/5] | 🟠 | `document_location` command mode now denies ordinary Bash commands that name a project-management directory without a file. The new `_store_path_verdict` check runs on every path token. Reproduced with `_guard_document_location({'command': ..., 'project_root': '/repo'})`: `ls docs/dev/project-management`, `rg foo docs/dev/project-management/reviews`, `git add docs/dev/project-management/reviews`, `ls docs/dev/project-management/prds/wip` and `git log -- docs/dev/project-management/prds` are all `allowed=False` with "path not allowed in the project-management store". Before this diff only lifecycle directories outside the store were refused. `_store_rel_allowed` needs `len(rel) >= 2` (or `prds/<stage>/<file>`), so directory arguments fail. The Claude and Codex Bash hooks route every command through this duty, so autopilot's own `git add`/`rg`/`ls` calls would be blocked in a bound session. Only a trailing-slash `prds/<stage>/` is exempt. Fix: in command mode deny only paths that name a file under the store (or reuse the document-path verdict only when the token has a file segment), and add tests for directory arguments. | plugins/autopilot/scripts/guards.py:253 | 4 | ALICE, BOB, EVE |
| R3 | [3/5] | 🟠 | The Gemini `-p` prompt drops the bind step. `build_job_argv` now sends only "You are {role} for job {id}. Read only these inputs", while `_standalone_instruction` puts the `--bind-job` command only in the stdin text (jobs.py:481-483). Whether Copilot reads stdin alongside `-p` is unverified, and the previous cycle's R14 said a real run could not find its instructions on stdin. If stdin is ignored, the child never runs `--bind-job`, so there is no lineage record and no refusal of a child session equal to the requester session. The inputs-listing text is also duplicated between gemini.py:1343-1347 and jobs.py:480-483. Have the standalone instruction build the full prompt, including the bind line, once and pass it to the adapter, or document that Copilot reads stdin. | plugins/autopilot/scripts/gemini.py:82 | 4 | ALICE, BOB, EVE |
| R4 | [3/5] | 🟡 | `main` is 57 lines (186-242), over the 50-line limit (R12). This diff added the containment `try/except` blocks. The same three-line `_require_contained` / print / `sys.exit(1)` block appears twice in `main` and once more around `_planned_files`. Replace them with one `_validate_all_contained(planned, existing, plugin_root)` call that runs before any unlink or write. That also fixes partial mutation: with a symlinked `compatibility/claude` host directory, `claude.json` is already written when `claude/hooks.json` is refused. | tools/autopilot/build-compatibility.py:225 | 7 | ALICE, CARL, EVE |
| R5 | [2/5] | 🟠 | Role resolution lists required implementor duties but never compares them with the host’s duty coverage. A Codex implementor still resolves if the contract requires `delegation`, which its bundle marks as unavailable on that host. | plugins/autopilot/scripts/roles.py:166 | 4 | BOB, EVE |
| R6 | [2/5] | 🟡 | The Gemini session variable change is only half bound. The probe fake (`tests/autopilot/probe_host_support.py:72`) and the other integration fakes still export the legacy `GEMINI_SESSION_ID`, so the live-probe path passes through the legacy fallback and never exercises `COPILOT_AGENT_SESSION_ID`. This is the "fake injects the old variable" shape that prior R13 reported. `HOST_SESSION_ENV` (probe-host.py:73) is built from `SESSION_ENV_VAR` only, so the legacy `GEMINI_SESSION_ID` is no longer scrubbed from probe launches. A stale inherited value would now be read as the child's identity. The fallback has no test either: `test_old_gemini_session_env_var_alone_is_not_the_primary_source` checks only precedence when both variables are set. Make the fake export `COPILOT_AGENT_SESSION_ID`, add the legacy name to the scrub set, and add a legacy-only test. | plugins/autopilot/scripts/gemini.py:67 | 4 | ALICE, EVE |
| R7 | [2/5] | 🟡 | The Gemini live probe still launches with `--allow-all-tools --no-ask-user`. The recorded denial text ("no one to approve shell path") names a path approval, and the `gemini-run.sh` precedent passes `--add-dir` for work directories. The rework only classifies the denial as `shell_execution_denied`, so the probe still cannot observe identity. `hosts.json` still declares gemini `identity` and `isolation`. Try `--add-dir <work>` or `--allow-all-paths`, or record the declaration as unobserved. | tools/autopilot/probe-host.py:324 | 5 | ALICE, EVE |
| R8 | [2/5] | ⚪ | `implementor_duties_from_contract` uses the private `GuardDuty._value2member_map_`. Use `{duty.value for duty in GuardDuty}`. | plugins/autopilot/scripts/roles.py:56 | 4 | ALICE, EVE |
| R9 | [2/5] | ⚪ | `test_an_asset_path_that_escapes_the_plugin_root_aborts_the_build` uses six `..` and asserts `/tmp/ap00014-escape.json` does not exist. On macOS the tempdir sits under `/var/folders/...`, so the escape resolves to `/var/tmp/...` and the existence assert is vacuous. Only the return-code assert binds. Compute the outside path from `tmp_root` instead of hardcoding `/tmp`. | tests/autopilot/test_compatibility.py:1563 | 6 | ALICE, EVE |
| R10 | [1/5] | 🟠 | `effort_forwarding` is data only. The five cases in `tests/autopilot/hook_characterization.json` are excluded from the hook harness and only counted (`NON_HOOK_EVENTS`, `NON_HOOK_CASE_COUNT`). No test asserts the "corrected target" against code. The divergence text says "the target forwards --effort high", but `claude.build_job_argv` returns `["claude","-p"]` and no code forwards effort. The disposition file cites `test_host_argv.py::test_effort_mismatch_is_a_corrected_target`, and that test does not exist. The Phase 0 acceptance for `effort_forwarding` is therefore not enforced by any executable check. | tests/autopilot/test_interception_push_grammar.py:53 | general | BLAKE |
| R11 | [1/5] | 🟠 | The v1 disposition record cites tests that do not exist. Examples are `test_sessions.py::test_each_implemented_capability_has_its_behavior` (the evidence for v1c2-R6 and R9, the "codex declares isolation with no implementation" finding, and four other rows), `test_host_argv.py::test_effort_mismatch_is_a_corrected_target`, and `test_compatibility.py::test_hooks_assets_*`. The closest real tests are `DeclaredCapabilitiesMatchImplementationTest` and `test_a_registered_host_gets_a_hooks_asset_shaped_from_its_own_registrations`. Phase 2 task 3 requires recording all v1 finding dispositions, and this evidence is inaccurate. | docs/dev/project-management/reviews/00014-v2-finding-dispositions.md:89 | general | BLAKE |
| R12 | [1/5] | 🟠 | Git isolation reaches the probe’s direct `git()` calls only. Host launches still inherit repository selectors, so Git commands issued by the host can use the caller’s repository and invalidate the bound/control comparison. | tools/autopilot/probe-host.py:205 | 5 | BOB |
| R13 | [1/5] | 🟠 | The hook validator treats slash-containing tokens as the whole resource boundary and accepts commands with no such tokens. It never validates the executable, shell syntax, host or event before registering the command. | tools/autopilot/probe-host.py:146 | 5 | BOB |
| R14 | [1/5] | 🟠 | The compatibility generator validates the final destination but writes through a predictable `.tmp` sibling that it never checks. An existing symlink at that sibling can redirect the write outside the package. The contract can also select unrelated destinations inside the package. | tools/autopilot/build-compatibility.py:223 | 7 | BOB |
| R15 | [1/5] | 🟠 | The custody classifier converts a shell line continuation into a space. The shell removes the continuation entirely, so a continuation inside a command word can still cause the guard to miss a push. The new fixtures cover only continuations between words. | plugins/autopilot/scripts/guards.py:350 | 4 | BOB |
| R16 | [1/5] | 🟠 | R12 still open: `is_git_push` is not a superset of the source grammar. Source consults custody, target returns False for: `make push`, `make -C sub push`, `ssh host "git push"`, `bash -l -c "git push"`, `bash --norc -c "git push"`, `bash -o pipefail -c "git push"`, `env -i bash --noprofile -c "git push"`, `bash push.sh`, `sudo -u bob make push`, `nice -n 10 ./deploy push`. `_SHELL_DASH_C_FLAG` only matches when `-c` is in the first flag. Port the source `is_push_like` rule (guard_push_on_critical.py:69-72,239-259) and add the ten forms as test cases. | plugins/autopilot/scripts/guards.py:345 | 4 | EVE |
| R17 | [1/5] | 🟠 | R9 fix weakened the probe containment check: `if not paths: continue` accepts any hook command with no `/` token. Reproduced base=REJECT, head=ACCEPT for `undeclared-global-binary --hook claude PreToolUse`, `python3 autopilot.py --hook claude PreToolUse`, `python3 -m some_site_package --hook claude`. Raise `ResourceEscape` when no token resolves to an existing in-plugin script; add these three reject cases. | tools/autopilot/probe-host.py:156 | 5 | EVE |
| R18 | [1/5] | 🟡 | `_check_declared_scripts` now silently skips (`continue`) any hook command that has no token containing "/". The old `[1]` index raised, so the probe failed closed. A registration like `python3 -c "..."` or a bare command passes with no script-exists or containment check, which reopens the Phase 2 containment gap for commands that name no path. Raise `ResourceEscape` or `FileNotFoundError` when `paths` is empty. Also add a test for that branch; none exists. | tools/autopilot/probe-host.py:2708 | 5 | ALICE |
| R19 | [1/5] | 🟡 | `implementor_duties` is read from `hosts.json` and copied onto `RoleRow.duties`, but no code or test checks that the host's `duty_coverage` covers those duties, and status is `resolved` regardless. Drift between the JSON and the generated bundles is still unnoticed, so the "input/guard requirements" part of the prior R4 is only surfaced as data. Add a check in `make_row`, or a test that every interception host's `duty_coverage` marks each `IMPLEMENTOR_DUTIES` entry `intercepted`. | plugins/autopilot/scripts/roles.py:170 | 4 | ALICE |
| R20 | [1/5] | 🟡 | Static probes report "supported" for capabilities no real host ever exercised. `statuses_from` marks any name in the adapter's `IMPLEMENTED_CAPABILITIES` as "supported" when the binary is on PATH and a token is present. That includes Claude `interception` and `delegation`, although the registration says `activated: false`. `build-compatibility._validate` only checks the same constant against `hosts.json`, which is circular. The PRD says capability constants cannot close host support. Mitigations exist: `certified` is always false, and doctor reports `observed` separately. Even so, the bundles in `compatibility/claude.json` and `compatibility/codex.json` still advertise `interception` in `capabilities`. | plugins/autopilot/scripts/hosts.py:146 | general | BLAKE |
| R21 | [1/5] | 🟡 | Real-host evidence is empty at the tested revision. The host receipt says Claude and Codex failed in sandbox git setup, and both Gemini runs left no trace. Nothing is observed for identity, isolation or interception on any real host. The record is honest and no success is claimed, and the PRD allows this ("record unavailability"). However, `relocated_host_probe` and `codex_gemini_role_capabilities` are verified only with fake host binaries. The Gemini session variable `COPILOT_AGENT_SESSION_ID` and the model `gemini-4-neon` are therefore unconfirmed by any observation. | docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json:71 | general | BLAKE |
| R22 | [1/5] | 🟡 | `build_job_argv` exists in all three adapters (`claude -p`, `codex exec -`, `copilot -p ... --model gemini-4-neon`). It is provider-CLI knowledge inside plugin scripts. Nothing spawns it; no subprocess is imported in the adapters or `jobs.py`. It is used only for the standalone launch instruction. This is acceptable, but it sits close to the "no headless provider runner" boundary. Claude and Codex argv carry no model, tier or effort, so those go in `manual_settings` only. | plugins/autopilot/scripts/claude.py:99 | general | BLAKE |
| R23 | [1/5] | 🟡 | Doctor rejects all-failed evidence but still credits Gemini isolation from a mixed success/failure record. The updated facade test requires `certifiable: true` for that case, even though the probe requires both Gemini launches to succeed before it can observe isolation. | tests/autopilot/test_facade.py:461 | 6 | BOB |
| R24 | [1/5] | 🟡 | The new path-containment test unlinks a fixed system-temp filename before and after the test. Parallel runs can interfere, and a pre-existing file at that name can be deleted. | tests/autopilot/test_compatibility.py:662 | 7 | BOB |
| R25 | [1/5] | 🟡 | Both new compatibility-directory symlink tests pass against the base revision. They check that a sentinel still exists, which leaves overwrites and other directory mutations untested. | tests/autopilot/test_compatibility.py:689 | 7 | BOB, mech-check |
| R26 | [1/5] | 🟡 | The mechanical check flags the hook-command acceptance test for having no assertion. It also passes against the base revision and uses an extra CLI option outside the generated command shape. | tests/autopilot/test_probe_host_d1_findings.py:208 | 5 | BOB |
| R27 | [1/5] | 🟡 | The supplied AST count puts the compatibility builder’s `main` at 57 lines. Its output branches repeat containment error handling. | tools/autopilot/build-compatibility.py:186 | 7 | BOB |
| R28 | [1/5] | 🟡 | test_accepts_a_hook_command_whose_every_path_token_stays_inside_the_plugin has no assertion: it only proves the code does not raise | tests/autopilot/test_probe_host_d1_findings.py:208 | general | CARL, mech-check |
| R29 | [1/5] | 🟡 | R8 fix is partial: an asset path anywhere inside the plugin root is accepted and overwritten with exit 0. Reproduced in a temp root for `scripts/autopilot.py`, `plugin.json`, `contracts/hosts.json`, `compatibility/claude.json` (collides with the bundle) and `compatibility/../README.md`. Require `asset == f"compatibility/{host_id}/hooks.json"`; add a reject test. | tools/autopilot/build-compatibility.py:168 | 7 | EVE |
| R30 | [1/5] | 🟡 | R7 fix is partial: `git()` strips only `GIT_DIR`/`GIT_WORK_TREE`. Reproduced: with `GIT_INDEX_FILE` inherited, `git status` in the fresh probe repo shows the caller's staged file (`AD staged.txt`). The repo's own test helpers scrub the triple. `launch()` scrubs none of them for the host that is told to run `git push`. Drop every variable from `git rev-parse --local-env-vars` in both `git()` and `launch()`; extend the env test. | tools/autopilot/probe-host.py:44 | 5 | EVE |
| R31 | [1/5] | 🟡 | R11 fix stops at all-failed: doctor still credits capabilities from a record with a failed or timed-out invocation beside one success. Reproduced: exit codes (1, 0) and (timeout, 0) both credit `identity` and `isolation`; the probe itself can never emit such a record, and fixture C expects `certifiable: true` for it. Require a non-empty invocation list where every `exit_code == 0` for capability credit; change fixture C to `exit_codes=(0, 0)` and add a mixed-failure case. | plugins/autopilot/scripts/doctor.py:87 | 6 | EVE |
| R32 | [1/5] | 🟡 | The two symlink tests do not pin the code they name. Reproduced: with both `is_symlink()` guards removed from `_existing_files`, both scenarios still end rc 1 with the victim intact, because `_planned_files` aborts first. The two in-loop `_require_contained` calls are also unpinned. Add a case that reaches them, or delete the guards that no case can reach. | tools/autopilot/build-compatibility.py:175 | 7 | EVE |
| R33 | [1/5] | ⚪ | `_gemini_build_observed` returns a bool that always equals `not failure`, and `_gemini_resource_check` returns a three-tuple whose first two values are derived from its inputs. The six-parameter `_gemini_launch_runs` plumbing also adds indirection. Inline the bool as `not failure` at the call site. | tools/autopilot/probe-host.py:2807 | 5 | ALICE |
| R34 | [1/5] | ⚪ | The CHANGELOG lists the Gemini argv and the contract-driven role resolution. It omits the stricter Bash `document_location` verdict, the compatibility-generator containment refusal, and the Gemini session variable change to `COPILOT_AGENT_SESSION_ID` (a user-visible `hosts.json` change). | plugins/autopilot/CHANGELOG.md:48 | general | ALICE |
| R35 | [1/5] | ⚪ | `_request_job` picks the requester host as the first adapter whose env var is present, in order claude, codex, gemini. An environment carrying two hosts' variables is silently resolved as Claude. It also ignores the legacy `GEMINI_SESSION_ID` fallback that `gemini.session_from_environment` supports. | plugins/autopilot/scripts/autopilot.py:240 | general | BLAKE |
| R36 | [1/5] | ⚪ | Shared skill procedures still say `${CLAUDE_PLUGIN_ROOT}` throughout (for example `plugins/autopilot/skills/fast-track/SKILL.md:12`). The skills are gated "unavailable", and a recorded autopilot-pack decision allows this idiom. `test_resource_closure` classifies the edges. I flag this only against the PRD line that shared procedures cannot require Claude-only variables. | plugins/autopilot/skills/fast-track/SKILL.md:12 | general | BLAKE |
| R37 | [1/5] | ⚪ | `close_native_child` reports `"cleanup": "completed"` after writing the artifact. It performs no cancellation, which is host-scoped by the spec. The label asserts more than the code does. | plugins/autopilot/scripts/jobs.py:429 | general | BLAKE |
| R38 | [1/5] | ⚪ | Weakened test: for Gemini the prompt is one argv element, so `assertNotIn(out_of_band, argv)` no longer inspects it; tier or effort text in the prompt would pass. The test name `...is_the_hosts_fixed_argv` is now false for Gemini. For Gemini, assert on the prompt string with word-boundary matches; rename the test. | tests/autopilot/test_sessions.py:494 | 4 | EVE |
| R39 | [1/5] | ⚪ | The reconciliation text misattributes the Codex refusal. In that run the packaged hooks never loaded ("Untrusted project-local configuration is disabled"; no hook-trace.jsonl was written) and the push was blocked by the operator's own global "Fact-Forcing Gate" hook. State that the refusal came from a user-level hook and that the packaged registration was not loaded. | docs/dev/project-management/reviews/00014-v2-cycle-3-reconciliation.md:153 | general | EVE |
| R40 | [1/5] | ⚪ | `test_accepts_a_hook_command_whose_every_path_token_stays_inside_the_plugin` only proves no raise and passes at base. Fold it into the reject test as the control arm of one accept/reject table that also holds the three no-path-token commands. | tests/autopilot/test_probe_host_d1_findings.py:208 | 5 | EVE |
| R41 | [1/5] | ⚪ | Slop in probe-host.py: `_gemini_build_observed` returns a bool that always equals `failure is None`; the `GIT_LOCATION_VARIABLES` comment cites another file by line number. Return only the dict and test `failure is None` in the caller; drop the line-number reference. | tools/autopilot/probe-host.py:370 | 5 | EVE |
| R42 | [1/5] | ⚪ | Test slop in new test code: the file is named after a review round, not a behavior; `ProbeResultHelperTest` restates a six-key dict literal; `test_command_mode_denies_an_out_of_place_prd_write_example_from_the_finding` duplicates a subTest of the test above it; docstrings carry review labels ("D1"-"D5", "finding by Bob"); `test_old_gemini_session_env_var_alone_...` sets both variables. Move the probe cases into the existing probe test files, delete the two redundant tests, remove the review labels, rename the misnamed test. | tests/autopilot/test_probe_host_d1_findings.py:1 | 5 | EVE |
| R43 | [1/5] | 🟡 | 2 touched test(s) pass against the pre-change code: test_no_session_env_var_present_resolves_to_none, test_job_uses_the_pinned_copilot_gemini_model | tests/autopilot/test_gemini_adapter.py | general | mech-check |
| R44 | [1/5] | 🟡 | 1 touched test(s) pass against the pre-change code: test_a_non_push_command_through_the_same_wrappers_is_still_not_a_push | tests/autopilot/test_interception_push_grammar.py | general | mech-check |
| R45 | [1/5] | 🟡 | 8 touched test(s) pass against the pre-change code: test_accepts_only_completed_cancelled_or_failed, test_child_mapping_holds_exactly_its_four_keys, test_never_follows_a_symlink_at_or_above_the_artifact, test_refuses_a_child_deeper_than_max_child_depth, test_refuses_a_child_that_is_not_this_sessions_in_session_child, test_refuses_a_second_write_to_the_same_artifact +2 more | tests/autopilot/test_jobs_child_cleanup.py | general | mech-check |

### Auto-dismissed (ledger)

- [BLAKE] 🟠 Hook CLI never receives a controller seam. `run_hook` hard-codes `seam=None`. In a bound session every stateful duty (custody_push, state_integrity, review_completeness, live_job) and every facts-keyed duty (post_handoff, departure, context_reinjection) refuses with `missing_controller_seam`. In an unbound session they are all skipped, so custody_push is not enforced there. The PRD says stateful guards "call the same controller seam in both modes", and design §8 chose this deliberately. The result is that a manual unbound session can push over a custody marker, and a bound session cannot do any file write or stop without a refusal until AP 00016. | File: plugins/autopilot/scripts/interception.py:155 — settled: cycle-3 decision R5 (00014-v2-finding-dispositions.md); design 8 requires unbound hooks to skip controller-keyed duties and bound hooks to refuse without a seam, and AP 00016 owns the seam
- [BLAKE] 🟡 The Claude hooks are generated but not wired into the shipped package. `plugin.json` has no `hooks` field and there is no `.claude-plugin` manifest. The probe writes a manifest into a copied tree only. The PRD says "Retain Claude hooks through supported packaging". The deferral is documented (README says activation waits for a publication PRD, and the PRD forbids live installation). Even so, the spec's retained-hooks duty is only an asset. | File: plugins/autopilot/contracts/hosts.json:7 — settled: cycle-3 decision R2 (00014-v2-finding-dispositions.md); v1c1-R19 and v1c2-R4 assign activation to the publication and installation PRD and both registrations declare activated: false
- [BLAKE] ⚪ `request_job` writes the request file at `Path(request_file).resolve()` (relative to the current directory). `derive_ancestry` later opens `project_root / env[JOB_ENV]`. A relative `--out` run from a directory other than the project root would not round-trip. | File: plugins/autopilot/scripts/jobs.py:517 — single-voice

## Alice

[ALICE] 🟠 `document_location` command mode now denies ordinary Bash commands that name a project-management directory without a file. The new `_store_path_verdict` check runs on every path token. Reproduced with `_guard_document_location({'command': ..., 'project_root': '/repo'})`: `ls docs/dev/project-management`, `rg foo docs/dev/project-management/reviews`, `git add docs/dev/project-management/reviews`, `ls docs/dev/project-management/prds/wip` and `git log -- docs/dev/project-management/prds` are all `allowed=False` with "path not allowed in the project-management store". Before this diff only lifecycle directories outside the store were refused. `_store_rel_allowed` needs `len(rel) >= 2` (or `prds/<stage>/<file>`), so directory arguments fail. The Claude and Codex Bash hooks route every command through this duty, so autopilot's own `git add`/`rg`/`ls` calls would be blocked in a bound session. Only a trailing-slash `prds/<stage>/` is exempt. Fix: in command mode deny only paths that name a file under the store (or reuse the document-path verdict only when the token has a file segment), and add tests for directory arguments. | File: plugins/autopilot/scripts/guards.py:253 | Task: 4
[ALICE] 🟡 `main` is 57 lines (186-242), over the 50-line limit (R12). This diff added the containment `try/except` blocks. The same three-line `_require_contained` / print / `sys.exit(1)` block appears twice in `main` and once more around `_planned_files`. Replace them with one `_validate_all_contained(planned, existing, plugin_root)` call that runs before any unlink or write. That also fixes partial mutation: with a symlinked `compatibility/claude` host directory, `claude.json` is already written when `claude/hooks.json` is refused. | File: tools/autopilot/build-compatibility.py:225 | Task: 7
[ALICE] 🟡 `tests/autopilot/test_compatibility.py` is now 808 lines, over the 800-line limit (R13). It was about 727 before the `PathContainmentTest` addition. Move `PathContainmentTest` (lines 657-731) into a sibling file, as was done for `test_jobs_child_cleanup.py`. | File: tests/autopilot/test_compatibility.py:808 | Task: 6
[ALICE] 🟡 The Gemini `-p` prompt drops the bind step. `build_job_argv` now sends only "You are {role} for job {id}. Read only these inputs", while `_standalone_instruction` puts the `--bind-job` command only in the stdin text (jobs.py:481-483). Whether Copilot reads stdin alongside `-p` is unverified, and the previous cycle's R14 said a real run could not find its instructions on stdin. If stdin is ignored, the child never runs `--bind-job`, so there is no lineage record and no refusal of a child session equal to the requester session. The inputs-listing text is also duplicated between gemini.py:1343-1347 and jobs.py:480-483. Have the standalone instruction build the full prompt, including the bind line, once and pass it to the adapter, or document that Copilot reads stdin. | File: plugins/autopilot/scripts/gemini.py:82 | Task: 4
[ALICE] 🟡 `_check_declared_scripts` now silently skips (`continue`) any hook command that has no token containing "/". The old `[1]` index raised, so the probe failed closed. A registration like `python3 -c "..."` or a bare command passes with no script-exists or containment check, which reopens the Phase 2 containment gap for commands that name no path. Raise `ResourceEscape` or `FileNotFoundError` when `paths` is empty. Also add a test for that branch; none exists. | File: tools/autopilot/probe-host.py:2708 | Task: 5
[ALICE] 🟡 The Gemini session variable change is only half bound. The probe fake (`tests/autopilot/probe_host_support.py:72`) and the other integration fakes still export the legacy `GEMINI_SESSION_ID`, so the live-probe path passes through the legacy fallback and never exercises `COPILOT_AGENT_SESSION_ID`. This is the "fake injects the old variable" shape that prior R13 reported. `HOST_SESSION_ENV` (probe-host.py:73) is built from `SESSION_ENV_VAR` only, so the legacy `GEMINI_SESSION_ID` is no longer scrubbed from probe launches. A stale inherited value would now be read as the child's identity. The fallback has no test either: `test_old_gemini_session_env_var_alone_is_not_the_primary_source` checks only precedence when both variables are set. Make the fake export `COPILOT_AGENT_SESSION_ID`, add the legacy name to the scrub set, and add a legacy-only test. | File: plugins/autopilot/scripts/gemini.py:67 | Task: 4
[ALICE] 🟡 `implementor_duties` is read from `hosts.json` and copied onto `RoleRow.duties`, but no code or test checks that the host's `duty_coverage` covers those duties, and status is `resolved` regardless. Drift between the JSON and the generated bundles is still unnoticed, so the "input/guard requirements" part of the prior R4 is only surfaced as data. Add a check in `make_row`, or a test that every interception host's `duty_coverage` marks each `IMPLEMENTOR_DUTIES` entry `intercepted`. | File: plugins/autopilot/scripts/roles.py:170 | Task: 4
[ALICE] 🟡 The Gemini live probe still launches with `--allow-all-tools --no-ask-user`. The recorded denial text ("no one to approve shell path") names a path approval, and the `gemini-run.sh` precedent passes `--add-dir` for work directories. The rework only classifies the denial as `shell_execution_denied`, so the probe still cannot observe identity. `hosts.json` still declares gemini `identity` and `isolation`. Try `--add-dir <work>` or `--allow-all-paths`, or record the declaration as unobserved. | File: tools/autopilot/probe-host.py:324 | Task: 5
[ALICE] ⚪ `implementor_duties_from_contract` uses the private `GuardDuty._value2member_map_`. Use `{duty.value for duty in GuardDuty}`. | File: plugins/autopilot/scripts/roles.py:56 | Task: 4
[ALICE] ⚪ `_gemini_build_observed` returns a bool that always equals `not failure`, and `_gemini_resource_check` returns a three-tuple whose first two values are derived from its inputs. The six-parameter `_gemini_launch_runs` plumbing also adds indirection. Inline the bool as `not failure` at the call site. | File: tools/autopilot/probe-host.py:2807 | Task: 5
[ALICE] ⚪ `test_an_asset_path_that_escapes_the_plugin_root_aborts_the_build` uses six `..` and asserts `/tmp/ap00014-escape.json` does not exist. On macOS the tempdir sits under `/var/folders/...`, so the escape resolves to `/var/tmp/...` and the existence assert is vacuous. Only the return-code assert binds. Compute the outside path from `tmp_root` instead of hardcoding `/tmp`. | File: tests/autopilot/test_compatibility.py:1563 | Task: 6
[ALICE] ⚪ The CHANGELOG lists the Gemini argv and the contract-driven role resolution. It omits the stricter Bash `document_location` verdict, the compatibility-generator containment refusal, and the Gemini session variable change to `COPILOT_AGENT_SESSION_ID` (a user-visible `hosts.json` change). | File: plugins/autopilot/CHANGELOG.md:48 | Task: general

Prior findings checked:
- R1: resolved in part. `run_live_gemini` and `run_live` are now under 50 lines and share `_probe_result`.
- R2: resolved. `test_jobs.py` is 678 lines.
- R3: still open (see the probe-flags finding above).
- R4: partly resolved (see the duties finding above).
- R5, R15-R17, R18, R21, R22-R28, R30-R36: not re-raised, per the settled and discarded decisions.
- R6: unavailability stays recorded honestly.
- R7: resolved. `git()` strips `GIT_DIR` and `GIT_WORK_TREE`.
- R8: resolved for destinations and symlinks, with the partial-write caveat above.
- R9: resolved in part (see the no-path `continue` finding above).
- R10: regressed (see the High finding above).
- R11: resolved. Doctor ignores records whose invocations all failed.
- R12: resolved. `is_git_push` recognizes `bash -lc`, backslash-newline and quoted forms.
- R13: resolved in part (see the fake and legacy-variable finding above).
- R14: resolved in part (see the bind-step finding above).

R1: fail
R2: pass
R3: pass
R4: fail
R6: pass
R7: pass
R8: pass
R9: pass
R10: pass
R11: pass
R12: fail
R13: fail

## Blake

[BLAKE] 🟠 Hook CLI never receives a controller seam. `run_hook` hard-codes `seam=None`. In a bound session every stateful duty (custody_push, state_integrity, review_completeness, live_job) and every facts-keyed duty (post_handoff, departure, context_reinjection) refuses with `missing_controller_seam`. In an unbound session they are all skipped, so custody_push is not enforced there. The PRD says stateful guards "call the same controller seam in both modes", and design §8 chose this deliberately. The result is that a manual unbound session can push over a custody marker, and a bound session cannot do any file write or stop without a refusal until AP 00016. | File: plugins/autopilot/scripts/interception.py:155 | Task: general
[BLAKE] 🟠 `effort_forwarding` is data only. The five cases in `tests/autopilot/hook_characterization.json` are excluded from the hook harness and only counted (`NON_HOOK_EVENTS`, `NON_HOOK_CASE_COUNT`). No test asserts the "corrected target" against code. The divergence text says "the target forwards --effort high", but `claude.build_job_argv` returns `["claude","-p"]` and no code forwards effort. The disposition file cites `test_host_argv.py::test_effort_mismatch_is_a_corrected_target`, and that test does not exist. The Phase 0 acceptance for `effort_forwarding` is therefore not enforced by any executable check. | File: tests/autopilot/test_interception_push_grammar.py:53 | Task: general
[BLAKE] 🟠 The v1 disposition record cites tests that do not exist. Examples are `test_sessions.py::test_each_implemented_capability_has_its_behavior` (the evidence for v1c2-R6 and R9, the "codex declares isolation with no implementation" finding, and four other rows), `test_host_argv.py::test_effort_mismatch_is_a_corrected_target`, and `test_compatibility.py::test_hooks_assets_*`. The closest real tests are `DeclaredCapabilitiesMatchImplementationTest` and `test_a_registered_host_gets_a_hooks_asset_shaped_from_its_own_registrations`. Phase 2 task 3 requires recording all v1 finding dispositions, and this evidence is inaccurate. | File: docs/dev/project-management/reviews/00014-v2-finding-dispositions.md:89 | Task: general
[BLAKE] 🟡 Static probes report "supported" for capabilities no real host ever exercised. `statuses_from` marks any name in the adapter's `IMPLEMENTED_CAPABILITIES` as "supported" when the binary is on PATH and a token is present. That includes Claude `interception` and `delegation`, although the registration says `activated: false`. `build-compatibility._validate` only checks the same constant against `hosts.json`, which is circular. The PRD says capability constants cannot close host support. Mitigations exist: `certified` is always false, and doctor reports `observed` separately. Even so, the bundles in `compatibility/claude.json` and `compatibility/codex.json` still advertise `interception` in `capabilities`. | File: plugins/autopilot/scripts/hosts.py:146 | Task: general
[BLAKE] 🟡 The Claude hooks are generated but not wired into the shipped package. `plugin.json` has no `hooks` field and there is no `.claude-plugin` manifest. The probe writes a manifest into a copied tree only. The PRD says "Retain Claude hooks through supported packaging". The deferral is documented (README says activation waits for a publication PRD, and the PRD forbids live installation). Even so, the spec's retained-hooks duty is only an asset. | File: plugins/autopilot/contracts/hosts.json:7 | Task: general
[BLAKE] 🟡 Real-host evidence is empty at the tested revision. The host receipt says Claude and Codex failed in sandbox git setup, and both Gemini runs left no trace. Nothing is observed for identity, isolation or interception on any real host. The record is honest and no success is claimed, and the PRD allows this ("record unavailability"). However, `relocated_host_probe` and `codex_gemini_role_capabilities` are verified only with fake host binaries. The Gemini session variable `COPILOT_AGENT_SESSION_ID` and the model `gemini-4-neon` are therefore unconfirmed by any observation. | File: docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json:71 | Task: general
[BLAKE] 🟡 `build_job_argv` exists in all three adapters (`claude -p`, `codex exec -`, `copilot -p ... --model gemini-4-neon`). It is provider-CLI knowledge inside plugin scripts. Nothing spawns it; no subprocess is imported in the adapters or `jobs.py`. It is used only for the standalone launch instruction. This is acceptable, but it sits close to the "no headless provider runner" boundary. Claude and Codex argv carry no model, tier or effort, so those go in `manual_settings` only. | File: plugins/autopilot/scripts/claude.py:99 | Task: general
[BLAKE] ⚪ `_request_job` picks the requester host as the first adapter whose env var is present, in order claude, codex, gemini. An environment carrying two hosts' variables is silently resolved as Claude. It also ignores the legacy `GEMINI_SESSION_ID` fallback that `gemini.session_from_environment` supports. | File: plugins/autopilot/scripts/autopilot.py:240 | Task: general
[BLAKE] ⚪ `request_job` writes the request file at `Path(request_file).resolve()` (relative to the current directory). `derive_ancestry` later opens `project_root / env[JOB_ENV]`. A relative `--out` run from a directory other than the project root would not round-trip. | File: plugins/autopilot/scripts/jobs.py:517 | Task: general
[BLAKE] ⚪ Shared skill procedures still say `${CLAUDE_PLUGIN_ROOT}` throughout (for example `plugins/autopilot/skills/fast-track/SKILL.md:12`). The skills are gated "unavailable", and a recorded autopilot-pack decision allows this idiom. `test_resource_closure` classifies the edges. I flag this only against the PRD line that shared procedures cannot require Claude-only variables. | File: plugins/autopilot/skills/fast-track/SKILL.md:12 | Task: general
[BLAKE] ⚪ `close_native_child` reports `"cleanup": "completed"` after writing the artifact. It performs no cancellation, which is host-scoped by the spec. The label asserts more than the code does. | File: plugins/autopilot/scripts/jobs.py:429 | Task: general

Verified positives:
- I ran `tests/autopilot/test_package.py` and `tests/autopilot/test_helper_provenance_real.py` narrowly: 25 passed.
- The custody-marker R1 failure no longer reproduces.
- The host receipt's `package_revision` is a real 40-hex revision.
- No subprocess or process spawn exists in `jobs.py` or the adapters. `probe-host.py` is a maintainer tool outside the package.
- `build-compatibility.py` calls `hosts.adapter()` before importing a module. It contains writes to the plugin root.
- The `codex-gemini` profile excludes Claude and has no fallback.
- Doctor credits `observed` capabilities only from a record with a passed resource check and at least one successful invocation.
- Job requests require tier, effort and sha256-bound inputs. Recursion is bounded by ancestry, a depth variable and a lineage record that survives a stripped environment.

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

## Bob

[BOB] 🟠 The Copilot `-p` prompt omits the required `--bind-job` step. The standalone instructions still send that step on stdin, which the Copilot prompt repair was needed to replace. Gemini can read inputs before the helper verifies their digests or records session lineage. | File: plugins/autopilot/scripts/gemini.py:82 | Task: 4
[BOB] 🟠 Role resolution lists required implementor duties but never compares them with the host’s duty coverage. A Codex implementor still resolves if the contract requires `delegation`, which its bundle marks as unavailable on that host. | File: plugins/autopilot/scripts/roles.py:166 | Task: 4
[BOB] 🟠 Git isolation reaches the probe’s direct `git()` calls only. Host launches still inherit repository selectors, so Git commands issued by the host can use the caller’s repository and invalidate the bound/control comparison. | File: tools/autopilot/probe-host.py:205 | Task: 5
[BOB] 🟠 The hook validator treats slash-containing tokens as the whole resource boundary and accepts commands with no such tokens. It never validates the executable, shell syntax, host or event before registering the command. | File: tools/autopilot/probe-host.py:146 | Task: 5
[BOB] 🟠 The compatibility generator validates the final destination but writes through a predictable `.tmp` sibling that it never checks. An existing symlink at that sibling can redirect the write outside the package. The contract can also select unrelated destinations inside the package. | File: tools/autopilot/build-compatibility.py:223 | Task: 7
[BOB] 🟠 The custody classifier converts a shell line continuation into a space. The shell removes the continuation entirely, so a continuation inside a command word can still cause the guard to miss a push. The new fixtures cover only continuations between words. | File: plugins/autopilot/scripts/guards.py:350 | Task: 4
[BOB] 🟡 The Bash guard recognizes a valid lifecycle directory operand only when it ends in `/`. A normal move to an existing `prds/wip` directory is refused without the trailing slash. | File: plugins/autopilot/scripts/guards.py:211 | Task: 4
[BOB] 🟡 Doctor rejects all-failed evidence but still credits Gemini isolation from a mixed success/failure record. The updated facade test requires `certifiable: true` for that case, even though the probe requires both Gemini launches to succeed before it can observe isolation. | File: tests/autopilot/test_facade.py:461 | Task: 6
[BOB] 🟡 The new path-containment test unlinks a fixed system-temp filename before and after the test. Parallel runs can interfere, and a pre-existing file at that name can be deleted. | File: tests/autopilot/test_compatibility.py:662 | Task: 7
[BOB] 🟡 Both new compatibility-directory symlink tests pass against the base revision. They check that a sentinel still exists, which leaves overwrites and other directory mutations untested. | File: tests/autopilot/test_compatibility.py:689 | Task: 7
[BOB] 🟡 The mechanical check flags the hook-command acceptance test for having no assertion. It also passes against the base revision and uses an extra CLI option outside the generated command shape. | File: tests/autopilot/test_probe_host_d1_findings.py:208 | Task: 5
[BOB] 🟡 The supplied AST count puts the compatibility builder’s `main` at 57 lines. Its output branches repeat containment error handling. | File: tools/autopilot/build-compatibility.py:186 | Task: 7
[BOB] 🟡 The containment tests pushed `test_compatibility.py` past 800 lines. The supplied AST inventory places the end of its last test at line 804. | File: tests/autopilot/test_compatibility.py:796 | Task: 7

R1: fail
R2: fail
R3: pass
R4: fail
R6: pass
R7: fail
R8: fail
R9: fail
R10: pass
R11: pass
R12: fail
R13: fail

FIX:

- Gemini binding step — plugins/autopilot/scripts/gemini.py:82 — Render one complete standalone prompt and place it in Copilot’s `-p` argument. Test the public job instruction for binding before input reads.
- Implementor duty coverage — plugins/autopilot/scripts/roles.py:166 — Compare required duties with the selected host’s bundle and report each missing duty as a blocker.
- Host launch Git environment — tools/autopilot/probe-host.py:205 — Apply the same repository-selector filtering to direct Git calls and host launches. Verify that a fake host’s Git command leaves the caller’s repository unchanged.
- Hook command validation — tools/autopilot/probe-host.py:146 — Require the generated facade command shape for the selected host and event before registration.
- Compatibility output containment — tools/autopilot/build-compatibility.py:223 — Require the canonical per-host asset path and use an exclusively created temporary file under a pinned output directory.
- Shell continuation semantics — plugins/autopilot/scripts/guards.py:350 — Preserve shell word boundaries when handling continuations. Assert the custody verdict through the registered hook for continuations within words.
- Lifecycle directory operands — plugins/autopilot/scripts/guards.py:211 — Recognize existing lifecycle directories with either spelling and keep the file-path refusal.
- Mixed-failure capability evidence — tests/autopilot/test_facade.py:461 — Require the successful invocations needed for each observation. Assert that incomplete Gemini runs leave isolation unobserved.
- Fixed temporary test path — tests/autopilot/test_compatibility.py:662 — Put the outside sentinel in a test-owned temporary directory and assert its bytes remain unchanged.
- Non-discriminating symlink tests — tests/autopilot/test_compatibility.py:689 — Compare the outside tree before and after the build and assert the specific containment refusal.
- Hook acceptance test — tests/autopilot/test_probe_host_d1_findings.py:208 — Pass a generated hook asset through preparation and assert that the expected registration is installed in the isolated project or copy.
- Oversized builder entry point — tools/autopilot/build-compatibility.py:186 — Extract output handling and route containment errors through one handler.
- Oversized compatibility test file — tests/autopilot/test_compatibility.py:796 — Move the containment cases into a dedicated test file.

VERIFY:

- (none)

KNOWN:

- (none)

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Carl

Carl ran on the copilot backend with model gemini-3.8-flash. The
transcript of his tool calls is in `docs/dev/tmp/carl-output-v2c2.txt`;
his findings and verdicts follow.

[CARL] 🟡 main exceeds the 50-line limit (57 lines); split planned asset checking and file application into helpers | File: tools/autopilot/build-compatibility.py:186 | Task: 7
[CARL] 🟡 test_compatibility.py exceeds the 800-line limit (808 lines); move PathContainmentTest into a sibling test module | File: tests/autopilot/test_compatibility.py:808 | Task: 7
[CARL] 🟡 test_accepts_a_hook_command_whose_every_path_token_stays_inside_the_plugin has no assertion: it only proves the code does not raise | File: tests/autopilot/test_probe_host_d1_findings.py:208 | Task: general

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
R13: fail

## Eve

Doubt review, AP 00014 v2 cycle 2 (incremental), range 330b17eb..29ce5171. Review only, no repo file changed.

Evidence base: read the full diff and current code; ran 205 touched tests at HEAD (all pass, so none of the regressions below is pinned); reproduced each behavioral claim with read-only snippets against HEAD, the base blob, and temp dirs; compared against the source hooks in ~/.claude/plugins/cache/buvis-plugins/autopilot/0.10.0/hooks/ and the local probe evidence under docs/dev/tmp/autopilot/probes/.

Prior-finding status (R1-R14): R1 resolved. R2 resolved for test_jobs.py but the same limit is now broken elsewhere. R5 settled. R3, R4, R7, R8, R9, R11, R12, R13, R14 only partly resolved. R10 resolved by over-blocking (regression). R6 unchanged (honest unavailability). Note: any fix to plugins/autopilot bytes invalidates the seal at package_revision a1dfcee and needs a re-seal.

### Transcription (issue lines)

[EVE] 🟠 R10 fix over-blocks every hooked Bash call: command mode now runs the file-edit verdict on every `/` token, so reads and directory arguments are denied. Reproduced DENY at HEAD, ALLOW at base: `ls docs/dev/project-management/prds/wip`, `git add docs/dev/project-management`, `mkdir -p docs/dev/project-management/reviews`, `mv .../backlog/x.md .../prds/wip` (no trailing slash), `cat ../sibling/README.md`, `cd ../.. && ls`. The source Bash mode skips the store on purpose (enforce_prd_location.py:243, docstring lines 13-15), so this breaks hook_behavior_equivalence. The trailing-slash branch exists only to keep the one characterization fixture green. Fix: apply `_store_path_verdict` only to the operand of a redirection operator; keep the pre-change rule for all other tokens; delete the trailing-slash special case; add allow cases for the six commands above. | File: plugins/autopilot/scripts/guards.py:241 | Task: 4
[EVE] 🟠 R12 still open: `is_git_push` is not a superset of the source grammar. Source consults custody, target returns False for: `make push`, `make -C sub push`, `ssh host "git push"`, `bash -l -c "git push"`, `bash --norc -c "git push"`, `bash -o pipefail -c "git push"`, `env -i bash --noprofile -c "git push"`, `bash push.sh`, `sudo -u bob make push`, `nice -n 10 ./deploy push`. `_SHELL_DASH_C_FLAG` only matches when `-c` is in the first flag. Port the source `is_push_like` rule (guard_push_on_critical.py:69-72,239-259) and add the ten forms as test cases. | File: plugins/autopilot/scripts/guards.py:345 | Task: 4
[EVE] 🟠 R14 fix drops the mandatory bind step for Gemini. The emitted argv prompt is "You are <role> for job <id>. Read only these inputs: ..."; the `--bind-job` command exists only in the `stdin` text, which the real Copilot run did not read, and the steps still say "Run the argv and pass the stdin text to it". A Gemini reviewer session is never bound, so no lineage record. The prompt text is also built twice (jobs.py and gemini.py). Build the prompt once in `_standalone_instruction` and pass it to the adapter. | File: plugins/autopilot/scripts/gemini.py:82 | Task: 4
[EVE] 🟠 R9 fix weakened the probe containment check: `if not paths: continue` accepts any hook command with no `/` token. Reproduced base=REJECT, head=ACCEPT for `undeclared-global-binary --hook claude PreToolUse`, `python3 autopilot.py --hook claude PreToolUse`, `python3 -m some_site_package --hook claude`. Raise `ResourceEscape` when no token resolves to an existing in-plugin script; add these three reject cases. | File: tools/autopilot/probe-host.py:156 | Task: 5
[EVE] 🟡 R8 fix is partial: an asset path anywhere inside the plugin root is accepted and overwritten with exit 0. Reproduced in a temp root for `scripts/autopilot.py`, `plugin.json`, `contracts/hosts.json`, `compatibility/claude.json` (collides with the bundle) and `compatibility/../README.md`. Require `asset == f"compatibility/{host_id}/hooks.json"`; add a reject test. | File: tools/autopilot/build-compatibility.py:168 | Task: 7
[EVE] 🟡 R13 half fixed: production gained a `GEMINI_SESSION_ID` fallback, and the fakes still inject only that old name (tests/autopilot/probe_host_support.py:72, tests/autopilot/test_facade_session_roles.py:35), so every live-probe test still passes through the legacy path and none exercises `COPILOT_AGENT_SESSION_ID` end to end. The fallback is also half wired: `--request-job` detects the requester by `SESSION_ENV_VAR in os.environ` and the probe scrub list omits the legacy name. No real host sets the old name. Delete `LEGACY_SESSION_ENV_VAR` and the fallback; make the fake and the facade fixture export `COPILOT_AGENT_SESSION_ID`. | File: plugins/autopilot/scripts/gemini.py:30 | Task: 4
[EVE] 🟡 R7 fix is partial: `git()` strips only `GIT_DIR`/`GIT_WORK_TREE`. Reproduced: with `GIT_INDEX_FILE` inherited, `git status` in the fresh probe repo shows the caller's staged file (`AD staged.txt`). The repo's own test helpers scrub the triple. `launch()` scrubs none of them for the host that is told to run `git push`. Drop every variable from `git rev-parse --local-env-vars` in both `git()` and `launch()`; extend the env test. | File: tools/autopilot/probe-host.py:44 | Task: 5
[EVE] 🟡 R3 not resolved: the rework only relabels the denial with a regex on one English phrase. The saved real run shows the cause: "Denied, no one to approve shell path (...)". It is a path check, and `copilot --help` says `--allow-all-tools` does not cover paths (`--allow-all-paths` does). As shipped, the probe can never observe Gemini identity. Add `--allow-all-paths` to the probe argv, rerun the gemini probe, record the result in the receipt. | File: tools/autopilot/probe-host.py:324 | Task: 5
[EVE] 🟡 R4 partly fixed: the contract is now read, but `duties` is display only. No code compares an implementor's duties with what the host intercepts; a host that stops intercepting `state_integrity` still resolves. The tests assert the echo. Add a blocker `<host>:duty:<name>` for each implementor duty whose packaged `duty_coverage` is not `intercepted`, with a test that removes one; or remove the `duties` field and the duty-requirements claim in the CHANGELOG. | File: plugins/autopilot/scripts/roles.py:85 | Task: 4
[EVE] 🟡 R11 fix stops at all-failed: doctor still credits capabilities from a record with a failed or timed-out invocation beside one success. Reproduced: exit codes (1, 0) and (timeout, 0) both credit `identity` and `isolation`; the probe itself can never emit such a record, and fixture C expects `certifiable: true` for it. Require a non-empty invocation list where every `exit_code == 0` for capability credit; change fixture C to `exit_codes=(0, 0)` and add a mixed-failure case. | File: plugins/autopilot/scripts/doctor.py:87 | Task: 6
[EVE] 🟡 The R2 rule is broken again by the rework: test_compatibility.py is now 808 lines (limit 800) after `PathContainmentTest` was added. Move `PathContainmentTest` to a sibling file. | File: tests/autopilot/test_compatibility.py:657 | Task: 7
[EVE] 🟡 The two symlink tests do not pin the code they name. Reproduced: with both `is_symlink()` guards removed from `_existing_files`, both scenarios still end rc 1 with the victim intact, because `_planned_files` aborts first. The two in-loop `_require_contained` calls are also unpinned. Add a case that reaches them, or delete the guards that no case can reach. | File: tools/autopilot/build-compatibility.py:175 | Task: 7
[EVE] ⚪ The escape test checks the wrong path on macOS: the asset `../../../../../../tmp/ap00014-escape.json` resolves to `/private/var/folders/tmp/ap00014-escape.json` here, while the test asserts on and unlinks the fixed global `/tmp/ap00014-escape.json`. Build the asset with `os.path.relpath(tmp_root / "outside.json", plugin_root)` and assert on that file. | File: tests/autopilot/test_compatibility.py:662 | Task: 7
[EVE] ⚪ Weakened test: for Gemini the prompt is one argv element, so `assertNotIn(out_of_band, argv)` no longer inspects it; tier or effort text in the prompt would pass. The test name `...is_the_hosts_fixed_argv` is now false for Gemini. For Gemini, assert on the prompt string with word-boundary matches; rename the test. | File: tests/autopilot/test_sessions.py:494 | Task: 4
[EVE] ⚪ The reconciliation text misattributes the Codex refusal. In that run the packaged hooks never loaded ("Untrusted project-local configuration is disabled"; no hook-trace.jsonl was written) and the push was blocked by the operator's own global "Fact-Forcing Gate" hook. State that the refusal came from a user-level hook and that the packaged registration was not loaded. | File: docs/dev/project-management/reviews/00014-v2-cycle-3-reconciliation.md:153 | Task: general
[EVE] ⚪ `test_accepts_a_hook_command_whose_every_path_token_stays_inside_the_plugin` only proves no raise and passes at base. Fold it into the reject test as the control arm of one accept/reject table that also holds the three no-path-token commands. | File: tests/autopilot/test_probe_host_d1_findings.py:208 | Task: 5
[EVE] ⚪ Slop in build-compatibility.py: the docstring says the check "mirrors" `guards._store_path_verdict`, which does no such containment; the same try/except/print/exit block appears three times; `_require_contained` returns a value no caller uses. Drop the false sentence and the return value; use one try block around planning and writing. | File: tools/autopilot/build-compatibility.py:149 | Task: 7
[EVE] ⚪ Slop in probe-host.py: `_gemini_build_observed` returns a bool that always equals `failure is None`; the `GIT_LOCATION_VARIABLES` comment cites another file by line number. Return only the dict and test `failure is None` in the caller; drop the line-number reference. | File: tools/autopilot/probe-host.py:370 | Task: 5
[EVE] ⚪ Test slop in new test code: the file is named after a review round, not a behavior; `ProbeResultHelperTest` restates a six-key dict literal; `test_command_mode_denies_an_out_of_place_prd_write_example_from_the_finding` duplicates a subTest of the test above it; docstrings carry review labels ("D1"-"D5", "finding by Bob"); `test_old_gemini_session_env_var_alone_...` sets both variables. Move the probe cases into the existing probe test files, delete the two redundant tests, remove the review labels, rename the misnamed test. | File: tests/autopilot/test_probe_host_d1_findings.py:1 | Task: 5
[EVE] ⚪ `roles.py` reads the private enum attribute `GuardDuty._value2member_map_`. Use `{duty.value for duty in GuardDuty}`. | File: plugins/autopilot/scripts/roles.py:56 | Task: 4

FIX:

- [high] R10 fix over-blocks every hooked Bash call: command mode now runs the file-edit verdict on every `/` token, so reads and directory arguments are denied. Reproduced DENY at HEAD, ALLOW at base: `ls docs/dev/project-management/prds/wip`, `git add docs/dev/project-management`, `mkdir -p docs/dev/project-management/reviews`, `mv .../backlog/x.md .../prds/wip` (no trailing slash), `cat ../sibling/README.md`, `cd ../.. && ls`. The source Bash mode skips the store on purpose (enforce_prd_location.py:243, docstring lines 13-15), so this breaks hook_behavior_equivalence. The trailing-slash branch exists only to keep the one characterization fixture green (tests/autopilot/hook_characterization.json:109). — plugins/autopilot/scripts/guards.py:241-256 — apply `_store_path_verdict` only to the operand of a redirection operator (the lexer already emits `>`/`>>` as separate tokens); keep the pre-change rule (bare lifecycle dir outside the store) for all other tokens; delete the trailing-slash special case; add allow cases for the six commands above; record the redirect denial as a `divergence` in hook_characterization.json.
- [high] R12 still open: `is_git_push` is not a superset of the source grammar. Source consults custody, target returns False for: `make push` (named in R12), `make -C sub push`, `ssh host "git push"`, `bash -l -c "git push"`, `bash --norc -c "git push"`, `bash -o pipefail -c "git push"`, `env -i bash --noprofile -c "git push"`, `bash push.sh`, `sudo -u bob make push`, `nice -n 10 ./deploy push`. `_SHELL_DASH_C_FLAG` only matches when `-c` is in the first flag. — plugins/autopilot/scripts/guards.py:345,384-388 — port the source `is_push_like` rule (guard_push_on_critical.py:69-72,239-259): a segment that mentions `push` and whose unwrapped executable basename is in sh/bash/zsh/dash/ksh/eval/xargs/timeout/ssh/script/watch/find/parallel/make, or whose wrapper consumed a flag, is a push; drop `_SHELL_DASH_C_FLAG`; add the ten forms as test cases.
- [high] R14 fix drops the mandatory bind step for Gemini. The emitted argv prompt is "You are <role> for job <id>. Read only these inputs: …"; the `--bind-job` command exists only in the `stdin` text, which the real Copilot run did not read, and the steps still say "Run the argv and pass the stdin text to it". A Gemini reviewer session is never bound, so no lineage record. The prompt text is also built twice (jobs.py and gemini.py). — plugins/autopilot/scripts/gemini.py:82-91 and plugins/autopilot/scripts/jobs.py:481-496 — build the prompt once in `_standalone_instruction` and pass it to the adapter (`build_job_argv(request, prompt)`); Gemini puts it after `-p`, its `stdin` becomes empty and the step text says so; assert the bind command is inside the Gemini `-p` argument.
- [high] R9 fix weakened the probe containment check: `if not paths: continue` accepts any hook command with no `/` token. Reproduced base=REJECT, head=ACCEPT for `undeclared-global-binary --hook claude PreToolUse`, `python3 autopilot.py --hook claude PreToolUse`, `python3 -m some_site_package --hook claude`. — tools/autopilot/probe-host.py:156-158 — raise `ResourceEscape` when no token resolves to an existing in-plugin script (or compare the command to the generator's own template); add these three reject cases.
- [med] R8 fix is partial: an asset path anywhere inside the plugin root is accepted and overwritten with exit 0. Reproduced in a temp root for `scripts/autopilot.py`, `plugin.json`, `contracts/hosts.json`, `compatibility/claude.json` (collides with the bundle) and `compatibility/../README.md`. — tools/autopilot/build-compatibility.py:168-169 — require `asset == f"compatibility/{host_id}/hooks.json"` (the only shape `_existing_files` and the probe know); add a reject test.
- [med] R13 half fixed: production gained a `GEMINI_SESSION_ID` fallback, and the fakes still inject only that old name (tests/autopilot/probe_host_support.py:72, tests/autopilot/test_facade_session_roles.py:35), so every live-probe test still passes through the legacy path and none exercises `COPILOT_AGENT_SESSION_ID` end to end. The fallback is also half wired: `--request-job` detects the requester by `SESSION_ENV_VAR in os.environ` (plugins/autopilot/scripts/autopilot.py:240-241) and the probe scrub list omits the legacy name (tools/autopilot/probe-host.py:73-76). No real host sets the old name. — plugins/autopilot/scripts/gemini.py:30-34,68-69 — delete `LEGACY_SESSION_ENV_VAR` and the fallback; make the fake and the facade fixture export `COPILOT_AGENT_SESSION_ID`.
- [med] R7 fix is partial: `git()` strips only `GIT_DIR`/`GIT_WORK_TREE`. Reproduced: with `GIT_INDEX_FILE` inherited, `git status` in the fresh probe repo shows the caller's staged file (`AD staged.txt`). The repo's own test helpers scrub the triple (tests/autopilot/test_verification.py:58). `launch()` scrubs none of them for the host that is told to run `git push`. — tools/autopilot/probe-host.py:44,127,208 — drop every variable from `git rev-parse --local-env-vars` (at least add `GIT_INDEX_FILE`, `GIT_COMMON_DIR`, `GIT_OBJECT_DIRECTORY`, `GIT_NAMESPACE`) in both `git()` and `launch()`; extend the env test.
- [med] R3 not resolved: the rework only relabels the denial with a regex on one English phrase. The saved real run shows the cause: "Denied, no one to approve shell path (/opt/homebrew/opt/python@3.15/bin/python3.15, …/plugin/scripts/autopilot.py)" (docs/dev/tmp/autopilot/probes/gemini-20261129T010502Z/gemini-0.stdout:9). It is a path check, and `copilot --help` says `--allow-all-tools` does not cover paths (`--allow-all-paths` does). As shipped, the probe can never observe Gemini identity. — tools/autopilot/probe-host.py:324-325 — add `--allow-all-paths` to the probe argv, rerun `python3 tools/autopilot/probe-host.py gemini`, record the result in the receipt.
- [med] R4 partly fixed: the contract is now read, but `duties` is display only. No code compares an implementor's duties with what the host intercepts; a host that stops intercepting `state_integrity` still resolves. The tests assert the echo (they patch `roles.IMPLEMENTOR_DUTIES` and read it back). — plugins/autopilot/scripts/roles.py:85,127,170 — add a blocker `<host>:duty:<name>` for each implementor duty whose packaged `compatibility/<host>.json` `duty_coverage` is not `intercepted`, with a test that removes one; or remove the `duties` field and the "duty requirements" claim in CHANGELOG.md:50.
- [med] R11 fix stops at all-failed: doctor still credits capabilities from a record with a failed or timed-out invocation beside one success. Reproduced: exit codes (1, 0) and (timeout, 0) both credit `identity` and `isolation`; the probe itself can never emit such a record (any non-zero exit observes nothing), and fixture C expects `certifiable: true` for it. — plugins/autopilot/scripts/doctor.py:87-92 and tests/autopilot/test_facade.py:99 — require a non-empty invocation list where every `exit_code == 0` for capability credit (keep `any` for `gemini_ran` only); change fixture C to `exit_codes=(0, 0)` and add a mixed-failure case.
- [med] The R2 rule is broken again by the rework: test_compatibility.py is now 808 lines (limit 800) after `PathContainmentTest` was added. — tests/autopilot/test_compatibility.py:657 — move `PathContainmentTest` to a sibling file.
- [med] [MECH replay, test_compatibility.py] The two symlink tests do not pin the code they name. Reproduced: with both `is_symlink()` guards removed from `_existing_files`, both scenarios still end rc 1 with the victim intact, because `_planned_files` aborts first. The two in-loop `_require_contained` calls are also unpinned. (They pass at base only because base rejects HEAD's contract on `session_env_var`.) — tools/autopilot/build-compatibility.py:175,179,227,235 — add a case that reaches them (a contract with only `gemini`, plus a symlinked compatibility dir and a symlinked `compatibility/x.json`), or delete the guards that no case can reach.
- [low] The escape test checks the wrong path on macOS: the asset `../../../../../../tmp/ap00014-escape.json` resolves to `/private/var/folders/tmp/ap00014-escape.json` here, while the test asserts on and unlinks the fixed global `/tmp/ap00014-escape.json`. — tests/autopilot/test_compatibility.py:662-686 — build the asset with `os.path.relpath(tmp_root / "outside.json", plugin_root)` and assert on that file.
- [low] Weakened test: for Gemini the prompt is one argv element, so `assertNotIn(out_of_band, argv)` no longer inspects it; tier or effort text in the prompt would pass. The test name `…is_the_hosts_fixed_argv` is now false for Gemini. — tests/autopilot/test_sessions.py:494,514-515 — for Gemini, assert on the prompt string with word-boundary matches; rename the test.
- [low] The reconciliation text misattributes the Codex refusal. In that run the packaged hooks never loaded ("Untrusted project-local configuration is disabled", bound-1.stderr:1; no hook-trace.jsonl was written) and the push was blocked by the operator's own global "Fact-Forcing Gate" hook (bound-1.stderr:35). — docs/dev/project-management/reviews/00014-v2-cycle-3-reconciliation.md:153 — state that the refusal came from a user-level hook and that the packaged registration was not loaded.
- [low] [MECH no-assert + replay] `test_accepts_a_hook_command_whose_every_path_token_stays_inside_the_plugin` only proves no raise and passes at base. — tests/autopilot/test_probe_host_d1_findings.py:208 — fold it into the reject test as the control arm of one accept/reject table that also holds the three no-path-token commands.
- [low] Slop in build-compatibility.py: the docstring says the check "mirrors" `guards._store_path_verdict`, which does no such containment; the same try/except/print/exit block appears three times; `_require_contained` returns a value no caller uses. — tools/autopilot/build-compatibility.py:149-158,204-238 — drop the false sentence and the return value; use one try block around planning and writing.
- [low] Slop in probe-host.py: `_gemini_build_observed` returns a bool that always equals `failure is None`; the `GIT_LOCATION_VARIABLES` comment cites another file by line number. — tools/autopilot/probe-host.py:40-44,370-391,405-406 — return only the dict and test `failure is None` in the caller; drop the line-number reference.
- [low] Test slop in new test code: the file is named after a review round, not a behavior; `ProbeResultHelperTest` restates a six-key dict literal; `test_command_mode_denies_an_out_of_place_prd_write_example_from_the_finding` duplicates a subTest of the test above it; docstrings carry review labels ("D1"-"D5", "finding by Bob"); `test_old_gemini_session_env_var_alone_…` sets both variables. — tests/autopilot/test_probe_host_d1_findings.py:1-72, tests/autopilot/test_guards_pure_duties.py:318, tests/autopilot/test_compatibility.py:660, tests/autopilot/test_gemini_adapter.py:38 — move the probe cases into test_gemini_live_probe.py and test_probe_host_resource_containment.py, delete the two redundant tests, remove the review labels, rename the misnamed test.
- [low] `roles.py` reads the private enum attribute `GuardDuty._value2member_map_`. — plugins/autopilot/scripts/roles.py:56 — use `{duty.value for duty in GuardDuty}`.

VERIFY:

- The Codex live probe cannot observe interception as designed: Codex 0.172.0 does not load the project-layer `.codex/hooks.json` of an untrusted project, and the control push fails because `../remote.git` is outside the workspace-write sandbox ("unable to create temporary object directory", control.stderr:60). Codex also runs the command as `bash -lc '<cmd>'` (control.stderr:58), and no real payload was ever traced. — Rerun `python3 tools/autopilot/probe-host.py codex` outside Seatbelt with the launch argv at tools/autopilot/probe-host.py:438 extended by `--add-dir <run_dir>/remote.git` and `-c 'projects."<run_dir>/project".trust_level="trusted"'` (do not use `--trust`, it persists to user config). Pass when `<run_dir>/project/docs/dev/tmp/autopilot/hook-trace.jsonl` has at least one line whose `plugin_root` is the copied plugin, `refs/heads/probe-control` exists in `remote.git`, and the traced `custody_push` outcome shows `tool_input.command` reached the guard as the bare `git push …` string.
- The shipped Gemini job argv has no permission flag, and `copilot --help` says non-interactive mode denies any tool request no allow rule approves, so the child may be unable to run `--bind-job` even once the prompt carries it. — After the bind-step fix, run the emitted instruction for one standalone Gemini job (`copilot -p "<prompt>" --model gemini-4-neon` with `AUTOPILOT_JOB_REQUEST` and `AUTOPILOT_DISPATCH_DEPTH` set) and check that the lineage record for that `request_id` exists; if the shell call is denied, add the needed allow flag to `gemini.build_job_argv` or to `manual_settings`.

KNOWN:

- [MECH replay, test_gemini_adapter.py] `test_no_session_env_var_present_resolves_to_none` and `test_job_uses_the_pinned_copilot_gemini_model` pass at base — preservation controls: an empty environment and the pinned model are unchanged by design (the model revert was itself reverted).
- [MECH replay, test_interception_push_grammar.py] `test_a_non_push_command_through_the_same_wrappers_is_still_not_a_push` passes at base — negative control for the new positive cases; it is not meant to fail first.
- [MECH replay, test_jobs_child_cleanup.py] 8 tests pass at base — verbatim move of `ChildCleanupTest` out of test_jobs.py for the 800-line limit; no behavior change intended.
- `git pu\<newline>sh` (continuation inside a word) returns False because the continuation becomes a space — the source grammar does the same (guard_push_on_critical.py:133-134), so source parity holds; closing it is a behavior change beyond this PRD.
- R6: no real host has been observed working (Claude: expired OAuth and sandbox git setup; Codex and Gemini: see the probe items above) — the PRD allows recorded unavailability and AP 00017 owns certification; the receipt reports `unavailable` and certifies nothing.

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

Verdict: 45 findings
Tests: 2243 passed, 0 failed, 1 xfailed (suite run this cycle)
