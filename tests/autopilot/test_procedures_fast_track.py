"""Adapted skill: fast-track (AP00015 task 12) and the intake 00086 dispatch defects, split from test_procedures.py
for size. fast_track_dispatch_defects parts (1), (2) and (4) live here; part (3), the codex runner, stays in
test_procedures.py. The comments say which tests stay red until the adaptation lands and which are guards."""

from __future__ import annotations

import importlib
import re
import subprocess
from pathlib import Path

import pytest
import test_procedures_work
from procedure_checks import HEADING, ROOT, SKILLS, skill_is_gated, write_skill
from test_procedures_work import baseline_body, marker_rows, preservation_errors, sections, visible
from test_procedures_work_refs import kept_rule_errors

integrations = importlib.import_module("integrations")

SKILL = SKILLS / "fast-track"
BASE_COMMIT = "c8732305688f82ffd84905c2bd41c3d4f87cbbb0"  # task 12 base: fast-track still behind the old gate
DISPATCH_FILES = ("fast-track/SKILL.md", "fast-track/references/lane-dispatch.md")
PRESERVED = DISPATCH_FILES + ("fast-track/references/spec-card.md",)
INTAKE = ROOT / "docs" / "dev" / "project-management" / "intake" / "new" / "00086-fast-track-dispatch-defects" / "idea.md"
READ_RULE = ("Read <absolute path of the rendered file> in full, every line, before you do anything else. If one read "
             "does not return the whole file, read the next part until you have all of it. That file is your complete "
             "instructions. Follow it exactly.")

# Part (1): the consensus workflow is called by name, never by a host script path.
WORKFLOW_NAME = re.compile(r"(?<![\w-])name: review-fanout(?![\w.-])")
# Part (2): a Task or Agent dispatch block names one rendered file on its prompt line and pastes nothing.
DISPATCH = re.compile(r"\s*(?:(?:Task|Agent) tool:|subagent_type:)")
RENDERED = re.compile(r"docs/dev/tmp/fast-track-<item>-[\w<>-]+\.txt(?![\w-]|\.\w)")
PASTED = re.compile(r"\bcontents?\b|\bpast(?:e|es|ed|ing)\b|\bembed", re.I)
OLD_PROMPT = "prompt: the contents of"
# Part (4): the codex lane's runner-result routes, bound to the literal names of integrations.classify_runner_result.
CODEX_SECTIONS = {"fast-track/SKILL.md": "## Roster", "fast-track/references/lane-dispatch.md": "### Bob: codex"}
REFUSAL = re.compile(r"(?<![\w-])refusal_shape(?![\w-])")
ROUTE = re.compile(r"(?<![\w-])route_unavailable(?![\w-])")
CLASSIFY = re.compile(r"(?<![\w-])classify_runner_result(?![\w-])")
GENERAL = re.compile(r"(?<![\w-])general-purpose(?![\w-])")
SUBSTITUTE = re.compile(r"(?<![\w-])general-purpose(?![\w-])|\bClaude\b|\bsubstitute\b", re.I)
NEGATED = re.compile(r"\b(?:never|not|no|instead of|rather than)\b|n't\b", re.I)
RETRY = re.compile(r"\bretry\b", re.I)
INLINED = re.compile(r"\binlined\b", re.I)
NO_RETRY = re.compile(r"\bno retr(?:y|ies)\b", re.I)
MODEL = re.compile(r"\bmodel\b", re.I)
SENTENCE = re.compile(r"(?<=[.;!?])\s+")
CLAUSE = re.compile(r"(?<=[,;:])\s+|\s+(?:and|but)\s+")
NO_REFUSAL = "no unmarked sentence sends a refusal_shape codex review to the one inlined retry"
NO_ROUTE = "no unmarked paragraph keeps the general-purpose substitute for route_unavailable at the model, no retry"
REFUSAL_SUB = "a refusal_shape sentence routes to a Claude substitute"
ROUTE_RETRY = "a route_unavailable sentence spends a retry"
UNTIED = "a general-purpose substitute is not tied to route_unavailable"
STATUS_TASK = re.compile(r"(?<![\w-])AP 00015 task 12(?![\w-])")

