"""Adapted skill: run-autopilot, SKILL.md and the three phase gates (AP00015 task 13).

run-autopilot has no local command (design §3, per-skill table): every section of SKILL.md, phase-build.md,
phase-review.md and phase-done.md that describes the controller's run is a controller template, so the adaptation
marks sections and keeps the procedure. Loop, session-loop and unattended sections name `run-autopilot.loop` or
`.wave` (ovcaq-required); the status and review-batch entry points name their own ids. The other 14 references are
procedure_checks.PENDING_ADAPTATION (tasks 14 and 15). The generic header, lifecycle, placeholder and marker scans
live in test_procedures.py. These tests stay red until the adaptation lands, except the ones whose comment names them
a regression guard that already holds or a fixture test of a scan."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import procedure_checks
import pytest
import test_procedures_work
from procedure_checks import (
    SKILLS, header_errors, marker_of, portable_header, skill_files, skill_is_gated, split_frontmatter,
)
from test_procedures_work import baseline_body, heading_levels, marker_rows, spans

SKILL = SKILLS / "run-autopilot"
BASE_COMMIT = "f0946aff3637cfbde57212a621e69f3e51225fe1"  # task 13 base: the four files before adaptation
IN_SCOPE = ["run-autopilot/SKILL.md"] + [f"run-autopilot/references/phase-{gate}.md"
                                         for gate in ("build", "review", "done")]
# Tasks 14 and 15 adapt these references and remove their entries here and in procedure_checks.PENDING_ADAPTATION.
PENDING = frozenset(f"run-autopilot/references/{name}.md" for name in (
    "audit-log-format", "batch-report-format", "dashboard-format", "decision-framework", "design-rationale",
    "doubt-review-rubric", "hook-recovery", "lane-fast-track", "lane-solo", "model-ladder",
    "unattended-contract", "waves"))
# Base headings (rg -n "^#" at BASE_COMMIT) whose text names the session loop, a wave or unattended runs. All three
# are in SKILL.md; no phase-gate heading names one. `### Batch preflight` is the adaptation's split of the entry
# section: its text only prepares the launch of an unattended batch (the write-scope fence is armed unattended).
LOOP_SECTIONS = {
    "## Session Loop": "run-autopilot.loop",
    "### Loop Detection": "run-autopilot.loop",
    "### Operator runbook (unattended batches)": "run-autopilot.loop",
    "### Batch preflight": "run-autopilot.loop",
}
OVCAQ_IDS = ("run-autopilot.loop", "run-autopilot.wave")
# (text that opens the entry point's paragraph, its command, the other entry command it must not sit under)
ENTRY_LINES = (("If invoked with `status`", "run-autopilot.status", "run-autopilot.review-batch"),
               ("If invoked with `review-batch`", "run-autopilot.review-batch", "run-autopilot.status"))
# Sections that may stay unmarked: the portable header, the skill's one-paragraph summary under its H1 (it names no
# step), and the reference index. Every other section of the four files is covered by its own or a parent's marker.
EXEMPT = {"run-autopilot/SKILL.md": {"## Portable entry point", "# Autopilot", "## Reference Files"}}
# Line openings fixed by the base text, and the command whose ovcaq-required marker must cover them.
ANCHORS = (("- **Run a wave", "run-autopilot.wave"),
           ("**Hand-off = write state, print banner, end the turn.**", "run-autopilot.loop"),
           ("**Stand-down procedure", "run-autopilot.loop"))
RUNBOOK = "### Operator runbook (unattended batches)"
# Selection, phases, gates and state are run-autopilot.run (design §3 per-skill table): these headings route there.
ROUTED = ("## Phase ", "## Design-gate invariant", "## Gate Dispatch", "## State Management")
RUN_PAIR = ("run-autopilot.run", "controller-required")
REQUIRES_ONLY = ("run-autopilot.run", "run-autopilot.status")  # controller steps: never the Policy reference form
# A status or review-batch marker opens only a section that holds its entry paragraph (or the done gate's review).
ENTRY_OWNERS = {"run-autopilot.status": ("If invoked with `status`",),
                "run-autopilot.review-batch": ("If invoked with `review-batch`", "### Batch-End Review")}
# Rules the adaptation keeps verbatim (marked or not): statectl as sole state writer, transitions via phase-done,
# the fresh-session review boundary, every review cycle runs all lenses, the done gate's batch-end review. The base
# text of the four files carries no force-push rule.
KEPT_RULES = {
    "run-autopilot/SKILL.md": (
        "**`statectl` is the sole writer of `state.json`.**",
        "**Phase transitions are not field mutations** — use `autopilot phase-done --outcome <outcome>`",
        "The review surface runs in its own fresh session",
        "Do NOT continue into the next gate's phases in this session, even if context budget appears sufficient.",
        "review-rework loop (consensus + blind + doubt lenses, every cycle)",
        "blind and doubt scrutiny are LENSES inside every review cycle"),
    "run-autopilot/references/phase-build.md": (
        "do NOT continue into the review phases in the same session",),
    "run-autopilot/references/phase-review.md": (
        "cycle runs in its own fresh session",
        "**Then hand off to a fresh session for the next cycle.**",
        "Every cycle runs ALL lenses (its roster, PRD 00015): Alice (consensus), Blake (blind, PRD-only), Bob (doubt "
        "rubric D1-D5 + de-slop"),
    "run-autopilot/references/phase-done.md": (
        "Collect ALL pending items from across the batch and present them to the user.",
        "Interactively, this is mandatory if any items exist — never exit with items unpresented.",
        "Do NOT run the chunked Batch-End Review here — no human is present"),
}
UNSHIPPED_CLAIMS = ("Bob personal", "autoclaude environment")

LOOP = "> Requires: `run-autopilot.loop` (ovcaq-required)."
WAVE = "> Policy reference: `run-autopilot.wave` (ovcaq-required); not executable here."
RUN = "> Requires: `run-autopilot.run` (controller-required)."
STATUS = "> Requires: `run-autopilot.status` (controller-required)."
BATCH = "> Policy reference: `run-autopilot.review-batch` (controller-required); not executable here."
QUEUE = "> Requires: `work.queue` (controller-required)."


def lines_of(path: Path) -> list[str]:
    return [line for _, line, _ in marker_rows(path)]


def pinned_errors(path: Path, heading: str, command: str) -> list[str]:
    """The heading occurs once; its own or an enclosing section's marker names `command` as ovcaq-required, and its
    own marker, if any, names nothing else (not run-autopilot.run, not the other ovcaq command)."""
    rows = marker_rows(path)
    lines = [line for _, line, _ in rows]
    found = [index for index in heading_levels(lines) if lines[index] == heading]
    if len(found) != 1:
        return [f"{heading} occurs {len(found)} times"]
    own = marker_of(next((line for line in lines[found[0] + 1:] if line.strip()), ""))
    stack = {marker_of(raw) for raw in rows[found[0]][2]}
    if (command, "ovcaq-required") not in stack or (own and own != (command, "ovcaq-required")):
        return [f"{heading} is not marked {command} (ovcaq-required)"]
    return []


def placement_errors(path: Path, loop_headings: set[str]) -> list[str]:
    """No marker directly under a level-1 heading; every marker names a run-autopilot command; a loop or wave marker
    sits only in a loop section or below one; the file carries a run-autopilot.run marker."""
    rows = marker_rows(path)
    lines = [line for _, line, _ in rows]
    levels = heading_levels(lines)
    inside = {index for start, end, heading in spans(lines) if heading in loop_headings for index in range(start, end)}
    errors, runs = [], 0
    for index, line in enumerate(lines):
        found = marker_of(line)
        if not found:
            continue
        number = rows[index][0]
        above = next((at for at in range(index - 1, -1, -1) if lines[at].strip()), None)
        if above is not None and levels.get(above) == 1:
            errors.append(f"line {number}: marker under a level-1 heading")
        if not found[0].startswith("run-autopilot."):
            errors.append(f"line {number}: marker names {found[0]}")
        elif found[0] in OVCAQ_IDS and index not in inside:
            errors.append(f"line {number}: {found[0]} marker outside a loop section")
        runs += found[0] == "run-autopilot.run"
    return errors if runs else errors + ["no run-autopilot.run marker"]


def entry_errors(path: Path) -> list[str]:
    """Each entry-point paragraph occurs once, under its own controller-required marker and not the other's."""
    errors = []
    for needle, command, other in ENTRY_LINES:
        hits = [{marker_of(raw) for raw in markers} for _, line, markers in marker_rows(path) if needle in line]
        if len(hits) != 1:
            errors.append(f"{needle} occurs {len(hits)} times")
        elif (command, "controller-required") not in hits[0] or other in {found[0] for found in hits[0]}:
            errors.append(f"{needle} is not under {command} alone")
    return errors


