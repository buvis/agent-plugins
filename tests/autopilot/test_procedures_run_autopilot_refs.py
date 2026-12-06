"""Adapted run-autopilot references: the last 12 references leave PENDING_ADAPTATION (AP00015 task 15).

procedure_checks.PENDING_ADAPTATION is empty, so the generic header, lifecycle, placeholder and marker scans in
test_procedures.py cover every run-autopilot file. Each of the 12 references marks every section (design §3): a file
of format, rationale, rubric or policy prose that other skills read uses the `> Policy reference:` form, a file of
executable controller steps the `> Requires:` form. Sections about the loop, unattended batches or waves name
`run-autopilot.loop` / `run-autopilot.wave` (ovcaq-required); the rest `run-autopilot.run` (controller-required).
Marking is the whole adaptation, so every base heading and line stays. The comments say which tests stay red until
the adaptation lands."""

from __future__ import annotations

import re
from pathlib import Path

import procedure_checks
import pytest
import test_procedures_work
from procedure_checks import SKILLS, marker_of, skill_files
from test_procedures_recovery import route_name
from test_procedures_run_autopilot import base_errors, coverage_errors, doc, kept_errors, line_no
from test_procedures_work import baseline_body, heading_levels, marker_rows

SKILL = SKILLS / "run-autopilot"
BASE_COMMIT = "6c2667438d5814b82100ee2c2572af1f72c97b72"  # task 15 base: the 12 references before adaptation


def ref(name: str) -> str:
    return f"run-autopilot/references/{name}.md"


def requires(command: str, availability: str) -> str:
    return f"> Requires: `{command}` ({availability})."


def policy(command: str, availability: str) -> str:
    return f"> Policy reference: `{command}` ({availability}); not executable here."


RUN_PAIR = ("run-autopilot.run", "controller-required")
LOOP_PAIR = ("run-autopilot.loop", "ovcaq-required")
WAVE_PAIR = ("run-autopilot.wave", "ovcaq-required")
POLICY_RUN, REQUIRES_RUN = policy(*RUN_PAIR), requires(*RUN_PAIR)
POLICY_LOOP, REQUIRES_LOOP = policy(*LOOP_PAIR), requires(*LOOP_PAIR)
POLICY_WAVE, REQUIRES_WAVE = policy(*WAVE_PAIR), requires(*WAVE_PAIR)
# One row per file: the marker every section uses unless its own heading (or a parent's) is in HEADING_ROUTES.
FILE_MARKERS = {
    ref("audit-log-format"): POLICY_RUN,  # the audit-log layout the run's CLI renders: format prose
    ref("batch-report-format"): POLICY_RUN,  # the batch report layout written at Phase 9: format prose
    ref("dashboard-format"): POLICY_RUN,  # what the status view and tracon show: format prose, no steps
    ref("decision-framework"): POLICY_RUN,  # finding classification tables other skills read: policy prose
    ref("design-rationale"): POLICY_RUN,  # incident history behind the run's rules: rationale prose
    ref("doubt-review-rubric"): POLICY_RUN,  # D1-D5 rules the doubt reviewer applies: rubric prose
    ref("hook-recovery"): REQUIRES_RUN,  # a numbered recovery runbook: executable steps
    ref("lane-fast-track"): REQUIRES_RUN,  # "the procedure Phase 0 step 5.5 follows", five ordered steps
    ref("lane-solo"): REQUIRES_RUN,  # "the procedure Phase 0 step 5.5 follows", six ordered steps
    ref("model-ladder"): POLICY_RUN,  # rung, budget and switch tables other skills cite: policy prose
    ref("unattended-contract"): POLICY_LOOP,  # the headless-session contract skills cite: policy prose
    ref("waves"): POLICY_WAVE,  # describes what each `autopilot wave` verb does: reference prose
}
FILES = tuple(FILE_MARKERS)
# Headings (rg -in "^#.*(loop|unattended|wave|autoclaude)" at BASE_COMMIT) in a file routed to run-autopilot.run:
# each names the loop or a wave, so it routes to its ovcaq-required command; either marker form is allowed there.
HEADING_ROUTES = {
    ref("batch-report-format"): {"## Wave summary report": WAVE_PAIR},
    ref("dashboard-format"): {"## Loop registry": LOOP_PAIR},
    ref("decision-framework"): {"## Autonomy in loop mode (hard rule)": LOOP_PAIR},
    ref("design-rationale"): {"## No mid-turn questions in loop mode (2026-06-15)": LOOP_PAIR},
    ref("hook-recovery"): {"## Prevention wired into autoclaude": LOOP_PAIR},
}
LOOPISH = re.compile(r"\b(?:loops?|unattended|waves?|autoclaude)\b", re.I)
# Rules the adaptation keeps verbatim (copied from the base text).
KEPT_RULES = {
    ref("doubt-review-rubric"): (
        "D1: Every residual finding is placed in exactly one of FIX/VERIFY/KNOWN.",
        "D2: All items in FIX bucket are genuinely fixable now (bounded scope, in-scope, actionable).",
        "D3: All items in VERIFY bucket name the exact check needed to resolve them (not vague \"look into X\").",
        "D4: All items in KNOWN bucket carry a written justification explaining why they are out-of-scope.",
        "D5: Input finding count equals the sum of FIX + VERIFY + KNOWN counts."),
    ref("decision-framework"): (
        "3. **PAUSE — only two sanctioned sites**: a security-critical finding (exposed secret / vulnerability "
        "being shipped) and detected data-loss risk",
        "It is never allowed on the unattended path.",
        "| Critical severity, always | Security, data loss, broken functionality |",
        "| >10 follow-up tasks | Single review produced too many issues |",
        "| Cycle 3 reached | Hard stop regardless of severity |"),
    ref("model-ladder"): (
        "qwen -> codex -> claude haiku/sonnet/opus -> fable. The last edge is the",
        "only one no skill may take on its own: `opus` exhaustion does not escalate to",
        "The `opus -> fable` edge is a human gate, not a ladder step. In ladder terms:",
        "- Exhaustion at `opus` records a rescue **request** for the PRD — one per PRD,"),
    ref("waves"): (
        "Cuts `docs/dev/project-management/prds/backlog/*.md` into at most N lanes (default 3) and writes the",
        "Two PRDs share a lane when they name the same path, when",
        "Run every verb from the main checkout. All of them but `status` hold an exclusive",
        "lock on the sibling `wave.json.lock` for their whole body and reload `wave.json`"),
    ref("lane-solo"): (
        "expensive lane, never toward `ok`",
        "`lane: escalate <signal>` after one transaction writing",
        "`lane_effective: \"full\"` and `lane_escalated: {\"from\": <state.lane>, \"signal\": <slug>}`;",
        "Phase 3 invariants and re-run the check; never skip it.",
        "production path or adds a security-ish line must escalate exactly as the"),
    ref("unattended-contract"): (
        "- Unattended = the environment variable `CLAUDE_UNATTENDED=1` is set. Nothing",
        "1. **Never ask.** Do not call `AskUserQuestion` or otherwise wait for a human.",
        "3. **Retry cap.** A failing command or dispatch is retried at most 2 times."),
}


