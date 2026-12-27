---
design: skip
default_model: opus
model_tier_rationale: timing - the runner task closes a signal window, where the order of events decides correctness; the fix and its test recipe are given and were measured.
---
# Runner signal window and two text conflicts

Source: `docs/dev/project-management/intake/processed/00149-runner-signal-window-and-two-text-conflicts/discovery.md`
Scope: repo

## Overview

### Problem Statement
Review 5 of PRD 00015 left three rows as follow-ups (R1, R3, R5). PR #41 did not fix them.

- R1: a signal can end the codex runner and leave its backend alive. `capture_run` in `plugins/autopilot/skills/use-codex/scripts/codex-run.sh` starts the backend in its own session, then starts the watchdog, and only then calls `arm_abort`. A TERM, INT or HUP between the start and `arm_abort` ends the runner with the default action. Nothing stops the backend, which can keep editing files.
- R3: `plugins/autopilot/skills/use-codex/references/dispatch-contract.md` says that an expired authentication marks the step FAILED. The lane texts and the code send such a result to the native agent (`route_unavailable`). An agent gets a different answer from each text.
- R5: step 3 of `plugins/autopilot/skills/review-work-completion/SKILL.md` says that the `--verify` call is the only run of the suite. Step 6 runs it once more when the staged line holds no counts, and says that the call writes `last-verification.json`. On a local run the facade writes the `--artifact` file.

### Target Users
A caller that stops a runner with a signal (Ctrl-C, or the timeout of a tool on the process group), and an agent that reads the dispatch contract or the review skill in a plain host.

### Success Metrics
- `test_a_signal_before_the_traps_are_armed_stops_the_run` passes for TERM, INT and HUP.
- `test_the_auth_expired_row_names_the_rule_of_a_lane_with_a_native_route` and `test_step_3_and_step_6_agree_on_the_suite_run_of_a_local_review` pass.
- `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json --check` and `python3 tools/autopilot/export-controller-contract.py --check` exit 0 on the committed bytes.

Decisions on the open questions of the discovery document:
- One PRD with three fixes and one re-seal. Each re-seal costs a full run of three receipt commands and two commits.
- R1: early traps store the exit code, and the runner acts on it after `arm_abort`. The form below was run against a copy of the runner on 2026-12-23.
- R3: the code is the reference. `classify_runner_result` (`plugins/autopilot/scripts/integrations.py:41-50`) decides. The row of the dispatch contract stays the rule for a caller with no native route.
- R5: on a local run the facade writes the `--artifact` file. The helper cannot write `last-verification.json`. Step 6 keeps its source sentence, and the local note says what the facade writes.

## Functional Decomposition

### Capability: Runner stops its backend on every signal
No moment exists at which a signal ends the runner and leaves the backend.

#### Feature: Keep a signal that comes before the traps are armed
- **Description**: `capture_run` keeps a TERM, INT or HUP that comes after the start of the backend and before `arm_abort`, and acts on it as soon as both pids exist.
- **Inputs**: The signal, and the pids of the backend and the watchdog.
- **Outputs**: The backend gets TERM, then KILL after the grace of 10 s. The runner exits with 143, 130 or 129.
- **Behavior**: Three edits in `capture_run`. This is a new delta of the runner port (the design of PRD 00015 lists the deltas).
  1. Add `pending=""` to the `local` line of `capture_run`.
  2. Directly before the line that starts the backend (`"${launch[@]}" "$@" <&0 > "$CAP_DIR/fo" 2> "$CAP_DIR/fe" &`), add the first block below.
  3. Directly after the line `arm_abort "$child" "$watchdog" child`, add the second block below.

```bash
    # A signal that comes before arm_abort is kept, and acted on once both pids exist.
    trap 'pending=143' TERM
    trap 'pending=130' INT
    trap 'pending=129' HUP
```

```bash
    [ -z "$pending" ] || abort_run "$child" "$watchdog" "$pending" child
```

### Capability: One rule in the packaged texts
Two pairs of texts state the same rule.

#### Feature: Scope the row for an expired authentication
- **Description**: The row "Auth expired" of the dispatch contract says for which caller it is, and names the rule of a lane with a native route.
- **Inputs**: `plugins/autopilot/skills/use-codex/references/dispatch-contract.md`, row "Auth expired".
- **Outputs**: The same table row with two more sentences. No line is added.
- **Behavior**: In that row, replace `so it stops here rather than burning retries. |` by ``so it stops here rather than burning retries. This row is for a caller with no native route. A lane with a native route at the same model (per-task review, fast-track) classifies the result with `integrations.classify_runner_result` instead: on `route_unavailable` it runs the native agent and spends no retry. |``

