"""Adapted run-autopilot references: the last 12 references leave PENDING_ADAPTATION (AP00015 task 15).

procedure_checks.PENDING_ADAPTATION is empty, so the generic header, lifecycle, placeholder and marker scans in
test_procedures.py cover every run-autopilot file. Each of the 12 references marks every section (design §3): a section
that describes (format, rationale, rubric or policy prose other skills read) uses the `> Policy reference:` form, a
section that prescribes executable steps the `> Requires:` form. Sections about the loop, unattended batches or waves
name `run-autopilot.loop` / `run-autopilot.wave` (ovcaq-required); the rest `run-autopilot.run` (controller-required).
Each section's pin (command, availability and form) is decided from its body, not its heading alone. Marking is the
whole adaptation: with the markers, the blank lines and one `## Overview` right after the title removed, each file is
its base file line for line. The comments say which tests stay red until the adaptation lands."""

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
OVERVIEW = "## Overview"
# One row per file: the pin of every section (and of `## Overview`) not in HEADING_ROUTES or under a listed parent.
FILE_MARKERS = {
    ref("audit-log-format"): POLICY_RUN,  # the audit-log layout the run's CLI renders: format prose
    ref("batch-report-format"): POLICY_RUN,  # the batch report layout written at Phase 9: format prose
    # tracon, the live dashboard autoclaude launches as the loop's front end ("the loop runs backgrounded and tracon
    # holds the foreground"); the one-shot `autopilot status` view is only pointed to in the intro.
    ref("dashboard-format"): POLICY_LOOP,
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
# Section pins decided from each section's body: heading -> the exact marker (command, availability, form). A heading
# not listed takes the pin of its nearest listed parent, else the file marker. Every heading of a loop or wave file is
# listed. (lane-solo's `## Alice` and lane-fast-track's `## Alice` / `## Blake` sit inside code fences: no sections.)
HEADING_ROUTES = {
    ref("audit-log-format"): {
        "## decisions.md Projection (judgment — stays with the model)": REQUIRES_RUN,  # the model runs it at
        # phase-done step 7b: check decisions.md, append a summary unless present (Pat)
    },
    ref("batch-report-format"): {
        "## Wave summary report": POLICY_WAVE,  # the report `autopilot wave assemble` writes: wave format prose
    },
    ref("dashboard-format"): {
        "## Operator keys (foreground tracon)": POLICY_LOOP,  # keys that detach, pause or stop the running loop
        "## Loop registry": POLICY_LOOP,  # the per-loop registry file autoclaude writes and tracon reads
        "## What tracon shows": POLICY_LOOP,  # what the loop's front end reads from state.json
        "## State contract": REQUIRES_RUN,  # state writes the run itself performs at phase transitions: steps
        "## Fallback: render_stream": POLICY_LOOP,  # autoclaude's headless stream renderer when tracon cannot launch
    },
    ref("decision-framework"): {
        "## Autonomy in loop mode (hard rule)": POLICY_LOOP,  # the $_AUTOPILOT_LOOP never-ask rule: policy prose
        "### Protocol A: New dependency": REQUIRES_RUN,  # six numbered research checks the run executes
        "### Protocol B: Recurring issue": REQUIRES_RUN,  # five numbered research checks
        "### Protocol C: High + data model change": REQUIRES_RUN,  # four numbered research checks
        "### Protocol D: High + public API": REQUIRES_RUN,  # four numbered research checks
        "## Classification Process": REQUIRES_RUN,  # nine ordered steps per review finding
        "## Decision Logging": REQUIRES_RUN,  # "must be recorded in state": the step after classification (Pat)
        "## Presenting Escalated Issues": REQUIRES_RUN,  # how the run presents each escalated issue: steps (Pat)
    },
    ref("design-rationale"): {
        "## No mid-turn questions in loop mode (2026-06-15)": POLICY_LOOP,  # why loop mode bans AskUserQuestion
        "## Git push failures defer (2026-06-15, locked signing agent)": POLICY_LOOP,  # unattended push stalled loop
        "## Headless sessions, no signal file (PRD 00014)": POLICY_LOOP,  # how loop sessions hand off headless
    },
    ref("hook-recovery"): {
        "### 3. Where hook stderr lands when hooks degrade": POLICY_RUN,  # a list of log locations, no step
        "## Prevention wired into autoclaude": POLICY_LOOP,  # describes autoclaude's preflight before the loop
    },
    ref("lane-fast-track"): {
        "### Stall": REQUIRES_LOOP,  # runs recovery.md's Loop-mode stall procedure, a run-autopilot.loop section
    },
    ref("unattended-contract"): {
        "## Detection": POLICY_LOOP,  # how a session knows it is unattended (autoclaude exports the variable)
        "## Rules (unattended sessions)": POLICY_LOOP,  # the never-ask, default and retry-cap rules
        "## For skill authors": POLICY_LOOP,  # how a skill cites this contract: prose for authors
    },
    ref("waves"): {  # every verb section describes what the wave CLI does: reference prose
        "## `autopilot wave plan [--max-lanes N]`": POLICY_WAVE,
        "## `autopilot wave launch`": POLICY_WAVE,
        "## `autopilot wave status`": POLICY_WAVE,
        "## `autopilot wave abort`": POLICY_WAVE,  # the numbered list is what the CLI does, not operator steps
        "## `autopilot wave assemble`": POLICY_WAVE,
        "## What a lane worktree holds": POLICY_WAVE,
        "## Review and land": POLICY_WAVE,
        "### `autopilot wave review`": POLICY_WAVE,
        "### `autopilot wave land`": POLICY_WAVE,
        "## wave run": POLICY_WAVE,
        "## Operator notes": POLICY_WAVE,  # wave operator guidance, including "no main-checkout loop after launch"
    },
}
LOOPISH = re.compile(r"\b(?:loops?|unattended|waves?|autoclaude)\b", re.I)
LOOP_WORDS = re.compile(r"autoclaude|_AUTOPILOT_LOOP|tracon|\bloop[- ]mode\b|\bthe loop\b", re.I)
OVCAQ_PAIRS = {LOOP_PAIR, WAVE_PAIR}
LOOP_RECORDS = "names loop-mode records only as one input the format renders"
TRACON_READER = "names tracon only as a reader of the mirrored tasks; the mirror is a run step"
FABLE_COMMAND = "names `autoclaude approve-fable` only as the human's approval command; the gate is ladder policy"
# Sections whose own body names the loop but whose pin stays run-autopilot.run, each with its reason.
LOOP_BODY_EXEMPT = {
    ref("audit-log-format"): {"## Decision Sources": LOOP_RECORDS},
    ref("batch-report-format"): {
        "## Rendering (mechanic — lives in the CLI)": LOOP_RECORDS,
        "## What a completed-PRD section carries": LOOP_RECORDS,
    },
    ref("design-rationale"): {
        "## De-slop moved into the review roster": "names the autoclaude wrapper only as where the retired pass ran; "
                                                   "the rule it explains lives in every review cycle of the run",
    },
    ref("lane-fast-track"): {
        "## 2. Mirror": TRACON_READER,
        "## 3. Run": "says only that the loop defers pushes, the reason no card gets `--push`: a run step",
    },
    ref("lane-solo"): {"## 1. Mirror": TRACON_READER},
    ref("model-ladder"): {
        "## Fable rescue": FABLE_COMMAND,
        "## Kill-switches": FABLE_COMMAND,
        "## Decay": "says only that each relaunch recomputes the build model; the decay rows are routing policy",
    },
}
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
WRONG_FORM = "takes the wrong marker form"
NOT_PIN = "marker is not the pin of its section"
UNDER_TITLE = "marker outside a section marks nothing"


def section_pin(stack: list[tuple[int, str]], file_marker: str, table: dict[str, str]) -> str:
    return next((table[heading] for _, heading in reversed(stack) if heading in table), file_marker)


def file_route_errors(path: Path, file_marker: str, table: dict[str, str]) -> list[str]:
    """Each table heading occurs once; every heading of level >= 2 has as its innermost marker (own or a parent's) the
    pin of its nearest table heading (itself or a parent), else the file marker: same command, availability and form;
    a heading that names the loop or a wave is in the table unless the file itself is ovcaq-required; every marker
    line is the pin of the section it sits in, and a marker under the title or above it marks nothing."""
    rows = marker_rows(path)
    lines = [line for _, line, _ in rows]
    levels, file_pair = heading_levels(lines), marker_of(file_marker)
    errors = [f"{heading} occurs {count} times" for heading in table
              if (count := sum(lines[index] == heading for index in levels)) != 1]
    stack, marker_errors = [], []
    for index, (number, line, markers) in enumerate(rows):
        if index in levels:
            stack = [entry for entry in stack if entry[0] < levels[index]] + [(levels[index], line)]
        want = section_pin(stack, file_marker, table)
        if levels.get(index, 1) > 1:
            if line not in table and LOOPISH.search(line) and file_pair[1] != "ovcaq-required":
                errors.append(f"{line} names the loop or a wave but is not in the route table")
            if (marker_of(markers[-1]) if markers else None) != marker_of(want):
                errors.append(f"{line} routes to {route_name(markers)}")
            elif markers[-1] != want:
                errors.append(f"{line} {WRONG_FORM}")
        if marker_of(line) and (not stack or stack[-1][0] == 1):
            marker_errors.append(f"line {number}: {UNDER_TITLE}")
        elif marker_of(line) and line != want:
            marker_errors.append(f"line {number}: {NOT_PIN}")
    return errors + marker_errors


def loop_body_errors(path: Path, file_marker: str, table: dict[str, str], exempt: dict[str, str]) -> list[str]:
    """A section whose own body (its lines up to the next heading of any level) names autoclaude, _AUTOPILOT_LOOP,
    tracon, loop mode or the loop is pinned to run-autopilot.loop or run-autopilot.wave unless it is exempt, and
    every exempt heading is such a section."""
    lines = [line for _, line, _ in marker_rows(path)]
    levels, stack, named = heading_levels(lines), [], {}
    for index, line in enumerate(lines):
        if index in levels:
            stack = [entry for entry in stack if entry[0] < levels[index]] + [(levels[index], line)]
        elif stack and stack[-1][0] > 1 and LOOP_WORDS.search(line):
            named.setdefault(stack[-1][1], marker_of(section_pin(stack, file_marker, table)))
    return ([f"{heading}: body names the loop but routes to {pair[0]}" for heading, pair in named.items()
             if pair not in OVCAQ_PAIRS and heading not in exempt]
            + [f"{heading}: exempt, but its body names no loop" for heading in exempt if heading not in named])


def overview_at(lines: list[str], levels: dict[int, int]) -> int | None:
    """Index of a `## Overview` that is the first non-blank line after the first H1, else None."""
    title = next((index for index, level in levels.items() if level == 1), None)
    first = next((index for index in range(len(lines)) if title is not None and index > title and lines[index].strip()),
                 None)
    return first if first is not None and lines[first] == OVERVIEW else None


def parents(lines: list[str], overview: int | None) -> list[tuple[int, str, str]]:
    """(line number, line, nearest heading of level >= 2 or "(title)") of each non-blank body line but markers."""
    levels, head, rows = heading_levels(lines), "(title)", []
    for index, line in enumerate(lines):
        if index in levels:
            head = "(title)" if levels[index] == 1 or index == overview else line
        elif line.strip() and not marker_of(line):
            rows.append((index + 1, line, head))
    return rows


def marking_only_errors(old: list[str], path: Path) -> list[str]:
    """Exactly one H1, the base one; with every marker line, every blank line and a `## Overview` that directly
    follows the H1 removed, the file is the base file's non-blank lines in order; each base body line keeps its
    nearest heading of level >= 2 (the title's text may sit under that `## Overview`)."""
    lines = path.read_text().splitlines()
    levels, old_levels = heading_levels(lines), heading_levels(old)
    titles = [lines[index] for index, level in levels.items() if level == 1]
    errors = [] if titles == [old[index] for index, level in old_levels.items() if level == 1] else [
        f"titles {titles} are not the base title"]
    overview = overview_at(lines, levels)
    kept = [(index + 1, line) for index, line in enumerate(lines)
            if line.strip() and not marker_of(line) and index != overview]
    base = [line for line in old if line.strip()]
    at = next((k for k, (_, line) in enumerate(kept) if k >= len(base) or line != base[k]), len(kept))
    if at < len(kept):
        errors.append(f"line {kept[at][0]}: added or changed: {kept[at][1][:60]}")
    elif at < len(base):
        errors.append(f"lost base line: {base[at][:60]}")
    return errors + [f"line {number}: moved from {was} to {head}" for (number, line, head), (_, base_line, was)
                     in zip(parents(lines, overview), parents(old, None)) if line == base_line and head != was]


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


# --- routing: each section's pinned command, availability and form ---

TABLE = {"## Loop registry": POLICY_LOOP, "## Wave summary report": REQUIRES_WAVE}
GOOD = (f"# T\n\n## Overview\n\n{POLICY_RUN}\n\nIntro.\n\n## Format\n\n{POLICY_RUN}\n\nRows.\n\n### Fields\n\nList.\n\n"
        f"## Loop registry\n\n{POLICY_LOOP}\n\nRegistry.\n\n## Wave summary report\n\n{REQUIRES_WAVE}\n\nWaves.\n")


def test_file_route_scan_accepts_each_file_form_inherited_markers_and_pinned_section_forms(tmp_path):
    # Fixture test of the scan.
    good = {
        "policy": (GOOD, POLICY_RUN, TABLE),
        "requires": (GOOD.replace(POLICY_RUN, REQUIRES_RUN), REQUIRES_RUN, TABLE),
        "loop-requires": (GOOD.replace(POLICY_LOOP, REQUIRES_LOOP), POLICY_RUN, {**TABLE, "## Loop registry":
                                                                                  REQUIRES_LOOP}),
        "own-sub": (GOOD.replace("### Fields\n\n", f"### Fields\n\n{POLICY_RUN}\n\n"), POLICY_RUN, TABLE),
        "form-sub": (GOOD.replace("### Fields\n\n", f"### Fields\n\n{REQUIRES_RUN}\n\n"), POLICY_RUN,
                     {**TABLE, "### Fields": REQUIRES_RUN}),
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
    loop_run, loop_form = GOOD.replace(POLICY_LOOP, POLICY_RUN), GOOD.replace(POLICY_LOOP, REQUIRES_LOOP)
    wave_loop = GOOD.replace(REQUIRES_WAVE, POLICY_LOOP)
    avail = GOOD.replace(POLICY_LOOP, policy("run-autopilot.loop", "controller-required"))
    late = GOOD.replace(f"{POLICY_LOOP}\n\nRegistry.", f"Registry.\n\n{POLICY_LOOP}")
    comment = GOOD.replace(f"## Format\n\n{POLICY_RUN}", f"## Format\n\n<!-- {POLICY_RUN} -->")
    bad = {
        "form": (form, [f"## Format {WRONG_FORM}", f"### Fields {WRONG_FORM}",
                        f"line {line_no(form, REQUIRES_RUN)}: {NOT_PIN}"]),
        "status": (stat, ["## Format routes to run-autopilot.status (controller-required)",
                          "### Fields routes to run-autopilot.status (controller-required)",
                          f"line {line_no(stat, status)}: {NOT_PIN}"]),
        "loop-run": (loop_run, ["## Loop registry routes to run-autopilot.run (controller-required)",
                                f"line {numbers(loop_run, POLICY_RUN)[-1]}: {NOT_PIN}"]),
        "loop-form": (loop_form, [f"## Loop registry {WRONG_FORM}",
                                  f"line {line_no(loop_form, REQUIRES_LOOP)}: {NOT_PIN}"]),
        "wave-loop": (wave_loop, ["## Wave summary report routes to run-autopilot.loop (ovcaq-required)",
                                  f"line {numbers(wave_loop, POLICY_LOOP)[-1]}: {NOT_PIN}"]),
        "avail": (avail, ["## Loop registry routes to run-autopilot.loop (controller-required)",
                          f"line {line_no(GOOD, POLICY_LOOP)}: {NOT_PIN}"]),
        "late": (late, ["## Loop registry routes to nothing"]),
        "comment": (comment, ["## Format routes to nothing", "### Fields routes to nothing"]),
        "title": (GOOD.replace("# T\n\n", f"# T\n\n{POLICY_RUN}\n\n"), [f"line 3: {UNDER_TITLE}"]),
        "top": (f"{POLICY_RUN}\n\n{GOOD}", [f"line 1: {UNDER_TITLE}"]),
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
                              f"line {line_no(renamed, POLICY_LOOP)}: {NOT_PIN}"]),
        "unlisted": (unlisted, ["## Autonomy in loop mode names the loop or a wave but is not in the route table"]),
        "twice": (GOOD + f"\n## Loop registry\n\n{POLICY_LOOP}\n", ["## Loop registry occurs 2 times"]),
        "empty": ("", ["## Loop registry occurs 0 times", "## Wave summary report occurs 0 times"]),
    }
    for name, (text, expected) in bad.items():
        assert file_route_errors(doc(tmp_path, name, text), POLICY_RUN, TABLE) == expected, name
    # The file marker argument decides the form: the same text checked against the Requires form fails each section.
    assert file_route_errors(doc(tmp_path, "arg", GOOD), REQUIRES_RUN, TABLE) == [
        f"{heading} {WRONG_FORM}" for heading in (OVERVIEW, "## Format", "### Fields")] + [
        f"line {number}: {NOT_PIN}" for number in numbers(GOOD, POLICY_RUN)]
    # A loop file accepts a loop heading that a run file must list in the table.
    loop_file = f"# U\n\n## Rules (unattended sessions)\n\n{POLICY_LOOP}\n\nNever ask.\n"
    assert file_route_errors(doc(tmp_path, "loop", loop_file), POLICY_RUN, {}) == [
        "## Rules (unattended sessions) names the loop or a wave but is not in the route table",
        "## Rules (unattended sessions) routes to run-autopilot.loop (ovcaq-required)",
        f"line {line_no(loop_file, POLICY_LOOP)}: {NOT_PIN}"]
    with pytest.raises(FileNotFoundError):
        file_route_errors(tmp_path / "missing.md", POLICY_RUN, TABLE)


