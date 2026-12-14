"""PRD exit gate (AP00015 task 17), split from test_procedures.py for size: no_plugin_supervisor (no packaged
script spawns `claude -p` in a loop or writes state.json; every schedule command is ovcaq-required), the README
`## Skill command capabilities` section and the CHANGELOG [Unreleased] entries the task contract names."""

from __future__ import annotations

import ast
import copy
import hashlib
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
COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.DOTALL)
FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,}).*?(?:^[ \t]*\1[ \t]*$|\Z)", re.DOTALL | re.MULTILINE)
# A non-local row must not say it runs here; no other line of the section may say every command runs.
LOCAL_CLAIM = re.compile(r"\b(?:runs?|works?|executes?)\b[^|.;]*?\b(?:here|locally|in (?:a|any|every|the) plain host)\b"
                         r"|\blocal[- ]run\b|\bruns fully\b", re.IGNORECASE)
BLANKET = re.compile(r"\b(?:every|all|any)\b(?:(?!\blocal\b)[^|.;:])*?\bcommands?\b(?:(?!\blocal\b)[^|.;:])*?"
                     r"\b(?:runs?|works?|executes?|available|current)\b|\badvisory\b", re.IGNORECASE)
# Design §13: outside the new section only the gating sentence at README.md:3 and the pin text change.
GATE_PREFIX = ("**Current package: gated foundation, version 0.10.0.** No host execution, host support, "
               "certification, or publication is claimed. Every quoted block below is historical documentation "
               "from pinned source revision `7e17947b948375ac43c2ea6aacf4a2ec3a25d42a`; its commands and runtime "
               "claims are unavailable in this package. Do not execute those examples. ")
PIN = re.compile(r"^[0-9a-f]{64}  plugins/autopilot/contracts/controller-v1\.json$", re.MULTILINE)
# surface_digest at 5eb0de9 was 7762f98c...; PRD 00020 then rewrote "Implemented operations" (20 to 23 operations).
README_SURFACE_SHA = "b245c890bc9d15a96f1ad9a5103fe8c380366bca79e2d36e0406e618b9203b11"
HISTORICAL_BODIES = (  # short_digest of each Historical source body at 5eb0de9, in file order
    "ee9330b07f77e268", "0cf4974ebe59e638", "106ab023f6fcd038", "eb5703c2ca0874e0", "567ead90cd5b2902",
    "04dff318e35d50bc", "da6b8058eb85363c", "f711293e2d37a05c", "7539e8f3cae7ac80", "45d8e6a09eafb914",
    "24910d123bfe10cc")


def short_digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def section_span(text: str, heading: re.Match) -> tuple[int, int]:
    end = re.compile(r"^#{1,2}\s", re.MULTILINE).search(text, heading.end())
    return heading.start(), end.start() if end else len(text)


def row_errors(command_id: str, expected: str, row: str) -> list[str]:
    """A row is `| \\`id\\` | availability | notes... |`; a non-local row's notes never claim it runs here."""
    cells = [cell.strip() for cell in row.strip()[1:-1].split("|")] if re.fullmatch(r"\s*\|.*\|\s*", row) else []
    if cells[:2] != [f"`{command_id}`", expected]:
        return [f"{command_id}: not a '| `{command_id}` | {expected} |' table row"]
    if expected != "local" and LOCAL_CLAIM.search(" | ".join(cells[2:])):
        return [f"{command_id}: {expected} row claims it runs here"]
    return []


def readme_capability_errors(text: str, commands: list[dict]) -> list[str]:
    """Each command id on exactly one visible line of the section: a table row naming its availability only."""
    headings = list(SECTION_HEADING.finditer(text))
    if len(headings) != 1:
        return [f"{len(headings)} '## Skill command capabilities' sections"]
    _, end = section_span(text, headings[0])
    lines = FENCE.sub("", COMMENT.sub("", text[headings[0].end():end])).splitlines()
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
        else:
            errors += row_errors(command_id, expected, rows[0])
    id_rows = {line for name, line in named if name in availability}
    return errors + [f"blanket claim: {line.strip()}" for line in lines
                     if line not in id_rows and BLANKET.search(line)]