def base_errors(old: list[str], path: Path) -> list[str]:
    """Each base heading once and in order, and every non-blank base line (as often as the base has it, marked or
    not) still between its base heading and the next base heading; new headings and markers may sit in between."""
    lines = lines_of(path)
    live, old_levels, errors, firsts = heading_levels(lines), heading_levels(old), [], []
    for index in old_levels:
        found = [at for at in live if lines[at] == old[index]]
        if len(found) == 1:
            firsts.append(found[0])
        else:
            errors.append(f"heading {old[index]!r} occurs {len(found)} times")
    if firsts != sorted(firsts):
        errors.append("base headings changed their order")
    if errors:
        return errors
    old_bounds, new_bounds, total = [0, *old_levels, len(old)], [0, *firsts, len(lines)], 0
    for region, label in enumerate(["(top)", *(old[index] for index in old_levels)]):
        want = Counter(line for at in range(old_bounds[region], old_bounds[region + 1])
                       if (line := old[at]).strip() and at not in old_levels)
        have = Counter(lines[new_bounds[region]:new_bounds[region + 1]])
        kept, total = sum(min(count, have[line]) for line, count in want.items()), total + want.total()
        if kept < want.total():
            errors.append(f"{label}: kept {kept} of {want.total()} lines")
    return errors if total else ["kept 0 of 0 lines"]


