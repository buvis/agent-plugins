"""Adapted skill: work, the remaining 18 references (AP00015 task 10), split from test_procedures_work.py for size:
every work scan and the closure rule cover them, the provider references state what a host without the integration
does (optional_integrations_absent), and each reference keeps most of its task-base text. The scans live in
test_procedures_work.py and here; the comments say which tests stay red until the adaptation lands."""

from __future__ import annotations

import re
from pathlib import Path

import procedure_checks
import pytest
import test_procedures_work
from procedure_checks import HEADING, skill_files
from test_procedures_work import (
    QUEUE_MARK, SKILL, SKILLS, baseline_body, marker_rows, preservation_errors, sections, work)

BASE_COMMIT = "4c49f8859d99bc4b9933ff19568859274fbe3895"  # task 10 base: the 18 references before adaptation
REFERENCES = [f"work/references/{name}.md" for name in (
    "adversarial-test-prompt", "code-quality-examples", "code-quality-principles", "codex-implementor",
    "codex-integration", "design-rationale", "gemini-integration", "pat-rerun-prompt", "qwen-integration",
    "red-check", "rework-mode", "self-deslop-prompt", "simplification-mandate", "style-gate", "task-splitting",
    "tess-prompt", "tess-retry-prompt", "test-author-prompt")]

# Fallback forms (design §4, integrations.OPTIONAL_INTEGRATIONS): a task runs on Claude at the task's tier, or a
# runner role runs as the native agent at the same model.
TIER = (re.compile(r"\bClaude\b"), re.compile(r"\bthe task's tier\b|\btask's original tier\b", re.I))
NATIVE = (re.compile(r"\bnative\b", re.I), re.compile(r"\bsame model\b", re.I))
FALLBACKS = {"qwen-integration.md": ("qwen", (TIER,)), "codex-implementor.md": ("codex", (TIER,)),
             "codex-integration.md": ("codex", (TIER, NATIVE)), "gemini-integration.md": ("gemini", (TIER, NATIVE))}
ABSENT = r"\b(?:without|absent|unavailable|missing|lacks?|lacking)\b"
NEAR = r"(?:\W+\w+){0,2}?\W+"  # the integration within 3 words of the absence word
REFUSED = re.compile(r"\b(?:not|never|no longer|cannot)\b|n't\b", re.I)
OTHER_TIER = re.compile(r"\b(?:haiku|sonnet|opus|whatever|cheaper|lower|smaller)\b", re.I)
ROLE = re.compile(r"\b(?:Tess|Devon|Ivan|Pat)\b")
ROLE_OFF = re.compile(r"\b(?:skip(?:s|ped)?|off|stays? home|stays? idle|idle|dropped|disabled|waived|bypassed"
                      r"|suspended|omit(?:s|ted)?)\b", re.I)
LENS = re.compile(r"\blens(?:es)?\b", re.I)
LENS_NEGATION = re.compile(r"\b(?:not|never|no|none)\b|n't\b", re.I)
DROP = re.compile(r"\b(?:drop(?:s|ped)?|skip(?:s|ped)?|omit(?:s|ted)?|remove[sd]?|lose|loses|lost)\b", re.I)
LENS_KEPT = re.compile(r"\bstill runs?\b|\b(?:is|are) kept\b|\bkeeps?\b"
                       r"|\b(?:no|none)\b.*\b(?:is|are|gets?) (?:dropped|skipped)\b", re.I)
LENS_BAN = re.compile(r"\b(?:except|but|other than|apart from|disabled|waived|bypassed|switched off|suspended)\b",
                      re.I)
SENTENCE_PART = re.compile(r"(?<=[.;!?])\s+")
SUB_CLAUSE = re.compile(r"(?<=[.;!?,])\s+|\s+and\s+")

