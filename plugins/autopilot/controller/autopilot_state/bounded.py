"""Bounded child processes and bounded file reads under a caller's deadline."""

from __future__ import annotations

import os
import selectors
import signal
import stat
import subprocess
import time
from collections.abc import Sequence
from dataclasses import dataclass

STDOUT_LIMIT = 16 * 1024 * 1024
STDERR_LIMIT = 64 * 1024
READ_BUDGET = 256 * 1024 * 1024
PRD_LIMIT = 1024 * 1024
_CHUNK = 64 * 1024
# run() adds PATH and TMPDIR from the caller's environment at call time.
SAFE_ENV = {
    "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_NO_REPLACE_OBJECTS": "1", "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0",
}
_GIT_OVERRIDES = ("-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false",
                  "-c", "core.hooksPath=/dev/null", "-c", "diff.external=",
                  "-c", "diff.relative=false")


class BudgetError(RuntimeError):
    """A deadline, an output cap, or the read budget was exceeded, or a spawn failed."""


class GitError(RuntimeError):
    """git exited with a code outside the accepted ones."""


@dataclass
class ReadBudget:
    """Bytes read so far by one operation; refused once past READ_BUDGET."""

    spent: int = 0


def run(argv: Sequence[str], cwd: str, *, deadline: float,
        stdout_limit: int = STDOUT_LIMIT) -> tuple[int, bytes, bytes]:
    """Run argv in its own process group; kill the group past the deadline or stdout cap."""
    if time.monotonic() >= deadline:
        raise BudgetError(f"deadline passed before {argv[0]} started")
    env = {name: os.environ[name] for name in ("PATH", "TMPDIR") if name in os.environ}
    try:
        process = subprocess.Popen(list(argv), cwd=cwd, env=env | SAFE_ENV, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   start_new_session=True)
    except (OSError, subprocess.SubprocessError) as error:
        raise BudgetError(f"cannot start {argv[0]}: {error}") from error
    out, err = bytearray(), bytearray()
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ, out)
            selector.register(process.stderr, selectors.EVENT_READ, err)
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise BudgetError(f"{argv[0]} passed its deadline")
                for key, _ in selector.select(remaining):
                    chunk = os.read(key.fd, _CHUNK)
                    if not chunk:
                        selector.unregister(key.fileobj)
                    elif key.data is out:
                        out += chunk
                        if len(out) > stdout_limit:
                            raise BudgetError(f"{argv[0]} wrote more than {stdout_limit} bytes")
                    else:
                        err += chunk[:STDERR_LIMIT - len(err)]
        try:
            code = process.wait(timeout=max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired as error:
            raise BudgetError(f"{argv[0]} passed its deadline") from error
    except BaseException:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()
        raise
    finally:
        process.stdout.close()
        process.stderr.close()
    return code, bytes(out), bytes(err)


def git(repo_root: str, *args: str, deadline: float, ok: Sequence[int] = (0,)) -> bytes:
    """Run git in repo_root under run(); return stdout, or raise GitError with its stderr."""
    code, out, err = run(["git", *_GIT_OVERRIDES, *args], repo_root, deadline=deadline)
    if code not in ok:
        raise GitError(f"git {args[0] if args else ''} exited {code}: "
                       f"{err.decode('utf-8', errors='replace').strip()}")
    return out


def read_bounded(repo_root: str, rel: str, limit: int, *, deadline: float,
                 budget: ReadBudget) -> bytes:
    """Read a regular file under repo_root, following no symlink, of at most limit bytes."""
    if time.monotonic() >= deadline:
        raise BudgetError(f"deadline passed before reading {rel}")
    parts = rel.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ValueError(f"refusing to read {rel!r}: not a plain relative path")
    descriptor = os.open(repo_root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for index, part in enumerate(parts):
            last = index == len(parts) - 1
            flags = os.O_RDONLY | os.O_NOFOLLOW | (os.O_NONBLOCK if last else os.O_DIRECTORY)
            child = os.open(part, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise ValueError(f"refusing to read {rel!r}: not a regular file")
        chunks, total = [], 0
        while chunk := os.read(descriptor, min(_CHUNK, limit + 1 - total)):
            total += len(chunk)
            budget.spent += len(chunk)
            if total > limit:
                raise ValueError(f"{rel} is larger than {limit} bytes")
            if budget.spent > READ_BUDGET:
                raise BudgetError(f"reading {rel} passed the {READ_BUDGET} byte read budget")
            if time.monotonic() >= deadline:
                raise BudgetError(f"deadline passed while reading {rel}")
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(descriptor)
