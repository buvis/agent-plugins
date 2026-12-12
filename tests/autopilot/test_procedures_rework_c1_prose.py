"""AP00015 cycle-1 rework task 18: pins for seven procedure-prose fixes (R1, R6, R8, R9, R11, R14, R16) in the
autopilot package skills. Each pin finds its paragraph or section by a heading or a leading phrase, never by a line
number. Every pin except the fixture tests stays red until the prose fix lands."""

from __future__ import annotations

import re
from pathlib import Path

import procedure_checks
from procedure_checks import HEADING, REQUIRES_QUEUE, SKILLS, lifecycle_errors, write_skill

FAST_TRACK = SKILLS / "fast-track" / "SKILL.md"
LANE_DISPATCH = SKILLS / "fast-track" / "references" / "lane-dispatch.md"
GATE_FAILURE = SKILLS / "work" / "references" / "gate-failure.md"
REVIEW = SKILLS / "review-work-completion" / "SKILL.md"
OUTPUT_FORMATS = SKILLS / "review-work-completion" / "references" / "output-formats.md"
PLAN_TASKS = SKILLS / "plan-tasks" / "SKILL.md"
DESIGN = SKILLS / "design-solution" / "SKILL.md"
BLIND_LINE = "blind_isolation: prompt-and-directory"
CLAUSE = re.compile(r"[,;.]\s+")


def paragraphs(path: Path) -> list[str]:
    """Blank-line separated blocks, each joined to one line."""
    return [" ".join(line.strip() for line in block.splitlines())
            for block in re.split(r"\n[ \t]*\n", path.read_text()) if block.strip()]


def paragraph(path: Path, lead: str) -> str:
    found = [text for text in paragraphs(path) if text.startswith(lead)]
    assert len(found) == 1, f"{path.name}: {len(found)} paragraphs start with {lead!r}"
    return found[0]


def section(path: Path, heading: str) -> str:
    """The heading's lines up to the next level-1 to level-3 heading; headings inside fences do not count."""
    found, current, fence = [], None, False
    for line in path.read_text().splitlines():
        opener = line.lstrip().startswith("```")
        fence ^= opener
        head = None if fence or opener else HEADING.match(line)
        if head and line.strip() == heading:
            current = []
            found.append(current)
        elif head and len(head.group(1)) <= 3:
            current = None
        if current is not None:
            current.append(line)
    assert len(found) == 1, f"{path.name}: {heading} occurs {len(found)} times"
    return "\n".join(found[0])


def test_section_stops_at_level_two_or_three_headings_outside_fences_only(tmp_path):
    # Fixture test of the helper.
    path = tmp_path / "s.md"
    path.write_text("### Carl: gemini-run\n\nZ\n\n### Carl: gemini\n\nA\n\n```bash\n# comment\n## not a heading\n```\n\n"
                    "#### Controller row: carl\n\nB\n\n### Next\n\nC\n\n## Last\n\nD\n")
    text = section(path, "### Carl: gemini")
    assert [word for word in "ABCDZ" if f"\n{word}\n" in f"{text}\n"] == ["A", "B"]
    assert "# comment" in text and "## not a heading" in text


# --- R1: fast-track/SKILL.md fits the 800-line file limit ---

def test_fast_track_skill_has_at_most_800_lines():
    assert len(FAST_TRACK.read_text().splitlines()) <= 800


# --- R6: the task-set writes are lifecycle text, and a local repair keeps the description in memory ---

def test_lifecycle_tokens_gain_exactly_the_two_task_set_writes():
    assert {"task-set-body", "task-set-meta"} <= set(procedure_checks.LIFECYCLE_TOKENS)
    assert "state.tasks" not in procedure_checks.LIFECYCLE_TOKENS
    assert len(procedure_checks.LIFECYCLE_TOKENS) == 12