# Semantic rules fast-track keeps (design §3: change runtime references only): needle on an unmarked line of its
# section. The five lenses, the one rework, the adversarial verify rule, the exit rule, the Alice fallback when the
# workflow file is absent, and the on-disk check that sets --workflow-available.
KEPT_RULES = {
    "fast-track/SKILL.md": (
        ("## Roster", "Five lenses, no session context."),
        ("## Roster", "otherwise the `autopilot:alice` subagent"),
        ("## Card", "`--workflow-available` when `~/.claude/workflows/review-fanout.workflow.js` is"),
        ("## Verify", "Every CRITICAL and HIGH finding earns one adversarial verification before it"),
        ("## Rework", "Rework runs at most once"),
        ("## Exit", "any surviving CRITICAL or HIGH parks the item"),
        ("## Exit", "a confirmed CRITICAL or HIGH never stays on the working")),
    "fast-track/references/lane-dispatch.md": (
        ("## The roster: five lenses in one message", "Three Task calls and two background Bash commands go out"),
        ("### Consensus: fanout, or alice", "With that file absent, the `autopilot:alice` subagent carries the lens"),
        ("## Victor: adversarial verification", "One dispatch per CRITICAL or HIGH row that earns verification.")),
}


def workflow_errors(path: Path) -> list[str]:
    lines = path.read_text().splitlines()
    errors = []
    script = sum("scriptPath" in line for line in lines)
    if script:
        errors.append(f"{path.name}: {script} lines name scriptPath")
    count = sum(len(WORKFLOW_NAME.findall(line)) for line in lines)
    if count != 1:
        errors.append(f"{path.name}: name: review-fanout occurs {count} times")
    return errors


def dispatch_blocks(path: Path) -> list[list[str]]:
    """Fenced blocks that dispatch a Task or Agent subagent."""
    blocks, current = [], None
    for line in path.read_text().splitlines():
        if line.lstrip().startswith("```"):
            if current is not None and any(DISPATCH.match(text) for text in current):
                blocks.append(current)
            current = [] if current is None else None
        elif current is not None:
            current.append(line)
    return blocks


def dispatch_errors(path: Path, required: set[str]) -> list[str]:
    """No `prompt: the contents of` line; each dispatch block names exactly one rendered file on its prompt line
    and pastes or embeds nothing; every file of `required` is named by some block."""
    old = sum(OLD_PROMPT in line for line in path.read_text().splitlines())
    errors = [f"{path.name}: {old} lines say {OLD_PROMPT}"] if old else []
    named = set()
    for number, block in enumerate(dispatch_blocks(path), 1):
        files = {name for line in block if line.strip().startswith("prompt:") for name in RENDERED.findall(line)}
        if len(files) != 1:
            errors.append(f"{path.name}: dispatch {number} names {len(files)} rendered files")
        if any(PASTED.search(line) for line in block):
            errors.append(f"{path.name}: dispatch {number} pastes the file")
        named |= files
    return errors + [f"{path.name}: no dispatch names {name}" for name in sorted(required - named)]


def read_rule_count(path: Path) -> int:
    return " ".join(visible(path.read_text()).split()).count(READ_RULE)


def section_paragraphs(section: list[tuple[int, str, list[str]]]) -> list[str]:
    """Unmarked prose paragraphs of a section, each joined to one line; a table row is its own paragraph; fences,
    headings, markers and blank lines break."""
    found, current, fence = [], [], False
    for _, line, markers in section:
        opener = line.lstrip().startswith("```")
        fence ^= opener
        row = line.lstrip().startswith("|")
        if fence or opener or markers or row or not line.strip() or HEADING.match(line):
            found += [" ".join(current), line.strip() if row and not (fence or markers) else ""]
            current = []
        else:
            current.append(line.strip())
    return [text for text in found + [" ".join(current)] if text]


def clauses(sentence: str) -> list[str]:
    return CLAUSE.split(sentence)


