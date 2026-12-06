"""Adapted run-autopilot references: recovery.md and state-schema.md, and the D1-D3 replan floor (AP00015 task 14).

Both files leave procedure_checks.PENDING_ADAPTATION, so the generic header, lifecycle, placeholder and marker scans in
test_procedures.py cover them. Every section is marked: the loop-mode stall procedure names `run-autopilot.loop`
(ovcaq-required), every other marker names `run-autopilot.run` (controller-required) in the `> Requires:` form. The
replan text replaces the `max(40000 ...)` schedule and the 30K-overhead floor with `reports.replan_budget` (floor
65000) and the byte re-split rule. The function-level replan and split tests live in test_procedures.py; these tests
read the prose. The comments say which tests stay red until the adaptation lands."""

from __future__ import annotations

import re
from pathlib import Path

import procedure_checks
import pytest
import test_procedures_work
from procedure_checks import SKILLS, marker_of, reports, skill_files
from test_procedures_run_autopilot import (
    IN_SCOPE, LOOP, RUN, STATUS, WAVE, base_errors, coverage_errors, doc, kept_errors, line_no)
from test_procedures_work import NEGATION, STALE, baseline_body, heading_levels, marker_rows, sections, spans

SKILL = SKILLS / "run-autopilot"
BASE_COMMIT = "2049f9c32ed577595b75d2c60c47cc0ff340a71c"  # task 14 base: both references before adaptation
RECOVERY = "run-autopilot/references/recovery.md"
STATE_SCHEMA = "run-autopilot/references/state-schema.md"
FILES = (RECOVERY, STATE_SCHEMA)
LOOP_HEADING = "## Loop-mode stall procedure (PRD 00017)"
LOOP_PAIR = ("run-autopilot.loop", "ovcaq-required")
RUN_PAIR = ("run-autopilot.run", "controller-required")
# Literal headings (rg -n "^#" at BASE_COMMIT, level >= 2) and the command whose marker covers each: the loop section
# carries its own loop marker and its two subsections inherit it; every other section routes to run-autopilot.run.
ROUTES = {
    RECOVERY: {
        LOOP_HEADING: LOOP_PAIR,
        "### Stall `site` slugs": LOOP_PAIR,
        "### Systemic-park breaker interaction (`batch.parks_consecutive`)": LOOP_PAIR,
        "## Cap rotation": RUN_PAIR,
        "## Work-phase abort: replan procedure": RUN_PAIR,
        "## Crash recovery: escalation_exhausted seen at Phase 0": RUN_PAIR,
        "## plan-tasks stall: oversized task": RUN_PAIR,
        "## Rework escalation exhausted": RUN_PAIR,
        "### Fable rescue gate (PRD 00076)": RUN_PAIR,
        "### Stall move": RUN_PAIR,
        "## Cap-Pause Resume Handler": RUN_PAIR,
    },
    STATE_SCHEMA: {heading: RUN_PAIR for heading in (
        "## Schema", "## Field Descriptions", "## Marker files", "## Custody journal", "## Attempt ledger",
        "## Convergence rows", "## Fable rescue ledger", "### `fablectl.py` - the sole writer",
        "## Research Evidence Schema", "## Batch Deferred Log", "## Build-Session Model Promotion Signals",
        "## Two more CLI verbs", "## Skip Logic")},
}
LOOP_HEADINGS = {RECOVERY: LOOP_HEADING, STATE_SCHEMA: None}
# Where each file states the replan budget (design D1-D3: recovery.md:159, state-schema.md:206).
SCOPES = {RECOVERY: "## Work-phase abort: replan procedure", STATE_SCHEMA: "| `replan_count` |"}
# The base lines the D1-D3 fix rewrites; every other base line stays in its base section.
REWRITTEN = {RECOVERY: "3. **Budget floor guard:**", STATE_SCHEMA: "| `replan_count` |"}
# Base lines the D1-D3 fix may rewrite: the schedule line or row, and recovery's replan directive that halved the budget.
ALLOWLISTED = {RECOVERY: (REWRITTEN[RECOVERY], "      runtime, so split fine-grained."),
               STATE_SCHEMA: (REWRITTEN[STATE_SCHEMA],)}
RESPLIT = ("On `subagent_prompt_overrun`, re-split the task by `reports.split_by_prompt_bytes` against 45000 bytes; "
           "do not only lower the token budget.")
BANS = (("max(40000", re.compile(r"max\(\s*40000")),
        ("40K floor", re.compile(r"(?<![\w.,])40(?:K|000|,000)(?![\w,])", re.I)),
        ("30K overhead", re.compile(r"(?<![\w.,])30(?:K|000|,000)\s+(?:tokens?\s+)?overhead", re.I)))
