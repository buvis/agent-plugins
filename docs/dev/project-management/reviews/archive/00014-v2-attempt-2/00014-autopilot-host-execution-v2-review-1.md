---
prd: docs/dev/project-management/prds/wip/00014-autopilot-host-execution-v2.md
review: 1
date: 2026-11-29
head_sha: 330b17eb4cdc29cc69ebdd20ff17696ea75159e8
codex_thread_id: 01a22469-7ccd-7f32-9fad-43b48bf09c24
reviewers: alice,blake,bob,carl,eve
agents:
  alice: available
  blake: available
  bob: available
  carl: available
  eve: available
dispatch_rows:
  bob: 6c2991f1
  carl: 7a95fdc1
---

# Review: 00014-autopilot-host-execution-v2

Diff range: `3a2c5a1a79534b10cf047b3a4016cb70731630b3..330b17eb4cdc29cc69ebdd20ff17696ea75159e8`

codex_rung_guard: fired (1 codex-implemented task(s))

Readmission batch `202611282319`, cycle 1 of cap 3. This is a fresh full review
of the sealed cycle-3 recovery; the attempt-1 review files live under
`reviews/archive/00014-v2-attempt-1/` and were kept out of the blind lens.

## Review Summary

Reviewed: 3 completed tasks (all three are post-hoc records of the attended
`cap_regression` recovery; no code was written in this build).
PRDs checked: 00014-autopilot-host-execution-v2.md

### Agent Status

- Alice: available (consensus, legacy engine)
- Blake: available (blind, PRD-only)
- Bob: available (codex doubt + consensus; first dispatch refused the inlined
  prompt at 2302192 characters against codex's 1048576-character limit, so the
  one retry re-dispatched a prompt whose inlined diff is path-scoped to this
  PRD's own trees: the controller trees of AP 00018-v2 and AP 00019 and the two
  generated data files `tools/autopilot/source-map.json` and
  `tests/autopilot/hook_characterization.json` are excluded. The other four
  lenses reviewed the whole range unscoped.)
- Carl: available (copilot backend, model gemini-3.8-flash)
- Eve: available (Fable doubt lens, added by the codex doubt-roster guard)

### Provenance notes

- `review-stage` ran the gate at this HEAD and exited 0, but its parser found no
  summary line it recognised (`Tests: counts unavailable (suite run this cycle,
  exit 0, no PASS/FAIL/SKIP/EXIT summary line)`) and wrote no
  `last-verification.json`. The counts in the `Tests:` line below are read
  verbatim from that run's own log, `docs/dev/tmp/gate-v2c1-330b17e.log`
  line 32: `2207 passed, 1 xfailed in 486.69s`. A separate `autopilot verify`
  run at the same HEAD reported the same counts and the same parse failure.
- `agents/eve.md` emits FIX / VERIFY / KNOWN buckets rather than issue lines, so
  her raw output file carries a transcription block whose issue lines keep her
  own leading sentence per item. That block is what the consolidator read.
