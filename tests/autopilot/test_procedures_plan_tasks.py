"""Adapted skill: plan-tasks (AP00015 task 8).

Skill-specific rules from design §2 (command table), §3 (per-skill table, plan-tasks row) and §6 (D1-D3 prose:
the step-4.5 byte pre-check). The generic header, lifecycle, placeholder and marker scans live in
test_procedures.py; the render_local_plan / split_by_prompt_bytes / replan_budget function regressions live
there too. These tests do not skip a gated skill, so they stay red until the adaptation lands, except the
ones whose comment names them a regression guard that already holds."""

from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path

import pytest
from procedure_checks import (
    CAPABILITIES, HEADING, OLD_GATE_SHA, OLD_GATE_SIZE, ROOT, SKILLS, marked_lines, marker_of, skill_files,
    split_frontmatter, write_skill,
)

SKILL = SKILLS / "plan-tasks"
PLUGIN = SKILLS.parent
GATED_COMMIT = "601a97b6c56b319c16e034da058d1e9180398155"
TASK_FILES = ["plan-tasks/SKILL.md", "plan-tasks/references/task-examples.md",
              "plan-tasks/references/design-rationale.md"]
PERSIST = "> Requires: `plan-tasks.persist-tasks` (controller-required)."
REPLAN_REQUIRES = "> Requires: `plan-tasks.replan` (controller-required)."
REPLAN_POLICY = "> Policy reference: `plan-tasks.replan` (controller-required); not executable here."
REPLAN = {REPLAN_REQUIRES, REPLAN_POLICY}
RENDERER = re.compile(r"(?<![\w.])reports\.render_local_plan\b")
PLAN_PATH = re.compile(r"(?<![\w./-])plans/<prd-stem>-tasks\.md")
PATH_CHARS = r"[\w./${}~-]"
FILE_TOKEN = re.compile(rf"(?<!{PATH_CHARS}){PATH_CHARS}*[\w-]\.(?:py|sh)\b")
COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.S)
NEGATION = re.compile(r"\b(?:never|not|no longer|obsolete|don't|do not)\b", re.I)
STEP = re.compile(r"### \d+(?:\.\d+)?\.\s")
SPLIT = re.compile(r"\bsplit_by_prompt_bytes\b")
HOME_CLAUDE = re.compile(r"(?:~|\$HOME|\$\{HOME\})/\.claude\b")
STATE_PROSE = re.compile(r"docs/dev/project-management/autopilot(?![\w-])|state file|replan[- ]context", re.I)
# The one exemption from the helper scan: a ```json example's `files` array is the planned project's write
# set (step 4 defines the key), never a helper this skill runs.
FILES_ARRAY = re.compile(r'"files":\s*\[[^\]]*\]')
UNMARKED_STEPS = ("### 1. ", "### 2. ", "### 3. ", "### 4.5. ", "### 4.6. ", "### 4.7. ", "### 5.5. ", "### 6. ")
# Gated rule lines a correct adaptation has no reason to touch: no host path, no statectl, no replan context.
MUST_KEEP = (
    ("### 4. ", "**The `Contract` and `Acceptance criteria` sections are mandatory and must be"),
    ("### 4.5. ", "- `55000`: overhead constant for system prompt + tool defs + skill texts on the current "
                  "work-tier model (see \"Overhead re-derivation\" under Estimator caveats for provenance)."),
    ("### 4.6. ", "1. **File boundary first.** Split into one task per file. The PRD slice prorates equally; "
                  "the 55K overhead applies once per task. Re-estimate each subtask."),
    ("### 4.6. ", "3. **One split attempt only.** If a task still exceeds the threshold after splitting, mark "
                  "the PRD as stalled (use the threshold value in the stall_reason)."),
    ("### 4.7. ", "**Legal `tier_reason` values.** The classifier emits exactly one of `test_port`, `packaging`, "
                  "`contract`, `algorithmic_risk`, `mechanical`, `default` or `floor`; any other value in a plan "
                  "is corrupt state, not a new reason."),
    ("### 4.7. ", "**What the classifier does with those inputs**, in precedence order: a file slice that is all "
                  "test paths gives `sonnet` / `test_port`, and a slice that is all test or packaging paths gives "
                  "`sonnet` / `packaging`. Then `contract_edit` gives `opus` / `contract`, and `algorithmic_risk` "
                  "gives `opus` / `algorithmic_risk`. Then the mechanical row gives `haiku` / `mechanical`, and "
                  "everything left gives `sonnet` / `default`. Last, the `default_model` floor raises the tier "
                  "when the floor is higher, reporting `floor` when it does."),
    ("### 4.7. ", "qwen_eligible = task is backend (not UI) AND model in {haiku, sonnet} AND files_touched == 1 "
                  "AND task edits no public contract"),
)
# The first six are the original substring bans; the rest are word-aware.
BANNED_CLAIMS = tuple((label, re.compile(pattern)) for label, pattern in (
    ("autoclaude", r"autoclaude"), ("personal claude", r"personal claude"), ("scripts/", r"scripts/"),
    ("~/.claude", r"~/\.claude"), ("${claude_plugin_root}", r"\$\{claude_plugin_root\}"),
    ("${claude_skill_dir}", r"\$\{claude_skill_dir\}"), ("bob", r"\bbob\b"), ("dotfiles", r"\bdotfiles\b"),
    ("$home/.claude", r"\$\{?home\}?/\.claude"), ("wrapper", r"\bwrappers?\b"), ("personal", r"\bpersonal\b")))


