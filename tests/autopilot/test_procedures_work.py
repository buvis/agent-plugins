"""Adapted skill: work (AP00015 task 9).

Skill-specific rules from design §2 (command table: work.task local, work.queue and work.handoff
controller-required), §3 (per-skill table, work row), §5 (runner auth rule for step 5.7 Pat) and the
local_explicit_task_work test row. Task 9 adapts work/SKILL.md and seven references; the other 18 references
are procedure_checks.PENDING_ADAPTATION (task 10), and the scans below skip them through skill_files(). The
generic header, lifecycle, placeholder and marker scans live in test_procedures.py. These tests do not skip a
gated skill, so they stay red until the adaptation lands, except the ones whose comment names them a
regression guard that already holds or a fixture test of a scan."""

from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path

import procedure_checks
import pytest
from procedure_checks import (
    CAPABILITIES, HEADING, HOST_PATH, LIFECYCLE_TOKENS, OLD_GATE_SHA, OLD_GATE_SIZE, PENDING_ADAPTATION, ROOT, SKILLS,
    lifecycle_errors, marked_lines, marker_of, skill_files, skill_is_gated, split_frontmatter, write_skill,
)
from test_resource_closure import adapted_package, closure_errors, header_edge

SKILL = SKILLS / "work"
PLUGIN = SKILLS.parent
GATED_COMMIT = "1233aadb6636a27212693b1eb1834614d62bc581"
TASK_FILES = ["work/SKILL.md"] + [f"work/references/{name}.md" for name in (
    "per-task-review", "subagent-dispatch", "attempt-logging", "task-boundary-handoff", "dashboard-state-sync",
    "final-verification", "gate-failure")]
QUEUE_MARK = "> Requires: `work.queue` (controller-required)."
HANDOFF_MARK = "> Requires: `work.handoff` (controller-required)."
QUEUE = {QUEUE_MARK, "> Policy reference: `work.queue` (controller-required); not executable here."}
HANDOFF = {HANDOFF_MARK, "> Policy reference: `work.handoff` (controller-required); not executable here."}
QUEUE_TOKENS = ("task-start", "task-done", "statectl", "attempts[]", "rework_task_ids", "tasks_completed",
                "stall_reason", "attempt-log entry", "attempt entry", "autonomous_decisions")
HANDOFF_TOKENS = ("handoff-requested",)
PATH_CHARS = r"[\w./${}~-]"
FILE_TOKEN = re.compile(rf"(?<!{PATH_CHARS}){PATH_CHARS}*[\w-]\.(?:py|sh)\b")
HOST = re.compile(r"(?:~|\$HOME|\$\{HOME\})/\.claude\b|\$\{CLAUDE_PLUGIN_ROOT\}|\$\{CLAUDE_SKILL_DIR\}")
COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.S)
NEGATION = re.compile(r"\b(?:never|not|no longer|obsolete|don't|do not)\b", re.I)
CLAUSE = re.compile(r"(?<=[.;!?])\s+|\n")
STEP = re.compile(r"### \d+(?:\.\d+)?\.\s")
WORK_TASK = re.compile(r"(?<![\w.-])work\.task(?![\w-])")
GIVEN_TASK = re.compile(r"\btask file\b|\bcard\b")
RUN_VERIFICATION = re.compile(r"(?<!\w)run_verification(?!\w)")
EVIDENCE = re.compile(r"\bevidence\b", re.I)
# Gated loop text: a phrase counts unless a negation word precedes it in the same clause ("never selects the
# next task" is the design's own wording).
NEXT_TASK = tuple((label, re.compile(pattern, re.I)) for label, pattern in (
    ("next task", r"\bnext task\b"), ("pending task", r"\bpending tasks?\b"),
    ("first available task", r"\bfirst available task\b"), ('status == "pending"', r'status\s*==\s*"pending"'),
    ("pending scan", r"\bpending scan\b"), ("after all tasks complete", r"\bafter all tasks complete\b"),
    ("hint", r"\bhint\b"), ("lowest-numbered", r"\blowest-numbered\b"), ("open task", r"\bopen tasks?\b"),
    ("each following", r"\beach following\b"), ("until the plan is empty", r"\buntil the plan is empty\b"),
    ("next open", r"\bnext open\b"), ("remaining tasks", r"\bremaining tasks\b")))
# Unmarked lines new to the adaptation (a gated line kept verbatim is exempt): a role switched off, or local
# text that writes the queue. Every pattern of an entry must match the line.
LINE_BANS = tuple((label, *map(re.compile, patterns)) for label, *patterns in (
    ("role switched off", r"\b(?:Tess|Devon|Ivan|Pat)\b",
     r"(?i)\b(?:not dispatched|never dispatched|do not dispatch|skip per-task review|without tests)\b"),
    ("status set to completed", r"`status`", r"`completed`"),
    ("attempts list", r"(?i)\battempts\b`?\s+(?:list|array)\b"),
    ("task queue", r"(?i)\btask queue\b"), ("counter", r"(?i)\bcounters?\b"),
    ("Write tool on the queue", r"\bWrite tool\b", r"(?i)\b(?:queue|status)\b")))
# A script a command line runs (after an interpreter, or as the first word of a line such as a fenced command), or
# one prose tells the agent to run (`run|invoke|execute|call`, then a few words, then the backticked name).
RUN_SCRIPT = re.compile(r"\b(?:python3?|bash|sh)\s+([\w.-]+\.(?:py|sh))\b|^\s*([\w.-]+\.(?:py|sh))(?=\s|$)"
                        r"|(?i:\b(?:run|invoke|execute|call)\b)[^.`]{0,40}?`([\w.-]+\.(?:py|sh))")
STALE = re.compile(r"\b(?:archived|superseded|do not apply|historical|obsolete|deprecated)\b", re.I)
WEAK = re.compile(r"\b(?:optional|instead|summary line|may skip|not required)\b", re.I)
SENTENCE = re.compile(r"(?<=[.!?])\s+")
STATE_PROSE = re.compile(r"docs/dev/project-management/autopilot(?![\w-])|last-verification\.json(?!\w)"
                         r"|\bautopilot verify\b|state file|rework_task_ids", re.I)
RUNNER_RULE = {"classify_runner_result": re.compile(r"(?<!\w)classify_runner_result(?!\w)"),
               "next_action": re.compile(r"(?<!\w)next_action(?!\w)"),
               "route_unavailable": re.compile(r"(?<!\w)route_unavailable(?!\w)"),
               "autopilot:pat": re.compile(r"(?<![\w:-])autopilot:pat(?![\w-])"),
               "route: <role> native <model>": re.compile(r"route: (?:pat|<role>) native <model>")}
