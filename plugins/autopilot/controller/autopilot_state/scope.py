"""Per-worktree PRD scope files and candidate filtering."""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from collections.abc import Iterable
from pathlib import Path

_PRD_NAME = re.compile(r"[0-9]{5}-[A-Za-z0-9_.-]+\.md")
_SCOPE_LIMIT = 64 * 1024


class ScopeError(RuntimeError):
    """Git inspection or scope file access failed."""


class ScopeRefusal(ScopeError):
    """An unscoped linked worktree has ambiguous work in progress."""


def validate_name(name: str) -> None:
    """Reject a requested name unless it is a complete PRD basename."""
    if _PRD_NAME.fullmatch(name) is None:
        raise ScopeError(f"invalid PRD file name: {name}")


def _git_path(root: Path, *args: str) -> Path:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "rev-parse", *args],
            check=True, capture_output=True, text=True, timeout=30,
        )
        value = result.stdout.strip()
        if not value:
            raise ScopeError(f"cannot inspect autopilot scope in {root}: empty Git path")
        path = Path(value)
        return (path if path.is_absolute() else root / path).absolute()
    except (OSError, UnicodeError, subprocess.SubprocessError) as exc:
        raise ScopeError(f"cannot inspect autopilot scope in {root}: {exc}") from exc


def scope_path(root: Path) -> Path:
    return _git_path(root, "--git-path", "autopilot-scope")


def is_linked_worktree(root: Path) -> bool:
    try:
        return (
            _git_path(root, "--git-dir").resolve()
            != _git_path(root, "--git-common-dir").resolve()
        )
    except OSError as exc:
        raise ScopeError(f"cannot inspect autopilot scope in {root}: {exc}") from exc


def read_scope(root: Path) -> frozenset[str] | None:
    """Read exact PRD names, distinguishing an absent scope from an empty one."""
    path = scope_path(root)
    try:
        with path.open(encoding="utf-8", newline="") as source:
            content = source.read(_SCOPE_LIMIT + 1)
        if len(content) > _SCOPE_LIMIT:
            raise ScopeError(f"autopilot scope file {path} is larger than {_SCOPE_LIMIT} characters")
    except FileNotFoundError as exc:
        if path.is_symlink():
            raise ScopeError(f"cannot read autopilot scope file {path}: {exc}") from exc
        return None
    except (OSError, UnicodeError) as exc:
        raise ScopeError(f"cannot read autopilot scope file {path}: {exc}") from exc
    names = set()
    for line_number, line in enumerate(content.split("\n"), start=1):
        name = line.strip()
        if not name or name.startswith("#"):
            continue
        if _PRD_NAME.fullmatch(name) is None:
            raise ScopeError(
                f"autopilot scope file {path} line {line_number} "
                f"is not a PRD file name: {name}"
            )
        names.add(name)
    return frozenset(names)


def write_scope(root: Path, names: Iterable[str]) -> Path:
    """Atomically replace this checkout's scope with sorted, unique PRD names."""
    unique_names = set()
    for name in names:
        validate_name(name)
        unique_names.add(name)
    path = scope_path(root)
    temporary = None
    try:
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=path.parent,
                prefix=".autopilot-scope-", delete=False,
            ) as output:
                temporary = Path(output.name)
                output.writelines(f"{name}\n" for name in sorted(unique_names))
            os.replace(temporary, path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    except (OSError, UnicodeError) as exc:
        raise ScopeError(f"cannot write autopilot scope file {path}: {exc}") from exc
    return path


def filter_candidates(
    wip: list[str], backlog: list[str], scope: frozenset[str] | None, linked: bool,
) -> tuple[list[str], list[str]]:
    """Filter queues without changing their order or their input lists."""
    if scope is not None:
        return ([name for name in wip if name in scope],
                [name for name in backlog if name in scope])
    if linked:
        if len(wip) > 1:
            raise ScopeRefusal("unscoped linked worktree has multiple WIP PRDs")
        return list(wip), []
    return list(wip), list(backlog)
