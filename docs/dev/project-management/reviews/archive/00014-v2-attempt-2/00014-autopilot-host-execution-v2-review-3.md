---
prd: docs/dev/project-management/prds/wip/00014-autopilot-host-execution-v2.md
review: 3
date: 2026-11-29
head_sha: 481ccaf4c69a496714ac2f74cfbc36d72ea3ba02
codex_thread_id: 01a22469-7ccd-7f32-9fad-43b48bf09c24
reviewers: alice,blake,bob,carl,eve
agents:
  alice: available
  blake: available
  bob: available
  carl: available
  eve: available
dispatch_rows:
  bob: a7b090f1
  carl: 6ba92bef
---

# Review: 00014-autopilot-host-execution-v2

Diff range: `29ce51718599bd6b0c435e937a6859b3f4caa748..481ccaf4c69a496714ac2f74cfbc36d72ea3ba02`

codex_rung_guard: fired (1 codex-implemented task(s))

Readmission batch `202611282319`, cycle 3 of cap 3. Incremental review of the
cycle-2 rework commits (`--since 29ce5171`), scoped by the prior review file's
`head_sha`. The v1/v2 attempt-1 history under `reviews/archive/00014-v2-attempt-1/`
was kept out of the blind lens, as in cycles 1 and 2.

## Review Summary

Reviewed: 11 completed tasks (tasks 8-11 are the cycle-2 rework; tasks 1-7 were
reviewed in cycles 1 and 2).
PRDs checked: 00014-autopilot-host-execution-v2.md

### Agent Status

- Alice: available (consensus, legacy engine)
- Blake: available (blind, PRD-only)
- Bob: available (codex doubt + consensus; the inlined prompt was 551462 bytes,
  inside codex's 1048576-character limit, so the whole range was reviewed
  unscoped; the cycle-2 codex thread was resumed via `--resume-thread`)
- Carl: available (copilot backend)
- Eve: available (Fable doubt lens, added by the codex doubt-roster guard)

### Provenance notes

- **Test gate, corrected.** `review-stage` was given a mis-specified gate
  command (`uv run --no-project --with pytest python -m pytest tests`), which
  omitted the `jsonschema` and `pyyaml` test dependencies and collected the
  broken `tests/specflow/fixtures/**` modules; it recorded
  `Tests: counts unavailable (suite run this cycle, exit 2, ...)`. The suite was
  then re-run at this exact HEAD with a clean tree using the project's own
  pinned requirements
  (`uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot`)
  and exited 0: `2267 passed, 1 xfailed in 435.46s`
  (log `docs/dev/tmp/gate-v2c3-fixed2.log:149`). Alice and Eve each ran the same
  gate independently and both report `2267 passed, 1 xfailed, exit 0`. The
  `Tests:` line below is that result. The canonical gate command for this repo
  is the `--with-requirements tools/autopilot/requirements-test.txt` form; the
  earlier cycles' parser gap is unrelated and still present.
- The staged context file's `## Test gate` section was corrected before the
  reviewers were dispatched, but Blake's prompt had already been rendered from
  the stale section, so his report opens by saying he could not confirm the
  exit criterion. That caveat is an artefact of the staging order, not a
  finding: the suite is green at the reviewed revision.
- `agents/eve.md` emits FIX / VERIFY / KNOWN buckets rather than issue lines, so
  her raw output file carries a transcription block of `[EVE]` issue lines. That
  block is what the consolidator read. Her `[HIGH]`/`[MED]`/`[LOW]` labels were
  mapped to 🟠/🟡/⚪ respectively.
- Carl reported `[CARL] ✅ No issues found` and every consensus rule `pass`. One
  of his narrow runs showed
  `test_helper_map_refresh_agreement.py::test_a_probe_failure_that_is_not_an_absent_work_tree_is_refused[probe-answers-false]`
  failing; he raised no finding for it. It was re-run here both selectively and
  as the whole file under his own Python 3.12 interpreter and passed both times
  (`1 passed, 29 deselected`; `30 passed`), and the full gate passes it. It was
  interference from his own concurrent `git` shells, not a defect in the diff.
