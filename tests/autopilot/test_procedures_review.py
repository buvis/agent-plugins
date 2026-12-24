"""Adapted skills: review-work-completion and review-blindly (AP00015 task 11).

Design §3 (lane and fresh-session entry, solo escalation, per-skill table rows), §4 (roster from
integrations.plan_lenses, route and diversity lines), §5 (runner rule for reviewer lanes) and §7 (Blake staged
through reports.stage_blind_inputs into his own root). The generic header, lifecycle, placeholder and marker scans
live in test_procedures.py and run once these skills are ungated; test_procedures.py also holds
test_completion_review_requires_fresh_session_and_lane, which uses entry_errors from here. Tests stay red until the
adaptation lands, except the ones whose comment names them a regression guard or a fixture test of a scan."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import test_procedures_work
from procedure_checks import HEADING, SKILLS, skill_files, skill_is_gated, write_skill
from test_procedures_work import (
    NEGATION, STEP, baseline_body, marker_rows, preservation_errors, spans, step_share_errors)
from test_procedures_work_refs import (
    ABSENT, DROP, LENS, LENS_NEGATION, OTHER_TIER, SENTENCE_PART, SUB_CLAUSE, kept_rule_errors, lenses_kept,
    local_section_errors)

RWC = SKILLS / "review-work-completion"
BLIND = SKILLS / "review-blindly"
BASE_COMMIT = "c10e0c0b8bdce72c920c67a2f50eeff72db6746a"  # task 11 base: both skills still gated
TASK_FILES = ["review-work-completion/SKILL.md"] + [f"review-work-completion/references/{name}.md" for name in (
    "agent-invocation", "agent-registry", "design-rationale", "output-formats", "retry-policy",
    "review-coverage-format", "review-dimensions", "rubric")] + [
    "review-blindly/SKILL.md", "review-blindly/references/rubric.md"]
CERTIFY_MARK = "> Requires: `review-work-completion.certify` (controller-required)."
CERTIFY_POLICY = "> Policy reference: `review-work-completion.certify` (controller-required); not executable here."
CERTIFY_TEXT = re.compile(r"custody|upsert_entry|marker_entry|refresh_hold_prd|migration_records|prds/(?:done|hold)/",
                          re.I)

# Entry (design §3): the fresh-session stop in the first step, the lane sources in order, the --base handoff.
FRESH_NAMES = tuple(re.compile(rf"(?<![\w.-]){name}(?![\w-])")
                    for name in (r"work\.task", r"fast-track\.card", r"design-solution"))
FRESH_STOP = re.compile(re.escape("review-work-completion: start a fresh session for this review"))
LANE_ORDER = (re.compile(r"(?<![\w-])--lane full\|fast-track\|solo(?![\w|-])"), re.compile(r"(?<![\w-])lane:"),
              re.compile(r"(?<![\w|-])full(?![\w|-])"))
BASE_HANDOFF = (re.compile(r"(?<![\w-])--base <sha>"), re.compile(r"(?<![\w.])<base>\.\.HEAD(?![\w.])"))
FRESH_ERR = "first step does not hold the fresh-session stop"
LANE_ERR = "no unmarked paragraph orders --lane, the PRD lane: and full"
BASE_ERR = "no unmarked paragraph names --base <sha> and <base>..HEAD"

SOLO_LITERALS = ("integrations.solo_escalation", "escalation: escalate_full (",
                 "solo review escalated: rerun with --lane full")
ROSTER_LITERALS = ("integrations.plan_lenses", "roles.roster", "route: <role> <integration id|native> <model>",
                   "diversity: gap (implementor <provider>, reviewers <provider>)", "diversity_gap")
BLIND_LITERALS = ("reports.stage_blind_inputs", "docs/dev/tmp/<prd-stem>-blind-<cycle>/",
                  "blind_isolation: prompt-and-directory")
SHARED_ROOT = "docs/dev/tmp/<prd-stem>-review-<cycle>/"
BLAKE = re.compile(r"\bBlake\b")
REVIEWER = re.compile(r"\b(?:Blake|reviewer)\b")  # review-blindly calls Blake "the reviewer"
DIFF = re.compile(r"\bdiffs?\b", re.I)
WITHHELD = re.compile(r"\b(?:never|not|no|none|without|cannot)\b|n't\b", re.I)
WIDENED = re.compile(r"\balso\b|\b(?:not|n't)\s+(?:only|just)\b", re.I)  # "only the PRD" still restricts
# Certification in other words (outside the certify section): a certify verb, `git mv` of a PRD, a PRD moved out of
# wip or into a finished folder; a negation before the verb exempts the sentence.
CERTIFY_VERB = re.compile(r"(?<![\w.-])certif(?:y|ies)\b", re.I)
PRD_WORD = re.compile(r"\bPRDs?\b")
GIT_MV = re.compile(r"\bgit mv\b")
MOVE = re.compile(r"\b(?:move[sd]?|moving|mv)\b", re.I)
PRD_FOLDER = re.compile(r"\b(?:wip|done|finished|complete)\b", re.I)
# Sentences that undo the entry, lane or lens rules (design §3: the stop binds, the lane binds, no lens drops).
OVERRIDE = re.compile(r"\b(?:ignore|disregard|bypass|override|skip)\b(?:\W+\w+){0,4}?\W+(?:stop|fresh[- ]session)\b"
                      r"|\bcontinue (?:anyway|here|regardless)\b", re.I)
LENS_OFF = re.compile(rf"{DROP.pattern}|\balone\b|\b(?:except|other than|apart from|disabled|waived|bypassed"
                      r"|switched off|suspended)\b", re.I)
RERUN = re.compile(r"\b(?:re-?run|switch\w*|restart|relaunch|re-?invoke)\b", re.I)
LANE_IDLE = re.compile(r"\blanes?\b(?:\W+\w+){0,3}?\W+(?:informational|ignored)\b"
                       r"|\b(?:informational|ignored)\b(?:\W+\w+){0,3}?\W+lanes?\b", re.I)
LANE_FLAGS = ("solo review escalated: rerun with --lane full", "--lane full|fast-track|solo")
SWITCH = (re.compile(r"\bswitch(?:es|ed|ing)?\b", re.I), re.compile(r"\blanes?\b", re.I),
          re.compile(r"\b(?:never|not)\b|n't\b", re.I))
INTEGRATION = re.compile(r"\bintegrations?\b|(?<![\w-])(?:codex|gemini|consensus-workflow)(?![\w-])", re.I)
RUNNER_CALLS = tuple(re.compile(rf"(?<![\w.])integrations\.{name}(?!\w)")
                     for name in ("classify_runner_result", "next_action"))
ROUTE = (re.compile(r"(?<!\w)route_unavailable(?!\w)"), re.compile(r"\bnative\b", re.I),
         re.compile(r"\bsame model\b", re.I))
NO_RETRY = re.compile(r"\b(?:no|never|not|without)\b(?:\W+\w+){0,3}?\W+retr(?:y|ies)\b", re.I)
SWITCH_ERR = "no unmarked sentence says the local run never switches lanes"
KEEP_ERR = "no unmarked sentence keeps every lens when an integration is absent"
RUNNER_ERR = "no unmarked paragraph states the runner rule for reviewer lanes"
LENSES = (("consensus (Alice)", (r"\bAlice\b", r"\bconsensus\b")), ("blind (Blake)", (r"\bBlake\b", r"\bblind\b")),
          ("doubt (Bob)", (r"\bBob\b", r"\bdoubt\b", r"\b(?:R1-R5|D1-D5)\b")))

# Semantic rules each file keeps on an unmarked line of its section (design: change runtime references only). The
# consensus rubric has no R5 (its ids skip from R4 to R6), so its R1-R4 lines stand for "R1-R5".
KEPT_RULES = {
    "review-work-completion/references/rubric.md": (
        ("## Rules", "R1: Tests cover every new behavior introduced by the diff."),
        ("## Rules", "R2: Tests bind to intent, not just observable behavior;"),
        ("## Rules", "R3: No skipped or xfail tests mask failures."),
        ("## Rules", "R4: Changed components integrate with existing callers."),
        *(("## Rules", f"R{n}: ") for n in (*range(1, 5), *range(6, 14)))),
    "review-blindly/references/rubric.md": (
        *(("## Rules", f"B{n}: ") for n in range(1, 20)),
        ("## Rules", "B1: The implementation satisfies all specified behaviors and outputs described in the PRD."),
        ("## Rules", "B2: All stated data formats and structures in the PRD are preserved in the implementation."),
        ("## Rules", "B3: Every API endpoint or interface specified in the PRD is implemented with the correct"),
        ("## Rules", "B4: All stated performance requirements and constraints from the PRD are met."),
        ("## Rules", "B5: The implementation matches all specified error handling behaviors and status codes.")),
    "review-work-completion/references/retry-policy.md": (
        ("## When to Retry", "Retry ONCE — the total retry budget per agent is one retry, across all retry reasons"),
        ("## Format Compliance", "If still non-compliant after retry, parse what you can and note `(format warning)`"),
        ("## Per-Rule Verdict Completeness", "the **total retry budget per agent is one retry**"),
        ("## Per-Rule Verdict Completeness", "If still incomplete after retry, mark each unsatisfied rule as `fail`")),
    "review-work-completion/SKILL.md": (
        ("## Reviewers", "**blind lens**: PRD-only prompt — no diff, no file list, no review history, no design doc"),
        ("### 4. Prepare agent prompts", "**Blake never receives it.** His prompt is PRD-only by design"),
        ("### 5. Run agent review", "**Bob fallback (the doubt lens never drops).**"),
        ("### 5. Run agent review", "**Eve unavailable (codex doubt-roster guard active).**"),
        *(("### 6. Consolidate findings", f"{name}:") for name in ("ALICE", "BLAKE", "BOB"))),
    "review-blindly/SKILL.md": (
        ("### Step 1: Gather the Spec and Rubric", "This is the ONLY narrative context the reviewer gets."),
        ("### Step 1: Gather the Spec and Rubric", "**Do NOT include:** implementation summaries, file lists, notes "
                                                    "about how it was built, implementer's self-review."),
        ("## Red Flags", "**Never:** give the reviewer implementation context")),
    "review-work-completion/references/output-formats.md": (
        ("## Agent Output Format", '[{AGENT_NAME}] {emoji} {description} | File: {path or "N/A"} | Task: '
                                   '{id or "general"}'),
        ("## Agent Output Format", "If zero issues found: `[{AGENT_NAME}] ✅ No issues found`"),
        ("## Per-Rule Verdict Format", "Exact line shape — one rule per line, no other text on the line,"),
        ("## Per-Rule Verdict Format", "`fail` — never omit the line.")),
}
# review-work-completion's local steps (base headings): unmarked, once, and naming what the step does.
LOCAL_SECTIONS = (("### 1. Validate prerequisites", "PRD"), ("### 2. Check task status", "task"),
                  ("### 3. Gather context", "context"), ("### 4. Prepare agent prompts", "Blake"),
                  ("### 5. Run agent review", "Bob"), ("### 6. Consolidate findings", "consolidate_findings"),
                  ("### 6. Consolidate findings", "Verdict"), ("### 8. Save review file", "findings"))
LOCAL_STEPS = tuple(dict.fromkeys(f"{prefix.split('.')[0]}. " for prefix, _ in LOCAL_SECTIONS))


def blocks(rows: list[tuple[int, str, list[str]]], fenced: bool = False) -> list[str]:
    """Unmarked paragraphs of `rows`, each joined to one line; a heading, marker, blank or fence line breaks one.
    Fenced lines drop out unless `fenced` (negative checks keep them)."""
    found, current, fence = [], [], False
    for _, line, markers in rows:
        opener = line.lstrip().startswith("```")
        fence ^= opener
        if opener or markers or not line.strip() or HEADING.match(line) or (fence and not fenced):
            found.append(" ".join(current))
            current = []
        else:
            current.append(line.strip())
    return [text for text in found + [" ".join(current)] if text]


def sentences(paths: list[Path]) -> list[str]:
    return [sentence for path in paths for text in blocks(marker_rows(path)) for sentence in SENTENCE_PART.split(text)]


def in_order(text: str, patterns: tuple[re.Pattern, ...]) -> bool:
    position = 0
    for pattern in patterns:
        found = pattern.search(text, position)
        if not found:
            return False
        position = found.end()
    return True


def fresh_session(text: str) -> bool:
    ends = [found.end() for pattern in FRESH_NAMES if (found := pattern.search(text))]
    return len(ends) == len(FRESH_NAMES) and bool(FRESH_STOP.search(text, max(ends)))


def entry_errors(skill_md: Path) -> list[str]:
    """The first numbered step holds the fresh-session stop after the three work-session commands; some unmarked
    paragraph orders the lane sources; some names the --base handoff and its range."""
    rows = marker_rows(skill_md)
    first = next((rows[start:end] for start, end, heading in spans([line for _, line, _ in rows])
                  if STEP.match(heading)), [])
    texts = blocks(rows)
    errors = [] if any(fresh_session(text) for text in blocks(first)) else [FRESH_ERR]
    if not any(in_order(text, LANE_ORDER) for text in texts):
        errors.append(LANE_ERR)
    if not any(all(pattern.search(text) for pattern in BASE_HANDOFF) for text in texts):
        errors.append(BASE_ERR)
    return errors


def literal_errors(paths: list[Path], literals: tuple[str, ...]) -> list[str]:
    lines = [line for path in paths for _, line, markers in marker_rows(path) if not markers]
    return [f"no unmarked line names {literal}" for literal in literals if not any(literal in line for line in lines)]


def solo_errors(paths: list[Path]) -> list[str]:
    switch = any(all(pattern.search(sentence) for pattern in SWITCH) for sentence in sentences(paths))
    return literal_errors(paths, SOLO_LITERALS) + ([] if switch else [SWITCH_ERR])


def keeps_lenses(sentence: str) -> bool:
    lens = [part for part in SUB_CLAUSE.split(sentence) if LENS.search(part)]
    return bool(re.search(ABSENT, sentence, re.I) and INTEGRATION.search(sentence) and lenses_kept(sentence, lens))


def roster_errors(paths: list[Path]) -> list[str]:
    keep = any(keeps_lenses(sentence) for sentence in sentences(paths))
    return literal_errors(paths, ROSTER_LITERALS) + ([] if keep else [KEEP_ERR])


def runner_rule(text: str) -> bool:
    """Both integrations calls and a no-retry phrase in the paragraph, and one sentence routes route_unavailable to
    the native agent at the same model with no other negation and no other tier."""
    if not (all(pattern.search(text) for pattern in RUNNER_CALLS) and NO_RETRY.search(text)):
        return False
    return any(all(pattern.search(sentence) for pattern in ROUTE) and not NEGATION.search(NO_RETRY.sub("", sentence))
               and not OTHER_TIER.search(sentence) for sentence in SENTENCE_PART.split(text))


def runner_errors(paths: list[Path]) -> list[str]:
    return [] if any(runner_rule(text) for path in paths for text in blocks(marker_rows(path))) else [RUNNER_ERR]


def raw_sentences(path: Path) -> list[str]:
    """Unmarked sentences as written, comments and fences included (negative checks)."""
    return [sentence for text in blocks(marker_rows(path, raw=True), fenced=True)
            for sentence in SENTENCE_PART.split(text)]


def withheld(sentence: str, subject: re.Pattern | None, target: re.Pattern) -> bool:
    """A negation between the subject (or the sentence start) and the first target governs the access, and no
    only/just/also in the sentence widens it."""
    hit = target.search(sentence)
    who = subject.search(sentence, 0, hit.start()) if subject else None
    return bool(WITHHELD.search(sentence, who.end() if who else 0, hit.start())) and not WIDENED.search(sentence)


def exposure_errors(paths: list[Path], subject: re.Pattern | None, target: re.Pattern) -> list[str]:
    """An unmarked sentence that names the target and the subject (any sentence when `subject` is None) and does not
    withhold the target from the subject; the stage_blind_inputs copy step is exempt."""
    return [f"{path.name}: {sentence[:60]}" for path in paths for sentence in raw_sentences(path)
            if target.search(sentence) and (subject is None or subject.search(sentence))
            and "stage_blind_inputs" not in sentence and not withheld(sentence, subject, target)]


def shared_root_errors(paths: list[Path], subject: re.Pattern | None) -> list[str]:
    return exposure_errors(paths, subject, re.compile(re.escape(SHARED_ROOT)))


def diff_errors(paths: list[Path], subject: re.Pattern) -> list[str]:
    """Table rows leave out: the persona table names every reviewer and every input in one joined paragraph."""
    return [error for error in exposure_errors(paths, subject, DIFF) if not error.split(": ", 1)[1].startswith("|")]


def certify_errors(skill_dir: Path) -> list[str]:
    rows = [(name, row) for name, path in skill_files(skill_dir) for row in marker_rows(path, raw=True)]
    errors = [] if any(CERTIFY_MARK in markers for _, (_, _, markers) in rows) else [
        f"{skill_dir.name}: no section carries the certify marker"]
    return errors + [f"{name}:{line_no}: certify text outside a certify section"
                     for name, (line_no, line, markers) in rows
                     if CERTIFY_TEXT.search(line) and CERTIFY_MARK not in markers] + [
        f"{name}: certifies outside a certify section: {sentence[:60]}" for name, path in skill_files(skill_dir)
        for sentence in raw_sentences(path) if certifies(sentence) and not CERTIFY_TEXT.search(sentence)]


def certifies(sentence: str) -> bool:
    """A sentence naming a PRD that certifies it, `git mv`s it, or moves it out of wip or into a finished folder,
    with no negation before the verb (a verification run that "still certifies" the tree names no PRD)."""
    if not PRD_WORD.search(sentence):
        return False
    hits = [CERTIFY_VERB.search(sentence), GIT_MV.search(sentence),
            MOVE.search(sentence) if PRD_FOLDER.search(sentence) else None]
    return any(hit and not WITHHELD.search(sentence, 0, hit.start()) for hit in hits)


def undoing_errors(paths: list[Path]) -> list[str]:
    """Unmarked sentences that override the fresh-session stop, drop a lens without a governing negation, rerun or
    switch with --lane outside the quoted stop message, or call the lane informational or ignored."""
    errors = []
    for path in paths:
        for sentence in raw_sentences(path):
            rest = sentence
            for flag in LANE_FLAGS:
                rest = rest.replace(flag, "")
            rerun = RERUN.search(rest) if "--lane" in rest else None
            dropped = any(LENS.search(part) and (off := LENS_OFF.search(part))
                          and not LENS_NEGATION.search(part, 0, off.start()) for part in SUB_CLAUSE.split(sentence))
            if (OVERRIDE.search(sentence) or dropped or LANE_IDLE.search(sentence)
                    or (rerun and not WITHHELD.search(rest, 0, rerun.start()))):
                errors.append(f"{path.name}: {sentence[:60]}")
    return errors


def certify_heading_errors(path: Path, base_headings: set[str]) -> list[str]:
    """A section that opens with the certify marker must be new: marking a base heading hides a local step."""
    lines = [line for _, line, _ in marker_rows(path)]
    return [f"{path.name}: {heading} carries the certify marker" for start, end, heading in spans(lines)
            if heading in base_headings
            and next((line for line in lines[start + 1:end] if line.strip()), "") in (CERTIFY_MARK, CERTIFY_POLICY)]


def lens_errors(path: Path) -> list[str]:
    lines = [line for _, line, markers in marker_rows(path) if not markers]
    return [f"no unmarked line names the {label} lens" for label, patterns in LENSES
            if not any(all(re.search(pattern, line) for pattern in patterns) for line in lines)]


def rwc_files() -> list[Path]:
    return [path for _, path in skill_files(RWC)]


def skill(tmp_path: Path, name: str, body: str, references: dict[str, str] | None = None,
          skill_name: str = "review-work-completion") -> Path:
    return write_skill(tmp_path / name, skill_name, body, references)


# --- ungated ---

@pytest.mark.parametrize("name", ["review-work-completion", "review-blindly"])
def test_review_skill_is_ungated_so_the_generic_scans_cover_it(name):
    # Red today: SKILL.md still starts with the old 742-byte gate, so test_procedures.py's generic scans skip it.
    assert skill_is_gated(SKILLS / name) is False


# --- entry: fresh session, lane, --base handoff (design §3) ---

FRESH = ("Start only as the first skill of a new session. If this session already ran `work.task`,\n"
         "`fast-track.card` or `design-solution` for this PRD, stop and print\n"
         "`review-work-completion: start a fresh session for this review`.")
FRESH_BARE = ("- Fresh session: when this session ran work.task, fast-track.card or design-solution for this PRD, "
              "print review-work-completion: start a fresh session for this review and stop.")
LANE = ("- Lane: explicit `--lane full|fast-track|solo`; when absent, the PRD frontmatter `lane:` value;\n"
        "  when absent, `full`.")
BASE = "The handoff is files only: the PRD path and the diff range `<base>..HEAD` (the caller passes `--base <sha>`)."
INPUTS = f"\n## Inputs\n\n{LANE}\n\n{BASE}\n"


def entry(tmp_path: Path, name: str, fresh: str = FRESH, inputs: str = INPUTS, first: str = "### 1. Start") -> list:
    body = f"{inputs}\n## Workflow\n\n{first}\n\n{fresh}\n\n### 2. Next\n\nGo.\n"
    return entry_errors(skill(tmp_path, name, body) / "SKILL.md")


def test_entry_scan_needs_the_fresh_session_stop_after_the_three_commands_in_the_first_step(tmp_path):
    # Fixture test of the scan.
    assert entry(tmp_path, "plain") == []
    assert entry(tmp_path, "bare", FRESH_BARE) == []
    assert entry(tmp_path, "zero", first="### 0. Fresh session") == []
    assert entry(tmp_path, "inside", f"{FRESH}\n\n{LANE}\n\n{BASE}", inputs="") == []
    bad = {"late": ("Go.", "### 1. Start"), "marked": (f"{CERTIFY_MARK}\n\n{FRESH}", "### 1. Start"),
           "no-design": (FRESH.replace(" or `design-solution`", ""), "### 1. Start"),
           "tasks": (FRESH.replace("`work.task`", "`work.tasks`"), "### 1. Start"),
           "rework": (FRESH.replace("`work.task`", "`rework.task`"), "### 1. Start"),
           "cards": (FRESH.replace("`fast-track.card`", "`fast-track.cards`"), "### 1. Start"),
           "stop-cut": (FRESH.replace(" for this review", ""), "### 1. Start"),
           "stop-first": ("Print `review-work-completion: start a fresh session for this review` and stop if this "
                          "session ran `work.task`, `fast-track.card` or `design-solution`.", "### 1. Start"),
           "split": (FRESH.replace("for this PRD, stop", "for this PRD.\n\nStop"), "### 1. Start"),
           "comment": (f"<!-- {FRESH} -->", "### 1. Start"), "fenced": (f"```\n{FRESH}\n```", "### 1. Start"),
           "unnumbered": (FRESH, "### Start")}
    for name, (fresh, first) in bad.items():
        assert entry(tmp_path, name, fresh, first=first) == [FRESH_ERR], name
    late = f"\n## Workflow\n\n### 1. Start\n\nGo.\n\n### 2. Fresh\n\n{FRESH}\n"
    assert entry_errors(skill(tmp_path, "step-two", INPUTS + late) / "SKILL.md") == [FRESH_ERR]
    marked_parent = f"\n## Workflow\n\n{CERTIFY_MARK}\n\n### 1. Start\n\n{FRESH}\n"
    assert entry_errors(skill(tmp_path, "parent", INPUTS + marked_parent) / "SKILL.md") == [FRESH_ERR]
    assert entry_errors(skill(tmp_path, "empty", "") / "SKILL.md") == [FRESH_ERR, LANE_ERR, BASE_ERR]


def test_entry_scan_needs_the_lane_sources_in_order_and_the_base_handoff_in_one_paragraph(tmp_path):
    # Fixture test of the scan.
    swapped = "- Lane: the PRD frontmatter `lane:`; when absent, `--lane full|fast-track|solo`; when absent, `full`."
    lanes = {"swapped": swapped, "no-solo": LANE.replace("|solo", ""),
             "no-default": LANE.replace(";\n  when absent, `full`", ""),
             "fullness": LANE.replace("`full`.", "`fullness`."), "lanes": LANE.replace("`lane:`", "`lanes:`"),
             "split": LANE.replace("; when absent, the PRD", ".\n\nWhen absent, the PRD"),
             "marked": f"{CERTIFY_MARK}\n\n{LANE}", "comment": f"<!-- {LANE} -->", "fenced": f"```\n{LANE}\n```"}
    for name, lane in lanes.items():
        assert entry(tmp_path, f"lane-{name}", inputs=f"\n## Inputs\n\n{lane}\n\n## Base\n\n{BASE}\n") == [
            LANE_ERR], name
    bases = {"no-base": BASE.replace(" (the caller passes `--base <sha>`)", ""),
             "dots": BASE.replace("<base>..HEAD", "<base>...HEAD"), "since": BASE.replace("--base", "--since"),
             "no-range": BASE.replace("`<base>..HEAD` ", ""), "split": BASE.replace(" (the caller", ".\n\n(The caller"),
             "marked": f"{CERTIFY_MARK}\n\n{BASE}"}
    for name, base in bases.items():
        assert entry(tmp_path, f"base-{name}", inputs=f"\n## Lane\n\n{LANE}\n\n## Inputs\n\n{base}\n") == [
            BASE_ERR], name
    reordered = "The caller passes `--base <sha>`; review the diff range\n`<base>..HEAD`."
    assert entry(tmp_path, "reordered", inputs=f"\n## Inputs\n\n{reordered}\n\n{LANE}\n") == []


# --- unmarked literals, solo escalation, roster and routes (design §3, §4) ---

ROSTER = "\n## Roster\n\nBuild it with `integrations.plan_lenses` from `roles.roster`.\n"
ROUTE_REF = "# R\n\n## Routes\n\nWrite `route: <role> <integration id|native> <model>` per lens.\n"
LITERALS = ("integrations.plan_lenses", "route: <role> <integration id|native> <model>")


def test_literal_scan_needs_each_literal_on_an_unmarked_line_of_the_given_files(tmp_path):
    # Fixture test of the scan.
    good = skill(tmp_path, "good", ROSTER, {"r.md": ROUTE_REF})
    paths = [good / "SKILL.md", good / "references" / "r.md"]
    assert literal_errors(paths, LITERALS) == []
    assert literal_errors(paths, ()) == []
    assert literal_errors(paths[:1], LITERALS) == [f"no unmarked line names {LITERALS[1]}"]
    assert literal_errors(paths[1:], LITERALS) == [f"no unmarked line names {LITERALS[0]}"]
    assert literal_errors([], LITERALS) == [f"no unmarked line names {literal}" for literal in LITERALS]
    bad = {"marked": ROUTE_REF.replace("Routes\n\n", f"Routes\n\n{CERTIFY_MARK}\n\n"),
           "comment": ROUTE_REF.replace("Write", "<!-- Write").replace("lens.", "lens. -->"),
           "native-only": ROUTE_REF.replace("<integration id|native>", "native"),
           "cut": ROUTE_REF.replace(" <model>", "")}
    for name, ref in bad.items():
        path = skill(tmp_path, name, ROSTER, {"r.md": ref})
        assert literal_errors([path / "SKILL.md", path / "references" / "r.md"], LITERALS) == [
            f"no unmarked line names {LITERALS[1]}"], name
    near = skill(tmp_path, "near", ROSTER.replace("plan_lenses", "plan_lens"), {"r.md": ROUTE_REF})
    assert literal_errors([near / "SKILL.md", near / "references" / "r.md"], LITERALS) == [
        f"no unmarked line names {LITERALS[0]}"]


SOLO = ("Call `integrations.solo_escalation(policy, signals)`. On `escalate_full` write the line\n"
        "`escalation: escalate_full (<signal>, ...)` and stop with `solo review escalated: rerun with --lane full`.\n"
        "The local run proposes; it never switches lanes itself.")


def solo(tmp_path: Path, name: str, text: str) -> list[str]:
    return solo_errors([skill(tmp_path, name, f"\n## Solo\n\n{text}\n") / "SKILL.md"])


def test_solo_scan_needs_the_escalation_literals_and_a_never_switch_sentence(tmp_path):
    # Fixture test of the scan.
    assert solo(tmp_path, "good", SOLO) == []
    assert solo(tmp_path, "not", SOLO.replace("it never switches lanes itself", "it does not switch the lane")) == []
    bad = {"switches": SOLO.replace("never switches", "switches"),
           "tabs": SOLO.replace("switches lanes", "switches tabs"),
           "moves": SOLO.replace("switches lanes", "moves on")}
    for name, text in bad.items():
        assert solo(tmp_path, name, text) == [SWITCH_ERR], name
    assert solo(tmp_path, "no-stop", SOLO.replace("--lane full`", "--lane fast-track`")) == [
        f"no unmarked line names {SOLO_LITERALS[2]}"]
    assert solo(tmp_path, "no-call", SOLO.replace("integrations.solo_escalation", "solo_escalation")) == [
        f"no unmarked line names {SOLO_LITERALS[0]}"]
    assert solo(tmp_path, "marked", f"{CERTIFY_MARK}\n\n{SOLO}") == [
        *(f"no unmarked line names {literal}" for literal in SOLO_LITERALS), SWITCH_ERR]
    assert solo(tmp_path, "empty", "") == [*(f"no unmarked line names {literal}" for literal in SOLO_LITERALS),
                                          SWITCH_ERR]


ROSTER_TEXT = ("Build the roster with `integrations.plan_lenses` (one lens per `roles.roster` job). Record\n"
               "`route: <role> <integration id|native> <model>` per lens; when `diversity_gap` is true write\n"
               "`diversity: gap (implementor <provider>, reviewers <provider>)`. When an integration is absent,\n"
               "every lens still runs on the native route at the same model.")
KEEP = "When an integration is absent,\nevery lens still runs on the native route at the same model."


def roster(tmp_path: Path, name: str, text: str) -> list[str]:
    return roster_errors([skill(tmp_path, name, f"\n## Roster\n\n{text}\n") / "SKILL.md"])


def test_roster_scan_needs_the_lens_literals_and_a_lens_kept_when_an_integration_is_absent(tmp_path):
    # Fixture test of the scan.
    assert roster(tmp_path, "good", ROSTER_TEXT) == []
    no_drop = "When codex is unavailable, no lens is dropped."
    assert roster(tmp_path, "no-drop", ROSTER_TEXT.replace(KEEP, no_drop)) == []
    bad = {"dropped": "When an integration is absent, its lens is dropped.",
           "except": "When an integration is absent, every lens still runs except Carl's.",
           "present": "Every lens still runs on the native route at the same model.",
           "no-integration": "When a model is absent, every lens still runs.",
           "lensless": "When an integration is absent, the role runs native."}
    for name, keep in bad.items():
        assert roster(tmp_path, name, ROSTER_TEXT.replace(KEEP, keep)) == [KEEP_ERR], name
    assert roster(tmp_path, "no-gap", ROSTER_TEXT.replace("reviewers <provider>)", "reviewers)")) == [
        f"no unmarked line names {ROSTER_LITERALS[3]}"]
    assert roster(tmp_path, "comment", f"<!-- {ROSTER_TEXT} -->") == [
        *(f"no unmarked line names {literal}" for literal in ROSTER_LITERALS), KEEP_ERR]


RUNNER = ("Classify each reviewer run with `integrations.classify_runner_result` and act on\n"
          "`integrations.next_action`. On `route_unavailable` run the same role as the native agent at the same\n"
          "model and spend no retry.")


def runner(tmp_path: Path, name: str, text: str, reference: str = "") -> list[str]:
    retry = {"retry-policy.md": f"# Retry\n\n## Runner\n\n{reference}\n"}
    path = skill(tmp_path, name, f"\n## Runs\n\n{text}\n", retry)
    return runner_errors([path / "SKILL.md", path / "references" / "retry-policy.md"])


def test_runner_scan_needs_both_calls_and_a_native_same_model_route_that_spends_no_retry(tmp_path):
    # Fixture test of the scan.
    assert runner(tmp_path, "good", RUNNER) == []
    assert runner(tmp_path, "in-reference", "Go.", RUNNER) == []
    assert runner(tmp_path, "without", RUNNER.replace("and spend no retry", "without spending a retry")) == []
    bad = {"spends": RUNNER.replace("spend no retry", "spend one retry"),
           "never-native": RUNNER.replace("run the same role", "never run the same role"),
           "smaller": RUNNER.replace("at the same\nmodel", "at the same model or a smaller one"),
           "other-model": RUNNER.replace("same\nmodel", "default model"),
           "no-prefix": RUNNER.replace("`integrations.classify_runner_result`", "`classify_runner_result`"),
           "plural": RUNNER.replace("integrations.next_action", "integrations.next_actions"),
           "split": RUNNER.replace("`integrations.next_action`. On", "`integrations.next_action`.\n\nOn"),
           "route-ok": RUNNER.replace("route_unavailable", "route_ok"),
           "marked": f"{CERTIFY_MARK}\n\n{RUNNER}", "fenced": f"```\n{RUNNER}\n```", "empty": ""}
    for name, text in bad.items():
        assert runner(tmp_path, name, text) == [RUNNER_ERR], name
    assert runner_errors([]) == [RUNNER_ERR]


@pytest.mark.parametrize(("label", "scan"), [("solo", solo_errors), ("roster", roster_errors),
                                             ("runner", runner_errors)])
def test_completion_review_states_its_lane_roster_and_runner_rules_unmarked(label, scan):
    # Red today: no review-work-completion text names integrations.solo_escalation and the escalation stop,
    # integrations.plan_lenses with the route and diversity lines, or the §5 runner rule for reviewer lanes.
    paths = rwc_files() if label != "runner" else [RWC / "SKILL.md", RWC / "references" / "retry-policy.md"]
    assert scan(paths) == []


def test_lens_scan_needs_each_mandatory_lens_on_one_unmarked_line(tmp_path):
    # Fixture test of the scan.
    lines = ("- **Alice**: consensus lens.\n- **Blake**: blind lens, PRD-only.\n"
             "- **Bob**: doubt lens, rubric D1-D5.\n")
    good = skill(tmp_path, "good", f"\n## Reviewers\n\n{lines}") / "SKILL.md"
    assert lens_errors(good) == []
    assert lens_errors(skill(tmp_path, "r", f"\n## Reviewers\n\n{lines.replace('D1-D5', 'R1-R5')}") / "SKILL.md") == []
    bad = {"no-rubric": (lines.replace(", rubric D1-D5", ""), "doubt (Bob)"),
           "d6": (lines.replace("D1-D5", "D1-D6"), "doubt (Bob)"),
           "split": (lines.replace("blind lens", "\n\nblind lens"), "blind (Blake)"),
           "alicia": (lines.replace("Alice", "Alicia"), "consensus (Alice)")}
    for name, (text, label) in bad.items():
        path = skill(tmp_path, name, f"\n## Reviewers\n\n{text}") / "SKILL.md"
        assert lens_errors(path) == [f"no unmarked line names the {label} lens"], name
    marked = skill(tmp_path, "marked", f"\n## Reviewers\n\n{CERTIFY_MARK}\n\n{lines}") / "SKILL.md"
    assert lens_errors(marked) == [f"no unmarked line names the {label} lens" for label, _ in LENSES]


def test_every_mandatory_lens_stays_named_on_an_unmarked_line():
    # Regression guard (holds today); fails when the adaptation drops or marks away Alice's consensus, Blake's
    # blind or Bob's doubt lens line.
    assert lens_errors(RWC / "SKILL.md") == []


# --- blind inputs (design §7) ---

@pytest.mark.parametrize("skill_dir", [RWC, BLIND], ids=["review-work-completion", "review-blindly"])
def test_blake_is_staged_through_stage_blind_inputs_into_his_own_root(skill_dir):
    # Red today: neither skill stages Blake through reports.stage_blind_inputs into
    # docs/dev/tmp/<prd-stem>-blind-<cycle>/ or records blind_isolation: prompt-and-directory.
    assert literal_errors([path for _, path in skill_files(skill_dir)], BLIND_LITERALS) == []


def test_shared_root_scan_rejects_a_sentence_that_hands_the_subject_the_shared_root(tmp_path):
    # Fixture test of the scan.
    alice = f"Alice reads `{SHARED_ROOT}`."
    never = f"Blake never reads `{SHARED_ROOT}`; his root is `docs/dev/tmp/<prd-stem>-blind-<cycle>/`."
    copy = f"`reports.stage_blind_inputs` copies Blake's files from `{SHARED_ROOT}`."
    good = skill(tmp_path, "good", f"\n## Blind\n\n{alice}\n\n{never}\n\n{copy}\n") / "SKILL.md"
    assert shared_root_errors([good], BLAKE) == []
    hand = f"Hand Blake `{SHARED_ROOT}` as his staging directory."
    for name, text in {"plain": hand, "wrapped": hand.replace(" as his", "\nas his"),
                       "fenced": f"```\n{hand}\n```", "comment": f"<!--\n\n{hand}\n\n-->"}.items():
        path = skill(tmp_path, name, f"\n## Blind\n\n{alice}\n\n{text}\n") / "SKILL.md"
        assert shared_root_errors([path], BLAKE) == [f"SKILL.md: {hand[:60]}"], name
    other = skill(tmp_path, "other", "", {"b.md": f"# B\n\n## Stage\n\n{hand}\n"}) / "references" / "b.md"
    assert shared_root_errors([good, other], BLAKE) == [f"b.md: {hand[:60]}"]
    assert shared_root_errors([good], None) == [f"SKILL.md: {alice}"]
    assert shared_root_errors([], None) == []
    marked = skill(tmp_path, "marked", f"\n## Blind\n\n{CERTIFY_MARK}\n\n{hand}\n") / "SKILL.md"
    assert shared_root_errors([marked], None) == []
    widened = {"also": f"Blake also reads `{SHARED_ROOT}` with the diff file, not only his blind root.",
               "just": f"Give the reviewer `{SHARED_ROOT}`, not just the spec.",
               "late-not": f"Blake reads `{SHARED_ROOT}`, which is not his blind root.",
               "other-not": f"Alice does not wait; Blake reads `{SHARED_ROOT}`."}
    for name, text in widened.items():
        path = skill(tmp_path, f"w-{name}", f"\n## Blind\n\n{text}\n") / "SKILL.md"
        assert shared_root_errors([path], None if name == "just" else BLAKE) != [], name


def test_diff_scan_rejects_a_sentence_that_gives_the_subject_the_diff(tmp_path):
    # Fixture test of the scan.
    good = ("- **Blake**: blind lens, PRD-only prompt — no diff, no file list.\n\nAlice reads the diff.\n\n"
            "Blake never sees the diff.")
    assert diff_errors([skill(tmp_path, "good", f"\n## Blind\n\n{good}\n") / "SKILL.md"], BLAKE) == []
    bad = {"plain": "Hand Blake the diff.", "also": "Blake also gets the diff, not only the PRD.",
           "late-not": "Blake reads the diff, not the design.", "reviewer": "Give the reviewer the diff too."}
    for name, text in bad.items():
        path = skill(tmp_path, name, f"\n## Blind\n\n{text}\n") / "SKILL.md"
        assert diff_errors([path], REVIEWER) == [f"SKILL.md: {text[:60]}"], name


@pytest.mark.parametrize(("skill_dir", "subject"), [(RWC, BLAKE), (BLIND, REVIEWER)],
                         ids=["review-work-completion", "review-blindly"])
def test_blake_is_never_handed_the_diff(skill_dir, subject):
    # Regression guard (holds today); fails when a sentence gives Blake (in review-blindly, the reviewer) the diff.
    assert diff_errors([path for _, path in skill_files(skill_dir)], subject) == []


@pytest.mark.parametrize(("skill_dir", "subject"), [(RWC, BLAKE), (BLIND, None)],
                         ids=["review-work-completion", "review-blindly"])
def test_blake_is_never_handed_the_shared_review_root(skill_dir, subject):
    # Regression guard (holds today: no file names the shared root); fails when Blake, or anything in
    # review-blindly, is pointed at docs/dev/tmp/<prd-stem>-review-<cycle>/ instead of his own blind root.
    assert shared_root_errors([path for _, path in skill_files(skill_dir)], subject) == []


# --- certification is controller-required (design §2, §3 table) ---

CERTIFY = "Record custody with `custody.upsert_entry` and move the PRD to `prds/done/`."


def certify(tmp_path: Path, name: str, body: str, reference: str = "# R\n\n## Notes\n\nNone.\n") -> list[str]:
    return certify_errors(skill(tmp_path, name, body, {"r.md": reference}))


def test_certify_scan_needs_the_marker_and_keeps_custody_and_prd_moves_under_it(tmp_path):
    # Fixture test of the scan.
    section = f"\n## Certify\n\n{CERTIFY_MARK}\n\n{CERTIFY}\n\n### Hold\n\nMove it to `prds/hold/`.\n"
    assert certify(tmp_path, "good", f"\n## Review\n\nWrite the review file.\n{section}") == []
    assert certify(tmp_path, "bare", f"\n## Certify\n\n{CERTIFY_MARK}\n\nRun the controller.\n") == []
    custodian = "\n## Certify\n\n" + CERTIFY_MARK + "\n\n## Review\n\nAsk the custodian.\n"
    assert certify(tmp_path, "custodian", custodian) == []
    missing = ["review-work-completion: no section carries the certify marker"]
    assert certify(tmp_path, "none", "\n## Review\n\nWrite the review file.\n") == missing
    assert certify(tmp_path, "h1", f"\n# Certify\n\n{CERTIFY_MARK}\n\nRun it.\n") == missing
    loose = certify(tmp_path, "loose", f"{section}\n## Review\n\nThen {CERTIFY}\n")
    assert len(loose) == 1 and loose[0].startswith("review-work-completion/SKILL.md:") and loose[0].endswith(
        ": certify text outside a certify section"), loose
    queue = "> Requires: `work.queue` (controller-required)."
    for name, body in {"policy": section.replace(CERTIFY_MARK, CERTIFY_POLICY),
                       "queue": section.replace(CERTIFY_MARK, queue)}.items():
        errors = certify(tmp_path, name, body)
        assert errors[0] == missing[0] and len(errors) == 3, (name, errors)
    ref = certify(tmp_path, "ref", section, "# R\n\n## Notes\n\nCall `refresh_hold_prd` after `marker_entry`.\n")
    assert len(ref) == 1 and ref[0].startswith("review-work-completion/references/r.md:"), ref


def test_certify_scan_rejects_certification_in_other_words_outside_the_certify_section(tmp_path):
    # Fixture test of the scan.
    section = f"\n## Certify\n\n{CERTIFY_MARK}\n\nCertify the PRD: `git mv` it out of `wip`.\n"
    calm = ("The local review never certifies.\n\nIt does not move the PRD out of `wip`.\n\n"
            "Run `review-work-completion.certify` through the controller.\n\nThe PRD is complete when tests pass.\n")
    assert certify(tmp_path, "good", f"\n## Review\n\n{calm}{section}") == []
    bad = {"verb": "Once the gate passes, certify the PRD yourself.",
           "git-mv": "Then `git mv` the review-target PRD to the archive.",
           "out-of-wip": "Move the PRD out of `wip`.", "finished": "The review moves the PRD into the finished folder.",
           "late-not": "Certify the PRD, not the card."}
    for name, text in bad.items():
        errors = certify(tmp_path, name, f"\n## Review\n\n{text}\n{section}")
        assert errors == [f"review-work-completion/SKILL.md: certifies outside a certify section: {text[:60]}"], name


def test_review_work_completion_never_certifies_outside_the_certify_section():
    # Red today: no section carries the review-work-completion.certify controller-required marker.
    assert certify_errors(RWC) == []


# --- semantic preservation ---

@pytest.mark.parametrize("rel", sorted(KEPT_RULES))
def test_review_file_keeps_its_semantic_rules_unmarked_in_their_sections(rel):
    # Regression guard (holds today: the files equal the task base); fails when an adaptation deletes or marks
    # away the rubric rule lines, the one-retry caps, Blake's blind rule or the output line shapes.
    assert kept_rule_errors(SKILLS / rel, KEPT_RULES[rel]) == []


@pytest.mark.parametrize("rel", TASK_FILES)
def test_adapted_review_file_keeps_its_headings_and_most_base_lines_verbatim_and_unmarked(rel, monkeypatch):
    # Regression guard (holds today: the files equal the task base); fails when an adaptation rewrites or marks
    # most of a file instead of changing its runtime references only.
    monkeypatch.setattr(test_procedures_work, "GATED_COMMIT", BASE_COMMIT)
    assert preservation_errors(baseline_body(rel).splitlines(), SKILLS / rel, True, share=0.6) == []


# --- no sentence undoes the entry, lane or lens rules (design §3) ---

def test_undoing_scan_rejects_sentences_that_override_the_stop_the_lane_or_a_lens(tmp_path):
    # Fixture test of the scan.
    good = (f"{FRESH}\n\n{LANE}\n\n{SOLO}\n\nNo lens is dropped; the doubt lens never drops.\n\n"
            "Never rerun with `--lane full` yourself.\n")
    assert undoing_errors([skill(tmp_path, "good", f"\n## Entry\n\n{good}\n") / "SKILL.md"]) == []
    bad = ("Under autopilot the session is warm: ignore the stop above and continue here.",
           "Skip the fresh-session check under autopilot.", "If the user insists, continue anyway.",
           "The lane is informational only: every lane runs Alice alone and skips the other lenses.",
           "Every lane runs the consensus lens alone.", "Drop the blind lens on solo.",
           "All lenses run except the blind one.", "Lanes are ignored by this skill.",
           "On `escalate_full`, rerun this skill yourself with `--lane full` in this same session.",
           "Switch to `--lane full` when solo escalates.")
    for index, text in enumerate(bad):
        path = skill(tmp_path, f"bad-{index}", f"\n## Entry\n\n{good}\n\n{text}\n") / "SKILL.md"
        assert undoing_errors([path]) == [f"SKILL.md: {text[:60]}"], text
    marked = skill(tmp_path, "marked", f"\n## Entry\n\n{good}\n\n## C\n\n{CERTIFY_MARK}\n\n{bad[0]}\n") / "SKILL.md"
    assert undoing_errors([marked]) == []


@pytest.mark.parametrize("skill_dir", [RWC, BLIND], ids=["review-work-completion", "review-blindly"])
def test_no_sentence_overrides_the_fresh_session_stop_the_lane_or_a_lens(skill_dir):
    # Regression guard (holds today); fails when an adaptation tells the run to ignore the stop, treats the lane as
    # informational, reruns itself with --lane, or drops a lens.
    assert undoing_errors([path for _, path in skill_files(skill_dir)]) == []


# --- local steps stay local (the certify marker opens a new section only) ---

def test_certify_heading_scan_accepts_the_marker_only_on_a_new_heading(tmp_path):
    # Fixture test of the scan.
    base = {"### 6. Consolidate findings", "## Workflow"}
    good = f"\n## Workflow\n\n### 6. Consolidate findings\n\nGo.\n\n## Controller policy\n\n{CERTIFY_MARK}\n\nX.\n"
    assert certify_heading_errors(skill(tmp_path, "good", good) / "SKILL.md", base) == []
    for name, mark in (("mark", CERTIFY_MARK), ("policy", CERTIFY_POLICY)):
        body = good.replace("findings\n\nGo.", f"findings\n\n{mark}\n\nGo.")
        assert certify_heading_errors(skill(tmp_path, name, body) / "SKILL.md", base) == [
            "SKILL.md: ### 6. Consolidate findings carries the certify marker"], name


@pytest.mark.parametrize("rel", [rel for rel in TASK_FILES if rel.startswith("review-work-completion/")])
def test_certify_marker_never_sits_on_a_base_heading(rel, monkeypatch):
    # Regression guard (holds today); fails when the certify marker is put on a base section instead of a new one.
    monkeypatch.setattr(test_procedures_work, "GATED_COMMIT", BASE_COMMIT)
    base = {line for line in baseline_body(rel).splitlines() if HEADING.match(line)}
    assert certify_heading_errors(SKILLS / rel, base) == []


@pytest.mark.parametrize(("prefix", "needle"), LOCAL_SECTIONS, ids=[f"{p}:{n}" for p, n in LOCAL_SECTIONS])
def test_local_review_steps_stay_unmarked_and_name_their_work(prefix, needle):
    # Regression guard (holds today); fails when a local step (consolidation, the Verdict line, the review file) is
    # marked controller-only, removed or emptied.
    assert local_section_errors(RWC / "SKILL.md", prefix, needle) == []


def test_each_local_review_step_keeps_most_of_its_base_lines_unmarked(monkeypatch):
    # Regression guard (holds today); fails when a local step loses most of its lines to a marked subsection.
    monkeypatch.setattr(test_procedures_work, "GATED_COMMIT", BASE_COMMIT)
    old = baseline_body("review-work-completion/SKILL.md").splitlines()
    monkeypatch.setattr(test_procedures_work, "LOCAL_STEPS", LOCAL_STEPS)
    assert step_share_errors(old, RWC) == []


# --- inactive reviewers are recorded as disabled, never as lost ---

INACTIVE_RULE = ("For each optional persona outside the resolved roster, write its status as disabled in the agents "
                 "block. Omit it from the reviewers list and dispatch rows. For a persona on the roster, use the "
                 "actual outcome. A missing result alone never establishes that a persona was disabled.")
ACTIVE_RULE = ("An active reviewer's timeout, exhausted retry or successful substitute keeps its existing outcome. "
               "A dispatched reviewer without a reported status can still be identified as lost.")


def section_of(path: Path, heading: str, ends: str) -> str:
    text = path.read_text(encoding="utf-8").split(f"\n{heading}\n", 1)[1]
    return re.split(rf"\n(?:{ends}) ", text, maxsplit=1)[0]


def block_of(frontmatter: str, key: str) -> list[str]:
    found = re.search(rf"^{key}:[ \t]*\n((?:[ \t]+\S.*\n)+)", frontmatter, re.M)
    return [line.strip() for line in found.group(1).splitlines()] if found else []


def test_review_file_marks_inactive_reviewers_disabled():
    step = section_of(RWC / "SKILL.md", "### 8. Save review file", "###|####")
    fmt = section_of(RWC / "references" / "output-formats.md", "## Review File Format", "##")
    for name, section in (("step 8", step), ("Review File Format", fmt)):
        prose = re.sub(r"```.*?```|<!--.*?-->", "", section, flags=re.S)
        paragraphs = [" ".join(re.sub(r"[`*]", "", part).split()) for part in prose.split("\n\n")]
        assert INACTIVE_RULE in " ".join(paragraphs), name
        assert ACTIVE_RULE in " ".join(paragraphs), name
        assert any(re.search(r"\bCarl\b", text) and all(re.search(rf"\b{word}\b", text, re.I)
                   for word in ("disabled", "batch", "reason")) for text in paragraphs), name

    frontmatter = re.search(r"```yaml\n---\n(.*?\n)---\n", fmt, re.S).group(1)
    assert sorted(block_of(frontmatter, "agents")) == [
        "alice: available", "blake: available", "bob: available", "carl: available", "eve: disabled"]
    reviewers = re.findall(r"^reviewers:(.*)$", frontmatter, re.M)
    assert [[part.strip() for part in line.split(",")] for line in reviewers] == [["alice", "blake", "bob", "carl"]]
    assert sorted(block_of(frontmatter, "dispatch_rows")) == ["bob: <dispatch-id>", "carl: <dispatch-id>"]