BUDGET_NAME = re.compile(r"(?<![\w.])reports\.replan_budget(?!\w)")
FLOOR = re.compile(r"\bfloor(?:ed)?\W+(?:(?:at|of|is)\W+)?(\d{4,})\b|\b(\d{4,})(?:[- ]tokens?)?\W+floor\b", re.I)
LIMIT = re.compile(r"\bagainst\s+(\d{4,})\s+bytes\b")
CLAUSE_SPLIT = re.compile(r"(?<=[.;!?])\s+|,\s+|\s+[—–-]\s+")
# Rules the adaptation keeps verbatim: replan_count > 5 pause or stall, the loop-mode replan_exhausted stall,
# statectl as the writer, and the Fable rescue gate staying human-gated.
KEPT_RULES = {
    RECOVERY: (
        "If `replan_count > 5` AND the same task keeps aborting, the task is genuinely too execution-heavy for a "
        "single agent turn.",
        'follow the "Loop-mode stall procedure" above with `site: "replan_exhausted"` and continue the batch',
        "tasks-clear` (clears `state.tasks`, `tasks_total`, and `tasks_completed` in one write)",
        "The one exception is the human-gated Fable rescue gate below.",
        "`fable` is the human-gated rung above `opus`",
        "this gate is the only thing that ever selects it."),
    STATE_SCHEMA: (
        "Phase 0 PAUSEs only when `replan_count > 5` AND the same task keeps aborting",
        "`cli/statectl.py`'s `append_attempt_rows` is the only writer",
        "never edit `fable-requests.json` directly",
        "which is exactly what the one-approval-per-PRD latch depends on"),
}
# The rewritten line keeps the base line verbatim before the first cut and from the second cut on (only the schedule
# between them changes), and holds the budget call as a whole backticked span.
SPLICES = {RECOVERY: ("max(40000", "If `replan_count > 5`", "`target_budget = reports.replan_budget(replan_count)`"),
           STATE_SCHEMA: ("Each replan tightens", "Phase 0 PAUSEs", "`reports.replan_budget(replan_count)`")}
# Every budget number the replan text affirms is a replan_budget value or an estimator, plan or cap constant.
ALLOWED = ({reports.replan_budget(count) for count in range(1, 7)}
           | {reports.ESTIMATOR_OVERHEAD_TOKENS, reports.MIN_CONTENT_TOKENS, reports.PROMPT_PLAN_BYTES,
              reports.PROMPT_CAP_BYTES})
NUMBER = re.compile(r"(?<![\w.])(?<!\d,)(\d{1,3}(?:,\d{3})+|\d{4,}|\d+K)(?!\w|,\d)", re.I)
HALVE = re.compile(r"\bhalv", re.I)
MIN_MAX = re.compile(r"\b(?:min|max)\s*\(")
BUDGET_ONLY = re.compile(r"(?<!not )\bonly\s+lowers?\s+the\s+(?:token\s+)?budget\b|\b(?:never|not|no)\s+re-?split", re.I)
SENTENCE = re.compile(r"(?<=[.!?])\s+")
LEAD = re.compile(r"\s*(?:\d+\.|[a-z]\.|[-*+|])?\s*")


def affirmed_clauses(text: str) -> list[str]:
    return [part for part in CLAUSE_SPLIT.split(text) if not (NEGATION.search(part) or STALE.search(part))]


def scoped_lines(path: Path, anchor: str) -> list[str]:
    """Visible lines of the section headed `anchor`, or the lines that start with `anchor` (a table row)."""
    rows = marker_rows(path)
    if anchor.startswith("#"):
        return [line for section in sections(rows, anchor) if section[0][1] == anchor for _, line, _ in section]
    return [line for _, line, _ in rows if line.startswith(anchor)]


def stated(path: Path, anchor: str, pattern: re.Pattern) -> set[int]:
    """The numbers `pattern` captures in affirmative clauses of the scoped replan text."""
    return {int(next(group for group in match.groups() if group))
            for line in scoped_lines(path, anchor) for clause in affirmed_clauses(line)
            for match in pattern.finditer(clause)}


def replan_prose_errors(path: Path, anchor: str) -> list[str]:
    """No old schedule anywhere (comments included); the scoped text names reports.replan_budget affirmatively and
    never negated, states the 65000 floor and carries the re-split sentence on one visible line."""
    errors = [f"line {number}: {label}" for number, line, _ in marker_rows(path, raw=True)
              for label, pattern in BANS if pattern.search(line)]
    lines = scoped_lines(path, anchor)
    clauses = [clause for line in lines for clause in CLAUSE_SPLIT.split(line) if BUDGET_NAME.search(clause)]
    if any(NEGATION.search(clause) or STALE.search(clause) for clause in clauses):
        errors.append("replan text negates reports.replan_budget")
    if not any(BUDGET_NAME.search(clause) for line in lines for clause in affirmed_clauses(line)):
        errors.append("replan text does not name reports.replan_budget")
    if reports.replan_budget(2) not in stated(path, anchor, FLOOR):
        errors.append("replan text does not state the 65000 floor")
    if not any(RESPLIT in line for line in lines):
        errors.append("replan text lacks the re-split sentence")
    return errors