def number(value: str) -> re.Pattern:
    return re.compile(rf"(?<!\d){value}(?!\d)")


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
    """Every section (heading row to its span end) whose heading starts with `prefix`, outside fenced code."""
    return [rows[start:end] for start, end, heading in spans([line for _, line, _ in rows])
            if heading.startswith(prefix)]


def cover_errors(path: Path, tokens: tuple[str, ...], accepted: set[str]) -> tuple[int, list[str]]:
    """(lines naming a token, those not inside a section whose marker line is one of `accepted`)."""
    hits = [(line_no, line, markers) for line_no, line, markers in marker_rows(path)
            if any(token in line for token in tokens)]
    return len(hits), [f"{line_no}: {line.strip()}" for line_no, line, markers in hits
                       if not accepted.intersection(markers)]


def unmarked(skill_dir: Path, only_skill_md: bool = False) -> list[tuple[str, int, str]]:
    return [(name, line_no, line) for name, path in skill_files(skill_dir)
            if not only_skill_md or name.endswith("/SKILL.md")
            for line_no, line, markers in marked_lines(path) if not markers]


def step_lines(path: Path) -> list[str]:
    """Unmarked lines inside a numbered workflow step (`### <n>.`, subsections included)."""
    rows = marker_rows(path, hide_comments=True)
    inside = {index for start, end, heading in spans([line for _, line, _ in rows]) if STEP.match(heading)
              for index in range(start, end)}
    return [rows[index][1] for index in sorted(inside) if not rows[index][2]]


def local_plan_errors(skill_dir: Path) -> list[str]:
    lines = step_lines(skill_dir / "SKILL.md")
    errors = [f"no unmarked step line names {label}" for label, pattern in
              (("reports.render_local_plan", RENDERER), ("plans/<prd-stem>-tasks.md", PLAN_PATH))
              if not any(pattern.search(line) for line in lines)]
    if not errors and not any(RENDERER.search(line) and PLAN_PATH.search(line) and not NEGATION.search(line)
                              for line in lines):
        errors.append("no unmarked step line names both literals without a negation")
    return errors


def step_errors(path: Path) -> list[str]:
    rows, errors = marker_rows(path, hide_comments=True), []
    for prefix in UNMARKED_STEPS:
        found = sections(rows, prefix)
        if len(found) != 1:
            errors.append(f"{prefix.strip()} heading occurs {len(found)} times")
        elif found[0][0][2]:
            errors.append(f"{prefix.strip()} heading is marked")
    return errors


def local_step_errors(path: Path, prefix: str, needles: tuple[str, ...], marked_subsections: bool = False) -> list[str]:
    """With `marked_subsections`, a `####` subsection may carry a controller marker (step 5.5's check-plan run
    reads controller state); the step's own body before it stays unmarked and must name every needle."""
    found = sections(marker_rows(path, hide_comments=True), prefix)
    if len(found) != 1:
        return [f"{prefix.strip()} heading occurs {len(found)} times"]
    span = found[0]
    if marked_subsections:
        span = span[:next((i for i, row in enumerate(span) if i and row[1].startswith("#### ")), len(span))]
    errors = [f"{prefix.strip()} span holds a marked line"] if any(row[2] for row in span) else []
    body = [line for _, line, _ in span[1:]]
    return errors + [f"{prefix.strip()} body does not name {needle}" for needle in needles
                     if not any(re.search(rf"\b{re.escape(needle)}\b", line) for line in body)]


def must_keep_errors(path: Path, rules: tuple[tuple[str, str], ...]) -> list[str]:
    rows = marker_rows(path, hide_comments=True)
    return [f"{prefix.strip()} lost: {rule}" for prefix, rule in rules
            if not any(line == rule and not markers for section in sections(rows, prefix)
                       for _, line, markers in section)]