RULE_BANS = re.compile(r"mark the review passed|stays idle|passed.*route_unavailable|route_unavailable.*passed", re.I)
OLD_TRIGGERS = re.compile(r"non-?zero exit|exits? non-?zero|nonzero exit code|exit code non-?zero", re.I)
OLD_ROW = "Runner unavailable, exit nonzero"
RULE_SECTION = "## Result handling"  # the gated section that held step 5.7's runner-failure row
# Step headings that stay local (unmarked) and the role or gate each must still name before any `####`.
ROLE_STEPS = (("### 2.7. ", "Tess"), ("### 2.8. ", "quality gate"), ("### 2.9. ", "Devon"),
              ("### 2.95. ", "red-check"), ("### 3. ", "Ivan"), ("### 5.6. ", "deslop"), ("### 5.7. ", "Pat"))
# Gated sections that move under a work.queue / work.handoff marker or get rewritten (runtime references only):
# their lines leave the preservation denominator; their headings still must survive once, in order.
CONTROLLER_SECTIONS = ("## Dependencies", "## Attempt logging", "## Dashboard State Sync", "### 1. ", "### 1.5. ",
                       "### 2. ", "### 6. ", "### 6.5. ")
# Gated rule lines a correct adaptation has no reason to touch: no host path, no lifecycle token, no queue read.
MUST_KEEP = (
    ("## CRITICAL: One Task", "If you find yourself writing an Agent prompt that mentions multiple tasks, STOP — "
                              "you are about to violate this rule."),
    ("## Subagent Dispatch Budget", "**Budget:** every prompt passed to the Agent tool (Tess, Ivan, or Devon) must "
     "be **≤ 50 000 bytes**, with the abort-instruction line prepended. Measure before every dispatch; trim the "
     "lowest-priority context once, and if still oversized abort the task with cause `subagent_prompt_overrun`."),
    ("## Assumptions footer", "> End your report with `ASSUMPTIONS:` - one line per assumption you made where the "
     "task, tests, or listed files were silent (guessed interface, data shape, resolved ambiguity, unstated "
     "behavior). Write `ASSUMPTIONS: none` if you made none."),
    ("## Dispatch prologue", "> Read every file before your first Edit to it. Never call bash `head`, `tail`, `cat`, "
     "`grep`, or `find` - a hook blocks them. Use the Read tool (offset/limit), `rg`, or `rg --files` instead. Never "
     "combine an inspection (read, list, search, diff) with a test, lint or build invocation in one Bash call - run "
     "them as two calls, because a combined command has two ways to hang and one exit code. Pass an explicit "
     "`timeout` on every Bash call: 60000 ms for an inspection, 300000 ms for a lint run or a narrow test run, "
     "600000 ms for a full suite or a full build."),
    ("### 2.8. ", "**Total Tess budget:** max 4 dispatches across the entire test authoring phase (1 initial + 2 "
     "quality-gate retries + 1 adversarial strengthen, which also covers Devon's one weak-point correction retry). "
     "If exhausted, flag weakness in task output and proceed. Don't block the pipeline forever."),
    ("### 2.9. ", "The step-2.8 test quality gate is **unchanged** and runs for every tier — only this Agent dispatch "
     "is conditional. A Devon dispatch obeys the **Per-task model dispatch** rule (passes `model: opus`, or `model: "
     "fable` on a rescued task). Escalation interplay is automatic: when the review gate escalates a review-flagged "
     "task to `opus`, the rework attempt regains Devon with no extra mechanism. (Why tier-gated: "
     "`references/design-rationale.md` § tier-gated pipeline.)"),
    ("### 2.95. ", "Run the newly committed tests once, before any Ivan dispatch, at the narrowest scope (the same "
     "commands step 5.5 uses). Red is the point: a failure proves the tests bind behavior that does not exist yet "
     "(rules/testing.md fail-first). Implicitly skipped when step 2.7 was skipped and no earlier task of this plan "
     "committed this task's tests (nothing to run)."),
    ("### 5.7. ", "| `haiku` | skip per-task review |"),
    # The dispatch line of each role: Tess, Devon, Ivan, the de-slop pass and Pat's two reviewed tiers.
    ("### 2.7. ", "Dispatch a separate agent to write tests from requirements only. This agent must NOT receive "
     "implementation hints or architecture deep-dives - only what a user of the API would know."),
    ("### 2.9. ", "| `opus` | dispatch Devon (below) |"),
    ("### 3. ", "Ivan's job: make the failing tests pass. Tests ARE the spec."),
    ("### 5.6. ", "After step 5.5's tests pass and BEFORE the per-task code review at step 5.7, dispatch a fresh "
     "subagent to prune slop from the implementor's diff. The per-task review then runs against the leaner diff, "
     "which means review-rework cycles add defensive fixes on top of a smaller base. Best-effort: this step never "
     "blocks the task and never triggers retries."),
    ("### 5.7. ", "| `fable` | review (below) — the rescue rung is reviewed like `opus` |"),
    ("### 5.7. ", "| anything else — `opus`, `sonnet`, absent/legacy or unknown (both treated as `sonnet`) "
     "| review (below) |"),
)
# Steps of the local loop: each keeps >= 60% of its gated lines verbatim and unmarked (lines that must change
# leave the denominator). The four loop references keep >= 60% of their gated lines unmarked; the other three
# task-9 references (attempt logging, dashboard sync, task-boundary handoff) are controller-only.
LOCAL_STEPS = tuple(f"### {step}. " for step in ("2.7", "2.8", "2.9", "2.95", "3", "4", "4.2", "4.5", "5", "5.5",
                                                 "5.6", "5.65", "5.7", "7"))
LOOP_REFERENCES = [f"work/references/{name}.md" for name in (
    "per-task-review", "subagent-dispatch", "final-verification", "gate-failure")]
BANNED_CLAIMS = tuple((label, re.compile(pattern)) for label, pattern in (
    ("autoclaude", r"autoclaude"), ("personal claude", r"personal claude"), ("scripts/", r"scripts/"),
    ("~/.claude", r"~/\.claude"), ("${claude_plugin_root}", r"\$\{claude_plugin_root\}"),
    ("${claude_skill_dir}", r"\$\{claude_skill_dir\}"), ("bob", r"\bbob\b"), ("dotfiles", r"\bdotfiles\b"),
    ("$home/.claude", r"\$\{?home\}?/\.claude"), ("wrapper", r"\bwrappers?\b"), ("personal", r"\bpersonal\b")))