@pytest.mark.parametrize("rel", FILES)
def test_each_reference_marks_every_section_with_its_pinned_command_availability_and_form(rel):
    # Red today: no section of the 12 files carries a marker.
    assert file_route_errors(SKILLS / rel, FILE_MARKERS[rel], HEADING_ROUTES.get(rel, {})) == []


@pytest.mark.parametrize("rel", [rel for rel, marker in FILE_MARKERS.items() if "ovcaq-required" in marker])
def test_a_loop_or_wave_reference_pins_the_command_of_every_section(rel):
    # Holds today (a check of the table): no section of a loop or wave file inherits its command unpinned.
    lines = [line for _, line, _ in marker_rows(SKILLS / rel)]
    headings = {lines[index] for index, level in heading_levels(lines).items() if level > 1} - {OVERVIEW}
    assert sorted(headings - set(HEADING_ROUTES[rel])) == []


# --- loop words in a section's own body route it to the loop or wave, or exempt it with a reason ---

BODY = (f"# T\n\n## Overview\n\n{POLICY_RUN}\n\nIntro.\n\n## Steps\n\n{REQUIRES_RUN}\n\nRun it.\n\n"
        f"## Loop\n\n{POLICY_LOOP}\n\nWhen the loop runs, autoclaude waits.\n\n### Keys\n\nDetach tracon.\n\n"
        f"## Mirror\n\n{REQUIRES_RUN}\n\nMirror tasks so tracon stays live.\n")
