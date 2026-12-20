"""Bounded reads and processes: bounded.py, no unbounded reads, PRD size refusal."""

from __future__ import annotations

import ast
import contextlib
import json
import os
import subprocess
import sys
import threading
import time
import tracemalloc
from pathlib import Path

import pytest
from controller_owner_support import OwnerCLITest
from test_controller_lifecycle import BUCKETS, prd_text

ROOT = Path(__file__).resolve().parents[2]
CONTROLLER = ROOT / "plugins" / "autopilot" / "controller"
PACKAGE = CONTROLLER / "autopilot_state"
sys.path.insert(0, str(CONTROLLER))

from autopilot_state import files

MIB = 1024 * 1024


@pytest.fixture
def bounded():
    from autopilot_state import bounded as module
    return module


# -- no_unbounded_reads: an AST scan of every module of the package ------------

EXEMPT_MODULES = {"bounded.py", "store.py", "actors.py"}
EXEMPT_FUNCTIONS = {"files.py": "_read_ledger"}


def unbounded_reads(path: Path) -> list[str]:
    """Return `<module>:<line> .<name>()` for every unbounded read call in `path`."""
    if path.name in EXEMPT_MODULES:
        return []
    tree = ast.parse(path.read_text(encoding="utf-8"))
    exempt = EXEMPT_FUNCTIONS.get(path.name)
    skipped = {id(child) for node in ast.walk(tree)
               if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
               and node.name == exempt
               for child in ast.walk(node)}
    found = []
    for node in ast.walk(tree):
        if (id(node) in skipped or not isinstance(node, ast.Call)
                or not isinstance(node.func, ast.Attribute)):
            continue
        name, receiver = node.func.attr, node.func.value
        is_store = isinstance(receiver, ast.Name) and receiver.id == "store"
        if name in ("read_bytes", "read_text") or (
                name == "read" and not node.args and not node.keywords and not is_store):
            found.append(f"{path.name}:{node.lineno} .{name}()")
    return sorted(found, key=lambda item: int(item.split(":")[1].split()[0]))


def test_no_unbounded_reads_in_any_controller_module():
    modules = sorted(PACKAGE.glob("*.py"))
    names = {path.name for path in modules}
    # control: the scan really walks the modules that hold PRD read sites
    assert {"lifecycle.py", "protocol.py", "scope.py", "files.py"} <= names
    violations = [found for path in modules for found in unbounded_reads(path)]
    assert violations == []


PLANTED = """\
from pathlib import Path

def load(store, handle, self):
    text = Path("docs/prd.md").read_text()
    state = store.read()
    nested = self.store.read()
    sized = handle.read(4096)
    keyed = handle.read(size=10)
    whole = handle.read()
    raw = Path("x").read_bytes()
    return text, state, nested, sized, keyed, whole, raw


def _read_ledger(path):
    return path.read_text()
"""


def test_no_unbounded_reads_scan_reports_a_planted_module(tmp_path):
    planted = tmp_path / "planted.py"
    planted.write_text(PLANTED)
    assert unbounded_reads(planted) == [
        "planted.py:4 .read_text()",
        "planted.py:6 .read()",
        "planted.py:9 .read()",
        "planted.py:10 .read_bytes()",
        "planted.py:15 .read_text()",
    ]


def test_no_unbounded_reads_scan_reports_one_read_text_and_passes_an_empty_module(tmp_path):
    single = tmp_path / "single.py"
    single.write_text('from pathlib import Path\nPath("a.md").read_text()\n')
    empty = tmp_path / "empty.py"
    empty.write_text("")
    assert unbounded_reads(single) == ["single.py:2 .read_text()"]
    assert unbounded_reads(empty) == []


def test_no_unbounded_reads_exempts_only_the_named_modules_and_ledger_function(tmp_path):
    for name in ("bounded.py", "store.py", "actors.py"):
        (tmp_path / name).write_text(PLANTED)
        assert unbounded_reads(tmp_path / name) == []
    ledger = tmp_path / "files.py"
    ledger.write_text(PLANTED)
    # files.py exempts _read_ledger only; load() in the same module still reports
    assert unbounded_reads(ledger) == [
        "files.py:4 .read_text()", "files.py:6 .read()",
        "files.py:9 .read()", "files.py:10 .read_bytes()",
    ]
    near_miss = tmp_path / "files_extra.py"
    near_miss.write_text(PLANTED)
    assert "files_extra.py:15 .read_text()" in unbounded_reads(near_miss)


