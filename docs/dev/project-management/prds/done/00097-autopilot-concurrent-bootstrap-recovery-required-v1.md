---
default_model: opus
model_tier_rationale: concurrency - interleaving of four bootstrap processes decides correctness, and the root cause is not yet located.
lane: full
---
# Autopilot concurrent bootstrap returns recovery_required under load

Source: flaky test seen on 2026-11-28 during the bare-repo `--verify` fix (`bugfix/verify-bare-worktree`, merged as `266efa2`). Reproduced the same day; requirements settled in that session, no discovery doc.

## Overview

### Problem Statement
`tests/autopilot/test_controller_bootstrap.py::ControllerBootstrapTest::test_concurrent_bootstrap_has_one_workflow_and_replays_same_request` starts four controller CLI processes with the same bootstrap request. It expects four identical success responses. Under CPU load one process sometimes exits 1 with `{"error_code":"recovery_required","ok":false,"result":null,"retryable":false,"revision":0}` and an empty stderr. The test then fails with `AssertionError: 1 != 0` at `ControllerCLITest.response` in `tests/autopilot/controller_cli_support.py`.

This is a controller race, not only a test problem. A second caller of an already-accepted bootstrap request must replay the first response; `recovery_required` tells an operator to repair a workflow that is healthy.

Reproduction record, 2026-11-28, macOS arm64, 18 CPUs, Python 3.15.2, pytest 9.2.0:
- The test file alone: 21 passed in 8 s.
- 48 pytest runs of the file at once (3 rounds of 16): 47 passed, 1 failed with the signature above.
- A script that repeats only the four-process bootstrap, 8 scripts at once, 25 loops each (200 loops, 800 CLI calls): 4 loops returned `recovery_required` for one call.
- Which `recovery_required` raise site fires is not yet known. Candidates are in `plugins/autopilot/controller/autopilot_state/protocol.py` (the `initialized` and lock-file check in `apply`), `plugins/autopilot/controller/autopilot_state/owner.py` (`finish_intent`) and `plugins/autopilot/controller/autopilot_state/lifecycle.py`. A copy of the controller tree placed outside the repo does not run (every call fails), so instrument in place.

Reproduction steps (no repo edit needed):
1. `cd ~/git/src/github.com/buvis/agent-plugins`
2. Write the loop script below to `docs/dev/tmp/bootstrap_race.py` (the directory is git-ignored).
3. Start 8 copies at once: `for k in 1 2 3 4 5 6 7 8; do (uv run python docs/dev/tmp/bootstrap_race.py 25 > docs/dev/tmp/race-$k.log 2>&1 &); done`
4. After about 100 s, `rg -h "^RUN|^bad" docs/dev/tmp/race-*.log`. A line starting `RUN` is one failing CLI call.

```python
import sys, tempfile, concurrent.futures
from pathlib import Path
sys.path.insert(0, "tests/autopilot")
import controller_cli_support as s
bad = 0
for n in range(int(sys.argv[1])):
    with tempfile.TemporaryDirectory() as t:
        base = Path(t).resolve(); root = base / "project"; root.mkdir()
        request = s.fresh_request(root); path = base / "request-1.json"
        path.write_bytes(s.canonical(request)); path.chmod(0o600)
        args = ["--json", "apply", "--project-root", str(root), "--request", str(path)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            outcomes = list(pool.map(lambda _: s.cli(args), range(4)))
        for outcome in outcomes:
            if outcome.returncode != 0:
                bad += 1
                print("RUN", n, outcome.returncode, outcome.stdout[:300], flush=True)
print("bad", bad)
```

### Target Users
Hosts and operators that start several Autopilot sessions at once on one project root, and maintainers whose CI runs the suite on loaded machines.

