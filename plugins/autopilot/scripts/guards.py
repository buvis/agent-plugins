"""Guard duties: nine checks, four relayed to the controller seam, five pure.

A stateful duty asks `seam.evaluate_guard` and relays its answer verbatim; it
holds no policy of its own and refuses when no seam is given. A pure duty
decides from its own named context keys alone, never sees a seam, and denies
when a required key is absent or mistyped. No generic `ok` flag has meaning.
"""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass
from enum import StrEnum
import posixpath
from pathlib import Path, PurePosixPath

import jobs
from jobs import ControllerSeam


class GuardDuty(StrEnum):
    DOCUMENT_LOCATION = "document_location"
    CUSTODY_PUSH = "custody_push"
    DELEGATION = "delegation"
    POST_HANDOFF = "post_handoff"
    DEPARTURE = "departure"
    CONTEXT_REINJECTION = "context_reinjection"
    STATE_INTEGRITY = "state_integrity"
    REVIEW_COMPLETENESS = "review_completeness"
    LIVE_JOB = "live_job"


@dataclass(frozen=True)
class GuardOutcome:
    duty: GuardDuty
    allowed: bool
    reason: str | None  # set when allowed is False
    stateful: bool  # True -> this call hit `seam`; False -> pure/artifact-only


def _malformed_verdict(duty: GuardDuty) -> GuardOutcome:
    return GuardOutcome(duty=duty, allowed=False, reason="malformed_controller_verdict", stateful=True)


def _relay(duty: GuardDuty, context: dict, seam: ControllerSeam) -> GuardOutcome:
    try:
        verdict = seam.evaluate_guard(duty.value, context)
    except Exception:
        return _malformed_verdict(duty)
    if not isinstance(verdict, dict) or set(verdict) != {"allowed", "reason"}:
        return _malformed_verdict(duty)
    allowed = verdict["allowed"]
    reason = verdict["reason"]
    if not isinstance(allowed, bool):
        return _malformed_verdict(duty)
    if reason is not None and not isinstance(reason, str):
        return _malformed_verdict(duty)
    if not allowed and not reason:
        return _malformed_verdict(duty)
    return GuardOutcome(duty=duty, allowed=allowed, reason=reason, stateful=True)


_LIFECYCLE_DIRS = ("backlog", "wip", "hold", "done")
_META_KEEPERS = frozenset(
    {
        "project-capsule.md",
        "decisions.md",
        "troubleshooting.md",
        "assumptions.md",
        "agoge-profile.md",
        "ecc-cursor",
        "upstream-cursor",
    }
)
_KNOWN_STORE_DIRS = frozenset(
    {
        "prds", "designs", "reviews", "plans", "autopilot", "meta", "discovery",
        "intake", "specs", "notes", "walkthroughs", "audit-results", "spikes",
    }
)  # fmt: skip
_STORE_SEGMENTS = ("docs", "dev", "project-management")
_PHASE_SKILLS = frozenset(
    {
        "autopilot:work",
        "autopilot:plan-tasks",
        "autopilot:design-solution",
        "autopilot:review-work-completion",
        "autopilot:run-autopilot",
        "git-ferry:catchup",
    }
)
_GUARDED_SKILL_PREFIX = "autopilot:"
_GUARDED_SKILL_EXACT = frozenset({"git-ferry:catchup"})


def _allow(duty: GuardDuty) -> GuardOutcome:
    return GuardOutcome(duty=duty, allowed=True, reason=None, stateful=False)


def _deny(duty: GuardDuty, detail: str) -> GuardOutcome:
    return GuardOutcome(duty=duty, allowed=False, reason=f"{duty.value}: {detail}", stateful=False)


def _is_type(value: object, kind: type) -> bool:
    # bool is an int subclass; an int key must not accept True/False.
    if kind is int:
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, kind)


def _missing_input(duty: GuardDuty, context: dict, required: dict) -> GuardOutcome | None:
    """Fail closed: deny naming the first required key that is absent or mistyped."""
    for key, kind in required.items():
        if key not in context or not _is_type(context[key], kind):
            return _deny(duty, f"missing or mistyped required input {key!r} ({kind.__name__})")
    return None