def precheck_errors(path: Path) -> list[str]:
    found = sections(marker_rows(path, hide_comments=True), "### 4.5.")
    assert found, f"{path}: no heading starts with '### 4.5.'"
    errors = [] if len(found) == 1 else [f"step 4.5 heading occurs {len(found)} times"]
    if any(markers for _, _, markers in found[0]):
        errors.append("step 4.5 holds a marked line")
    lines = [line for _, line, _ in found[0]]
    block, fence_start = None, None
    for index, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            fence_start = index if fence_start is None else None
        elif fence_start is not None and block is None and re.search(r"estimated_tokens\s*=", line):
            close = next((i for i in range(index, len(lines)) if lines[i].lstrip().startswith("```")), len(lines))
            block = (fence_start, close)
    if block is None:
        return errors + ["no fenced estimated_tokens formula in step 4.5"]
    for label, pattern in (("split_by_prompt_bytes", SPLIT), ("45000", number("45000"))):
        first = next((index for index, line in enumerate(lines) if pattern.search(line)), None)
        if first is None or first > block[0]:
            errors.append(f"{label} is not named before the formula block")
    if not any(number("55000").search(line) for line in lines[block[0]:block[1]]):
        errors.append("the formula block lost the 55000 overhead")
    errors.extend(f"the formula block lost {term}" for term in ("prd_slice_bytes/4", "plan_text_bytes/4")
                  if not any(term in line for line in lines[block[0]:block[1]]))
    if any(NEGATION.search(line) for line in lines if SPLIT.search(line) or number("45000").search(line)):
        errors.append("step 4.5 negates the byte pre-check")
    return errors


def helper_errors(skill_dir: Path, plugin_root: Path) -> list[str]:
    """Unmarked `.py`/`.sh` names must be shipped files; no unmarked `~/.claude` path; no runnable list-prds.sh."""
    errors, root = [], plugin_root.resolve()
    for name, path in skill_files(skill_dir):
        fence, json_fence = False, False
        for line_no, line, markers in marked_lines(path):
            opens = line.lstrip().startswith("```")
            json_fence = (line.strip() == "```json") if opens and not fence else json_fence
            fence = fence != opens
            if markers:
                continue
            if fence and not opens and "list-prds.sh" in line:
                errors.append(f"{name}:{line_no}: list-prds.sh runs outside a marked section")
            if HOME_CLAUDE.search(line):
                errors.append(f"{name}:{line_no}: names a ~/.claude path")
            for token in FILE_TOKEN.findall(FILES_ARRAY.sub("", line) if fence and json_fence else line):
                target = (skill_dir / token).resolve()
                if any(char in token for char in "${}~") or not target.is_file() or root not in target.parents:
                    errors.append(f"{name}:{line_no}: {token} is not a shipped file")
    return errors


def state_prose_errors(skill_dir: Path) -> list[str]:
    return [f"{name}:{line_no}: {line.strip()}" for name, line_no, line in unmarked(skill_dir)
            if STATE_PROSE.search(line)]


def foreign_markers(skill_dir: Path) -> list[str]:
    owner = {command["id"]: command["skill"] for command in CAPABILITIES}
    return [f"{name}:{line_no}: marker names {found[0]}" for name, path in skill_files(skill_dir)
            for line_no, line, _ in marked_lines(path)
            if (found := marker_of(line)) and owner.get(found[0]) != skill_dir.name]


def compatibility_errors(skill_md_text: str) -> list[str]:
    offset = split_frontmatter(skill_md_text)[0]
    claim, inside = [], False
    for line in skill_md_text.splitlines()[:offset]:
        inside = line.startswith("compatibility:") or (inside and line[:1] in (" ", "\t"))
        if inside:
            claim.append(line)
    text = " ".join(claim).lower()
    return [label for label, pattern in BANNED_CLAIMS if pattern.search(text)]


def preservation_errors(old: list[str], path: Path, skill_md: bool) -> list[str]:
    """SKILL.md: each gated heading once outside fences, in gated order, and kept lines counted unmarked only."""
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
    content = [line for index, line in enumerate(old) if line.strip() and index not in headings]
    kept = [line for line in content if line in new]
    if not content or len(kept) < 0.7 * len(content):
        errors.append(f"kept {len(kept)} of {len(content)} lines")
    return errors


def baseline_body(rel: str) -> str:
    old = subprocess.run(["git", "-C", str(ROOT), "show", f"{GATED_COMMIT}:plugins/autopilot/skills/{rel}"],
                         capture_output=True, check=True, timeout=60).stdout
    if not rel.endswith("SKILL.md"):
        return old.decode()
    end = old.index(b"\n---\n", 4) + len(b"\n---\n")
    assert hashlib.sha256(old[end:end + OLD_GATE_SIZE]).hexdigest() == OLD_GATE_SHA
    return old[end + OLD_GATE_SIZE:].decode()


def line_of(path: Path, needle: str) -> int:
    return next(index for index, line in enumerate(path.read_text().splitlines(), 1) if needle in line)


