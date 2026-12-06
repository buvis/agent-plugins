"""Adapted skill: run-autopilot, SKILL.md and the three phase gates (AP00015 task 13).

run-autopilot has no local command (design §3, per-skill table): every section of SKILL.md, phase-build.md,
phase-review.md and phase-done.md that describes the controller's run is a controller template, so the adaptation
marks sections and keeps the procedure. Loop, session-loop and unattended sections name `run-autopilot.loop` or
`.wave` (ovcaq-required); the status and review-batch entry points name their own ids. The other 14 references are
procedure_checks.PENDING_ADAPTATION (tasks 14 and 15). The generic header, lifecycle, placeholder and marker scans
live in test_procedures.py. These tests stay red until the adaptation lands, except the ones whose comment names them
a regression guard that already holds or a fixture test of a scan."""

from __future__ import annotations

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
    "doubt-review-rubric", "hook-recovery", "lane-fast-track", "lane-solo", "model-ladder", "recovery",
    "state-schema", "unattended-contract", "waves"))
# Base headings (rg -n "^#" at BASE_COMMIT) whose text names the session loop, a wave or unattended runs. All three
# are in SKILL.md; no phase-gate heading names one.
LOOP_SECTIONS = {
    "## Session Loop": "run-autopilot.loop",
    "### Loop Detection": "run-autopilot.loop",
    "### Operator runbook (unattended batches)": "run-autopilot.loop",
}
OVCAQ_IDS = ("run-autopilot.loop", "run-autopilot.wave")
# (text that opens the entry point's paragraph, its command, the other entry command it must not sit under)
ENTRY_LINES = (("If invoked with `status`", "run-autopilot.status", "run-autopilot.review-batch"),
               ("If invoked with `review-batch`", "run-autopilot.review-batch", "run-autopilot.status"))
SHARE_PERCENT = 95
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
    own marker never names run-autopilot.run."""
    rows = marker_rows(path)
    lines = [line for _, line, _ in rows]
    found = [index for index in heading_levels(lines) if lines[index] == heading]
    if len(found) != 1:
        return [f"{heading} occurs {len(found)} times"]
    own = marker_of(next((line for line in lines[found[0] + 1:] if line.strip()), ""))
    stack = {marker_of(raw) for raw in rows[found[0]][2]}
    if (command, "ovcaq-required") not in stack or (own and own[0] == "run-autopilot.run"):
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


def base_errors(old: list[str], path: Path, percent: int = SHARE_PERCENT) -> list[str]:
    """Each base heading once and in order; >= `percent` of the other non-blank base lines verbatim, marked or not."""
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
    content = [line for index, line in enumerate(old) if line.strip() and index not in old_levels]
    present = set(lines)
    kept = sum(line in present for line in content)
    if not content or kept * 100 < percent * len(content):
        errors.append(f"kept {kept} of {len(content)} lines")
    return errors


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


def test_pending_adaptation_is_exactly_the_14_references_tasks_14_and_15_adapt():
    # The generic scans then cover exactly the four task-13 files of run-autopilot.
    assert procedure_checks.PENDING_ADAPTATION == PENDING
    assert sorted(rel for rel in PENDING if not (SKILLS / rel).is_file()) == []
    assert sorted(name for name, _ in skill_files(SKILL)) == sorted(IN_SCOPE)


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
    assert pinned_errors(doc(tmp_path, "own-run", own_run), "### Loop Detection", "run-autopilot.loop") == [
        "### Loop Detection is not marked run-autopilot.loop (ovcaq-required)"]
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


# --- preservation (marking is the adaptation, rewriting is not) ---

OLD = (["# T", "", "## A"] + [f"line {n} of A." for n in range(1, 11)] + ["", "## B"]
       + [f"line {n} of B." for n in range(11, 21)])


def test_base_scan_needs_headings_once_in_order_and_95_percent_of_lines_marked_or_not(tmp_path):
    # Fixture test of the scan.
    text = "\n".join(OLD) + "\n"
    good = {"same": text, "one-dropped": text.replace("line 7 of A.\n", ""),
            "marked": text.replace("## A\n", f"## A\n\n{RUN}\n\n").replace("## B\n", f"## B\n\n{LOOP}\n\n"),
            "new-heading": f"## Portable entry point\n\nPaths.\n\n{text}"}
    for name, body in good.items():
        assert base_errors(OLD, doc(tmp_path, name, body)) == [], name
    section_a, section_b = text.split("## B\n")
    bad = {"two-dropped": (text.replace("line 7 of A.\n", "").replace("line 12 of B.\n", ""),
                           ["kept 18 of 20 lines"]),
           "reworded": (text.replace("of A.", "in A."), ["kept 10 of 20 lines"]),
           "commented": (text.replace("line 3 of A.", "<!-- line 3 of A.").replace("line 4 of A.", "line 4 of A. -->"),
                         ["kept 18 of 20 lines"]),
           "renamed": (text.replace("## B", "## Bee"), ["heading '## B' occurs 0 times"]),
           "twice": (text + "\n## B\n", ["heading '## B' occurs 2 times"]),
           "order": (section_a.replace("## A\n", f"## B\n{section_b}\n## A\n"), ["base headings changed their order"]),
           "empty": ("", ["heading '# T' occurs 0 times", "heading '## A' occurs 0 times",
                          "heading '## B' occurs 0 times", "kept 0 of 20 lines"])}
    for name, (body, expected) in bad.items():
        assert base_errors(OLD, doc(tmp_path, name, body)) == expected, name
    assert base_errors(["# T", ""], doc(tmp_path, "no-content", "# T\n")) == ["kept 0 of 0 lines"]
    assert base_errors(OLD, doc(tmp_path, "strict", text.replace("line 7 of A.\n", "")), percent=100) == [
        "kept 19 of 20 lines"]


@pytest.mark.parametrize("rel", IN_SCOPE)
def test_adapted_file_keeps_its_base_headings_in_order_and_95_percent_of_its_lines(rel, monkeypatch):
    # Regression guard (holds today: the files equal the task base); fails when the adaptation rewrites procedure
    # instead of marking sections. SKILL.md's base is the body after the old gate.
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
