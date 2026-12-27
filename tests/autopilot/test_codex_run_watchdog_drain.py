"""AP00015 cycle-1 rework task 19 (R12): codex-run.sh keeps its AUTOPILOT_CODEX_TIMEOUT deadline while it drains
codex's output. A codex that exits but leaves a subprocess holding its stdout or stderr open must not stretch the
run past the deadline; a codex that leaves nothing holding its output still finishes at once with its own code."""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import time

import pytest
from procedure_checks import (
    CODEX_RUN, TIMEOUT_ERROR, codex_env, codex_mode_args, recorded_argv, run_codex_runner, stderr_lines,
)

HOLD_BOTH = "sleep 20 &\n"
HOLD_STDOUT = "sleep 20 2>/dev/null &\n"
HOLD_STDERR = "sleep 20 >/dev/null &\n"
DETACHED = "sleep 20 >/dev/null 2>&1 &\n"
# The runner allows 10 s from TERM to KILL; the held output would end only after the 20 s sleep.
GRACE = 10
# Room for scheduling noise on a loaded host. The grace ends as soon as nothing of the run is left, so a run whose
# subprocesses stop on TERM must end within this margin of the deadline (or of the moment its output closes).
MARGIN = 2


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
    assert b"before-exit" in result.stdout
    if mode == "plain-o":
        assert "before-exit" in (tmp_path / "out.txt").read_text()
    assert recorded_argv(logs, "codex") is not None
    assert list((tmp_path / "tmp").iterdir()) == []


@pytest.mark.parametrize("body", [HOLD_STDOUT, HOLD_STDERR], ids=["stdout-held", "stderr-held"])
def test_watchdog_exits_124_when_a_subprocess_holds_only_one_output_stream(tmp_path, body):
    result, elapsed, _ = timed_run(tmp_path, body, 0, 3)
    assert result.returncode == 124, (elapsed, stderr_lines(result))
    assert TIMEOUT_ERROR in stderr_lines(result)
    assert 2.5 <= elapsed < 3 + GRACE + 2, elapsed
    assert list((tmp_path / "tmp").iterdir()) == []


@pytest.mark.parametrize("timeout", [2, 5])
def test_drain_deadline_is_the_configured_timeout_not_a_fixed_delay(tmp_path, timeout):
    result, elapsed, _ = timed_run(tmp_path, HOLD_BOTH, 0, timeout)
    assert result.returncode == 124, (elapsed, stderr_lines(result))
    assert TIMEOUT_ERROR in stderr_lines(result)
    assert timeout - 0.5 <= elapsed < timeout + MARGIN, elapsed


def test_drain_deadline_counts_from_codex_launch_not_from_codex_exit(tmp_path):
    # Codex runs 4 s of a 5 s budget, then leaves a held output: the run ends near 5 s, not 4 + 5 s.
    result, elapsed, _ = timed_run(tmp_path, "sleep 4\n" + HOLD_BOTH, 0, 5)
    assert result.returncode == 124, (elapsed, stderr_lines(result))
    assert TIMEOUT_ERROR in stderr_lines(result)
    assert 4.5 <= elapsed < 5 + MARGIN, elapsed
    assert list((tmp_path / "tmp").iterdir()) == []


def test_subprocess_that_releases_the_output_before_the_deadline_keeps_codex_code_and_output(tmp_path):
    result, elapsed, _ = timed_run(tmp_path, "(sleep 1; echo late-holder-output) &\n", 3, 5)
    assert result.returncode == 3, (elapsed, stderr_lines(result))
    assert TIMEOUT_ERROR not in stderr_lines(result)
    assert b"late-holder-output" in result.stdout
    assert 0.8 <= elapsed < 1 + MARGIN, elapsed
    assert list((tmp_path / "tmp").iterdir()) == []


def test_watchdog_still_stops_a_hung_fresh_run_after_a_failed_resume(tmp_path):
    # The failed resume must not leave its child_exited marker behind to disarm the fresh run's TERM and KILL.
    body = 'case " $* " in *" resume "*) exit 1;; esac\nexec sleep 20\n'
    args = [*codex_mode_args("plain-o", tmp_path), "--resume-thread", "abc123"]
    result, elapsed, _ = timed_run(tmp_path, body, 0, 2, args)
    assert result.returncode == 124, (elapsed, stderr_lines(result))
    assert TIMEOUT_ERROR in stderr_lines(result)
    assert elapsed < 2 + MARGIN, elapsed


# --- AP00015 PR review: the watchdog stops the whole run, and covers the copilot fallback -------------------

