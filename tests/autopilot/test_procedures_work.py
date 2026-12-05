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
    CAPABILITIES, HEADING, OLD_GATE_SHA, OLD_GATE_SIZE, PENDING_ADAPTATION, ROOT, SKILLS, lifecycle_errors,
    marked_lines, marker_of, skill_files, skill_is_gated, split_frontmatter, write_skill,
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
QUEUE_TOKENS = ("task-start", "task-done", "statectl", "attempts[]", "rework_task_ids", "tasks_completed")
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
    ("pending scan", r"\bpending scan\b"), ("after all tasks complete", r"\bafter all tasks complete\b")))
STATE_PROSE = re.compile(r"docs/dev/project-management/autopilot(?![\w-])|last-verification\.json(?!\w)"
                         r"|\bautopilot verify\b|state file|rework_task_ids", re.I)
RUNNER_RULE = {"classify_runner_result": re.compile(r"(?<!\w)classify_runner_result(?!\w)"),
               "next_action": re.compile(r"(?<!\w)next_action(?!\w)"),
               "route_unavailable": re.compile(r"(?<!\w)route_unavailable(?!\w)"),
               "autopilot:pat": re.compile(r"(?<![\w:-])autopilot:pat(?![\w-])"),
               "route: <role> native <model>": re.compile(r"route: \S+ native \S+")}
OLD_TRIGGERS = re.compile(r"\bexits? non-?zero\b", re.I)
OLD_ROW = "Runner unavailable, exit nonzero"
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
)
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


def marker_rows(path: Path, hide_comments: bool = False) -> list[tuple[int, str, list[str]]]:
    """Each body line with the raw marker lines of its enclosing sections (an H1 marker marks nothing)."""
    offset, body = split_frontmatter(path.read_text())
    lines = (visible(body) if hide_comments else body).splitlines()
    levels, stack, rows = heading_levels(lines), [], []
    for index, line in enumerate(lines):
        if index in levels:
            first = next((text for text in lines[index + 1:] if text.strip()), "")
            stack = [entry for entry in stack if entry[0] < levels[index]]
            stack.append((levels[index], first if levels[index] > 1 and marker_of(first) else None))
        rows.append((offset + index + 1, line, [marker for _, marker in stack if marker]))
    return rows


def sections(rows: list[tuple[int, str, list[str]]], prefix: str) -> list[list[tuple[int, str, list[str]]]]:
    return [rows[start:end] for start, end, heading in spans([line for _, line, _ in rows])
            if heading.startswith(prefix)]


def unmarked(skill_dir: Path) -> list[tuple[str, int, str]]:
    return [(name, line_no, line) for name, path in skill_files(skill_dir)
            for line_no, line, markers in marked_lines(path) if not markers]


def step_lines(path: Path) -> list[str]:
    """Unmarked lines inside a numbered workflow step (`### <n>.`, subsections included)."""
    rows = marker_rows(path, hide_comments=True)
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
            for line_no, line, markers in marker_rows(path) if any(token in line for token in tokens)]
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
    found = sections(marker_rows(path, hide_comments=True), prefix)
    if len(found) != 1:
        return [f"{prefix.strip()} heading occurs {len(found)} times"]
    span = found[0][:next((i for i, row in enumerate(found[0]) if i and row[1].startswith("#### ")), len(found[0]))]
    errors = [f"{prefix.strip()} span holds a marked line"] if any(row[2] for row in span) else []
    if not any(re.search(rf"\b{re.escape(needle)}\b", line) for _, line, _ in span[1:]):
        errors.append(f"{prefix.strip()} body does not name {needle}")
    return errors


def must_keep_errors(path: Path, rules: tuple[tuple[str, str], ...]) -> list[str]:
    rows = marker_rows(path, hide_comments=True)
    return [f"{prefix.strip()} lost: {rule[:40]}" for prefix, rule in rules
            if not any(line == rule and not markers for section in sections(rows, prefix)
                       for _, line, markers in section)]