def number_of(text: str) -> int:
    return int(text[:-1]) * 1000 if text[-1] in "Kk" else int(text.replace(",", ""))


def live_resplit(line: str) -> bool:
    """The re-split sentence opens its line, list item or cell, or follows a plain sentence with no negation or
    staleness word; the sentence after it is not stale."""
    at = line.index(RESPLIT)
    before, after = line[:at], line[at + len(RESPLIT):]
    last = SENTENCE.split(before.strip())[-1]
    opens = LEAD.fullmatch(before) or (before.rstrip().endswith((".", "!")) and not (NEGATION.search(last)
                                                                                      or STALE.search(last)))
    return bool(opens) and not STALE.search(SENTENCE.split(after.strip())[0])


def schedule_errors(path: Path, anchor: str, base: set[str]) -> list[str]:
    """The scoped replan text affirms only ALLOWED numbers, never halves the budget outside its base lines, never
    caps it with min or max, keeps every re-split sentence live and never says to only lower the budget."""
    lines = scoped_lines(path, anchor)
    numbers = {number_of(match.group(1)) for line in lines for clause in affirmed_clauses(line)
               for match in NUMBER.finditer(clause)}
    errors = [f"replan text states {value}" for value in sorted(numbers - ALLOWED)]
    if any(HALVE.search(clause) for line in lines if line not in base for clause in affirmed_clauses(line)):
        errors.append("replan text halves the budget")
    if any(MIN_MAX.search(line) for line in lines):
        errors.append("replan text caps the budget with min or max")
    if not all(live_resplit(line) for line in lines if RESPLIT in line):
        errors.append("re-split sentence sits in dead text")
    if any(BUDGET_ONLY.search(line.replace(RESPLIT, "")) for line in lines):
        errors.append("replan text keeps the budget-only rule")
    return errors


def rewrite_errors(path: Path, old: str, prefix: str, cut: tuple[str, str, str]) -> list[str]:
    """The one line starting with `prefix` equals the base line `old` outside the schedule span (from cut[0] up to
    cut[1]) and holds the budget span cut[2]."""
    hits = [line for _, line, _ in marker_rows(path) if line.startswith(prefix)]
    if len(hits) != 1:
        return [f"{prefix} occurs {len(hits)} times"]
    head, tail, line = old[:old.index(cut[0])], old[old.index(cut[1]):], hits[0]
    kept = line.startswith(head) and line.endswith(tail) and len(line) >= len(head) + len(tail)
    return ([] if kept else ["base text outside the schedule changed"]) + ([] if cut[2] in line else
                                                                            [f"lacks {cut[2]}"])


def route_name(markers: list[str]) -> str:
    got = marker_of(markers[-1]) if markers else None
    return f"{got[0]} ({got[1]})" if got else "nothing"


def route_table_errors(path: Path, table: dict[str, tuple[str, str]], loop_heading: str | None) -> list[str]:
    """Each heading occurs once and its innermost marker (own or a parent's) names its command; the loop heading
    carries its own loop marker and every non-blank line in its span routes to run-autopilot.loop by its innermost
    marker; every other marker line is the run-autopilot.run Requires form."""
    rows = marker_rows(path)
    lines = [line for _, line, _ in rows]
    levels, errors, own_loop = heading_levels(lines), [], None
    for heading, pair in table.items():
        found = [index for index in levels if lines[index] == heading]
        if len(found) != 1:
            errors.append(f"{heading} occurs {len(found)} times")
            continue
        markers = rows[found[0]][2]
        got = marker_of(markers[-1]) if markers else None
        if got != pair:
            errors.append(f"{heading} routes to {f'{got[0]} ({got[1]})' if got else 'nothing'}")
        if heading == loop_heading:
            first = next((at for at in range(found[0] + 1, len(lines)) if lines[at].strip()), None)
            if first is not None and marker_of(lines[first]) == LOOP_PAIR:
                own_loop = first
                end = next(stop for start, stop, _ in spans(lines) if start == found[0])
                errors += [f"line {rows[at][0]}: {heading} span routes to {route_name(rows[at][2])}"
                           for at in range(found[0], end) if lines[at].strip()
                           and (not rows[at][2] or marker_of(rows[at][2][-1]) != LOOP_PAIR)]
            else:
                errors.append(f"{heading} has no own run-autopilot.loop marker")
    return errors + [f"line {rows[index][0]}: marker is not the run-autopilot.run Requires form"
                     for index, line in enumerate(lines)
                     if marker_of(line) and line != RUN and index != own_loop]


def allowlisted_base_errors(old: list[str], path: Path, prefixes: str | tuple[str, ...]) -> list[str]:
    """base_errors with each base line that starts with one of `prefixes` exempt (the D1-D3 rewrite); each prefix
    must name exactly one base line."""
    prefixes = (prefixes,) if isinstance(prefixes, str) else prefixes
    for prefix in prefixes:
        hits = [line for line in old if line.startswith(prefix)]
        if len(hits) != 1:
            return [f"allowlisted line {prefix!r} occurs {len(hits)} times in the base"]
    return base_errors([line for line in old if not line.startswith(prefixes)], path)


