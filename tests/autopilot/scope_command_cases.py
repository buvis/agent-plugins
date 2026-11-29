"""Scope command cases collected through test_controller_scope.py."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from autopilot_state import scope

ROOT = Path(__file__).resolve().parents[2]
CONTROLLER = ROOT / "plugins" / "autopilot" / "controller"


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True,
        text=True, timeout=30,
    ).stdout.strip()


def selection_tree(root: Path) -> dict[str, bytes]:
    return {str(path.relative_to(root)): path.read_bytes()
            for path in root.rglob("*")
            if path.is_file() and ".git" not in path.relative_to(root).parts}


def run_scope_command(root: Path, *args: str, cwd: Path | None = None,
                      json_flag: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CONTROLLER / "main.py"),
         *(["--json"] if json_flag else []), "scope", *args],
        cwd=cwd or root, capture_output=True, text=True, timeout=30,
    )


def assert_scope_command(result: subprocess.CompletedProcess[str], path: Path,
                         names: list[str] | None) -> None:
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert len(result.stdout.splitlines()) == 1
    assert json.loads(result.stdout) == {"path": str(path), "scope": names}


@pytest.mark.parametrize("linked,explicit_root", [(False, False), (False, True), (True, True)])
@pytest.mark.parametrize("unicode_root", [False, True])
@pytest.mark.parametrize("names", [
    ["00005-own.md", "00005-OWN.md", "00005-own-more.md", "00009-A_b.c-2.md", "00017-five.md"],
    ["00000-first.md", "00003-next.md", "99999-last.md"],
])
def test_scope_command_add_remove_show(
    project: Path, linked_project: Path, tmp_path: Path, linked: bool,
    explicit_root: bool, names: list[str], unicode_root: bool,
) -> None:
    root = linked_project if linked else project
    if unicode_root:
        root = tmp_path / "projéct root"
        if linked:
            git(project, "worktree", "add", "-b", "feature/unicode-command", str(root))
        else:
            root.mkdir()
            git(root, "init", "--initial-branch=master")
    path = Path(git(root, "rev-parse", "--git-path", "autopilot-scope"))
    path = path if path.is_absolute() else root / path
    options = ["--project-root", str(root)] if explicit_root else []
    cwd = tmp_path if explicit_root else root
    (root / ".autopilot").mkdir()
    (root / ".autopilot" / "state.json").write_bytes(b"invalid controller state\n")
    before = selection_tree(root)
    assert_scope_command(run_scope_command(root, "show", *options, cwd=cwd), path, None)
    assert not path.exists()
    assert_scope_command(run_scope_command(root, "add", *options, *reversed(names),
                                          names[0], cwd=cwd), path, sorted(names))
    assert path.read_text(encoding="utf-8") == "".join(f"{name}\n" for name in sorted(names))
    assert_scope_command(run_scope_command(root, "add", *options, *names, cwd=cwd),
                         path, sorted(names))
    previous = path.read_bytes()
    with path.open("rb") as original:
        assert_scope_command(run_scope_command(root, "remove", *options, names[0],
                                              "00099-absent.md", cwd=cwd), path,
                             sorted(names[1:]))
        assert original.read() == previous
    assert_scope_command(run_scope_command(root, "show", *options, cwd=cwd),
                         path, sorted(names[1:]))
    previous = path.read_bytes()
    with path.open("rb") as original:
        assert_scope_command(run_scope_command(root, "add", *options, names[0], cwd=cwd),
                             path, sorted(names))
        assert original.read() == previous
    assert_scope_command(run_scope_command(root, "remove", *options, *names, cwd=cwd), path, [])
    assert path.is_file() and path.read_bytes() == b""
    assert_scope_command(run_scope_command(root, "show", *options, cwd=cwd), path, [])
    assert selection_tree(root) == before
    assert not (tmp_path / ".autopilot").exists()


@pytest.mark.parametrize("text,names", [
    ("", []), (" # comment\n \t\n", []),
    (" 00009-next.md \n# header\n00003-first.md\n00009-next.md\n",
     ["00003-first.md", "00009-next.md"]),
])
def test_scope_command_show_preserves_external_scope(project: Path, text: str,
                                                     names: list[str]) -> None:
    path = project / ".git" / "autopilot-scope"
    path.write_text(text, encoding="utf-8")
    assert_scope_command(run_scope_command(project, "show"), path, names)
    assert path.read_text(encoding="utf-8") == text
    assert not (project / ".autopilot").exists()


def test_scope_command_show_with_explicit_root_works_without_current_directory(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    path = project / ".git" / "autopilot-scope"
    before = selection_tree(project)
    spec = importlib.util.spec_from_file_location("scope_command_entrypoint", CONTROLLER / "main.py")
    entrypoint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entrypoint)
    assert project.is_absolute()
    monkeypatch.setattr(sys, "argv", ["autopilot", "--json", "scope", "show",
                                     "--project-root", str(project)])

    def unavailable_cwd(cls: type[Path]) -> Path:
        raise FileNotFoundError("current directory was removed")

    with monkeypatch.context() as unavailable_directory:
        unavailable_directory.setattr(Path, "cwd", classmethod(unavailable_cwd))
        try:
            result = entrypoint.main()
        except SystemExit as error:
            result = error.code
    captured = capsys.readouterr()
    assert result == 0
    assert captured.err == ""
    assert len(captured.out.splitlines()) == 1
    assert json.loads(captured.out) == {"path": str(path), "scope": None}
    assert not path.exists()
    assert selection_tree(project) == before
    assert not (project / ".autopilot").exists()


def test_scope_command_remove_absent_scope_creates_deliberate_empty_scope(project: Path) -> None:
    path = project / ".git" / "autopilot-scope"
    assert_scope_command(run_scope_command(project, "remove", "00003-uncreated.md",
                                          "00005-another.md"), path, [])
    assert path.is_file() and path.read_bytes() == b""
    assert_scope_command(run_scope_command(project, "show"), path, [])
    assert not (project / ".autopilot").exists()


def test_scope_command_remove_unmatched_names_preserves_populated_scope(project: Path) -> None:
    path = project / ".git" / "autopilot-scope"
    previous = b"00001-keep.md\n00007-other.md\n"
    path.write_bytes(previous)
    names = ["00001-keep.md", "00007-other.md"]
    assert_scope_command(run_scope_command(project, "remove", "00003-uncreated.md",
                                          "00005-another.md"), path, names)
    assert path.read_bytes() == previous
    assert_scope_command(run_scope_command(project, "show"), path, names)
    assert not (project / ".autopilot").exists()


@pytest.mark.parametrize("operation", ["add", "remove"])
@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("invalid", ["00005-valid.md.bak", "folder/00005-valid.md",
                                     "0005-valid.md", "00005-.md", "00005-bad name.md"])
def test_scope_command_invalid_names_never_change_scope(
    project: Path, operation: str, existing: bool, invalid: str,
) -> None:
    path = project / ".git" / "autopilot-scope"
    previous = b"# retain bytes\n00005-valid.md\n00007-keep.md\n"
    if existing:
        path.write_bytes(previous)
    result = run_scope_command(project, operation, "00005-valid.md", invalid, "00009-last.md")
    assert result.returncode == 2 and result.stdout == ""
    assert result.stderr.strip() and "Traceback" not in result.stderr
    assert path.read_bytes() == previous if existing else not path.exists()
    assert not (project / ".autopilot").exists()


@pytest.mark.parametrize("operation", ["show", "add", "remove"])
@pytest.mark.parametrize("failure", ["malformed", "utf8", "directory", "git"])
def test_scope_command_surfaces_scope_errors_without_mutation(
    project: Path, tmp_path: Path, operation: str, failure: str,
) -> None:
    root = tmp_path if failure == "git" else project
    path = project / ".git" / "autopilot-scope"
    if failure == "directory":
        path.mkdir()
    elif failure != "git":
        path.write_bytes(b"# header\n../00005-valid.md\n" if failure == "malformed" else b"\xff\n")
    previous = path.read_bytes() if path.is_file() else None
    before = selection_tree(root)
    names = [] if operation == "show" else ["00005-valid.md", "00009-other.md"]
    result = run_scope_command(root, operation, *names)
    assert result.returncode == 2 and result.stdout == ""
    assert result.stderr.strip() and "Traceback" not in result.stderr
    if failure == "malformed":
        assert (f"autopilot scope file {path} line 2 is not a PRD file name: "
                "../00005-valid.md") in result.stderr
    assert selection_tree(root) == before
    assert path.read_bytes() == previous if previous is not None else not path.is_file()


@pytest.mark.parametrize("operation", ["add", "remove"])
def test_scope_command_write_failure_exits_without_success_or_mutation(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    operation: str,
) -> None:
    path = project / ".git" / "autopilot-scope"
    previous = b"# retain exact bytes\n00005-valid.md\n00007-keep.md\n"
    path.write_bytes(previous)
    before = selection_tree(project)
    spec = importlib.util.spec_from_file_location("scope_command_entrypoint", CONTROLLER / "main.py")
    entrypoint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entrypoint)

    def deny_write(root: Path, names: object) -> Path:
        raise scope.ScopeError(f"autopilot scope file {path}: replacement denied")

    monkeypatch.setattr(scope, "write_scope", deny_write)
    monkeypatch.chdir(project)
    monkeypatch.setattr(sys, "argv", ["autopilot", "--json", "scope", operation,
                                     "00005-valid.md", "00009-new.md"])
    try:
        result = entrypoint.main()
    except SystemExit as error:
        result = error.code
    captured = capsys.readouterr()
    assert result == 2
    assert captured.out == ""
    assert "replacement denied" in captured.err and "Traceback" not in captured.err
    assert path.read_bytes() == previous
    assert selection_tree(project) == before


@pytest.mark.parametrize("operation,names", [
    ("add", ["00002-new.md", "00003-old.md", "00005-keep.md"]),
    ("remove", ["00005-keep.md"]),
])
def test_scope_command_write_replaces_symlink_and_preserves_target(
    project: Path, tmp_path: Path, operation: str, names: list[str],
) -> None:
    path = project / ".git" / "autopilot-scope"
    target = tmp_path / "scope target"
    previous = b"# preserve target bytes\n00003-old.md\n00005-keep.md\n"
    target.write_bytes(previous)
    path.symlink_to(target)
    requested = "00002-new.md" if operation == "add" else "00003-old.md"
    assert_scope_command(run_scope_command(project, operation, requested), path, names)
    assert target.read_bytes() == previous
    assert path.is_file() and not path.is_symlink()
    assert path.read_text(encoding="utf-8") == "".join(f"{name}\n" for name in names)
    assert_scope_command(run_scope_command(project, "show"), path, names)
    assert not (project / ".autopilot").exists()


@pytest.mark.parametrize("args,json_flag", [
    (["show"], False), (["add", "00005-valid.md"], False),
    (["remove", "00005-valid.md"], False), (["add"], True),
    (["remove"], True), (["unknown"], True), (["show", "00005-extra.md"], True),
])
def test_scope_command_rejects_missing_json_and_invalid_arguments(
    project: Path, args: list[str], json_flag: bool,
) -> None:
    path = project / ".git" / "autopilot-scope"
    previous = b"00005-valid.md\n00007-other.md\n"
    path.write_bytes(previous)
    result = run_scope_command(project, *args, json_flag=json_flag)
    assert result.returncode == 2 and result.stdout == ""
    assert result.stderr.strip() and "Traceback" not in result.stderr
    assert path.read_bytes() == previous
    assert not (project / ".autopilot").exists()