def _store_rel(parts: tuple[str, ...]) -> tuple[str, ...] | None:
    """Path parts below the first whole-segment docs/dev/project-management, or None."""
    n = len(_STORE_SEGMENTS)
    for i in range(len(parts) - n + 1):
        if parts[i : i + n] == _STORE_SEGMENTS:
            return parts[i + n :]
    return None


def _store_rel_allowed(rel: tuple[str, ...]) -> bool:
    if len(rel) < 2:
        return False
    top = rel[0]
    if top == "prds":
        return len(rel) >= 3 and rel[1] in _LIFECYCLE_DIRS
    if top == "meta":
        return len(rel) == 2 and rel[1] in _META_KEEPERS
    return top in _KNOWN_STORE_DIRS


def _store_dir_allowed(rel: tuple[str, ...]) -> bool:
    """Relaxed verdict for a command token that names a store directory
    itself, with no file segment to validate (`ls`, `rg`, `git add` on a
    directory, a `--` pathspec, or an `mv` destination ending in `/`)."""
    if not rel:
        return True  # the store root itself
    top = rel[0]
    if top == "prds":
        return len(rel) == 1 or rel[1] in _LIFECYCLE_DIRS
    if top == "meta":
        return len(rel) == 1
    return top in _KNOWN_STORE_DIRS


def _guard_custody_push(context: dict, seam: ControllerSeam) -> GuardOutcome:
    return _relay(GuardDuty.CUSTODY_PUSH, context, seam)


def _guard_state_integrity(context: dict, seam: ControllerSeam) -> GuardOutcome:
    return _relay(GuardDuty.STATE_INTEGRITY, context, seam)


def _guard_live_job(context: dict, seam: ControllerSeam) -> GuardOutcome:
    return _relay(GuardDuty.LIVE_JOB, context, seam)


def _guard_review_completeness(context: dict, seam: ControllerSeam) -> GuardOutcome:
    return _relay(GuardDuty.REVIEW_COMPLETENESS, context, seam)


def _normalize_rel(path: str, project_root: str | None) -> str | None:
    """Return a local path, or None for an absolute path outside a known repository."""
    if not isinstance(project_root, str) or not project_root:
        return path
    norm = posixpath.normpath(path)
    root = Path(posixpath.normpath(project_root))
    if root.is_absolute() and posixpath.isabs(norm) and not Path(norm).is_relative_to(root):
        for candidate in (root, *root.parents):
            if (candidate / ".git").exists():
                if not Path(norm).is_relative_to(candidate):
                    return None
                root = candidate
                break
    if norm == str(root):
        return ""
    prefix = str(root).rstrip("/") + "/"
    if norm.startswith(prefix):
        return norm[len(prefix):]
    return path


def _store_path_verdict(path: str) -> tuple[bool, str | None]:
    parts = PurePosixPath(posixpath.normpath(path)).parts
    if ".." in parts:
        return False, f"path climbs above its root and cannot be resolved: {path}"
    rel = _store_rel(parts)
    if rel is None:
        if parts and parts[0] in _LIFECYCLE_DIRS:
            return False, f"lifecycle directory outside the store: {path}"
        return True, None
    if _store_rel_allowed(rel):
        return True, None
    return False, f"path not allowed in the project-management store: {path}"


_REDIR_PREFIX = re.compile(r"^[0-9]*[<>&]+")
_ASSIGNMENT_TOKEN = re.compile(r"^(--?[A-Za-z0-9_-]+|[A-Za-z_][A-Za-z0-9_]*)=(.*)$")


def _clean_command_token(token: str) -> str:
    token = _REDIR_PREFIX.sub("", token)
    match = _ASSIGNMENT_TOKEN.match(token)
    if match:
        return match.group(2)
    return token


def _command_tokens(command: str) -> list[str]:
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        return list(lexer)
    except ValueError:
        return command.split()