def surface_digest(text: str) -> str:
    """The README without the section, with line 3 and the contract pin blanked and blank runs collapsed."""
    heading = SECTION_HEADING.search(text)
    if heading:
        start, end = section_span(text, heading)
        text = text[:start] + text[end:]
    lines = text.split("\n")
    lines[2:3] = ["<gating sentence>"]
    body = re.sub(r"\n{3,}", "\n\n", PIN.sub("<pin>", "\n".join(lines))).rstrip("\n")
    return hashlib.sha256(body.encode()).hexdigest()


def readme_surface_errors(text: str, prefix: str, surface_sha: str, bodies: tuple[str, ...]) -> list[str]:
    errors = []
    gate = text.split("\n")[2] if text.count("\n") >= 2 else ""
    sentence = gate[len(prefix):]
    if not gate.startswith(prefix):
        errors.append("line 3 changed outside its gating sentence")
    elif "Skill command capabilities" not in sentence or BLANKET.search(sentence):
        errors.append(f"line 3 gating sentence does not defer to the section: {sentence}")
    heading = SECTION_HEADING.search(text)
    if heading and text.count(HISTORICAL[0], 0, heading.start()) != text.count(HISTORICAL[1], 0, heading.start()):
        errors.append("the section sits inside a Historical source body")
    pattern = rf"{re.escape(HISTORICAL[0])}(.*?){re.escape(HISTORICAL[1])}"
    found = [short_digest(body) for body in re.findall(pattern, text, re.DOTALL)]
    if len(found) != len(bodies):
        errors.append(f"{len(found)} Historical source bodies, not {len(bodies)}")
    errors += [f"Historical source body {number} changed"
               for number, (got, want) in enumerate(zip(found, bodies), 1) if got != want]
    if surface_digest(text) != surface_sha:
        errors.append("README changed outside the section, the line 3 gating sentence and the contract pin")
    return errors


def test_readme_lists_every_command_once_with_its_availability():
    text = README.read_text()
    assert readme_capability_errors(text, CAPABILITIES) == []
    assert [text.count(marker) for marker in HISTORICAL] == [11, 11]
    assert len(HISTORICAL_BODIES) == 11
    assert readme_surface_errors(text, GATE_PREFIX, README_SURFACE_SHA, HISTORICAL_BODIES) == []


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


def test_readme_capability_check_ignores_hidden_rows_and_rejects_local_claims():
    pair = [{"id": "work.task", "skill": "work", "availability": "local"},
            {"id": "work.queue", "skill": "work", "availability": "controller-required"}]
    head = "# p\n\n## Skill command capabilities\n\n"
    rows = "| `work.task` | local | runs here |\n| `work.queue` | controller-required | refuses here |\n"
    assert readme_capability_errors(head + rows, pair) == []
    zero = ["work.task: listed 0 times", "work.queue: listed 0 times"]
    assert readme_capability_errors(f"{head}Not written yet.\n\n<!--\n{rows}-->\n", pair) == zero
    assert readme_capability_errors(f"{head}<!-- {rows}", pair) == zero
    assert readme_capability_errors(f"{head}```text\n{rows}```\n", pair) == zero
    assert readme_capability_errors(f"{head}~~~~\n{rows}", pair) == zero
    claim = ["work.queue: controller-required row claims it runs here"]
    for note in ("also runs fully here", "works in any plain host", "executes locally", "local-run"):
        assert readme_capability_errors(head + rows.replace("refuses here", note), pair) == claim
    refuses = rows.replace("refuses here", "refuses in a plain host; run it under the controller")
    assert readme_capability_errors(head + refuses, pair) == []
    shape = ["work.task: not a '| `work.task` | local |' table row"]
    prose = rows.replace("| `work.task` | local | runs here |", "The `work.task` command is local.")
    assert readme_capability_errors(head + prose, pair) == shape
    assert readme_capability_errors(head + rows.replace("| `work.task` | local |", "| local | `work.task` |"),
                                    pair) == shape
    assert readme_capability_errors(head + rows.replace("| `work.task` |", "| work.task |"), pair) == shape
    for intro in ("The availability column is advisory only.", "Every command below runs in a plain host.",
                  "All skill commands are now available here."):
        assert readme_capability_errors(f"{head}{intro}\n\n{rows}", pair) == [f"blanket claim: {intro}"]
    scoped = "Every command marked local runs in a plain host; all others refuse."
    assert readme_capability_errors(f"{head}{scoped}\n\n{rows}", pair) == []


