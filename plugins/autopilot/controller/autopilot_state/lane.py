"""Code lane: which effort lane a PRD takes (solo, fast-track or full), the
lane floor, the post-start diff escalation signal, and solo escalation.

Ported from the frozen `buvis/claude-autopilot` pin e960ef1: `cli/lane.py`
(named_paths, is_hook_path, is_production_path, securityish,
security_triggered, plan_cards, classify) and `cli/lane_check.py`
(diff_signal, here over bounded git). Pure except diff_signal, which reads git.
"""

from __future__ import annotations

import posixpath
import re
from fnmatch import fnmatchcase

from . import bounded
from .policy import REWORK_CAP_MAX
from .verification import STORE_ROOTS

LANES = ("solo", "fast-track", "full")
LANE_ORDER = {"solo": 0, "fast-track": 1, "full": 2}
SOLO_SIGNALS = ("unnamed_path", "security_diff", "check_failed",
                "critical_finding", "high_unresolved", "suite_red",
                "review_failed")
CARD_MAX_FILES = 12
CARD_MAX_GOAL_LINES = 40

SECURITY_RE = re.compile(
    r"(?<![a-z0-9])(?:(?:exec|eval|auth|token|password|secret|sql|crypto|hash"
    r"|credential|session|cookie|csrf|xss|jwt|sanitize|injection|privilege)s?"
    r"(?![a-z0-9])|authenticat|authoriz|permission|login|forbidden|acl)",
)
_CAMEL_SPLIT = re.compile(r"([a-z0-9])([A-Z])")

_DOC_SUFFIXES = (".md", ".txt", ".rst")
_HOOK_BASENAMES = ("hooks.json",)

_TREE_HEADING = "### Repository Structure"
_TREE_COLUMNS = ("├── ", "└── ", "│   ", "    ")
_LOCATION_LINE = re.compile(r"^\s*-\s+\*\*Location\*\*:")
_BACKTICK_SPAN = re.compile(r"`([^`]+)`")
_LINE_SUFFIX = re.compile(r":\d+(?:-\d+)?$")
_PATH_SHAPE = re.compile(r"^[\w./*-]+$")

_TASK_ITEM = re.compile(r"^- \[[ x]\] ")
_TASK_CONTINUATION = re.compile(r"^ {2,}\S")
_PHASE_HEADING = re.compile(r"^### Phase \d+:")
_PHASE_PARENTS = ("## Tasks", "## Implementation Phases")
_PROBLEM_HEADINGS = ("### Problem Statement", "## Problem")

# Copied verbatim from buvis/claude-autopilot pin e960ef1, skills/work/scripts,
# work_routing's is_test_path; this module does not use that frozen repo at runtime.
_TEST_DIR_SEGMENTS = frozenset({
    "test", "tests", "__tests__", "spec", "specs", "fixtures",
    "__fixtures__", "__snapshots__", "testdata",
})
_JS_TEST_EXTENSIONS = ("js", "jsx", "ts", "tsx", "mjs", "cjs")
_TEST_BASENAME_GLOBS = (
    "conftest.py", "test_*.py", "*_test.py", "*_test.go", "*_spec.rb",
    "*Test.java", "*Tests.java", "test_*.sh", "*_test.sh",
    *(f"*.test.{ext}" for ext in _JS_TEST_EXTENSIONS),
    *(f"*.spec.{ext}" for ext in _JS_TEST_EXTENSIONS),
)


def is_test_path(path: str) -> bool:
    """Ported from work_routing.is_test_path (pin e960ef1): directory
    segments and basenames match exactly and case-sensitively."""
    segments = path.split("/")
    if any(segment in _TEST_DIR_SEGMENTS for segment in segments[:-1]):
        return True
    return any(fnmatchcase(segments[-1], glob) for glob in _TEST_BASENAME_GLOBS)


# Copied verbatim from buvis/claude-autopilot pin e960ef1, skills/plan-tasks/scripts,
# classify_tier's is_packaging_path; this module does not use that frozen repo at runtime.
_PACKAGING_BASENAMES = frozenset({
    "plugin.json", "marketplace.json", "package.json", "package-lock.json",
    "pnpm-lock.yaml", "yarn.lock", "pyproject.toml", "uv.lock", "poetry.lock",
    "setup.py", "setup.cfg", "MANIFEST.in", "Pipfile", "Pipfile.lock",
    "Cargo.toml", "Cargo.lock", "go.mod", "go.sum", "mise.toml",
    ".mise.toml", ".tool-versions",
})
_PACKAGING_BASENAME_GLOB = "requirements*.txt"


def is_packaging_path(path: str) -> bool:
    """Ported from classify_tier.is_packaging_path (pin e960ef1)."""
    segments = path.split("/")
    if ".claude-plugin" in segments:
        return True
    return segments[-1] in _PACKAGING_BASENAMES or fnmatchcase(
        segments[-1], _PACKAGING_BASENAME_GLOB)