def visible(text: str) -> str:
    return COMMENT.sub(lambda match: "\n" * match.group().count("\n"), text)


def heading_levels(lines: list[str]) -> dict[int, int]:
    levels, fence = {}, False
    for index, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            fence = not fence
        elif not fence and (match := HEADING.match(line)):
            levels[index] = len(match.group(1))
    return levels


def spans(lines: list[str]) -> list[tuple[int, int, str]]:
    levels = heading_levels(lines)
    return [(start, next((index for index in levels if index > start and levels[index] <= level), len(lines)),
             lines[start]) for start, level in levels.items()]


def marker_rows(path: Path, raw: bool = False) -> list[tuple[int, str, list[str]]]:
    """Each body line with the raw marker lines of its enclosing sections (an H1 marker marks nothing). Headings,
    fences and markers come from the comment-blanked text, so a comment opens nothing; the line itself is the
    blanked one (positive checks) or, with `raw`, the line as written (negative checks)."""
    offset, body = split_frontmatter(path.read_text())
    written, lines = body.splitlines(), visible(body).splitlines()
    levels, stack, rows = heading_levels(lines), [], []
    for index, line in enumerate(lines):
        if index in levels:
            first = next((text for text in lines[index + 1:] if text.strip()), "")
            stack = [entry for entry in stack if entry[0] < levels[index]]
            stack.append((levels[index], first if levels[index] > 1 and marker_of(first) else None))
        rows.append((offset + index + 1, written[index] if raw else line, [marker for _, marker in stack if marker]))
    return rows


def comment_errors(skill_dir: Path) -> list[str]:
    """HTML comment lines that would open a section, a marker or a fence if the comment were not there."""
    return [f"{name}: comment hides {text!r}" for name, path in skill_files(skill_dir)
            for comment in COMMENT.findall(split_frontmatter(path.read_text())[1])
            for text in (part.strip() for part in comment.removeprefix("<!--").removesuffix("-->").splitlines())
            if HEADING.match(text) or marker_of(text) or text.startswith("```")]


def sections(rows: list[tuple[int, str, list[str]]], prefix: str) -> list[list[tuple[int, str, list[str]]]]:
    return [rows[start:end] for start, end, heading in spans([line for _, line, _ in rows])
            if heading.startswith(prefix)]


def unmarked(skill_dir: Path) -> list[tuple[str, int, str]]:
    return [(name, line_no, line) for name, path in skill_files(skill_dir)
            for line_no, line, markers in marker_rows(path, raw=True) if not markers]


def line_ban_errors(skill_dir: Path, gated: dict[str, set[str]]) -> list[str]:
    return [f"{name}:{line_no}: {label}" for name, line_no, line in unmarked(skill_dir)
            if line not in gated.get(name, ()) for label, *patterns in LINE_BANS
            if all(pattern.search(line) for pattern in patterns)]


def stale_heading_errors(skill_dir: Path) -> list[str]:
    return [f"{name}: {heading}" for name, path in skill_files(skill_dir)
            for _, _, heading in spans([line for _, line, _ in marker_rows(path)]) if STALE.search(heading)]


def step_lines(path: Path) -> list[str]:
    """Unmarked lines inside a numbered workflow step (`### <n>.`, subsections included)."""
    rows = marker_rows(path)
    inside = {index for start, end, heading in spans([line for _, line, _ in rows]) if STEP.match(heading)
              for index in range(start, end)}
    return [rows[index][1] for index in sorted(inside) if not rows[index][2]]


def affirmed(text: str, *patterns: re.Pattern) -> bool:
    """Some clause of `text` matches every pattern and holds no negation word."""
    return any(all(pattern.search(clause) for pattern in patterns) and not NEGATION.search(clause)
               for clause in CLAUSE.split(text))


def next_task_errors(skill_dir: Path) -> list[str]:
    errors = []
    for name, line_no, line in unmarked(skill_dir):
        for clause in CLAUSE.split(line):
            negation = NEGATION.search(clause)
            errors += [f"{name}:{line_no}: {label}" for label, pattern in NEXT_TASK
                       if (found := pattern.search(clause)) and not (negation and negation.start() < found.start())]
    return errors


def explicit_task_errors(skill_dir: Path) -> list[str]:
    if any(affirmed(line, WORK_TASK, GIVEN_TASK) for line in step_lines(skill_dir / "SKILL.md")):
        return []
    return ["no unmarked step clause says work.task takes the task file or card the caller gives"]


def cover_errors(skill_dir: Path, tokens: tuple[str, ...], accepted: set[str]) -> tuple[int, list[str]]:
    """(lines naming a token, those not inside a section whose marker line is one of `accepted`)."""
    hits = [(name, line_no, line, markers) for name, path in skill_files(skill_dir)
            for line_no, line, markers in marker_rows(path, raw=True) if any(token in line for token in tokens)]
    return len(hits), [f"{name}:{line_no}: {line.strip()}" for name, line_no, line, markers in hits
                       if not accepted.intersection(markers)]


def state_prose_errors(skill_dir: Path) -> list[str]:
    return [f"{name}:{line_no}: {line.strip()}" for name, line_no, line in unmarked(skill_dir)
            if STATE_PROSE.search(line)]


def foreign_markers(skill_dir: Path) -> list[str]:
    owner = {command["id"]: command["skill"] for command in CAPABILITIES}
    return [f"{name}:{line_no}: marker names {found[0]}" for name, path in skill_files(skill_dir)
            for line_no, line, _ in marked_lines(path)
            if (found := marker_of(line)) and owner.get(found[0]) != skill_dir.name]


def role_step_errors(path: Path, prefix: str, needle: str) -> list[str]:
    """The step occurs once; its span up to the first `####` holds no marked line and names the needle."""
    found = sections(marker_rows(path), prefix)
    if len(found) != 1:
        return [f"{prefix.strip()} heading occurs {len(found)} times"]
    span = found[0][:next((i for i, row in enumerate(found[0]) if i and row[1].startswith("#### ")), len(found[0]))]
    errors = [f"{prefix.strip()} span holds a marked line"] if any(row[2] for row in span) else []
    if not any(re.search(rf"\b{re.escape(needle)}\b", line) for _, line, _ in span[1:]):
        errors.append(f"{prefix.strip()} body does not name {needle}")
    return errors