def test_readme_surface_check_allows_only_the_section_the_gating_sentence_and_the_pin():
    prefix = "**Current package: gated.** No host execution. "
    body, pin = "\n> old text\n> \n", "a" * 64 + "  plugins/autopilot/contracts/controller-v1.json"
    base = (f"# p\n\n{prefix}Only the facade is current.\n\n## Old\n\n{HISTORICAL[0]}{body}{HISTORICAL[1]}\n\n"
            f"## Bundle\n\n```text\n{pin}\n```\n")
    sha, bodies = surface_digest(base), (short_digest(body),)
    section = "## Skill command capabilities\n\n| `work.task` | local |\n\n"
    gated = base.replace("Only the facade is", "Only the facade and the local Skill command capabilities rows are")
    good = gated.replace("## Bundle", section + "## Bundle").replace("a" * 64, "b" * 64)
    assert readme_surface_errors(good, prefix, sha, bodies) == []
    assert readme_surface_errors(gated + "\n" + section, prefix, sha, bodies) == []
    assert readme_surface_errors(base, prefix, sha, bodies) == [
        "line 3 gating sentence does not defer to the section: Only the facade is current."]
    lie = "Every skill command now runs in any plain host; see Skill command capabilities."
    assert readme_surface_errors(good.replace(gated.split("\n")[2][len(prefix):], lie), prefix, sha, bodies) == [
        f"line 3 gating sentence does not defer to the section: {lie}"]
    assert readme_surface_errors(good.replace("No host execution.", "Hosts run."), prefix, sha, bodies) == [
        "line 3 changed outside its gating sentence"]
    outside = "README changed outside the section, the line 3 gating sentence and the contract pin"
    inside = gated.replace(f"{HISTORICAL[0]}\n", f"{HISTORICAL[0]}\n{section}")
    assert readme_surface_errors(inside, prefix, sha, bodies) == [
        "the section sits inside a Historical source body", "Historical source body 1 changed", outside]
    assert readme_surface_errors(good.replace("> old text", "> new text"), prefix, sha, bodies) == [
        "Historical source body 1 changed", outside]
    assert readme_surface_errors(good.replace(f"{HISTORICAL[0]}{body}{HISTORICAL[1]}", ""), prefix, sha,
                                 bodies) == ["0 Historical source bodies, not 1", outside]
    assert readme_surface_errors(good.replace("## Bundle", "## Bundles"), prefix, sha, bodies) == [outside]


# --- CHANGELOG [Unreleased]: contract bullets, matched by needles robust to wording --------------