def _candidate(raw: str) -> str | None:
    """`raw` as a named path, or None when it does not look like one: a
    trailing `:N` / `:N-M` citation is stripped first, then the text must be
    path-shaped and hold a `.` or a `/`."""
    text = _LINE_SUFFIX.sub("", raw.strip())
    if text.endswith("/"):
        return None
    if not _PATH_SHAPE.fullmatch(text) or not ("." in text or "/" in text):
        return None
    return text


def _tree_block(lines: list[str]) -> tuple[int, list[str]] | None:
    """(first line index, fence body) of the first fenced block after the
    `### Repository Structure` heading, or None when there is none."""
    start = next((i for i, line in enumerate(lines) if line.startswith(_TREE_HEADING)), None)
    if start is None:
        return None
    for i in range(start + 1, len(lines)):
        if lines[i].startswith("#"):
            return None
        if lines[i].startswith("```"):
            body = lines[i + 1:]
            end = next((j for j, line in enumerate(body) if line.startswith("```")), len(body))
            return i + 1, body[:end]
    return None


def _tree_siblings(name: str) -> list[str]:
    """One tree line's entries: a line holding `, ` splits into siblings, and
    a sibling without a `/` takes the directory of the item before it."""
    if ", " not in name:
        return [name]
    out: list[str] = []
    for part in (p.strip() for p in name.split(", ")):
        if not part:
            continue
        if "/" not in part and out:
            part = posixpath.join(posixpath.dirname(out[-1]), part)
        out.append(part)
    return out


def _tree_paths(block: list[str]) -> list[str]:
    """Full paths of the file entries in the ASCII tree, in line order. A
    glyph line's depth is its count of 4-character columns and it belongs to
    the nearest preceding directory at a lesser depth; a name ending in `/`
    is a directory and is never a named path."""
    paths: list[str] = []
    stack: list[tuple[int, str]] = []
    for raw in block:
        name = raw.split(" #", 1)[0].rstrip()
        depth = 0
        while name[:4] in _TREE_COLUMNS:
            depth += 1
            name = name[4:]
        if not name.strip():
            continue
        while stack and stack[-1][0] >= depth:
            stack.pop()
        parent = stack[-1][1] if stack else ""
        for entry in _tree_siblings(name.strip()):
            path = posixpath.join(parent, entry) if parent else entry
            if path.endswith("/"):
                stack.append((depth, path.rstrip("/")))
            else:
                paths.append(path)
    return paths


def named_paths(text: str) -> tuple[str, ...]:
    """The repo-relative paths the PRD names, first-appearance order,
    deduplicated: the Repository Structure tree's file entries and every
    backticked span on a `- **Location**:` line, each passed through
    `_candidate`."""
    lines = text.splitlines()
    found: list[tuple[int, str]] = []
    tree = _tree_block(lines)
    if tree is not None:
        first, block = tree
        found += [(first, path) for path in _tree_paths(block)]
    for index, line in enumerate(lines):
        if _LOCATION_LINE.match(line):
            found += [(index, span) for span in _BACKTICK_SPAN.findall(line)]
    out: list[str] = []
    for _index, raw in sorted(found, key=lambda pair: pair[0]):
        path = _candidate(raw)
        if path is not None and path not in out:
            out.append(path)
    return tuple(out)


def is_hook_path(path: str) -> bool:
    """A hook: any `hooks` directory segment, basename `hooks.json`, or a
    basename matching `*_hook.py`."""
    segments = path.split("/")
    if "hooks" in segments[:-1]:
        return True
    basename = segments[-1]
    return basename in _HOOK_BASENAMES or basename.endswith("_hook.py")


def is_production_path(path: str) -> bool:
    """Not a test path, not a doc (`.md`, `.txt`, `.rst`), not packaging."""
    if is_test_path(path) or is_packaging_path(path):
        return False
    return not path.lower().endswith(_DOC_SUFFIXES)


def securityish(text: str) -> bool:
    """Split camelCase so `authToken` yields both words, lowercase, search."""
    return SECURITY_RE.search(_CAMEL_SPLIT.sub(r"\1 \2", str(text)).lower()) is not None


def _is_dash_header(line: str | None) -> bool:
    return line is not None and re.match(r"^---(?:\s|$)", line) is not None


def _is_plus_header(line: str | None) -> bool:
    return line is not None and re.match(r"^\+\+\+(?:\s|$)", line) is not None


