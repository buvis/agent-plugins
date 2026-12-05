"""Adapted skills: design-solution, review-plan, use-codex, use-sonnet, use-gemini.

Skill-specific rules from design §3 (per-skill table) and §5 (runner auth rule).
The generic header, lifecycle, placeholder and marker scans live in
test_procedures.py; these tests do not skip a gated skill, so they stay red
until the adaptation lands."""

from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path

import pytest
from procedure_checks import (
    CAPABILITIES, CODEX_RUN, HEADING, OLD_GATE_SHA, OLD_GATE_SIZE, ROOT, SKILLS, marked_lines, portable_header,
    skill_files, split_frontmatter, write_skill,
)

# --- adapted skills: design-solution, review-plan, use-codex, use-sonnet, use-gemini ---

FIVE = ["design-solution", "review-plan", "use-codex", "use-sonnet", "use-gemini"]
PLUGIN = SKILLS.parent
GATED_COMMIT = "d2070148ef3f7260ca19591d66518909f4c503aa"
PATH_CHARS = r"[\w./${}~-]"
FILE_TOKEN = re.compile(rf"(?<!{PATH_CHARS}){PATH_CHARS}*[\w-]\.(?:py|sh)\b")
RUNNER_TOKEN = re.compile(rf"(?<!{PATH_CHARS}){PATH_CHARS}*codex-run\.sh\b")
FALLBACK_LINE = "dispatch <n>: codex unavailable, Claude fallback"


def unmarked(skill_dir: Path, only_skill_md: bool = False) -> list[tuple[str, int, str]]:
    return [(name, number, line) for name, path in skill_files(skill_dir)
            if not only_skill_md or name.endswith("/SKILL.md")
            for number, line, markers in marked_lines(path) if not markers]


def helper_errors(skill_dir: Path, plugin_root: Path, bare: bool = False) -> list[str]:
    """Unmarked `.py`/`.sh` names must resolve, from the skill folder, to a file shipped in the plugin.

    bare=False checks only `scripts/` paths; bare=True checks every script name."""
    errors, root = [], plugin_root.resolve()
    for name, number, line in unmarked(skill_dir):
        for token in FILE_TOKEN.findall(line):
            if not bare and "scripts/" not in token:
                continue
            target = (skill_dir / token).resolve()
            if any(char in token for char in "${}~") or not target.is_file() or root not in target.parents:
                errors.append(f"{name}:{number}: {token} is not a shipped file")
    return errors


def section(path: Path, prefix: str) -> str:
    """Text from the heading that starts with `prefix` to the next heading of the same or higher level."""
    lines, fence, start, level = split_frontmatter(path.read_text())[1].splitlines(), False, None, 0
    for index, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            fence = not fence
        elif not fence and (match := HEADING.match(line)):
            if start is None and line.startswith(prefix):
                start, level = index, len(match.group(1))
            elif start is not None and len(match.group(1)) <= level:
                return "\n".join(lines[start:index])
    assert start is not None, f"{path}: no heading starts with {prefix!r}"
    return "\n".join(lines[start:])


def flat(text: str) -> str:
    return " ".join(text.split())


def frontmatter(text: str) -> str:
    offset, _ = split_frontmatter(text)
    return "\n".join(text.splitlines()[:offset])