def preservation_errors(old: list[str], path: Path, skill_md: bool, exempt: tuple[str, ...] = ()) -> list[str]:
    """Each gated heading once outside fences and in order (SKILL.md); >= 70% of the other gated lines kept,
    for SKILL.md only unmarked ones; lines of `exempt` gated sections leave the denominator."""
    rows = marker_rows(path, hide_comments=True)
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
    if not content or len(kept) < 0.7 * len(content):
        errors.append(f"kept {len(kept)} of {len(content)} lines")
    return errors


def evidence_errors(skill_dir: Path) -> list[str]:
    lines = step_lines(skill_dir / "SKILL.md") + [""]
    final = skill_dir / "references" / "final-verification.md"
    if final.is_file():
        lines += [line for _, line, markers in marker_rows(final, hide_comments=True) if not markers]
    blocks = re.split(r"\n\s*\n", "\n".join(lines))
    if any(affirmed(block, RUN_VERIFICATION) and affirmed(block, EVIDENCE) for block in blocks):
        return []
    return ["no unmarked verification paragraph affirms run_verification output as the evidence"]


def rule_holds(span: list[tuple[int, str, list[str]]]) -> bool:
    text = "\n".join(line for _, line, markers in span if not markers)
    return (all(affirmed(text, pattern) for pattern in RUNNER_RULE.values())
            and not any(OLD_TRIGGERS.search(line) for _, line, _ in span))


def runner_rule_errors(path: Path) -> list[str]:
    rows = marker_rows(path, hide_comments=True)
    errors = [] if any(rule_holds(rows[start:end]) for start, end, _ in spans([line for _, line, _ in rows])) else [
        "no section states the runner auth rule unmarked and free of exit-code triggers"]
    if any(OLD_ROW in line for _, line, markers in rows if not markers):
        errors.append("the old runner-failure trigger row is still unmarked")
    return errors


def helper_errors(skill_dir: Path, plugin_root: Path) -> list[str]:
    """No unmarked host path; every unmarked `.py`/`.sh` path (a token with `/`) is a file shipped in the plugin,
    named relative to the skill folder. A bare script name is prose (a kept heading names `render_prompt.py`)."""
    errors, root = [], plugin_root.resolve()
    for name, line_no, line in unmarked(skill_dir):
        if HOST.search(line):
            errors.append(f"{name}:{line_no}: names a host path")
        for token in FILE_TOKEN.findall(line):
            target = (skill_dir / token).resolve()
            if "/" in token and (any(char in token for char in "${}~") or not target.is_file()
                                 or root not in target.parents):
                errors.append(f"{name}:{line_no}: {token} is not a shipped file")
    return errors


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
              "Pick the next task (never skip one).": "next task", "Done; pick the next task.": "next task"}
    for index, (text, label) in enumerate(banned.items()):
        found = next_task_errors(work(tmp_path, f"bad{index}", f"\n## Run\n\n{text}\n"))
        assert [error.split(": ", 1)[1] for error in found] == [label], text
    near = work(tmp_path, "near", "\n## Run\n\nThe nexttask flag and pending-tasks.md and a first available tasker.\n")
    assert next_task_errors(near) == []
    ref = work(tmp_path, "ref", "", {"loop.md": "# L\n\n## Q\n\nPick the next task.\n"})
    assert [error.split(":")[0] for error in next_task_errors(ref)] == ["work/references/loop.md"]


def test_work_never_selects_or_scans_for_the_next_task_outside_a_marked_section():
    # Red today: step 1 scans `state.tasks` for pending tasks and the loop pseudo-code iterates them, unmarked.
    assert next_task_errors(SKILL) == []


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


# --- verification evidence and the step-5.7 runner auth rule ---