def must_keep_errors(path: Path, rules: tuple[tuple[str, str], ...]) -> list[str]:
    rows = marker_rows(path)
    return [f"{prefix.strip()} lost: {rule[:40]}" for prefix, rule in rules
            if not any(line == rule and not markers for section in sections(rows, prefix)
                       for _, line, markers in section)]


def preservation_errors(old: list[str], path: Path, skill_md: bool, exempt: tuple[str, ...] = (),
                        share: float = 0.7) -> list[str]:
    """Each gated heading once outside fences and in order (`skill_md`: SKILL.md or a loop reference); >= `share`
    of the other gated lines kept, for `skill_md` only unmarked ones; `exempt` gated sections leave the denominator."""
    rows = marker_rows(path)
    lines = [line for _, line, _ in rows]
    new = {line for _, line, markers in rows if not (skill_md and markers)}
    headings, errors = heading_levels(old), []
    if skill_md:
        live = heading_levels(lines)
        where = [(old[index], [at for at in live if lines[at] == old[index]]) for index in headings]
        errors += [f"heading {text!r} occurs {len(found)} times" for text, found in where if len(found) != 1]
        firsts = [found[0] for _, found in where if len(found) == 1]
        if firsts != sorted(firsts):
            errors.append("gated headings changed their order")
    else:
        errors += [f"lost heading {old[index]!r}" for index in headings if old[index] not in new]
    skipped = {index for start, end, heading in spans(old) if exempt and heading.startswith(exempt)
               for index in range(start, end)}
    content = [line for index, line in enumerate(old) if line.strip() and index not in headings.keys() | skipped]
    kept = [line for line in content if line in new]
    if not content or len(kept) < share * len(content):
        errors.append(f"kept {len(kept)} of {len(content)} lines")
    return errors


def step_share_errors(old: list[str], skill_dir: Path) -> list[str]:
    """Each LOCAL_STEPS step keeps >= 60% of its gated lines verbatim and unmarked in the same step; a line with a
    host path, a lifecycle or controller-queue token or an unshipped helper path leaves the denominator."""
    rows, errors = marker_rows(skill_dir / "SKILL.md"), []
    tokens = LIFECYCLE_TOKENS + QUEUE_TOKENS + HANDOFF_TOKENS
    for prefix in LOCAL_STEPS:
        new = {line for section in sections(rows, prefix) for _, line, markers in section if not markers}
        content = [line for start, end, heading in spans(old) if heading.startswith(prefix)
                   for line in old[start + 1:end] if line.strip() and not HEADING.match(line)
                   and not any(token in line for token in tokens) and not HOST_PATH.search(line)
                   and not path_errors(line, skill_dir, skill_dir.parent.parent)]
        if sum(line in new for line in content) < 0.6 * len(content):
            errors.append(f"{prefix.strip()} kept {sum(line in new for line in content)} of {len(content)} lines")
    return errors


def evidence_errors(skill_dir: Path) -> list[str]:
    """Some unmarked sentence of a verification step or final-verification.md names run_verification and the
    evidence, with no negation or weakening word (optional, instead, summary line, may skip, not required)."""
    lines = step_lines(skill_dir / "SKILL.md") + [""]
    final = skill_dir / "references" / "final-verification.md"
    if final.is_file():
        lines += [line for _, line, markers in marker_rows(final) if not markers]
    sentences = [sentence for block in re.split(r"\n\s*\n", "\n".join(lines))
                 for sentence in SENTENCE.split(" ".join(block.split()))]
    if any(RUN_VERIFICATION.search(sentence) and EVIDENCE.search(sentence) and not NEGATION.search(sentence)
           and not WEAK.search(sentence) for sentence in sentences):
        return []
    return ["no unmarked sentence affirms run_verification output as the evidence"]


def rule_holds(span: list[tuple[int, str, list[str]]]) -> bool:
    text = "\n".join(line for _, line, markers in span if not markers)
    return (all(affirmed(text, pattern) for pattern in RUNNER_RULE.values())
            and not any(OLD_TRIGGERS.search(line) for _, line, _ in span) and not RULE_BANS.search(text))


def runner_rule_errors(path: Path, gated: set[str] = frozenset()) -> list[str]:
    """The `## Result handling` span states the runner auth rule; no unmarked line new to the adaptation names an
    exit-code trigger; the old trigger row is not left unmarked."""
    rows = marker_rows(path)
    errors = [] if any(rule_holds(section) for section in sections(rows, RULE_SECTION)) else [
        f"no {RULE_SECTION} span states the runner auth rule unmarked and free of exit-code triggers"]
    errors += [f"line {line_no} names an exit-code trigger" for line_no, line, markers in marker_rows(path, raw=True)
               if not markers and line not in gated and OLD_TRIGGERS.search(line)]
    if any(OLD_ROW in line for _, line, markers in rows if not markers):
        errors.append("the old runner-failure trigger row is still unmarked")
    return errors


def path_errors(line: str, skill_dir: Path, plugin_root: Path) -> list[str]:
    """A host path; a `.py`/`.sh` path (a token with `/`, or a script a command line runs) that is not a file shipped
    in the plugin, named relative to the skill folder. Other bare script names are prose (a heading names one)."""
    errors = ["names a host path"] if HOST.search(line) else []
    run = ["".join(groups) for groups in RUN_SCRIPT.findall(line)]
    for token in [token for token in FILE_TOKEN.findall(line) if "/" in token] + run:
        target = (skill_dir / token).resolve()
        if any(char in token for char in "${}~") or not target.is_file() or plugin_root.resolve() not in target.parents:
            errors.append(f"{token} is not a shipped file")
    return errors


def helper_errors(skill_dir: Path, plugin_root: Path) -> list[str]:
    """No unmarked line, fenced or not, fails path_errors."""
    return [f"{name}:{line_no}: {error}" for name, line_no, line in unmarked(skill_dir)
            for error in path_errors(line, skill_dir, plugin_root)]


def compatibility_errors(skill_md_text: str) -> list[str]:
    offset = split_frontmatter(skill_md_text)[0]
    claim, inside = [], False
    for line in skill_md_text.splitlines()[:offset]:
        inside = line.startswith("compatibility:") or (inside and line[:1] in (" ", "\t"))
        if inside:
            claim.append(line)
    text = " ".join(claim).lower()
    return [label for label, pattern in BANNED_CLAIMS if pattern.search(text)]