def workflow(tmp_path: Path, name: str, text: str) -> Path:
    return write_skill(tmp_path / name, "plan-tasks", f"\n## Workflow\n\n{text}") / "SKILL.md"


def test_command_availability_matches_the_design_table():
    # Regression guard (holds today): the availability words the markers below pin.
    table = {command["id"]: command["availability"] for command in CAPABILITIES if command["skill"] == "plan-tasks"}
    assert table == {"plan-tasks.plan": "local", "plan-tasks.persist-tasks": "controller-required",
                     "plan-tasks.replan": "controller-required"}


def test_local_plan_scan_needs_both_literals_on_one_unmarked_step_line(tmp_path):
    good = "\n## Workflow\n\n### 4. Create tasks\n\nRender with `reports.render_local_plan` into `plans/<prd-stem>-tasks.md`.\n"
    assert local_plan_errors(write_skill(tmp_path / "good", "plan-tasks", good)) == []
    sub = good.replace("\n\nRender", "\n\n#### Plan file\n\nRender")
    assert local_plan_errors(write_skill(tmp_path / "sub", "plan-tasks", sub)) == []
    marked = good.replace("### 4. Create tasks\n\n", f"### 4. Create tasks\n\n{PERSIST}\n\n")
    assert len(local_plan_errors(write_skill(tmp_path / "marked", "plan-tasks", marked))) == 2
    near_misses = ("`reports.render_local_plans` into `plans/<prd-stem>-tasks.md`",
                   "`render_local_plan` into `plans/<prd-stem>-tasks.md`",
                   "`reports.render_local_plan` into `docs/plans/<prd-stem>-tasks.md`",
                   "`reports.render_local_plan` into `plans/<prd>-tasks.md`",
                   "`reports.render_local_plan`.\nWrite `plans/<prd-stem>-tasks.md`",
                   "Never call `reports.render_local_plan` and never write `plans/<prd-stem>-tasks.md`",
                   "`reports.render_local_plan` into `plans/<prd-stem>-tasks.md` is obsolete")
    for index, near in enumerate(near_misses):
        skill = write_skill(tmp_path / f"near{index}", "plan-tasks", f"\n## Workflow\n\n### 4. Create\n\n{near}.\n")
        assert len(local_plan_errors(skill)) == 1, near
    for name, body in (("empty", ""), ("reference", "\n## Reference Files\n\n- reports.render_local_plan, "
                                                     "plans/<prd-stem>-tasks.md\n"),
                       ("comment", good.replace("Render", "<!-- Render").replace(".md`.", ".md`. -->"))):
        assert len(local_plan_errors(write_skill(tmp_path / name, "plan-tasks", body))) == 2, name


def test_skill_renders_the_local_plan_into_the_plans_path_outside_marked_sections():
    # Red today: the gated SKILL.md names neither literal.
    assert local_plan_errors(SKILL) == []


def test_step_heading_scan_rejects_marked_duplicate_and_missing_steps(tmp_path):
    steps = "".join(f"{prefix}Step\n\nDo it.\n\n" for prefix in UNMARKED_STEPS)
    assert step_errors(workflow(tmp_path, "good", f"{steps}### 4. Create\n\n{PERSIST}\n\n")) == []
    own = steps.replace("### 6. Step\n\n", f"### 6. Step\n\n{PERSIST}\n\n")
    assert step_errors(workflow(tmp_path, "own", own)) == ["### 6. heading is marked"]
    assert step_errors(workflow(tmp_path, "inherited", f"{PERSIST}\n\n{steps}")) == [
        f"{prefix.strip()} heading is marked" for prefix in UNMARKED_STEPS]
    assert step_errors(workflow(tmp_path, "twice", f"{steps}### 4.5. Again\n\n")) == ["### 4.5. heading occurs 2 times"]
    missing = steps.replace("### 3. ", "### 3.1. ")
    assert step_errors(workflow(tmp_path, "missing", missing)) == ["### 3. heading occurs 0 times"]


def test_planning_step_headings_occur_once_and_unmarked():
    # Regression guard (holds today: nothing is marked yet); it fails if a planning step moves under a marker or
    # a decoy copy of a step appears.
    assert step_errors(SKILL / "SKILL.md") == []