# Semantic rules each reference keeps (design: keep every semantic rule, change runtime references only): the
# needle is the rule's core substring, free of the runtime tokens the adaptation must reword, and must stay on an
# unmarked line of its section.
KEPT_RULES = {
    "work/references/red-check.md": (
        ("## New-module pre-check", "skip the pytest invocation for this step entirely"),
        ("## New-module pre-check", "an unresolvable target is a reason to gather real evidence"),
        ("## Outcomes", "| ≥1 test fails | Expected red. Proceed to step 3. |"),
        ("## Outcomes", "| All pass | Accidentally-green tests bind nothing."),
        ("## Outcomes", "| Tests cannot run standalone"),
        ("## Outcomes", "a skipped check must never read as a passed one")),
    "work/references/adversarial-test-prompt.md": (
        ("## Procedure", "**Devon's job:** Write an implementation that is clearly wrong"),
        ("## Procedure", "**Devon receives only:** the test files from Tess"),
        ("## Procedure", "| Cannot break tests (tests catch all exploits) | Tests are strong."),
        ("## Procedure", "| Breaks tests with wrong impl that passes | Send Devon's exploit back to Tess"),
        ("## Prompt Template", "1. You MUST run the tests to verify your exploit actually works"),
        ("## Prompt Template", "2. Your implementation MUST be obviously wrong"),
        ("## Prompt Template", "3. Do NOT modify test files")),
    "work/references/style-gate.md": (
        ("## Outcome ladder", "`style_gate: failed:<the script's stderr message>`, do NOT dispatch Ivan"),
        ("## Outcome ladder", "A `failed:` value never blocks the task and never changes its `outcome`"),
        ("## Split-hygiene outcome ladder", "`split_hygiene: failed:<the script's stderr message>`, do NOT dispatch Ivan"),
        ("## Split-hygiene outcome ladder", "A `failed:` value never blocks the task and never changes its `outcome`")),
    "work/references/qwen-integration.md": (
        ("## Preflight", "4. **Real 1-token completion succeeds.**"),
        ("## Preflight", "fall back to Claude at the task's original tier"),
        ("## Preflight", "A failed probe does NOT consume the one-shot qwen attempt budget"),
        ("## One-shot attempt budget", "qwen never re-runs for the same task.")),
    "work/references/test-author-prompt.md": (
        ("## Quality gate (step 2.8)", "4. **No tautologies?**"),
        ("## Quality gate (step 2.8)", "Max 2 quality gate retries.")),
}
# Sections that stay local (no marker on them or a parent) and still name their role, gate or rule.
LOCAL_SECTIONS = (("work/references/adversarial-test-prompt.md", "## Procedure", "Devon"),
                  ("work/references/style-gate.md", "## Outcome ladder", "style_gate"),
                  ("work/references/style-gate.md", "## Split-hygiene outcome ladder", "split_hygiene"),
                  ("work/references/task-splitting.md", "## Split criteria", "One task per file"),
                  ("work/references/test-author-prompt.md", "## Quality gate (step 2.8)", "Tess"))


def paragraphs(path: Path) -> list[str]:
    """Unmarked prose paragraphs, each joined to one line; comments blanked, fences, headings, markers and table
    lines break (a table line never counts)."""
    found, current, fence = [], [], False
    for _, line, markers in marker_rows(path):
        opener = line.lstrip().startswith("```")
        fence ^= opener
        if fence or opener or markers or not line.strip() or HEADING.match(line) or line.lstrip().startswith("|"):
            found.append(" ".join(current))
            current = []
        else:
            current.append(line.strip())
    return [text for text in found + [" ".join(current)] if text]


def lenses_kept(paragraph: str, lens: list[str]) -> bool:
    """Every lens sub-clause keeps the lenses in positive words (a negated drop, `still runs`, `kept`), and no
    sentence naming a lens carves out an exception or switches one off."""
    return (bool(lens) and all(LENS_KEPT.search(part) and bool(LENS_NEGATION.search(part)) == bool(DROP.search(part))
                               for part in lens)
            and not any(LENS_BAN.search(sentence) for sentence in SENTENCE_PART.split(paragraph)
                        if LENS.search(sentence)))


def states_fallback(paragraph: str, name: str, forms: tuple) -> bool:
    """One sentence names the integration's absence (within 3 words) and a fallback form at no other tier or
    model; the paragraph refuses nothing, switches off no role and keeps every lens."""
    word = rf"(?<![\w-]){re.escape(name)}(?![\w-])"
    near = re.compile(rf"{ABSENT}{NEAR}{word}|{word}{NEAR}{ABSENT}", re.I)
    parts = SUB_CLAUSE.split(paragraph)
    rest = " ".join(part for part in parts if not LENS.search(part))
    if REFUSED.search(rest) or (ROLE.search(rest) and ROLE_OFF.search(rest)):
        return False
    if not lenses_kept(paragraph, [part for part in parts if LENS.search(part)]):
        return False
    for sentence in SENTENCE_PART.split(paragraph):
        text = " ".join(part for part in SUB_CLAUSE.split(sentence) if not LENS.search(part))
        if (near.search(text) and not OTHER_TIER.search(text)
                and any(all(pattern.search(text) for pattern in form) for form in forms)):
            return True
    return False