# -- bounded.run: deadline and stdout cap kill the process group ---------------


def sleeper(pid_file: Path, then: str = "") -> list[str]:
    """A child that starts a grandchild (same process group) writing its pid, then sleeps."""
    grandchild = ("import os, sys, time; "
                  "open(sys.argv[1], 'w').write(str(os.getpid())); time.sleep(60)")
    script = (
        "import os, subprocess, sys, time\n"
        f"subprocess.Popen([sys.executable, '-I', '-c', {grandchild!r}, {str(pid_file)!r}])\n"
        f"while not os.path.exists({str(pid_file)!r}): time.sleep(0.01)\n"
        f"{then}\n"
        "time.sleep(60)\n")
    return [sys.executable, "-I", "-c", script]


def assert_killed(pid_file: Path) -> None:
    pid = int(pid_file.read_text())
    limit = time.monotonic() + 5
    while time.monotonic() < limit:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.05)
    os.kill(pid, 9)
    pytest.fail(f"process group member {pid} survived")


def test_bounded_run_kills_the_group_and_raises_when_the_deadline_passes(bounded, tmp_path):
    pid_file = tmp_path / "pid"
    started = time.monotonic()
    with pytest.raises(bounded.BudgetError):
        bounded.run(sleeper(pid_file), str(tmp_path), deadline=time.monotonic() + 2)
    assert time.monotonic() - started < 10
    assert_killed(pid_file)


def test_bounded_run_raises_at_once_when_the_deadline_has_already_passed(bounded, tmp_path):
    for deadline in (time.monotonic() - 1, time.monotonic() + 0.2):
        started = time.monotonic()
        with pytest.raises(bounded.BudgetError):
            bounded.run(python("import time; time.sleep(30)"), str(tmp_path),
                        deadline=deadline)
        assert time.monotonic() - started < 1, "the caller's deadline gates the run"


def test_bounded_run_lets_a_child_finish_inside_a_long_deadline(bounded, tmp_path):
    started = time.monotonic()
    code, out, err = bounded.run(
        python("import sys, time; time.sleep(4); sys.stdout.write('slept')"),
        str(tmp_path), deadline=time.monotonic() + 6)
    assert (code, out, err) == (0, b"slept", b"")
    assert time.monotonic() - started >= 4


def test_bounded_run_raises_promptly_when_stdout_passes_its_cap_under_a_long_deadline(
        bounded, tmp_path):
    flood = "import sys, time; sys.stdout.write('x' * 1001); sys.stdout.flush(); time.sleep(60)"
    started = time.monotonic()
    with pytest.raises(bounded.BudgetError):
        bounded.run(python(flood), str(tmp_path),
                    deadline=time.monotonic() + 30, stdout_limit=1000)
    assert time.monotonic() - started < 1, "the cap is checked while the child runs"


def test_bounded_run_kills_the_group_and_raises_when_stdout_exceeds_its_cap(bounded, tmp_path):
    pid_file = tmp_path / "pid"
    flood = "sys.stdout.write('x' * 1001); sys.stdout.flush()"
    started = time.monotonic()
    with pytest.raises(bounded.BudgetError):
        bounded.run(sleeper(pid_file, flood), str(tmp_path),
                    deadline=time.monotonic() + 30, stdout_limit=1000)
    assert time.monotonic() - started < 10, "the cap must not wait for the deadline"
    assert_killed(pid_file)


def python(script: str) -> list[str]:
    return [sys.executable, "-I", "-c", script]


def test_bounded_run_returns_output_at_exactly_the_stdout_cap(bounded, tmp_path):
    code, out, err = bounded.run(
        python("import sys; sys.stdout.write('y' * 1000); sys.exit(3)"),
        str(tmp_path), deadline=time.monotonic() + 30, stdout_limit=1000)
    assert (code, out, err) == (3, b"y" * 1000, b"")
    code, out, err = bounded.run(python("import sys; sys.stdout.write('ok')"),
                                 str(tmp_path), deadline=time.monotonic() + 30)
    assert (code, out, err) == (0, b"ok", b"")


