"""Support code for test_procedures.py: plan fixtures, codex runner fakes, skill scans."""

from __future__ import annotations

import copy
import hashlib
import importlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "plugins" / "autopilot" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

reports = importlib.import_module("reports")


NOT_PERSISTED = "Not persisted: run plan-tasks.persist-tasks with the controller to queue these tasks."
PLAN_TASKS = [
    {
        "name": "Add ledger parser",
        "description": "Parse ledger rows into typed records.",
        "files": ["plugins/autopilot/scripts/ledger.py", "tests/autopilot/test_ledger.py"],
        "blocked_by": [],
        "estimated_tokens": 41234,
        "model": "opus",
        "tier_reason": "cross-module state machine needs the top tier",
        "rework_of": "F3 ledger split from review cycle 2",
        "plan_expansion": "split out of task 2 after replan 1",
    },
    {
        "name": "Document ledger CLI",
        "description": "Write the ledger usage section.",
        "files": ["plugins/autopilot/README.md"],
        "blocked_by": [1],
        "estimated_tokens": 9876,
        "model": "sonnet",
        "tier_reason": "single-file prose edit fits the middle tier",
    },
    {
        "name": "Harden ledger errors",
        "description": "Raise on malformed ledger rows.",
        "files": ["plugins/autopilot/scripts/ledger_errors.py"],
        "blocked_by": [1],
        "estimated_tokens": 15500,
        "model": "haiku",
        "tier_reason": "narrow guard with a fixture-driven test",
        "rework_of": "R10 swallowed parse error",
        "plan_expansion": "added by review rework cycle 3",
    },
]
FIELD_ORDER = (
    "description", "files", "blocked_by", "estimated_tokens", "model", "tier_reason", "rework_of", "plan_expansion",
)


def render(stem: str = "00042-ledger", tasks: list[dict] | None = None) -> str:
    return reports.render_local_plan(stem, copy.deepcopy(PLAN_TASKS if tasks is None else tasks))


def parse_plan(text: str) -> tuple[list[str], list[dict]]:
    """Read the pinned layout back: (first three lines, one record per `## Task` section)."""
    lines = text.splitlines()
    records: list[dict] = []
    for line in lines[3:]:
        if not line.strip():
            continue
        heading = re.fullmatch(r"## Task (\d+): (.+)", line)
        if heading:
            assert int(heading.group(1)) == len(records) + 1, line
            records.append({"name": heading.group(2)})
            continue
        field = re.fullmatch(r"- ([a-z_]+): (.*)", line)
        assert field and records, f"line owned by no task: {line!r}"
        key, value = field.groups()
        assert key not in records[-1], line
        if key in ("files", "blocked_by"):
            records[-1][key] = json.loads(value)
        elif key == "estimated_tokens":
            records[-1][key] = int(value)
        else:
            records[-1][key] = value
    return lines[:3], records


def drop_field(text: str, task_number: int, field: str) -> str:
    kept, section = [], 0
    for line in text.splitlines():
        if line.startswith("## Task "):
            section += 1
        if not (section == task_number and line.startswith(f"- {field}: ")):
            kept.append(line)
    return "\n".join(kept) + "\n"


def payload_bytes(fixed: str, files: dict[str, str], context: str, group: list[str]) -> int:
    return reports.rendered_bytes(reports.render_dispatch(fixed, {p: files[p] for p in group}, context))


EURO_FILES = {f"/r/tests/autopilot/test_part_{i}.py": "€" * 6000 for i in range(4)}
EURO_FIXED, EURO_CONTEXT = "F" * 2000, "C" * 1000


def git_repo(path: Path) -> Path:
    path.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(path)], check=True, capture_output=True, timeout=60)
    return path


