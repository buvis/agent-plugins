"""Tree observation and code identity over bounded git: is the tree clean
outside the project-management store, and did only the store change between
two commits. Git reads only, never writes; every git call goes through
bounded.git or bounded.run, at the git toplevel for listings. On top of that,
the verification evidence: record() binds a caller's verification artifact
to the current code, accepted() decides whether a converged round completes."""

from __future__ import annotations

import copy
import hashlib
import importlib
import json
import os
import sys
import time
from collections.abc import Sequence
from pathlib import Path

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


# -- verification evidence -----------------------------------------------------------

ACTIVE_PHASES = ("build", "review")
ARTIFACT_LIMIT = 1024 * 1024
ARGV_ITEMS = 64
ARGV_ITEM_BYTES = 4096
ARGV_BYTES = 16384
TIMED_OUT_EXIT = 124
OUTPUT_CAPPED_EXIT = 125
_FLAGS = ("timed_out", "output_limit_exceeded", "head_moved", "reusable")


class VerificationRefused(Exception):
    """record() refused the evidence; rule is None when no PRD is active."""

    def __init__(self, rule: str | None) -> None:
        super().__init__(rule)
        self.rule = rule


def _scripts_verification():
    """The scripts/ verification helper, which shares this module's short name."""
    scripts = str(Path(__file__).resolve().parents[2] / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    return importlib.import_module("verification")


def _is_ref(ref: object) -> bool:
    return (isinstance(ref, dict) and set(ref) == {"path", "sha256"}
            and isinstance(ref["path"], str) and isinstance(ref["sha256"], str))


def _read_ref(repo_root: str, ref: dict, limit: int, deadline: float,
              budget: bounded.ReadBudget) -> bytes:
    """The bytes of a plain regular file inside repo_root that hash to ref's sha256."""
    try:
        data = bounded.read_bounded(repo_root, ref["path"], limit, deadline=deadline,
                                    budget=budget)
    except (OSError, ValueError) as error:
        raise VerificationRefused("invalid_artifact") from error
    if hashlib.sha256(data).hexdigest() != ref["sha256"]:
        raise VerificationRefused("artifact_bytes_mismatch")
    return data


def _argv_ok(argv: object) -> bool:
    if not isinstance(argv, list) or not 0 < len(argv) <= ARGV_ITEMS:
        return False
    if not all(isinstance(token, str) for token in argv):
        return False
    sizes = [len(token.encode("utf-8", "surrogatepass")) for token in argv]
    return max(sizes) <= ARGV_ITEM_BYTES and sum(sizes) <= ARGV_BYTES


def _valid_artifact(document: object, helper) -> bool:
    """Exact keys and types of a verification artifact, whatever its outcome."""
    if not isinstance(document, dict) or set(document) != helper._ARTIFACT_KEYS:
        return False
    summary, dirty = document["summary"], document["dirty_paths"]
    return (type(document["schema_version"]) is int and document["schema_version"] == 1
            and document["kind"] == helper.KIND
            and _argv_ok(document["argv"])
            and isinstance(document["head_sha"], str)
            and helper._SHA_RE.fullmatch(document["head_sha"]) is not None
            and (type(document["exit_code"]) is int or document["exit_code"] is None
                 and (document["timed_out"] is True
                      or document["output_limit_exceeded"] is True))
            and (summary is None or (isinstance(summary, dict)
                                     and set(summary) == helper._SUMMARY_KEYS
                                     and all(type(v) is int for v in summary.values())))
            and all(type(document[flag]) is bool for flag in _FLAGS)
            and isinstance(dirty, list) and all(isinstance(path, str) for path in dirty)
            and _is_ref(document["log"]))


def _load_artifact(payload: dict, repo_root: str, helper, deadline: float,
                   budget: bounded.ReadBudget) -> dict:
    """The artifact document payload names."""
    ref = payload.get("artifact") if isinstance(payload, dict) else None
    if not _is_ref(ref):
        raise VerificationRefused("invalid_artifact")
    data = _read_ref(repo_root, ref, ARTIFACT_LIMIT, deadline, budget)
    try:
        document = json.loads(data)
    except ValueError as error:
        raise VerificationRefused("invalid_artifact") from error
    if not _valid_artifact(document, helper):
        raise VerificationRefused("invalid_artifact")
    return document


def _current_code(document: dict, gate: list[str] | None, repo_root: str, helper,
                  deadline: float) -> tuple[str, str, bool]:
    """(ran_at, code identity, reused) when the run binds to the current code."""
    observed = observe_tree(repo_root, deadline=deadline)
    ran_at, code = document["head_sha"], observed["head"]
    reused = ran_at != code
    if not observed["clean"] or reused and not (
            gate is not None and helper._reusable_shape(document, gate)
            and store_only_between(repo_root, ran_at, code, deadline=deadline)):
        raise VerificationRefused("not_current_code")
    return ran_at, code, reused


def _run_outcome(document: dict, helper, repo_root: str, deadline: float,
                 budget: bounded.ReadBudget) -> tuple[str, int | None]:
    """(outcome, effective exit code) of the run the artifact reports; the log
    is read and hash-checked only for a run that could pass."""
    exit_code = document["exit_code"]
    if document["timed_out"] or document["output_limit_exceeded"]:
        outcome = "failed"
        exit_code = TIMED_OUT_EXIT if document["timed_out"] else OUTPUT_CAPPED_EXIT
    elif exit_code != 0:
        outcome = "failed"
    elif (document["reusable"] and helper._green_summary(document["summary"])
          and helper._parse_summary(_read_ref(repo_root, document["log"], helper.GATE_LOG_CAP,
                                              deadline, budget)) == document["summary"]):
        outcome = "passed"
    else:
        raise VerificationRefused("unproven_green")
    return outcome, exit_code


def record(workflow: dict, payload: dict, repo_root: str, *,
           deadline: float) -> tuple[dict, dict]:
    """(new workflow with one more verification row, result) for the artifact
    payload names, or VerificationRefused with the first rule it breaks. The
    input workflow is never changed. The first record sets work.gate_argv
    from the artifact and must have run at HEAD; a later one must run exactly
    that argv and may reuse a green run whose only later changes are in the store."""
    work = workflow["work"]
    if not work or work["phase"] not in ACTIVE_PHASES:
        raise VerificationRefused(None)
    helper = _scripts_verification()
    budget = bounded.ReadBudget()
    document = _load_artifact(payload, repo_root, helper, deadline, budget)
    if document["head_moved"] or document["dirty_paths"]:
        raise VerificationRefused("incomplete_run")
    gate, argv = work.get("gate_argv"), document["argv"]
    if gate is not None and argv != gate:
        raise VerificationRefused("gate_changed")
    ran_at, code, reused = _current_code(document, gate, repo_root, helper, deadline)
    outcome, exit_code = _run_outcome(document, helper, repo_root, deadline, budget)
    rows = workflow["verification"]
    row = {"code_identity": code, "ran_at": ran_at, "reused": reused, "argv": argv,
           "exit_code": exit_code, "raw_exit_code": document["exit_code"],
           "summary": document["summary"], "output_path": document["log"]["path"],
           "output_sha256": document["log"]["sha256"], "outcome": outcome,
           "proof": "caller-reported", "revision": len(rows)}
    escalated = outcome == "failed" and work["lane"] == "solo" and work["phase"] == "review"
    new = copy.deepcopy(workflow)
    new["work"]["gate_argv"] = argv
    new["verification"].append(row)
    return new, {"code_identity": code, "outcome": outcome, "reused": reused,
                 "escalated": escalated}


def current_row(workflow: dict) -> dict | None:
    """The newest verification row, None when there is none."""
    rows = workflow["verification"]
    return rows[-1] if rows else None


def verification_holds(workflow: dict, close: dict) -> str | None:
    """None while the verification a close bound still stands, else
    `verification_changed`. A close without a revision holds only while no
    row exists; one bound to revision R holds while the newest row is R, or
    is a later passed row at the close's head_sha."""
    newest, bound = current_row(workflow), close["verification_revision"]
    if bound is None:
        return None if newest is None else "verification_changed"
    if newest is not None and (newest["revision"] == bound or (
            newest["revision"] > bound and newest["outcome"] == "passed"
            and newest["code_identity"] == close["head_sha"])):
        return None
    return "verification_changed"


def accepted(workflow: dict, repo_root: str, *, deadline: float) -> str | None:
    """None when the current round completes, else the first rule that holds it back:
    not_converged, prd_changed, custody_pending, code_changed,
    verification_changed, builders_unsettled, session_conflict."""
    work, review = workflow["work"], workflow["review"]
    round_key = (review["generation"], review["cycle"], work["lane"])
    closes = [close for close in review["closes"]
              if (close["generation"], close["cycle"], close["lane"]) == round_key]
    if not closes or closes[-1]["outcome"] != "converged":
        return "not_converged"
    close = closes[-1]
    if close["prd_sha256"] != work["prd_sha256"]:
        return "prd_changed"
    if any(entry["prd"] == work["prd"] and entry["discharge"] is None
           for entry in workflow.get("custody", [])):
        return "custody_pending"
    if not same_code(repo_root, close["head_sha"], deadline=deadline):
        return "code_changed"
    rule = verification_holds(workflow, close)
    if rule is not None:
        return rule
    jobs = workflow["jobs"]
    if any(job["exit_fact"] is None for job in jobs):
        return "builders_unsettled"
    reviewers = set(review.get("reviewer_sessions", []))
    if any(job["exit_fact"]["native_session_id"] in reviewers for job in jobs
           if not job["spec"]["job_id"].startswith("review-")):
        return "session_conflict"
    return None
