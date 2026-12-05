"""Adapted skill: work (AP00015 task 9), split from test_procedures_work.py for size: verification evidence,
the step-5.7 runner auth rule, stale sections, helper paths and compatibility claims. The scans live in
test_procedures_work.py; the comments say which tests stay red until the adaptation lands."""

from __future__ import annotations

from pathlib import Path

from procedure_checks import write_skill
from test_procedures_work import (
    PLUGIN, QUEUE_MARK, RULE_TEXT, SKILL, SKILLS, compatibility_errors, evidence_errors, gated_lines, helper_errors,
    runner_rule_errors, stale_heading_errors, work,
)

# --- verification evidence and the step-5.7 runner auth rule ---

def test_evidence_scan_needs_run_verification_and_evidence_in_one_unmarked_paragraph(tmp_path):
    # Fixture test of the scan.
    text = "Run `run_verification` from `../../scripts/verification.py`; keep its real output as the evidence.\n"
    assert evidence_errors(work(tmp_path, "skill", f"\n## Workflow\n\n### 7. Verify\n\n{text}")) == []
    final = {"final-verification.md": f"# F\n\n## What to run\n\n{text}"}
    assert evidence_errors(work(tmp_path, "final", "", final)) == []
    wrapped = text.replace("; keep", ";\nkeep")
    assert evidence_errors(work(tmp_path, "wrapped", f"\n## Workflow\n\n### 7. Verify\n\n{wrapped}")) == []
    bad = {"negated": "Never trust `run_verification`; evidence is not needed.\n",
           "split": "Run `run_verification`.\n\nKeep the evidence.\n",
           "near": text.replace("`run_verification`", "`rerun_verification`"),
           "plural": text.replace("`run_verification`", "`run_verifications`"),
           "marked": f"{QUEUE_MARK}\n\n{text}", "comment": f"<!-- {text} -->\n", "empty": "",
           "sentences": text.replace("; keep", ". Keep"),
           **{word: text.replace("its real output", f"its output ({word})") for word in (
               "optional", "instead", "a summary line", "you may skip it", "not required")}}
    for name, body in bad.items():
        assert len(evidence_errors(work(tmp_path, name, f"\n## Workflow\n\n### 7. Verify\n\n{body}"))) == 1, name
    assert len(evidence_errors(work(tmp_path, "notes", f"\n## Notes\n\n{text}"))) == 1
    other_ref = {"gate-failure.md": f"# G\n\n## Run\n\n{text}"}
    assert len(evidence_errors(work(tmp_path, "other", "", other_ref))) == 1
    marked_final = {"final-verification.md": f"# F\n\n## What to run\n\n{QUEUE_MARK}\n\n{text}"}
    assert len(evidence_errors(work(tmp_path, "marked-final", "", marked_final))) == 1


def test_verification_evidence_is_the_real_run_verification_output():
    # Red today: step 7 and final-verification.md run `autopilot verify` and never name run_verification.
    assert (PLUGIN / "scripts" / "verification.py").is_file()
    assert evidence_errors(SKILL) == []



RESUME = "A `-R` dispatch that exits non-zero takes the fallback."  # stands for a gated line kept verbatim


def runner_errors(tmp_path: Path, name: str, text: str) -> list[str]:
    path = work(tmp_path, name, "", {"per-task-review.md": text}) / "references" / "per-task-review.md"
    return runner_rule_errors(path, {RESUME})