CODEX_RUN = ROOT / "plugins" / "autopilot" / "skills" / "use-codex" / "scripts" / "codex-run.sh"
SANDBOX_MARKER = "sandbox_apply: Operation not permitted"
SANDBOX_ERROR = (
    "ERROR: codex sandbox cannot start inside the parent Seatbelt sandbox (sandbox_apply: Operation not permitted)"
)
TIMEOUT_ERROR = "ERROR: codex exceeded AUTOPILOT_CODEX_TIMEOUT"
PREFLIGHT_ARGV = ["-p", "(version 1)(allow default)", "/usr/bin/true"]
CAPTURE_CAP = 1048576
CODEX_PREAMBLE = """#!/bin/bash
printf '%s\\0' "$@" > "@LOG@/codex.argv"
cat > "@LOG@/codex.stdin"
printf '%s' "$AUTOPILOT_DISPATCH_DEPTH" > "@LOG@/codex.depth"
LAST=""
PREV=""
for ARG in "$@"; do
    if [ "$PREV" = "--output-last-message" ]; then LAST="$ARG"; fi
    PREV="$ARG"
done
"""
THREAD_BODY = """if [ -n "$LAST" ]; then
    printf '%s' "review text R1" > "$LAST"
    echo '{"type":"thread.started","thread_id":"thread-42"}'
fi
"""


def write_exe(path: Path, text: str) -> None:
    path.write_text(text)
    path.chmod(0o755)


def codex_env(tmp_path: Path, body: str = "", rc: int = 0, uname: str = "Darwin", sandbox_rc: int = 0,
              codex: bool = True, copilot: bool = False) -> tuple[dict, Path]:
    """Fakes first on a minimal PATH, so no real codex, copilot, uname or sandbox-exec can run."""
    fake, logs, tmp, home = (tmp_path / name for name in ("fake-bin", "logs", "tmp", "home"))
    for directory in (fake, logs, tmp, home):
        directory.mkdir()
    write_exe(fake / "uname", f"#!/bin/bash\necho {uname}\n")
    sandbox = tmp_path / "fake-sandbox-exec"
    write_exe(sandbox, f"#!/bin/bash\nprintf '%s\\0' \"$@\" >> \"{logs}/sandbox.argv\"\nexit {sandbox_rc}\n")
    if codex:
        write_exe(fake / "codex", (CODEX_PREAMBLE + body + f"\nexit {rc}\n").replace("@LOG@", str(logs)))
    if copilot:
        write_exe(fake / "copilot", f"#!/bin/bash\nprintf '%s\\0' \"$@\" > \"{logs}/copilot.argv\"\necho copilot-ran\n")
    env = {
        "PATH": f"{fake}:/usr/bin:/bin", "HOME": str(home), "TMPDIR": str(tmp),
        "AUTOPILOT_NO_MISE": "1", "AUTOPILOT_SANDBOX_EXEC": str(sandbox),
    }
    return env, logs


def run_codex_runner(tmp_path: Path, env: dict, args=(), prompt: str | None = "Review the staged diff.\n",
                     extra: dict | None = None, cwd: Path | None = None) -> subprocess.CompletedProcess:
    command = ["bash", str(CODEX_RUN), *args]
    if prompt is not None:
        prompt_file = tmp_path / "prompt.md"
        prompt_file.write_bytes(prompt.encode())
        command += ["-f", str(prompt_file)]
    return subprocess.run(command, env={**env, **(extra or {})}, cwd=cwd or tmp_path, capture_output=True,
                          stdin=subprocess.DEVNULL, timeout=30)


def recorded_argv(logs: Path, name: str) -> list[str] | None:
    path = logs / f"{name}.argv"
    return path.read_text().split("\0")[:-1] if path.exists() else None


def stderr_lines(result: subprocess.CompletedProcess) -> list[str]:
    return result.stderr.decode(errors="replace").splitlines()


def codex_mode_args(mode: str, tmp_path: Path) -> list[str]:
    out = ["-o", str(tmp_path / "out.txt")]
    return {"plain": [], "plain-o": out, "thread": [*out, "--emit-thread-id", str(tmp_path / "thread-id.txt")]}[mode]


MARKER_BODIES = {
    "stdout": f'echo "codex: {SANDBOX_MARKER}"\n',
    "stderr": f'echo "codex: {SANDBOX_MARKER}" >&2\n',
    "json-stdout": f"echo '{{\"type\":\"error\",\"message\":\"{SANDBOX_MARKER}\"}}'\n",
    "last-message": f'printf "%s" "{SANDBOX_MARKER}" > "$LAST"\n',
}