def test_marker_cover_scan_accepts_only_the_named_marker(tmp_path):
    body = ("\n## Workflow\n\n### 4. Create\n\n{marker}\n\nRun task-add per task.\n\n#### Rollback\n\n"
            "Then statectl tasks-clear; replan-context.md is read.\n")
    cases = {PERSIST: (0, 1), REPLAN_REQUIRES: (2, 0), REPLAN_POLICY: (2, 0),
             "> Policy reference: `plan-tasks.persist-tasks` (controller-required); not executable here.": (2, 1),
             "> Requires: `plan-tasks.replan` (local).": (2, 1),
             "> Requires: `plan-tasks.replan-all` (controller-required).": (2, 1), "Plain prose.": (2, 1)}
    for index, (marker, (persist_bad, replan_bad)) in enumerate(cases.items()):
        path = write_skill(tmp_path / str(index), "plan-tasks", body.format(marker=marker)) / "SKILL.md"
        hits, errors = cover_errors(path, ("task-add", "statectl"), {PERSIST})
        assert (hits, len(errors)) == (2, persist_bad), marker
        assert len(cover_errors(path, ("replan-context",), REPLAN)[1]) == replan_bad, marker
    h1 = write_skill(tmp_path / "h1", "plan-tasks", f"\n# Plan\n\n{PERSIST}\n\nRun task-add.\n") / "SKILL.md"
    assert cover_errors(h1, ("task-add",), {PERSIST}) == (1, [f"{line_of(h1, 'Run task-add')}: Run task-add."])
    empty = write_skill(tmp_path / "empty", "plan-tasks", "") / "SKILL.md"
    assert cover_errors(empty, ("task-add",), {PERSIST}) == (0, [])


@pytest.mark.parametrize(("tokens", "accepted"), [(("task-add", "statectl"), {PERSIST}), (("replan-context",), REPLAN)],
                         ids=["persist-tasks", "replan"])
def test_persistence_and_replan_sections_carry_their_controller_marker(tokens, accepted):
    # Red today: the gated SKILL.md has the tokens but no section marker.
    hits, errors = cover_errors(SKILL / "SKILL.md", tokens, accepted)
    assert hits > 0, f"SKILL.md no longer names {tokens}; the persistence or replan rules were dropped"
    assert errors == []


def test_state_prose_scan_rejects_state_paths_and_replan_context_outside_markers(tmp_path):
    good = ("\n## Plan\n\nRender into `plans/<prd-stem>-tasks.md`; read `docs/dev/project-management/prds/`.\n"
            f"\n## Persist\n\n{PERSIST}\n\nWrite docs/dev/project-management/autopilot/state.json, the state file;"
            " read the replan context.\n")
    assert state_prose_errors(write_skill(tmp_path / "good", "plan-tasks", good)) == []
    for index, text in enumerate(("Read `docs/dev/project-management/autopilot/split-notes/x.md`.",
                                  "Append each task to the autopilot State File.",
                                  "Delete the replan context file.", "Delete `replan-context.md`.")):
        assert len(state_prose_errors(write_skill(tmp_path / str(index), "plan-tasks", f"\n## P\n\n{text}\n"))) == 1
    ref = write_skill(tmp_path / "ref", "plan-tasks", good, {"notes.md": "# N\n\n## R\n\nUpdate the state file.\n"})
    assert len(state_prose_errors(ref)) == 1


def test_no_unmarked_line_names_the_state_file_or_replan_context():
    # Red today: Dependencies, step 2.5, steps 3-5.5 name state.json, replan-context.md and autopilot/ paths
    # with no marker.
    assert state_prose_errors(SKILL) == []


def test_marker_owner_scan_rejects_another_skills_command(tmp_path):
    own = write_skill(tmp_path / "a", "plan-tasks", f"\n## Persist\n\n{PERSIST}\n\nRun task-add.\n")
    assert foreign_markers(own) == []
    queue = write_skill(tmp_path / "b", "plan-tasks", "\n## Q\n\n> Requires: `work.queue` (controller-required).\n",
                        {"notes.md": "# N\n\n## R\n\n> Requires: `plan-tasks.replans` (controller-required).\n"})
    assert [error.split(": ", 1)[1] for error in foreign_markers(queue)] == [
        "marker names work.queue", "marker names plan-tasks.replans"]


def test_every_plan_tasks_marker_names_a_plan_tasks_command():
    # Regression guard (holds today, vacuously: the gated files carry no marker).
    assert foreign_markers(SKILL) == []