def test_helper_scan_accepts_shipped_paths_and_rejects_unshipped_or_host_paths(tmp_path):
    plugin = tmp_path / "plugin"
    for shipped in ("scripts/autopilot.py", "skills/use-codex/scripts/codex-run.sh"):
        (plugin / shipped).parent.mkdir(parents=True)
        (plugin / shipped).write_text("")
    (tmp_path / "outside" / "scripts").mkdir(parents=True)
    (tmp_path / "outside" / "scripts" / "x.py").write_text("")
    good = ("\n## Run\n\nRun `../use-codex/scripts/codex-run.sh -f p`, then `scripts/own.sh`.\n"
            "Diagnose with `python3 ../../scripts/autopilot.py --diagnose`; bare codex_hook_doctor.py is prose.\n"
            "\n## Loop\n\n> Requires: `work.queue` (controller-required).\n\n"
            "Run ${CLAUDE_PLUGIN_ROOT}/skills/x/scripts/gone.py and scripts/missing.py.\n")
    accepted = write_skill(plugin / "skills", "x", good)
    (accepted / "scripts").mkdir()
    (accepted / "scripts" / "own.sh").write_text("")
    assert helper_errors(accepted, plugin) == []
    no_controller = tmp_path / "e"
    bare_header = write_skill(no_controller / "skills", "x", "")
    assert helper_errors(bare_header, no_controller) == [
        f"x/SKILL.md:{line_of(bare_header, 'autopilot.py')}: ../../scripts/autopilot.py is not a shipped file"]
    (no_controller / "scripts").mkdir()
    (no_controller / "scripts" / "autopilot.py").write_text("")
    assert helper_errors(no_controller / "skills" / "x", no_controller) == []
    bad = {
        "scripts/missing.py": "Run `scripts/missing.py`.",
        "${CLAUDE_PLUGIN_ROOT}/skills/use-codex/scripts/codex-run.sh":
            "Run ${CLAUDE_PLUGIN_ROOT}/skills/use-codex/scripts/codex-run.sh -f p.",
        "scripts/codex-run.sh": "Cross-skill `scripts/codex-run.sh` from the wrong folder.",
        "../other/scripts/codex-run.sh": "Run ../other/scripts/codex-run.sh now.",
        "../../../outside/scripts/x.py": "Run ../../../outside/scripts/x.py now.",
    }
    for index, (token, text) in enumerate(bad.items()):
        errors = helper_errors(write_skill(plugin / "skills", f"bad{index}", f"\n## Plain\n\n{text}\n"), plugin)
        assert len(errors) == 1 and errors[0].endswith(f": {token} is not a shipped file"), (token, errors)
        assert errors[0].startswith(f"bad{index}/SKILL.md:"), errors
    bare_only = write_skill(no_controller / "skills", "y", "\n## Plain\n\nThe sonnet-run.sh helper.\n")
    assert helper_errors(bare_only, no_controller) == []
    assert helper_errors(bare_only, no_controller, bare=True) == [
        f"y/SKILL.md:{line_of(bare_only, 'sonnet-run.sh')}: sonnet-run.sh is not a shipped file"]


def line_of(skill_dir: Path, needle: str) -> int:
    lines = (skill_dir / "SKILL.md").read_text().splitlines()
    return next(number for number, line in enumerate(lines, 1) if needle in line)


@pytest.mark.parametrize("skill", FIVE)
def test_no_unshipped_helper_path_outside_a_marked_section(skill):
    assert helper_errors(SKILLS / skill, PLUGIN) == []


@pytest.mark.parametrize(("skill", "expected"), [
    ("design-solution", "../use-codex/scripts/codex-run.sh"),
    ("use-codex", "scripts/codex-run.sh"),
])
def test_codex_runner_is_named_relative_to_the_skill_folder(skill, expected):
    assert (SKILLS / skill / expected).resolve() == CODEX_RUN.resolve()
    tokens = [token for _, _, line in unmarked(SKILLS / skill, only_skill_md=True)
              for token in RUNNER_TOKEN.findall(line)]
    assert expected in tokens, tokens
    assert [token for token in tokens if "/" in token and token != expected] == []


def test_design_solution_review_names_the_runner_auth_rule_and_keeps_the_wait_budget():
    review = flat(section(SKILLS / "design-solution" / "SKILL.md", "### 4."))
    for required in ("../use-codex/scripts/codex-run.sh", "classify_runner_result", "next_action",
                     "route_unavailable", FALLBACK_LINE):
        assert required in review, required
    assert re.search(r"(?<!\d)570(?!\d)", review), "the 570 s foreground wait budget is gone"
    assert "exits non-zero" not in review, "the old exit-code trigger list is still in section 4"