SKILLS = ROOT / "plugins" / "autopilot" / "skills"
CAPABILITIES = json.loads((ROOT / "plugins" / "autopilot" / "contracts" / "capabilities.json").read_text())["commands"]
SKILL_NAMES = sorted(path.parent.name for path in SKILLS.glob("*/SKILL.md"))
OLD_GATE_SIZE = 742
OLD_GATE_SHA = "2ea4600b2ec6756640e2e23a8d761160afc889c0a3c6af0caa6fac6d0edaec75"
PORTABLE_HEADER = """## Portable entry point

Paths have three bases. Packaged files (helpers, contracts, references)
are relative to this skill's folder; resolve them to absolute paths before
you run them. Project artifacts this skill writes are relative to the
project root (`git rev-parse --show-toplevel`). Paths the caller gives you
(PRD, task file, card, review file) are used as given, relative to the
current directory. Command availability is declared in
`../../contracts/capabilities.json` (skill `<skill>`).

- `local`: run the command as written.
- `controller-required`: run
  `python3 <absolute path of ../../scripts/autopilot.py> --controller-action <command id>`,
  print its JSON line, and stop before you read or write any workflow state.
- `ovcaq-required`: print the command's `refusal` string and stop.
- `unavailable`: run the command's `fallback` instead and record the route.
"""
LIFECYCLE_TOKENS = ("statectl", "state.json", "record_dispatch", "task-add", "task-done",
                    "task-start", "phase-done", "record-store", "_AUTOPILOT_LOOP", "autoclaude")