#### Feature: One statement about the suite run of a local review
- **Description**: Step 3 and step 6 of the review skill agree on how often the suite runs, and on what the facade writes.
- **Inputs**: `plugins/autopilot/skills/review-work-completion/SKILL.md`, the `--gate-command` item of step 3 and the paragraph "Compose the Tests line" of step 6.
- **Outputs**: Changed text inside the two existing lines. No line is added, and no source flag line of step 3 is reworded.
- **Behavior**:
  1. Step 3: replace ``; `--verify` is the only run.`` by ``; `--verify` is the only run of this step, and step 6 repeats it once only when this line holds no counts.``
  2. Step 6: replace ``item, which takes no `--cycle`)`` by ``item, which takes no `--cycle` and writes its `--artifact` file, not `last-verification.json`)``.

### Capability: Delivery evidence
The delivery receipts and the source map name the new package bytes.

#### Feature: Re-seal the delivery pins
- **Description**: Bind the three chained receipts and the source map to the commit that holds the final package bytes.
- **Inputs**: The commit of Phases 0 and 1, the three receipts, `tools/autopilot/update_helper_map.py`.
- **Outputs**: Changed JSON files and, when its value changes, the pin `OTHER_ASSETS_SHA`.
- **Behavior**: Two commits, as `7e42344c` and `34eabf08` did. A receipt must name a commit at which its own commands pass, and the commit of Phase 1 is not one: its seal is stale.
  1. Seal 1 names the commit of Phase 1 (call it C). In the 00018, 00014 and 00015 receipts set the top-level `package_revision` to the full id of C. Set `supersedes.artifact_sha256` of the 00014 receipt to the SHA-256 of the 00018 receipt file. Then set `supersedes.artifact_sha256` of the 00015 receipt to the SHA-256 of the 00014 receipt file. Run `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json`. Run each `tasks[].command` of the 00015 receipt and write `passed`, `failed`, `skipped`, `exit_code` and `duration_seconds` of each row. Run the map command again. If `test_unrelated_arrays_and_original_owners_stay_byte_semantic` then fails on `OTHER_ASSETS_SHA` only, set the pin to the digest that the test computes. Commit.
  2. Seal 2 names seal 1. Repeat the `package_revision` and `supersedes` edits with the id of seal 1, run the map command, re-pin `OTHER_ASSETS_SHA` if it changed, and commit.
  3. Do not change the `tasks` rows of the 00018 and 00014 receipts: they are kept observations. Do not edit `docs/dev/project-management/autopilot/reports/00013-helper-delivery-receipts.json`.

## Structural Decomposition

### Repository Structure

```text
plugins/autopilot/skills/use-codex/scripts/codex-run.sh                  # early traps in capture_run
plugins/autopilot/skills/use-codex/references/dispatch-contract.md       # row "Auth expired"
plugins/autopilot/skills/review-work-completion/SKILL.md                 # step 3 and step 6 wording
plugins/autopilot/CHANGELOG.md                                           # three Fixed entries
tests/autopilot/test_codex_run_watchdog_drain.py                         # signal window test
tests/autopilot/test_procedures_review_c4.py                             # two prose tests
docs/dev/project-management/autopilot/reports/00018-v2-controller-delivery-receipts.json   # re-sealed pin
docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json         # re-sealed pin
docs/dev/project-management/autopilot/reports/00015-procedure-delivery-receipts.json       # re-sealed pin, new counts
tools/autopilot/source-map.json                                          # regenerated helper map
tests/autopilot/test_helper_provenance_real.py                           # OTHER_ASSETS_SHA, only if it changes
```

### Module: Codex runner
- **Maps to capability**: Runner stops its backend on every signal
- **Location**: `plugins/autopilot/skills/use-codex/scripts/codex-run.sh`
- **Responsibility**: Stop the backend on a signal at any time after its start.
- **Exports**: `capture_run` - unchanged call form.

### Module: Runner and prose tests
- **Maps to capability**: Runner stops its backend on every signal, One rule in the packaged texts
- **Location**: `tests/autopilot/test_codex_run_watchdog_drain.py`, `tests/autopilot/test_procedures_review_c4.py`
- **Responsibility**: Hit the window with a signal, and pin the two text rules.
- **Exports**: the three tests below.
- **New symbols**: `test_a_signal_before_the_traps_are_armed_stops_the_run`, `test_the_auth_expired_row_names_the_rule_of_a_lane_with_a_native_route`, `test_step_3_and_step_6_agree_on_the_suite_run_of_a_local_review`