BODY_TABLE = {"## Loop": POLICY_LOOP}
BODY_EXEMPT = {"## Mirror": "names tracon only as a reader"}
LOOP_IN_STEPS = ["## Steps: body names the loop but routes to run-autopilot.run"]


def test_loop_body_scan_accepts_loop_sections_pinned_to_ovcaq_exempt_sections_and_near_words(tmp_path):
    # Fixture test of the scan.
    assert loop_body_errors(doc(tmp_path, "good", BODY), POLICY_RUN, BODY_TABLE, BODY_EXEMPT) == []
    for word in ("the review loop", "loops back", "the loopback", "a loop", "Loop registry"):
        text = BODY.replace("Run it.", f"Run it; {word}.")
        assert loop_body_errors(doc(tmp_path, "near", text), POLICY_RUN, BODY_TABLE, BODY_EXEMPT) == [], word
    wave = f"# W\n\n## Notes\n\n{POLICY_WAVE}\n\nDo not start the loop in the main checkout.\n"
    assert loop_body_errors(doc(tmp_path, "wave", wave), POLICY_WAVE, {}, {}) == []
    # A loop word under the title (before any section) is the coverage scan's business, not this one's.
    assert loop_body_errors(doc(tmp_path, "title", "# T\n\nautoclaude runs it.\n"), POLICY_RUN, {}, {}) == []