### Success Metrics
- `test_bootstrap_race_never_reports_recovery_required_in_resolve_project_root` and `test_bootstrap_race_never_reports_recovery_required_in_private_layout` in `tests/autopilot/test_controller_bootstrap.py` (both match `-k never_reports_recovery_required`) fail before the fix and pass after it.
- `test_concurrent_bootstrap_has_one_workflow_and_replays_same_request` passes in 100 consecutive runs under the step 3 load (zero `RUN` lines from the script above).

## Functional Decomposition

### Capability: Bootstrap concurrency

#### Feature: Locate the raising site
- **Description**: Name the exact `recovery_required` raise that fires in the race.
- **Inputs**: The reproduction script and the controller tree.
- **Outputs**: The file and line of the raise, and the interleaving that reaches it, recorded in the commit message and in the new test's docstring.
- **Behavior**: Instrument the raise sites temporarily in the working tree, loop the script until a failure prints the site, then revert the instrumentation.

#### Feature: Deterministic race test
- **Description**: Force the losing interleaving without load.
- **Inputs**: The site and interleaving from the previous feature.
- **Outputs**: `test_bootstrap_race_never_reports_recovery_required`, red on the current code.
- **Behavior**: The test forces the interleaving through the smallest seam that exists in `plugins/autopilot/controller/autopilot_state/protocol.py` or `plugins/autopilot/controller/autopilot_state/actors.py`; when no seam exists it runs the four-process loop with a fixed iteration count and asserts zero `recovery_required` responses. (guess: a seam exists; the fallback is the loop test.)

#### Feature: Replay instead of recovery
- **Description**: A caller that loses the bootstrap race receives the winner's response.
- **Inputs**: The same bootstrap request from four processes.
- **Outputs**: Four byte-identical success responses at revision 0, one workflow, one receipt.
- **Behavior**: The existing test encodes the contract and stays unchanged. The fix is in the controller. A genuinely half-written state still returns `recovery_required`; the existing recovery tests keep passing.

## Structural Decomposition

### Repository Structure

```text
plugins/autopilot/controller/autopilot_state/protocol.py
plugins/autopilot/controller/autopilot_state/actors.py
plugins/autopilot/controller/autopilot_state/owner.py
plugins/autopilot/controller/autopilot_state/lifecycle.py
tests/autopilot/test_controller_bootstrap.py
```

### Module: Controller bootstrap path
- **Maps to capability**: Bootstrap concurrency
- **Responsibility**: Accept one bootstrap and replay it to concurrent callers.
- **Exports**: No new public symbols. Premise: one of the four files above holds the raising site; if the site is in another file, add that file to the task and report it. Only the file that holds the site is edited.

### Module: Bootstrap race test
- **Maps to capability**: Bootstrap concurrency
- **Responsibility**: Fail on the race without depending on machine load.
- **Exports**:
  - `test_bootstrap_race_never_reports_recovery_required_in_resolve_project_root` and `..._in_private_layout` - the race tests (split from one planned test; see the Resolution record).
New symbols: `test_bootstrap_race_never_reports_recovery_required_in_resolve_project_root`, `test_bootstrap_race_never_reports_recovery_required_in_private_layout`

## Dependency Graph

### Foundation Layer (Phase 0)
- **Bootstrap race test**: no dependencies; built first.

### Core Layer (Phase 1)
- **Controller bootstrap path**: depends on [Bootstrap race test].

### Integration Layer (Phase 2)
- No further modules; the exit check is the 100-run stress.

## Implementation Phases

### Phase 0: Locate and pin
**Goal**: Know the raise site and have a failing test.

**Tasks**:
- [x] Run the reproduction steps with the raise sites instrumented; record the site (no deps) - Acceptance: the commit message names the file, line and interleaving; `git diff --stat` shows the instrumentation reverted. Deviation: the fix commit `06798f7` names the mechanism but not the file and line. The `hold_lock_while_linked` docstring and the Resolution record below carry the sites and the interleaving; the commit was not rewritten.
- [x] Add `test_bootstrap_race_never_reports_recovery_required` to `tests/autopilot/test_controller_bootstrap.py` (depends on: the task above) - Acceptance: `python -m pytest tests/autopilot/test_controller_bootstrap.py -k never_reports_recovery_required -q` fails on the unfixed code.