# --- both references leave PENDING_ADAPTATION ---

def test_recovery_and_state_schema_are_no_longer_pending_so_the_generic_scans_cover_them():
    assert sorted(rel for rel in FILES if rel in procedure_checks.PENDING_ADAPTATION) == []
    # Subset, not equality: later tasks adapt more run-autopilot references, and each one joins the scanned set.
    assert set(IN_SCOPE) | set(FILES) <= {name for name, _ in skill_files(SKILL)}


# --- D1-D3 prose ---

STEP = ("3. **Budget floor guard:** compute `target_budget = reports.replan_budget(replan_count)` (floor 65000 = 55000 "
        "overhead + 10000 content). If `replan_count > 5` AND the same task keeps aborting, PAUSE.")
GOOD = f"# R\n\n## Work-phase abort: replan procedure\n\n{STEP}\n\n{RESPLIT}\n\n## Other\n\nText.\n"
ROW = (f"# S\n\n## Field Descriptions\n\n| Field | Type | Meaning |\n|---|---|---|\n| `replan_count` | int? | Per-task "
       f"budget is `reports.replan_budget(replan_count)`, floored at 65000. {RESPLIT} |\n")
RECOVERY_ANCHOR, ROW_ANCHOR = SCOPES[RECOVERY], SCOPES[STATE_SCHEMA]
NAME_MISSING = "replan text does not name reports.replan_budget"
NEGATED = "replan text negates reports.replan_budget"
FLOOR_MISSING = "replan text does not state the 65000 floor"
RESPLIT_MISSING = "replan text lacks the re-split sentence"
ALL_MISSING = [NAME_MISSING, FLOOR_MISSING, RESPLIT_MISSING]
OLD_STEP = ("3. **Budget floor guard:** compute `target_budget = max(40000, int(75000 / (2 ** (replan_count - 1))))`. "
            "This halves the per-task budget, floored at 40K (30K overhead + small file + PRD slice).")


def test_replan_prose_scan_needs_replan_budget_the_65000_floor_and_the_resplit_sentence(tmp_path):
    # Fixture test of the scan.
    assert replan_prose_errors(doc(tmp_path, "good", GOOD), RECOVERY_ANCHOR) == []
    assert replan_prose_errors(doc(tmp_path, "row", ROW), ROW_ANCHOR) == []
    assert replan_prose_errors(doc(tmp_path, "near-k", GOOD + "\nCap 140K and 400K.\n"), RECOVERY_ANCHOR) == []
    old = GOOD.replace(STEP, OLD_STEP).replace(f"{RESPLIT}\n\n", "")
    bad = {"old": (old, [f"line {line_no(old, OLD_STEP)}: {label}" for label, _ in BANS] + ALL_MISSING),
           "negated": (GOOD.replace("compute `target_budget = reports", "do not use `reports"),
                       [NEGATED, NAME_MISSING, FLOOR_MISSING]),
           "negated-apart": (GOOD.replace(STEP, f"{STEP} Do not call `reports.replan_budget` twice."), [NEGATED]),
           "obsolete": (GOOD.replace("compute `target_budget =", "the obsolete"),
                        [NEGATED, NAME_MISSING, FLOOR_MISSING]),
           "plural": (GOOD.replace("replan_budget(", "replan_budgets("), [NAME_MISSING]),
           "prefixed": (GOOD.replace("`target_budget = reports", "`target_budget = myreports"), [NAME_MISSING]),
           "wrong-floor": (GOOD.replace("floor 65000", "floor 60000"), [FLOOR_MISSING]),
           "floor-gone": (GOOD.replace("(floor 65000 = 55000 overhead + 10000 content)", "(budget 65000)"),
                          [FLOOR_MISSING]),
           "floor-negated": (GOOD.replace(" (floor 65000 = 55000 overhead + 10000 content).",
                                          ". The floor 65000 no longer applies."), [FLOOR_MISSING]),
           "bytes": (GOOD.replace("45000 bytes", "50000 bytes"), [RESPLIT_MISSING]),
           "only": (GOOD.replace("do not only lower", "do not lower"), [RESPLIT_MISSING]),
           "wrapped": (GOOD.replace("; do not", ";\ndo not"), [RESPLIT_MISSING]),
           "comment": (GOOD.replace(f"{STEP}\n\n{RESPLIT}", f"<!--\n{STEP}\n\n{RESPLIT}\n-->"), ALL_MISSING),
           "other-section": (GOOD.replace("## Other\n\nText.\n", "").replace("## Work-phase", "## Other\n\n## Work"),
                             ALL_MISSING),
           "empty": ("", ALL_MISSING)}
    for name, (text, expected) in bad.items():
        assert replan_prose_errors(doc(tmp_path, name, text), RECOVERY_ANCHOR) == expected, name
    with_30k = GOOD + "\nThe 30K overhead stays.\n"
    assert replan_prose_errors(doc(tmp_path, "30k", with_30k), RECOVERY_ANCHOR) == [
        f"line {line_no(with_30k, 'The 30K overhead stays.')}: 30K overhead"]
    hidden = GOOD + "\n<!-- floored at 40K -->\n"
    assert replan_prose_errors(doc(tmp_path, "hidden", hidden), RECOVERY_ANCHOR) == [
        f"line {line_no(hidden, '<!-- floored at 40K -->')}: 40K floor"]
    assert replan_prose_errors(doc(tmp_path, "row-as-section", ROW), RECOVERY_ANCHOR) == ALL_MISSING
    assert replan_prose_errors(doc(tmp_path, "section-as-row", GOOD), ROW_ANCHOR) == ALL_MISSING
    near_row = ROW.replace("| `replan_count` |", "| `replan_counts` |")
    assert replan_prose_errors(doc(tmp_path, "near-row", near_row), ROW_ANCHOR) == ALL_MISSING