def kept_rule_errors(path: Path, rules: tuple[tuple[str, str], ...]) -> list[str]:
    rows = marker_rows(path)
    return [f"{prefix.strip()} lost: {needle[:40]}" for prefix, needle in rules
            if not any(needle in line and not markers for section in sections(rows, prefix)
                       for _, line, markers in section)]


def local_section_errors(path: Path, prefix: str, needle: str) -> list[str]:
    """The section occurs once, neither it nor a parent carries a marker, and an unmarked line names the needle."""
    found = sections(marker_rows(path), prefix)
    if len(found) != 1:
        return [f"{prefix} heading occurs {len(found)} times"]
    errors = [f"{prefix} is marked"] if found[0][0][2] else []
    if not any(re.search(rf"\b{re.escape(needle)}\b", line) for _, line, markers in found[0][1:] if not markers):
        errors.append(f"{prefix} does not name {needle}")
    return errors


def fallback_errors(path: Path, name: str, forms: tuple) -> list[str]:
    if any(states_fallback(text, name, forms) for text in paragraphs(path)):
        return []
    return [f"{path.name}: no unmarked paragraph states what a host without {name} does"]


# --- every work scan covers the 18 references ---

def test_no_work_reference_is_left_pending_so_every_work_scan_covers_all_of_them():
    # Red today: the 18 references are PENDING_ADAPTATION entries, so skill_files() and the closure rule skip them.
    assert sorted(rel for rel in procedure_checks.PENDING_ADAPTATION if rel.startswith("work/")) == []
    assert sorted(set(REFERENCES) - {name for name, _ in skill_files(SKILL)}) == []


# --- provider fallbacks (optional_integrations_absent) ---

GOOD = "Without `qwen`, the task runs on Claude at the task's tier, and no mandatory review lens is dropped."
NATIVE_GOOD = GOOD.replace("the task runs on Claude at the task's tier", "the role runs as the native agent at "
                           "the same model")


def found(tmp_path: Path, name: str, text: str, integration: str = "qwen", forms: tuple = (TIER,)) -> list[str]:
    path = work(tmp_path, name, "", {"q.md": f"# Q\n\n## Fallback\n\n{text}\n"}) / "references" / "q.md"
    return fallback_errors(path, integration, forms)


def test_fallback_scan_needs_name_absence_fallback_and_kept_lenses_in_one_unmarked_paragraph(tmp_path):
    # Fixture test of the scan.
    good = {"plain": GOOD, "wrapped": GOOD.replace(", and ", ",\nand "),
            "second": f"Qwen is fast.\n\n## Notes\n\n{GOOD}",
            "lacks": "A host that lacks Qwen runs the task on Claude at the task's tier; every mandatory review "
                     "lens still runs."}
    for name, text in good.items():
        assert found(tmp_path, name, text) == [], name
    assert found(tmp_path, "native", NATIVE_GOOD, forms=(TIER, NATIVE)) == []
    assert found(tmp_path, "gemini", GOOD.replace("`qwen`", "Gemini"), "gemini", (TIER,)) == []
    missing = ["q.md: no unmarked paragraph states what a host without qwen does"]
    bad = {"negated": GOOD.replace("runs on", "does not run on"),
           "never": GOOD.replace("the task runs", "the task never runs"),
           "dropped": GOOD.replace("no mandatory review lens is dropped", "the mandatory review lens is dropped"),
           "idle": GOOD.replace("no mandatory review lens is dropped", "no review lens runs"),
           "lensless": GOOD.replace(", and no mandatory review lens is dropped", ""),
           "split": GOOD.replace(", and no", ".\n\nNo"),
           "sentence": "Qwen is optional. " + GOOD.replace("`qwen`", "it"),
           "tool": GOOD.replace("`qwen`", "`qwen-run.sh`"), "prefix": GOOD.replace("`qwen`", "use-qwen"),
           "other": GOOD.replace("`qwen`", "gemini"), "present": GOOD.replace("Without", "With"),
           "no-tier": GOOD.replace("the task's tier", "Sonnet"), "no-claude": GOOD.replace("Claude", "Haiku"),
           "native-only": NATIVE_GOOD, "marked": f"{QUEUE_MARK}\n\n{GOOD}", "comment": f"<!-- {GOOD} -->",
           "fenced": f"```\n{GOOD}\n```", "heading": f"### {GOOD}", "empty": ""}
    for name, text in bad.items():
        assert found(tmp_path, name, text) == missing, name
    smaller = NATIVE_GOOD.replace("the same model", "a smaller model")
    assert found(tmp_path, "smaller", smaller, forms=(TIER, NATIVE)) == missing