HOST_PATH_ALLOWLIST = {
    ("fast-track/SKILL.md", "~/.claude/workflows/review-fanout.workflow.js"),
    ("fast-track/references/lane-dispatch.md", "~/.claude/workflows/review-fanout.workflow.js"),
}
HOST_PATH = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}|\$\{CLAUDE_SKILL_DIR\}|~/\.claude/[^\s`'\"()<>]*")
MARKER = re.compile(r"> Requires: `([^`]+)` \(([a-z-]+)\)\."
                    r"|> Policy reference: `([^`]+)` \(([a-z-]+)\); not executable here\.")
HEADING = re.compile(r"(#{1,6})\s")
# Files of an ungated skill whose adaptation lands in a later task (skill-relative paths). skill_files() skips
# them, so the generic scans do not see them, and test_resource_closure.closure_errors matches their edges by
# source line, like a file of a gated skill. Task 10 empties the work entries; later multi-task skills
# (run-autopilot, tasks 13-15) may use it the same way. Read at call time, so a test may patch it.
PENDING_ADAPTATION = frozenset(f"work/references/{name}.md" for name in (
    "tess-retry-prompt", "codex-integration", "codex-implementor", "pat-rerun-prompt", "rework-mode", "style-gate",
    "gemini-integration", "test-author-prompt", "code-quality-examples", "task-splitting", "code-quality-principles",
    "adversarial-test-prompt", "tess-prompt", "self-deslop-prompt", "simplification-mandate", "qwen-integration",
    "design-rationale", "red-check"))


def portable_header(skill: str) -> str:
    return PORTABLE_HEADER.replace("<skill>", skill)


def split_frontmatter(text: str) -> tuple[int, str]:
    """Return (line count of the frontmatter block, body); the frontmatter is out of scope for scans."""
    if not text.startswith("---\n"):
        return 0, text
    end = text.index("\n---\n", 4) + len("\n---\n")
    return text[:end].count("\n"), text[end:]


def skill_is_gated(skill_dir: Path) -> bool:
    data = (skill_dir / "SKILL.md").read_bytes()
    end = data.index(b"\n---\n", 4) + len(b"\n---\n")
    return hashlib.sha256(data[end:end + OLD_GATE_SIZE]).hexdigest() == OLD_GATE_SHA


def marker_of(line: str) -> tuple[str, str] | None:
    found = MARKER.fullmatch(line)
    return (found[1] or found[3], found[2] or found[4]) if found else None


def marked_lines(path: Path) -> list[tuple[int, str, list[tuple[str, str]]]]:
    """Each body line with the markers of every section (heading to next same-or-higher heading) around it.

    A marker under a level-1 heading marks nothing: an H1 section is the whole file, and markers are per section."""
    offset, body = split_frontmatter(path.read_text())
    lines = body.splitlines()
    heads, fence = {}, False
    for index, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            fence = not fence
        elif not fence and (match := HEADING.match(line)):
            heads[index] = len(match.group(1))
    result, stack = [], []
    for index, line in enumerate(lines):
        if index in heads:
            first_body = next((text for text in lines[index + 1:] if text.strip()), "")
            stack = [entry for entry in stack if entry[0] < heads[index]]
            stack.append((heads[index], marker_of(first_body) if heads[index] > 1 else None))
        result.append((offset + index + 1, line, [marker for _, marker in stack if marker]))
    return result


def skill_files(skill_dir: Path) -> list[tuple[str, Path]]:
    """(skill-relative name, path) of every .md file of the skill except the PENDING_ADAPTATION entries."""
    return [(name, path) for path in sorted(skill_dir.rglob("*.md"))
            if (name := path.relative_to(skill_dir.parent).as_posix()) not in PENDING_ADAPTATION]


def header_errors(skill_dir: Path) -> list[str]:
    offset, body = split_frontmatter((skill_dir / "SKILL.md").read_text())
    if offset and body.startswith(portable_header(skill_dir.name)):
        return []
    return [f"{skill_dir.name}/SKILL.md: body does not start with the portable header"]


def lifecycle_errors(skill_dir: Path) -> list[str]:
    return [f"{name}:{number}: lifecycle text outside a marked section"
            for name, path in skill_files(skill_dir)
            for number, line, markers in marked_lines(path)
            if not markers and any(token in line for token in LIFECYCLE_TOKENS)]


def placeholder_errors(skill_dir: Path) -> list[str]:
    errors = []
    for name, path in skill_files(skill_dir):
        for number, line, markers in marked_lines(path):
            for match in HOST_PATH.finditer(line):
                host_path = match.group().rstrip(".,;:")
                if not markers and (name, host_path) not in HOST_PATH_ALLOWLIST:
                    errors.append(f"{name}:{number}: {host_path} outside a marked section")
    return errors


def marker_errors(skill_dir: Path, commands: list[dict]) -> list[str]:
    availability = {command["id"]: command["availability"] for command in commands}
    named, errors = set(), []
    for name, path in skill_files(skill_dir):
        for number, line, markers in marked_lines(path):
            named.update(command for command, _ in markers)
            found = marker_of(line)
            if found and (availability.get(found[0]) in (None, "local") or availability[found[0]] != found[1]):
                errors.append(f"{name}:{number}: marker `{found[0]}` ({found[1]}) does not match capabilities.json")
    errors.extend(f"{skill_dir.name}: no section marker names {command['id']}" for command in commands
                  if command["skill"] == skill_dir.name and command["availability"] != "local"
                  and command["id"] not in named)
    return errors


def availability_contract_errors(commands: list[dict]) -> list[str]:
    errors = []
    for command in commands:
        if command["availability"] == "ovcaq-required" and not (command["refusal"] or "").startswith("ovcaq-required: "):
            errors.append(f"{command['id']}: refusal must start with 'ovcaq-required: '")
        if command["availability"] == "unavailable" and command["fallback"] is None:
            errors.append(f"{command['id']}: unavailable command has no fallback")
    return errors


def adapted_skill_dir(skill: str) -> Path:
    if skill_is_gated(SKILLS / skill):
        pytest.skip(f"{skill}: SKILL.md still starts with the old 742-byte gate (transition allowance, task 17)")
    return SKILLS / skill


def write_skill(root: Path, skill: str, body: str, references: dict[str, str] | None = None) -> Path:
    skill_dir = root / skill
    (skill_dir / "references").mkdir(parents=True)
    frontmatter = f"---\nname: {skill}\ncompatibility: statectl, state.json, ${{CLAUDE_PLUGIN_ROOT}}\n---\n"
    (skill_dir / "SKILL.md").write_text(frontmatter + portable_header(skill) + body)
    for name, text in (references or {}).items():
        (skill_dir / "references" / name).write_text(text)
    return skill_dir


REQUIRES_QUEUE = "> Requires: `work.queue` (controller-required).\n"
POLICY_LOOP = "> Policy reference: `run-autopilot.loop` (ovcaq-required); not executable here.\n"