def file_route_errors(path: Path, file_marker: str, table: dict[str, tuple[str, str]]) -> list[str]:
    """Each table heading occurs once; every heading of level >= 2 routes by its innermost marker to the pair of its
    nearest table heading (itself or a parent), else to the file marker's pair; a heading that names the loop or a
    wave is in the table unless the file itself is ovcaq-required; a marker line in a table section names that
    pair (either form), every other marker line is the file marker verbatim."""
    rows = marker_rows(path)
    lines = [line for _, line, _ in rows]
    levels, file_pair = heading_levels(lines), marker_of(file_marker)
    errors = [f"{heading} occurs {count} times" for heading in table
              if (count := sum(lines[index] == heading for index in levels)) != 1]
    stack, marker_errors = [], []
    for index, (number, line, markers) in enumerate(rows):
        if index in levels:
            stack = [entry for entry in stack if entry[0] < levels[index]] + [(levels[index], line)]
        owner = next((heading for _, heading in reversed(stack) if heading in table), None)
        want = table[owner] if owner else file_pair
        if levels.get(index, 1) > 1:
            if line not in table and LOOPISH.search(line) and file_pair[1] != "ovcaq-required":
                errors.append(f"{line} names the loop or a wave but is not in the route table")
            if (marker_of(markers[-1]) if markers else None) != want:
                errors.append(f"{line} routes to {route_name(markers)}")
        found = marker_of(line)
        if found and owner and found != want:
            marker_errors.append(f"line {number}: marker does not name {want[0]} ({want[1]})")
        elif found and not owner and line != file_marker:
            marker_errors.append(f"line {number}: marker is not the file marker")
    return errors + marker_errors


def numbers(text: str, line: str) -> list[int]:
    return [at + 1 for at, text_line in enumerate(text.splitlines()) if text_line == line]


# --- all 12 references leave PENDING_ADAPTATION ---

