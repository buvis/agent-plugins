"""PRD 00097 success metric: 100 consecutive runs of the four-process
bootstrap test while 8 copies of bootstrap_race.py load the machine.

Run from the repository root with pytest and jsonschema importable. Writes
stress-<k>.log, metric-runs.log and summary.txt next to this file.
"""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEST = ("tests/autopilot/test_controller_bootstrap.py::ControllerBootstrapTest::"
        "test_concurrent_bootstrap_has_one_workflow_and_replays_same_request")
RUNS, STRESS = 100, 8

revision = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                          text=True, check=True).stdout.strip()
stop = Path(tempfile.mkdtemp()) / "stop"
env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
stress = []
for k in range(1, STRESS + 1):
    log = (HERE / f"stress-{k}.log").open("w")
    stress.append((log, subprocess.Popen(
        [sys.executable, str(HERE / "bootstrap_race.py"), str(stop)],
        stdout=log, stderr=subprocess.STDOUT, env=env)))
time.sleep(5)

passed = failed = 0
with (HERE / "metric-runs.log").open("w") as runs:
    runs.write(f"revision {revision}\n")
    for n in range(1, RUNS + 1):
        done = subprocess.run([sys.executable, "-m", "pytest", TEST, "-q",
                               "-p", "no:cacheprovider"],
                              capture_output=True, text=True, env=env)
        ok = done.returncode == 0
        passed += ok
        failed += not ok
        tail = done.stdout.strip().splitlines()[-1] if done.stdout.strip() else ""
        runs.write(f"run {n} exit {done.returncode} {tail}\n")
        if not ok:
            runs.write(done.stdout + done.stderr)
        runs.flush()

stop.touch()
for log, process in stress:
    process.wait(timeout=600)
    log.close()

lines = [f"revision {revision}", f"test runs: {passed} passed, {failed} failed of {RUNS}"]
total_loops = total_bad = 0
for k in range(1, STRESS + 1):
    final = (HERE / f"stress-{k}.log").read_text().strip().splitlines()[-1]
    words = final.split()
    total_bad += int(words[1])
    total_loops += int(words[3])
    lines.append(f"stress-{k}: {final}")
lines.append(f"stress total: {total_loops} loops, {4 * total_loops} CLI calls, {total_bad} RUN lines")
(HERE / "summary.txt").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
sys.exit(0 if failed == 0 and total_bad == 0 else 1)
