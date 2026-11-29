"""Per-worktree scope files and pure candidate filtering."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CONTROLLER = ROOT / "plugins" / "autopilot" / "controller"
sys.path.insert(0, str(CONTROLLER))

from autopilot_state import lifecycle, scope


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


PRD_ROOT = Path("docs/dev/project-management/prds")


@pytest.fixture
def linked_project(project: Path, tmp_path: Path) -> Path:
    git(project, "-c", "user.name=Scope Test", "-c", "user.email=scope@example.test",
        "commit", "--allow-empty", "-m", "test: initialize selection fixture")
    linked = tmp_path / "selection lane"
    git(project, "worktree", "add", "-b", "feature/selection-test", str(linked))
    return linked


def selection_candidates(root: Path, **buckets: dict[str, str | None]) -> None:
    for bucket in ("wip", "backlog", "done", "hold"):
        directory = root / PRD_ROOT / bucket
        directory.mkdir(parents=True, exist_ok=True)
        for name, command in buckets.get(bucket, {}).items():
            line = "" if command is None else f"eligibility: {command}\n"
            (directory / name).write_text(f"---\n{line}---\n# PRD\n", encoding="utf-8")


def selection_tree(root: Path) -> dict[str, bytes]:
    return {str(path.relative_to(root)): path.read_bytes()
            for path in root.rglob("*")
            if path.is_file() and ".git" not in path.relative_to(root).parts}


@pytest.mark.parametrize("allowed,near_miss", [
    ("00005-own.md", "00005-own-more.md"),
    ("00009-other.md", "00001-other.md"),
])
@pytest.mark.parametrize("symlinked_backlog", [False, True])
def test_scoped_worktree_picks_only_scoped_backlog_prd(
    linked_project: Path, allowed: str, near_miss: str, symlinked_backlog: bool,
) -> None:
    root = linked_project
    selection_candidates(root, wip={near_miss: None, "00002-unrelated.md": None},
                         backlog={allowed: "touch symlinked-gate" if symlinked_backlog else None,
                                  "00001-backlog.md": None})
    if symlinked_backlog:
        backlog = root / PRD_ROOT / "backlog"
        target = backlog.rename(root / "external backlog")
        backlog.symlink_to(target, target_is_directory=True)
    scope.write_scope(root, [allowed])
    before = selection_tree(root)
    assert lifecycle.select_eligible(root) == {
        "prd": None if symlinked_backlog else allowed,
        "source": "drained" if symlinked_backlog else "backlog",
        "skipped": [], "scope": [allowed],
    }
    assert selection_tree(root) == before
    assert not (root / "symlinked-gate").exists()


def test_scoped_worktree_picks_only_scoped_prd(linked_project: Path) -> None:
    selection_candidates(linked_project, wip={
        "00003-unrelated.md": None, "00007-scoped.md": None,
    })
    scope.write_scope(linked_project, ["00007-scoped.md"])
    before = selection_tree(linked_project)
    assert lifecycle.select_eligible(linked_project) == {
        "prd": "00007-scoped.md", "source": "wip", "skipped": [],
        "scope": ["00007-scoped.md"],
    }
    assert selection_tree(linked_project) == before


@pytest.mark.parametrize("bucket", ["wip", "backlog"])
def test_scoped_selection_uses_lowest_sequence_then_filename_within_queue(
    linked_project: Path, bucket: str,
) -> None:
    selection_candidates(linked_project, **{bucket: {
        "00009-later.md": None, "00003-second.md": None,
        "00003-first.md": None, "00001-outside.md": None,
    }})
    active = ["00003-first.md", "00003-second.md", "00009-later.md"]
    scope.write_scope(linked_project, reversed(active))
    assert lifecycle.select_eligible(linked_project) == {
        "prd": "00003-first.md", "source": bucket, "skipped": [],
        "scope": active,
    }
    (linked_project / PRD_ROOT / bucket / "00003-first.md").unlink()
    assert lifecycle.select_eligible(linked_project) == {
        "prd": "00003-second.md", "source": bucket, "skipped": [], "scope": active,
    }


def test_scope_with_two_prds_runs_lowest_scoped_first(linked_project: Path) -> None:
    selection_candidates(linked_project,
                         wip={"00003-unrelated.md": None, "00007-scoped.md": None},
                         backlog={"00009-later.md": None})
    active = ["00007-scoped.md", "00009-later.md"]
    scope.write_scope(linked_project, reversed(active))
    before = selection_tree(linked_project)
    assert lifecycle.select_eligible(linked_project) == {
        "prd": "00007-scoped.md", "source": "wip", "skipped": [], "scope": active,
    }
    assert selection_tree(linked_project) == before
    (linked_project / PRD_ROOT / "wip" / "00007-scoped.md").unlink()
    before = selection_tree(linked_project)
    assert lifecycle.select_eligible(linked_project) == {
        "prd": "00009-later.md", "source": "backlog", "skipped": [], "scope": active,
    }
    assert selection_tree(linked_project) == before
    active = ["00001-absent.md", "00002-absent.md", "00006-absent.md", "00009-later.md"]
    scope.write_scope(linked_project, reversed(active))
    assert lifecycle.select_eligible(linked_project) == {
        "prd": "00009-later.md", "source": "backlog", "skipped": [], "scope": active,
    }
    assert selection_tree(linked_project) == before


def test_scoped_selection_keeps_wip_first_even_when_backlog_number_is_lower(
    linked_project: Path,
) -> None:
    selection_candidates(linked_project, wip={"00008-wip.md": "touch wip-gate"},
                         backlog={"00002-backlog.md": "touch backlog-gate"})
    scope.write_scope(linked_project, ["00002-backlog.md", "00008-wip.md"])
    before = selection_tree(linked_project)
    assert lifecycle.select_eligible(linked_project) == {
        "prd": "00008-wip.md", "source": "wip", "skipped": [],
        "scope": ["00002-backlog.md", "00008-wip.md"],
    }
    assert selection_tree(linked_project) == before


@pytest.mark.parametrize("bucket,expected", [
    ("wip", "00007-second.md"), ("backlog", "00007-second.md"),
])
def test_main_checkout_selection_unchanged(
    project: Path, bucket: str, expected: str,
) -> None:
    selection_candidates(project, **{bucket: {
        "00009-last.md": None, expected: None,
    }})
    before = selection_tree(project)
    assert lifecycle.select_eligible(project) == {
        "prd": expected, "source": bucket, "skipped": [], "scope": None,
    }
    assert selection_tree(project) == before
    assert not (project / ".git" / "autopilot-scope").exists()


@pytest.mark.parametrize("bucket", ["wip", "backlog"])
def test_main_checkout_honours_scope(project: Path, bucket: str) -> None:
    selection_candidates(project, **{bucket: {
        "00001-outside.md": None, "00006-allowed.md": None,
    }})
    scope.write_scope(project, ["00006-allowed.md"])
    assert lifecycle.select_eligible(project) == {
        "prd": "00006-allowed.md", "source": bucket,
        "skipped": [], "scope": ["00006-allowed.md"],
    }


@pytest.mark.parametrize("names", [
    ["00001-first.md", "00002-second.md"],
    ["00003-third.md", "00004-fourth.md", "00005-fifth.md"],
    ["00001-first.md", "00002-second.md", "00003-third.md", "00004-fourth.md"],
])
def test_unscoped_worktree_refuses_two_wip(
    linked_project: Path, names: list[str],
) -> None:
    selection_candidates(linked_project, wip=dict.fromkeys(names, "touch wip-gate"),
                         backlog={"00000-backlog.md": "touch backlog-gate"})
    (linked_project / ".autopilot").mkdir()
    state = linked_project / ".autopilot" / "state.json"
    state.write_bytes(b'{"keep": "existing state"}\n')
    before = selection_tree(linked_project)
    with pytest.raises(scope.ScopeRefusal) as caught:
        lifecycle.select_eligible(linked_project)
    assert str(caught.value) == (
        f"worktree {linked_project} has {len(names)} PRDs in wip/ and no autopilot "
        "scope; run: autopilot scope add <basename>"
    )
    assert selection_tree(linked_project) == before


@pytest.mark.parametrize("name", ["00005-own.md", "00011-another.md"])
def test_unscoped_worktree_single_wip_selected(linked_project: Path, name: str) -> None:
    selection_candidates(linked_project, wip={name: "touch wip-gate"},
                         backlog={"00001-backlog.md": "touch backlog-gate"})
    wip = linked_project / PRD_ROOT / "wip"
    (wip / "notes.md").write_text("# not selectable\n", encoding="utf-8")
    (wip / "00002-directory.md").mkdir()
    (wip / "00000-linked.md").symlink_to(wip / name)
    before = selection_tree(linked_project)
    assert lifecycle.select_eligible(linked_project) == {
        "prd": name, "source": "wip", "skipped": [], "scope": None,
    }
    assert selection_tree(linked_project) == before
    assert (wip / "00000-linked.md").is_symlink()


@pytest.mark.parametrize("backlog", [
    {}, {"00001-first.md": "touch first-gate", "00002-next.md": "touch second-gate"},
])
def test_unscoped_worktree_never_pulls_backlog(
    linked_project: Path, backlog: dict[str, str],
) -> None:
    selection_candidates(linked_project, backlog=backlog)
    before = selection_tree(linked_project)
    assert lifecycle.select_eligible(linked_project) == {
        "prd": None, "source": "drained", "skipped": [], "scope": None,
    }
    assert selection_tree(linked_project) == before


@pytest.mark.parametrize("has_live_entry", [False, True])
def test_scope_entry_in_done_is_ignored(project: Path, has_live_entry: bool) -> None:
    selection_candidates(project, done={"00001-done.md": None},
                         backlog={"00008-live.md": None, "00002-outside.md": None})
    active = ["00001-done.md", "00099-not-yet-created.md"]
    if has_live_entry:
        active.append("00008-live.md")
    scope.write_scope(project, reversed(active))
    before = selection_tree(project)
    assert lifecycle.select_eligible(project) == {
        "prd": "00008-live.md" if has_live_entry else None,
        "source": "backlog" if has_live_entry else "drained",
        "skipped": [], "scope": sorted(active),
    }
    assert selection_tree(project) == before


@pytest.mark.parametrize("linked", [False, True])
def test_empty_scope_file_drains(
    project: Path, linked_project: Path, linked: bool,
) -> None:
    root = linked_project if linked else project
    selection_candidates(root, wip={"00003-first.md": None, "00004-next.md": None},
                         backlog={"00001-backlog.md": "touch backlog-gate"})
    scope.write_scope(root, [])
    before = selection_tree(root)
    assert lifecycle.select_eligible(root) == {
        "prd": None, "source": "drained", "skipped": [], "scope": [],
    }
    assert selection_tree(root) == before


@pytest.mark.parametrize("linked", [False, True])
@pytest.mark.parametrize("exit_code", [1, 2, 7, 126, 127])
def test_scoped_selection_filters_before_eligibility_and_runs_scoped_gate_at_root(
    project: Path, linked_project: Path, tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch, linked: bool, exit_code: int,
) -> None:
    root = linked_project if linked else project
    rejected_command = f"touch rejected-gate; exit {exit_code}"
    selection_candidates(root, backlog={
        "00001-target-more.md": "touch outside-gate; exit 1",
        "00002-rejected.md": rejected_command,
        "00005-target.md": "test -f ready && touch selected-gate",
        "00009-later.md": "touch later-gate",
    })
    (root / "ready").write_bytes(b"ready\n")
    active = ["00009-later.md", "00005-target.md", "00002-rejected.md"]
    scope.write_scope(root, active)
    monkeypatch.chdir(tmp_path)
    result = lifecycle.select_eligible(root)
    assert (result["prd"], result["source"], result["scope"]) == (
        "00005-target.md", "backlog", sorted(active),
    )
    assert [{key: row[key] for key in ("prd", "command", "exit_code", "note")}
            for row in result["skipped"]] == [{
        "prd": "00002-rejected.md", "command": rejected_command,
        "exit_code": exit_code, "note": "",
    }]
    for row in result["skipped"]:
        assert row["at"].endswith("Z")
        at = datetime.fromisoformat(row["at"][:-1] + "+00:00")
        assert at.tzinfo is not None and at.utcoffset() == timedelta(0)
    assert (root / "rejected-gate").is_file() and (root / "selected-gate").is_file()
    assert not (root / "outside-gate").exists() and not (root / "later-gate").exists()
    assert not (tmp_path / "selected-gate").exists()
    assert not (root / ".autopilot").exists()
    assert sorted(path.name for path in (root / PRD_ROOT / "backlog").iterdir()) == [
        "00001-target-more.md", "00002-rejected.md", "00005-target.md", "00009-later.md",
    ]


@pytest.mark.parametrize("linked", [False, True])
def test_scoped_selection_preserves_eligibility_timeout_note(
    project: Path, linked_project: Path, monkeypatch: pytest.MonkeyPatch, linked: bool,
) -> None:
    root = linked_project if linked else project
    selection_candidates(root, backlog={"00002-rejected.md": "sleep 5"})
    scope.write_scope(root, ["00002-rejected.md"])
    monkeypatch.setattr(lifecycle, "evaluate", lambda command, root: (-1, "timeout"))
    before = selection_tree(root)
    result = lifecycle.select_eligible(root)
    assert (result["prd"], result["source"], result["scope"]) == (
        None, "drained", ["00002-rejected.md"],
    )
    assert [{key: row[key] for key in ("prd", "command", "exit_code", "note")}
            for row in result["skipped"]] == [{
        "prd": "00002-rejected.md", "command": "sleep 5",
        "exit_code": -1, "note": "timeout",
    }]
    assert selection_tree(root) == before


def test_scoped_selection_invalid_scope_fails_before_eligibility(project: Path) -> None:
    selection_candidates(project, backlog={"00001-first.md": "touch backlog-gate"})
    path = scope.scope_path(project)
    path.write_text("# invalid scope\n../00001-first.md\n", encoding="utf-8")
    before = selection_tree(project)
    with pytest.raises(scope.ScopeError) as caught:
        lifecycle.select_eligible(project)
    assert str(caught.value) == (
        f"autopilot scope file {path} line 2 is not a PRD file name: ../00001-first.md"
    )
    assert selection_tree(project) == before


def test_selection_git_inspection_failure_fails_closed(tmp_path: Path) -> None:
    selection_candidates(tmp_path, backlog={"00001-first.md": "touch backlog-gate"})
    before = selection_tree(tmp_path)
    with pytest.raises(scope.ScopeError):
        lifecycle.select_eligible(tmp_path)
    assert selection_tree(tmp_path) == before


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


@pytest.mark.parametrize("linked,explicit_root", [(False, False), (True, True)])
@pytest.mark.parametrize("names", [
    ["00005-own.md", "00005-own-more.md", "00009-A_b.c-2.md"],
    ["00000-first.md", "00003-next.md", "99999-last.md"],
])
def test_scope_command_add_remove_show(
    project: Path, linked_project: Path, tmp_path: Path, linked: bool,
    explicit_root: bool, names: list[str],
) -> None:
    root = linked_project if linked else project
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


def test_scope_command_remove_absent_scope_creates_deliberate_empty_scope(project: Path) -> None:
    path = project / ".git" / "autopilot-scope"
    assert_scope_command(run_scope_command(project, "remove", "00003-uncreated.md",
                                          "00005-another.md"), path, [])
    assert path.is_file() and path.read_bytes() == b""
    assert_scope_command(run_scope_command(project, "show"), path, [])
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