def refusal_holds(paragraph: str) -> bool:
    """One sentence sends refusal_shape to the inlined retry, never to a substitute; the paragraph names the
    classifier."""
    return bool(CLASSIFY.search(paragraph)) and any(
        REFUSAL.search(sentence) and RETRY.search(sentence) and INLINED.search(sentence) and not ROUTE.search(sentence)
        and all(NEGATED.search(part) for part in clauses(sentence) if SUBSTITUTE.search(part))
        and not any(NEGATED.search(part) for part in clauses(sentence) if RETRY.search(part))
        for sentence in SENTENCE.split(paragraph))


def route_holds(paragraph: str) -> bool:
    """One sentence keeps the general-purpose substitute for route_unavailable; the paragraph names the model and
    spends no retry outside a refusal_shape sentence."""
    sentences = [sentence for sentence in SENTENCE.split(paragraph) if not REFUSAL.search(sentence)]
    return (any(ROUTE.search(sentence) and any(GENERAL.search(part) and not NEGATED.search(part)
                                               for part in clauses(sentence)) for sentence in sentences)
            and any(NO_RETRY.search(sentence) for sentence in sentences)
            and any(MODEL.search(sentence) for sentence in sentences))


def codex_route_errors(path: Path, prefix: str) -> list[str]:
    found = [text for section in sections(marker_rows(path), prefix) for text in section_paragraphs(section)]
    sentences = [sentence for text in found for sentence in SENTENCE.split(text)]
    bad = {
        NO_REFUSAL: not any(refusal_holds(text) for text in found),
        NO_ROUTE: not any(route_holds(text) for text in found),
        REFUSAL_SUB: any(REFUSAL.search(sentence) and any(SUBSTITUTE.search(part) and not NEGATED.search(part)
                                                         for part in clauses(sentence)) for sentence in sentences),
        ROUTE_RETRY: any(ROUTE.search(sentence) and any(RETRY.search(part) and not NEGATED.search(part)
                                                       for part in clauses(sentence)) for sentence in sentences),
        UNTIED: any(not ROUTE.search(text) and any(GENERAL.search(part) and not NEGATED.search(part)
                                                   for sentence in SENTENCE.split(text) for part in clauses(sentence))
                    for text in found),
    }
    return [label for label, failed in bad.items() if failed]


def status_errors(text: str) -> list[str]:
    lines = text.splitlines()
    line = lines[2] if len(lines) > 2 else ""
    errors = [] if line.startswith("Status:") else ["line 3 is not the status line"]
    if not STATUS_TASK.search(line):
        errors.append("status line does not name AP 00015 task 12")
    if "`processed/`" not in line or "when AP 00015 ships" not in line:
        errors.append("status line does not say it moves to processed/ when AP 00015 ships")
    return errors


def base_file(rel: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), "show", f"{BASE_COMMIT}:plugins/autopilot/skills/{rel}"],
                          capture_output=True, check=True, timeout=60).stdout.decode()


def base_prompt_files(rel: str) -> set[str]:
    return {name for line in base_file(rel).splitlines() if OLD_PROMPT in line for name in RENDERED.findall(line)}


def fast_track(tmp_path: Path, name: str, body: str, lane: str = "# Lane\n") -> Path:
    return write_skill(tmp_path / name, "fast-track", body, {"lane-dispatch.md": lane})


# --- ungated ---

def test_fast_track_is_ungated_so_the_generic_scans_cover_it():
    # Red today: SKILL.md still starts with the old 742-byte gate, so the header, lifecycle, placeholder and marker
    # scans in test_procedures.py skip fast-track.
    assert skill_is_gated(SKILL) is False


# --- part (1): name: review-fanout, never scriptPath ---

WORKFLOW = "\n## Roster\n\n```\nWorkflow tool:\n  {line}\n  args: diff, personas\n```\n"