def test_bounded_run_discards_stderr_beyond_its_limit_without_raising(bounded, tmp_path):
    script = ("import sys; sys.stderr.write('e' * (%d + 5000)); sys.stdout.write('done')"
              % bounded.STDERR_LIMIT)
    code, out, err = bounded.run(python(script), str(tmp_path),
                                 deadline=time.monotonic() + 30)
    assert (code, out) == (0, b"done")
    assert err == b"e" * bounded.STDERR_LIMIT
    assert (bounded.STDOUT_LIMIT, bounded.STDERR_LIMIT) == (16 * MIB, 64 * 1024)


def test_bounded_run_drains_a_large_stderr_without_buffering_it(bounded, tmp_path):
    script = ("import sys\n"
              "for _ in range(32): sys.stderr.write('e' * %d)\n"
              "sys.stdout.write('done')" % MIB)
    tracemalloc.start()
    try:
        code, out, err = bounded.run(python(script), str(tmp_path),
                                     deadline=time.monotonic() + 30)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert (code, out, err) == (0, b"done", b"e" * bounded.STDERR_LIMIT)
    assert peak < 8 * MIB, f"32 MiB of stderr held {peak} bytes in the parent"


def test_bounded_run_uses_cwd_and_an_allowlisted_environment(bounded, tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "elsewhere"))
    monkeypatch.setenv("GIT_CONFIG_PARAMETERS", "'core.bare=true'")
    inherited = ("SECRET_TOKEN", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_CONFIG_COUNT",
                 "GIT_OBJECT_DIRECTORY", "GIT_LITERAL_PATHSPECS")
    for name in inherited:
        monkeypatch.setenv(name, "1")
    script = "import json, os; print(json.dumps({'cwd': os.getcwd(), 'env': dict(os.environ)}))"
    for directory in (tmp_path / "one", tmp_path / "two"):
        directory.mkdir()
        code, out, _ = bounded.run(python(script), str(directory),
                                   deadline=time.monotonic() + 30)
        seen = json.loads(out)
        assert code == 0
        assert Path(seen["cwd"]).resolve() == directory.resolve()
        env = seen["env"]
        assert "GIT_DIR" not in env and "GIT_CONFIG_PARAMETERS" not in env
        assert [name for name in inherited if name in env] == []
        assert env["PATH"] == os.environ["PATH"]
        assert (env["LC_ALL"], env["GIT_CONFIG_NOSYSTEM"], env["GIT_OPTIONAL_LOCKS"],
                env["GIT_TERMINAL_PROMPT"]) == ("C", "1", "0", "0")


def test_bounded_run_turns_a_failed_spawn_into_budget_error(bounded, tmp_path):
    with pytest.raises(bounded.BudgetError):
        bounded.run([str(tmp_path / "no-such-binary")], str(tmp_path),
                    deadline=time.monotonic() + 30)
    with pytest.raises(bounded.BudgetError):
        bounded.run([sys.executable, "-c", "pass"], str(tmp_path / "missing-cwd"),
                    deadline=time.monotonic() + 30)


# -- bounded.git ---------------------------------------------------------------


def git_repo(path: Path) -> Path:
    path.mkdir(parents=True)
    subprocess.run(["git", "-C", str(path), "init", "--initial-branch=master"],
                   check=True, capture_output=True, timeout=30)
    return path.resolve()


def test_bounded_git_runs_in_repo_root_and_ignores_an_inherited_git_dir(
        bounded, tmp_path, monkeypatch):
    first, second = git_repo(tmp_path / "first"), git_repo(tmp_path / "second")
    monkeypatch.setenv("GIT_DIR", str(second / ".git"))
    for repo in (first, second):
        out = bounded.git(str(repo), "rev-parse", "--show-toplevel",
                          deadline=time.monotonic() + 30)
        assert Path(out.decode().strip()).resolve() == repo


def test_bounded_git_raises_git_error_with_stderr_outside_ok(bounded, tmp_path):
    repo = git_repo(tmp_path / "repo")
    (repo / "a.txt").write_text("a\n")
    (repo / "b.txt").write_text("b\n")
    diff = ("diff", "--no-index", "--quiet", "a.txt", "b.txt")
    assert bounded.git(str(repo), *diff, deadline=time.monotonic() + 30, ok=(0, 1)) == b""
    with pytest.raises(bounded.GitError):
        bounded.git(str(repo), *diff, deadline=time.monotonic() + 30)
    with pytest.raises(bounded.GitError) as caught:
        bounded.git(str(repo), "show", "refs/heads/missing-qz7",
                    deadline=time.monotonic() + 30)
    # only git's own stderr for this command names the ref
    assert "refs/heads/missing-qz7" in str(caught.value)
    assert isinstance(caught.value, RuntimeError)