def test_precheck_scan_needs_the_byte_split_before_the_formula_block(tmp_path):
    pre = "Pre-check each dispatch with `reports.split_by_prompt_bytes` against 45000 bytes.\n\n"
    formula = ("```\nestimated_tokens = sum(file_bytes/4)\n                 + prd_slice_bytes/4\n"
               "                 + plan_text_bytes/4\n                 + 55000\n```\n\n")
    tail = "### 4.6. Split\n\nLater: split_by_prompt_bytes at 45000.\n"

    def errors(text: str, name: str) -> list[str]:
        return precheck_errors(workflow(tmp_path, name, text))

    assert errors(f"### 4.5. Estimate\n\n{pre}{formula}{tail}", "good") == []
    assert len(errors(f"### 4.5. Estimate\n\n{formula}{pre}{tail}", "after")) == 2
    assert errors(f"### 4.5. Estimate\n\n{pre.replace('45000', '450000')}{formula}", "near") == [
        "45000 is not named before the formula block"]
    assert errors(f"### 4.5. Estimate\n\n{pre.replace('split_by_', 'resplit_by_')}{formula}", "prefix") == [
        "split_by_prompt_bytes is not named before the formula block"]
    assert errors(f"### 4.5. Estimate\n\n{pre}{formula.replace('55000', '65000')}", "overhead") == [
        "the formula block lost the 55000 overhead"]
    assert errors(f"### 4.5. Estimate\n\n{pre}{formula.replace('+ plan_text_bytes/4', '')}", "plan") == [
        "the formula block lost plan_text_bytes/4"]
    assert len(errors(f"### 4.5. Estimate\n\n{formula}{tail}", "next")) == 2
    assert errors(f"### 4.5. Estimate\n\n{pre}", "noblock") == ["no fenced estimated_tokens formula in step 4.5"]
    with pytest.raises(AssertionError, match="no heading starts with"):
        errors(f"### 4.4. Other\n\n{pre}{formula}", "missing")


def test_precheck_scan_rejects_a_marked_duplicated_or_negated_step_4_5(tmp_path):
    pre = "Pre-check each dispatch with `reports.split_by_prompt_bytes` against 45000 bytes.\n\n"
    formula = ("```\nestimated_tokens = sum(file_bytes/4)\n                 + prd_slice_bytes/4\n"
               "                 + plan_text_bytes/4\n                 + 55000\n```\n\n")
    step = f"### 4.5. Estimate\n\n{pre}{formula}"
    assert precheck_errors(workflow(tmp_path, "own", step.replace("\n\n", f"\n\n{PERSIST}\n\n", 1))) == [
        "step 4.5 holds a marked line"]
    assert precheck_errors(workflow(tmp_path, "parent", f"{PERSIST}\n\n{step}")) == ["step 4.5 holds a marked line"]
    assert precheck_errors(workflow(tmp_path, "sub", f"{step}#### Old\n\n{PERSIST}\n\nText.\n")) == [
        "step 4.5 holds a marked line"]
    assert precheck_errors(workflow(tmp_path, "twice", step + step)) == ["step 4.5 heading occurs 2 times"]
    negated = ("Do not run `reports.split_by_prompt_bytes`; the old 45000-byte limit no longer applies.\n\n",
               "Run `reports.split_by_prompt_bytes`.\nThe 45000-byte limit is obsolete.\n\n")
    for index, text in enumerate(negated):
        found = precheck_errors(workflow(tmp_path, f"neg{index}", f"### 4.5. Estimate\n\n{text}{formula}"))
        assert found == ["step 4.5 negates the byte pre-check"], text


def test_step_4_5_pre_checks_rendered_bytes_before_the_token_estimate():
    # Red today: step 4.5 has the formula and 55000 but no byte pre-check.
    assert precheck_errors(SKILL / "SKILL.md") == []


def test_local_step_scan_reads_the_body_and_rejects_any_marked_line(tmp_path):
    good = "### 4.7. Assign tier\n\nPersist `model` and `tier_reason`.\n\n#### Examples\n\nMore.\n\n"

    def errors(text: str, name: str) -> list[str]:
        return local_step_errors(workflow(tmp_path, name, text), "### 4.7. ", ("model", "tier_reason"))

    assert errors(good, "good") == []
    assert errors("### 4.7. Assign model and tier_reason\n\nSkip it.\n", "heading") == [
        "### 4.7. body does not name model", "### 4.7. body does not name tier_reason"]
    marked_sub = good.replace("#### Examples\n\n", f"#### Examples\n\n{PERSIST}\n\n")
    assert errors(marked_sub, "sub") == ["### 4.7. span holds a marked line"]
    assert errors(f"{PERSIST}\n\n{good}", "parent") == ["### 4.7. span holds a marked line"]
    assert errors(good + good, "twice") == ["### 4.7. heading occurs 2 times"]
    assert errors("### 4.6. Split\n\nmodel tier_reason\n", "missing") == ["### 4.7. heading occurs 0 times"]


@pytest.mark.parametrize(("prefix", "needles", "marked_subsections"),
                         [("### 4.7. ", ("model", "tier_reason"), False),
                          ("### 5.5. ", ("planned > 15", "expansion > 3.0"), True)], ids=["tier", "plan-expansion"])
def test_tier_and_plan_expansion_steps_stay_in_the_local_plan(prefix, needles, marked_subsections):
    # Regression guard (holds today: nothing is marked yet); it fails if the step moves under a controller marker,
    # appears twice, or keeps its rules only in the heading. Step 4.7 allows no marked subsection; step 5.5 may
    # put its controller check-plan run in a marked `####` subsection, but its stall rules stay unmarked.
    assert local_step_errors(SKILL / "SKILL.md", prefix, needles, marked_subsections) == []