@pytest.mark.parametrize("rel", FILES)
def test_replan_text_uses_replan_budget_with_the_65000_floor_and_the_byte_resplit_rule(rel):
    # Red today: both files state the max(40000 ...) schedule, the 40K floor and the 30K overhead.
    assert replan_prose_errors(SKILLS / rel, SCOPES[rel]) == []


STATES = "replan text states {}".format
HALVES, CAPPED = "replan text halves the budget", "replan text caps the budget with min or max"
DEAD, BUDGET_ONLY_RULE = "re-split sentence sits in dead text", "replan text keeps the budget-only rule"
MIN_STEP = GOOD.replace("`target_budget = reports.replan_budget(replan_count)`",
                        "`target_budget = min(20000, reports.replan_budget(replan_count))`")


def after(extra: str) -> str:
    return GOOD.replace(f"{RESPLIT}\n", f"{RESPLIT}\n{extra}\n")


def test_schedule_scan_rejects_a_contradicting_schedule_a_cap_and_a_dead_resplit_sentence(tmp_path):
    # Fixture test of the scan.
    assert schedule_errors(doc(tmp_path, "good", GOOD), RECOVERY_ANCHOR, set()) == []
    assert schedule_errors(doc(tmp_path, "row", ROW), ROW_ANCHOR, set()) == []
    halving = "Budget halves each replan attempt."
    assert schedule_errors(doc(tmp_path, "base-halving", after(halving)), RECOVERY_ANCHOR, {halving}) == []
    bad = {"schedule": (after("Progression: replan 2 → 32000, replan 4 → 8K tokens (halve on every replan)."),
                        [STATES(8000), STATES(32000), HALVES]),
           "comma": (after("Replan 2 → 32,000 tokens."), [STATES(32000)]),
           "halving": (after(halving), [HALVES]),
           "min": (MIN_STEP, [STATES(20000), CAPPED]),
           "max": (GOOD.replace("`target_budget = reports", "`target_budget = max(reports"), [CAPPED]),
           "superseded": (GOOD.replace(RESPLIT, f"Superseded, not to be followed: {RESPLIT}"), [DEAD]),
           "negated-before": (GOOD.replace(RESPLIT, f"Do not apply this. {RESPLIT}"), [DEAD]),
           "stale-after": (GOOD.replace(RESPLIT, f"{RESPLIT} (historical)"), [DEAD]),
           "only-lower": (after("On overrun, only lower the token budget."), [BUDGET_ONLY_RULE]),
           "never-resplit": (after("Never re-split the task."), [BUDGET_ONLY_RULE]),
           "only-lowers": (after("The replan only lowers the token budget."), [BUDGET_ONLY_RULE])}
    for name, (text, expected) in bad.items():
        assert schedule_errors(doc(tmp_path, name, text), RECOVERY_ANCHOR, set()) == expected, name
    fine = {"negated-number": after("The old 32000 schedule no longer applies."),
            "other-section": GOOD.replace("Text.", "Halve it to 8000 with min(8000, x).")}
    for name, text in fine.items():
        assert schedule_errors(doc(tmp_path, name, text), RECOVERY_ANCHOR, set()) == [], name
    dead_row = ROW.replace("floored at 65000.", "floored at 65000. Historical (do not apply).")
    assert schedule_errors(doc(tmp_path, "dead-row", dead_row), ROW_ANCHOR, set()) == [DEAD]


OLD_LINE = f"{OLD_STEP} If `replan_count > 5` AND the same task keeps aborting, PAUSE."
STEP_PREFIX = REWRITTEN[RECOVERY]


