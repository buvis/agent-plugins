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
from test_procedures_work import QUEUE_MARK, SKILL, SKILLS, baseline_body, marker_rows, preservation_errors, work

BASE_COMMIT = "4c49f8859d99bc4b9933ff19568859274fbe3895"  # task 10 base: the 18 references before adaptation
REFERENCES = [f"work/references/{name}.md" for name in (
    "adversarial-test-prompt", "code-quality-examples", "code-quality-principles", "codex-implementor",
    "codex-integration", "design-rationale", "gemini-integration", "pat-rerun-prompt", "qwen-integration",
    "red-check", "rework-mode", "self-deslop-prompt", "simplification-mandate", "style-gate", "task-splitting",
    "tess-prompt", "tess-retry-prompt", "test-author-prompt")]

# Fallback forms (design §4, integrations.OPTIONAL_INTEGRATIONS): a task runs on Claude at the task's tier, or a
# runner role runs as the native agent at the same model.
TIER = (re.compile(r"\bClaude\b"), re.compile(r"\btier\b", re.I))
NATIVE = (re.compile(r"\bnative\b", re.I), re.compile(r"\bsame model\b", re.I))
FALLBACKS = {"qwen-integration.md": ("qwen", (TIER,)), "codex-implementor.md": ("codex", (TIER,)),
             "codex-integration.md": ("codex", (TIER, NATIVE)), "gemini-integration.md": ("gemini", (TIER, NATIVE))}
ABSENT = re.compile(r"\b(?:without|absent|unavailable|missing|lacks?|no)\b", re.I)
REFUSED = re.compile(r"\b(?:not|never|no longer|cannot)\b|n't\b", re.I)
LENS = re.compile(r"\blens(?:es)?\b", re.I)
LENS_NEGATION = re.compile(r"\b(?:not|never|no|none)\b|n't\b", re.I)
DROP = re.compile(r"\b(?:drop(?:s|ped)?|skip(?:s|ped)?|omit(?:s|ted)?|remove[sd]?|lose|loses|lost)\b", re.I)
SENTENCE_PART = re.compile(r"(?<=[.;!?])\s+")
SUB_CLAUSE = re.compile(r"(?<=[.;!?,])\s+|\s+and\s+")


def paragraphs(path: Path) -> list[str]:
    """Unmarked prose paragraphs, each joined to one line; comments blanked, fences, headings and markers break."""
    found, current, fence = [], [], False
    for _, line, markers in marker_rows(path):
        opener = line.lstrip().startswith("```")
        fence ^= opener
        if fence or opener or markers or not line.strip() or HEADING.match(line):
            found.append(" ".join(current))
            current = []
        else:
            current.append(line.strip())
    return [text for text in found + [" ".join(current)] if text]


def states_fallback(paragraph: str, name: str, forms: tuple) -> bool:
    """One sentence names the integration, its absence and a fallback form without refusing it, and every lens
    sub-clause of the paragraph keeps the lenses (a negated drop, or neither negation nor drop)."""
    word = re.compile(rf"(?<![\w-]){re.escape(name)}(?![\w-])", re.I)
    lens = [part for part in SUB_CLAUSE.split(paragraph) if LENS.search(part)]
    for sentence in SENTENCE_PART.split(paragraph):
        text = " ".join(part for part in SUB_CLAUSE.split(sentence) if not LENS.search(part))
        if (word.search(text) and ABSENT.search(text) and not REFUSED.search(text)
                and any(all(pattern.search(text) for pattern in form) for form in forms)):
            return bool(lens) and all(bool(LENS_NEGATION.search(part)) == bool(DROP.search(part)) for part in lens)
    return False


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


@pytest.mark.parametrize("name", sorted(FALLBACKS))
def test_provider_reference_states_what_a_host_without_the_integration_does(name):
    # Red today: no unmarked sentence names the integration, its absence and the Claude-tier or native-same-model
    # fallback, and none says the mandatory review lenses stay.
    integration, forms = FALLBACKS[name]
    assert fallback_errors(SKILL / "references" / name, integration, forms) == []


# --- semantic preservation ---

@pytest.mark.parametrize("rel", REFERENCES)
def test_adapted_reference_keeps_its_headings_and_most_base_lines_verbatim_and_unmarked(rel, monkeypatch):
    # Regression guard (holds today: the files equal the task base); fails when an adaptation rewrites or marks
    # most of a reference instead of changing its runtime references only.
    monkeypatch.setattr(test_procedures_work, "GATED_COMMIT", BASE_COMMIT)
    assert preservation_errors(baseline_body(rel).splitlines(), SKILLS / rel, True, share=0.6) == []