def test_evidence_scan_needs_run_verification_and_evidence_in_one_unmarked_paragraph(tmp_path):
    # Fixture test of the scan.
    text = "Run `run_verification` from `../../scripts/verification.py`; keep its real output as the evidence.\n"
    assert evidence_errors(work(tmp_path, "skill", f"\n## Workflow\n\n### 7. Verify\n\n{text}")) == []
    final = {"final-verification.md": f"# F\n\n## What to run\n\n{text}"}
    assert evidence_errors(work(tmp_path, "final", "", final)) == []
    bad = {"negated": "Never trust `run_verification`; evidence is not needed.\n",
           "split": "Run `run_verification`.\n\nKeep the evidence.\n",
           "near": text.replace("`run_verification`", "`rerun_verification`"),
           "plural": text.replace("`run_verification`", "`run_verifications`"),
           "marked": f"{QUEUE_MARK}\n\n{text}", "comment": f"<!-- {text} -->\n", "empty": ""}
    for name, body in bad.items():
        assert len(evidence_errors(work(tmp_path, name, f"\n## Workflow\n\n### 7. Verify\n\n{body}"))) == 1, name
    assert len(evidence_errors(work(tmp_path, "notes", f"\n## Notes\n\n{text}"))) == 1
    other_ref = {"gate-failure.md": f"# G\n\n## Run\n\n{text}"}
    assert len(evidence_errors(work(tmp_path, "other", "", other_ref))) == 1
    marked_final = {"final-verification.md": f"# F\n\n## What to run\n\n{QUEUE_MARK}\n\n{text}"}
    assert len(evidence_errors(work(tmp_path, "marked-final", "", marked_final))) == 1


def test_verification_evidence_is_the_real_run_verification_output():
    # Red today: step 7 and final-verification.md run `autopilot verify` and never name run_verification.
    assert (PLUGIN / "scripts" / "verification.py").is_file()
    assert evidence_errors(SKILL) == []


RULE_TEXT = ("Classify the result with `integrations.classify_runner_result` and act on `integrations.next_action`.\n"
             "On `route_unavailable`, run Pat as the native `autopilot:pat` agent at the same model and record "
             "`route: pat native <model>`; this spends no retry.\n")


def runner_errors(tmp_path: Path, name: str, text: str) -> list[str]:
    return runner_rule_errors(work(tmp_path, name, "", {"per-task-review.md": text}) / "references" / "per-task-review.md")


def test_runner_rule_scan_needs_every_literal_in_one_clean_unmarked_section(tmp_path):
    # Fixture test of the scan.
    resume = "\n## Resume failure\n\nA `-R` dispatch that exits non-zero takes the fallback.\n"
    good = f"# Review\n\n## Runner failure\n\n{RULE_TEXT}{resume}"
    assert runner_errors(tmp_path, "good", good) == []
    missing = "no section states the runner auth rule unmarked and free of exit-code triggers"
    for index, literal in enumerate(("`integrations.classify_runner_result`", "`integrations.next_action`",
                                     "`route_unavailable`", "`autopilot:pat`", "`route: pat native <model>`")):
        assert runner_errors(tmp_path, f"drop{index}", good.replace(literal, "it")) == [missing], literal
    bad = {"negated": good.replace("Classify the result", "Never classify the result"),
           "near": good.replace("`autopilot:pat`", "`autopilot:patrol`"),
           "bare-route": good.replace("`route: pat native <model>`", "the route"),
           "triggers": good.replace("this spends", "a run that exits non-zero spends"),
           "marked": good.replace("failure\n\nClassify", f"failure\n\n{QUEUE_MARK}\n\nClassify")}
    for name, text in bad.items():
        assert runner_errors(tmp_path, name, text) == [missing], name
    row = "- **Runner unavailable, exit nonzero, or output file missing/empty** — retry ONCE.\n"
    assert runner_errors(tmp_path, "row", f"{good}\n## Result handling\n\n{row}") == [
        "the old runner-failure trigger row is still unmarked"]
    assert runner_errors(tmp_path, "row-marked", f"{good}\n## Result handling\n\n{QUEUE_MARK}\n\n{row}") == []
    assert runner_errors(tmp_path, "empty", "") == [missing]


def test_pat_runner_auth_failure_routes_to_the_native_agent_at_the_same_model():
    # Red today: per-task-review.md retries on "Runner unavailable, exit nonzero" and names no runner rule.
    assert runner_rule_errors(SKILL / "references" / "per-task-review.md") == []


# --- helpers, host paths and compatibility ---