def test_rewrite_scan_keeps_the_base_line_outside_the_schedule_and_the_whole_budget_span(tmp_path):
    # Fixture test of the scan.
    cut = SPLICES[RECOVERY]
    assert rewrite_errors(doc(tmp_path, "good", GOOD), OLD_LINE, STEP_PREFIX, cut) == []
    changed = ["base text outside the schedule changed"]
    bad = {"tail": (GOOD.replace("If `replan_count > 5`", "If `replan_count >= 1`"), changed),
           "head": (GOOD.replace("compute `target_budget", "set `target_budget"), changed),
           "appended": (GOOD.replace("keeps aborting, PAUSE.", "keeps aborting, PAUSE. Never reset."), changed),
           "min": (MIN_STEP, [f"lacks {cut[2]}"]),
           "two": (GOOD + f"\n{STEP}\n", [f"{STEP_PREFIX} occurs 2 times"]),
           "empty": ("", [f"{STEP_PREFIX} occurs 0 times"])}
    for name, (text, expected) in bad.items():
        assert rewrite_errors(doc(tmp_path, name, text), OLD_LINE, STEP_PREFIX, cut) == expected, name


@pytest.mark.parametrize("rel", FILES)
def test_rewritten_replan_line_keeps_its_base_rules_and_states_only_the_replan_budget_schedule(rel, monkeypatch):
    # Red today: the base line holds the max(40000 ...) schedule and halves the budget.
    monkeypatch.setattr(test_procedures_work, "GATED_COMMIT", BASE_COMMIT)
    old = baseline_body(rel).splitlines()
    line = next(text for text in old if text.startswith(REWRITTEN[rel]))
    assert rewrite_errors(SKILLS / rel, line, REWRITTEN[rel], SPLICES[rel]) == []
    # No base line is exempt from the halving ban: the base "Budget halves each replan attempt." directive would
    # halve the budget below the 65000 floor (Pat, task 14), so the rewrite replaces it too.
    assert schedule_errors(SKILLS / rel, SCOPES[rel], set()) == []


# --- D1-D3 behaviour: the stated numbers against reports ---

def test_stated_number_scan_reads_affirmative_floor_and_limit_in_the_replan_scope_only(tmp_path):
    # Fixture test of the scan.
    assert stated(doc(tmp_path, "good", GOOD), RECOVERY_ANCHOR, FLOOR) == {65000}
    assert stated(doc(tmp_path, "good", GOOD), RECOVERY_ANCHOR, LIMIT) == {45000}
    assert stated(doc(tmp_path, "row", ROW), ROW_ANCHOR, FLOOR) == {65000}
    floors = {"seventy": (GOOD.replace("floor 65000", "floored at 70000"), {70000}),
              "suffix": (GOOD.replace("floor 65000", "65000-token floor"), {65000}),
              "two": (GOOD.replace("(floor 65000", "(floor 60000, floor 65000"), {60000, 65000}),
              "old": (GOOD.replace(STEP, OLD_STEP), set()),
              "negated": (GOOD.replace("(floor 65000 =", "(floor 65000 no longer applies,"), set()),
              "comment": (GOOD.replace(STEP, f"<!-- {STEP} -->"), set()),
              "other-section": (GOOD.replace("## Work-phase abort: replan procedure", "## Work-phase abort"), set()),
              "empty": ("", set())}
    for name, (text, expected) in floors.items():
        assert stated(doc(tmp_path, name, text), RECOVERY_ANCHOR, FLOOR) == expected, name
    assert stated(doc(tmp_path, "limit", GOOD.replace("45000 bytes", "50000 bytes")), RECOVERY_ANCHOR, LIMIT) == {50000}
    assert stated(doc(tmp_path, "tokens", GOOD.replace("45000 bytes", "45000 tokens")), RECOVERY_ANCHOR, LIMIT) == set()
    assert stated(doc(tmp_path, "row-anchor", GOOD), ROW_ANCHOR, FLOOR) == set()


@pytest.mark.parametrize("rel", FILES)
def test_stated_floor_is_replan_budget_2_and_leaves_content_room_on_every_replan(rel):
    # Red today: the text states no 65000 floor (floored at 40K, 30K overhead).
    floors = stated(SKILLS / rel, SCOPES[rel], FLOOR)
    assert floors == {reports.replan_budget(2)}
    floor = floors.pop()
    assert floor - reports.ESTIMATOR_OVERHEAD_TOKENS >= reports.MIN_CONTENT_TOKENS
    for count in range(1, 7):
        budget = reports.replan_budget(count)
        assert budget >= floor and budget - reports.ESTIMATOR_OVERHEAD_TOKENS >= reports.MIN_CONTENT_TOKENS, count
    assert [reports.replan_budget(count) for count in range(2, 7)] == [floor] * 5


OVERSIZED = {f"/r/plugins/autopilot/scripts/part_{index}.py": f"# part {index}\n" + "é" * 2500 + "日本" * 1000
             for index in range(6)}
FIXED, CONTEXT = "Implement the task.\n" * 50, "Ü" * 1000