def baseline_body(rel: str) -> str:
    old = subprocess.run(["git", "-C", str(ROOT), "show", f"{GATED_COMMIT}:plugins/autopilot/skills/{rel}"],
                         capture_output=True, check=True, timeout=60).stdout
    if not rel.endswith("SKILL.md"):
        return old.decode()
    end = old.index(b"\n---\n", 4) + len(b"\n---\n")
    assert hashlib.sha256(old[end:end + OLD_GATE_SIZE]).hexdigest() == OLD_GATE_SHA
    return old[end + OLD_GATE_SIZE:].decode()


def gated_lines() -> dict[str, set[str]]:
    """Gated lines of every work file (task 9's and the task-10 references): a base line kept verbatim is exempt."""
    rels = TASK_FILES + sorted(path.relative_to(SKILLS).as_posix() for path in (SKILL / "references").glob("*.md")
                               if path.relative_to(SKILLS).as_posix() not in TASK_FILES)
    return {rel: set(baseline_body(rel).splitlines()) for rel in rels}


def work(tmp_path: Path, name: str, body: str, references: dict[str, str] | None = None) -> Path:
    return write_skill(tmp_path / name, "work", body, references)


# --- pending adaptation (orchestrator decision: work is adapted across tasks 9 and 10) ---

def test_command_availability_matches_the_design_table():
    # Regression guard (holds today): the availability words the markers below pin.
    table = {command["id"]: command["availability"] for command in CAPABILITIES if command["skill"] == "work"}
    assert table == {"work.task": "local", "work.queue": "controller-required", "work.handoff": "controller-required"}


def test_every_pending_entry_is_a_file_of_an_ungated_skill():
    # Red today: work/SKILL.md is still gated, so its pending entries are pointless until task 9 ungates it.
    errors = [rel for rel in sorted(PENDING_ADAPTATION) if not (SKILLS / rel).is_file()]
    errors += [rel for rel in sorted(PENDING_ADAPTATION) if (SKILLS / rel.split("/")[0] / "SKILL.md").is_file()
               and skill_is_gated(SKILLS / rel.split("/")[0])]
    assert errors == []


def test_lifecycle_scan_skips_a_pending_file_but_not_its_sibling(tmp_path, monkeypatch):
    # Fixture test (passes once the mechanism exists): only an exact skill-relative entry hides a file.
    text = "# R\n\n## Steps\n\nRun statectl task-start here.\n"
    skill = write_skill(tmp_path, "e", "\n## Plain\n\nRun statectl.\n", {"pending.md": text, "sibling.md": text})
    names = ["e/SKILL.md", "e/references/pending.md", "e/references/sibling.md"]
    for pending, flagged in ((frozenset(), names), (frozenset({"e/references/pending.md"}), [names[0], names[2]]),
                             (frozenset({"references/pending.md", "x/references/pending.md",
                                         "e/references/pending"}), names)):
        monkeypatch.setattr(procedure_checks, "PENDING_ADAPTATION", pending)
        assert [error.split(":")[0] for error in lifecycle_errors(skill)] == flagged, pending
        assert [name for name, _ in skill_files(skill)] == flagged, pending


def test_closure_matches_a_pending_file_by_source_line_and_its_sibling_by_destination_line(tmp_path, monkeypatch):
    # Fixture test (passes once the mechanism exists).
    pkg, lines = adapted_package(tmp_path, "")
    (pkg / "skills/e/references").mkdir()
    for name in ("pending", "sibling"):
        (pkg / f"skills/e/references/{name}.md").write_text(
            "# R\n\nIntro.\n\nRun `python3 ../../scripts/autopilot.py --diagnose`.\n")
    base = {"reference": "../../scripts/autopilot.py", "kind": "packaged-resource", "status": "resolved",
            "destination_path": "plugins/p/scripts/autopilot.py", "failure_rule": "stop"}
    by_source = {name: base | {"source_path": f"skills/e/references/{name}.md", "source_line": 5}
                 for name in ("pending", "sibling")}
    by_destination = {name: edge | {"source_line": 2, "destination_line": 5} for name, edge in by_source.items()}
    header = header_edge(lines)
    monkeypatch.setattr(procedure_checks, "PENDING_ADAPTATION", frozenset({"e/references/pending.md"}))
    assert closure_errors(pkg, [header, by_source["pending"], by_destination["sibling"]]) == []
    for broken in ([header, by_destination["pending"], by_destination["sibling"]],
                   [header, by_source["pending"], by_source["sibling"]], [header, by_destination["sibling"]]):
        assert closure_errors(pkg, broken), broken
    monkeypatch.setattr(procedure_checks, "PENDING_ADAPTATION", frozenset())
    assert closure_errors(pkg, [header, by_source["pending"], by_destination["sibling"]])
    assert closure_errors(pkg, [header, by_destination["pending"], by_destination["sibling"]]) == []


# --- work.task: one explicit task, no queue, no next-task selection ---

def test_next_task_scan_rejects_loop_text_outside_markers_and_allows_a_preceding_negation(tmp_path):
    # Fixture test of the scan.
    allowed = ("It never selects the next task.", "Do not scan for a pending task.", "Run the task you were given.")
    for index, text in enumerate(allowed):
        assert next_task_errors(work(tmp_path, f"ok{index}", f"\n## Run\n\n{text}\n")) == [], text
    marked = work(tmp_path, "marked", f"\n## Loop\n\n{QUEUE_MARK}\n\nfor each pending task:\n    a. task-start <id>\n")
    assert next_task_errors(marked) == []
    banned = {"for each pending task:": "pending task", "### 1. Get pending tasks": "pending task",
              "For the first available task:": "first available task", '- `status == "pending"`': 'status == "pending"',
              "The subset from step 1's pending scan.": "pending scan", "Then return to the Next Task.": "next task",
              "after all tasks complete:": "after all tasks complete",
              "Pick the next task (never skip one).": "next task", "Done; pick the next task.": "next task",
              "Treat the given card as a Hint only.": "hint", "Run the lowest-numbered one.": "lowest-numbered",
              "Take an open task.": "open task", "Then each following one.": "each following",
              "Loop until the plan is empty.": "until the plan is empty", "Pick the next open one.": "next open",
              "Finish the remaining tasks.": "remaining tasks"}
    for index, (text, label) in enumerate(banned.items()):
        found = next_task_errors(work(tmp_path, f"bad{index}", f"\n## Run\n\n{text}\n"))
        assert [error.split(": ", 1)[1] for error in found] == [label], text
    near = work(tmp_path, "near", "\n## Run\n\nThe nexttask flag and pending-tasks.md and a first available tasker; "
                                  "implementation hints stay out; reopen tasks.\n")
    assert next_task_errors(near) == []
    masked = work(tmp_path, "masked", f"\n<!--\n## C\n\n{QUEUE_MARK}\n-->\n\nfor each pending task:\n")
    assert [error.split(": ", 1)[1] for error in next_task_errors(masked)] == ["pending task"]
    ref = work(tmp_path, "ref", "", {"loop.md": "# L\n\n## Q\n\nPick the next task.\n"})
    assert [error.split(":")[0] for error in next_task_errors(ref)] == ["work/references/loop.md"]