def test_helper_scan_rejects_host_paths_and_unshipped_or_escaping_script_paths(tmp_path):
    # Fixture test of the scan.
    plugin = tmp_path / "plugin"
    (plugin / "scripts").mkdir(parents=True)
    for shipped in ("verification.py", "autopilot.py"):  # autopilot.py: the portable header names it
        (plugin / "scripts" / shipped).write_text("")
    (tmp_path / "outside").mkdir()
    (tmp_path / "outside" / "x.py").write_text("")
    good = ("\n## Verify\n\nRun `python3 ../../scripts/verification.py`; the render_prompt.py helper is prose.\n"
            f"\n## Queue\n\n{QUEUE_MARK}\n\nRun ${{CLAUDE_PLUGIN_ROOT}}/skills/work/scripts/render_prompt.py and "
            "read ~/.claude/x.\n")
    assert helper_errors(write_skill(plugin / "skills", "work", good), plugin) == []
    bad = {"Run `scripts/render_prompt.py`.": ["scripts/render_prompt.py is not a shipped file"],
           "Run `../../scripts/missing.py`.": ["../../scripts/missing.py is not a shipped file"],
           "Run ../../../outside/x.py now.": ["../../../outside/x.py is not a shipped file"],
           "Read ${CLAUDE_PLUGIN_ROOT}/agents/pat.md.": ["names a host path"],
           "Read ${CLAUDE_SKILL_DIR}/references/x.md.": ["names a host path"],
           "Read $HOME/.claude/hooks/x.json.": ["names a host path"],
           "Run ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/parse_review.py.": [
               "names a host path", "${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/parse_review.py is not a shipped file"]}
    for index, (text, messages) in enumerate(bad.items()):
        skill = write_skill(plugin / f"skills{index}", "work", f"\n## Plain\n\n{text}\n")
        assert [error.split(": ", 1)[1] for error in helper_errors(skill, plugin)] == messages, text
    ref = write_skill(plugin / "skills-ref", "work", "", {"n.md": "# N\n\n## R\n\nRun `scripts/x.sh`.\n"})
    assert [error.split(":")[0] for error in helper_errors(ref, plugin)] == ["work/references/n.md"]
    bare = tmp_path / "bare"
    found = helper_errors(write_skill(bare / "skills", "work", good), bare)
    assert [error.split(": ", 1)[1] for error in found] == ["../../scripts/autopilot.py is not a shipped file",
                                                            "../../scripts/verification.py is not a shipped file"]


def test_no_unshipped_helper_or_host_path_outside_a_marked_section():
    # Red today: the gated text runs ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/*.py helpers, and work ships no
    # scripts/ directory.
    assert helper_errors(SKILL, PLUGIN) == []


def test_compatibility_scan_rejects_unshipped_environment_and_host_paths():
    # Fixture test of the scan.
    def text(claim: str) -> str:
        return f"---\nname: work\n{claim}description: x\n---\n\nBody with scripts/ and autoclaude.\n"

    assert compatibility_errors(text("compatibility: Python 3 and a host that runs native sub-agents.\n")) == []
    assert compatibility_errors(text("compatibility: Python 3; Bobcat CI works.\n")) == []
    assert compatibility_errors(text("")) == []
    for claim, expected in (
            ("compatibility: Requires Bob personal Claude/autoclaude environment.\n",
             ["autoclaude", "personal claude", "bob", "personal"]),
            ("compatibility: >-\n  Needs the bundled scripts/render_prompt.py helper.\n", ["scripts/"]),
            ("compatibility: Reads ~/.claude/settings and ${CLAUDE_PLUGIN_ROOT}/x.\n",
             ["~/.claude", "${claude_plugin_root}"]),
            ("compatibility: Runs under the autopilot loop wrapper.\n", ["wrapper"])):
        assert compatibility_errors(text(claim)) == expected, claim


def test_compatibility_claims_no_unshipped_environment_or_helper():
    # Red today: the gated frontmatter claims "Bob personal Claude/autoclaude environment".
    assert compatibility_errors((SKILL / "SKILL.md").read_text()) == []
