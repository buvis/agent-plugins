"""PRD exit gate (AP00015 task 17), split from test_procedures.py for size: no_plugin_supervisor (no packaged
script spawns `claude -p` in a loop or writes state.json; every schedule command is ovcaq-required), the README
`## Skill command capabilities` section and the CHANGELOG [Unreleased] entries the task contract names."""

from __future__ import annotations

import ast
import copy
import re
from pathlib import Path

import pytest
from procedure_checks import CAPABILITIES, ROOT, SKILLS

PACKAGE = ROOT / "plugins" / "autopilot"
README = PACKAGE / "README.md"
CHANGELOG = PACKAGE / "CHANGELOG.md"

# --- no_plugin_supervisor: source scan of every packaged script ------------------------------

CLAUDE_PRINT = re.compile(r"""(?<![\w-])claude(?![\w-])[^\n;|&)\]]*?[\s'",](?:-p|--print)(?![\w-])""")
STATE_FILE = re.compile(r"(?<![\w.-])state\.json(?![\w.-])")
WRITE_CALLS = frozenset({"write_text", "write_bytes", "open", "replace", "rename", "copy", "copyfile", "move",
                         "touch"})
LOOPS = (ast.For, ast.AsyncFor, ast.While, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
SHELL_LOOP_OPEN = re.compile(r"^\s*(?:while|until|for)\b")
SHELL_LOOP_CLOSE = re.compile(r"(?:^|[;\s])done\b")
SHELL_STATE_WRITE = re.compile(
    r"""(?:>>?|\btee\b|\btouch\b)[^;|&\n]*?(?<![\w.-])state\.json(?![\w.-])"""
    r"""|\b(?:mv|cp)\b[^;|&\n]*\s['"]?[^\s;|&'"]*(?<![\w.-])state\.json['"]?\s*(?:$|[;|&])""")
SHELL_ASSIGN = re.compile(r"^\s*(?:export\s+|local\s+)?([A-Za-z_]\w*)=\S*?(?<![\w.-])state\.json(?![\w.-])")


def packaged_scripts() -> list[Path]:
    candidates = [*(PACKAGE / "scripts").rglob("*"), *SKILLS.glob("*/scripts/**/*")]
    return sorted(path for path in candidates if path.is_file() and (
        path.suffix in (".py", ".sh") or path.read_bytes().startswith(b"#!")))


def is_python(path: Path) -> bool:
    first = path.read_text().split("\n", 1)[0]
    return path.suffix == ".py" or (first.startswith("#!") and "python" in first)


def writes_state(call: ast.Call, names: set[str]) -> bool:
    func = call.func
    name = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ""
    if name not in WRITE_CALLS:
        return False
    if not (STATE_FILE.search(ast.unparse(call))
            or any(isinstance(node, ast.Name) and node.id in names for node in ast.walk(call))):
        return False
    if name != "open":
        return True
    position = 0 if isinstance(func, ast.Attribute) else 1
    mode = next((kw.value for kw in call.keywords if kw.arg == "mode"),
                call.args[position] if len(call.args) > position else None)
    return isinstance(mode, ast.Constant) and bool(set(str(mode.value)) & set("wax+"))


def python_offenses(rel: str, text: str) -> list[str]:
    tree = ast.parse(text)
    names = {target.id for node in ast.walk(tree) if isinstance(node, (ast.Assign, ast.AnnAssign))
             and node.value is not None and STATE_FILE.search(ast.unparse(node.value))
             for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
             if isinstance(target, ast.Name)}
    found = []
    for node in ast.walk(tree):
        if isinstance(node, LOOPS) and CLAUDE_PRINT.search(ast.unparse(node)):
            found.append(f"{rel}:{node.lineno}: spawns claude -p in a loop")
        if isinstance(node, ast.Call) and writes_state(node, names):
            found.append(f"{rel}:{node.lineno}: writes state.json")
    return found


def shell_offenses(rel: str, text: str) -> list[str]:
    found, depth, names = [], 0, set()
    for number, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        for name in names:
            line = re.sub(rf"\$\{{{name}\}}|\${name}(?!\w)", "state.json", line)
        if assigned := SHELL_ASSIGN.match(line):
            names.add(assigned[1])
        depth += bool(SHELL_LOOP_OPEN.match(line))
        if depth and CLAUDE_PRINT.search(line):
            found.append(f"{rel}:{number}: spawns claude -p in a loop")
        if SHELL_STATE_WRITE.search(line):
            found.append(f"{rel}:{number}: writes state.json")
        if SHELL_LOOP_CLOSE.search(line):
            depth = max(0, depth - 1)
    return found


def supervisor_offenses(paths: list[Path], root: Path) -> list[str]:
    found = []
    for path in paths:
        rel = path.relative_to(root).as_posix()
        text = path.read_text()
        found += python_offenses(rel, text) if is_python(path) else shell_offenses(rel, text)
    return sorted(set(found))


def schedule_errors(commands: list[dict]) -> list[str]:
    return [f"{command['id']}: mutates schedule but is {command['availability']}" for command in commands
            if "schedule" in command["mutates"] and command["availability"] != "ovcaq-required"]


def test_no_packaged_script_spawns_claude_in_a_loop_or_writes_state_json():
    scripts = packaged_scripts()
    names = {path.relative_to(PACKAGE).as_posix() for path in scripts}
    assert {"scripts/autopilot.py", "scripts/integrations.py", "scripts/reports.py",
            "skills/use-codex/scripts/codex-run.sh"} <= names
    assert supervisor_offenses(scripts, PACKAGE) == []


SUPERVISOR_FIXTURES = {
    "loop.py": "import subprocess\n\n\ndef run(prds):\n    for prd in prds:\n"
               "        subprocess.run([\"claude\", \"-p\", prd])\n",
    "comprehension.py": "import subprocess\n\nruns = [subprocess.run(['claude', '--model', 'opus', '-p', x])"
                        " for x in 'ab']\n",
    "writer.py": "from pathlib import Path\n\nSTATE = Path('docs') / 'state.json'\nSTATE.write_text('{}')\n"
                 "open('autopilot/state.json', 'a').close()\n",
    "loop.sh": "#!/bin/bash\nwhile true; do\n  claude --model opus -p \"next task\"\ndone\n",
    "write.sh": "#!/bin/bash\nSTATE=docs/state.json\necho '{}' > \"$STATE\"\ncp /tmp/new docs/state.json\n",
    "once.py": "import subprocess\n\nsubprocess.run(['claude', '-p', 'one'])\nfor x in 'ab':\n"
               "    subprocess.run(['copilot', '-p', x])\n    subprocess.run(['claude-code', '-p', x])\n",
    "reader.py": "import json\nfrom pathlib import Path\n\njson.loads(Path('state.json').read_text())\n"
                 "open('docs/state.json').close()\nopen('docs/state.json', mode='r').close()\n"
                 "Path('review-state.json').write_text('{}')\nPath('state.json.bak').write_text('{}')\n",
    "read.sh": "#!/bin/bash\njq . docs/state.json 2>/dev/null\necho x > review-state.json\n"
               "cp docs/state.json /tmp/copy\nclaude -p \"once\"\nfor f in a b; do codex exec -p \"$f\"; done\n"
               "# while true; do claude -p x; done\n",
}


def test_supervisor_scan_names_each_forbidden_script_and_line(tmp_path):
    root = tmp_path / "plugin"
    (root / "scripts").mkdir(parents=True)
    for name, text in SUPERVISOR_FIXTURES.items():
        (root / "scripts" / name).write_text(text)
    paths = sorted((root / "scripts").iterdir())
    assert supervisor_offenses(paths, root) == [
        "scripts/comprehension.py:3: spawns claude -p in a loop",
        "scripts/loop.py:5: spawns claude -p in a loop",
        "scripts/loop.sh:3: spawns claude -p in a loop",
        "scripts/write.sh:3: writes state.json",
        "scripts/write.sh:4: writes state.json",
        "scripts/writer.py:4: writes state.json",
        "scripts/writer.py:5: writes state.json",
    ]
    clean = [path for path in paths if path.name in ("once.py", "reader.py", "read.sh")]
    assert supervisor_offenses(clean, root) == []
    assert supervisor_offenses([], root) == []


def test_supervisor_scan_surfaces_an_unparsable_python_script(tmp_path):
    broken = tmp_path / "broken.py"
    broken.write_text("for prd in prds\n    run(['claude', '-p', prd])\n")
    with pytest.raises(SyntaxError):
        supervisor_offenses([broken], tmp_path)


def test_every_schedule_command_is_ovcaq_required():
    assert sorted(c["id"] for c in CAPABILITIES if "schedule" in c["mutates"]) == [
        "run-autopilot.loop", "run-autopilot.wave"]
    assert schedule_errors(CAPABILITIES) == []
    assert schedule_errors([]) == []
    loop = next(copy.deepcopy(c) for c in CAPABILITIES if c["id"] == "run-autopilot.loop")
    record = next(copy.deepcopy(c) for c in CAPABILITIES if c["id"] == "fast-track.record")
    moved = {**loop, "availability": "controller-required"}
    local = {**record, "id": "fast-track.schedule-card", "availability": "local", "mutates": ["records", "schedule"]}
    assert schedule_errors([moved, record, local]) == [
        "run-autopilot.loop: mutates schedule but is controller-required",
        "fast-track.schedule-card: mutates schedule but is local"]


# --- README: one `## Skill command capabilities` section (design §13) --------------------------

SECTION_HEADING = re.compile(r"^## Skill command capabilities[ \t]*$", re.MULTILINE)
AVAILABILITY = re.compile(r"(?<![\w-])(local|controller-required|ovcaq-required|unavailable)(?![\w-])")
HISTORICAL = ("<!-- Historical source body begins. -->", "<!-- Historical source body ends. -->")


def readme_capability_errors(text: str, commands: list[dict]) -> list[str]:
    """Each command id on exactly one line of the section, that line naming its availability and no other."""
    headings = list(SECTION_HEADING.finditer(text))
    if len(headings) != 1:
        return [f"{len(headings)} '## Skill command capabilities' sections"]
    end = re.compile(r"^#{1,2}\s", re.MULTILINE).search(text, headings[0].end())
    lines = text[headings[0].end():end.start() if end else len(text)].splitlines()
    skills = "|".join(sorted({re.escape(command["skill"]) for command in commands}))
    token = re.compile(rf"(?<![\w.-])((?:{skills})\.[a-z][a-z-]*)(?![\w-])") if skills else None
    availability = {command["id"]: command["availability"] for command in commands}
    named = [(name, line) for line in lines for name in (token.findall(line) if token else [])]
    errors = [f"{name}: not in capabilities.json" for name, _ in named if name not in availability]
    for command_id, expected in availability.items():
        rows = [line for name, line in named if name == command_id]
        if len(rows) != 1:
            errors.append(f"{command_id}: listed {len(rows)} times")
        elif set(AVAILABILITY.findall(rows[0])) != {expected}:
            errors.append(f"{command_id}: availability {sorted(set(AVAILABILITY.findall(rows[0])))} != {expected}")
    return errors


def test_readme_lists_every_command_once_with_its_availability():
    text = README.read_text()
    assert readme_capability_errors(text, CAPABILITIES) == []
    assert [text.count(marker) for marker in HISTORICAL] == [11, 11]


def test_readme_capability_check_rejects_each_wrong_listing():
    pair = [{"id": "work.task", "skill": "work", "availability": "local"},
            {"id": "work.queue", "skill": "work", "availability": "controller-required"}]
    good = "# p\n\n## Skill command capabilities\n\n| `work.task` | local |\n| `work.queue` | controller-required |\n"
    assert readme_capability_errors(good + "\n## Next\n\nwork.taskx stays out of scope\n", pair) == []
    assert readme_capability_errors("# p\n", []) == ["0 '## Skill command capabilities' sections"]
    assert readme_capability_errors(good + good[4:], pair) == ["2 '## Skill command capabilities' sections"]
    swapped = good.replace("| local |", "| controller-required |")
    assert readme_capability_errors(swapped, pair) == [
        "work.task: availability ['controller-required'] != local"]
    both = good.replace("| local |", "| local, not ovcaq-required |")
    assert readme_capability_errors(both, pair) == [
        "work.task: availability ['local', 'ovcaq-required'] != local"]
    assert readme_capability_errors(good + "| `work.task` | local |\n", pair) == ["work.task: listed 2 times"]
    assert readme_capability_errors(good.replace("| `work.queue` | controller-required |\n", ""), pair) == [
        "work.queue: listed 0 times"]
    assert readme_capability_errors(good + "| `work.taskx` | local |\n", pair) == [
        "work.taskx: not in capabilities.json"]


# --- CHANGELOG [Unreleased]: contract bullets, matched by needles robust to wording --------------

ADDED = {
    "capabilities.json": (r"capabilities\.json",),
    "integrations": (r"optional integration", r"same model"),
    "reports": (r"UTF-8", r"blind"),
    "codex runner": (r"AUTOPILOT_CODEX_TIMEOUT", r"sandbox"),
}
FIXED = {
    "replan floor": (r"replan", r"65,?000"),
    "00086 review-fanout": (r"review-fanout",),
    "00086 read by reference": (r"rendered prompt file|by reference",),
    "00086 refusal retry": (r"cannot verify", r"inlined prompt"),
    "00086 sandbox preflight": (r"sandbox", r"\bexit(?:s|s with)? 3\b", r"\bexit(?:s|s with)? 4\b"),
}


def unreleased_bullets(text: str) -> dict[str, list[str]]:
    start = text.index("## [Unreleased]")
    end = re.compile(r"^## ", re.MULTILINE).search(text, start + 1)
    parts = re.split(r"^### (.+)$", text[start:end.start() if end else len(text)], flags=re.MULTILINE)
    bullets: dict[str, list[str]] = {}
    for i in range(1, len(parts), 2):  # [Unreleased] may repeat a heading; each one adds its bullets
        bullets.setdefault(parts[i].strip(), []).extend(re.split(r"^- ", parts[i + 1], flags=re.MULTILINE)[1:])
    return bullets


def changelog_missing(text: str, commands: list[dict]) -> list[str]:
    bullets = unreleased_bullets(text)

    def has(section: list[str], needles: tuple[str, ...]) -> bool:
        return any(all(re.search(needle, bullet, re.IGNORECASE) for needle in needles) for bullet in section)

    added, fixed = bullets.get("Added", []), bullets.get("Fixed", [])
    missing = [f"Added: {label}" for label, needles in ADDED.items() if not has(added, needles)]
    missing += [f"Fixed: {label}" for label, needles in FIXED.items() if not has(fixed, needles)]
    local = sorted({command["skill"] for command in commands if command["availability"] == "local"})
    return missing + [f"local skill: {skill}" for skill in local
                      if not has(added + fixed, (re.escape(f"`{skill}`"), r"plain host"))]


def test_changelog_unreleased_holds_the_contract_bullets():
    assert changelog_missing(CHANGELOG.read_text(), CAPABILITIES) == []


def test_changelog_check_reads_only_the_unreleased_section_it_names():
    commands = [{"skill": "work", "availability": "local"}, {"skill": "use-sonnet", "availability": "unavailable"}]
    added = ("- Add capabilities.json.\n- An optional integration falls back to the same model.\n"
             "- Split by UTF-8 bytes; blind inputs.\n- Runner obeys AUTOPILOT_CODEX_TIMEOUT and the sandbox.\n"
             "- The `work` skill runs in a plain host.\n")
    fixed = ("- Replan floor 65,000.\n- Calls review-fanout.\n- Reads the rendered prompt file.\n"
             "- A cannot verify refusal goes to the inlined prompt retry.\n")
    sandbox = "- A failed sandbox probe exits 3; a sandbox marker exits 4.\n"
    old = "\n## [0.1.0]\n\n### Fixed\n\n"
    complete = f"# Changelog\n\n## [Unreleased]\n\n### Added\n\n{added}\n### Fixed\n\n{fixed}{sandbox}{old}"
    assert changelog_missing(complete, commands) == []
    in_added = f"# C\n\n## [Unreleased]\n\n### Added\n\n{added}{sandbox}\n### Fixed\n\n{fixed}{old}"
    in_old = f"# C\n\n## [Unreleased]\n\n### Added\n\n{added}\n### Fixed\n\n{fixed}{old}{sandbox}"
    assert changelog_missing(in_added, commands) == ["Fixed: 00086 sandbox preflight"]
    assert changelog_missing(in_old, commands) == ["Fixed: 00086 sandbox preflight"]
    repeated = in_added.replace(old, f"\n### Changed\n\n- Other.\n\n### Fixed\n\n{sandbox}{old}")
    assert changelog_missing(repeated, commands) == []
    split = complete.replace("- The `work` skill runs in a plain host.\n", "- The `work` skill.\n- In a plain host.\n")
    assert changelog_missing(split, commands) == ["local skill: work"]
    near = complete.replace("`work` skill", "`work-ish` skill")
    assert changelog_missing(near, commands) == ["local skill: work"]
    with pytest.raises(ValueError):
        changelog_missing("# Changelog\n\n## [0.1.0]\n", commands)