SURVIVOR_DELAY = 6  # a subprocess the watchdog leaves alive touches its marker this many seconds after launch


def survivor_marker(tmp_path):
    return tmp_path / "survivor-marker"


def survivor_body(tmp_path, hold_output: bool) -> str:
    redirect = "" if hold_output else " >/dev/null 2>&1"
    return f"( sleep {SURVIVOR_DELAY}; touch {survivor_marker(tmp_path)} ){redirect} &\n"


@pytest.mark.parametrize("hold_output", [False, True], ids=["detached-from-output", "holds-output"])
def test_watchdog_stops_tool_subprocesses_of_a_hung_codex(tmp_path, hold_output):
    body = survivor_body(tmp_path, hold_output) + "exec sleep 30\n"
    result, elapsed, _ = timed_run(tmp_path, body, 0, 2)
    assert result.returncode == 124, (elapsed, stderr_lines(result))
    time.sleep(SURVIVOR_DELAY)
    assert not survivor_marker(tmp_path).exists(), "a tool subprocess outlived exit 124 and could keep editing"


def test_watchdog_stops_tool_subprocesses_after_codex_already_exited(tmp_path):
    result, elapsed, _ = timed_run(tmp_path, survivor_body(tmp_path, True), 0, 3)
    assert result.returncode == 124, (elapsed, stderr_lines(result))
    time.sleep(SURVIVOR_DELAY)
    assert not survivor_marker(tmp_path).exists(), "a tool subprocess outlived exit 124 and could keep editing"


def test_watchdog_stops_a_hung_copilot_fallback(tmp_path):
    env, logs = codex_env(tmp_path, codex=False, copilot=True, copilot_body="exec sleep 20\n")
    started = time.monotonic()
    result = run_codex_runner(tmp_path, env, extra={"AUTOPILOT_CODEX_TIMEOUT": "2"})
    elapsed = time.monotonic() - started
    assert result.returncode == 124, (elapsed, stderr_lines(result))
    assert "ERROR: copilot exceeded AUTOPILOT_CODEX_TIMEOUT" in stderr_lines(result)
    assert b"copilot-ran" in result.stdout
    assert elapsed < 2 + MARGIN, elapsed
    assert recorded_argv(logs, "copilot") is not None
    assert list((tmp_path / "tmp").iterdir()) == []


# --- AP00015 cycle-4 R2, R5: KILL follows an ignored TERM, and a signal to the runner reaches the run -------

# Each fake records its pid, and the tests watch that pid: no test waits for a marker that a survivor would write.
# `sh -c` gives the subprocess a pid of its own that stays the same through `exec`, and a TERM it ignores stays
# ignored in the `sleep` it becomes.
STUBBORN = "sh -c 'trap \"\" TERM; echo $$ > {pidfile}; exec sleep 60'{redirect} &\n"


@pytest.fixture
def recorded_pid(tmp_path):
    """The file a fake writes its pid to. Teardown kills that pid, so a failing test leaves no process behind."""
    path = tmp_path / "run.pid"
    yield path
    if path.exists() and path.read_text().strip():
        with contextlib.suppress(ProcessLookupError):
            os.kill(int(path.read_text()), signal.SIGKILL)


def default_signals() -> None:
    # A background test run can start with INT or HUP ignored, and a shell cannot trap a signal it inherits ignored.
    for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(signum, signal.SIG_DFL)


@pytest.fixture
def start_runner(tmp_path):
    """Starts the runner as a caller's shell holds it: in its own process group, with the signals at default."""
    runners = []

    def start(env: dict, timeout: int | None = None) -> subprocess.Popen:
        prompt = tmp_path / "prompt.md"
        prompt.write_text("Review the staged diff.\n")
        extra = {} if timeout is None else {"AUTOPILOT_CODEX_TIMEOUT": str(timeout)}
        runners.append(subprocess.Popen(
            ["bash", str(CODEX_RUN), "-f", str(prompt)], env={**env, **extra}, cwd=tmp_path,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, preexec_fn=default_signals))
        return runners[-1]

    yield start
    for runner in runners:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(runner.pid, signal.SIGKILL)
        runner.wait()


def pid_from(pidfile) -> int:
    deadline = time.monotonic() + 5
    while not (pidfile.exists() and pidfile.read_text().strip()):
        assert time.monotonic() < deadline, "the fake never recorded its pid"
        time.sleep(0.05)
    return int(pidfile.read_text())


def gone_within(pid: int, seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.1)
    return False


@pytest.mark.parametrize(("redirect", "codex_tail"), [(" >/dev/null 2>&1", "exec sleep 30\n"), ("", "")],
                         ids=["hung-codex", "exited-codex-output-held"])
