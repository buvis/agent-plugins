"""Tree observation and code identity over bounded git: is the tree clean
outside the project-management store, and did only the store change between
two commits. Git reads only, never writes; every git call goes through
bounded.git or bounded.run, at the git toplevel for listings."""

from __future__ import annotations

import os
import time
from collections.abc import Sequence

from . import bounded

# Toplevel-relative store roots of a project at the toplevel; a nested project
# prefixes them with `git rev-parse --show-prefix`. The first is STORE_PREFIX.
STORE_ROOTS = ("docs/dev/project-management", "docs/dev/tmp")
LINK_LIMIT = 1024
TARGET_LIMIT = 4096
# refused_shape(listing) without a deadline gets this many seconds.
DEFAULT_SECONDS = 60.0
_EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
_SEPARATOR = f"tree {_EMPTY_TREE}\n\n".encode()


class ShapeRefused(Exception):
    """The tree holds a shape this controller refuses instead of handling."""

    def __init__(self, rule: str) -> None:
        super().__init__(rule)
        self.rule = rule


def _git(cwd: str, *args: str, deadline: float) -> str:
    return bounded.git(cwd, *args, deadline=deadline).decode("utf-8", "surrogateescape")


def _run_git(cwd: str, *args: str, deadline: float,
             stdout_limit: int = bounded.STDOUT_LIMIT) -> tuple[int, bytes, bytes]:
    """bounded.run with bounded.git's overrides, for callers that need the exit code."""
    return bounded.run(["git", *bounded._GIT_OVERRIDES, *args], cwd, deadline=deadline,
                       stdout_limit=stdout_limit)


def _scope(repo_root: str, deadline: float) -> tuple[str, tuple[tuple[str, ...], ...]]:
    """(git toplevel, toplevel-relative store roots as path components)."""
    toplevel = _git(repo_root, "rev-parse", "--show-toplevel", deadline=deadline)
    prefix = _git(repo_root, "rev-parse", "--show-prefix", deadline=deadline)
    roots = tuple(tuple((prefix.removesuffix("\n") + root).split("/")) for root in STORE_ROOTS)
    return toplevel.removesuffix("\n"), roots


def _within(parts: tuple[str, ...], root: tuple[str, ...]) -> bool:
    """parts equals root or lies under it, compared by path components."""
    return parts[:len(root)] == root


def _resolve(toplevel: str, link: str, target: str) -> tuple[str, ...] | None:
    """Toplevel-relative components of target resolved against the link's
    directory; None when target is absolute, leaves the toplevel, or passes
    through a work-tree symlink (tracked or not) before its last component."""
    if target.startswith("/"):
        return None
    parts = link.split("/")[:-1]
    pieces = target.split("/")
    for index, piece in enumerate(pieces):
        if piece in ("", "."):
            continue
        if piece == "..":
            if not parts:
                return None
            parts.pop()
            continue
        parts.append(piece)
        if index < len(pieces) - 1 and os.path.islink(os.path.join(toplevel, *parts)):
            return None
    return tuple(parts)


def _read_targets(toplevel: str, blobs: list[str], deadline: float) -> list[str] | None:
    """Every blob's content from one git call, None when one holds a newline
    or more than TARGET_LIMIT bytes. bounded.run feeds no stdin, so this is
    `git show <empty tree> <blob>...`, not `git cat-file --batch`: show prints
    `tree <id>\\n\\n` for the empty tree, with a leading newline after the
    first, and each blob raw. With no newline in any blob, the split is exact."""
    argv = [arg for blob in blobs for arg in (_EMPTY_TREE, blob)]
    limit = len(blobs) * (TARGET_LIMIT + len(_SEPARATOR) + 1)
    code, out, err = _run_git(toplevel, "show", "--no-color", "--no-textconv", *argv,
                              deadline=deadline, stdout_limit=limit)
    if code != 0:
        raise bounded.GitError(f"git show exited {code}: "
                               f"{err.decode('utf-8', errors='replace').strip()}")
    if not out.startswith(_SEPARATOR):
        return None
    pieces = out[len(_SEPARATOR):].split(b"\n" + _SEPARATOR)
    if len(pieces) != len(blobs) or any(b"\n" in p or len(p) > TARGET_LIMIT for p in pieces):
        return None
    return [piece.decode("utf-8", "surrogateescape") for piece in pieces]