def coverage_errors(path: Path, exempt: set[str]) -> list[str]:
    """Every non-blank line below a heading of level >= 2, or below an H1 before its first subheading, sits in a
    section that a marker covers (its own or a parent's), unless its nearest heading is exempt."""
    rows = marker_rows(path)
    levels = heading_levels([line for _, line, _ in rows])
    unmarked, heading = [], "(top)"
    for index, (_, line, markers) in enumerate(rows):
        heading = line if index in levels else heading
        if line.strip() and levels.get(index) != 1 and not markers and heading not in exempt | set(unmarked):
            unmarked.append(heading)
    return [f"unmarked: {heading}" for heading in unmarked]


def anchor_errors(path: Path) -> list[str]:
    """Each anchor line occurs once under its command's ovcaq-required marker; a `references/waves.md` pointer in
    the operator runbook sits under the wave marker."""
    rows = marker_rows(path)
    lines = [line for _, line, _ in rows]
    runbook = {index for start, end, heading in spans(lines) if heading == RUNBOOK for index in range(start, end)}
    errors = []
    for prefix, command in ANCHORS:
        hits = [index for index, line in enumerate(lines) if line.startswith(prefix)]
        if len(hits) != 1:
            errors.append(f"{prefix} occurs {len(hits)} times")
        elif (command, "ovcaq-required") not in {marker_of(raw) for raw in rows[hits[0]][2]}:
            errors.append(f"{prefix} is not under {command}")
    return errors + [f"line {rows[index][0]}: waves.md pointer is not under run-autopilot.wave"
                     for index in sorted(runbook) if "references/waves.md" in lines[index]
                     and ("run-autopilot.wave", "ovcaq-required") not in {marker_of(raw) for raw in rows[index][2]}]


def route_errors(path: Path) -> list[str]:
    """Phase, gate-dispatch and state headings route to run-autopilot.run alone; run and status markers use the
    Requires form; a status or review-batch marker opens only a section holding its entry paragraph."""
    rows = marker_rows(path)
    lines = [line for _, line, _ in rows]
    owner = {start: end for start, end, _ in spans(lines)}
    errors, routed = [], 0
    for index, (number, line, markers) in enumerate(rows):
        if index in owner and line.startswith(ROUTED):
            routed += 1
            if {marker_of(raw) for raw in markers} != {RUN_PAIR}:
                errors.append(f"{line} is not routed to run-autopilot.run alone")
        found = marker_of(line)
        if found and found[0] in REQUIRES_ONLY and line.startswith("> Policy reference:"):
            errors.append(f"line {number}: {found[0]} marker in the Policy reference form")
        if found and found[0] in ENTRY_OWNERS:
            start = max((at for at in owner if at < index), default=index)
            if not any(text.startswith(ENTRY_OWNERS[found[0]]) for text in lines[start:owner.get(start, index)]):
                errors.append(f"line {number}: {found[0]} marker outside its entry section")
    return errors if routed else errors + ["no routed heading"]


def kept_errors(path: Path, needles: tuple[str, ...]) -> list[str]:
    lines = lines_of(path)
    return [f"lost: {needle[:40]}" for needle in needles if not any(needle in line for line in lines)]


def compatibility_errors(text: str) -> list[str]:
    """Unshipped-environment phrases in the frontmatter `compatibility:` value (continuation lines included)."""
    claim, inside = [], False
    for line in text.splitlines()[:split_frontmatter(text)[0]]:
        inside = line.startswith("compatibility:") or (inside and line[:1] in (" ", "\t"))
        if inside:
            claim.append(line)
    joined = " ".join(claim).lower()
    return [phrase for phrase in UNSHIPPED_CLAIMS if phrase.lower() in joined]