ADDED = {
    "capabilities.json": (r"capabilities\.json",),
    "integrations": (r"integrations helper", r"optional integration", r"same model"),
    "reports": (r"reports helper", r"UTF-8", r"blind"),
    "codex runner": (r"AUTOPILOT_CODEX_TIMEOUT", r"sandbox"),
}
FLOOR_65 = r"\bfloor (?:of |at |to )?65,?000\b|\b65,?000 (?:tokens? )?(?:as (?:the|a) )?floor\b"
EXIT_3 = r"\bexit\w*(?: with| code)? 3\b[^.;]*?\bcannot start\b"  # exit 3 when the nested sandbox cannot start
EXIT_4 = r"\bexit\w*(?: with| code)? 4\b[^.;]*?\bsandbox_apply\b"  # exit 4 when the output shows sandbox_apply
FIXED = {
    "replan floor": (r"replan", r"65,?000", FLOOR_65),
    "00086 review-fanout": (r"review-fanout",),
    "00086 read by reference": (r"rendered prompt file|by reference",),
    "00086 refusal retry": (r"cannot verify", r"inlined prompt"),
    "00086 sandbox preflight": (r"sandbox", r"\bexit(?:s|s with)? 3\b", r"\bexit(?:s|s with)? 4\b", EXIT_3, EXIT_4),
}
FIXED_DENY = {  # a bullet with these words states the opposite fix
    "replan floor": r"\bfloor (?:of |at |to )?40,?000\b|\b40,?000 (?:tokens? )?(?:as (?:the|a) )?floor\b",
    "00086 sandbox preflight": r"\bignor(?:e|es|ed|ing)\b|\bremoved?\b|\bno longer refuses\b|\balways runs\b"
                               r"|\bruns? unsandboxed\b",
}
SCRIPT_PATH = re.compile(r"(?:^|[\s`(])(?:scripts|skills/[^/\s]+/scripts)/[\w.-]+\.(?:py|sh)")
# short_digest of every [Unreleased] bullet at 5eb0de9 except the two naming a script path (SCRIPT_PATH).
KEPT_BULLETS = (
    "380bed492229e26b", "24c540e41ac3b497", "6e1fa725e09eebd5", "c62db6dcfcc57b48", "d161b5821d98c35d",
    "808b64b3286c4864", "db6111a7988b4780", "b55b8108e33ed603", "b4716007f4c2dd71", "ecc31a1c35d73601",
    "b8b8fdb6ca722f1f", "7c10e7c449bc3235", "68aa7bb2c74718c8", "0264fd4109296ded", "84f97c5b9476f6e7",
    "c3dad51e2b2edee0", "507a757937c0600d", "d698194882660646", "bc52b4e98af12d1b", "e2fe87b68be812ed",
    "5a5872ae6462885a", "7fb67b4499a00194", "508fef1dd4f67681", "9c7132dd3d56f9d4", "75a5d263432c47ab",
    "151e74b52fffc70d", "10998b853119490e", "e1fd82f1792a9515", "47b1099a42c4ca4a", "af5519e8035906b8",
    "1e55a59bf7f7f022", "18e414027ed32494", "cdf7873ffe6e44c9", "2994f1c23cfeb82a", "50efb120037b791b",
    "2d85d2e88518f929", "a906d009f302a67a", "1c45fa87f0bab1b5", "f1dfc8a7a4f97a63", "542fc5b174033caa",
    "1d6eb04d1bbb314e", "1c1849afe36605e7", "89743a8cb7ea2e28", "7b7138ac4b191ab2", "f48f19c02dc2cb70",
    "070b1a8819297483", "fc433a1a6de1990a", "e5cfbf2c8e389152", "cc5181cb766328ac", "3d36f0b829f90bf5",
    "9f63674f88222141", "7941a0a70f7fb485", "a95b96e74803702b", "e1dd1517e0eb0e18", "93dc5d30d9be78ea",
    "bee2bb40f03310af", "e9cb0fd97c60d0fb", "37c6c053084d384b", "e5a3beb033a308e6", "557bd6425df6be2a",
    "6fa92fbea3895823", "5dba4f808d2de63b", "b70f949ba27b54e6", "a74a06a3d963d80e", "f8454cd985e28314",
    "c0a628a87ce441c8", "82897f5e6763b018", "1003f22f6b763dc7", "8859197925d83063", "0b2683db474bb6dc",
    "09406fd05cd18395", "96903ff50947fe0b", "624ae31e8482fa8a", "0b0fb7ab70550a4a", "f8a2d3afc778e0a4",
    "2c1edc4ae2cba982", "9c30e8ef42fd26dd", "70c3e56f655f2996", "f5f4757a39a27ad8", "470141784c314bf2",
    "a189f2953ea26a6f", "0726378b109a4fc5", "0b66eb5fbaf10148", "b00926600640c102", "3e47b3d2208eea9b",
    "7fe5c939cf82efb4", "8e0a8465a8f799e8", "099b8a5f89cb2acf", "4636e4eba75310e0", "134a76ae0ab51565",
    "96e82cb3c62af2ea", "ae4e064c66904373", "3e05189a4e68e8da", "75280a6e35a18fb9", "eb44f8827a9fed8c",
    "c1c3249089194b9e", "48b1f961501aed84", "ddcec7076664a2d0", "f7abc61a378332d2", "ef39959bce7518a1",
    "9401c785a28c9962", "0db7fac12313db19", "e47b74ec787e83d3", "9e058a9b2b4b96ba")