### Module: Packaged texts
- **Maps to capability**: One rule in the packaged texts
- **Location**: `plugins/autopilot/skills/use-codex/references/dispatch-contract.md`, `plugins/autopilot/skills/review-work-completion/SKILL.md`, `plugins/autopilot/CHANGELOG.md`
- **Responsibility**: State one rule for an expired authentication and one for the suite run.
- **Exports**: Text only.

### Module: Delivery pins
- **Maps to capability**: Delivery evidence
- **Location**: `docs/dev/project-management/autopilot/reports/00018-v2-controller-delivery-receipts.json`, `docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json`, `docs/dev/project-management/autopilot/reports/00015-procedure-delivery-receipts.json`, `tools/autopilot/source-map.json`, `tests/autopilot/test_helper_provenance_real.py`
- **Responsibility**: Name the new package bytes. The 00015 receipt lists the runner, the dispatch contract, the review skill and the changelog.
- **Exports**: Updated JSON files and one pin.

## Dependency Graph

### Foundation Layer (Phase 0)
No dependencies - built first.

- **Runner and prose tests**: the three new tests. They fail until Phase 1.

### Core Layer (Phase 1)
- **Codex runner**: Depends on [Runner and prose tests].
- **Packaged texts**: Depends on [Runner and prose tests].

### Integration Layer (Phase 2)
- **Delivery pins**: Depends on [Codex runner, Packaged texts]. The re-seal closes the PRD.

## Implementation Phases

In the commands below, the word PYTEST means `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest`.

### Phase 0: Tests first
**Goal**: Tests that fail on the current runner and on the current texts.

**Tasks**:
- [ ] Add `test_a_signal_before_the_traps_are_armed_stops_the_run` to `tests/autopilot/test_codex_run_watchdog_drain.py` (no deps). Parametrize it as `test_a_signaled_runner_sends_term_to_the_run_and_exits_with_the_signal_code` (TERM 143, INT 130, HUP 129) and use the copilot route in the same way, with the body `echo $$ > {recorded_pid}\nsleep 60 &\nwait $!\n`. Give `start` of the `start_runner` fixture a keyword `trace=False`. With `trace=True` the command is `["bash", "-x", str(CODEX_RUN), "-f", str(prompt)]`. Start the runner with `trace=True` and with the bash variable PS4 in its environment set to the Python string `f'$( [ -z "${{child:-}}" ] || [ -e {marker} ] || sleep 3 )+ '`, where `marker` is `tmp_path / "signal-sent"`. Use this exact form: it is the one that was measured. After `capture_run` sets `child`, each traced command then waits 3 s, so the runner stays between the start of the backend and `arm_abort`. Steps: read the pid with `pid_from(recorded_pid)`, create the marker file, send the signal with `os.killpg(runner.pid, signum)`, then assert `runner.wait(timeout=15) == code` and `gone_within(copilot, MARGIN)`. - Acceptance: `PYTEST tests/autopilot/test_codex_run_watchdog_drain.py -k before_the_traps_are_armed -q -p no:cacheprovider` reports `3 failed`. Measured on master at `0438db59`: the runner returns -15, -2 and -1, and the backend stays alive.
- [ ] Add two prose tests to `tests/autopilot/test_procedures_review_c4.py` (no deps). `test_the_auth_expired_row_names_the_rule_of_a_lane_with_a_native_route`: `flat` joins a file into one line, so take the text of `flat("use-codex/references/dispatch-contract.md")` from `**Auth expired**` to `**CLI died mid-run**`, and assert that it holds `no native route`, `integrations.classify_runner_result` and `route_unavailable`. Assert also that `flat("work/references/per-task-review.md")` holds `integrations.classify_runner_result` and `route_unavailable`. `test_step_3_and_step_6_agree_on_the_suite_run_of_a_local_review`: assert that `SKILL` holds ``is the only run of this step, and step 6 repeats it once only when this line holds no counts`` and ``writes its `--artifact` file, not `last-verification.json`)``, and does not hold ``; `--verify` is the only run.`` - Acceptance: `PYTEST tests/autopilot/test_procedures_review_c4.py -k "auth_expired_row or step_3_and_step_6" -q -p no:cacheprovider` reports `2 failed`.

**Exit Criteria**: The five new test cases are committed and fail for the reasons above.

### Phase 1: Fixes
**Goal**: The runner keeps an early signal, and the texts state one rule.