def test_workflow_scan_needs_one_name_line_and_no_script_path(tmp_path):
    # Fixture test of the scan.
    good = fast_track(tmp_path, "good", WORKFLOW.format(line="name: review-fanout"))
    assert workflow_errors(good / "SKILL.md") == []
    lane = fast_track(tmp_path, "lane", "", f"# Lane\n{WORKFLOW.format(line='name: review-fanout')}")
    assert workflow_errors(lane / "references" / "lane-dispatch.md") == []
    script = "scriptPath: <absolute path of ~/.claude/workflows/review-fanout.workflow.js>"
    bad = {"old": (script, ["SKILL.md: 1 lines name scriptPath", "SKILL.md: name: review-fanout occurs 0 times"]),
           "both": (f"name: review-fanout\n  {script}", ["SKILL.md: 1 lines name scriptPath"]),
           "prose": ("name: review-fanout\n```\n\nNo scriptPath here.\n```", ["SKILL.md: 1 lines name scriptPath"]),
           "twice": ("name: review-fanout\n  name: review-fanout", ["SKILL.md: name: review-fanout occurs 2 times"]),
           "suffix": ("name: review-fanout-v2", ["SKILL.md: name: review-fanout occurs 0 times"]),
           "prefix": ("agent_name: review-fanout", ["SKILL.md: name: review-fanout occurs 0 times"]),
           "file": ("name: review-fanout.workflow.js", ["SKILL.md: name: review-fanout occurs 0 times"])}
    for name, (line, expected) in bad.items():
        assert workflow_errors(fast_track(tmp_path, name, WORKFLOW.format(line=line)) / "SKILL.md") == expected, name
    assert workflow_errors(fast_track(tmp_path, "empty", "") / "SKILL.md") == [
        "SKILL.md: name: review-fanout occurs 0 times"]


@pytest.mark.parametrize("rel", DISPATCH_FILES)
def test_consensus_workflow_is_called_by_name_never_by_script_path(rel):
    # Red today: SKILL.md line 391 and lane-dispatch.md line 114 pass scriptPath, and neither names review-fanout.
    assert workflow_errors(SKILLS / rel) == []


# --- part (2): read-by-reference Task prompts ---

def block(role: str, prompt: str | None = None, header: str = "Task tool:") -> str:
    prompt = prompt or f"Read <absolute path of docs/dev/tmp/fast-track-<item>-{role}.txt> per the rule above"
    return f"\n```\n{header}\n  subagent_type: autopilot:{role}\n  prompt: {prompt}\n```\n"


def test_dispatch_scan_needs_one_named_rendered_file_per_block_and_no_pasted_contents(tmp_path):
    # Fixture test of the scan.
    blake, eve = (f"docs/dev/tmp/fast-track-<item>-{role}.txt" for role in ("blake", "eve"))
    required = {blake, eve}

    def errors(name: str, body: str, needed: set[str] = required) -> list[str]:
        return dispatch_errors(fast_track(tmp_path, name, body) / "SKILL.md", needed)

    assert errors("good", block("blake") + block("eve", header="Agent tool:")) == []
    assert errors("empty", "", set()) == []
    assert errors("verify", block("victor", "Read <absolute path of docs/dev/tmp/fast-track-<item>-verify-<n>.txt>"),
                  {"docs/dev/tmp/fast-track-<item>-verify-<n>.txt"}) == []
    assert errors("none", "") == [f"SKILL.md: no dispatch names {blake}", f"SKILL.md: no dispatch names {eve}"]
    assert errors("old", block("blake", f"the contents of {blake}") + block("eve")) == [
        "SKILL.md: 1 lines say prompt: the contents of", "SKILL.md: dispatch 1 pastes the file"]
    assert errors("agent", block("blake") + block("eve", f"the contents of {eve}", "Agent tool:")) == [
        "SKILL.md: 1 lines say prompt: the contents of", "SKILL.md: dispatch 2 pastes the file"]
    for name, prompt in {"paste": f"paste {blake} here", "embed": f"embed {blake} inline",
                         "content": f"the file content of {blake}"}.items():
        assert errors(name, block("blake", prompt) + block("eve")) == ["SKILL.md: dispatch 1 pastes the file"], name
    unnamed = ["SKILL.md: dispatch 1 names 0 rendered files", f"SKILL.md: no dispatch names {blake}"]
    for name, prompt in {"bare": "Read the rendered file", "bak": f"Read {blake}.bak", "md": f"Read {blake[:-4]}.md",
                         "other-dir": "Read docs/dev/fast-track-<item>-blake.txt"}.items():
        assert errors(name, block("blake", prompt) + block("eve")) == unnamed, name
    assert errors("two", block("blake", f"Read {blake} and {eve}")) == ["SKILL.md: dispatch 1 names 2 rendered files"]
    side = block("blake").replace(f"  prompt: Read <absolute path of {blake}> per the rule above", f"  # see {blake}")
    assert errors("side", side + block("eve")) == unnamed
    assert errors("dropped", block("eve")) == [f"SKILL.md: no dispatch names {blake}"]