def test_work_never_selects_or_scans_for_the_next_task_outside_a_marked_section():
    # Red today: step 1 scans `state.tasks` for pending tasks and the loop pseudo-code iterates them, unmarked.
    assert next_task_errors(SKILL) == []


def test_comment_scan_rejects_a_comment_that_hides_a_heading_marker_or_fence(tmp_path):
    # Fixture test of the scan.
    assert comment_errors(work(tmp_path, "ok", "\n## A\n\n<!-- keep in sync -->\n<!--\nnote\n-->\nText.\n")) == []
    for index, hidden in enumerate(("## Controller", QUEUE_MARK, "```", "### 1. Step")):
        skill = work(tmp_path, str(index), f"\n## A\n\n<!--\n{hidden}\n-->\nText.\n")
        assert [error.split(": ", 1)[1] for error in comment_errors(skill)] == [f"comment hides {hidden!r}"], hidden
    ref = work(tmp_path, "ref", "", {"n.md": f"# N\n\n<!-- {HANDOFF_MARK} -->\n"})
    assert [error.split(":")[0] for error in comment_errors(ref)] == ["work/references/n.md"]


def test_no_comment_hides_a_heading_marker_or_fence():
    # Regression guard (holds today: the gated files carry no HTML comment): a comment must not fake the
    # section structure that every marker scan reads.
    assert comment_errors(SKILL) == []


def test_line_ban_scan_rejects_new_lines_that_switch_off_a_role_or_write_the_queue(tmp_path):
    # Fixture test of the scan.
    kept = "Devon runs once; Devon is never dispatched again."
    good = f"\n## Run\n\n{kept}\nPat reviews the diff.\n\n## Q\n\n{QUEUE_MARK}\n\nBump the task queue counter.\n"
    assert line_ban_errors(work(tmp_path, "good", good), {"work/SKILL.md": {kept}}) == []
    banned = {kept: "role switched off", "Tess: do not dispatch.": "role switched off",
              "Ivan writes the code without tests.": "role switched off", "Pat: skip per-task review.":
              "role switched off", "Set `status` to `completed`.": "status set to completed",
              "Append to its `attempts` list.": "attempts list", "Edit the Task Queue.": "task queue",
              "Bump the counter.": "counter", "Use the Write tool on the status file.": "Write tool on the queue"}
    for index, (text, label) in enumerate(banned.items()):
        found = line_ban_errors(work(tmp_path, str(index), f"\n## Run\n\n{text}\n"), {})
        assert [error.split(": ", 1)[1] for error in found] == [label], text
    near = "Patrick is not dispatched; the attempts field; a counterpart; Write tool use."
    assert line_ban_errors(work(tmp_path, "near", f"\n## Run\n\n{near}\n"), {}) == []


def test_no_new_unmarked_line_switches_off_a_role_or_writes_the_queue():
    # Regression guard (holds today: every line is a gated line): Tess, Devon, Ivan and Pat keep running, and
    # local text never sets a task status, appends attempts or bumps a counter.
    assert line_ban_errors(SKILL, gated_lines()) == []


def test_explicit_task_scan_needs_work_task_and_the_given_task_in_one_affirmative_step_clause(tmp_path):
    # Fixture test of the scan.
    good = "\n## Workflow\n\n### 1. Take the task\n\n`work.task` runs the one task file or card the caller gives.\n"
    assert explicit_task_errors(work(tmp_path, "good", good)) == []
    sub = good.replace("\n\n`work.task`", "\n\n#### Input\n\n`work.task`")
    assert explicit_task_errors(work(tmp_path, "sub", sub)) == []
    bad = {"negated": good.replace("runs the one", "never runs a"),
           "plural": good.replace("task file or card", "task files or cards"),
           "near": good.replace("`work.task`", "`work.tasks`"),
           "split": good.replace(" runs the one", ". It runs the one"),
           "marked": good.replace("### 1. Take the task\n\n", f"### 1. Take the task\n\n{QUEUE_MARK}\n\n"),
           "unnumbered": good.replace("### 1. Take the task", "## Notes"),
           "comment": good.replace("`work.task` runs", "<!-- `work.task` runs").replace("gives.\n", "gives. -->\n"),
           "empty": ""}
    for name, body in bad.items():
        assert len(explicit_task_errors(work(tmp_path, name, body))) == 1, name


def test_work_task_takes_one_explicit_task_in_an_unmarked_step():
    # Red today: the gated workflow reads its tasks from the queue; no step names work.task.
    assert explicit_task_errors(SKILL) == []