def unreleased_bullets(text: str) -> dict[str, list[str]]:
    start = text.index("## [Unreleased]")
    end = re.compile(r"^## ", re.MULTILINE).search(text, start + 1)
    section = COMMENT.sub("", text[start:end.start() if end else len(text)])
    parts = re.split(r"^### (.+)$", section, flags=re.MULTILINE)
    bullets: dict[str, list[str]] = {}
    for i in range(1, len(parts), 2):  # [Unreleased] may repeat a heading; each one adds its bullets
        bullets.setdefault(parts[i].strip(), []).extend(re.split(r"^- ", parts[i + 1], flags=re.MULTILINE)[1:])
    return bullets


def changelog_missing(text: str, commands: list[dict]) -> list[str]:
    bullets = unreleased_bullets(text)

    def has(section: list[str], needles: tuple[str, ...], deny: str | None = None) -> bool:
        return any(all(re.search(needle, bullet, re.IGNORECASE) for needle in needles)
                   and not (deny and re.search(deny, bullet, re.IGNORECASE)) for bullet in section)

    added, fixed = bullets.get("Added", []), bullets.get("Fixed", [])
    missing = [f"Added: {label}" for label, needles in ADDED.items() if not has(added, needles)]
    missing += [f"Fixed: {label}" for label, needles in FIXED.items()
                if not has(fixed, needles, FIXED_DENY.get(label))]
    local = sorted({command["skill"] for command in commands if command["availability"] == "local"})
    return missing + [f"local skill: {skill}" for skill in local
                      if not has(added + fixed, (re.escape(f"`{skill}`"), r"plain host"))]


def changelog_drift(text: str, baseline: tuple[str, ...]) -> list[str]:
    """No [Unreleased] bullet names a script path, and every baseline bullet survives verbatim."""
    bullets = [bullet.strip() for group in unreleased_bullets(text).values() for bullet in group]
    errors = [f"names a script path: {bullet[:80]}" for bullet in bullets if SCRIPT_PATH.search(bullet)]
    present = {short_digest(bullet) for bullet in bullets}
    return errors + [f"baseline bullet {digest} missing" for digest in baseline if digest not in present]


def test_changelog_unreleased_holds_the_contract_bullets():
    text = CHANGELOG.read_text()
    assert changelog_missing(text, CAPABILITIES) == []
    assert len(KEPT_BULLETS) == len(set(KEPT_BULLETS)) == 104
    assert changelog_drift(text, KEPT_BULLETS) == []


def test_changelog_drift_check_flags_script_paths_and_lost_bullets():
    kept = ("**a**: Keep me.", "Keep too, with `codex-run.sh` and plugins/autopilot/scripts/autopilot.py.")
    baseline = tuple(short_digest(bullet) for bullet in kept)
    text = "# C\n\n## [Unreleased]\n\n### Added\n\n" + "".join(f"- {bullet}\n" for bullet in kept)
    assert changelog_drift(text, baseline) == []
    assert changelog_drift(text.replace("### Added", "### Fixed\n\n- New fix.\n\n### Added"), baseline) == []
    for path in ("`scripts/reports.py`", "(skills/use-codex/scripts/codex-run.sh)", "scripts/integrations.py"):
        bullet = f"Add {path} now."
        assert changelog_drift(f"{text}- {bullet}\n", baseline) == [f"names a script path: {bullet}"]
    lost = [f"baseline bullet {baseline[1]} missing"]
    assert changelog_drift(text.replace(f"- {kept[1]}\n", ""), baseline) == lost
    assert changelog_drift(text.replace("Keep too,", "Keep two,"), baseline) == lost
    assert changelog_drift(text.replace(f"- {kept[1]}\n", f"<!--\n- {kept[1]}\n-->\n"), baseline) == lost
    assert changelog_drift(text.replace(f"- {kept[1]}\n", f"\n## [0.1.0]\n\n- {kept[1]}\n"), baseline) == lost


