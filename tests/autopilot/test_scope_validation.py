"""Requested scope names share one public validation contract."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from scope_test_helpers import CONTROLLER, git

sys.path.insert(0, str(CONTROLLER))

from autopilot_state import scope


VALID_NAMES = [
    "00000-first.md", "99999-last.md", "00005-A_b.c-2.md",
    "00005-own.md", "00005-own-more.md", "00005-OWN.md", "00001-_.-.md",
]
INVALID_NAMES = [
    "", "0005-own.md", "000005-own.md", "x00005-own.md", "00005-.md",
    "00005-own.md.bak", "folder/00005-own.md", "../00005-own.md",
    "folder\\00005-own.md", "00005-own.MD", "00005-bad name.md",
    " 00005-own.md", "00005-own.md ", "00005-own.md\n",
    "00005-café.md", "００００５-own.md",
]


@pytest.mark.parametrize("name", VALID_NAMES)
def test_validate_name_accepts_full_v1_basenames(name: str) -> None:
    assert scope.validate_name(name) is None


@pytest.mark.parametrize("name", INVALID_NAMES)
def test_validate_name_reports_the_exact_rejected_value(name: str) -> None:
    with pytest.raises(scope.ScopeError) as caught:
        scope.validate_name(name)
    assert str(caught.value) == f"invalid PRD file name: {name}"


@pytest.mark.parametrize("root_name", ["project root", "projéct two"])
@pytest.mark.parametrize("names", [
    [], ["00005-own.md", "00005-own-more.md", "00005-OWN.md"],
    ["99999-last.md", "00005-A_b.c-2.md", "00000-first.md"],
])
def test_write_scope_accepts_valid_lists_at_the_passed_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, root_name: str, names: list[str],
) -> None:
    root = tmp_path / root_name
    root.mkdir()
    git(root, "init", "--initial-branch=master")
    monkeypatch.chdir(tmp_path)
    path = root / ".git" / "autopilot-scope"
    assert scope.write_scope(root, names) == path
    assert path.is_file()
    assert path.read_bytes() == "".join(f"{name}\n" for name in sorted(names)).encode("utf-8")
    assert not (tmp_path / ".git" / "autopilot-scope").exists()


@pytest.mark.parametrize("invalid", INVALID_NAMES)
@pytest.mark.parametrize("position", [0, 1, 2])
@pytest.mark.parametrize("previous", [None, b"", b"# keep bytes\r\n00007-other.md\r\n"])
def test_write_scope_rejects_the_whole_list_without_creating_or_changing_scope(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, invalid: str,
    position: int, previous: bytes | None,
) -> None:
    root = tmp_path / "project root"
    root.mkdir()
    git(root, "init", "--initial-branch=master")
    monkeypatch.chdir(tmp_path)
    path = root / ".git" / "autopilot-scope"
    if previous is not None:
        path.write_bytes(previous)
    names = ["00005-own.md", "00009-last.md"]
    names.insert(position, invalid)
    with pytest.raises(scope.ScopeError) as caught:
        scope.write_scope(root, names)
    assert str(caught.value) == f"invalid PRD file name: {invalid}"
    assert path.read_bytes() == previous if previous is not None else not path.exists()
    assert not (tmp_path / ".git" / "autopilot-scope").exists()