def test_runner_rule_scan_needs_every_literal_in_the_result_handling_section(tmp_path):
    # Fixture test of the scan.
    good = f"# Review\n\n## Result handling\n\n{RULE_TEXT}\n## Resume failure\n\n{RESUME}\n"
    assert runner_errors(tmp_path, "good", good) == []
    assert runner_errors(tmp_path, "sub", good.replace("handling\n\n", "handling\n\n### Runner failure\n\n")) == []
    assert runner_errors(tmp_path, "role", good.replace("route: pat native", "route: <role> native")) == []
    missing = "no ## Result handling span states the runner auth rule unmarked and free of exit-code triggers"
    bad = {f"drop{index}": good.replace(literal, "it") for index, literal in enumerate((
        "`integrations.classify_runner_result`", "`integrations.next_action`", "`route_unavailable`",
        "`autopilot:pat`", "`route: pat native <model>`"))}
    bad |= {"negated": good.replace("Classify the result", "Never classify the result"),
            "near": good.replace("`autopilot:pat`", "`autopilot:patrol`"),
            "bare-route": good.replace("`route: pat native <model>`", "the route"),
            "marked": good.replace("handling\n\nClassify", f"handling\n\n{QUEUE_MARK}\n\nClassify"),
            "elsewhere": good.replace("## Result handling", "## Runner failure"),
            "idle": good.replace("this spends no retry.", "this spends no retry; it stays idle."),
            "passed": good.replace("On `route_unavailable`,", "On `route_unavailable`, mark it passed;"),
            "review-passed": good.replace("this spends", "mark the review passed; this spends"),
            "skipped": good.replace("`route: pat native <model>`", "`route: pat native skipped`"),
            "model": good.replace("`route: pat native <model>`", "`route: <role> native opus`"),
            "empty": ""}
    for name, text in bad.items():
        assert runner_errors(tmp_path, name, text) == [missing], name
    trigger = runner_errors(tmp_path, "trigger", good.replace("this spends", "a run that exits non-zero spends"))
    assert trigger[0] == missing and trigger[1].endswith("names an exit-code trigger")
    for index, line in enumerate(("A nonzero exit code retries.", "On non-zero exit, retry.",
                                  "Retry on exit code non-zero.", "It exits nonzero.", RESUME.replace("-R", "-S"))):
        found = runner_errors(tmp_path, f"exit{index}", f"{good}\n## Notes\n\n{line}\n")
        assert [error.split(" ", 2)[2] for error in found] == ["names an exit-code trigger"], line
    row = "- **Runner unavailable, exit nonzero, or output file missing/empty** — retry ONCE.\n"
    assert runner_errors(tmp_path, "row", f"{good}\n## Row\n\n{row}")[1:] == [
        "the old runner-failure trigger row is still unmarked"]
    assert runner_errors(tmp_path, "row-marked", f"{good}\n## Row\n\n{QUEUE_MARK}\n\n{row}") == []


def test_pat_runner_auth_failure_routes_to_the_native_agent_at_the_same_model():
    # Red today: per-task-review.md retries on "Runner unavailable, exit nonzero" and names no runner rule.
    rel = "work/references/per-task-review.md"
    assert runner_rule_errors(SKILLS / rel, gated_lines()[rel]) == []


def test_stale_heading_scan_rejects_an_archived_or_superseded_section(tmp_path):
    # Fixture test of the scan.
    good = "\n## Result handling\n\n```\n## Archived\n```\n\n<!-- ## Deprecated -->\n"
    assert stale_heading_errors(work(tmp_path, "good", good, {"n.md": "# N\n\n## Archive policy\n"})) == []
    for index, heading in enumerate(("## Archived runner notes", "### Old (Superseded)", "## Do not apply",
                                     "#### Historical", "## Obsolete rows", "## Deprecated")):
        found = stale_heading_errors(work(tmp_path, str(index), "", {"n.md": f"# N\n\n{heading}\n\nText.\n"}))
        assert found == [f"work/references/n.md: {heading}"], heading


def test_no_section_of_work_is_archived_or_superseded():
    # Regression guard (holds today): a rule kept under an archived, superseded or deprecated heading is still
    # unmarked text a reader may apply; drop it or mark it instead.
    assert stale_heading_errors(SKILL) == []


# --- helpers, host paths and compatibility ---

