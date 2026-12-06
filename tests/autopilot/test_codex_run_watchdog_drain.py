"""AP00015 cycle-1 rework task 19 (R12): codex-run.sh keeps its AUTOPILOT_CODEX_TIMEOUT deadline while it drains
codex's output. A codex that exits but leaves a subprocess holding its stdout or stderr open must not stretch the
run past the deadline; a codex that leaves nothing holding its output still finishes at once with its own code."""

from __future__ import annotations

import time

import pytest
from procedure_checks import TIMEOUT_ERROR, codex_env, codex_mode_args, recorded_argv, run_codex_runner, stderr_lines

HOLD_BOTH = "sleep 20 &\n"
HOLD_STDOUT = "sleep 20 2>/dev/null &\n"
HOLD_STDERR = "sleep 20 >/dev/null &\n"
DETACHED = "sleep 20 >/dev/null 2>&1 &\n"
# The runner allows 10 s from TERM to KILL; the held output would end only after the 20 s sleep.
GRACE = 10


def timed_run(tmp_path, body: str, rc: int, timeout: int, args=()):
    env, logs = codex_env(tmp_path, body, rc=rc)
    started = time.monotonic()
    result = run_codex_runner(tmp_path, env, args, extra={"AUTOPILOT_CODEX_TIMEOUT": str(timeout)})
    return result, time.monotonic() - started, logs


@pytest.mark.parametrize("rc", [0, 2])
@pytest.mark.parametrize("mode", ["plain", "plain-o"])
def test_watchdog_exits_124_when_an_exited_codex_leaves_a_subprocess_holding_its_output(tmp_path, rc, mode):
    body = "echo before-exit\n" + HOLD_BOTH
    result, elapsed, logs = timed_run(tmp_path, body, rc, 3, codex_mode_args(mode, tmp_path))
    assert result.returncode == 124, (elapsed, stderr_lines(result))
    assert TIMEOUT_ERROR in stderr_lines(result)
    assert 2.5 <= elapsed < 3 + GRACE + 2, elapsed
    assert recorded_argv(logs, "codex") is not None
    assert list((tmp_path / "tmp").iterdir()) == []


@pytest.mark.parametrize("body", [HOLD_STDOUT, HOLD_STDERR], ids=["stdout-held", "stderr-held"])
def test_watchdog_exits_124_when_a_subprocess_holds_only_one_output_stream(tmp_path, body):
    result, elapsed, _ = timed_run(tmp_path, body, 0, 3)
    assert result.returncode == 124, (elapsed, stderr_lines(result))
    assert TIMEOUT_ERROR in stderr_lines(result)
    assert elapsed < 3 + GRACE + 2, elapsed
    assert list((tmp_path / "tmp").iterdir()) == []


@pytest.mark.parametrize("timeout", [2, 5])
def test_drain_deadline_is_the_configured_timeout_not_a_fixed_delay(tmp_path, timeout):
    result, elapsed, _ = timed_run(tmp_path, HOLD_BOTH, 0, timeout)
    assert result.returncode == 124, (elapsed, stderr_lines(result))
    assert TIMEOUT_ERROR in stderr_lines(result)
    assert timeout - 0.5 <= elapsed < timeout + GRACE + 2, elapsed


@pytest.mark.parametrize("rc", [0, 3])
def test_codex_whose_subprocess_detaches_from_the_output_finishes_at_once_with_its_own_code(tmp_path, rc):
    result, elapsed, _ = timed_run(tmp_path, DETACHED + "echo detached-codex-output\n", rc, 20)
    assert result.returncode == rc, (elapsed, stderr_lines(result))
    assert TIMEOUT_ERROR not in stderr_lines(result)
    assert elapsed < 10, elapsed
    assert b"detached-codex-output" in result.stdout
    assert list((tmp_path / "tmp").iterdir()) == []