def _guard_document_path(duty: GuardDuty, document_path: str, project_root: str | None) -> GuardOutcome:
    path = _normalize_rel(document_path, project_root)
    if path is None:
        return _allow(duty)
    allowed, reason = _store_path_verdict(path)
    if allowed:
        return _allow(duty)
    assert reason is not None
    return _deny(duty, reason)


def _existing_dir(path: str, project_root: str | None) -> bool:
    base = Path(project_root) if isinstance(project_root, str) and project_root else Path.cwd()
    return (base / path).is_dir()


def _guard_command_token(
    duty: GuardDuty, cleaned: str, project_root: str | None, write: bool
) -> GuardOutcome | None:
    normalized = _normalize_rel(cleaned, project_root)
    if normalized is None:
        return None
    # The document_path verdict first, so a store file it allows (including
    # an extensionless meta keeper such as meta/upstream-cursor) is allowed.
    allowed, reason = _store_path_verdict(normalized)
    if allowed:
        return None
    # Otherwise the token may name a store directory itself (ls, rg, git
    # add, a "--" pathspec, an mv destination). A trailing slash always
    # names a directory. Any other operand does so only when it is not a
    # redirect target and the directory exists: at a missing path, touch,
    # cp or mv would create a regular file.
    rel = _store_rel(PurePosixPath(posixpath.normpath(normalized)).parts)
    # An absolute operand is checked as written: _normalize_rel may have
    # rebased it on an ancestor git top-level, not on project_root.
    on_disk = cleaned if posixpath.isabs(cleaned) else normalized
    directory = cleaned.endswith("/") or (
        not write and _existing_dir(on_disk, project_root)
    )
    if rel is not None and directory and _store_dir_allowed(rel):
        return None
    assert reason is not None
    return _deny(duty, reason)


def _redirect_write(token: str) -> bool:
    match = _REDIR_PREFIX.match(token)
    return bool(match) and ">" in match.group()


def _guard_command(duty: GuardDuty, command: str, project_root: str | None) -> GuardOutcome:
    after_redirect = False
    for token in _command_tokens(command):
        cleaned = _clean_command_token(token)
        write = after_redirect or _redirect_write(token)
        after_redirect = _redirect_write(token) and not cleaned
        if "/" not in cleaned:
            continue
        outcome = _guard_command_token(duty, cleaned, project_root, write)
        if outcome is not None:
            return outcome
    return _allow(duty)


def _guard_document_location(context: dict) -> GuardOutcome:
    duty = GuardDuty.DOCUMENT_LOCATION
    has_path = "document_path" in context and _is_type(context["document_path"], str)
    has_command = "command" in context and _is_type(context["command"], str)
    if has_path == has_command:
        return _deny(
            duty,
            "missing or mistyped required input: exactly one of 'document_path', 'command' (str)",
        )
    if "project_root" in context and not _is_type(context["project_root"], str):
        return _deny(duty, "missing or mistyped required input 'project_root' (str)")
    project_root = context.get("project_root")

    if has_path:
        return _guard_document_path(duty, context["document_path"], project_root)
    return _guard_command(duty, context["command"], project_root)


def _guard_delegation(context: dict) -> GuardOutcome:
    duty = GuardDuty.DELEGATION
    refused = _missing_input(duty, context, {"dispatch_skill": str, "child_depth": int})
    if refused:
        return refused
    if context["child_depth"] >= jobs.MAX_CHILD_DEPTH:
        return _deny(duty, "recursion_depth")
    skill = context["dispatch_skill"]
    if skill in _PHASE_SKILLS:
        return _deny(duty, f"whole phase skill must not be dispatched: {skill}")
    return _allow(duty)