def test_design_solution_names_await_reviewer_outputs_only_in_marked_sections():
    named = [(name, number) for name, number, line in unmarked(SKILLS / "design-solution")
             if "await_reviewer_outputs" in line]
    assert named == []


def test_review_plan_changes_only_the_header_and_compatibility():
    old = subprocess.run(["git", "-C", str(ROOT), "show", f"{GATED_COMMIT}:plugins/autopilot/skills/review-plan/SKILL.md"],
                         capture_output=True, check=True, timeout=60).stdout
    old_end = old.index(b"\n---\n", 4) + len(b"\n---\n")
    assert hashlib.sha256(old[old_end:old_end + OLD_GATE_SIZE]).hexdigest() == OLD_GATE_SHA
    new = (SKILLS / "review-plan" / "SKILL.md").read_bytes()
    new_end = new.index(b"\n---\n", 4) + len(b"\n---\n")
    header = portable_header("review-plan").encode()
    assert new[new_end:new_end + len(header)] == header
    assert new[new_end + len(header):] == old[old_end + OLD_GATE_SIZE:]
    keep = [line for line in frontmatter(new.decode()).splitlines() if not line.startswith("compatibility:")]
    assert keep == frontmatter(old.decode()).splitlines()


def test_use_codex_hook_doctor_runs_diagnose_and_states_repair_is_not_ported():
    body = split_frontmatter((SKILLS / "use-codex" / "SKILL.md").read_text())[1]
    sections = re.split(r"\n(?=#{1,6}\s)", body)
    assert any("../../scripts/autopilot.py" in part and "--diagnose" in part for part in sections)
    assert any("repair" in part and "00107" in part for part in sections)
    assert [line for _, _, line in unmarked(SKILLS / "use-codex")
            if re.search(r"codex_hook_doctor\.py\s+(?:check|repair)\b", line)] == []
    assert (PLUGIN / "scripts" / "autopilot.py").is_file()


@pytest.mark.parametrize(("skill", "other"), [("use-sonnet", "use-gemini"), ("use-gemini", "use-sonnet")])
def test_unavailable_runner_skill_names_the_native_fallback_and_marks_its_runner(skill, other):
    command = next(entry for entry in CAPABILITIES if entry["id"] == f"{skill}.run")
    assert (command["availability"], command["fallback"]) == ("unavailable", "native-agent-same-model")
    body = split_frontmatter((SKILLS / skill / "SKILL.md").read_text())[1]
    after_header = flat(body.replace(portable_header(skill), "", 1))
    assert command["fallback"] in after_header
    assert re.search(r"route: \S+ native \S+", after_header), "no recorded native route"
    assert f"> Requires: `{skill}.run` (unavailable)." in body.splitlines()
    markers = {marker for _, path in skill_files(SKILLS / skill)
               for _, _, found in marked_lines(path) for marker in found}
    assert (f"{skill}.run", "unavailable") in markers
    assert [marker for marker in markers if marker[0] == f"{other}.run"] == []
    assert helper_errors(SKILLS / skill, PLUGIN, bare=True) == []


@pytest.mark.parametrize("skill", FIVE)
def test_compatibility_claims_no_unshipped_helper_or_host_path(skill):
    front = frontmatter((SKILLS / skill / "SKILL.md").read_text())
    claims = [line for line in front.splitlines() if line.startswith("compatibility:")]
    assert len(claims) <= 1
    for claim in claims:
        for host in ("${CLAUDE_PLUGIN_ROOT}", "${CLAUDE_SKILL_DIR}", "~/.claude"):
            assert host not in claim, host
        for token in re.findall(rf"{PATH_CHARS}*scripts/{PATH_CHARS}*", claim):
            assert token.rstrip(".,;:") in ("scripts/codex-run.sh", "../use-codex/scripts/codex-run.sh"), token
