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


def section_lines(path: Path, prefix: str) -> list[str]:
    lines = visible(split_frontmatter(path.read_text())[1]).split("\n")
    found = next(((start, end) for start, end, heading in spans(lines) if heading.startswith(prefix)), None)
    assert found is not None, f"{path}: no heading starts with {prefix!r}"
    return lines[found[0]:found[1]]


def marker_rows(path: Path) -> list[tuple[int, str, list[str]]]:
    """Each body line with the raw marker lines of its enclosing sections (an H1 marker marks nothing)."""
    offset, body = split_frontmatter(path.read_text())
    lines = body.splitlines()
    levels, stack, rows = heading_levels(lines), [], []
    for index, line in enumerate(lines):
        if index in levels:
            first = next((text for text in lines[index + 1:] if text.strip()), "")
            stack = [entry for entry in stack if entry[0] < levels[index]]
            stack.append((levels[index], first if levels[index] > 1 and marker_of(first) else None))
        rows.append((offset + index + 1, line, [marker for _, marker in stack if marker]))
    return rows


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


def local_plan_errors(skill_dir: Path) -> list[str]:
    lines = [line for _, _, line in unmarked(skill_dir, only_skill_md=True)]
    errors = []
    if not any(RENDERER.search(line) for line in lines):
        errors.append("no unmarked line names reports.render_local_plan")
    if not any(PLAN_PATH.search(line) for line in lines):
        errors.append("no unmarked line names plans/<prd-stem>-tasks.md")
    return errors


def precheck_errors(path: Path) -> list[str]:
    lines = section_lines(path, "### 4.5.")
    block, fence_start = None, None
    for index, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            fence_start = index if fence_start is None else None
        elif fence_start is not None and block is None and re.search(r"estimated_tokens\s*=", line):
            close = next((i for i in range(index, len(lines)) if lines[i].lstrip().startswith("```")), len(lines))
            block = (fence_start, close)
    if block is None:
        return ["no fenced estimated_tokens formula in step 4.5"]
    errors = []
    for label, pattern in (("split_by_prompt_bytes", re.compile(r"\bsplit_by_prompt_bytes\b")),
                           ("45000", number("45000"))):
        first = next((index for index, line in enumerate(lines) if pattern.search(line)), None)
        if first is None or first > block[0]:
            errors.append(f"{label} is not named before the formula block")
    if not any(number("55000").search(line) for line in lines[block[0]:block[1]]):
        errors.append("the formula block lost the 55000 overhead")
    return errors


def helper_errors(skill_dir: Path, plugin_root: Path) -> list[str]:
    """Unmarked `scripts/` paths must be shipped; an unmarked fenced block must not run list-prds.sh."""
    errors, root = [], plugin_root.resolve()
    for name, path in skill_files(skill_dir):
        fence = False
        for line_no, line, markers in marked_lines(path):
            opens = line.lstrip().startswith("```")
            fence = fence != opens
            if markers:
                continue
            if fence and not opens and "list-prds.sh" in line:
                errors.append(f"{name}:{line_no}: list-prds.sh runs outside a marked section")
            for token in FILE_TOKEN.findall(line):
                target = (skill_dir / token).resolve()
                if "scripts/" in token and (any(char in token for char in "${}~") or not target.is_file()
                                            or root not in target.parents):
                    errors.append(f"{name}:{line_no}: {token} is not a shipped file")
    return errors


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
    banned = ("autoclaude", "personal claude", "scripts/", "~/.claude", "${claude_plugin_root}", "${claude_skill_dir}")
    return [word for word in banned if word in text]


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


def test_command_availability_matches_the_design_table():
    # Regression guard (holds today): the availability words the markers below pin.
    table = {command["id"]: command["availability"] for command in CAPABILITIES if command["skill"] == "plan-tasks"}
    assert table == {"plan-tasks.plan": "local", "plan-tasks.persist-tasks": "controller-required",
                     "plan-tasks.replan": "controller-required"}


def test_local_plan_scan_needs_both_literals_outside_a_marked_section(tmp_path):
    good = "\n## Plan\n\nRender with `reports.render_local_plan` into `plans/<prd-stem>-tasks.md`.\n"
    assert local_plan_errors(write_skill(tmp_path / "good", "plan-tasks", good)) == []
    marked = good.replace("## Plan\n\n", f"## Plan\n\n{PERSIST}\n\n")
    assert len(local_plan_errors(write_skill(tmp_path / "marked", "plan-tasks", marked))) == 2
    near_misses = ("`reports.render_local_plans` into `plans/<prd-stem>-tasks.md`",
                   "`render_local_plan` into `plans/<prd-stem>-tasks.md`",
                   "`reports.render_local_plan` into `docs/plans/<prd-stem>-tasks.md`",
                   "`reports.render_local_plan` into `plans/<prd>-tasks.md`")
    for index, near in enumerate(near_misses):
        skill = write_skill(tmp_path / f"near{index}", "plan-tasks", f"\n## Plan\n\n{near}.\n")
        assert len(local_plan_errors(skill)) == 1, near
    assert len(local_plan_errors(write_skill(tmp_path / "empty", "plan-tasks", ""))) == 2


