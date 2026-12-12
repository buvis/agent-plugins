"""PRD 00097 step 3 stress loop: four concurrent bootstrap CLI calls per loop.

Run from the repository root. Loops in batches of 5 until the stop file named
by argv[1] exists. Prints one RUN line per failing CLI call, one batch line per
batch, and a final `bad N loops M` line.
"""

import concurrent.futures
import importlib
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "tests/autopilot")
s = importlib.import_module("controller_cli_support")

stop = Path(sys.argv[1])
bad = loops = 0
while not stop.exists():
    for _ in range(5):
        with tempfile.TemporaryDirectory() as t:
            base = Path(t).resolve()
            root = base / "project"
            root.mkdir()
            request = s.fresh_request(root)
            path = base / "request-1.json"
            path.write_bytes(s.canonical(request))
            path.chmod(0o600)
            args = ["--json", "apply", "--project-root", str(root), "--request", str(path)]
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                outcomes = list(pool.map(lambda _: s.cli(args), range(4)))
            for outcome in outcomes:
                if outcome.returncode != 0:
                    bad += 1
                    print("RUN", loops, outcome.returncode, outcome.stdout[:300], flush=True)
        loops += 1
    print("batch", loops, "bad", bad, flush=True)
print("bad", bad, "loops", loops, flush=True)