def test_oversized_multibyte_prompt_is_resplit_by_the_stated_byte_limit_not_by_the_token_budget():
    # Red today: recovery.md states no re-split limit. The whole task's payload does not depend on the token budget,
    # so lowering the budget alone would dispatch it over the cap; the stated limit splits it by rendered bytes.
    limits = stated(SKILLS / RECOVERY, SCOPES[RECOVERY], LIMIT)
    assert limits == {reports.PROMPT_PLAN_BYTES}
    limit = limits.pop()
    whole = reports.render_dispatch(FIXED, OVERSIZED, CONTEXT)
    characters = len(whole)  # a character count: under the byte limit, so only a byte measure sees the overrun
    assert characters < limit < reports.PROMPT_CAP_BYTES < reports.rendered_bytes(whole)
    groups = reports.split_by_prompt_bytes(FIXED, OVERSIZED, CONTEXT, limit)
    assert len(groups) >= 2
    assert sorted(path for group in groups for path in group) == sorted(OVERSIZED)
    for group in groups:
        payload = reports.render_dispatch(FIXED, {path: OVERSIZED[path] for path in group}, CONTEXT)
        assert reports.rendered_bytes(payload) <= limit, group


# --- markers: loop section and run everywhere else ---

TABLE = {"## Loop": LOOP_PAIR, "### Slugs": LOOP_PAIR, "## Gate": RUN_PAIR, "### Sub": RUN_PAIR}
MARKED = (f"# T\n\n## Intro\n\n{RUN}\n\nText.\n\n## Loop\n\n{LOOP}\n\nStall.\n\n### Slugs\n\nList.\n\n## Gate\n\n{RUN}\n\n"
          f"Go.\n\n### Sub\n\n{RUN}\n\nMore.\n")
POLICY_RUN = "> Policy reference: `run-autopilot.run` (controller-required); not executable here."


def test_route_table_scan_pins_each_heading_to_its_innermost_marker_and_the_run_requires_form(tmp_path):
    # Fixture test of the scan.
    assert route_table_errors(doc(tmp_path, "good", MARKED), TABLE, "## Loop") == []
    inherit = MARKED.replace(f"### Sub\n\n{RUN}\n\n", "### Sub\n\n")
    assert route_table_errors(doc(tmp_path, "inherit", inherit), TABLE, "## Loop") == []
    form = "marker is not the run-autopilot.run Requires form"
    loop_run = MARKED.replace(LOOP, RUN)
    slugs_loop = MARKED.replace("### Slugs\n\n", f"### Slugs\n\n{LOOP}\n\n")
    policy = MARKED.replace(f"## Gate\n\n{RUN}", f"## Gate\n\n{POLICY_RUN}")
    status = MARKED.replace(f"## Gate\n\n{RUN}", f"## Gate\n\n{STATUS}")
    late = MARKED.replace(f"{LOOP}\n\nStall.", f"Stall.\n\n{LOOP}")
    avail = MARKED.replace(LOOP, LOOP.replace("ovcaq", "controller"))
    bad = {"loop-run": (loop_run, ["## Loop routes to run-autopilot.run (controller-required)",
                                   "## Loop has no own run-autopilot.loop marker",
                                   "### Slugs routes to run-autopilot.run (controller-required)"]),
           "slugs-loop": (slugs_loop, [f"line {slugs_loop.splitlines().index(LOOP, line_no(slugs_loop, LOOP)) + 1}: "
                                       f"{form}"]),
           "policy": (policy, [f"line {line_no(policy, POLICY_RUN)}: {form}"]),
           "status": (status, ["## Gate routes to run-autopilot.status (controller-required)",
                               f"line {line_no(status, STATUS)}: {form}"]),
           "wave": (MARKED.replace(LOOP, WAVE), ["## Loop routes to run-autopilot.wave (ovcaq-required)",
                                                 "## Loop has no own run-autopilot.loop marker",
                                                 "### Slugs routes to run-autopilot.wave (ovcaq-required)",
                                                 f"line {line_no(MARKED, LOOP)}: {form}"]),
           "avail": (avail, ["## Loop routes to run-autopilot.loop (controller-required)",
                             "## Loop has no own run-autopilot.loop marker",
                             "### Slugs routes to run-autopilot.loop (controller-required)",
                             f"line {line_no(MARKED, LOOP)}: {form}"]),
           "late": (late, ["## Loop routes to nothing", "## Loop has no own run-autopilot.loop marker",
                           "### Slugs routes to nothing", f"line {line_no(late, LOOP)}: {form}"]),
           "unmarked": (inherit.replace(f"## Gate\n\n{RUN}\n\n", "## Gate\n\n"),
                        ["## Gate routes to nothing", "### Sub routes to nothing"]),
           "comment": (inherit.replace(f"## Gate\n\n{RUN}", f"## Gate\n\n<!-- {RUN} -->"),
                       ["## Gate routes to nothing", "### Sub routes to nothing"]),
           "near": (MARKED.replace("## Loop\n", "## Loops\n"),
                    ["## Loop occurs 0 times", f"line {line_no(MARKED, LOOP)}: {form}"]),
           "twice": (MARKED + f"\n## Gate\n\n{RUN}\n", ["## Gate occurs 2 times"]),
           "empty": ("", [f"{heading} occurs 0 times" for heading in TABLE])}
    for name, (text, expected) in bad.items():
        assert route_table_errors(doc(tmp_path, name, text), TABLE, "## Loop") == expected, name
    assert route_table_errors(doc(tmp_path, "no-loop", MARKED), TABLE, None) == [
        f"line {line_no(MARKED, LOOP)}: {form}"]