def _guard_post_handoff(context: dict) -> GuardOutcome:
    duty = GuardDuty.POST_HANDOFF
    refused = _missing_input(duty, context, {"requested_skill": str, "leave_recorded": bool})
    if refused:
        return refused
    skill = context["requested_skill"]
    guarded = skill.startswith(_GUARDED_SKILL_PREFIX) or skill in _GUARDED_SKILL_EXACT
    if not (context["leave_recorded"] and guarded):
        return _allow(duty)
    # Diverges from the source hook, which lets a malformed marker pass because
    # prose backs it up. Here no prose backs it, so with one session key missing
    # we cannot show the leave row is another session's and we refuse.
    sessions = [context.get("session"), context.get("leave_session")]
    if all(isinstance(s, str) and s.strip() for s in sessions) and sessions[0] != sessions[1]:
        return _allow(duty)
    return _deny(duty, f"skill requested after the leave row: {skill}")


def _guard_departure(context: dict) -> GuardOutcome:
    duty = GuardDuty.DEPARTURE
    refused = _missing_input(
        duty, context, {"leave_row_written": bool, "last_store_write_at": int, "leave_row_at": int}
    )
    if refused:
        return refused
    if not context["leave_row_written"]:
        return _deny(duty, "no leave row was written")
    if context["last_store_write_at"] > context["leave_row_at"]:
        return _deny(duty, "a store write landed after the leave row")
    return _allow(duty)


def _guard_context_reinjection(context: dict) -> GuardOutcome:
    duty = GuardDuty.CONTEXT_REINJECTION
    refused = _missing_input(
        duty, context, {"contract_card_present": bool, "contract_card_body": str}
    )
    if refused:
        return refused
    if not context["contract_card_present"]:
        return _deny(duty, "contract card is not present")
    if not context["contract_card_body"].strip():
        return _deny(duty, "contract card body is blank")
    return _allow(duty)


_STATEFUL = {
    GuardDuty.CUSTODY_PUSH: _guard_custody_push,
    GuardDuty.STATE_INTEGRITY: _guard_state_integrity,
    GuardDuty.LIVE_JOB: _guard_live_job,
    GuardDuty.REVIEW_COMPLETENESS: _guard_review_completeness,
}

_PURE = {
    GuardDuty.DOCUMENT_LOCATION: _guard_document_location,
    GuardDuty.DELEGATION: _guard_delegation,
    GuardDuty.POST_HANDOFF: _guard_post_handoff,
    GuardDuty.DEPARTURE: _guard_departure,
    GuardDuty.CONTEXT_REINJECTION: _guard_context_reinjection,
}


_SEGMENT_SPLIT = re.compile(r"\n|&&|\|\||[;|&]")
# Leading commands that print their arguments instead of running them.
_NON_WRAPPERS = frozenset({"echo", "printf"})
_SKIP_KEYWORDS = frozenset({"if", "then", "else", "elif", "fi", "do", "done", "while", "until"})
_BRACKET_CHARS = re.compile(r"[(){}!]")
_ASSIGNMENT_WORD = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_INDIRECT_MARKERS = ("$(", "`", "eval", "sh -c", "bash -c", "zsh -c", "xargs", "<<")
# A login/interactive shell invocation (`bash -lc`, `sh -lc`, ...): the `-c`
# flag may carry other letters first (`-lc`, `-xc`), so a literal "sh -c"
# marker alone misses it.
_SHELL_DASH_C_FLAG = re.compile(r"\b(?:bash|sh|zsh|dash|ksh)\s+-\w*c\b")
_WORD_GIT = re.compile(r"\bgit\b")
_WORD_PUSH = re.compile(r"\bpush\b")
# The source hook's (claude-autopilot e960ef1, guard_push_on_critical.py)
# grammar sets: reserved words, wrappers whose -flag may hide the real
# executable, executables that can run a push the parser cannot see, and
# the separators and redirections of its quote-aware splitter.
_RESERVED = frozenset({
    "{", "}", "!", "if", "then", "else", "elif", "while", "until", "do", "fi",
    "done", "esac", "in",
})
_HIDING_WRAPPERS = frozenset({"command", "env", "exec", "nohup", "sudo", "nice", "time"})
_PUSH_CAPABLE = frozenset({
    "sh", "bash", "zsh", "dash", "ksh", "eval", "xargs", "timeout", "ssh",
    "script", "watch", "find", "parallel", "make",
})
_QUOTE_CHARS = str.maketrans("", "", "'\"\\")
_TWO_CHAR_SEPARATORS = ("&&", "||", "|&")
_ONE_CHAR_SEPARATORS = frozenset("\n;|&()")
_REDIRECT_OPERATOR = re.compile(r"[0-9]*[<>]{1,2}(&([0-9-]*))?")
_ATTACHED_REDIRECT = re.compile(r"[0-9]*[<>]{1,2}\S+|&>\S*")