**Exit Criteria**: One red test with a named cause.

### Phase 1: Fix
**Goal**: The losing caller replays.

**Tasks**:
- [x] Change the one controller file that holds the site so a loser of the bootstrap race replays the winner's response (depends on: Phase 0) - Acceptance: `python -m pytest tests/autopilot/test_controller_bootstrap.py -k "bootstrap" -q` passes, including `test_concurrent_bootstrap_has_one_workflow_and_replays_same_request` and every existing recovery test in that file.
- [x] Run the step 3 stress with the fix (depends on: the task above) - Acceptance: 8 scripts x 25 loops print `bad 0` each. If any prints a `RUN` line, the task is unmet and reported; do not loosen the test.

**Exit Criteria**: Race test green, stress clean. The orchestrator runs the full suite once at the end.

## Test Strategy

### Critical Scenarios
- **Happy path**: four processes, one request → Expected: four identical responses, one workflow, one receipt.
- **Edge case**: the loser starts after the winner wrote the intent but before the lock check → Expected: the loser replays, not `recovery_required`.
- **Error case**: a state file exists with no lock and no winner running → Expected: `recovery_required`, as before.

## Risks

- **Fix hides a real half-written state**: the replay path could accept a crashed bootstrap. Mitigation: the existing recovery tests in `tests/autopilot/test_controller_bootstrap.py` must keep failing closed; the error-case scenario above pins it.
- **Race rate is low (about 0.5% of loops, 2% of file runs)**: a green stress is weak evidence. Mitigation: the deterministic test is the gate; the stress is a second check.

## Resolution record

Branch `bugfix/bootstrap-recovery-race`. Fix commit `06798f7`; review-01 follow-ups in `7df431e`; review-02 test fixes in `391fc44`; lock-aware wait (review-02 R3, R6, R8) in `a7fc867`; delivery pins re-sealed at `a7fc867` in `5df8621`. Evidence (scripts and raw logs) is tracked in `docs/dev/project-management/reviews/00097-evidence/`.

### Raise sites and interleaving

None of the candidate sites above fired. The raise was a link-count check in a lock-free inspection. Line numbers are at `a7fc867`.

1. The winner holds `LOCK_EX` on `state.json.lock` in `protocol.apply` and reaches `StateStore._initialize_locked` through `actors.finish_bootstrap`.
2. Its create-only `StateStore._replace_bytes` runs `os.link(temp, state.json)` (`store.py:517`) and then `os.unlink(temp)` (`store.py:523`). Between the two calls `state.json` has `st_nlink == 2`.
3. A loser runs `resolve_project_root` and `PrivateLayout.__enter__` without the lock, at the top of `protocol.apply` (`protocol.py:609-610`).
4. Before the fix the loser saw `st_nlink == 2` at one of these checks and raised `StateIOError`:
   - `paths._inspect_path`, the `stat` check (`paths.py:49`) or the `fstat` check (`paths.py:62`);
   - the re-check in `paths._resolve_project_root_once` (`paths.py:98`);
   - `actors.PrivateLayout._regular` (`actors.py:179`).
5. `protocol.execute` (`protocol.py:697`) mapped the error to `recovery_required`.