- The pack built cleanly.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Found By |
|-----|-----------|----------|-------|------|----------|
| R1 | [3/5] | 🟡 Medium | `run_live_gemini` is 67 lines and `run_live` is 51 lines, over the 50-line limit (AGENTS.md, rubric R12). Split `run_live_gemini` into launch, classify-failure and build-observed steps. Move the per-run result-record dict into one helper, because `run_live` builds the same record three times. | tools/autopilot/probe-host.py:273 | Alice, Bob, Carl |
| R2 | [3/5] | 🟡 Medium | `test_jobs.py` is 802 lines, over the 800-line limit (R13). Move one coherent group of classes into a sibling file. The existing `test_jobs_bind.py`, `test_jobs_payload.py` and `test_jobs_write_request_file.py` show the pattern. | tests/autopilot/test_jobs.py:802 | Alice, Bob, Carl |
| R3 | [2/5] | 🟡 Medium | The Gemini live probe launches `copilot` with `--allow-all-tools --no-ask-user`. The recorded run was denied ("no one to approve shell path") for the recording command, so the probe design as shipped likely cannot observe identity. `GEMINI_SESSION_ID` is also asserted as a host variable with no recorded real-host confirmation. `hosts.json` still declares gemini `identity` and `isolation`, which the only real run did not observe. | tools/autopilot/probe-host.py:284 | Blake, Eve |
| R4 | [1/5] | 🟠 High | `hosts.json` `role_requirements` and `implementor_duties` are never read by any code or test. `roles.py` hardcodes its own `REQUIRED_CAPABILITIES`, and implementor roles check only the generic `interception` capability. The "input/guard requirements" for roles (Phase 1 task 3) are not enforced, and the JSON can drift from the code unnoticed. | plugins/autopilot/contracts/hosts.json:21 | Blake |
| R5 | [1/5] | 🟠 High | `diagnose` and `--resolve-roles` build `implemented` only from adapter constants (`IMPLEMENTED_CAPABILITIES`). Static binary or auth results never reach role status. In the reviewer's `--diagnose` run Claude reported `no_auth` on every capability, yet `source-parity` was `resolvable` with Claude roles `resolved` and empty `missing`. The spec asks that missing support report the specific role/capability blocker. | plugins/autopilot/scripts/doctor.py:101 | Blake |
| R6 | [1/5] | 🟠 High | No real host has been observed working. The committed receipt cites probe evidence where Claude and Codex ended `preparation_failed` and Gemini ended `session_not_traced`. `prepare()` for claude and codex succeeds today, so the cited evidence is stale and was not rerun against final bytes. Unavailability is honestly recorded, and the spec allows that, but "verify real invocation/resources/identity/interception" is satisfied only by fake-binary tests. | docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json:41 | Blake |
| R7 | [1/5] | 🟠 High | Probe preparation inherits Git repository selectors. With `GIT_DIR` or `GIT_WORK_TREE` set, changing cwd does not isolate the commit or remote configuration writes from the caller's repository. | tools/autopilot/probe-host.py:112 | Bob |
| R8 | [1/5] | 🟠 High | The compatibility generator accepts arbitrary registration asset paths as output destinations and follows symlinked directories when writing or removing assets. A successful build can change files outside the plugin root. | tools/autopilot/build-compatibility.py:149 | Bob |
| R9 | [1/5] | 🟠 High | The probe checks only the second shell token of each registered hook command. It can approve a registration whose full command uses undeclared resources, contradicting the Phase 2 containment requirement. | tools/autopilot/probe-host.py:131 | Bob |
| R10 | [1/5] | 🟠 High | The Bash document-location guard checks only misplaced lifecycle directories. It permits direct shell writes to PRD paths that the same duty rejects when supplied as file-edit paths. | plugins/autopilot/scripts/guards.py:211 | Bob |
| R11 | [1/5] | 🟠 High | Doctor credits identity and isolation from a record whose invocations all failed. The facade test explicitly expects `certifiable: true` for that case, contrary to the Phase 2 evidence rule. | tests/autopilot/test_facade.py:444 | Bob |
| R12 | [1/5] | 🟠 High | `is_git_push` is not a superset of the source push grammar, so `custody_push` is never consulted for common forms (`bash -lc "git push"`, `make push`, backslash-newline splits and quoted-argument forms were reproduced False). | plugins/autopilot/scripts/guards.py:322 | Eve |
| R13 | [1/5] | 🟠 High | The Gemini adapter reads `GEMINI_SESSION_ID`, but the host moved to the Copilot CLI, which sets `COPILOT_AGENT_SESSION_ID`. The tests pass only because the fake `copilot` injects the old variable, a test-local resolver Phase 0 task 2 forbids. | plugins/autopilot/scripts/gemini.py:30 | Eve |
| R14 | [1/5] | 🟠 High | The shipped Gemini job argv is known broken. `build_job_argv` returns `copilot -p "Follow the instructions on standard input." --model gemini-4-neon` with the request on stdin, and the recovery's own real run reported it could not find its instructions. | plugins/autopilot/scripts/gemini.py:35 | Eve |
| R15 | [1/5] | 🟡 Medium | `_run_saga_body` is 56 lines, over the 50-line limit. Split the saga step handling into a helper. | plugins/autopilot/controller/autopilot_state/files.py:569 | Alice |
| R16 | [1/5] | 🟡 Medium | `doctor._any_invocation_succeeded` treats any exit 0 as "Gemini CLI ran". That sets `gemini_cli_available=True` and adds Carl and Eve to the claude-free roster on evidence from a run that executed nothing. | plugins/autopilot/scripts/doctor.py:89 | Blake |
| R17 | [1/5] | 🟡 Medium | `interception.run_hook` always passes `seam=None`, so every stateful and controller-fact duty refuses in a bound session, while an unbound cwd skips those duties entirely. | plugins/autopilot/scripts/interception.py:268 | Blake |
| R18 | [1/5] | 🟡 Medium | "Retain Claude hooks through supported packaging" is met only as an unactivated asset: `activated: false`, no hooks reference in `plugin.json`, and the Codex asset needs a variable no real Codex session sets. | plugins/autopilot/contracts/hosts.json:7 | Blake |
| R19 | [1/5] | 🟡 Medium | Hook input accepts a non-string `cwd` and substitutes the hook process directory. A malformed payload can produce an unbound allowance instead of `hook_input_invalid`. | plugins/autopilot/scripts/interception.py:242 | Bob |
| R20 | [1/5] | 🟡 Medium | A missing host binary exits before the probe writes evidence. The resulting usage error leaves doctor without a record of the latest unavailability. | tools/autopilot/probe-host.py:422 | Bob |
| R21 | [1/5] | 🟡 Medium | `--record-session` sets `traced` from path validation and resolves the path again during the write. It can report `traced: true` when the file cap or a write failure prevented an append. | plugins/autopilot/scripts/autopilot.py:304 | Bob |
| R22 | [2/5] | 🟡 Medium | The mechanical check flags the lease-epoch test for having no assertion that the stale finish was rejected. | tests/autopilot/test_controller_rework13_recovery.py:158 | Bob, mech-check |
| R23 | [2/5] | 🟡 Medium | The mechanical check flags the packed-refs test for accepting either outcome. It does not pin the expected start commit. | tests/autopilot/test_cycle2_entry_tasks.py:120 | Bob, mech-check |
| R24 | [1/5] | 🟡 Medium | The blocker `no_package_local_registration_surface` is false for the Copilot host, whose CLI documents hook files and plugin hooks; the blocker literal is also duplicated in three places. | plugins/autopilot/scripts/gemini.py:6 | Eve |
| R25 | [1/5] | 🟡 Medium | The hook entry fails open when the interpreter is too old or an unexpected exception occurs: on a 3.9 `python3` every `--hook` call exits 1 and all nine duties vanish without notice. | plugins/autopilot/scripts/autopilot.py:325 | Eve |
| R26 | [1/5] | 🟡 Medium | The three new request-bearing modes (`--request-job`, `--bind-job`, `--close-child`) skip the live-state input guard that `--group-findings` and `--facts` apply. | plugins/autopilot/scripts/autopilot.py:71 | Eve |
| R27 | [1/5] | 🟡 Medium | The `no_coordinator_runtime_in_plugin` scenario scans the seven v1 files only; `NEW_MODULE_FILES` omits `interception.py` and `roles.py`, and `interception.py` holds the package's only `while True:`. | tests/autopilot/test_compatibility.py:82 | Eve |
| R28 | [1/5] | 🟡 Medium | `_normalize_rel` compares paths lexically, so an in-repo path spelled through a symlinked prefix counts as "outside a known repository" and is allowed. | plugins/autopilot/scripts/guards.py:156 | Eve |
| R29 | [1/5] | ⚪ Low | `run_live_gemini` repeats the failure classification that `observe` already does, with a different precedence, so a timeout with an escaped trace classifies differently on gemini than on claude and codex. | tools/autopilot/probe-host.py:299 | Alice |
| R30 | [1/5] | ⚪ Low | `close_native_child` and `_write_new` can create a new file anywhere under the project outside the controller state tree, and a failed write leaves a partial file and any created directories behind. | plugins/autopilot/scripts/jobs.py:335 | Blake |
| R31 | [1/5] | ⚪ Low | Extra CLI surface (`--record-session`, `--close-child`, `--resolve-roles`) and extra modules (`roles.py`, `interception.py`) are not in the PRD's structure list; the reviewer judged each in scope. | plugins/autopilot/scripts/autopilot.py:30 | Blake |
| R32 | [1/5] | ⚪ Low | `_AlwaysAllowSeam` lives in production `doctor.py`, though the design said the package ships no seam implementation. It is labeled `simulated: true` and is never used for real decisions. | plugins/autopilot/scripts/doctor.py:38 | Blake |
| R33 | [1/5] | ⚪ Low | `test_prepare_rejects_a_source_tree_whose_symlink_escapes_outside_it` asserts `assertRaises(Exception)`, and the mechanical replay shows it passes against the pre-change code. | tests/autopilot/test_probe_host_resource_containment.py:82 | Eve |
| R34 | [1/5] | ⚪ Low | The sealed host receipt records only a focused 213-test gate over 8 files, yet every AP 00014 asset row cites it as `passed`. | docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json:29 | Eve |
| R35 | [1/5] | ⚪ Low | The README list of capability IDs omits `hook-v1`, which `--list-capabilities` prints and the same section documents. | plugins/autopilot/README.md:350 | Eve |
| R36 | [1/5] | ⚪ Low | A test branches on the implementation rule: `if field == "role_id" and "-" in value` turns three "near_miss" rows into refusals, under a `near_miss` label. | tests/autopilot/test_jobs.py:97 | Eve |
| R37 | [1/5] | 🟡 Medium | 2 touched test(s) pass against the pre-change code: test_scrubbed_and_authenticated_envs_reach_the_child_process, test_aborting_build_leaves_no_bundle_behind_for_any_declared_host | tests/autopilot/test_compatibility.py | mech-check |
| R38 | [1/5] | 🟡 Medium | 2 touched test(s) pass against the pre-change code: test_malformed_workflow_fields_are_rejected, test_workflow_default_matches_frozen_initial_state | tests/autopilot/test_controller_protocol.py | mech-check |
| R39 | [1/5] | 🟡 Medium | 5 touched test(s) pass against the pre-change code: test_bundle_schema_permits_every_runtime_capability, test_bundle_schema_permits_every_runtime_operation, test_workflow_schema_permits_an_empty_tasks_or_jobs_array_too, test_installed_bundle_capabilities_equal_runtime_discovery, test_installed_bundle_operations_equal_runtime_discovery | tests/autopilot/test_controller_rework13_contracts.py | mech-check |
| R40 | [1/5] | 🟡 Medium | 8 touched test(s) pass against the pre-change code: test_an_absolute_path_outside_the_root_keeps_the_whole_path_check, test_command_mode_denies_a_bare_lifecycle_path_outside_the_store, test_fails_closed_when_neither_document_path_nor_command_is_given, test_allows_a_non_phase_skill_below_max_child_depth, test_allows_any_other_skill_and_persona_dispatch, test_denies_dispatching_a_whole_phase_skill +2 more | tests/autopilot/test_guards_pure_duties.py | mech-check |
| R41 | [1/5] | 🟡 Medium | 1 touched test(s) pass against the pre-change code: test_accepts_every_valid_name_status_reason_combination | tests/autopilot/test_hosts_contract.py | mech-check |
| R42 | [1/5] | 🟡 Medium | 1 touched test(s) pass against the pre-change code: test_prepare_rejects_a_source_tree_whose_symlink_escapes_outside_it | tests/autopilot/test_probe_host_resource_containment.py | mech-check |
| R43 | [1/5] | 🟡 Medium | 3 touched test(s) pass against the pre-change code: test_bare_backed_root_without_git_context_is_refused, test_git_dir_and_work_tree_come_as_a_pair | tests/autopilot/test_verify_bare_worktree.py | mech-check |