def test_changelog_check_reads_only_the_unreleased_section_it_names():
    commands = [{"skill": "work", "availability": "local"}, {"skill": "use-sonnet", "availability": "unavailable"}]
    added = ("- Add capabilities.json.\n- The integrations helper: an optional integration falls back to the same model.\n"
             "- The reports helper splits by UTF-8 bytes; blind inputs.\n- Runner obeys AUTOPILOT_CODEX_TIMEOUT and the sandbox.\n"
             "- The `work` skill runs in a plain host.\n")
    fixed = ("- Replan floor 65,000.\n- Calls review-fanout.\n- Reads the rendered prompt file.\n"
             "- A cannot verify refusal goes to the inlined prompt retry.\n")
    sandbox = "- The runner exits 3 when a nested sandbox cannot start and exits 4 when output shows sandbox_apply.\n"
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


def test_changelog_check_rejects_a_fixed_bullet_with_the_opposite_meaning_or_hidden():
    commands = [{"skill": "work", "availability": "local"}]
    added = ("- Add capabilities.json.\n- The integrations helper: an optional integration falls back to the same model.\n"
             "- The reports helper splits by UTF-8 bytes; blind inputs.\n- Runner obeys AUTOPILOT_CODEX_TIMEOUT and the sandbox.\n"
             "- The `work` skill runs in a plain host.\n")
    fixed = ("- Replan floor 65,000.\n- Calls review-fanout.\n- Reads the rendered prompt file.\n"
             "- A cannot verify refusal goes to the inlined prompt retry.\n")
    sandbox = "- On macOS it exits 3 when the nested sandbox cannot start, exits 4 when output shows sandbox_apply.\n"
    complete = f"# C\n\n## [Unreleased]\n\n### Added\n\n{added}\n### Fixed\n\n{fixed}{sandbox}"
    assert changelog_missing(complete, commands) == []
    preflight = ["Fixed: 00086 sandbox preflight"]
    for opposite in ("The runner now ignores the sandbox: exit 3 and exit 4 refusals are removed.",
                     "It exits 3 when the sandbox cannot start; exit 4 on sandbox_apply is removed.",
                     "It ignores that the sandbox cannot start (no exit 3), exit 4 on sandbox_apply.",
                     "It exits 3 when the sandbox cannot start and exits 4 on sandbox_apply, so it always runs.",
                     "It no longer refuses: exit 3 when it cannot start, exit 4 on sandbox_apply, it runs unsandboxed.",
                     "Exit 3 and exit 4 mean the sandbox works.",
                     "It exits 4 when the sandbox cannot start and exits 3 on sandbox_apply."):
        assert changelog_missing(complete.replace(sandbox, f"- {opposite}\n"), commands) == preflight
    assert changelog_missing(complete.replace(sandbox, f"<!--\n{sandbox}-->\n"), commands) == preflight
    floor = ["Fixed: replan floor"]
    for opposite in ("Replan floor 40,000, not 65,000.", "The replan budget keeps 65,000 with a floor of 40,000.",
                     "Replan 65,000 tokens; 40,000 as the floor."):
        assert changelog_missing(complete.replace("- Replan floor 65,000.\n", f"- {opposite}\n"), commands) == floor
    kept = "- The replan budget falls to a floor of 65,000 instead of 40,000.\n"
    assert changelog_missing(complete.replace("- Replan floor 65,000.\n", kept), commands) == []