- The pack built cleanly. `review-stage` reported no errors.
- No prior-cycle verification-check queue exists
  (`00014-autopilot-host-execution-v2-checks-2.json` was never written, because
  cycle 2's VERIFY bucket named no runnable command), so nothing was carried
  forward.
- Eve's VERIFY bucket is empty again this cycle, so no `checks-3.json` queue was
  written.
- **The fail-first replay block is unreliable this cycle.** Eve established the
  cause: `replay_tests_against_base.py` runs an unpinned
  `uv run --no-project --with pytest`, which resolved pytest 9.2.0; that version
  prints `PASSED` for a `subTest`-using test plus a separate `SUBFAILED` line,
  and the script's `RESULT_RE` does not match `SUBFAILED`. Alice independently
  replayed the new tests against base `29ce517` in a scratch copy and found 18
  of them failing there. Both lenses therefore refute most of the 10 `[MECH]`
  replay rows below. The rows are still absorbed as findings (R32-R39, plus the
  `mech-check` finder on R1 and R25) and the decision gate dispositions them;
  the replay defect itself belongs to the installed autopilot plugin 0.10.0, not
  to this repository, and is reported to the operator rather than fixed here.
- The two tautological-test checks found nothing (322 test functions in 13 test
  files checked).

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Task | Found By |
|-----|-----------|----------|-------|------|------|----------|
| R1 | [3/5] | 🟡 | `EffortForwardingCorrectedTargetTest.test_effort_mismatch_is_a_corrected_target` calls no shipped code. It compares two values read from the same JSON fixture (`input_has_effort` against `target_has_effort`, both from `hook_characterization.json`), so it can fail only if someone edits the fixture. Its name and docstring say "corrected target" for the Sonnet effort case, while the disposition row v1c2-R14 admits it "is not evidence of a fix". That contradiction is why the earlier R10 ("effort_forwarding enforced by no executable check") is only partly closed. The PRD says forwarding is OV 00059, so no code-bound test is required. Rename it to say it checks fixture consistency, or add an assertion on shipped code, such as `claude.build_job_argv` never carrying `--effort` while the job metadata requires `effort`. | tests/autopilot/test_host_argv.py:744 | 10 | ALICE, BOB, EVE, mech-check |
| R2 | [2/5] | 🟠 | The receipt changes `package_revision` while its retained `real_host.reason` still describes the earlier attempts as occurring at the tested package revision. This makes the probe evidence appear newer than it is. Eve's detail: commit 8bd5c3f changed only `package_revision` to 46d27cf; the recorded gates say 262, 45 and 116 passed while the same file lists at the sealed bytes give 274, 49 and 112; the lists omit test_compatibility_path_containment.py, test_probe_host_d1_findings.py and test_probe_host_session_scrub.py; the three probes are stamped 01:05:02Z while 46d27cf was committed at 03:07:25Z. | docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json:8 | general | BOB, EVE |
| R3 | [2/5] | 🟡 | In `_check_declared_scripts`, the `if not paths: raise ResourceEscape(...)` branch can no longer run. Every command now has to equal the generated command (`python3 "<root>/scripts/autopilot.py" ...`) before that line, and that command always has a `/` token once `PLUGIN_ROOT_EXPR` is replaced. Delete the dead branch, or fold the "first path token" checks into the equality check. `_generated_hook_command` also re-executes `build-compatibility.py` with `exec_module` for every hook entry; load it once per call or cache it. | tools/autopilot/probe-host.py:172 | 5 | ALICE, EVE |
| R4 | [2/5] | 🟡 | `roles.host_duty_coverage` reads and indexes the packaged bundle (`["duty_coverage"]`) with no handling. A missing or malformed bundle surfaces as a raw `FileNotFoundError` or `KeyError` from `--resolve-roles`. Raise a named error, or add a test that every host in `PROVIDER_HOSTS` has a bundle with `duty_coverage`. The implementor blockers for a no-interception host now list the same gap twice, as `gemini:interception` and as each `gemini:<duty>`. | plugins/autopilot/scripts/roles.py:42 | 8 | ALICE, BOB |
| R5 | [2/5] | 🟡 | Gemini receives the same prompt in `-p` and stdin, and the launch steps still tell the operator to pipe it. The new regression test requires this duplication even though `-p` now carries the complete prompt. | plugins/autopilot/scripts/jobs.py:485 | 8 | BOB, EVE |
| R6 | [1/5] | 🟠 | No real-host probe has ever observed a capability. Every record under docs/dev/tmp/autopilot/probes/ shows `not_observed`. The newest claude and codex records say `preparation_failed`. The only codex run that launched hosts (codex-20261128T232428Z) shows `no_trace_lines` and `control_did_not_execute`. Both gemini records say `shell_execution_denied`. The Phase 2 acceptance wants verification of real invocation, resources, identity and interception for the selected roles. The code and tests exist, but no successful real run backs the claim. The PRD allows unavailability to be recorded honestly, so this is a gap in evidence, not a lie. The probe records sit in a gitignored tree and none is committed. `prepare()` works at HEAD when I call it directly, so the `preparation_failed` records came from an earlier state or a different environment. | tools/autopilot/probe-host.py:430 | general | BLAKE |
| R7 | [1/5] | 🟠 | Role "resolved" and profile "resolvable" status come only from per-adapter `IMPLEMENTED_CAPABILITIES` constants. The PRD says host support, isolation and real probing cannot be closed by a capability constant. `--diagnose` on this repo reports the codex-gemini profile as `status: resolvable` with every role `resolved`, while all `observed` capability lists are empty. The static probe also reports codex and gemini `isolation: supported` from the constant plus an auth check. Certification is correctly kept false (`certifiable: false`), but a reader can take "resolved/supported" as support. The codex adapter has no isolation code of its own. Isolation rests on host-neutral job binding in jobs.py. | plugins/autopilot/scripts/roles.py:120 | general | BLAKE |
| R8 | [1/5] | 🟠 | The probe interpolates the hook event key from JSON into the expected shell command before validating it. A command that matches this template can still contain shell syntax supplied through the event key. | tools/autopilot/probe-host.py:159 | 9 | BOB |
| R9 | [1/5] | 🟠 | The compatibility builder checks containment before mutation but reopens output directories by path for unlink, temporary-file creation and replacement. A directory replaced after validation can redirect those operations outside the package. | tools/autopilot/build-compatibility.py:216 | 9 | BOB |
| R10 | [1/5] | 🟠 | The Bash guard treats an extensionless operand as a directory unless it follows a redirect. A file-creation command can therefore create a regular file at a missing `prds/<stage>` path that file-edit mode would refuse. | plugins/autopilot/scripts/guards.py:236 | 8 | BOB |
| R11 | [1/5] | 🟠 | `is_git_push` is still not a superset of the source grammar (prior R16 partly open). Against source `is_push_like` (claude-autopilot e960ef1, hooks/guard_push_on_critical.py:183, 246, 248) the port differs in three ways: it matches the whole word `push` where the source tests a substring of the quote-stripped segment; it does not drop redirections before it unwraps; and it tests `"$(" in token` after `_BRACKET_CHARS` replaced every `(` with a space, so that clause cannot fire. The source reports push-like and HEAD returns False for `bash scripts/git_push.sh`, `make release_push`, `make git_push`, `sh -c "./deploy_push"`, `make pu"sh"`, `>log make push`, `2>/dev/null make push`, `</dev/null bash push.sh` and `deploy "$(date +%s)" push`. `git 2>&1 push`, a literal push, is also False (same at base) because `_SEGMENT_SPLIT` cuts at the `&`. Fix: test `"push" in` the quote-stripped segment (a substring `_WORD_PUSH` keeps all 151 guard tests green, the four quoted-text controls included); skip redirect operators and their operands before the wrapper walk and do not split on an `&` next to `<` or `>`; test `$(` on the segment before bracket stripping; add the ten commands as test cases. | plugins/autopilot/scripts/guards.py:400 | 8 | EVE |
| R12 | [1/5] | 🟡 | The check in `_planned_files` at build-compatibility.py:199 (`_require_contained(asset_path, plugin_root)`) is redundant. The asset is now pinned to `compatibility/{host_id}/hooks.json`, and `_validate_all_contained` checks every planned path again in `main`. Drop the inner call. In roles.py:63, `{d.value for d in GuardDuty}` is rebuilt for each duty inside the comprehension. Hoist it to a local set. | tools/autopilot/build-compatibility.py:199 | 9 | ALICE |
| R13 | [1/5] | 🟡 | `run_hook` catches only TypeError, AttributeError, KeyError and IndexError, and `_hook` also catches ValueError. Any other exception, such as a PermissionError from `Path.exists` in `find_binding`, produces a traceback and exit 1. Claude Code treats exit 1 as non-blocking, so this fails open. A NUL byte in `cwd` correctly gives exit 2. | plugins/autopilot/scripts/interception.py:267 | general | BLAKE |
| R14 | [1/5] | 🟡 | `derive_ancestry` opens `project_root / env[JOB_ENV]` with no containment check. An absolute path or a `..` path is read, and symlinks are followed. The read is size-bounded and the content is revalidated against its request_id, so the impact is low. | plugins/autopilot/scripts/jobs.py:317 | general | BLAKE |
| R15 | [1/5] | 🟡 | The Codex hook asset depends on `${AUTOPILOT_PLUGIN_ROOT}` being set by the launching environment. It is not set by Codex itself, and the README says so. If it is unset, the command points at `/scripts/autopilot.py` and fails. The asset is `activated: false`, so there is no live exposure today. Codex `CODEX_SESSION_ID` identity is documented in host-markers.md, but no live codex run has traced it. | plugins/autopilot/compatibility/codex/hooks.json:9 | general | BLAKE |
| R16 | [1/5] | 🟡 | The custody classifier splits shell segments before parsing quotes. A separator inside a quoted commit message can make ordinary message text look like a second command and block the commit in a bound session. | plugins/autopilot/scripts/guards.py:414 | 8 | BOB |
| R17 | [1/5] | 🟡 | The reject branches of the new `_store_dir_allowed` are unpinned. With its body replaced by `return True` the same 151 tests pass, so nothing would catch `mkdir docs/dev/project-management/prds/draft`, `touch docs/dev/project-management/scratch/notes` or `cp a docs/dev/project-management/meta/notes` becoming allowed. Every existing deny case has a dotted name or a redirect, so it never reaches this function; assumptions.md:13 admits the meta rule was never exercised. Fix: add those three commands as denied cases. | plugins/autopilot/scripts/guards.py:140 | 8 | EVE |
| R18 | [1/5] | 🟡 | Prior R2 is only partly fixed: a glob operand is still refused. `ls docs/dev/project-management/prds/*`, `ls docs/dev/project-management/prds/*/00014*`, `rg foo docs/dev/project-management/prds/*/` and `ls docs/dev/project-management/meta/*.md` all return "path not allowed in the project-management store". Every Claude and Codex Bash command passes through this duty (codex.py:106, reached from claude.py:123). Fix: for a token that is not a redirect target, treat a segment that holds `*`, `?` or `[` as a read pattern and allow it; add the four commands as allowed cases and keep `echo x > docs/dev/project-management/prds/*.md` denied. | plugins/autopilot/scripts/guards.py:252 | 8 | EVE |
| R19 | [1/5] | ⚪ | The pre-cycle-3 correction note in `assumptions.md` fixes Finding 3 and Finding 5, but Finding 2 still says the Gemini fix "adds a plain instruction sentence rather than reproducing the exact runnable command". The code now puts the full runnable `--bind-job` command in the `-p` prompt (jobs.py `_job_prompt`, gemini.py:82). Add the same kind of correction note to Finding 2. | docs/dev/project-management/meta/assumptions.md:8 | 8 | ALICE |
| R20 | [1/5] | ⚪ | `without_git_env` now removes every `GIT_*` variable from the probe's `git()` and from the host launch. Sibling `tools/autopilot/helper_map_successor.py` still strips only `GIT_DIR` and `GIT_WORK_TREE`. The reconciliation note lists this as left open. It is a duplicate scrub with two different rules, so record it as a follow-up item. | tools/autopilot/probe-host.py:42 | 5 | ALICE |
| R21 | [1/5] | ⚪ | The README, CHANGELOG and source map are honest. They claim no host support or certification, record the Gemini block and the Codex not-applicable duties, and say stateful duties refuse until AP 00016. No supervisor or queue code ships in the package. The only subprocess users are the pre-existing helpers (verification, dirty_tree, catchup, review_stage, cap_check). Adapters and jobs never spawn provider CLIs. Job intents and standalone launch instructions are emitted, not executed. | plugins/autopilot/README.md:382 | general | BLAKE |
| R22 | [1/5] | ⚪ | `_require_contained(asset_path, plugin_root)` inside `_planned_files` is redundant. The up-front `_validate_all_contained` covers the same path; with the line removed all 44 tests in test_compatibility and test_compatibility_path_containment pass. Prior R4 asked for one check. Fix: delete the line. Eve also notes the two symlink tests still do not pin the `is_symlink()` guards at build-compatibility.py:205 and :209. | tools/autopilot/build-compatibility.py:199 | 9 | EVE |
| R23 | [1/5] | ⚪ | The new mkstemp write path has an unpinned mode and no cleanup. With `os.chmod(tmp_name, 0o644)` removed the same 44 tests pass, and the bundles would land with mode 0600. A failed write or replace leaves `.<name>.<random>` in `compatibility/`, which `_existing_files` and `--check` do not see. Same class as precedent rows F29 and F13 of PRD 00004. Fix: assert mode 0o644 in `test_in_bounds_assets_still_get_planned_and_written`; unlink the temp file when the write or replace raises. | tools/autopilot/build-compatibility.py:258 | 9 | EVE |
| R24 | [1/5] | ⚪ | The `request` parameter of `build_job_argv` is now dead in all three adapters: Claude and Codex return a fixed list, and Gemini uses only `prompt`. Fix: drop the parameter and call `build(prompt)`; `_build_job_argv` keeps `request` for its error text. | plugins/autopilot/scripts/gemini.py:82 | 8 | EVE |
| R25 | [1/5] | ⚪ | For Gemini, `assertNotIn(out_of_band, argv)` compares whole argv elements, so it never looks inside the `-p` prompt, and the test name `test_build_job_argv_is_the_hosts_fixed_argv` is false for Gemini. The earlier row was discarded because R3's fix "should restore a binding assertion"; commit ae28c76 left the loop as it was. Fix: for Gemini, assert on the prompt string that tier, effort and the requester session id are absent; rename the test. | tests/autopilot/test_sessions.py:514 | 8 | EVE, mech-check |
| R26 | [1/5] | ⚪ | The redirect rule is lost when the operator or the target splits. `echo x >| docs/dev/project-management/prds/wip` and `echo x > $ROOT/docs/dev/project-management/prds/wip` are allowed at HEAD; base denied both. `>|` leaves `|` as the cleaned token, and the unquoted `$` becomes its own token; each clears `after_redirect` before the path is judged. Fix: keep `after_redirect` set until a token with `/` is judged and treat `>|` as a write operator; add both commands as denied cases. | plugins/autopilot/scripts/guards.py:270 | 8 | EVE |
| R27 | [1/5] | ⚪ | The changelog bullet lists three fixes that never existed outside commits 6c45dc6..ed59915 and omits the real net changes. Base 29ce517 already returns False for `git commit -m "fix push guard"`, allows both meta keepers, and denies the redirect onto `prds/<stage>`. Not listed: `make push`, `ssh host "git push"` and flagged `sudo` or `nice` now count as pushes, and command mode now allows store directory operands. Fix: rewrite the bullet to state the net changes since base. | plugins/autopilot/CHANGELOG.md:11 | general | EVE |
| R28 | [1/5] | ⚪ | The README still says `--resolve-roles` resolves "against each adapter's implemented capabilities". Implementor rows are now also blocked by the host bundle's `duty_coverage` (roles.py:165-169). Fix: add that clause; the README is a receipt path, so reseal together with the receipt fix. | plugins/autopilot/README.md:373 | general | EVE |
| R29 | [1/5] | ⚪ | The dispositions record still holds a stale Phase 2 section. Line 169 gives "5 failed, 1843 passed ... exit code 1" as the final summary; line 174 gives 3 packages and 15 skills (now 4 and 16); line 215 points to a "re-run below" that does not exist; lines 184-191 quote the receipt "verbatim", and that text is not in the receipt. Fix: replace the section with the gate at the sealed revision and the current receipt text. | docs/dev/project-management/reviews/00014-v2-finding-dispositions.md:169 | general | EVE |
| R30 | [1/5] | ⚪ | Two ledger lines describe fixes that the repair replaced, without the correction note that lines 9 and 12 got. Line 8 says the Gemini prompt holds a plain sentence, not the runnable command; line 11 says any wrapper segment with the word `push` is push-like. Fix: add correction notes for P4 and P1. | docs/dev/project-management/meta/assumptions.md:8 | 8 | EVE |
| R31 | [1/5] | ⚪ | Three new tests assert less than their names say. tests/autopilot/test_probe_host_session_scrub.py:86 asserts that a constant holds a name, which the behavior test at :45 already covers. tests/autopilot/test_gemini_live_probe.py:111 checks only that the first `--add-dir` value is absolute, so `/` would pass. tests/autopilot/test_roles.py:473 asserts `missing != ()` where the exact value is known. Fix: delete the first; assert that the granted directories equal the work directory and the plugin copy; assert `("codex:delegation",)`. | tests/autopilot/test_probe_host_session_scrub.py:86 | 5 | EVE |
| R32 | [1/5] | 🟡 | 5 touched test(s) pass against the pre-change code: test_a_symlinked_compatibility_dir_is_never_followed_for_existing_files, test_a_symlinked_host_subdirectory_is_never_followed, test_an_asset_path_that_escapes_the_plugin_root_aborts_the_build, test_an_in_package_asset_other_than_the_host_hooks_path_aborts_the_build, test_in_bounds_assets_still_get_planned_and_written | tests/autopilot/test_compatibility_path_containment.py | general | mech-check |
| R33 | [1/5] | 🟡 | 2 touched test(s) pass against the pre-change code: test_legacy_gemini_session_env_var_alone_is_the_fallback, test_request_text_travels_as_the_p_argument_not_stdin | tests/autopilot/test_gemini_adapter.py | general | mech-check |
| R34 | [1/5] | 🟡 | 4 touched test(s) pass against the pre-change code: test_command_mode_allows_each_extensionless_meta_keeper, test_command_mode_allows_naming_a_store_directory_with_no_file_segment, test_command_mode_denies_a_redirect_write_onto_a_bare_lifecycle_dir, test_command_mode_still_denies_an_actual_disallowed_file_under_the_store | tests/autopilot/test_guards_pure_duties.py | general | mech-check |
| R35 | [1/5] | 🟡 | 3 touched test(s) pass against the pre-change code: test_a_continuation_splitting_a_command_word_itself_is_still_recognized, test_two_real_separate_words_that_merely_resemble_a_split_push_are_not_one, test_each_superset_form_is_recognized_as_push_like | tests/autopilot/test_interception_push_grammar.py | general | mech-check |
| R36 | [1/5] | 🟡 | 2 touched test(s) pass against the pre-change code: test_accepts_only_the_generated_command_for_its_host_and_event, test_rejects_a_hook_command_with_no_slash_token_at_all | tests/autopilot/test_probe_host_d1_findings.py | general | mech-check |
| R37 | [1/5] | 🟡 | 2 touched test(s) pass against the pre-change code: test_a_declared_script_that_stays_inside_the_copied_tree_is_accepted, test_a_missing_declared_hook_script_fails_preparation_and_launches_nothing | tests/autopilot/test_probe_host_delegation.py | general | mech-check |
| R38 | [1/5] | 🟡 | 2 touched test(s) pass against the pre-change code: test_a_stale_copilot_session_id_also_does_not_reach_the_launched_child, test_an_unrelated_env_var_still_reaches_the_launched_child | tests/autopilot/test_probe_host_session_scrub.py | general | mech-check |
| R39 | [1/5] | 🟡 | 1 touched test(s) pass against the pre-change code: test_implementor_duties_from_contract_resolves_every_known_guard_duty_value | tests/autopilot/test_roles.py | general | mech-check |

### Auto-dismissed (ledger)

- [BLAKE] 🟠 Stateful guards (custody_push, state_integrity, review_completeness, live_job) and the controller-keyed duties (post_handoff, departure, context_reinjection) are skipped as "unbound" when no `.autopilot/controller` directory is found. A `git push` in an unbound project is allowed. I confirmed this with /tmp/blake-un. The PRD says stateful guards call the same controller seam in both modes, and that missing enforcement refuses affected operations. This fails open for any repo or worktree where the marker directory is absent. `run_hook` always passes `seam=None`, so in a bound project every push, Stop and SessionStart is refused with `missing_controller_seam`. The README documents that refusal (AP 00016). No real seam implementation ships. Only the fake seam is tested, and doctor uses an always-allow stand-in. | File: plugins/autopilot/scripts/interception.py:159 — settled: cycle-3 decision R5 (00014-v2-finding-dispositions.md); design 8 requires unbound hooks to skip controller-keyed duties and bound hooks to refuse without a seam, and AP 00016 owns the seam
- [BLAKE] 🟡 `_request_job` picks the requester host as the first adapter, in claude, codex, gemini order, whose session variable name is present in the environment. A Codex or Gemini session that inherited `CLAUDE_CODE_SESSION_ID` would be recorded as a claude requester. It also ignores the legacy `GEMINI_SESSION_ID` fallback that the gemini adapter accepts, and refuses with `missing_native_session` instead. | File: plugins/autopilot/scripts/autopilot.py:240 — single-voice

## Alice

[ALICE] 🟡 `EffortForwardingCorrectedTargetTest.test_effort_mismatch_is_a_corrected_target` calls no shipped code. It compares two values read from the same JSON fixture (`input_has_effort` against `target_has_effort`, both from `hook_characterization.json`), so it can fail only if someone edits the fixture. Its name and docstring say "corrected target" for the Sonnet effort case, while the disposition row v1c2-R14 admits it "is not evidence of a fix". That contradiction is why the earlier R10 ("effort_forwarding enforced by no executable check") is only partly closed. The PRD says forwarding is OV 00059, so no code-bound test is required. Rename it to say it checks fixture consistency, or add an assertion on shipped code, such as `claude.build_job_argv` never carrying `--effort` while the job metadata requires `effort`. | File: tests/autopilot/test_host_argv.py:744 | Task: 10
[ALICE] 🟡 In `_check_declared_scripts`, the `if not paths: raise ResourceEscape(...)` branch can no longer run. Every command now has to equal the generated command (`python3 "<root>/scripts/autopilot.py" ...`) before that line, and that command always has a `/` token once `PLUGIN_ROOT_EXPR` is replaced. Delete the dead branch, or fold the "first path token" checks into the equality check. `_generated_hook_command` also re-executes `build-compatibility.py` with `exec_module` for every hook entry; load it once per call or cache it. | File: tools/autopilot/probe-host.py:172 | Task: 5
[ALICE] 🟡 The check in `_planned_files` at build-compatibility.py:199 (`_require_contained(asset_path, plugin_root)`) is redundant. The asset is now pinned to `compatibility/{host_id}/hooks.json`, and `_validate_all_contained` checks every planned path again in `main`. Drop the inner call. In roles.py:63, `{d.value for d in GuardDuty}` is rebuilt for each duty inside the comprehension. Hoist it to a local set. | File: tools/autopilot/build-compatibility.py:199 | Task: 9
[ALICE] ⚪ The pre-cycle-3 correction note in `assumptions.md` fixes Finding 3 and Finding 5, but Finding 2 still says the Gemini fix "adds a plain instruction sentence rather than reproducing the exact runnable command". The code now puts the full runnable `--bind-job` command in the `-p` prompt (jobs.py `_job_prompt`, gemini.py:82). Add the same kind of correction note to Finding 2. | File: docs/dev/project-management/meta/assumptions.md:8 | Task: 8
[ALICE] ⚪ `roles.host_duty_coverage` reads and indexes the packaged bundle (`["duty_coverage"]`) with no handling. A missing or malformed bundle surfaces as a raw `FileNotFoundError` or `KeyError` from `--resolve-roles`. Raise a named error, or add a test that every host in `PROVIDER_HOSTS` has a bundle with `duty_coverage`. The implementor blockers for a no-interception host now list the same gap twice, as `gemini:interception` and as each `gemini:<duty>`. | File: plugins/autopilot/scripts/roles.py:42 | Task: 8
[ALICE] ⚪ `without_git_env` now removes every `GIT_*` variable from the probe's `git()` and from the host launch. Sibling `tools/autopilot/helper_map_successor.py` still strips only `GIT_DIR` and `GIT_WORK_TREE`. The reconciliation note lists this as left open. It is a duplicate scrub with two different rules, so record it as a follow-up item. | File: tools/autopilot/probe-host.py:42 | Task: 5

Verification:
- Prior R1 to R9 and R12 to R17 are resolved in code. The R10 gap is the first finding above.
- The full gate `uv run ... python -m pytest tests/autopilot -q` gave 2267 passed, 1 xfailed, in 517.90 s. The xfail is the AP 00020 strict expected failure.
- `python3 tools/autopilot/build-compatibility.py --check` exits clean.
- I replayed the new tests against base 29ce517 in a scratch copy, which I then deleted. 18 tests fail there, so they bind the new behavior. The command-mode directory and redirect tests fail at base, which contradicts the context's replay row for them. The remaining base-passing tests are preservation controls or data checks. The only real tautology is the first finding.
- R11 evidence: the test names cited in the dispositions doc all exist.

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
R12: pass
R13: pass

## Blake

[BLAKE] 🟠 No real-host probe has ever observed a capability. Every record under docs/dev/tmp/autopilot/probes/ shows `not_observed`. The newest claude and codex records say `preparation_failed`. The only codex run that launched hosts (codex-20261128T232428Z) shows `no_trace_lines` and `control_did_not_execute`. Both gemini records say `shell_execution_denied`. The Phase 2 acceptance wants verification of real invocation, resources, identity and interception for the selected roles. The code and tests exist, but no successful real run backs the claim. The PRD allows unavailability to be recorded honestly, so this is a gap in evidence, not a lie. The probe records sit in a gitignored tree and none is committed. `prepare()` works at HEAD when I call it directly, so the `preparation_failed` records came from an earlier state or a different environment. | File: tools/autopilot/probe-host.py:430 | Task: general
[BLAKE] 🟠 Role "resolved" and profile "resolvable" status come only from per-adapter `IMPLEMENTED_CAPABILITIES` constants. The PRD says host support, isolation and real probing cannot be closed by a capability constant. `--diagnose` on this repo reports the codex-gemini profile as `status: resolvable` with every role `resolved`, while all `observed` capability lists are empty. The static probe also reports codex and gemini `isolation: supported` from the constant plus an auth check. Certification is correctly kept false (`certifiable: false`), but a reader can take "resolved/supported" as support. The codex adapter has no isolation code of its own. Isolation rests on host-neutral job binding in jobs.py. | File: plugins/autopilot/scripts/roles.py:120 | Task: general
[BLAKE] 🟠 Stateful guards (custody_push, state_integrity, review_completeness, live_job) and the controller-keyed duties (post_handoff, departure, context_reinjection) are skipped as "unbound" when no `.autopilot/controller` directory is found. A `git push` in an unbound project is allowed. I confirmed this with /tmp/blake-un. The PRD says stateful guards call the same controller seam in both modes, and that missing enforcement refuses affected operations. This fails open for any repo or worktree where the marker directory is absent. `run_hook` always passes `seam=None`, so in a bound project every push, Stop and SessionStart is refused with `missing_controller_seam`. The README documents that refusal (AP 00016). No real seam implementation ships. Only the fake seam is tested, and doctor uses an always-allow stand-in. | File: plugins/autopilot/scripts/interception.py:159 | Task: general
[BLAKE] 🟡 `_request_job` picks the requester host as the first adapter, in claude, codex, gemini order, whose session variable name is present in the environment. A Codex or Gemini session that inherited `CLAUDE_CODE_SESSION_ID` would be recorded as a claude requester. It also ignores the legacy `GEMINI_SESSION_ID` fallback that the gemini adapter accepts, and refuses with `missing_native_session` instead. | File: plugins/autopilot/scripts/autopilot.py:240 | Task: general
[BLAKE] 🟡 `run_hook` catches only TypeError, AttributeError, KeyError and IndexError, and `_hook` also catches ValueError. Any other exception, such as a PermissionError from `Path.exists` in `find_binding`, produces a traceback and exit 1. Claude Code treats exit 1 as non-blocking, so this fails open. A NUL byte in `cwd` correctly gives exit 2. | File: plugins/autopilot/scripts/interception.py:267 | Task: general
[BLAKE] 🟡 `derive_ancestry` opens `project_root / env[JOB_ENV]` with no containment check. An absolute path or a `..` path is read, and symlinks are followed. The read is size-bounded and the content is revalidated against its request_id, so the impact is low. | File: plugins/autopilot/scripts/jobs.py:317 | Task: general
[BLAKE] 🟡 The Codex hook asset depends on `${AUTOPILOT_PLUGIN_ROOT}` being set by the launching environment. It is not set by Codex itself, and the README says so. If it is unset, the command points at `/scripts/autopilot.py` and fails. The asset is `activated: false`, so there is no live exposure today. Codex `CODEX_SESSION_ID` identity is documented in host-markers.md, but no live codex run has traced it. | File: plugins/autopilot/compatibility/codex/hooks.json:9 | Task: general
[BLAKE] ⚪ The probe launches hosts with `--dangerously-bypass-hook-trust` (codex) and `--allow-all-tools` (copilot). The tool is outside the package and its cwd is confined to docs/dev/tmp/autopilot, but the host itself is not sandboxed. | File: tools/autopilot/probe-host.py:456 | Task: general
[BLAKE] ⚪ The README, CHANGELOG and source map are honest. They claim no host support or certification, record the Gemini block and the Codex not-applicable duties, and say stateful duties refuse until AP 00016. No supervisor or queue code ships in the package. The only subprocess users are the pre-existing helpers (verification, dirty_tree, catchup, review_stage, cap_check). Adapters and jobs never spawn provider CLIs. Job intents and standalone launch instructions are emitted, not executed. | File: plugins/autopilot/README.md:382 | Task: general

Checked and fine:
- Effort and tier are required job metadata.
- Recursion depth and ancestry are bounded.
- Role ids may not be provider names.
- Input sha256 digests are re-verified at bind time.
- The lineage record is written exclusively with O_NOFOLLOW.
- Compatibility assets are generated, contained under the plugin root, and checked by `--check`.
- Malformed controller verdicts refuse.
- Absolute and relative paths give the same document-location decision.
- Whole-phase-skill dispatch is denied.
- The claude-free profile blocks the claude host through `claude_excluded`.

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

[BOB] 🟠 The probe interpolates the hook event key from JSON into the expected shell command before validating it. A command that matches this template can still contain shell syntax supplied through the event key. | File: tools/autopilot/probe-host.py:159 | Task: 9
[BOB] 🟠 The compatibility builder checks containment before mutation but reopens output directories by path for unlink, temporary-file creation and replacement. A directory replaced after validation can redirect those operations outside the package. | File: tools/autopilot/build-compatibility.py:216 | Task: 9
[BOB] 🟠 The Bash guard treats an extensionless operand as a directory unless it follows a redirect. A file-creation command can therefore create a regular file at a missing `prds/<stage>` path that file-edit mode would refuse. | File: plugins/autopilot/scripts/guards.py:236 | Task: 8
[BOB] 🟡 The custody classifier splits shell segments before parsing quotes. A separator inside a quoted commit message can make ordinary message text look like a second command and block the commit in a bound session. | File: plugins/autopilot/scripts/guards.py:414 | Task: 8
[BOB] 🟡 A missing or malformed compatibility bundle aborts role resolution before it can report which implementor duties are unavailable. This affects both `--resolve-roles` and `--diagnose`. | File: plugins/autopilot/scripts/roles.py:159 | Task: 8
[BOB] 🟡 Gemini receives the same prompt in `-p` and stdin, and the launch steps still tell the operator to pipe it. The new regression test requires this duplication even though `-p` now carries the complete prompt. | File: plugins/autopilot/scripts/jobs.py:485 | Task: 8
[BOB] 🟡 The receipt changes `package_revision` while its retained `real_host.reason` still describes the earlier attempts as occurring at the tested package revision. This makes the probe evidence appear newer than it is. | File: docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json:8 | Task: general
[BOB] 🟡 The new effort test compares the recorded input and output inside the same fixture. The replay passed against base, and the disposition itself acknowledges that this test provides no evidence about shipped code. | File: tests/autopilot/test_host_argv.py:755 | Task: 10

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
R12: pass
R13: pass

FIX:

- Unvalidated hook event key — tools/autopilot/probe-host.py:159 — Require membership in the adapter's registered event names before formatting the expected command. Add a rejection test for an unknown event and its matching command.
- Output directory can change after validation — tools/autopilot/build-compatibility.py:216 — Pin each output parent and use descriptor-relative operations for removal, temporary-file creation and replacement. Test a parent change between validation and writing.
- Extensionless file writes treated as directory operands — plugins/autopilot/scripts/guards.py:236 — Separate explicit file-write targets from directory operands. Test file creation at a missing lifecycle path and a move into an existing lifecycle directory.
- Quoted text split into commands — plugins/autopilot/scripts/guards.py:414 — Split on separators only outside quotes. Pair a quoted commit-message case with a real multi-command case through the custody hook.
- Bundle failures abort role resolution — plugins/autopilot/scripts/roles.py:159 — Validate bundle contents and report unreadable or invalid coverage as a host-specific blocker. Test the public resolver with a missing bundle and a malformed bundle.
- Duplicate Gemini prompt transport — plugins/autopilot/scripts/jobs.py:485 — Keep the shared prompt in Gemini's `-p` argument, emit empty stdin for Gemini and make the launch steps match.
- Probe evidence revision attribution — docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json:8 — Record the revision for the retained probe attempts separately from the delivery seal. Keep the recorded unavailable results.
- Fixture-only effort test — tests/autopilot/test_host_argv.py:755 — Keep the source characterization as data and use the shipped job-request test to verify that intended effort survives in metadata. CLI forwarding remains with OV 00059.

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

[CARL] ✅ No issues found

Carl ran `scripts/validate.py`, the validator unittest suite, the full
`tests/autopilot` pytest gate, the touched test files, `build-compatibility.py
--check`, AST line-count and function-length sweeps of every touched source and
test file, and narrow runs of the guard, doctor, facade and finding-group
suites. He reported every consensus rule `pass` and raised no finding.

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
R12: pass
R13: pass

## Eve

[EVE] 🟠 `is_git_push` is still not a superset of the source grammar (prior R16 partly open). Against source `is_push_like` (claude-autopilot e960ef1, hooks/guard_push_on_critical.py:183, 246, 248) the port differs in three ways: it matches the whole word `push` where the source tests a substring of the quote-stripped segment; it does not drop redirections before it unwraps; and it tests `"$(" in token` after `_BRACKET_CHARS` replaced every `(` with a space, so that clause cannot fire. The source reports push-like and HEAD returns False for `bash scripts/git_push.sh`, `make release_push`, `make git_push`, `sh -c "./deploy_push"`, `make pu"sh"`, `>log make push`, `2>/dev/null make push`, `</dev/null bash push.sh` and `deploy "$(date +%s)" push`. `git 2>&1 push`, a literal push, is also False (same at base) because `_SEGMENT_SPLIT` cuts at the `&`. | File: plugins/autopilot/scripts/guards.py:400 | Task: 8
[EVE] 🟠 The reseal stamps old evidence with the new revision. Commit 8bd5c3f changed only `package_revision` to 46d27cf. The recorded gates say 262, 45 and 116 passed; the same file lists at the sealed bytes give 274, 49 and 112 (the first gate still gives 213). The lists omit test_compatibility_path_containment.py, test_probe_host_d1_findings.py and test_probe_host_session_scrub.py. `real_host.reason` says "At the tested package revision", but the three probes are stamped 01:05:02Z and 46d27cf was committed at 03:07:25Z. | File: docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json:8 | Task: general
[EVE] 🟡 Four of the five clauses of the new `_may_run_hidden_push` are unpinned. Each of these mutants keeps all 151 tests in test_guards_pure_duties, test_interception_push_grammar, test_interception and test_guards green: drop the `$(`/backtick clause; drop the `"$" in tokens[k]` clause; drop the assignment skip after a wrapper; compare exact names instead of basenames. Only the wrapper-flag rule is pinned. | File: plugins/autopilot/scripts/guards.py:395 | Task: 8
[EVE] 🟡 The reject branches of the new `_store_dir_allowed` are unpinned. With its body replaced by `return True` the same 151 tests pass, so nothing would catch `mkdir docs/dev/project-management/prds/draft`, `touch docs/dev/project-management/scratch/notes` or `cp a docs/dev/project-management/meta/notes` becoming allowed. | File: plugins/autopilot/scripts/guards.py:140 | Task: 8
[EVE] 🟡 Prior R2 is only partly fixed: a glob operand is still refused. `ls docs/dev/project-management/prds/*`, `ls docs/dev/project-management/prds/*/00014*`, `rg foo docs/dev/project-management/prds/*/` and `ls docs/dev/project-management/meta/*.md` all return "path not allowed in the project-management store". | File: plugins/autopilot/scripts/guards.py:252 | Task: 8
[EVE] ⚪ `_check_declared_scripts` kept code that the new equality check made dead, and it re-runs the builder per hook. | File: tools/autopilot/probe-host.py:149 | Task: 5
[EVE] ⚪ `_require_contained(asset_path, plugin_root)` inside `_planned_files` is redundant. | File: tools/autopilot/build-compatibility.py:199 | Task: 9
[EVE] ⚪ The new mkstemp write path has an unpinned mode and no cleanup. | File: tools/autopilot/build-compatibility.py:258 | Task: 9
[EVE] ⚪ The Gemini standalone instruction carries the prompt twice. | File: plugins/autopilot/scripts/jobs.py:491 | Task: 8
[EVE] ⚪ The `request` parameter of `build_job_argv` is now dead in all three adapters. | File: plugins/autopilot/scripts/gemini.py:82 | Task: 8
[EVE] ⚪ `test_effort_mismatch_is_a_corrected_target` compares the fixture with itself. | File: tests/autopilot/test_host_argv.py:741 | Task: 10
[EVE] ⚪ The two symlink tests still do not pin the `is_symlink()` guards in `_existing_files`. | File: tools/autopilot/build-compatibility.py:205 | Task: 9
[EVE] ⚪ For Gemini, `assertNotIn(out_of_band, argv)` compares whole argv elements, so it never looks inside the `-p` prompt. | File: tests/autopilot/test_sessions.py:514 | Task: 8
[EVE] ⚪ The redirect rule is lost when the operator or the target splits. | File: plugins/autopilot/scripts/guards.py:270 | Task: 8
[EVE] ⚪ The changelog bullet lists three fixes that never existed outside commits 6c45dc6..ed59915 and omits the real net changes. | File: plugins/autopilot/CHANGELOG.md:11 | Task: general
[EVE] ⚪ The README still says `--resolve-roles` resolves "against each adapter's implemented capabilities". | File: plugins/autopilot/README.md:373 | Task: general
[EVE] ⚪ The dispositions record still holds a stale Phase 2 section. | File: docs/dev/project-management/reviews/00014-v2-finding-dispositions.md:169 | Task: general
[EVE] ⚪ Two ledger lines describe fixes that the repair replaced, without the correction note that lines 9 and 12 got. | File: docs/dev/project-management/meta/assumptions.md:8 | Task: 8
[EVE] ⚪ Three new tests assert less than their names say. | File: tests/autopilot/test_probe_host_session_scrub.py:86 | Task: 5

Eve's checks: full PRD gate at HEAD (2267 passed, 1 xfailed, exit 0, 522 s);
the 13 changed test files alone (342 passed); `build-compatibility.py --check`
exit 0; `scripts/validate.py` 4 packages, 16 skills; validator suite 59 OK;
base-versus-HEAD module loads from `git show 29ce517:<path>`; mutants applied in
memory or to deleted temp copies; the source grammar read from claude-autopilot
e960ef1.

Eve's prior-cycle verdict: resolved R1, R3, R4, R5, R6, R8, R9, R11 (every cited
test name exists), R12, R13, R14, R15, R17; partly resolved R2 and R16; R7 has
flags but no live confirmation; R10 closed by disposition.

FIX: 19 items (the 19 issue lines above). VERIFY: (none). KNOWN: 10 items — the
`replay_tests_against_base.py` pytest-9 `SUBFAILED` parser defect (out of scope,
belongs to the installed plugin), eight MECH-row corrections, and the command
mode read-versus-write token heuristic (out of scope, needs per-command write
semantics the source hook never had).

D1: pass
D2: pass
D3: pass
D4: pass
D5: pass

Verdict: 39 findings
Tests: 2267 passed, 0 failed, 1 xfailed (suite run this cycle)