def _quote_end(command: str, start: int) -> int | None:
    """Index of the quote closing the one at `start`, or None if unterminated."""
    if command[start] == "'":
        end = command.find("'", start + 1)
        return None if end < 0 else end
    i = start + 1
    while i < len(command):
        if command[i] == "\\":
            i += 2
        elif command[i] == '"':
            return i
        else:
            i += 1
    return None


def _is_separator(command: str, i: int) -> int:
    """Length of the unquoted separator starting at i, or 0. A `&` that is
    part of a redirect (`>&`, `<&`, `&>`) is not a separator."""
    if command[i : i + 2] in _TWO_CHAR_SEPARATORS:
        return 2
    ch = command[i]
    if ch not in _ONE_CHAR_SEPARATORS:
        return 0
    if ch == "&" and (command[i - 1 : i] in ("<", ">") or command[i + 1 : i + 2] == ">"):
        return 0
    return 1


def _split_segments(command: str) -> list[str] | None:
    """The source `split_simple_commands`: split outside quotes at newline,
    `;`, `|`, `||`, `|&`, `&&`, `(`, `)` and a lone `&`; an unquoted `#` at a
    word start opens a comment. None on an unterminated quote or a trailing
    lone backslash."""
    pieces: list[str] = []
    buf: list[str] = []
    boundary = True
    i, n = 0, len(command)
    while i < n:
        ch = command[i]
        if ch == "\\":
            if i + 1 >= n:
                return None
            buf.append(command[i : i + 2])
            boundary, i = False, i + 2
            continue
        if ch in "'\"":
            end = _quote_end(command, i)
            if end is None:
                return None
            buf.append(command[i : end + 1])
            boundary, i = False, end + 1
            continue
        if ch == "#" and boundary:
            newline = command.find("\n", i)
            i = n if newline < 0 else newline
            continue
        width = _is_separator(command, i)
        if width:
            pieces.append("".join(buf))
            buf, boundary, i = [], True, i + width
            continue
        buf.append(ch)
        boundary, i = ch in " \t", i + 1
    pieces.append("".join(buf))
    return pieces


def _strip_redirects(words: list[str]) -> list[str]:
    """Drop redirection operators and their operands from a word list."""
    kept: list[str] = []
    skip = False
    for word in words:
        if skip:
            skip = False
            continue
        operator = _REDIRECT_OPERATOR.fullmatch(word)
        if operator:
            skip = not operator.group(2)  # `2>&1` names its operand, `>` does not
            continue
        if _ATTACHED_REDIRECT.fullmatch(word):
            continue
        kept.append(word)
    return kept


def _unwrap(words: list[str]) -> tuple[list[str], bool]:
    """Drop redirections, then leading reserved words, NAME=value
    assignments and wrappers with their -flags. Returns the remaining words
    and whether a wrapper consumed a -flag, which may hide the executable."""
    rest = _strip_redirects(words)
    hidden = False
    while rest:
        if rest[0] in _RESERVED or _ASSIGNMENT_WORD.match(rest[0]):
            rest = rest[1:]
        elif PurePosixPath(rest[0]).name in _HIDING_WRAPPERS:
            rest = rest[1:]
            while rest and rest[0].startswith("-"):
                hidden = True
                rest = rest[1:]
        else:
            break
    return rest, hidden


def _needs_expansion(word: str) -> bool:
    return "$" in word or "`" in word