def security_triggered(diff: str, changed_files) -> bool:
    """A security-ish changed path fires; a `---`/`+++` file header is
    skipped only as an adjacent pair; every other added or removed line is
    tested with `securityish`. Lines under a doc file (_DOC_SUFFIXES) are
    prose and never fire; only their path can."""
    for path in changed_files or ():
        if securityish(path):
            return True
    lines = str(diff or "").split("\n")
    current = None
    for index, line in enumerate(lines):
        before = lines[index - 1] if index > 0 else None
        after = lines[index + 1] if index + 1 < len(lines) else None
        is_header = (_is_dash_header(line) and _is_plus_header(after)) or (
            _is_plus_header(line) and _is_dash_header(before))
        if _is_plus_header(line):
            current = line[4:].strip()
            if current.startswith("b/"):
                current = current[2:]
        if is_header:
            continue
        if ((line.startswith("+") or line.startswith("-"))
                and (current is None or not current.lower().endswith(_DOC_SUFFIXES))
                and securityish(line)):
            return True
    return False


def _task_items(lines: list[str]) -> list[str]:
    """Task-item lines, each joined with its indented continuation lines and
    whitespace-collapsed into one line."""
    items: list[str] = []
    open_item = False
    for line in lines:
        if _TASK_ITEM.match(line):
            items.append(" ".join(line.split()))
            open_item = True
        elif open_item and _TASK_CONTINUATION.match(line):
            items[-1] = " ".join((items[-1] + " " + line).split())
        else:
            open_item = False
    return items


def _problem_lines(lines: list[str]) -> list[str]:
    """Non-blank body lines of the `## Problem` / `### Problem Statement` section."""
    out: list[str] = []
    inside = False
    for line in lines:
        if line.startswith("#"):
            inside = line.strip() in _PROBLEM_HEADINGS
        elif inside and line.strip():
            out.append(line.strip())
    return out


def _phase_items(lines: list[str]) -> list[list[str]]:
    """Task items of each `### Phase N:` directly under a `## Tasks` or
    `## Implementation Phases` heading, up to the next `### `/`## ` heading."""
    phases: list[list[str]] = []
    parent = None
    current: list[str] | None = None
    for line in lines:
        if line.startswith("## "):
            parent, current = line.strip(), None
        elif line.startswith("### "):
            current = None
            if parent in _PHASE_PARENTS and _PHASE_HEADING.match(line):
                current = []
                phases.append(current)
        elif current is not None:
            current.append(line)
    return [_task_items(body) for body in phases]


def plan_cards(text: str) -> list[dict]:
    """One card when the whole PRD fits (<= 12 named paths, <= 40 goal lines),
    two when exactly two phases each fit, else []. A card is
    {"files": tuple, "goal": tuple}."""
    paths = named_paths(text)
    if not paths or any("*" in path for path in paths):
        return []
    lines = text.splitlines()
    problem = _problem_lines(lines)
    goal = problem + _task_items(lines)
    if len(paths) <= CARD_MAX_FILES and len(goal) <= CARD_MAX_GOAL_LINES:
        return [{"files": paths, "goal": tuple(goal)}]
    phases = _phase_items(lines)
    if len(phases) != 2:
        return []
    texts = [" ".join(items) for items in phases]
    unclaimed = {path for path in paths
                 if not any(posixpath.basename(path) in task for task in texts)}
    cards = []
    for items, task in zip(phases, texts):
        files = tuple(path for path in paths
                      if path in unclaimed or posixpath.basename(path) in task)
        phase_goal = problem + items
        if len(files) > CARD_MAX_FILES or len(phase_goal) > CARD_MAX_GOAL_LINES:
            return []
        cards.append({"files": files, "goal": tuple(phase_goal)})
    return cards


def _frontmatter(text: str) -> dict[str, str]:
    """Flat `key: value` declarations of a leading `---` fenced block."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    out: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return out
        key, sep, value = line.partition(":")
        if sep:
            out[key.strip()] = value.strip()
    return {}


def classify(text: str, prd_stem: str) -> dict:
    """The source ordered rules, first match wins, failing toward full; then
    a fast-track without exactly one card becomes full ("uncardable" for
    none, "multi_card" for two). `cards` is the design's list of card refs,
    `[f"{prd_stem}#card-{i}" for i in 1..len(plan_cards(text))]`."""
    declared = _frontmatter(text)
    paths = named_paths(text)
    cards = len(plan_cards(text))
    if declared.get("lane") in LANES:
        lane, reason = declared["lane"], "override"
    elif any(is_hook_path(path) for path in paths):
        lane, reason = "full", "hook"
    elif any(securityish(path) for path in paths):
        lane, reason = "full", "security_path"
    elif not paths:
        lane, reason = "full", "unparsed"
    elif declared.get("design") != "skip":
        lane, reason = "full", "design"
    elif not any(is_production_path(path) for path in paths):
        lane, reason = "solo", "no_production_code"
    else:
        lane, reason = "fast-track", "card_sized"
    if lane == "fast-track" and cards != 1:
        lane, reason = "full", "uncardable" if cards == 0 else "multi_card"
    return {"lane": lane, "reason": reason, "named_paths": paths,
            "cards": [f"{prd_stem}#card-{index}" for index in range(1, cards + 1)]}


def floor(work: dict) -> str:
    """"full" once work.lane_escalated is set, else the code lane."""
    if work.get("lane_escalated"):
        return "full"
    return work["code_lane"]["lane"]


def valid(work: dict, lane: str) -> bool:
    """`lane` is at or above the work's floor, and a fast-track lane has one card."""
    return (LANE_ORDER[lane] >= LANE_ORDER[floor(work)]
            and (lane != "fast-track" or len(work["code_lane"]["cards"]) == 1))