def test_plan_expansion_step_may_mark_only_a_subsection(tmp_path):
    rules = "Recommend a split when planned > 15 or expansion > 3.0.\n"
    run = f"#### Controller check\n\n{PERSIST}\n\nRun check-plan.\n"
    good = workflow(tmp_path, "good", f"### 5.5. Gate\n\n{rules}\n{run}")
    assert local_step_errors(good, "### 5.5. ", ("planned > 15", "expansion > 3.0"), True) == []
    assert local_step_errors(good, "### 5.5. ", ("planned > 15",)) == ["### 5.5. span holds a marked line"]
    hollow = workflow(tmp_path, "hollow", f"### 5.5. Gate\n\nSkip it.\n\n#### Old\n\n{PERSIST}\n\n{rules}")
    assert local_step_errors(hollow, "### 5.5. ", ("planned > 15",), True) == [
        "### 5.5. body does not name planned > 15"]
    whole = workflow(tmp_path, "whole", f"### 5.5. Gate\n\n{PERSIST}\n\n{rules}")
    assert local_step_errors(whole, "### 5.5. ", ("planned > 15",), True) == ["### 5.5. span holds a marked line"]


def test_must_keep_scan_needs_each_rule_verbatim_and_unmarked_in_its_step(tmp_path):
    rule = "1. **File boundary first.** Split into one task per file."
    rules = (("### 4.6. ", rule),)
    assert must_keep_errors(workflow(tmp_path, "good", f"### 4.6. Split\n\n{rule}\n"), rules) == []
    sub = f"### 4.6. Split\n\nIntro.\n\n#### Detail\n\n{rule}\n"
    assert must_keep_errors(workflow(tmp_path, "sub", sub), rules) == []
    bad = {"marked": f"### 4.6. Split\n\n#### Old\n\n{PERSIST}\n\n{rule}\n",
           "moved": f"### 4.6. Split\n\nNone.\n\n### 4.7. Tier\n\n{rule}\n",
           "edited": f"### 4.6. Split\n\n{rule.replace('one task', 'two tasks')}\n",
           "comment": f"### 4.6. Split\n\n<!--\n{rule}\n-->\n",
           "missing": f"### 4.5. Estimate\n\n{rule}\n"}
    for name, text in bad.items():
        assert must_keep_errors(workflow(tmp_path, name, text), rules) == [f"### 4.6. lost: {rule}"], name


def test_load_bearing_rules_stay_verbatim_and_unmarked_in_their_steps():
    # Regression guard (holds today: the gated body carries every line unmarked); it fails once an adaptation
    # drops, edits, moves or marks one of these rules.
    assert must_keep_errors(SKILL / "SKILL.md", MUST_KEEP) == []


def test_preservation_scan_counts_unmarked_lines_and_pins_heading_order(tmp_path):
    old = ["# Plan", "## A", "a1", "a2", "a3", "## B", "b1", "b2", "b3"]
    good = "\n# Plan\n\n## A\n\na1\na2\na3\n\n## B\n\nb1\nb2\nb3\n"

    def errors(body: str, name: str, skill_md: bool = True) -> list[str]:
        return preservation_errors(old, write_skill(tmp_path / name, "plan-tasks", body) / "SKILL.md", skill_md)

    assert errors(good, "good") == []
    marked = good.replace("## B\n\n", f"## B\n\n{PERSIST}\n\n")
    assert errors(marked, "marked") == ["kept 3 of 6 lines"]
    assert errors(marked, "reference", skill_md=False) == []
    assert errors(good + "\n## A\n\nagain\n", "twice") == ["heading '## A' occurs 2 times"]
    assert errors(good.replace("## B\n", "```\n## B\n```\n"), "fenced") == ["heading '## B' occurs 0 times"]
    swapped = "\n# Plan\n\n## B\n\nb1\nb2\nb3\n\n## A\n\na1\na2\na3\n"
    assert errors(swapped, "order") == ["gated headings changed their order"]
    assert errors("\n# Plan\n\n## A\n\na1\n\n## B\n\nb1\n", "gutted") == ["kept 2 of 6 lines"]


@pytest.mark.parametrize("rel", TASK_FILES)
def test_adapted_file_keeps_every_heading_and_most_lines_of_the_gated_body(rel):
    # Regression guard (holds today: the files equal the gated commit and nothing is marked); it catches dropped
    # rework, plan-expansion and tier rules once the adaptation rewrites them. For SKILL.md only unmarked lines
    # count, so a gutted live skill with the old body pasted under a marker fails.
    assert preservation_errors(baseline_body(rel).splitlines(), SKILLS / rel, rel.endswith("SKILL.md")) == []