def test_loop_body_scan_rejects_a_loop_body_pinned_to_run_and_a_stale_exemption(tmp_path):
    # Fixture test of the scan.
    for word in ("autoclaude", "$_AUTOPILOT_LOOP", "Tracon", "Loop-mode", "loop mode", "The loop"):
        text = BODY.replace("Run it.", f"Run it; {word} here.")
        assert loop_body_errors(doc(tmp_path, "word", text), POLICY_RUN, BODY_TABLE, BODY_EXEMPT) == LOOP_IN_STEPS, word
    sub_table = {**BODY_TABLE, "### Keys": REQUIRES_RUN}
    assert loop_body_errors(doc(tmp_path, "sub", BODY), POLICY_RUN, sub_table, BODY_EXEMPT) == [
        "### Keys: body names the loop but routes to run-autopilot.run"]
    assert loop_body_errors(doc(tmp_path, "unexempt", BODY), POLICY_RUN, BODY_TABLE, {}) == [
        "## Mirror: body names the loop but routes to run-autopilot.run"]
    assert loop_body_errors(doc(tmp_path, "stale", BODY), POLICY_RUN, BODY_TABLE, {**BODY_EXEMPT, "## Steps": "x"}) == [
        "## Steps: exempt, but its body names no loop"]
    # The pin, not the marker as written, decides: a loop section without its table row routes to the file's run.
    assert loop_body_errors(doc(tmp_path, "unpinned", BODY), POLICY_RUN, {}, BODY_EXEMPT) == [
        "## Loop: body names the loop but routes to run-autopilot.run",
        "### Keys: body names the loop but routes to run-autopilot.run"]