### Auto-dismissed (ledger)

- Blake, Low: `jobs.derive_ancestry` opens `project_root / env[JOB_ENV]` with no
  containment check. An absolute path or `..` is read, though the content must
  pass `request_id` validation (plugins/autopilot/scripts/jobs.py:317) —
  single-voice.

## Alice

Alice raised R1, R2, R15 and R29. Her verification at this HEAD: the exact PRD
suite gave 2207 passed, 1 xfailed, 0 skipped; `python3 scripts/validate.py`
validated 4 plugin packages and 16 skills; `python3 -m unittest discover -s
scripts` ran 59 tests, all OK. The one xfail is the strict "review acceptance
deferred to AP 00020" case and is documented, not a hidden failure. The only
`pytest.skip` calls are environment guards and none fired. She found no secrets,
`shell=True`, `eval`, `exec` or `os.system` in the changed plugin and tool
scripts, and judged the `print(` calls CLI output rather than debug statements.
She refuted both mechanical tautology flags with the surrounding assertions.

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
R13: fail

## Blake

Blake reviewed PRD-only and located the code himself. He confirmed the v1
CRITICAL is gone (the provenance test passes with the host receipt chain), that
no provider CLI is spawned in the plugin's host and job scripts, that a bound
`git push`, a `bash -c "git push"` wrapper and a bad store path are denied, and
that the docs and CHANGELOG state no host is certified. He raised R4, R5, R6,
R3, R16, R17, R18, R30, R31, R32 and the ledger-dismissed low row.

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
B15: fail
B16: fail
B17: pass
B18: pass
B19: pass