def _is_push_like(segment: str) -> bool:
    """The source `is_push_like`: the quote-stripped segment holds `push`
    and could run a push the parser cannot see: a command substitution, a
    wrapper -flag that may hide the executable, an expanded or push-capable
    executable, or a git call needing expansion. An ordinary command with
    push in an argument (`pytest -k push`, `rg "git push"`) is not a push."""
    if "push" not in segment.translate(_QUOTE_CHARS):
        return False
    try:
        words = shlex.split(segment)
    except ValueError:
        words = segment.split()
    if any("$(" in word or "`" in word for word in words):
        return True
    rest, hidden = _unwrap(words)
    if hidden:
        return True
    if not rest:
        return False
    exe = PurePosixPath(rest[0]).name
    if _needs_expansion(rest[0]) or exe in _PUSH_CAPABLE:
        return True
    return exe == "git" and any(_needs_expansion(word) for word in rest[1:])


def _segment_names_git_push(segment: str) -> bool:
    """True if `segment`, tokenized and with leading assignments/keywords
    skipped, names `git` followed later by a `push` token - unless the
    leading command only prints its arguments (`echo git push`)."""
    cleaned = _BRACKET_CHARS.sub(" ", segment)
    lexer = shlex.shlex(cleaned, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""  # a `#` inside a word is not a comment
    try:
        tokens = list(lexer)
    except ValueError:
        tokens = cleaned.split()
    i = 0
    while i < len(tokens) and (
        _ASSIGNMENT_WORD.match(tokens[i]) or tokens[i] in _SKIP_KEYWORDS
    ):
        i += 1
    if i < len(tokens) and PurePosixPath(tokens[i]).name in _NON_WRAPPERS:
        return False
    return any(
        PurePosixPath(tokens[j]).name == "git" and "push" in tokens[j + 1 :]
        for j in range(i, len(tokens))
    )


def is_git_push(command: str) -> bool:
    """Conservative superset of the git-push grammar (§7): a false positive
    only costs a seam consultation, so ambiguous forms fail closed to True.
    Grouping/negation punctuation is stripped before tokenizing (`shlex`
    handles quoting, including a quoted value split across what `.split()`
    would see as two words), and redirection operators become their own
    tokens, so `git push>log` still names `push`. The set of wrapper
    commands is open-ended (`sudo`, `doas`, `flock`, ...), so no list of them
    is kept: any segment holding a `git` token with a later `push` token is
    a push, unless its leading command only prints its arguments
    (`echo git push`). Segments split outside quotes only, so a separator
    inside a quoted commit message starts no command, and every segment
    the source `is_push_like` reports is a push here too."""
    # A shell line continuation (a trailing backslash before a newline) is not
    # a segment boundary and may split a single word in two: splice it out
    # entirely (not into a space), so "git pu\\\nsh" rejoins as "git push"
    # instead of becoming the separate words "pu" and "sh".
    command = re.sub(r"\\\r?\n", "", command)
    segments = _split_segments(command)
    if segments is None:  # malformed quoting: fall back to the plain split
        segments = _SEGMENT_SPLIT.split(command)
    # A command substitution's own parens are split apart as segment
    # boundaries above, so a `$(...)` or backtick substitution is caught
    # here against the whole command instead, before the per-segment scan.
    if ("$(" in command or "`" in command) and _WORD_PUSH.search(command.translate(_QUOTE_CHARS)):
        return True
    for segment in segments:
        if _is_push_like(segment) or _segment_names_git_push(segment):
            return True
    if (
        (any(marker in command for marker in _INDIRECT_MARKERS) or _SHELL_DASH_C_FLAG.search(command))
        and _WORD_GIT.search(command)
        and _WORD_PUSH.search(command)
    ):
        return True
    return False


def run_guard(duty: GuardDuty, context: dict, *, seam: ControllerSeam | None) -> GuardOutcome:
    """Dispatch to the duty's guard; a non-member duty raises ValueError."""
    duty = GuardDuty(duty)
    if duty in _PURE:
        return _PURE[duty](context)
    if seam is None:
        return GuardOutcome(
            duty=duty, allowed=False, reason="missing_controller_seam", stateful=True
        )
    return _STATEFUL[duty](context, seam)