def test_pending_adaptation_is_empty_so_the_generic_scans_cover_all_twelve_references():
    # Red until this task's procedure_checks change lands; then the generic scans see the 12 files.
    assert procedure_checks.PENDING_ADAPTATION == frozenset()
    assert sorted(rel for rel in FILES if not (SKILLS / rel).is_file()) == []
    scanned = {name for name, _ in skill_files(SKILL)}
    assert sorted(rel for rel in FILES if rel not in scanned) == []
    assert len(FILES) == 12


# --- routing: one marker per file, loop and wave headings to their ovcaq-required command ---

TABLE = {"## Loop registry": LOOP_PAIR, "## Wave summary report": WAVE_PAIR}
GOOD = (f"# T\n\n## Overview\n\n{POLICY_RUN}\n\nIntro.\n\n## Format\n\n{POLICY_RUN}\n\nRows.\n\n### Fields\n\nList.\n\n"
        f"## Loop registry\n\n{POLICY_LOOP}\n\nRegistry.\n\n## Wave summary report\n\n{REQUIRES_WAVE}\n\nWaves.\n")
FORM = "marker is not the file marker"


def test_file_route_scan_accepts_each_file_form_inherited_markers_and_either_form_in_table_sections(tmp_path):
    # Fixture test of the scan.
    good = {
        "policy": (GOOD, POLICY_RUN, TABLE),
        "requires": (GOOD.replace(POLICY_RUN, REQUIRES_RUN), REQUIRES_RUN, TABLE),
        "loop-requires": (GOOD.replace(POLICY_LOOP, REQUIRES_LOOP), POLICY_RUN, TABLE),
        "own-sub": (GOOD.replace("### Fields\n\n", f"### Fields\n\n{POLICY_RUN}\n\n"), POLICY_RUN, TABLE),
        "loop-sub": (GOOD.replace("Registry.\n", "Registry.\n\n### Steps\n\nStop.\n"), POLICY_RUN, TABLE),
        "near-words": (GOOD.replace("## Format", "## Loopback and waveform"), POLICY_RUN, TABLE),
        "loop-file": (f"# U\n\n## Rules (unattended sessions)\n\n{POLICY_LOOP}\n\nNever ask.\n\n## Detection\n\n"
                      f"{POLICY_LOOP}\n\nEnv.\n", POLICY_LOOP, {}),
        "wave-file": (f"# W\n\n## `autopilot wave plan`\n\n{POLICY_WAVE}\n\nCuts.\n\n## Operator notes\n\n"
                      f"{POLICY_WAVE}\n\nNotes.\n", POLICY_WAVE, {}),
    }
    for name, (text, marker, table) in good.items():
        assert file_route_errors(doc(tmp_path, name, text), marker, table) == [], name
    assert file_route_errors(doc(tmp_path, "none", "# T\n\nIntro.\n"), POLICY_RUN, {}) == []


def test_file_route_scan_rejects_a_wrong_form_command_or_availability_and_a_missing_marker(tmp_path):
    # Fixture test of the scan.
    status = requires("run-autopilot.status", "controller-required")
    form = GOOD.replace(f"## Format\n\n{POLICY_RUN}", f"## Format\n\n{REQUIRES_RUN}")
    stat = GOOD.replace(f"## Format\n\n{POLICY_RUN}", f"## Format\n\n{status}")
    loop_run = GOOD.replace(POLICY_LOOP, POLICY_RUN)
    wave_loop = GOOD.replace(REQUIRES_WAVE, POLICY_LOOP)
    avail = GOOD.replace(POLICY_LOOP, policy("run-autopilot.loop", "controller-required"))
    late = GOOD.replace(f"{POLICY_LOOP}\n\nRegistry.", f"Registry.\n\n{POLICY_LOOP}")
    comment = GOOD.replace(f"## Format\n\n{POLICY_RUN}", f"## Format\n\n<!-- {POLICY_RUN} -->")
    bad = {
        "form": (form, [f"line {line_no(form, REQUIRES_RUN)}: {FORM}"]),
        "status": (stat, ["## Format routes to run-autopilot.status (controller-required)",
                          "### Fields routes to run-autopilot.status (controller-required)",
                          f"line {line_no(stat, status)}: {FORM}"]),
        "loop-run": (loop_run, ["## Loop registry routes to run-autopilot.run (controller-required)",
                                f"line {numbers(loop_run, POLICY_RUN)[-1]}: marker does not name run-autopilot.loop "
                                "(ovcaq-required)"]),
        "wave-loop": (wave_loop, ["## Wave summary report routes to run-autopilot.loop (ovcaq-required)",
                                  f"line {numbers(wave_loop, POLICY_LOOP)[-1]}: marker does not name "
                                  "run-autopilot.wave (ovcaq-required)"]),
        "avail": (avail, ["## Loop registry routes to run-autopilot.loop (controller-required)",
                          f"line {line_no(GOOD, POLICY_LOOP)}: marker does not name run-autopilot.loop "
                          "(ovcaq-required)"]),
        "late": (late, ["## Loop registry routes to nothing"]),
        "comment": (comment, ["## Format routes to nothing", "### Fields routes to nothing"]),
    }
    for name, (text, expected) in bad.items():
        assert file_route_errors(doc(tmp_path, name, text), POLICY_RUN, TABLE) == expected, name