def test_helper_scan_rejects_host_paths_and_unshipped_or_escaping_script_paths(tmp_path):
    # Fixture test of the scan.
    plugin = tmp_path / "plugin"
    (plugin / "scripts").mkdir(parents=True)
    for shipped in ("verification.py", "autopilot.py"):  # autopilot.py: the portable header names it
        (plugin / "scripts" / shipped).write_text("")
    (tmp_path / "outside").mkdir()
    (tmp_path / "outside" / "x.py").write_text("")
    good = ("\n## Verify\n\nRun `python3 ../../scripts/verification.py`; the render_prompt.py helper is prose.\n"
            f"\n## Queue\n\n{QUEUE_MARK}\n\nRun ${{CLAUDE_PLUGIN_ROOT}}/skills/work/scripts/render_prompt.py and "
            "read ~/.claude/x.\n")
    assert helper_errors(write_skill(plugin / "skills", "work", good), plugin) == []
    bad = {"Run `scripts/render_prompt.py`.": ["scripts/render_prompt.py is not a shipped file"],
           "Run `../../scripts/missing.py`.": ["../../scripts/missing.py is not a shipped file"],
           "Run ../../../outside/x.py now.": ["../../../outside/x.py is not a shipped file"],
           "Read ${CLAUDE_PLUGIN_ROOT}/agents/pat.md.": ["names a host path"],
           "Read ${CLAUDE_SKILL_DIR}/references/x.md.": ["names a host path"],
           "Read $HOME/.claude/hooks/x.json.": ["names a host path"],
           "```\npython3 render_prompt.py --out x\n```": ["render_prompt.py is not a shipped file"],
           "Run `bash codex-run.sh -f p`.": ["codex-run.sh is not a shipped file"],
           "Qwen must first run `check_qwen_output.py after`.": ["check_qwen_output.py is not a shipped file"],
           "Run the host's output guard `check_qwen_output.py` now.": ["check_qwen_output.py is not a shipped file"],
           "```\nrender_prompt.py references/tess-prompt.md --out x\n```": ["render_prompt.py is not a shipped file"],
           "Run ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/parse_review.py.": [
               "names a host path", "${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/parse_review.py is not a shipped file"]}
    for index, (text, messages) in enumerate(bad.items()):
        skill = write_skill(plugin / f"skills{index}", "work", f"\n## Plain\n\n{text}\n")
        assert [error.split(": ", 1)[1] for error in helper_errors(skill, plugin)] == messages, text
    ref = write_skill(plugin / "skills-ref", "work", "", {"n.md": "# N\n\n## R\n\nRun `scripts/x.sh`.\n"})
    assert [error.split(":")[0] for error in helper_errors(ref, plugin)] == ["work/references/n.md"]
    bare = tmp_path / "bare"
    found = helper_errors(write_skill(bare / "skills", "work", good), bare)
    assert [error.split(": ", 1)[1] for error in found] == ["../../scripts/autopilot.py is not a shipped file",
                                                            "../../scripts/verification.py is not a shipped file"]


def test_no_unshipped_helper_or_host_path_outside_a_marked_section():
    # Red today: the gated text runs ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/*.py helpers, and work ships no
    # scripts/ directory.
    assert helper_errors(SKILL, PLUGIN) == []


def test_compatibility_scan_rejects_unshipped_environment_and_host_paths():
    # Fixture test of the scan.
    def text(claim: str) -> str:
        return f"---\nname: work\n{claim}description: x\n---\n\nBody with scripts/ and autoclaude.\n"

    assert compatibility_errors(text("compatibility: Python 3 and a host that runs native sub-agents.\n")) == []
    assert compatibility_errors(text("compatibility: Python 3; Bobcat CI works.\n")) == []
    assert compatibility_errors(text("")) == []
    for claim, expected in (
            ("compatibility: Requires Bob personal Claude/autoclaude environment.\n",
             ["autoclaude", "personal claude", "bob", "personal"]),
            ("compatibility: >-\n  Needs the bundled scripts/render_prompt.py helper.\n", ["scripts/"]),
            ("compatibility: Reads ~/.claude/settings and ${CLAUDE_PLUGIN_ROOT}/x.\n",
             ["~/.claude", "${claude_plugin_root}"]),
            ("compatibility: Runs under the autopilot loop wrapper.\n", ["wrapper"])):
        assert compatibility_errors(text(claim)) == expected, claim


def test_compatibility_claims_no_unshipped_environment_or_helper():
    # Red today: the gated frontmatter claims "Bob personal Claude/autoclaude environment".
    assert compatibility_errors((SKILL / "SKILL.md").read_text()) == []