@pytest.mark.parametrize("rel", FILES)
def test_each_section_whose_body_is_about_the_loop_is_pinned_to_the_loop_or_wave_or_exempt_with_a_reason(rel):
    # Holds today (a check of the pins against the base text); fails when a loop section is pinned to the run.
    assert loop_body_errors(SKILLS / rel, FILE_MARKERS[rel], HEADING_ROUTES.get(rel, {}),
                            LOOP_BODY_EXEMPT.get(rel, {})) == []


@pytest.mark.parametrize("rel", FILES)
def test_every_section_and_the_text_under_the_title_is_covered_by_a_marker(rel):
    # Red today: no section is marked, and the text under each H1 sits before the first section.
    assert coverage_errors(SKILLS / rel, set()) == []


# --- preservation (marking is the whole adaptation) ---

BASE_DOC = "# T\n\nIntro.\n\n## A\n\nRule one.\n\n### B\n\nRule two.\n"
MARKED_DOC = (f"# T\n\n## Overview\n\n{POLICY_RUN}\n\nIntro.\n\n## A\n\n{POLICY_RUN}\n\nRule one.\n\n### B\n\n"
              f"{REQUIRES_RUN}\n\nRule two.\n")


def test_marking_only_scan_accepts_the_base_and_the_base_with_markers_blank_lines_and_an_overview(tmp_path):
    # Fixture test of the scan.
    old = BASE_DOC.splitlines()
    for name, text in {"base": BASE_DOC, "marked": MARKED_DOC, "spaced": MARKED_DOC.replace("\n\n", "\n\n\n"),
                       "no-overview": BASE_DOC.replace("## A\n\n", f"## A\n\n{POLICY_RUN}\n\n")}.items():
        assert marking_only_errors(old, doc(tmp_path, name, text)) == [], name