def doc(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / f"{name}.md"
    path.write_text(text)
    return path


def line_no(text: str, line: str) -> int:
    return text.splitlines().index(line) + 1


# --- ungated, and the pending split with tasks 14 and 15 ---

def test_run_autopilot_is_ungated_and_its_body_starts_with_the_portable_header():
    # Red today: SKILL.md still starts with the old 742-byte gate.
    assert not skill_is_gated(SKILL)
    offset, body = split_frontmatter((SKILL / "SKILL.md").read_text())
    assert offset and body.startswith(portable_header("run-autopilot"))
    assert header_errors(SKILL) == []


def test_pending_adaptation_is_exactly_the_references_tasks_14_and_15_have_not_adapted_yet():
    # The generic scans then cover every run-autopilot Markdown file that is not pending: the four task-13 files
    # plus each reference a later task has adapted.
    assert procedure_checks.PENDING_ADAPTATION == PENDING
    assert sorted(rel for rel in PENDING if not (SKILLS / rel).is_file()) == []
    on_disk = {path.relative_to(SKILLS).as_posix() for path in SKILL.rglob("*.md")}
    assert set(IN_SCOPE) <= on_disk - PENDING
    assert sorted(name for name, _ in skill_files(SKILL)) == sorted(on_disk - PENDING)


# --- command routing ---

def test_pinned_scan_needs_the_named_ovcaq_marker_on_the_section_or_a_parent_and_never_run(tmp_path):
    # Fixture test of the scan.
    good = {"loop": ("## Session Loop", "run-autopilot.loop", f"# A\n\n## Session Loop\n\n{LOOP}\n\nRuns.\n"),
            "wave": ("## Waves", "run-autopilot.wave", f"# A\n\n## Waves\n\n{WAVE}\n\nLanes.\n"),
            "parent": ("### Loop Detection", "run-autopilot.loop",
                       f"# A\n\n## Session Loop\n\n{LOOP}\n\n### Loop Detection\n\nExports.\n"),
            "under-run": ("### Operator runbook (unattended batches)", "run-autopilot.loop",
                          f"## State\n\n{RUN}\n\n### Operator runbook (unattended batches)\n\n{LOOP}\n\nWatch.\n")}
    for name, (heading, command, text) in good.items():
        assert pinned_errors(doc(tmp_path, name, text), heading, command) == [], name
    base = "# A\n\n## Session Loop\n\n{}\n\nRuns.\n"
    wrong = ["## Session Loop is not marked run-autopilot.loop (ovcaq-required)"]
    absent = ["## Session Loop occurs 0 times"]
    bad = {"run": (base.format(RUN), wrong), "avail": (base.format(LOOP.replace("ovcaq", "controller")), wrong),
           "other": (base.format(WAVE), wrong), "second": (base.format(f"Runs.\n\n{LOOP}"), wrong),
           "near-id": (base.format(LOOP.replace(".loop", ".looping")), wrong),
           "comment": (base.format(f"<!--\n{LOOP}\n-->"), wrong), "bare": (base.format("Text."), wrong),
           "run-parent": (f"## State\n\n{RUN}\n\n### Session Loop\n\nRuns.\n".replace("###", "##"), wrong),
           "near-heading": (base.format(LOOP).replace("Loop\n", "Loops\n"), absent),
           "twice": (base.format(LOOP) * 2, ["## Session Loop occurs 2 times"]), "empty": ("", absent)}
    for name, (text, expected) in bad.items():
        assert pinned_errors(doc(tmp_path, name, text), "## Session Loop", "run-autopilot.loop") == expected, name
    own_run = f"# A\n\n## Session Loop\n\n{LOOP}\n\n### Loop Detection\n\n{RUN}\n\nGo.\n"
    for name, own in (("own-run", own_run), ("own-wave", own_run.replace(RUN, WAVE))):
        assert pinned_errors(doc(tmp_path, name, own), "### Loop Detection", "run-autopilot.loop") == [
            "### Loop Detection is not marked run-autopilot.loop (ovcaq-required)"], name
    under_run = f"# A\n\n## State\n\n{RUN}\n\n### Session Loop\n\nRuns.\n"
    assert pinned_errors(doc(tmp_path, "inherit-run", under_run), "### Session Loop", "run-autopilot.loop") == [
        "### Session Loop is not marked run-autopilot.loop (ovcaq-required)"]


@pytest.mark.parametrize("heading", sorted(LOOP_SECTIONS))
def test_loop_and_unattended_sections_are_marked_with_their_ovcaq_required_command(heading):
    # Red today: no section of SKILL.md carries a marker.
    assert pinned_errors(SKILL / "SKILL.md", heading, LOOP_SECTIONS[heading]) == []


def test_placement_scan_keeps_loop_markers_in_loop_sections_and_off_level_one_headings(tmp_path):
    # Fixture test of the scan.
    loops = {"## Session Loop"}
    good = (f"# A\n\nIntro.\n\n## Gate\n\n{RUN}\n\nstatectl.\n\n## Session Loop\n\n{LOOP}\n\n### Waves\n\n{WAVE}\n\n"
            f"Lanes.\n\n## Status\n\n{STATUS}\n\nPrint.\n\n## Batch\n\n{BATCH}\n\nReplay.\n")
    assert placement_errors(doc(tmp_path, "good", good), loops) == []
    assert placement_errors(doc(tmp_path, "two-runs", f"## G\n\n{RUN}\n\n## H\n\n{RUN}\n"), loops) == []
    outside = f"## Gate\n\n{RUN}\n\n## Lanes\n\n{WAVE}\n"
    assert placement_errors(doc(tmp_path, "outside", outside), loops) == [
        f"line {line_no(outside, WAVE)}: run-autopilot.wave marker outside a loop section"]
    near = f"## Gate\n\n{RUN}\n\n## Session Loops\n\n{LOOP}\n"
    assert placement_errors(doc(tmp_path, "near", near), loops) == [
        f"line {line_no(near, LOOP)}: run-autopilot.loop marker outside a loop section"]
    h1 = f"# A\n\n{RUN}\n\n## Gate\n\n{RUN}\n"
    assert placement_errors(doc(tmp_path, "h1", h1), loops) == ["line 3: marker under a level-1 heading"]
    h1_loop = f"# Session Loop\n\n{LOOP}\n\n## Gate\n\n{RUN}\n"
    assert placement_errors(doc(tmp_path, "h1-loop", h1_loop), {"# Session Loop"}) == [
        "line 3: marker under a level-1 heading"]
    foreign = f"## Gate\n\n{RUN}\n\n## Queue\n\n{QUEUE}\n"
    assert placement_errors(doc(tmp_path, "foreign", foreign), loops) == [
        f"line {line_no(foreign, QUEUE)}: marker names work.queue"]
    assert placement_errors(doc(tmp_path, "no-run", f"## Session Loop\n\n{LOOP}\n"), loops) == [
        "no run-autopilot.run marker"]
    assert placement_errors(doc(tmp_path, "empty", ""), loops) == ["no run-autopilot.run marker"]


@pytest.mark.parametrize("rel", IN_SCOPE)
def test_markers_name_run_autopilot_commands_and_loop_markers_stay_in_loop_sections(rel):
    # Red today: no file carries a run-autopilot.run marker yet.
    loops = set(LOOP_SECTIONS) if rel.endswith("SKILL.md") else set()
    assert placement_errors(SKILLS / rel, loops) == []


def test_entry_scan_needs_each_entry_paragraph_under_its_own_command_only(tmp_path):
    # Fixture test of the scan.
    status, batch = "If invoked with `status`, print the summary.", "If invoked with `review-batch`, replay it."
    good = (f"## Entry Points\n\n{RUN}\n\n- list\n\n### Status\n\n{STATUS}\n\n{status}\n\n"
            f"### Batch\n\n{BATCH}\n\n{batch}\n")
    assert entry_errors(doc(tmp_path, "good", good)) == []
    policy = good.replace(STATUS, "> Policy reference: `run-autopilot.status` (controller-required); not executable "
                                  "here.")
    assert entry_errors(doc(tmp_path, "policy", policy)) == []
    status_bad = "If invoked with `status` is not under run-autopilot.status alone"
    batch_bad = "If invoked with `review-batch` is not under run-autopilot.review-batch alone"
    bad = {"run-only": (f"## Entry Points\n\n{RUN}\n\n{status}\n\n{batch}\n", [status_bad, batch_bad]),
           "swapped": (good.replace(STATUS, "@").replace(BATCH, STATUS).replace("@", BATCH), [status_bad, batch_bad]),
           "nested": (f"## Batch\n\n{BATCH}\n\n{batch}\n\n### Status\n\n{STATUS}\n\n{status}\n", [status_bad]),
           "avail": (good.replace(STATUS, STATUS.replace("controller", "ovcaq")), [status_bad]),
           "missing": (good.replace(status, "Print."), ["If invoked with `status` occurs 0 times"]),
           "near": (good.replace("`status`", "`statuses`"), ["If invoked with `status` occurs 0 times"]),
           "twice": (good.replace(batch, f"{batch}\n\n{batch}"), ["If invoked with `review-batch` occurs 2 times"]),
           "empty": ("", ["If invoked with `status` occurs 0 times", "If invoked with `review-batch` occurs 0 times"])}
    for name, (text, expected) in bad.items():
        assert entry_errors(doc(tmp_path, name, text)) == expected, name


def test_status_and_review_batch_entry_points_sit_under_their_own_markers():
    # Red today: the Entry Points section is unmarked.
    assert entry_errors(SKILL / "SKILL.md") == []


ANCHORED = (f"## Session Loop\n\n{LOOP}\n\n**Hand-off = write state, print banner, end the turn.** Then exit.\n\n"
            f"**Stand-down procedure (a peer owns it).** Ask.\n\n{RUNBOOK}\n\n{LOOP}\n\n- **Watch**: the log.\n\n"
            f"#### Waves\n\n{WAVE}\n\n- **Run a wave (parallel lanes)**: see `references/waves.md`.\n\n"
            f"## Gate\n\n{RUN}\n")


def test_anchor_scan_needs_the_wave_bullet_and_loop_anchors_under_their_own_ovcaq_markers(tmp_path):
    # Fixture test of the scan.
    assert anchor_errors(doc(tmp_path, "good", ANCHORED)) == []
    wave_bad = "- **Run a wave is not under run-autopilot.wave"
    no_wave = ANCHORED.replace(f"#### Waves\n\n{WAVE}\n\n", "")
    pointer = ANCHORED.replace("- **Watch**: the log.", "- **Watch**: the log.\n\n- Lanes: `references/waves.md`.")
    under_run = ANCHORED.replace(f"#### Waves\n\n{WAVE}", f"## Lanes\n\n{RUN}")
    bad = {"inherits-loop": (no_wave, [wave_bad, f"line {line_no(no_wave, ANCHORED.splitlines()[-5])}: waves.md "
                                                 "pointer is not under run-autopilot.wave"]),
           "under-run": (under_run, [wave_bad]),
           "pointer": (pointer, ["line 15: waves.md pointer is not under run-autopilot.wave"]),
           "avail": (ANCHORED.replace(WAVE, WAVE.replace("ovcaq", "controller")),
                     [wave_bad, "line 19: waves.md pointer is not under run-autopilot.wave"]),
           "loop-run": (ANCHORED.replace(LOOP, RUN, 1),
                        ["**Hand-off = write state, print banner, end the turn.** is not under run-autopilot.loop",
                         "**Stand-down procedure is not under run-autopilot.loop"]),
           "renamed": (ANCHORED.replace("**Stand-down", "**Stand down"), ["**Stand-down procedure occurs 0 times"]),
           "twice": (ANCHORED.replace("- **Watch**", "- **Run a wave**: twice.\n- **Watch**"),
                     ["- **Run a wave occurs 2 times"]),
           "empty": ("", [f"{prefix} occurs 0 times" for prefix, _ in ANCHORS])}
    for name, (text, expected) in bad.items():
        assert anchor_errors(doc(tmp_path, name, text)) == expected, name


def test_wave_bullet_and_loop_anchors_sit_under_their_ovcaq_required_commands():
    # Red today: SKILL.md carries no marker.
    assert anchor_errors(SKILL / "SKILL.md") == []


ROUTES = (f"# G\n\n## Overview\n\n{RUN}\n\n## Phase 0: Selection\n\n{RUN}\n\n### Step\n\nGo.\n\n## Entry Points\n\n"
          f"{RUN}\n\n### Status\n\n{STATUS}\n\nIf invoked with `status`, print.\n\n### Batch\n\n{BATCH}\n\n"
          f"If invoked with `review-batch`, replay.\n\n## Gate Dispatch\n\n{RUN}\n\nRead.\n\n### Batch-End Review\n\n"
          f"{BATCH}\n\nPresent.\n")


def test_route_scan_pins_phase_headings_to_run_in_the_requires_form_and_entry_ids_to_entry_sections(tmp_path):
    # Fixture test of the scan.
    assert route_errors(doc(tmp_path, "good", ROUTES)) == []
    phase0, gate = f"## Phase 0: Selection\n\n{RUN}", f"## Gate Dispatch\n\n{RUN}"
    policy_run = RUN.replace("Requires:", "Policy reference:").replace(").", "); not executable here.")
    policy_status = STATUS.replace("Requires:", "Policy reference:").replace(").", "); not executable here.")
    phase_off = "## Phase 0: Selection is not routed to run-autopilot.run alone"
    gate_off = "## Gate Dispatch is not routed to run-autopilot.run alone"
    bad = {"phase-batch": (ROUTES.replace(phase0, phase0.replace(RUN, BATCH)),
                           [phase_off, "line 9: run-autopilot.review-batch marker outside its entry section"]),
           "phase-policy": (ROUTES.replace(phase0, phase0.replace(RUN, policy_run)),
                            ["line 9: run-autopilot.run marker in the Policy reference form"]),
           "phase-loop": (ROUTES.replace(phase0, phase0.replace(RUN, LOOP)), [phase_off]),
           "phase-bare": (ROUTES.replace(phase0, "## Phase 0: Selection"), [phase_off]),
           "gate-status": (ROUTES.replace(gate, gate.replace(RUN, STATUS)),
                           [gate_off, "line 33: run-autopilot.status marker outside its entry section"]),
           "status-policy": (ROUTES.replace(STATUS, policy_status),
                             ["line 21: run-autopilot.status marker in the Policy reference form"]),
           "status-elsewhere": (ROUTES.replace("### Step\n\nGo.", f"### Step\n\n{STATUS}\n\nGo."),
                                ["line 13: run-autopilot.status marker outside its entry section"]),
           "unrouted": (f"## Gate\n\n{RUN}\n", ["no routed heading"])}
    for name, (text, expected) in bad.items():
        assert route_errors(doc(tmp_path, name, text)) == expected, name


@pytest.mark.parametrize("rel", IN_SCOPE)
def test_phase_gate_and_state_sections_route_to_run_and_entry_ids_stay_at_their_entry_points(rel):
    # Red today: no phase heading carries a marker.
    assert route_errors(SKILLS / rel) == []


def test_coverage_scan_needs_every_section_marked_on_itself_or_a_parent_unless_exempt(tmp_path):
    # Fixture test of the scan.
    good = {"nested": (f"# A\n\n## Gate\n\n{RUN}\n\nstatectl.\n\n### Sub\n\nInherits.\n\n## Refs\n\nList.\n",
                       {"## Refs"}),
            "h1-exempt": (f"# A\n\nSummary.\n\n## Gate\n\n{RUN}\n", {"# A"}), "empty": ("", set())}
    for name, (text, exempt) in good.items():
        assert coverage_errors(doc(tmp_path, name, text), exempt) == [], name
    gate = f"## Gate\n\n{RUN}\n\nGo.\n"
    bad = {"h2": (f"# A\n\n{gate}\n## Model\n\nRun all.\n\n### Deeper\n\nMore.\n",
                  ["unmarked: ## Model", "unmarked: ### Deeper"]),
           "h1-intro": (f"# A\n\nIntro.\n\n{gate}", ["unmarked: # A"]),
           "top": (f"Loose.\n\n{gate}", ["unmarked: (top)"]),
           "heading-only": (f"{gate}\n## Other\n\n### Sub\n\n{RUN}\n", ["unmarked: ## Other"]),
           "late": (f"## Gate\n\nGo.\n\n{RUN}\n", ["unmarked: ## Gate"]),
           "comment": (f"## Gate\n\n<!-- {RUN} -->\n\nGo.\n", ["unmarked: ## Gate"]),
           "near-exempt": (f"{gate}\n## Refs too\n\nList.\n", ["unmarked: ## Refs too"]),
           "exempt-parent": (f"{gate}\n## Refs\n\n### Deep\n\nList.\n", ["unmarked: ### Deep"])}
    for name, (text, expected) in bad.items():
        assert coverage_errors(doc(tmp_path, name, text), {"## Refs"}) == expected, name


@pytest.mark.parametrize("rel", IN_SCOPE)
def test_every_section_is_covered_by_a_marker_except_the_header_summary_and_reference_index(rel):
    # Red today: no section carries a marker.
    assert coverage_errors(SKILLS / rel, EXEMPT.get(rel, set())) == []


# --- preservation (marking is the adaptation, rewriting is not) ---

OLD = (["# T", "", "## A"] + [f"line {n} of A." for n in range(1, 11)] + ["", "## B"]
       + [f"line {n} of B." for n in range(11, 21)])


def test_base_scan_needs_headings_once_in_order_and_every_line_in_its_own_section(tmp_path):
    # Fixture test of the scan.
    text = "\n".join(OLD) + "\n"
    good = {"same": text,
            "marked": text.replace("## A\n", f"## A\n\n{RUN}\n\n").replace("## B\n", f"## B\n\n{LOOP}\n\n"),
            "new-heading": f"## Portable entry point\n\nPaths.\n\n{text}",
            "moved-within": text.replace("line 2 of A.\n", "").replace("line 10 of A.\n", f"### New\n\n{WAVE}\n\n"
                                                                       "line 10 of A.\nline 2 of A.\n")}
    for name, body in good.items():
        assert base_errors(OLD, doc(tmp_path, name, body)) == [], name
    section_a, section_b = text.split("## B\n")
    bad = {"one-dropped": (text.replace("line 7 of A.\n", ""), ["## A: kept 9 of 10 lines"]),
           "two-dropped": (text.replace("line 7 of A.\n", "").replace("line 12 of B.\n", ""),
                           ["## A: kept 9 of 10 lines", "## B: kept 9 of 10 lines"]),
           "reworded": (text.replace("of A.", "in A."), ["## A: kept 0 of 10 lines"]),
           "commented": (text.replace("line 3 of A.", "<!-- line 3 of A.").replace("line 4 of A.", "line 4 of A. -->"),
                         ["## A: kept 8 of 10 lines"]),
           "crossed": (text.replace("line 2 of A.\n", "").replace("line 20 of B.\n", "line 20 of B.\nline 2 of A.\n"),
                       ["## A: kept 9 of 10 lines"]),
           "swapped": (section_a.replace("\n".join(OLD[3:13]), "\n".join(OLD[15:25])) + "## B\n"
                       + section_b.replace("\n".join(OLD[15:25]), "\n".join(OLD[3:13])),
                       ["## A: kept 0 of 10 lines", "## B: kept 0 of 10 lines"]),
           "renamed": (text.replace("## B", "## Bee"), ["heading '## B' occurs 0 times"]),
           "twice": (text + "\n## B\n", ["heading '## B' occurs 2 times"]),
           "order": (section_a.replace("## A\n", f"## B\n{section_b}\n## A\n"), ["base headings changed their order"]),
           "empty": ("", ["heading '# T' occurs 0 times", "heading '## A' occurs 0 times",
                          "heading '## B' occurs 0 times"])}
    for name, (body, expected) in bad.items():
        assert base_errors(OLD, doc(tmp_path, name, body)) == expected, name
    assert base_errors(["# T", ""], doc(tmp_path, "no-content", "# T\n")) == ["kept 0 of 0 lines"]
    fences = ["## A", "```", "code", "```"]
    assert base_errors(fences, doc(tmp_path, "one-fence", "## A\n```\ncode\n")) == ["## A: kept 2 of 3 lines"]


@pytest.mark.parametrize("rel", IN_SCOPE)
def test_adapted_file_keeps_every_base_heading_in_order_and_every_base_line_in_its_section(rel, monkeypatch):
    # Regression guard (holds today: the files equal the task base); fails when the adaptation drops, rewrites or
    # moves procedure across base sections instead of marking them. SKILL.md's base is the body after the old gate.
    # The adaptation only inserts headers, headings and markers, so no base line is exempt.
    monkeypatch.setattr(test_procedures_work, "GATED_COMMIT", BASE_COMMIT)
    assert base_errors(baseline_body(rel).splitlines(), SKILLS / rel) == []


def test_kept_rule_scan_needs_each_needle_verbatim_on_one_visible_line(tmp_path):
    # Fixture test of the scan.
    needles = ("never exit with items unpresented", "present them to the user")
    text = "## R\n\nInteractively, never exit with items unpresented.\n\nCollect and present them to the user.\n"
    good = {"plain": text, "marked": text.replace("## R\n", f"## R\n\n{RUN}\n"),
            "fenced": f"## R\n\n```\n{text}```\n"}
    for name, body in good.items():
        assert kept_errors(doc(tmp_path, name, body), needles) == [], name
    lost = "lost: never exit with items unpresented"
    bad = {"deleted": text.replace("Interactively, never exit with items unpresented.\n", ""),
           "edited": text.replace("never exit", "rarely exit"),
           "wrapped": text.replace("with items", "with\nitems"),
           "comment": text.replace("Interactively, never exit with items unpresented.",
                                   "<!-- Interactively, never exit with items unpresented. -->")}
    for name, body in bad.items():
        assert kept_errors(doc(tmp_path, name, body), needles) == [lost], name
    assert kept_errors(doc(tmp_path, "empty", ""), needles) == [lost, "lost: present them to the user"]


@pytest.mark.parametrize("rel", sorted(KEPT_RULES))
def test_adapted_file_keeps_its_load_bearing_rules_verbatim(rel):
    # Regression guard (holds today: the files equal the task base); fails when the adaptation drops statectl as
    # sole writer, phase-done transitions, the fresh-session review boundary, the all-lenses rule or the batch-end
    # review instead of marking them.
    assert kept_errors(SKILLS / rel, KEPT_RULES[rel]) == []


# --- frontmatter ---

def front(lines: str) -> str:
    return f"---\nname: run-autopilot\n{lines}\n---\n\nBody names Bob personal autoclaude environment.\n"


def test_compatibility_scan_reads_only_the_compatibility_value_with_its_continuation():
    # Fixture test of the scan.
    good = {"shipped": 'compatibility: "Needs the autopilot controller for stateful commands."',
            "absent": "description: x",
            "description": 'description: "Bob personal autoclaude environment"\ncompatibility: "Python 3.11"',
            "next-key": "compatibility: >-\n  Python 3.11\nnote: Bob personal"}
    for name, lines in good.items():
        assert compatibility_errors(front(lines)) == [], name
    bad = {"base": ('compatibility: "Requires Bob personal Claude/autoclaude environment or equivalent host adapters."',
                    ["Bob personal", "autoclaude environment"]),
           "folded": ("compatibility: >-\n  Requires a host.\n  Runs in the AUTOCLAUDE ENVIRONMENT.",
                      ["autoclaude environment"]),
           "lower": ('compatibility: "bob personal setup"', ["Bob personal"])}
    for name, (lines, expected) in bad.items():
        assert compatibility_errors(front(lines)) == expected, name
    assert compatibility_errors("compatibility: Bob personal\n") == []


def test_compatibility_claims_no_unshipped_environment():
    # Red today: the value says "Requires Bob personal Claude/autoclaude environment ...".
    assert compatibility_errors((SKILL / "SKILL.md").read_text()) == []
