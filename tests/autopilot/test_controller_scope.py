"""Per-worktree scope files and pure candidate filtering."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CONTROLLER = ROOT / "plugins" / "autopilot" / "controller"
sys.path.insert(0, str(CONTROLLER))

from autopilot_state import scope


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True,
        text=True, timeout=30,
    ).stdout.strip()


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project root"
    root.mkdir()
    git(root, "init", "--initial-branch=master")
    return root


def test_scope_file_absent_is_none_and_read_does_not_create_it(project: Path) -> None:
    expected = project / ".git" / "autopilot-scope"
    assert scope.scope_path(project) == expected
    assert scope.is_linked_worktree(project) is False
    assert scope.read_scope(project) is None
    assert not expected.exists()


@pytest.mark.parametrize("main_name,linked_name", [
    ("primary tree", "linked tree"), ("linked tree", "another lane"),
])
def test_scope_file_is_per_worktree(
    project: Path, tmp_path: Path, main_name: str, linked_name: str,
) -> None:
    project = project.rename(tmp_path / main_name)
    git(project, "-c", "user.name=Scope Test", "-c", "user.email=scope@example.test",
        "commit", "--allow-empty", "-m", "test: initialize scope fixture")
    linked = tmp_path / linked_name
    git(project, "worktree", "add", "-b", "feature/scope-test", str(linked))
    main_path = scope.scope_path(project)
    linked_path = scope.scope_path(linked)
    assert main_path == project / ".git" / "autopilot-scope"
    assert linked_path == Path(git(linked, "rev-parse", "--git-path", "autopilot-scope"))
    assert linked_path.is_absolute() and linked_path != main_path
    assert scope.is_linked_worktree(project) is False
    assert scope.is_linked_worktree(linked) is True
    assert scope.read_scope(linked) is None
    assert scope.write_scope(project, ["00001-main.md"]) == main_path
    assert scope.write_scope(linked, ["00002-linked.md"]) == linked_path
    assert scope.read_scope(project) == frozenset({"00001-main.md"})
    assert scope.read_scope(linked) == frozenset({"00002-linked.md"})
    assert git(project, "status", "--porcelain") == ""
    assert git(linked, "status", "--porcelain") == ""


@pytest.mark.parametrize("text,expected", [
    ("", frozenset()),
    (" \n  # comment\n\t\n", frozenset()),
    ("  00005-runway-lanes-housekeeping-v1.md  \n\t00009-A_b.c-2.md\t\n"
     "# ignored\n00005-runway-lanes-housekeeping-v1.md\n",
     frozenset({"00005-runway-lanes-housekeeping-v1.md", "00009-A_b.c-2.md"})),
    ("99999-z.md\r\n00000-a.md", frozenset({"99999-z.md", "00000-a.md"})),
    ("# header\n\n00001-first.md\n# middle\n\n# sixth line\n00008-late.md\n",
     frozenset({"00001-first.md", "00008-late.md"})),
])
def test_scope_file_reads_v1_names_comments_whitespace_and_empty_scope(
    project: Path, text: str, expected: frozenset[str],
) -> None:
    path = project / ".git" / "autopilot-scope"
    path.write_text(text, encoding="utf-8")
    result = scope.read_scope(project)
    assert isinstance(result, frozenset)
    assert result == expected
    assert path.read_text(encoding="utf-8") == text.replace("\r\n", "\n")


@pytest.mark.parametrize("invalid", [
    "0005-valid.md", "000005-valid.md", "00005-valid.md.bak", "00005-valid.MD",
    "../00005-valid.md", "folder/00005-valid.md", "00005-.md",
    "00005-valid name.md", "00005-café.md", "00005-valid.md # comment",
] + [
    f"{prefix}-generated-{index}.md"
    for index, prefix in enumerate(["7", "1234", "123456", "abcde", "１２３４５"])
] + [
    f"00017-generated{separator}{index}.md"
    for index, separator in enumerate(["/", "\\", " ", "\t", ":", "é", "#"])
] + [
    f"00023-generated-{index}{suffix}"
    for index, suffix in enumerate([".MD", ".txt", ".md.backup", "md", ".md/child"])
])
@pytest.mark.parametrize("prefix,line", [
    ("# header\n\n00005-valid.md\n", 4),
    ("# header\n\n00005-valid.md\n# middle\n\n00007-valid.md\n\n", 8),
])
def test_scope_file_invalid_line_errors_name_path_and_physical_line(
    project: Path, invalid: str, prefix: str, line: int,
) -> None:
    path = project / ".git" / "autopilot-scope"
    text = f"{prefix}{invalid}\n00009-other.md\n"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(scope.ScopeError) as caught:
        scope.read_scope(project)
    assert str(caught.value) == (
        f"autopilot scope file {path} line {line} is not a PRD file name: {invalid}"
    )
    assert path.read_text(encoding="utf-8") == text


@pytest.mark.parametrize("failure", ["decoding", "directory", "permission"])
def test_scope_file_read_errors_raise_scope_error(
    project: Path, failure: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = project / ".git" / "autopilot-scope"
    if failure == "decoding":
        path.write_bytes(b"00005-valid.md\n\xff\n")
    elif failure == "directory":
        path.mkdir()
    else:
        path.write_text("00005-valid.md\n", encoding="utf-8")
        read_text = Path.read_text

        def deny_scope_read(file: Path, *args: object, **kwargs: object) -> str:
            if file == path:
                raise PermissionError("scope read denied")
            return read_text(file, *args, **kwargs)

        monkeypatch.setattr(Path, "read_text", deny_scope_read)
    with pytest.raises(scope.ScopeError):
        scope.read_scope(project)


@pytest.mark.parametrize("operation", ["path", "linked", "read", "write"])
def test_scope_file_git_inspection_failure_is_not_treated_as_absence(
    tmp_path: Path, operation: str,
) -> None:
    root = tmp_path / "not a repository"
    root.mkdir()
    with pytest.raises(scope.ScopeError):
        if operation == "path":
            scope.scope_path(root)
        elif operation == "linked":
            scope.is_linked_worktree(root)
        elif operation == "read":
            scope.read_scope(root)
        else:
            scope.write_scope(root, ["00001-new.md"])
    assert list(root.iterdir()) == []


def test_scope_file_write_replaces_atomically_with_sorted_unique_names(
    project: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = project / ".git" / "autopilot-scope"
    path.write_text("00003-old.md\n", encoding="utf-8")
    replace = os.replace

    def inspect_replace(source: str | Path, destination: str | Path) -> None:
        source, destination = Path(source), Path(destination)
        assert source.parent == path.parent
        assert source != path and destination == path
        assert path.read_text(encoding="utf-8") == "00003-old.md\n"
        assert source.read_text(encoding="utf-8") == "00001-a.md\n00002-b.md\n00004-d.md\n"
        replace(source, destination)

    with path.open(encoding="utf-8") as original, monkeypatch.context() as patch:
        patch.setattr(os, "replace", inspect_replace)
        assert scope.write_scope(project, iter([
            "00004-d.md", "00002-b.md", "00001-a.md", "00002-b.md",
        ])) == path
        assert original.read() == "00003-old.md\n"
    assert path.read_text(encoding="utf-8") == "00001-a.md\n00002-b.md\n00004-d.md\n"
    assert scope.read_scope(project) == frozenset({
        "00001-a.md", "00002-b.md", "00004-d.md",
    })
    assert scope.write_scope(project, []) == path
    assert path.is_file() and path.read_bytes() == b""
    assert scope.read_scope(project) == frozenset()


@pytest.mark.parametrize("invalid", [
    "0005-malformed.md", "00003-wrong.txt", "folder/00007-path.md",
    "00008-bad name.md", "00009-.md",
])
def test_scope_file_invalid_write_preserves_existing_scope(
    project: Path, invalid: str,
) -> None:
    path = project / ".git" / "autopilot-scope"
    previous = b"# retain these bytes\n00001-keep.md\n"
    path.write_bytes(previous)
    with pytest.raises(scope.ScopeError):
        scope.write_scope(project, iter(["00002-valid.md", "00004-other.md", invalid]))
    assert path.read_bytes() == previous


def test_scope_file_write_failure_preserves_existing_scope(
    project: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = project / ".git" / "autopilot-scope"
    path.write_text("00001-keep.md\n", encoding="utf-8")

    def deny_replace(source: str | Path, destination: str | Path) -> None:
        raise OSError("scope replacement denied")

    monkeypatch.setattr(os, "replace", deny_replace)
    with pytest.raises(scope.ScopeError):
        scope.write_scope(project, ["00002-new.md", "00003-other.md"])
    assert path.read_text(encoding="utf-8") == "00001-keep.md\n"


@pytest.mark.parametrize("linked", [False, True])
def test_filter_keeps_only_exact_scoped_names_in_both_queues(linked: bool) -> None:
    wip = ["00002-b.md", "00001-a-more.md", "00001-a.md", "10001-a.md"]
    backlog = ["00004-d.md", "00003-c-more.md", "00003-c.md", "00005-e.md"]
    active = frozenset({"00001-a.md", "00002-b.md", "00003-c.md", "00004-d.md",
                        "00099-already-done.md"})
    result = scope.filter_candidates(wip, backlog, active, linked)
    assert isinstance(result, tuple) and len(result) == 2
    assert result[0] == ["00002-b.md", "00001-a.md"]
    assert result[1] == ["00004-d.md", "00003-c.md"]
    assert wip == ["00002-b.md", "00001-a-more.md", "00001-a.md", "10001-a.md"]
    assert backlog == ["00004-d.md", "00003-c-more.md", "00003-c.md", "00005-e.md"]


@pytest.mark.parametrize("active", [frozenset(), frozenset({"00099-done.md"})])
@pytest.mark.parametrize("linked", [False, True])
def test_filter_empty_or_unmatched_scope_leaves_no_candidates(
    active: frozenset[str], linked: bool,
) -> None:
    assert scope.filter_candidates(
        ["00001-a.md", "00002-b.md"], ["00003-c.md", "00004-d.md"], active, linked,
    ) == ([], [])
    assert scope.filter_candidates([], [], active, linked) == ([], [])


def test_filter_unscoped_main_checkout_preserves_both_queues() -> None:
    wip = ["00001-a.md", "00002-b.md"]
    backlog = ["00003-c.md", "00004-d.md"]
    assert scope.filter_candidates(wip, backlog, None, False) == (wip, backlog)
    assert scope.filter_candidates([], [], None, False) == ([], [])


@pytest.mark.parametrize("wip", [[], ["00002-b.md"], ["00009-other.md"]])
def test_filter_unscoped_linked_worktree_keeps_sole_wip_and_never_pulls_backlog(
    wip: list[str],
) -> None:
    assert scope.filter_candidates(wip, [], None, True) == (wip, [])
    assert scope.filter_candidates(
        wip, ["00001-a.md", "00003-c.md"], None, True,
    ) == (wip, [])


@pytest.mark.parametrize("wip", [
    ["00001-a.md", "00002-b.md"],
    ["00003-c.md", "00004-d.md", "00005-e.md"],
])
def test_filter_unscoped_linked_worktree_refuses_multiple_wip(wip: list[str]) -> None:
    backlog = ["00006-f.md", "00007-g.md"]
    before = (list(wip), list(backlog))
    with pytest.raises(scope.ScopeRefusal):
        scope.filter_candidates(wip, backlog, None, True)
    assert (wip, backlog) == before


@pytest.mark.parametrize("separator", ["\u2028", "\f"], ids=["unicode-line-separator", "form-feed"])
def test_scope_file_comment_ends_only_at_physical_newline(
    project: Path, separator: str,
) -> None:
    path = project / ".git" / "autopilot-scope"
    text = f"# comment{separator}00002-comment-only.md\n00001-allowed.md\n"
    path.write_text(text, encoding="utf-8")
    assert scope.read_scope(project) == frozenset({"00001-allowed.md"})
    assert path.read_text(encoding="utf-8") == text


@pytest.mark.parametrize("separator", ["\u2028", "\f"], ids=["unicode-line-separator", "form-feed"])
def test_scope_file_error_after_comment_uses_physical_line_number(
    project: Path, separator: str,
) -> None:
    path = project / ".git" / "autopilot-scope"
    text = f"# comment{separator}00002-comment-only.md\n00001-allowed.md\ninvalid-name\n"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(scope.ScopeError) as caught:
        scope.read_scope(project)
    assert str(caught.value) == (
        f"autopilot scope file {path} line 3 is not a PRD file name: invalid-name"
    )
    assert path.read_text(encoding="utf-8") == text


def test_scope_file_path_keeps_symlink_at_git_path(project: Path, tmp_path: Path) -> None:
    path = project / ".git" / "autopilot-scope"
    target = tmp_path / "scope target"
    target.write_bytes(b"00003-old.md\n")
    path.symlink_to(target)
    assert scope.scope_path(project) == path
    assert path.is_symlink()
    assert target.read_bytes() == b"00003-old.md\n"


def test_scope_file_write_replaces_symlink_and_preserves_target(
    project: Path, tmp_path: Path,
) -> None:
    path = project / ".git" / "autopilot-scope"
    target = tmp_path / "scope target"
    previous = b"# preserve target bytes\n00003-old.md\n"
    target.write_bytes(previous)
    path.symlink_to(target)
    written = scope.write_scope(project, ["00002-new.md", "00001-first.md"])
    assert target.read_bytes() == previous
    assert written == path
    assert not path.is_symlink()
    assert path.read_bytes() == b"00001-first.md\n00002-new.md\n"
    assert scope.read_scope(project) == frozenset({"00001-first.md", "00002-new.md"})