def test_watchdog_kills_a_tool_subprocess_that_ignores_term(tmp_path, recorded_pid, redirect, codex_tail):
    body = STUBBORN.format(pidfile=recorded_pid, redirect=redirect) + codex_tail
    result, elapsed, _ = timed_run(tmp_path, body, 0, 2)
    assert result.returncode == 124, (elapsed, stderr_lines(result))
    # TERM at the 2 s deadline, KILL only when the grace ends, and the runner returns after that KILL.
    assert 2 + GRACE - 1 <= elapsed < 2 + GRACE + 2 * MARGIN, elapsed
    assert gone_within(pid_from(recorded_pid), MARGIN), "a TERM-ignoring tool subprocess outlived exit 124"


def test_a_signal_during_the_grace_after_the_deadline_still_ends_in_kill(tmp_path, recorded_pid, start_runner):
    # The deadline fired and the runner waits out the grace of a TERM-ignoring subprocess. A signal to the runner in
    # that window must not cancel the KILL.
    body = STUBBORN.format(pidfile=recorded_pid, redirect=" >/dev/null 2>&1") + "exec sleep 30\n"
    runner = start_runner(codex_env(tmp_path, body)[0], timeout=2)
    stubborn = pid_from(recorded_pid)
    time.sleep(4)
    os.killpg(runner.pid, signal.SIGTERM)
    assert runner.wait(timeout=5) != 0
    assert gone_within(stubborn, GRACE + 2 * MARGIN), "the signal cancelled the KILL of a TERM-ignoring subprocess"


@pytest.mark.parametrize("ignores_term", [False, True], ids=["codex-stops-on-term", "codex-ignores-term"])
def test_a_signal_to_the_runner_process_group_stops_the_codex_session(tmp_path, recorded_pid, start_runner,
                                                                      ignores_term):
    # Codex runs in its own session, so a caller's group signal (Ctrl-C, a tool timeout) reaches it only when the
    # runner passes it on. A codex that ignores TERM gets the whole grace, then KILL.
    trap = "trap '' TERM\n" if ignores_term else ""
    runner = start_runner(codex_env(tmp_path, f"echo $$ > {recorded_pid}\n{trap}sleep 60 &\nwait $!\n")[0])
    codex = pid_from(recorded_pid)
    time.sleep(0.5)
    os.killpg(runner.pid, signal.SIGTERM)
    assert runner.wait(timeout=5) != 0
    if ignores_term:
        assert not gone_within(codex, GRACE - 2), "KILL came before the grace ended"
    assert gone_within(codex, 2 + 2 * MARGIN), "codex outlived a killed runner and could keep editing"


@pytest.mark.parametrize(("signum", "code"), [(signal.SIGTERM, 143), (signal.SIGINT, 130), (signal.SIGHUP, 129)],
                         ids=["TERM", "INT", "HUP"])
def test_a_signaled_runner_sends_term_to_the_run_and_exits_with_the_signal_code(tmp_path, recorded_pid,
                                                                                start_runner, signum, code):
    # The copilot route without -o runs in the runner's main shell, so the runner's exit code is the trap's own.
    # The fake stops cleanly on TERM and says so: a KILL at once would leave no `term-seen` file.
    term_seen = tmp_path / "term-seen"
    body = f"echo $$ > {recorded_pid}\ntrap 'touch {term_seen}; exit 0' TERM\nsleep 30 &\nwait $!\n"
    runner = start_runner(codex_env(tmp_path, codex=False, copilot=True, copilot_body=body)[0])
    copilot = pid_from(recorded_pid)
    time.sleep(0.5)
    os.killpg(runner.pid, signum)
    assert runner.wait(timeout=5) == code
    assert term_seen.exists(), "the run got no TERM before it was stopped"
    assert gone_within(copilot, MARGIN)


@pytest.mark.parametrize("rc", [0, 3])
def test_codex_whose_subprocess_detaches_from_the_output_finishes_at_once_with_its_own_code(tmp_path, rc):
    body = DETACHED + "echo detached-codex-output\necho detached-codex-stderr >&2\n"
    result, elapsed, _ = timed_run(tmp_path, body, rc, 20)
    assert result.returncode == rc, (elapsed, stderr_lines(result))
    assert TIMEOUT_ERROR not in stderr_lines(result)
    assert elapsed < MARGIN, elapsed
    assert b"detached-codex-output" in result.stdout
    assert b"detached-codex-stderr" in result.stderr
    assert list((tmp_path / "tmp").iterdir()) == []