# -- bounded.read_bounded and ReadBudget ----------------------------------------

REFUSED = (OSError, RuntimeError, ValueError)


def read(bounded, root: Path, rel: str, limit: int, budget=None) -> bytes:
    return bounded.read_bounded(str(root), rel, limit, deadline=time.monotonic() + 30,
                                budget=budget if budget is not None else bounded.ReadBudget())


def test_bounded_read_returns_exactly_limit_bytes_and_refuses_one_more(bounded, tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "fits.md").write_bytes(b"a" * 64)
    (tmp_path / "docs" / "over.md").write_bytes(b"b" * 65)
    (tmp_path / "docs" / "empty.md").write_bytes(b"")
    assert read(bounded, tmp_path, "docs/fits.md", 64) == b"a" * 64
    assert read(bounded, tmp_path, "docs/empty.md", 64) == b""
    with pytest.raises(REFUSED):
        read(bounded, tmp_path, "docs/over.md", 64)
    with pytest.raises(REFUSED):
        read(bounded, tmp_path, "docs/fits.md", 63)


def test_bounded_read_spans_several_chunks_and_follows_repo_root(bounded, tmp_path):
    big = bytes(range(256)) * (10 * 1024 + 7)  # about 2.5 MiB, not chunk aligned
    for name, content in (("one", big), ("two", b"second root")):
        (tmp_path / name / "nested" / "dir").mkdir(parents=True)
        (tmp_path / name / "nested" / "dir" / "prd.md").write_bytes(content)
    assert read(bounded, tmp_path / "one", "nested/dir/prd.md", 3 * MIB) == big
    assert read(bounded, tmp_path / "two", "nested/dir/prd.md", 3 * MIB) == b"second root"


@pytest.mark.parametrize("rel", ["../outside.md", "docs/../docs/a.md", "link.md",
                                 "linkdir/a.md", "linkdir/sub/a.md", "outlink.md",
                                 "outdir/a.md", "missing.md", "ABSOLUTE"])
def test_bounded_read_refuses_paths_that_leave_or_miss_the_repo(bounded, tmp_path, rel):
    repo = tmp_path / "repo"
    (repo / "docs" / "sub").mkdir(parents=True)
    (repo / "docs" / "a.md").write_bytes(b"inside")
    (repo / "docs" / "sub" / "a.md").write_bytes(b"nested")
    (tmp_path / "outside.md").write_bytes(b"outside")
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "a.md").write_bytes(b"outside")
    (repo / "link.md").symlink_to(repo / "docs" / "a.md")
    (repo / "linkdir").symlink_to(repo / "docs")
    (repo / "outlink.md").symlink_to(tmp_path / "outside.md")
    (repo / "outdir").symlink_to(tmp_path / "out")
    target = str(repo / "docs" / "a.md") if rel == "ABSOLUTE" else rel
    with pytest.raises(REFUSED):
        read(bounded, repo, target, 1024)


def test_bounded_read_refuses_a_fifo_without_blocking(bounded, tmp_path):
    os.mkfifo(tmp_path / "pipe.md")
    outcome = []

    def attempt() -> None:
        try:
            outcome.append(read(bounded, tmp_path, "pipe.md", 1024))
        except REFUSED as error:
            outcome.append(error)

    worker = threading.Thread(target=attempt, daemon=True)
    worker.start()
    worker.join(1)
    if worker.is_alive():
        # unblock a reader stuck in open() or read() so the run can finish
        with contextlib.suppress(OSError):
            os.close(os.open(tmp_path / "pipe.md", os.O_WRONLY | os.O_NONBLOCK))
        pytest.fail("read_bounded blocked on a FIFO")
    assert len(outcome) == 1 and isinstance(outcome[0], REFUSED)


def test_bounded_read_raises_budget_error_when_the_deadline_has_passed(bounded, tmp_path):
    (tmp_path / "big.md").write_bytes(b"z" * (3 * MIB))
    assert read(bounded, tmp_path, "big.md", 4 * MIB) == b"z" * (3 * MIB)
    with pytest.raises(bounded.BudgetError):
        bounded.read_bounded(str(tmp_path), "big.md", 4 * MIB,
                             deadline=time.monotonic() - 1, budget=bounded.ReadBudget())