def test_marking_only_scan_rejects_added_changed_lost_and_reparented_lines_and_a_second_title(tmp_path):
    # Fixture test of the scan.
    added = MARKED_DOC.replace("Rule one.\n", "Rule one.\nRule one is advisory.\n")
    changed = MARKED_DOC.replace("Rule two.", "Rule two, unless unattended.")
    reparent = MARKED_DOC.replace("Rule one.", "## C\n\nRule one.")
    second = MARKED_DOC.replace("## A\n", "# Retired\n\n## A\n")
    late = BASE_DOC.replace("Intro.\n", f"Intro.\n\n{OVERVIEW}\n\n{POLICY_RUN}\n")
    comment = MARKED_DOC.replace(f"## A\n\n{POLICY_RUN}", f"## A\n\n<!-- {POLICY_RUN} -->")
    bad = {
        "added": (added, [f"line {line_no(added, 'Rule one is advisory.')}: added or changed: Rule one is advisory."]),
        "changed": (changed, [f"line {line_no(changed, 'Rule two, unless unattended.')}: added or changed: "
                              "Rule two, unless unattended."]),
        "lost": (MARKED_DOC.replace("Rule two.\n", ""), ["lost base line: Rule two."]),
        "reparent": (reparent, [f"line {line_no(reparent, '## C')}: added or changed: ## C",
                                f"line {line_no(reparent, 'Rule one.')}: moved from ## A to ## C"]),
        "second-title": (second, ["titles ['# T', '# Retired'] are not the base title",
                                  f"line {line_no(second, '# Retired')}: added or changed: # Retired"]),
        "retitled": (MARKED_DOC.replace("# T\n", "# U\n"), ["titles ['# U'] are not the base title",
                                                            "line 1: added or changed: # U"]),
        "late-overview": (late, [f"line {line_no(late, OVERVIEW)}: added or changed: {OVERVIEW}"]),
        "comment": (comment, [f"line {line_no(comment, f'<!-- {POLICY_RUN} -->')}: added or changed: "
                              f"{f'<!-- {POLICY_RUN} -->'[:60]}"]),
        "swapped": (BASE_DOC.replace("Rule one.", "Rule two.").replace("### B\n\nRule two.", "### B\n\nRule one."),
                    ["line 7: added or changed: Rule two."]),
    }
    for name, (text, expected) in bad.items():
        assert marking_only_errors(BASE_DOC.splitlines(), doc(tmp_path, name, text)) == expected, name


@pytest.mark.parametrize("rel", FILES)
def test_adapted_reference_adds_nothing_but_markers_and_an_overview_and_keeps_its_one_title(rel, monkeypatch):
    # Regression guard (holds today: the files equal the task base); fails when the adaptation adds, rewrites or
    # drops a line, adds a heading that re-parents base lines, or adds a second title that voids what follows it.
    monkeypatch.setattr(test_procedures_work, "GATED_COMMIT", BASE_COMMIT)
    assert marking_only_errors(baseline_body(rel).splitlines(), SKILLS / rel) == []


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