def test_file_route_scan_rejects_unlisted_loop_headings_near_miss_and_repeated_table_headings(tmp_path):
    # Fixture test of the scan.
    renamed = GOOD.replace("## Loop registry\n", "## Loop registry v2\n")
    unlisted = GOOD.replace("## Format", "## Autonomy in loop mode")
    bad = {
        "renamed": (renamed, ["## Loop registry occurs 0 times",
                              "## Loop registry v2 names the loop or a wave but is not in the route table",
                              "## Loop registry v2 routes to run-autopilot.loop (ovcaq-required)",
                              f"line {line_no(renamed, POLICY_LOOP)}: {FORM}"]),
        "unlisted": (unlisted, ["## Autonomy in loop mode names the loop or a wave but is not in the route table"]),
        "twice": (GOOD + f"\n## Loop registry\n\n{POLICY_LOOP}\n", ["## Loop registry occurs 2 times"]),
        "empty": ("", ["## Loop registry occurs 0 times", "## Wave summary report occurs 0 times"]),
    }
    for name, (text, expected) in bad.items():
        assert file_route_errors(doc(tmp_path, name, text), POLICY_RUN, TABLE) == expected, name
    # The file marker argument decides the form: the same text checked against the Requires form fails each line.
    assert file_route_errors(doc(tmp_path, "arg", GOOD), REQUIRES_RUN, TABLE) == [
        f"line {number}: {FORM}" for number in numbers(GOOD, POLICY_RUN)]
    # A loop file accepts a loop heading that a run file must list in the table.
    loop_file = f"# U\n\n## Rules (unattended sessions)\n\n{POLICY_LOOP}\n\nNever ask.\n"
    assert file_route_errors(doc(tmp_path, "loop", loop_file), POLICY_RUN, {}) == [
        "## Rules (unattended sessions) names the loop or a wave but is not in the route table",
        "## Rules (unattended sessions) routes to run-autopilot.loop (ovcaq-required)",
        f"line {line_no(loop_file, POLICY_LOOP)}: {FORM}"]
    with pytest.raises(FileNotFoundError):
        file_route_errors(tmp_path / "missing.md", POLICY_RUN, TABLE)


@pytest.mark.parametrize("rel", FILES)
def test_each_reference_routes_every_section_to_its_file_command_and_loop_headings_to_ovcaq(rel):
    # Red today: no section of the 12 files carries a marker.
    assert file_route_errors(SKILLS / rel, FILE_MARKERS[rel], HEADING_ROUTES.get(rel, {})) == []


@pytest.mark.parametrize("rel", FILES)
def test_every_section_and_the_text_under_the_title_is_covered_by_a_marker(rel):
    # Red today: no section is marked, and the text under each H1 sits before the first section.
    assert coverage_errors(SKILLS / rel, set()) == []


# --- preservation (marking is the whole adaptation) ---

@pytest.mark.parametrize("rel", FILES)
def test_adapted_reference_keeps_every_base_heading_in_order_and_every_base_line_in_its_section(rel, monkeypatch):
    # Regression guard (holds today: the files equal the task base); fails when the adaptation drops, rewrites or
    # moves a base line across base sections instead of marking it. No base line is exempt.
    monkeypatch.setattr(test_procedures_work, "GATED_COMMIT", BASE_COMMIT)
    assert base_errors(baseline_body(rel).splitlines(), SKILLS / rel) == []


@pytest.mark.parametrize("rel", sorted(KEPT_RULES))
def test_adapted_reference_keeps_its_load_bearing_rules_verbatim(rel):
    # Regression guard (holds today); fails when the adaptation drops the D1-D5 rubric, the PAUSE sites and
    # categories, the ladder order and human-gated Fable edge, the wave lane cap and lock, the solo lane's
    # escalation to the full gate or the unattended never-ask and retry-cap rules.
    assert kept_errors(SKILLS / rel, KEPT_RULES[rel]) == []