def test_helper_scan_rejects_unshipped_paths_and_a_runnable_list_prds(tmp_path):
    plugin = tmp_path / "plugin"
    (plugin / "scripts").mkdir(parents=True)
    (plugin / "scripts" / "autopilot.py").write_text("")
    good = ("\n## Select\n\nList `prds/` yourself.\nRun `python3 ../../scripts/autopilot.py --diagnose`.\n"
            '\n```json\n{"files": ["src/export.py", "src/cli.py"], "model": "sonnet"}\n```\n'
            f"\n## Persist\n\n{PERSIST}\n\n```bash\nbash scripts/list-prds.sh\n```\n\nRead ~/.claude/x.\n")
    assert helper_errors(write_skill(plugin / "skills", "plan-tasks", good), plugin) == []
    bad = {"```bash\nbash list-prds.sh\n```": ["list-prds.sh runs outside a marked section",
                                               "list-prds.sh is not a shipped file"],
           "Run `scripts/list-prds.sh`.": ["scripts/list-prds.sh is not a shipped file"],
           "Run ${CLAUDE_PLUGIN_ROOT}/skills/plan-tasks/scripts/classify_tier.py now.":
               ["${CLAUDE_PLUGIN_ROOT}/skills/plan-tasks/scripts/classify_tier.py is not a shipped file"],
           "Run `bash list-prds.sh` from the old folder.": ["list-prds.sh is not a shipped file"],
           "Then run `python3 classify_tier.py`.": ["classify_tier.py is not a shipped file"],
           "The thresholds live in `cli/policy.py`.": ["cli/policy.py is not a shipped file"],
           '```json\n{"run": "python3 classify_tier.py"}\n```': ["classify_tier.py is not a shipped file"],
           "Read `$HOME/.claude/projects/<hash>/<session>.jsonl`.": ["names a ~/.claude path"],
           "Read ${HOME}/.claude/settings.": ["names a ~/.claude path"],
           "Read ~/.claude/settings.": ["names a ~/.claude path"]}
    for index, (text, messages) in enumerate(bad.items()):
        skill = write_skill(plugin / f"skills{index}", "plan-tasks", f"\n## Plain\n\n{text}\n")
        found = [error.split(": ", 1)[1] for error in helper_errors(skill, plugin)]
        assert found == messages, (text, found)
    no_controller = tmp_path / "bare"
    found = helper_errors(write_skill(no_controller / "skills", "plan-tasks", good), no_controller)
    assert len(found) == 2 and all("../../scripts/autopilot.py is not a shipped file" in e for e in found), found


def test_no_unshipped_helper_or_runnable_list_prds_outside_a_marked_section():
    # Red today: step 1 runs ${CLAUDE_PLUGIN_ROOT}/skills/plan-tasks/scripts/list-prds.sh, and plan-tasks ships
    # no scripts/ directory.
    assert helper_errors(SKILL, PLUGIN) == []


def test_compatibility_scan_rejects_unshipped_environment_and_host_paths():
    def text(claim: str) -> str:
        return f"---\nname: plan-tasks\n{claim}description: x\n---\n\nBody with scripts/ and autoclaude.\n"

    assert compatibility_errors(text("compatibility: Python 3 and a host that runs Claude Code or Codex.\n")) == []
    assert compatibility_errors(text("compatibility: Python 3; Bobcat CI and personalized hosts work.\n")) == []
    assert compatibility_errors(text("")) == []
    for claim, expected in (
            ("compatibility: Requires Bob personal Claude/autoclaude environment.\n",
             ["autoclaude", "personal claude", "bob", "personal"]),
            ("compatibility: >-\n  Needs the bundled scripts/list-prds.sh helper.\n", ["scripts/"]),
            ("compatibility: Reads ~/.claude/settings.\n", ["~/.claude"]),
            ("compatibility: Runs ${CLAUDE_PLUGIN_ROOT}/x and ${CLAUDE_SKILL_DIR}/y.\n",
             ["${claude_plugin_root}", "${claude_skill_dir}"]),
            ("compatibility: Needs AutoClaude.\n", ["autoclaude"]),
            ("compatibility: Needs Bob's setup.\n", ["bob"]),
            ("compatibility: Reads the private dotfiles.\n", ["dotfiles"]),
            ("compatibility: Reads $HOME/.claude/hooks.\n", ["$home/.claude"]),
            ("compatibility: Reads ${HOME}/.claude/hooks.\n", ["$home/.claude"]),
            ("compatibility: Runs under the autopilot loop wrapper.\n", ["wrapper"]),
            ("compatibility: >-\n  A Personal host.\n", ["personal"])):
        assert compatibility_errors(text(claim)) == expected, claim


def test_compatibility_claims_no_unshipped_environment_or_helper():
    # Red today: the gated frontmatter claims "Bob personal Claude/autoclaude environment".
    assert compatibility_errors((SKILL / "SKILL.md").read_text()) == []