def refused_shape(listing: Sequence[tuple[str, int, str]], repo_root: str = ".", *,
                  deadline: float | None = None) -> str | None:
    """The first refusal over (toplevel-relative path, mode, object) entries
    of tracked files, None when the listing is supported:
    - `submodule_unsupported`: any gitlink (mode 160000) anywhere;
    - `store_link`: any mode-120000 entry under a store root, or whose
      target (at most TARGET_LIMIT bytes, all read in one git call) is
      absolute, or, resolved against the link's directory, passes through a
      work-tree symlink, leaves the toplevel, lies under a store root, or is
      a store root or a directory above one (the toplevel included), compared
      by path components. More than LINK_LIMIT symlinks is `store_link`.
    Store roots are those of the project at repo_root."""
    if deadline is None:
        deadline = time.monotonic() + DEFAULT_SECONDS
    if any(mode == 160000 for _path, mode, _blob in listing):
        return "submodule_unsupported"
    links = [(path, blob) for path, mode, blob in listing if mode == 120000]
    if not links:
        return None
    if len(links) > LINK_LIMIT:
        return "store_link"
    toplevel, roots = _scope(repo_root, deadline)
    if any(_within(tuple(path.split("/")), root) for path, _blob in links for root in roots):
        return "store_link"
    targets = _read_targets(toplevel, [blob for _path, blob in links], deadline)
    if targets is None:
        return "store_link"
    for (path, _blob), target in zip(links, targets, strict=True):
        resolved = _resolve(toplevel, path, target)
        if resolved is None or any(_within(resolved, root) or _within(root, resolved)
                                   for root in roots):
            return "store_link"
    return None


def observe_tree(repo_root: str, *, deadline: float) -> dict:
    """{"head": hex40, "tree": hex40, "clean": bool}, a port of
    dirty_tree._dirty_outside_store_paths over bounded git. Every listing runs
    at the git toplevel with toplevel-relative paths. Raises ShapeRefused when
    refused_shape(`git ls-files -s -z --full-name`) names a rule. clean = both:
    (1) every path of `git status --porcelain=1 -z --untracked-files=all`,
        rename and copy sources included, is under a store root;
    (2) no index entry outside the store roots has tag "S" or a lowercase tag
        in `git ls-files -v` (skip-worktree, assume-unchanged).
    A failing git call raises bounded.GitError, never reports clean."""
    head = _git(repo_root, "rev-parse", "--verify", "HEAD^{commit}", deadline=deadline).strip()
    tree = _git(repo_root, "rev-parse", "--verify", f"{head}^{{tree}}", deadline=deadline).strip()
    toplevel, roots = _scope(repo_root, deadline)
    entries = []
    for entry in _git(toplevel, "ls-files", "-v", "-s", "-z", "--full-name",
                      deadline=deadline).split("\0"):
        if entry:
            meta, path = entry.split("\t", 1)
            tag, mode, blob, _stage = meta.split()
            entries.append((tag, path, int(mode), blob))
    rule = refused_shape([(path, mode, blob) for _tag, path, mode, blob in entries], repo_root,
                         deadline=deadline)
    if rule is not None:
        raise ShapeRefused(rule)
    status = _git(toplevel, "status", "--porcelain=1", "-z", "--untracked-files=all",
                  deadline=deadline).split("\0")
    paths, index = [], 0
    while index < len(status) and status[index]:
        code, path = status[index][:2], status[index][3:]
        paths.append(path)
        if code[0] in "RC" or code[1] in "RC":
            index += 1
            paths.append(status[index])
        index += 1
    paths += [path for tag, path, _mode, _blob in entries if tag == "S" or tag.islower()]
    clean = all(any(_within(tuple(path.split("/")), root) for root in roots) for path in paths)
    return {"head": head, "tree": tree, "clean": clean}


def store_only_between(repo_root: str, old: str, new: str, *, deadline: float) -> bool:
    """`git merge-base --is-ancestor old new` exits 0 (so old == new passes,
    an unknown commit does not), and every path of `git diff --no-ext-diff
    --no-textconv --name-only --no-renames -z old new` is under the
    STORE_PREFIX store root. Raises ShapeRefused when refused_shape names a
    rule for the full tree of old or of new, even when old == new."""
    code, _out, _err = _run_git(repo_root, "merge-base", "--is-ancestor", old, new,
                                deadline=deadline)
    if code != 0:
        return False
    toplevel, roots = _scope(repo_root, deadline)
    for commit in (old, new):
        listing = []
        for entry in _git(toplevel, "ls-tree", "-r", "-z", "--full-tree", commit,
                          deadline=deadline).split("\0"):
            if entry:
                meta, path = entry.split("\t", 1)
                mode, _type, blob = meta.split()
                listing.append((path, int(mode), blob))
        rule = refused_shape(listing, repo_root, deadline=deadline)
        if rule is not None:
            raise ShapeRefused(rule)
    diff = _git(toplevel, "diff", "--no-ext-diff", "--no-textconv", "--name-only",
                "--no-renames", "-z", old, new, deadline=deadline)
    return all(_within(tuple(path.split("/")), roots[0]) for path in diff.split("\0") if path)


def same_code(repo_root: str, head: str, *, deadline: float, tree: str | None = None) -> bool:
    """observe_tree(...).clean and store_only_between(head, HEAD), and, when
    tree is given, it equals head's own tree (`rev-parse --verify head^{tree}`
    under GIT_NO_REPLACE_OBJECTS), so a recorded tree never overrides a
    product change and a mismatched one fails."""
    observed = observe_tree(repo_root, deadline=deadline)
    if not observed["clean"]:
        return False
    if not store_only_between(repo_root, head, observed["head"], deadline=deadline):
        return False
    return tree is None or _git(repo_root, "rev-parse", "--verify", f"{head}^{{tree}}",
                                deadline=deadline).strip() == tree