def test_bounded_read_accepts_a_name_that_only_contains_dots(bounded, tmp_path):
    (tmp_path / "a..b.md").write_bytes(b"dots")
    assert read(bounded, tmp_path, "a..b.md", 1024) == b"dots"


def test_bounded_read_charges_every_byte_to_the_budget(bounded, tmp_path):
    (tmp_path / "ten.md").write_bytes(b"1" * 10)
    (tmp_path / "twenty.md").write_bytes(b"2" * 20)
    budget = bounded.ReadBudget()
    assert budget.spent == 0
    read(bounded, tmp_path, "ten.md", 1024, budget)
    assert budget.spent == 10
    read(bounded, tmp_path, "twenty.md", 1024, budget)
    assert budget.spent == 30
    other = bounded.ReadBudget()
    read(bounded, tmp_path, "twenty.md", 1024, other)
    assert (budget.spent, other.spent) == (30, 20)


def test_bounded_read_budget_refuses_the_read_that_passes_256_mib(bounded, tmp_path):
    (tmp_path / "ten.md").write_bytes(b"1" * 10)
    at_limit = bounded.ReadBudget()
    at_limit.spent = 256 * MIB - 10
    assert read(bounded, tmp_path, "ten.md", 1024, at_limit) == b"1" * 10
    assert at_limit.spent == 256 * MIB
    over = bounded.ReadBudget()
    over.spent = 256 * MIB - 9
    with pytest.raises(bounded.BudgetError):
        read(bounded, tmp_path, "ten.md", 1024, over)


# -- prd_enlarged_after_entry_refused: the real CLI, a real request file --------

PRD = "00002-b.md"
TASK = {"id": "task-1", "subject": "Build the thing", "status": "pending", "depends_on": []}


class PrdEnlargedAfterEntryTest(OwnerCLITest):
    """A wip PRD grown past 1 MiB after prd.enter refuses a task-derived job.plan."""

    def setUp(self) -> None:
        super().setUp()
        for name in BUCKETS:
            (self.root / files.PRD_ROOT / name).mkdir(parents=True)
        (self.root / files.PRD_ROOT / "backlog" / PRD).write_text(prd_text())
        subprocess.run(["git", "-C", str(self.root), "init", "--initial-branch=master"],
                       check=True, capture_output=True, timeout=30)
        _, _, self.operator = self.bootstrap()
        self.call("prd.enter", {"prds": [PRD]})
        self.call("task.replace", {"tasks": [TASK], "allow_expansion": False})
        self.wip = self.root / files.PRD_ROOT / "wip" / PRD

    def call(self, name: str, payload: dict) -> dict:
        request = self.request(self.operator, name, f"{name}-{self.state()['revision']}",
                               payload)
        response = self.response(self.apply(request, self.operator))
        self.assertEqual(response["revision"], self.state()["revision"])
        return response

    def grow_to(self, size: int) -> None:
        content = self.wip.read_bytes()
        self.wip.write_bytes(content + b"x" * (size - len(content)))
        self.assertEqual(self.wip.stat().st_size, size)

    def refuse_plan(self, request_id: str) -> None:
        request = self.request(self.operator, "job.plan", request_id, {"jobs": []})
        self.reject_unchanged(request, self.operator, "rejected_evidence")
        self.assertEqual(self.state()["workflow"]["jobs"], [])

    def test_prd_enlarged_after_entry_refused_at_two_mib(self) -> None:
        self.grow_to(2 * MIB)
        self.refuse_plan("plan-two-mib")

    def test_prd_enlarged_after_entry_refused_one_byte_over_one_mib(self) -> None:
        self.grow_to(MIB + 1)
        self.refuse_plan("plan-one-mib-plus-one")

    def test_prd_enlarged_after_entry_refused_only_above_the_limit(self) -> None:
        self.grow_to(MIB)
        planned = self.call("job.plan", {"jobs": []})
        self.assertEqual(planned["result"], {"job_count": 1})
        self.assertEqual([row["spec"]["job_id"] for row in self.state()["workflow"]["jobs"]],
                         ["task-1"])