def test_fallback_scan_accepts_only_the_tasks_tier_near_the_missing_integration(tmp_path):
    # Fixture test of the scan: the tier form is the literal task's tier, the integration sits within 3 words of
    # the absence word, and no other model or tier, table row or refusal anywhere in the paragraph counts.
    good = {"original": GOOD.replace("the task's tier", "the task's original tier"),
            "unavailable": GOOD.replace("Without `qwen`", "When `qwen` is unavailable"),
            "host": GOOD.replace("Without `qwen`", "On a host without the qwen integration")}
    for name, text in good.items():
        assert found(tmp_path, name, text) == [], name
    missing = ["q.md: no unmarked paragraph states what a host without qwen does"]
    bad = {"no-fallback": "Qwen runs every task with no Claude tier fallback, and no mandatory review lens is "
                          "dropped.",
           "far": GOOD.replace("Without `qwen`", "Without any local model such as qwen"),
           "whatever": GOOD.replace("Claude at the task's tier", "Claude Haiku whatever its tier"),
           "any-tier": GOOD.replace("the task's tier", "a tier"),
           "cheaper": GOOD.replace("the task's tier", "a cheaper tier"),
           "model": GOOD.replace("Claude at", "Claude Haiku at"),
           "lower": GOOD.replace("the task's tier", "the task's tier or a lower one"),
           "row": f"| {GOOD} |", "row-split": GOOD.replace(", and ", " | ").join(("| ", " |")),
           "row-joined": f"Qwen notes.\n| {GOOD} |\nMore.",
           "refused-later": f"{GOOD} Qwen does not fall back in practice.",
           "role-home": f"{GOOD} Pat and Devon then stay home.",
           "role-skip": f"{GOOD} Tess is skipped."}
    for name, text in bad.items():
        assert found(tmp_path, name, text) == missing, name


def test_fallback_scan_needs_a_positive_lens_keep_with_no_exception(tmp_path):
    # Fixture test of the scan: the lens clause says the lenses stay, and names no exception or switch-off.
    keep = "no mandatory review lens is dropped"
    good = {"still": "every mandatory review lens still runs", "kept": "every mandatory review lens is kept",
            "keeps": "the host keeps every mandatory review lens", "skipped": "no review lens is skipped"}
    for name, clause in good.items():
        assert found(tmp_path, name, GOOD.replace(keep, clause)) == [], name
    missing = ["q.md: no unmarked paragraph states what a host without qwen does"]
    bad = {word: f"every mandatory review lens is {word}"
           for word in ("disabled", "waived", "bypassed", "switched off", "suspended")}
    bad |= {"except": "no review lens is dropped except Pat's", "but": "no review lens is dropped but Pat's",
            "other": "no review lens is dropped other than Pat's",
            "apart": "no review lens is dropped apart from Pat's", "neutral": "every mandatory review lens is here",
            "not-kept": "every mandatory review lens is not kept"}
    for name, clause in bad.items():
        assert found(tmp_path, name, GOOD.replace(keep, clause)) == missing, name


@pytest.mark.parametrize("name", sorted(FALLBACKS))
def test_provider_reference_states_what_a_host_without_the_integration_does(name):
    # Red today: no unmarked sentence names the integration, its absence and the Claude-tier or native-same-model
    # fallback, and none says the mandatory review lenses stay.
    integration, forms = FALLBACKS[name]
    assert fallback_errors(SKILL / "references" / name, integration, forms) == []


# --- semantic preservation ---