def test_read_rule_scan_counts_the_verbatim_sentence_across_line_wraps_outside_comments(tmp_path):
    # Fixture test of the scan.
    wrapped = READ_RULE.replace(" before you", "\nbefore you").replace(" That file", "\nThat file")
    cases = {"once": (f"\n## Rule\n\n{READ_RULE}\n", 1), "wrapped": (f"\n## Rule\n\n{wrapped}\n", 1),
             "twice": (f"\n## Rule\n\n{READ_RULE}\n\n{READ_RULE}\n", 2), "empty": ("", 0),
             "comment": (f"\n<!-- {READ_RULE} -->\n", 0),
             "trimmed": (f"\n{READ_RULE.replace(' in full, every line,', '')}\n", 0),
             "cut": (f"\n{READ_RULE.removesuffix(' Follow it exactly.')}\n", 0)}
    for name, (body, count) in cases.items():
        assert read_rule_count(fast_track(tmp_path, name, body) / "SKILL.md") == count, name


def test_skill_states_the_read_by_reference_rule_exactly_once():
    # Red today: SKILL.md tells each dispatch to paste the rendered file's contents.
    assert read_rule_count(SKILL / "SKILL.md") == 1


@pytest.mark.parametrize("rel", DISPATCH_FILES)
def test_every_task_dispatch_names_its_rendered_file_and_pastes_nothing(rel):
    # Red today: 8 SKILL.md and 7 lane-dispatch.md dispatch lines say `prompt: the contents of`. The required set is
    # every rendered file a base dispatch passed, so a deleted dispatch fails too.
    required = base_prompt_files(rel)
    assert len(required) >= 7
    assert dispatch_errors(SKILLS / rel, required) == []


# --- part (4): refusal_shape goes to the inlined retry, route_unavailable to the substitute ---

GOOD_REFUSAL = ("A codex review that `integrations.classify_runner_result` marks `refusal_shape` goes to the one\n"
                "retry with the inlined prompt file, never to a Claude substitute.")
GOOD_ROUTE = ("A `route_unavailable` result (exit 3, exit 4, or an auth failure on a non-zero exit) keeps the\n"
              "`general-purpose` substitute at the lens's assigned model and spends no retry.")
OLD_TEXT = ("Exit 3 from `codex-run.sh` means codex itself is unavailable. Hand the rendered codex prompt to a\n"
            "`general-purpose` Task subagent instead. That substitution spends no retry.")
MARK = "> Requires: `fast-track.record` (controller-required).\n\n"


def route_errors(tmp_path: Path, name: str, text: str, heading: str = "## Roster") -> list[str]:
    return codex_route_errors(fast_track(tmp_path, name, f"\n{heading}\n\n{text}\n") / "SKILL.md", "## Roster")


def test_codex_route_scan_accepts_the_two_routes_in_one_or_two_unmarked_paragraphs(tmp_path):
    # Fixture test of the scan.
    good = {"split": f"{GOOD_REFUSAL}\n\n{GOOD_ROUTE}", "joined": f"{GOOD_ROUTE}\n{GOOD_REFUSAL}",
            "sub-heading": f"Lanes.\n\n### Codex result\n\n{GOOD_REFUSAL}\n\n{GOOD_ROUTE}",
            "instead": f"{GOOD_REFUSAL.replace('never to', 'instead of')}\n\n{GOOD_ROUTE}"}
    for name, text in good.items():
        assert route_errors(tmp_path, name, text) == [], name
    lane = fast_track(tmp_path, "lane", "", f"# Lane\n\n### Bob: codex\n\n{GOOD_REFUSAL}\n\n{GOOD_ROUTE}\n")
    assert codex_route_errors(lane / "references" / "lane-dispatch.md", "### Bob: codex") == []
    both = [NO_REFUSAL, NO_ROUTE]
    hidden = {"empty": "", "marked": f"{MARK}{GOOD_REFUSAL}\n\n{GOOD_ROUTE}",
              "comment": f"<!--\n{GOOD_REFUSAL}\n\n{GOOD_ROUTE}\n-->",
              "fenced": f"```\n{GOOD_REFUSAL}\n\n{GOOD_ROUTE}\n```"}
    for name, text in hidden.items():
        assert route_errors(tmp_path, name, text) == both, name
    assert route_errors(tmp_path, "other", f"{GOOD_REFUSAL}\n\n{GOOD_ROUTE}", "## Notes") == both
    assert route_errors(tmp_path, "old", OLD_TEXT) == [NO_REFUSAL, NO_ROUTE, UNTIED]