def independent_contexts(policy: dict, lane: str) -> bool:
    return policy["procedure"]["lanes"][lane]["independent_contexts"]


def diff_signal(repo_root: str, start: str, *, deadline: float,
                head: str = "HEAD") -> str | None:
    """The first escalation signal of `start..head` outside the store roots:
    a changed hook or production path -> "unnamed_path"; else a security-ish
    changed path or changed code line -> "security_diff"; a failing or
    over-budget git call -> "check_failed"; else None."""
    span = f"{start}..{head}"
    diff_args = ("diff", "--no-renames", "--no-ext-diff", "--no-textconv", "--no-color",
                 "--no-relative")
    try:
        toplevel = bounded.git(repo_root, "rev-parse", "--show-toplevel",
                               deadline=deadline).decode("utf-8", "surrogateescape").removesuffix("\n")
        prefix = bounded.git(repo_root, "rev-parse", "--show-prefix",
                             deadline=deadline).decode("utf-8", "surrogateescape").removesuffix("\n")
        excludes = [f":(exclude,top){prefix}{root}" for root in STORE_ROOTS]
        names = bounded.git(toplevel, *diff_args, "--name-only", "-z", span, "--", *excludes,
                            deadline=deadline).decode("utf-8", "surrogateescape")
        changed = [name for name in names.split("\0") if name]
        if any(is_hook_path(path) or is_production_path(path) for path in changed):
            return "unnamed_path"
        diff = bounded.git(toplevel, *diff_args, span, "--", *excludes,
                           deadline=deadline).decode("utf-8", "surrogateescape")
    except (bounded.GitError, bounded.BudgetError):
        return "check_failed"
    if security_triggered(diff, changed):
        return "security_diff"
    non_doc = [path for path in changed if not path.lower().endswith(_DOC_SUFFIXES)]
    if any(_unreadable_patch(diff, path) for path in non_doc):
        return "check_failed"
    return None


def _unreadable_patch(diff: str, path: str) -> bool:
    """True when `path`'s own `diff --git` section carries no readable hunk
    (for example a `Binary files ... differ` line) rather than real text."""
    marker = f"diff --git a/{path} b/{path}\n"
    start = diff.find(marker)
    if start == -1:
        return True
    end = diff.find("\ndiff --git a/", start + len(marker))
    section = diff[start:] if end == -1 else diff[start:end]
    return "Binary files" in section or "@@" not in section


def escalate(workflow: dict, signal: str) -> dict:
    """The effect of escalating a solo-classified solo or fast-track lane to
    full on a SOLO_SIGNALS value; raises ValueError otherwise. The open
    stage's exited reviewer sessions are appended and its unclaimed rows
    removed before the stage is dropped. Does not mutate workflow."""
    work = workflow["work"]
    left = work["lane"]
    if work["code_lane"]["lane"] != "solo" or left not in ("solo", "fast-track"):
        raise ValueError(f"lane {left!r} cannot escalate")
    if signal not in SOLO_SIGNALS:
        raise ValueError(f"unknown escalation signal {signal!r}")
    stage = workflow["review"].get("stage")
    stage_ids = set() if not stage else {
        job_id for ids in stage["jobs"].values() for job_id in ids}
    rows = [row for row in workflow["jobs"] if row["spec"]["job_id"] in stage_ids]
    sessions = [row["exit_fact"]["native_session_id"] for row in rows
                if row["exit_fact"] is not None
                and row["exit_fact"].get("native_session_id") is not None]
    removed = [row["spec"]["job_id"] for row in rows if row["claimed_by"] is None]
    return {"work": {"lane": "full", "lane_reason": f"escalated:{signal}",
                     "lane_escalated": {"from": left, "signal": signal}},
            "review": {"cycle": 1, "stage": None, "rework_task_ids": [],
                       "cap": min(work.get("rework_cap") or 2, REWORK_CAP_MAX)},
            "reviewer_sessions_appended": sessions, "jobs_removed": removed}