def test_marker_cover_scan_accepts_only_the_named_marker(tmp_path):
    # Fixture test of the scan.
    body = "\n## Workflow\n\n### 6. Mark complete\n\n{marker}\n\nRun statectl task-done <id>.\n"
    cases = {QUEUE_MARK: (0, 1), "> Policy reference: `work.queue` (controller-required); not executable here.": (0, 1),
             HANDOFF_MARK: (1, 0), "> Requires: `work.queue` (local).": (1, 1),
             "> Requires: `work.queues` (controller-required).": (1, 1), "Plain prose.": (1, 1)}
    for index, (marker, (queue_bad, handoff_bad)) in enumerate(cases.items()):
        skill = work(tmp_path, str(index), body.format(marker=marker) + "Check handoff-requested.\n")
        assert cover_errors(skill, QUEUE_TOKENS, QUEUE)[0] == 1, marker
        assert len(cover_errors(skill, QUEUE_TOKENS, QUEUE)[1]) == queue_bad, marker
        assert len(cover_errors(skill, HANDOFF_TOKENS, HANDOFF)[1]) == handoff_bad, marker
    ref = work(tmp_path, "ref", "", {"a.md": "# A\n\n## Log\n\nAppend to attempts[].\n",
                                     "b.md": f"# B\n\n## Log\n\n{QUEUE_MARK}\n\nAppend to attempts[].\n"})
    hits, errors = cover_errors(ref, QUEUE_TOKENS, QUEUE)
    assert (hits, [error.split(":")[0] for error in errors]) == (2, ["work/references/a.md"])
    h1 = work(tmp_path, "h1", f"\n# Work\n\n{QUEUE_MARK}\n\nRun task-start.\n")
    assert len(cover_errors(h1, QUEUE_TOKENS, QUEUE)[1]) == 1
    assert cover_errors(work(tmp_path, "empty", ""), QUEUE_TOKENS, QUEUE) == (0, [])
    for index, line in enumerate(("Set `state.stall_reason` to x.", "Append an attempt-log entry.",
                                  "Record it in the task's attempt entry.", "Append to state.autonomous_decisions.")):
        stall = work(tmp_path, f"stall{index}", f"\n## Abort\n\n{line}\n")
        assert len(cover_errors(stall, QUEUE_TOKENS, QUEUE)[1]) == 1, line


@pytest.mark.parametrize(("tokens", "accepted"), [(QUEUE_TOKENS, QUEUE), (HANDOFF_TOKENS, HANDOFF)],
                         ids=["work.queue", "work.handoff"])
def test_claim_finish_attempt_and_handoff_sections_carry_their_controller_marker(tokens, accepted):
    # Red today: task-start, task-done, attempts, rework_task_ids and handoff-requested sit in unmarked sections.
    hits, errors = cover_errors(SKILL, tokens, accepted)
    assert hits > 0, f"work no longer names {tokens}; the controller steps were dropped instead of marked"
    assert errors == []


def test_state_prose_scan_rejects_queue_and_verification_record_paths_outside_markers(tmp_path):
    # Fixture test of the scan.
    good = ("\n## Verify\n\nRun the suite; read `docs/dev/project-management/prds/`.\n"
            f"\n## Record\n\n{QUEUE_MARK}\n\nWrite docs/dev/project-management/autopilot/last-verification.json "
            "with autopilot verify; update the state file and rework_task_ids.\n")
    assert state_prose_errors(work(tmp_path, "good", good)) == []
    for index, text in enumerate(("Read `docs/dev/project-management/autopilot/state.json`.",
                                  "Copy `last-verification.json`.", "Run `Autopilot verify --gate-command x`.",
                                  "Update the State File.", "Read `rework_task_ids`.")):
        assert len(state_prose_errors(work(tmp_path, str(index), f"\n## P\n\n{text}\n"))) == 1, text
    near = "\n## P\n\nRead docs/dev/project-management/autopilot-notes/x.md and last-verification.jsonl.\n"
    assert state_prose_errors(work(tmp_path, "near", near)) == []
    ref = work(tmp_path, "ref", good, {"n.md": "# N\n\n## R\n\nUpdate the state file.\n"})
    assert [error.split(":")[0] for error in state_prose_errors(ref)] == ["work/references/n.md"]


def test_work_task_names_no_queue_state_or_recorded_verification_path_outside_markers():
    # Red today: step 1.5, step 7 and final-verification.md name state.json, rework_task_ids and the
    # last-verification.json record with no marker.
    assert state_prose_errors(SKILL) == []


def test_marker_owner_scan_rejects_another_skills_command(tmp_path):
    # Fixture test of the scan.
    assert foreign_markers(work(tmp_path, "a", f"\n## Q\n\n{QUEUE_MARK}\n\n## H\n\n{HANDOFF_MARK}\n")) == []
    other = work(tmp_path, "b", "\n## Q\n\n> Requires: `plan-tasks.replan` (controller-required).\n",
                 {"n.md": "# N\n\n## R\n\n> Requires: `work.queues` (controller-required).\n"})
    assert [error.split(": ", 1)[1] for error in foreign_markers(other)] == [
        "marker names plan-tasks.replan", "marker names work.queues"]


def test_every_work_marker_names_a_work_command():
    # Regression guard (holds today, vacuously: the gated files carry no marker).
    assert foreign_markers(SKILL) == []


# --- the local loop keeps its roles, gates and rules ---

def test_role_step_scan_rejects_a_marked_duplicated_or_hollow_step(tmp_path):
    # Fixture test of the scan.
    good = "\n## Workflow\n\n### 2.9. Adversarial validation\n\nDispatch Devon once.\n\n#### Telemetry\n\nRows.\n"
    path = work(tmp_path, "good", good) / "SKILL.md"
    assert role_step_errors(path, "### 2.9. ", "Devon") == []
    sub = good.replace("#### Telemetry\n\n", f"#### Telemetry\n\n{QUEUE_MARK}\n\n")
    assert role_step_errors(work(tmp_path, "sub", sub) / "SKILL.md", "### 2.9. ", "Devon") == []
    bad = {"own": (good.replace("validation\n\n", f"validation\n\n{QUEUE_MARK}\n\n"),
                   ["### 2.9. span holds a marked line"]),
           "parent": (good.replace("## Workflow\n\n", f"## Workflow\n\n{QUEUE_MARK}\n\n"),
                      ["### 2.9. span holds a marked line"]),
           "hollow": (good.replace("Dispatch Devon once.", "Skip it.").replace("Rows.", "Devon rows."),
                      ["### 2.9. body does not name Devon"]),
           "near": (good.replace("Devon once", "Devonian once"), ["### 2.9. body does not name Devon"]),
           "twice": (good + good.replace("\n## Workflow\n", ""), ["### 2.9. heading occurs 2 times"]),
           "missing": (good.replace("### 2.9. ", "### 2.95. "), ["### 2.9. heading occurs 0 times"])}
    for name, (body, expected) in bad.items():
        assert role_step_errors(work(tmp_path, name, body) / "SKILL.md", "### 2.9. ", "Devon") == expected, name


@pytest.mark.parametrize(("prefix", "needle"), ROLE_STEPS, ids=[needle for _, needle in ROLE_STEPS])
def test_isolated_roles_and_gates_stay_in_unmarked_local_steps(prefix, needle):
    # Regression guard (holds today: nothing is marked yet); it fails if Tess, the step-2.8 quality gate, Devon,
    # the red check, Ivan, the de-slop pass or Pat's per-task review moves under a controller marker or is dropped.
    assert role_step_errors(SKILL / "SKILL.md", prefix, needle) == []