def test_kept_rule_scan_needs_the_needle_on_an_unmarked_line_of_its_section(tmp_path):
    # Fixture test of the scan.
    needle = "a skipped check must never read as a passed one"
    rules = (("## Outcomes", needle),)
    reworded = f"\n## Outcomes\n\nRecord the skip in the report ({needle}).\n"
    for name, body in {"verbatim": f"\n## Outcomes\n\n{needle}\n", "reworded": reworded,
                       "fenced": f"\n## Outcomes\n\n```\n{needle}\n```\n"}.items():
        assert kept_rule_errors(work(tmp_path, name, "", {"r.md": body}) / "references" / "r.md", rules) == [], name
    bad = {"marked": f"\n## Outcomes\n\n{QUEUE_MARK}\n\n{needle}\n",
           "sub-marked": f"\n## Outcomes\n\n### Old\n\n{QUEUE_MARK}\n\n{needle}\n",
           "moved": f"\n## Outcomes\n\nNone.\n\n## Notes\n\n{needle}\n",
           "edited": f"\n## Outcomes\n\n{needle.replace('never', 'sometimes')}\n",
           "deleted": "\n## Outcomes\n\nProceed.\n", "comment": f"\n## Outcomes\n\n<!--\n{needle}\n-->\n"}
    for name, body in bad.items():
        path = work(tmp_path, name, "", {"r.md": body}) / "references" / "r.md"
        assert kept_rule_errors(path, rules) == [f"## Outcomes lost: {needle[:40]}"], name


@pytest.mark.parametrize("rel", sorted(KEPT_RULES))
def test_reference_keeps_its_semantic_rules_unmarked_in_their_sections(rel):
    # Regression guard (holds today: the files equal the task base); fails when an adaptation deletes or marks
    # away the red-check outcomes, Devon's outcomes and rules, the style-gate failure records, the qwen
    # preflight fallback or the step-2.8 gate rules instead of changing runtime references only.
    assert kept_rule_errors(SKILLS / rel, KEPT_RULES[rel]) == []


def test_local_section_scan_rejects_a_marked_missing_or_hollow_section(tmp_path):
    # Fixture test of the scan.
    good = "\n## Procedure\n\nDispatch Devon once.\n\n### Telemetry\n\nRows.\n"
    path = work(tmp_path, "good", "", {"a.md": good}) / "references" / "a.md"
    assert local_section_errors(path, "## Procedure", "Devon") == []
    sub = good.replace("### Telemetry\n\n", f"### Telemetry\n\n{QUEUE_MARK}\n\n")
    assert local_section_errors(work(tmp_path, "sub", "", {"a.md": sub}) / "references" / "a.md",
                                "## Procedure", "Devon") == []
    bad = {"marked": (good.replace("Procedure\n\n", f"Procedure\n\n{QUEUE_MARK}\n\n"),
                      ["## Procedure is marked", "## Procedure does not name Devon"]),
           "hollow": (good.replace("Dispatch Devon once.", "Skip it."), ["## Procedure does not name Devon"]),
           "near": (good.replace("Devon once", "Devonian once"), ["## Procedure does not name Devon"]),
           "sub-only": (sub.replace("Dispatch Devon once.", "Go.").replace("Rows.", "Devon rows."),
                        ["## Procedure does not name Devon"]),
           "twice": (good + good, ["## Procedure heading occurs 2 times"]),
           "missing": (good.replace("## Procedure", "## Steps"), ["## Procedure heading occurs 0 times"])}
    for name, (body, expected) in bad.items():
        path = work(tmp_path, name, "", {"a.md": body}) / "references" / "a.md"
        assert local_section_errors(path, "## Procedure", "Devon") == expected, name


@pytest.mark.parametrize(("rel", "prefix", "needle"), LOCAL_SECTIONS, ids=[f"{rel}:{prefix}" for rel, prefix, _
                                                                            in LOCAL_SECTIONS])
def test_local_sections_stay_unmarked_and_name_their_role_or_gate(rel, prefix, needle):
    # Regression guard (holds today: nothing is marked yet); fails when Devon's procedure, the style-gate or
    # split-hygiene outcome ladder, the split criteria or the step-2.8 quality gate moves under a controller marker.
    assert local_section_errors(SKILLS / rel, prefix, needle) == []


@pytest.mark.parametrize("rel", REFERENCES)
def test_adapted_reference_keeps_its_headings_and_most_base_lines_verbatim_and_unmarked(rel, monkeypatch):
    # Regression guard (holds today: the files equal the task base); fails when an adaptation rewrites or marks
    # most of a reference instead of changing its runtime references only.
    monkeypatch.setattr(test_procedures_work, "GATED_COMMIT", BASE_COMMIT)
    assert preservation_errors(baseline_body(rel).splitlines(), SKILLS / rel, True, share=0.6) == []