def test_route_table_scan_rejects_a_run_marker_anywhere_inside_the_loop_span(tmp_path):
    # Fixture test of the per-line loop-span check (Devon's loop-run exploit: a run sub-heading in the loop section).
    slugs_run = MARKED.replace("### Slugs\n\n", f"### Slugs\n\n{RUN}\n\n")
    split = MARKED.replace("Stall.\n\n", f"### Steps\n\n{RUN}\n\nStall.\n\n")
    span = "## Loop span routes to run-autopilot.run (controller-required)"
    bad = {"slugs-run": (slugs_run, [f"line {line_no(slugs_run, '### Slugs')}: {span}",
                                     f"line {slugs_run.splitlines().index(RUN, line_no(slugs_run, '### Slugs')) + 1}: "
                                     f"{span}", f"line {line_no(slugs_run, 'List.')}: {span}",
                                     "### Slugs routes to run-autopilot.run (controller-required)"]),
           "split": (split, [f"line {line_no(split, '### Steps')}: {span}",
                             f"line {split.splitlines().index(RUN, line_no(split, '### Steps')) + 1}: {span}",
                             f"line {line_no(split, 'Stall.')}: {span}"])}
    for name, (text, expected) in bad.items():
        assert route_table_errors(doc(tmp_path, name, text), TABLE, "## Loop") == expected, name


@pytest.mark.parametrize("rel", FILES)
def test_loop_stall_section_names_loop_and_every_other_section_routes_to_run(rel):
    # Red today: neither file carries a marker.
    assert route_table_errors(SKILLS / rel, ROUTES[rel], LOOP_HEADINGS[rel]) == []


@pytest.mark.parametrize("rel", FILES)
def test_every_section_and_the_text_under_the_title_is_covered_by_a_marker(rel):
    # Red today: no section is marked, and the text under each H1 sits before the first section.
    assert coverage_errors(SKILLS / rel, set()) == []


# --- preservation (marking and the D1-D3 rewrite are the adaptation) ---

OLD = ["# T", "", "## A"] + [f"line {n} of A." for n in range(1, 11)] + ["", "## B", "line 11 of B."]


def test_allowlisted_base_scan_exempts_only_the_one_named_base_line(tmp_path):
    # Fixture test of the scan.
    text = "\n".join(OLD) + "\n"
    rewritten = text.replace("line 3 of A.", "line 3 of A, rewritten by D1-D3.")
    assert allowlisted_base_errors(OLD, doc(tmp_path, "same", text), "line 3 of") == []
    assert allowlisted_base_errors(OLD, doc(tmp_path, "rewritten", rewritten), "line 3 of") == []
    assert allowlisted_base_errors(OLD, doc(tmp_path, "dropped", text.replace("line 3 of A.\n", "")), "line 3 of") == []
    assert allowlisted_base_errors(OLD, doc(tmp_path, "other", rewritten), "line 4 of") == ["## A: kept 8 of 9 lines"]
    assert allowlisted_base_errors(OLD, doc(tmp_path, "b", text.replace("line 11", "line eleven")), "line 3 of") == [
        "## B: kept 0 of 1 lines"]
    assert allowlisted_base_errors(OLD, doc(tmp_path, "two", text), "line 1") == [
        "allowlisted line 'line 1' occurs 3 times in the base"]
    assert allowlisted_base_errors(OLD, doc(tmp_path, "none", text), "line 30") == [
        "allowlisted line 'line 30' occurs 0 times in the base"]
    assert allowlisted_base_errors([], doc(tmp_path, "empty", ""), "line 3 of") == [
        "allowlisted line 'line 3 of' occurs 0 times in the base"]


@pytest.mark.parametrize("rel", FILES)
def test_adapted_reference_keeps_every_base_heading_and_line_except_the_rewritten_replan_line(rel, monkeypatch):
    # Regression guard (holds today: the files equal the task base); fails when the adaptation drops, rewrites or
    # moves procedure across base sections beyond the one D1-D3 line.
    monkeypatch.setattr(test_procedures_work, "GATED_COMMIT", BASE_COMMIT)
    assert allowlisted_base_errors(baseline_body(rel).splitlines(), SKILLS / rel, ALLOWLISTED[rel]) == []


@pytest.mark.parametrize("rel", FILES)
def test_adapted_reference_keeps_its_replan_stall_writer_and_fable_gate_rules_verbatim(rel):
    # Regression guard (holds today); fails when the adaptation or the D1-D3 rewrite drops the replan_count > 5
    # pause, the loop-mode replan_exhausted stall, statectl as the writer or the human-gated Fable rescue.
    assert kept_errors(SKILLS / rel, KEPT_RULES[rel]) == []