**Tasks**:
- [ ] Apply the three edits of "Keep a signal that comes before the traps are armed" to `plugins/autopilot/skills/use-codex/scripts/codex-run.sh` (depends on: Phase 0). Add below `### Fixed` of `## [Unreleased]` in `plugins/autopilot/CHANGELOG.md`: ``- **autopilot**: A signal that reaches `codex-run.sh` directly after it starts the codex or copilot run now stops that run too. Before, a signal in that short window ended the runner and left the run alive.`` - Acceptance: `bash -n plugins/autopilot/skills/use-codex/scripts/codex-run.sh` exits 0, and `PYTEST tests/autopilot/test_codex_run_watchdog_drain.py -q -p no:cacheprovider` passes.
- [ ] Apply the replacement of "Scope the row for an expired authentication" and the two replacements of "One statement about the suite run of a local review" (depends on: Phase 0). Premise for each: `rg -c -F` with the old text prints `1` for its file. If a count is not 1, do not change that file, and report it. Add below `### Fixed` of `## [Unreleased]` in `plugins/autopilot/CHANGELOG.md`: ``- **autopilot**: The dispatch contract says that its "Auth expired" row is for a caller with no native route, and names the rule of a lane that has one.`` and ``- **autopilot**: `review-work-completion` says in step 3 and step 6 the same thing about the suite run of a local review, and that the facade writes its `--artifact` file.`` - Acceptance: `PYTEST tests/autopilot/test_procedures_review_c4.py tests/autopilot/test_procedures_review.py tests/autopilot/test_procedures_small_skills.py -q -p no:cacheprovider` passes.

**Exit Criteria**: The five new test cases pass, and `python3 scripts/validate.py` exits 0.

### Phase 2: Integration
**Goal**: Keep provenance green on the committed bytes.

**Tasks**:
- [ ] Re-seal the delivery pins in two commits, exactly as "Re-seal the delivery pins" gives the steps (depends on: Phase 1) - Acceptance: `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json --check` exits 0; `python3 tools/autopilot/export-controller-contract.py --check` exits 0; `PYTEST tests/autopilot/test_helper_provenance_real.py tests/autopilot/test_helper_provenance.py tests/autopilot/test_package.py -q -p no:cacheprovider` passes after the last commit; and `git diff --quiet <package_revision of the 00015 receipt> HEAD -- plugins/` exits 0.

**Exit Criteria**: `PYTEST tests/autopilot -q` and `python3 scripts/validate.py` pass. The pull request of this PRD merges with a merge commit (`AGENTS.md`, section Verification), because the receipts name a commit of the branch.

## Test Strategy

### Critical Scenarios
- **Happy path**: TERM to the group of the runner while it is between the start of the backend and `arm_abort` → Expected: the backend is gone within 2 s, and the runner exits with 143.
- **Edge case**: INT and HUP in the same window → Expected: exit 130 and 129, and the backend is gone.
- **Edge case**: a signal after `arm_abort` → Expected: as today. `test_a_signal_to_the_runner_process_group_stops_the_codex_session` and `test_a_signaled_runner_sends_term_to_the_run_and_exits_with_the_signal_code` pass without edits.
- **Error case**: the text of the dispatch contract loses the scope sentence → Expected: the prose test fails.

Measured on 2026-12-23 with a copy of the runner that holds the three edits: exit 143, 130 and 129, and the backend was gone in each case. The same test body against the runner of master: -15, -2 and -1, and the backend stayed alive.

## Risks

- **The test depends on xtrace and PS4**: bash expands PS4 before each traced command, in the shell that runs the command, so the local `child` is visible. The recipe was run on macOS with the bash of the test environment. If it does not hold the window on the CI host, the test fails loud in Phase 0 (it reports fewer than 3 failures), and the task stops there.
- **The codex route is not pinned**: with this trace prompt the runner of the codex route exits 1 before it starts codex (measured twice on 2026-12-23; with the default trace prompt it starts codex, and the cause is not known). The test pins the copilot route only. The fix is in `capture_run`, which the three call sites of the runner share. Do not add a codex case to the test.
- **A signal before the early traps**: it still ends the runner with the default action. No backend exists then.
- **A text change breaks a guard that compares with the source text**: each replacement stays inside its line, and Phase 1 runs the guard files. With the three replacements applied to master at `7a6914bf`, the three files of that acceptance passed (2026-12-23).
- **Another PRD re-seals the same pins first**: the re-seal is the last task and starts from the receipts as they are then. Backlog PRDs 00118, 00119, 00144, 00146 and 00148 also re-seal delivery pins.