## Bob

Bob carried the doubt rubric and the de-slop lens on codex. He raised R7, R8,
R9, R10, R11, R19, R20, R21, R22, R23 and the two size rows R1 and R2. His FIX
bucket named a repair and a regression test for each. His VERIFY and KNOWN
buckets were empty.

R1: fail
R2: fail
R3: pass
R4: fail
R6: pass
R7: fail
R8: fail
R9: fail
R10: fail
R11: pass
R12: fail
R13: fail

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

## Carl

Carl ran on the copilot backend with model gemini-3.8-flash and raised the two
size rows plus the `run_live` size row, all already covered by R1 and R2.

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
R13: fail

## Eve

Eve ran the Fable doubt lens (added by the codex doubt-roster guard) and returned
13 FIX, 3 VERIFY and 6 KNOWN items; three FIX items are high severity (R12, R13,
R14). Her own checks at this HEAD: the full PRD gate gave 2207 passed, 1 xfailed,
exit 0; `python3 scripts/validate.py` gave 4 packages and 16 skills;
`build-compatibility.py --check` and `update_helper_map.py --check` both exited
0. She did not run live host probes. She left three scratch directories in the
system temp dir that she could not remove.

Her three VERIFY items are **not queued** as verification checks. Each one asks
for a live host probe or a hand-started real host session: that is a real host
launch which spends credits and changes state, not a project verification
command, and this PRD's standing constraint is that the host probes stay
unavailable and are never re-requested. They are recorded as deferred evidence
gaps instead (see R6 and the decision log), so the gap stays visible rather than
being silently dropped.

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

Verdict: 43 findings
Tests: 2207 passed, 0 failed, 1 xfailed (suite run this cycle)