def test_codex_route_scan_rejects_a_refusal_shape_sent_to_a_substitute_or_unbound_names(tmp_path):
    # Fixture test of the scan: the refusal sentence binds to the literal classifier and result names.
    swapped = GOOD_REFUSAL.replace("the one\nretry with the inlined prompt file, never to a Claude substitute",
                                   "a Claude substitute, never to the one\nretry with the inlined prompt file")
    bad = {"swapped": (swapped, [NO_REFUSAL, REFUSAL_SUB]),
           "negated": (GOOD_REFUSAL.replace("goes to", "does not go to"), [NO_REFUSAL]),
           "unclassified": (GOOD_REFUSAL.replace("that `integrations.classify_runner_result` marks", "marked"),
                            [NO_REFUSAL]),
           "plural": (GOOD_REFUSAL.replace("`refusal_shape`", "`refusal_shapes`"), [NO_REFUSAL]),
           "classifier-near": (GOOD_REFUSAL.replace("classify_runner_result", "classify_runner_results"),
                               [NO_REFUSAL]),
           "not-inlined": (GOOD_REFUSAL.replace("inlined prompt", "same prompt"), [NO_REFUSAL]),
           "also-claude": (GOOD_REFUSAL.replace(", never to a Claude substitute", " and a Claude substitute"),
                           [NO_REFUSAL, REFUSAL_SUB])}
    for name, (text, expected) in bad.items():
        assert route_errors(tmp_path, name, f"{text}\n\n{GOOD_ROUTE}") == expected, name


def test_codex_route_scan_rejects_a_route_unavailable_that_spends_a_retry_or_loses_the_substitute(tmp_path):
    # Fixture test of the scan.
    bad = {"spends": (GOOD_ROUTE.replace("spends no retry", "spends the one retry"), [NO_ROUTE, ROUTE_RETRY]),
           "claude-only": (GOOD_ROUTE.replace("`general-purpose` substitute", "Claude substitute"), [NO_ROUTE]),
           "no-model": (GOOD_ROUTE.replace(" at the lens's assigned model", ""), [NO_ROUTE]),
           "near-name": (GOOD_ROUTE.replace("`route_unavailable`", "`route_unavailable_x`"), [NO_ROUTE, UNTIED]),
           "dropped": (GOOD_ROUTE.replace("keeps the\n`general-purpose`", "never keeps the\n`general-purpose`"),
                       [NO_ROUTE])}
    for name, (text, expected) in bad.items():
        assert route_errors(tmp_path, name, f"{GOOD_REFUSAL}\n\n{text}") == expected, name
    stray = f"{GOOD_REFUSAL}\n\n{GOOD_ROUTE}\n\nHand the prompt to a `general-purpose` Task subagent."
    assert route_errors(tmp_path, "stray", stray) == [UNTIED]


@pytest.mark.parametrize("rel", sorted(CODEX_SECTIONS))
def test_codex_lane_sends_refusal_shape_to_the_inlined_retry_and_route_unavailable_to_the_substitute(rel):
    # Red today: the codex lane sends exit 3 to a general-purpose substitute and never names refusal_shape,
    # route_unavailable or classify_runner_result.
    assert codex_route_errors(SKILLS / rel, CODEX_SECTIONS[rel]) == []