def test_must_keep_scan_needs_each_rule_verbatim_and_unmarked_in_its_section(tmp_path):
    # Fixture test of the scan.
    rule = "**Total Tess budget:** max 4 dispatches."
    rules = (("### 2.8. ", rule),)
    assert must_keep_errors(work(tmp_path, "good", f"\n### 2.8. Gate\n\n{rule}\n") / "SKILL.md", rules) == []
    bad = {"marked": f"\n### 2.8. Gate\n\n#### Old\n\n{QUEUE_MARK}\n\n{rule}\n",
           "moved": f"\n### 2.8. Gate\n\nNone.\n\n### 2.85. Commit\n\n{rule}\n",
           "edited": f"\n### 2.8. Gate\n\n{rule.replace('4', '5')}\n",
           "comment": f"\n### 2.8. Gate\n\n<!--\n{rule}\n-->\n"}
    for name, body in bad.items():
        assert must_keep_errors(work(tmp_path, name, body) / "SKILL.md", rules) == [f"### 2.8. lost: {rule[:40]}"], name


def test_load_bearing_rules_stay_verbatim_and_unmarked():
    # Regression guard (holds today: the gated body carries every line unmarked): the one-task rule, the
    # 50 000-byte budget, the assumptions footer, the dispatch prologue, the Tess budget, the step-2.8 gate,
    # the red check and the haiku review skip.
    assert must_keep_errors(SKILL / "SKILL.md", MUST_KEEP) == []


def test_preservation_scan_exempts_controller_sections_but_keeps_their_headings(tmp_path):
    # Fixture test of the scan.
    old = ["# Work", "## A", "a1", "a2", "a3", "### 1. Q", "q1", "q2", "q3", "q4", "## B", "b1", "b2", "b3"]
    good = "\n# Work\n\n## A\n\na1\na2\na3\n\n### 1. Q\n\n{q}\n\n## B\n\nb1\nb2\nb3\n"

    def errors(body: str, name: str, exempt: tuple[str, ...] = ("### 1. ",)) -> list[str]:
        return preservation_errors(old, work(tmp_path, name, body) / "SKILL.md", True, exempt)

    assert errors(good.format(q=f"{QUEUE_MARK}\n\nRewritten."), "marked") == []
    assert errors(good.format(q=f"{QUEUE_MARK}\n\nRewritten."), "strict", ()) == ["kept 6 of 10 lines"]
    assert errors(good.format(q="q1").replace("### 1. Q\n", ""), "dropped") == ["heading '### 1. Q' occurs 0 times"]
    assert errors(good.format(q="q1").replace("b2\nb3\n", ""), "gutted") == ["kept 4 of 6 lines"]
    lenient = work(tmp_path, "lenient", good.format(q="q1").replace("b2\nb3\n", "")) / "SKILL.md"
    assert preservation_errors(old, lenient, True, ("### 1. ",), share=0.6) == []
    under = good.format(q="q1").replace("## B\n\n", f"## B\n\n{QUEUE_MARK}\n\n")
    assert errors(under, "under") == ["kept 3 of 6 lines"]
    assert errors(good.format(q="q1") + "\n## A\n\nagain\n", "twice") == ["heading '## A' occurs 2 times"]
    swapped = "\n# Work\n\n## B\n\nb1\nb2\nb3\n\n## A\n\na1\na2\na3\n\n### 1. Q\n"
    assert errors(swapped, "order") == ["gated headings changed their order"]


@pytest.mark.parametrize("rel", TASK_FILES)
def test_adapted_file_keeps_every_heading_and_most_lines_of_the_gated_body(rel):
    # Regression guard (holds today: the files equal the gated commit and nothing is marked). For SKILL.md only
    # unmarked lines count, and the controller sections (claim, queue scan, attempts, sync, handoff, dependency
    # list) leave the denominator while their headings must stay; a gutted skill pasted under a marker fails.
    skill_md = rel.endswith("SKILL.md")
    exempt = CONTROLLER_SECTIONS if skill_md else ()
    assert preservation_errors(baseline_body(rel).splitlines(), SKILLS / rel, skill_md, exempt) == []


@pytest.mark.parametrize("rel", LOOP_REFERENCES)
def test_loop_reference_keeps_its_headings_in_order_and_most_lines_unmarked(rel):
    # Regression guard (holds today); fails when a reference that drives the local loop moves under a marker.
    assert preservation_errors(baseline_body(rel).splitlines(), SKILLS / rel, True, share=0.6) == []


def test_step_share_scan_needs_most_portable_lines_of_each_local_step_in_that_step(tmp_path):
    # Fixture test of the scan.
    old = ["### 4. Handle", "r1", "r2", "Run statectl x.", "### 4.2. Breaker", "b1", "Set `state.stall_reason`.",
           "### 5. Commit", "c1"]
    good = "\n### 4. Handle\n\nr1\nr2\nRun it.\n\n### 4.2. Breaker\n\nb1\n\n### 5. Commit\n\nc1\n"
    assert step_share_errors(old, work(tmp_path, "good", good)) == []
    bad = {"gutted": (good.replace("r2\n", ""), ["### 4. kept 1 of 2 lines"]),
           "moved": (good.replace("\nb1\n", "\n").replace("c1\n", "c1\nb1\n"), ["### 4.2. kept 0 of 1 lines"]),
           "marked": (good.replace("Commit\n\n", f"Commit\n\n{QUEUE_MARK}\n\n"), ["### 5. kept 0 of 1 lines"]),
           "comment": (good.replace("r1\nr2\n", "<!--\nr1\nr2\n-->\n"), ["### 4. kept 0 of 2 lines"])}
    for name, (body, expected) in bad.items():
        assert step_share_errors(old, work(tmp_path, name, body)) == expected, name


def test_each_local_step_keeps_most_of_its_gated_lines_unmarked():
    # Regression guard (holds today: the file equals the gated commit); fails when a local step is emptied.
    assert step_share_errors(baseline_body("work/SKILL.md").splitlines(), SKILL) == []


RULE_TEXT = ("Classify the result with `integrations.classify_runner_result` and act on `integrations.next_action`.\n"
             "On `route_unavailable`, run Pat as the native `autopilot:pat` agent at the same model and record "
             "`route: pat native <model>`; this spends no retry.\n")