The fix raises `StateLinkCountError` (a `StateIOError` subclass) at those checks. The two lock-free inspections retry it through `store.retry_link_count` while another open holds `LOCK_EX` on `state.json.lock` (a non-blocking `LOCK_SH` probe, `store.share_lock_unless_writer`), then run once more while they hold that `LOCK_SH`, so no writer can publish during the final run. This is sound because every link-then-unlink publication runs under that lock (`_replace_bytes` reads the directory descriptor that only `StateStore._locked` sets) and unlinks before it releases. `StateStore._locked` records the identity of each lock that the context holds, so an inspection made under its own lock does not wait on itself, and still waits on a writer of another project's lock. A probe failure other than a missing lock file is a `StateIOError` (review 03 R2, R3, R5). Only contention on the `flock` call counts as a writer, and the probe closes its descriptor on every path that does not return it (review 04 R4, R5). A link count that is wrong while no writer holds the lock is refused at once (`test_persistent_extra_link_to_state_is_still_refused`). `7df431e` used a fixed retry window of about one second instead; review 02 (R3) replaced it.

The race test is split in two: `test_bootstrap_race_never_reports_recovery_required_in_resolve_project_root` and `..._in_private_layout`. Both match `-k never_reports_recovery_required`. Since review 03 (R6) they release the lock from the probe, at the moment the loser first sees the writer, so they cannot pass without a retry. `test_cli_replay_waits_for_a_publishing_writer` runs the same race end to end through the CLI and holds the lock for 1.5 s, longer than the old window. Fail-first logs, run with the earlier `a7fc867` test file on older code: `fail-first-at-2664db6.log` (pre-fix code: 8 failed, including both race tests, both link-count seam tests and the CLI test) and `old-window-at-7df431e.log` (one-second design: 7 failed, including both race tests and the CLI test).

### Success metric

Measured 2026-12-05 at `7df431e` (macOS arm64, Python 3.15.2). `test_concurrent_bootstrap_has_one_workflow_and_replays_same_request` ran 100 consecutive times while 8 copies of the step 3 script ran in a loop until the last test run ended. Result: 100 passed, 0 failed. The 8 stress loops ran 364 batches of 5 loops (1820 loops, 7280 CLI calls) and printed zero `RUN` lines. An earlier attempt at the same revision ran 8 x 100 loops with `bad 0` each, but that load ended before the last test runs, so it does not count as the metric. The raw logs of the `7df431e` run were deleted afterwards and are lost; only these counts remain. The manual red run of the review-01 split tests on the pre-fix `paths.py` and `actors.py` was also not kept. Both were re-run at the final revision with tracked logs (below and above).

Re-measured 2026-12-05 at `5df8621` (code of `a7fc867`, lock-aware wait; macOS arm64, Python 3.15.2) with `00097-evidence/run_metric.py`. The script started 8 copies of `00097-evidence/bootstrap_race.py`, ran the test 100 consecutive times under that load, and stopped the load only after the last run. Result: 100 passed, 0 failed (`metric-runs.log`). The stress copies ran 4115 loops (16460 CLI calls) and printed zero `RUN` lines (`stress-1.log` to `stress-8.log`, totals in `summary.txt`).

Re-measured 2026-12-06 at `8cc5a8b` (code of `4119c29`: shared lock through the final check, per-lock skip, probe fixes of reviews 03 and 04; macOS arm64, Python 3.15.2), because `5cd26f1` changed the lock held during the final inspection (review 04 R2). The two scripts were copied unchanged into `00097-evidence/8cc5a8b/` and run there, so the `5df8621` logs above stay as they were. Result: 100 passed, 0 failed, and each run reports `1 passed` (`8cc5a8b/metric-runs.log`). The eight stress copies each ran 710 to 725 loops (5740 loops, 22960 CLI calls) and printed zero `RUN` lines (`8cc5a8b/stress-1.log` to `stress-8.log`, totals in `8cc5a8b/summary.txt`).

### Scope deviation

The Structural Decomposition lists `protocol.py`, `actors.py`, `owner.py` and `lifecycle.py`, and says to edit only the file that holds the site. The sites are in `paths.py` and `actors.py`, and the shared retry helper and error class are in `store.py`. So the fix edits `store.py`, `paths.py` and `actors.py`, and does not edit `protocol.py`, `owner.py` or `lifecycle.py`. The premise allows another file when the site is elsewhere.