def test_lifecycle_scan_flags_task_set_writes_only_outside_marked_sections(tmp_path):
    # Fixture test of the scan with the new tokens: a near miss (`task-set`, a read of `state.tasks`) and a marked
    # write pass; both unmarked writes are flagged.
    body = ("\n## Steps\n\nRun `task-set-body 1 b.md`.\n\nRun `task-set` alone.\n\nRead `state.tasks[i].model`.\n\n"
            "Run `task-set-meta 1 m.json`.\n\n### Controller\n\n" + REQUIRES_QUEUE + "\nRun `task-set-meta 2 m.json`.\n")
    skill = write_skill(tmp_path, "demo", body)
    lines = (skill / "SKILL.md").read_text().splitlines()
    unmarked = [lines.index(text) + 1 for text in ("Run `task-set-body 1 b.md`.", "Run `task-set-meta 1 m.json`.")]
    assert lifecycle_errors(skill) == [f"demo/SKILL.md:{number}: lifecycle text outside a marked section"
                                       for number in unmarked]
    assert lifecycle_errors(write_skill(tmp_path / "empty", "demo", "\n## Steps\n\nNothing.\n")) == []


def test_gate_failure_holds_no_task_set_write_outside_a_marked_section():
    prefix = "work/references/gate-failure.md:"
    assert [error for error in lifecycle_errors(SKILLS / "work") if error.startswith(prefix)] == []


def test_gate_failure_repair_keeps_the_repaired_description_in_memory():
    lines = [line.strip() for line in GATE_FAILURE.read_text().splitlines()]
    starts = [index for index, line in enumerate(lines) if line.startswith("REPAIR (")]
    assert len(starts) == 1, starts
    end = next(index for index in range(starts[0], len(lines)) if lines[index].startswith("ESCALATE ("))
    assert "in memory" in " ".join(lines[starts[0]:end])


# --- R8: the blind staging step and the blind_isolation line apply only when Blake runs ---

def test_blind_staging_paragraph_runs_only_when_blake_is_in_the_roster():
    found = [text for text in paragraphs(REVIEW) if "`reports.stage_blind_inputs`" in text]
    assert found, "no paragraph names reports.stage_blind_inputs"
    assert "Blake is in the roster" in found[0]


def test_saved_file_gate_requires_the_blind_isolation_line_only_when_blake_ran():
    clauses = [text for text in CLAUSE.split(paragraph(REVIEW, "**Gate the saved file")) if BLIND_LINE in text]
    assert clauses, f"the gate paragraph no longer names the {BLIND_LINE} line"
    assert all("when Blake ran" in text for text in clauses), clauses


def test_output_formats_defines_the_blind_isolation_line_only_when_blake_ran():
    roster = paragraph(OUTPUT_FORMATS, "Roster and isolation lines")
    definitions = [text for text in re.split(r"(?<=\.)\s+(?=`)", roster) if text.startswith(f"`{BLIND_LINE}`:")]
    assert len(definitions) == 1, definitions
    assert "only when Blake ran" in definitions[0]


# --- R9: step 5 names Blake's staged prompt as an exception ---

def test_run_agent_review_first_paragraph_names_blakes_blind_staging_as_an_exception():
    texts = paragraphs(REVIEW)
    assert texts.count("### 5. Run agent review") == 1
    first = texts[texts.index("### 5. Run agent review") + 1]
    assert re.search(r"\bBlake\b", first) and "stage_blind_inputs" in first, first


# --- R11: Carl's lane classifies the runner result ---

def test_carl_lane_classifies_the_runner_result_and_routes_unavailable():
    text = section(LANE_DISPATCH, "### Carl: gemini")
    assert "classify_runner_result" in text
    assert "route_unavailable" in text


# --- R14: the byte pre-check names what Ivan's prompt embeds ---

def test_byte_pre_check_measures_ivans_embedded_inputs_and_test_files():
    text = paragraph(PLAN_TASKS, "**Byte pre-check")
    assert [word for word in ("FAILING_TESTS", "ARCHITECTURE_CONTEXT", "test files") if word not in text] == []


# --- R16: the runner-result one-liner takes paths as arguments ---

def test_design_runner_result_one_liner_passes_paths_as_arguments():
    found = [line.strip() for line in DESIGN.read_text().splitlines()
             if line.strip().startswith("python3 -c") and "classify_runner_result" in line]
    assert len(found) == 1, found
    assert "sys.argv" in found[0]
    assert '"{out}"' not in found[0] and '"<absolute path' not in found[0], found[0]