def test_skill_renders_the_local_plan_into_the_plans_path_outside_marked_sections():
    # Red today: the gated SKILL.md names neither literal.
    assert local_plan_errors(SKILL) == []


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
    formula = "```\nestimated_tokens = sum(file_bytes/4)\n                 + 55000\n```\n\n"
    tail = "### 4.6. Split\n\nLater: split_by_prompt_bytes at 45000.\n"

    def errors(text: str, name: str) -> list[str]:
        return precheck_errors(write_skill(tmp_path / name, "plan-tasks", f"\n## Workflow\n\n{text}") / "SKILL.md")

    assert errors(f"### 4.5. Estimate\n\n{pre}{formula}{tail}", "good") == []
    assert len(errors(f"### 4.5. Estimate\n\n{formula}{pre}{tail}", "after")) == 2
    assert errors(f"### 4.5. Estimate\n\n{pre.replace('45000', '450000')}{formula}", "near") == [
        "45000 is not named before the formula block"]
    assert errors(f"### 4.5. Estimate\n\n{pre.replace('split_by_', 'resplit_by_')}{formula}", "prefix") == [
        "split_by_prompt_bytes is not named before the formula block"]
    assert errors(f"### 4.5. Estimate\n\n{pre}{formula.replace('55000', '65000')}", "overhead") == [
        "the formula block lost the 55000 overhead"]
    assert len(errors(f"### 4.5. Estimate\n\n{formula}{tail}", "next")) == 2
    assert errors(f"### 4.5. Estimate\n\n{pre}", "noblock") == ["no fenced estimated_tokens formula in step 4.5"]
    with pytest.raises(AssertionError, match="no heading starts with"):
        errors(f"### 4.4. Other\n\n{pre}{formula}", "missing")


def test_step_4_5_pre_checks_rendered_bytes_before_the_token_estimate():
    # Red today: step 4.5 has the formula and 55000 but no byte pre-check.
    assert precheck_errors(SKILL / "SKILL.md") == []


@pytest.mark.parametrize(("prefix", "needles"), [("### 4.7.", (r"\bmodel\b", r"\btier_reason\b")),
                                                 ("### 5.5.", (r"\bF5\b",))], ids=["tier", "plan-expansion"])
def test_tier_and_plan_expansion_steps_stay_in_the_local_plan(prefix, needles):
    # Regression guard (holds today: nothing is marked yet); it fails if the step moves under a controller marker.
    rows = marked_lines(SKILL / "SKILL.md")
    lines = [line for _, line, _ in rows]
    found = next(((start, end) for start, end, heading in spans(lines) if heading.startswith(prefix)), None)
    assert found is not None, prefix
    local = [line for _, line, markers in rows[found[0]:found[1]] if not markers]
    assert local and local[0].startswith(prefix), f"{prefix} sits in a marked section"
    for needle in needles:
        assert any(re.search(needle, line) for line in local), needle


@pytest.mark.parametrize("rel", TASK_FILES)
def test_adapted_file_keeps_every_heading_and_most_lines_of_the_gated_body(rel):
    # Regression guard (holds today: the files equal the gated commit); it catches dropped rework, plan-expansion
    # and tier rules once the adaptation rewrites them.
    old = baseline_body(rel).splitlines()
    new = set(visible(split_frontmatter((SKILLS / rel).read_text())[1]).split("\n"))
    headings = heading_levels(old)
    assert [old[index] for index in headings if old[index] not in new] == []
    content = [line for index, line in enumerate(old) if line.strip() and index not in headings]
    kept = [line for line in content if line in new]
    assert content and len(kept) >= 0.7 * len(content), f"{rel}: kept {len(kept)} of {len(content)} lines"


def test_helper_scan_rejects_unshipped_paths_and_a_runnable_list_prds(tmp_path):
    plugin = tmp_path / "plugin"
    (plugin / "scripts").mkdir(parents=True)
    (plugin / "scripts" / "autopilot.py").write_text("")
    good = ("\n## Select\n\nThe old list-prds.sh helper is not shipped; list `prds/` yourself.\n"
            "Run `python3 ../../scripts/autopilot.py --diagnose`.\n"
            f"\n## Persist\n\n{PERSIST}\n\n```bash\nbash scripts/list-prds.sh\n```\n")
    assert helper_errors(write_skill(plugin / "skills", "plan-tasks", good), plugin) == []
    bad = {"```bash\nbash list-prds.sh\n```": "list-prds.sh runs outside a marked section",
           "Run `scripts/list-prds.sh`.": "scripts/list-prds.sh is not a shipped file",
           "Run ${CLAUDE_PLUGIN_ROOT}/skills/plan-tasks/scripts/classify_tier.py now.":
               "${CLAUDE_PLUGIN_ROOT}/skills/plan-tasks/scripts/classify_tier.py is not a shipped file"}
    for index, (text, message) in enumerate(bad.items()):
        skill = write_skill(plugin / f"skills{index}", "plan-tasks", f"\n## Plain\n\n{text}\n")
        found = helper_errors(skill, plugin)
        assert len(found) == 1 and found[0].endswith(message), (text, found)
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
    assert compatibility_errors(text("")) == []
    for claim, expected in (
            ("compatibility: Requires Bob personal Claude/autoclaude environment.\n", ["autoclaude", "personal claude"]),
            ("compatibility: >-\n  Needs the bundled scripts/list-prds.sh helper.\n", ["scripts/"]),
            ("compatibility: Reads ~/.claude/settings.\n", ["~/.claude"]),
            ("compatibility: Runs ${CLAUDE_PLUGIN_ROOT}/x and ${CLAUDE_SKILL_DIR}/y.\n",
             ["${claude_plugin_root}", "${claude_skill_dir}"])):
        assert compatibility_errors(text(claim)) == expected, claim


def test_compatibility_claims_no_unshipped_environment_or_helper():
    # Red today: the gated frontmatter claims "Bob personal Claude/autoclaude environment".
    assert compatibility_errors((SKILL / "SKILL.md").read_text()) == []