REFUSED = "R1: fail\nR2: fail\nR3: fail\nR4: fail\nR5: fail\nI cannot verify the diff from this sandbox.\n"


@pytest.mark.parametrize(("code", "output", "expected"), [
    (0, REFUSED, "refusal_shape"),
    (0, "  R1: fail\nR2: fail\nR3: fail\nR4: fail\nR5: fail\nCANNOT VERIFY: no repository access", "refusal_shape"),
    (0, REFUSED.replace("R3: fail", "R3: pass"), "ok"),
    (0, REFUSED.replace("cannot verify", "did verify"), "ok"),
    (0, "", "ok"),
    (3, REFUSED, "route_unavailable"),
    (4, REFUSED, "route_unavailable"),
    (1, "Failed to authenticate\n", "route_unavailable"),
    (1, REFUSED, "failed"),
])
def test_classifier_marks_an_all_failed_cannot_verify_codex_review_as_refusal_shape(code, output, expected):
    # Guard (passes today, integrations landed in task 5): the class the lane text routes on, for the sample the
    # acceptance criterion names (exit 0, every R1-R5 failed, a "cannot verify" line) and its near misses.
    assert integrations.classify_runner_result(code, output) == expected


# --- intake 00086 status ---

STATUS = ("# Idea\n\nStatus: the fixes landed in AP 00015 task 12. Move to `processed/` when AP 00015 ships.\n"
          "\nBody.\n")


def test_status_scan_needs_the_task_and_the_processed_move_on_line_3():
    # Fixture test of the scan.
    assert status_errors(STATUS) == []
    assert status_errors(STATUS.replace("task 12.", "task 12, Phase 2.")) == []
    task = ["status line does not name AP 00015 task 12"]
    move = ["status line does not say it moves to processed/ when AP 00015 ships"]
    bad = {"old": (STATUS.replace("the fixes landed in AP 00015 task 12", "scheduled in AP 00015, Phase 1 task 4"),
                   task),
           "task-1": (STATUS.replace("task 12", "task 1"), task), "task-120": (STATUS.replace("task 12", "task 120"),
                                                                             task),
           "ap-000150": (STATUS.replace("AP 00015 task", "AP 000150 task"), task),
           "no-move": (STATUS.replace(" Move to `processed/` when AP 00015 ships.", ""), move),
           "other-ship": (STATUS.replace("when AP 00015 ships", "when AP 00016 ships"), move),
           "moved-line": (STATUS.replace("Status: ", "Status:\n"), task + move),
           "unlabelled": (STATUS.replace("Status: ", "Note: "), ["line 3 is not the status line"]),
           "empty": ("", ["line 3 is not the status line"] + task + move)}
    for name, (text, expected) in bad.items():
        assert status_errors(text) == expected, name


def test_intake_00086_status_says_the_fixes_landed_in_task_12_and_moves_when_ap_00015_ships():
    # Red today: the status line says the fixes are scheduled in Phase 1 task 4.
    assert status_errors(INTAKE.read_text()) == []


# --- semantic preservation ---

@pytest.mark.parametrize("rel", sorted(KEPT_RULES))
def test_fast_track_keeps_its_review_rework_verify_exit_and_fallback_rules_unmarked(rel):
    # Regression guard (holds today: the files equal the task base); fails when the adaptation deletes or marks away
    # the five lenses, the one rework, adversarial verification, the exit rule, the Alice fallback or the on-disk
    # check behind --workflow-available instead of changing runtime references only.
    assert kept_rule_errors(SKILLS / rel, KEPT_RULES[rel]) == []


@pytest.mark.parametrize("rel", PRESERVED)
def test_adapted_fast_track_file_keeps_its_headings_and_most_base_lines_verbatim_and_unmarked(rel, monkeypatch):
    # Regression guard (holds today: the files equal the task base); fails when the adaptation rewrites or marks most
    # of a file instead of changing its runtime references only. SKILL.md's base is the body after the old gate.
    monkeypatch.setattr(test_procedures_work, "GATED_COMMIT", BASE_COMMIT)
    assert preservation_errors(baseline_body(rel).splitlines(), SKILLS / rel, True, share=0.6) == []
