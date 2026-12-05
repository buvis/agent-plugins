"""Packaged procedure helpers, grouped by behavior.

reports.py (design §6): local design plan artifacts, the replan D1-D3
rendered-byte split and budget, and path bases."""

from __future__ import annotations

import copy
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


# --- local_design_plan_artifacts: render_local_plan / check_local_plan ------------------------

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


def test_local_plan_keeps_every_task_field_including_rework_expansion_and_tier():
    preamble, records = parse_plan(render("00015-autopilot-workflow-parity"))
    assert preamble == ["# Local task plan: 00015-autopilot-workflow-parity", "", NOT_PERSISTED]
    assert records == PLAN_TASKS
    for record, task in zip(records, PLAN_TASKS):
        assert list(record) == ["name", *(field for field in FIELD_ORDER if field in task)], record


@pytest.mark.parametrize(("stem", "other"), [
    ("00015-autopilot-workflow-parity", "00042-ledger"),
    ("00042-ledger", "00015-autopilot-workflow-parity"),
])
def test_local_plan_names_its_prd_and_says_it_is_not_persisted(stem, other):
    lines = render(stem).splitlines()
    assert f"# Local task plan: {stem}" in lines
    assert f"# Local task plan: {other}" not in lines
    assert NOT_PERSISTED in lines


def test_rendering_a_local_plan_writes_no_file_and_never_mentions_state_json(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    text = render()
    assert "state.json" not in text
    assert reports.check_local_plan(text) == []
    assert list(tmp_path.iterdir()) == []


def test_check_local_plan_accepts_a_rendered_plan_of_one_or_many_tasks():
    assert reports.check_local_plan(render()) == []
    assert reports.check_local_plan(render("00015-x", PLAN_TASKS[1:2])) == []


@pytest.mark.parametrize("replacement", [
    None,
    "",
    "## Local task plan: 00042-ledger",
    "# Local plan: 00042-ledger",
], ids=["empty-text", "header-dropped", "header-demoted", "header-renamed"])
def test_check_local_plan_reports_a_missing_header(replacement):
    if replacement is None:
        text = ""
    else:
        lines = render().splitlines()
        text = "\n".join(replacement if line == "# Local task plan: 00042-ledger" else line for line in lines)
    problems = reports.check_local_plan(text)
    assert problems != []
    assert all(isinstance(problem, str) and problem for problem in problems)


def drop_field(text: str, task_number: int, field: str) -> str:
    kept, section = [], 0
    for line in text.splitlines():
        if line.startswith("## Task "):
            section += 1
        if not (section == task_number and line.startswith(f"- {field}: ")):
            kept.append(line)
    return "\n".join(kept) + "\n"


@pytest.mark.parametrize("field", ["model", "tier_reason", "estimated_tokens"])
@pytest.mark.parametrize("task_number", [2, 3])
def test_check_local_plan_reports_a_task_missing_a_required_field(task_number, field):
    text = drop_field(render(), task_number, field)
    assert text.count(f"- {field}: ") == len(PLAN_TASKS) - 1
    name = PLAN_TASKS[task_number - 1]["name"]
    problems = reports.check_local_plan(text)
    assert any(
        field in problem and (name in problem or re.search(rf"\btask {task_number}\b", problem, re.I))
        for problem in problems
    ), problems


@pytest.mark.parametrize(("mention", "flagged"), [
    ("Queue lives in docs/dev/project-management/autopilot/state.json.", True),
    ("Never touch state.json here.", True),
    ("Queue lives in docs/dev/project-management/autopilot/state.md.", False),
    ("Keep the state json-free.", False),
], ids=["state-json-path", "state-json-bare", "state-md", "state-json-words"])
def test_check_local_plan_reports_a_state_json_mention(mention, flagged):
    text = render() + "\n" + mention + "\n"
    assert (reports.check_local_plan(text) != []) is flagged


def test_check_local_plan_reports_state_json_carried_in_a_task_description():
    tasks = copy.deepcopy(PLAN_TASKS)
    tasks[0]["description"] = "Then write the queue to state.json."
    assert reports.check_local_plan(render(tasks=tasks)) != []


def test_multiline_description_cannot_fake_a_field_or_split_a_task():
    tasks = copy.deepcopy(PLAN_TASKS[1:2])
    del tasks[0]["model"]
    tasks[0]["description"] = "Write the ledger section.\n- model: opus\n## Task 9: Forged"
    text = render(tasks=tasks)
    assert [line for line in text.splitlines() if line.startswith("## Task ")] == ["## Task 1: Document ledger CLI"]
    assert any("model" in problem for problem in reports.check_local_plan(text))
    assert tasks[0]["description"].replace("\n", "\n  ") in text


# --- replan D1-D3: rendered dispatch bytes and budget -----------------------------------------


def test_prompt_and_budget_constants_match_the_design():
    assert (reports.PROMPT_CAP_BYTES, reports.PROMPT_PLAN_BYTES) == (50000, 45000)
    assert (reports.ESTIMATOR_OVERHEAD_TOKENS, reports.MIN_CONTENT_TOKENS) == (55000, 10000)
    assert reports.REPLAN_BASE_TOKENS == 75000


def test_render_dispatch_wraps_each_file_in_insertion_order_between_fixed_and_context():
    files = {"/r/src/b.py": "beta 😀", "/r/src/a.py": "alpha €"}
    payload = reports.render_dispatch("FIXED-ä", files, "CONTEXT-ö")
    assert payload == "FIXED-ä\nFILE /r/src/b.py\nbeta 😀\nFILE /r/src/a.py\nalpha €\nCONTEXT-ö"
    assert reports.render_dispatch("fixed", {}, "context") == "fixed\ncontext"


@pytest.mark.parametrize("payload", ["", "ascii only", "é€😀", "FILE /r/x.py\n€"])
def test_rendered_bytes_counts_utf8_bytes_not_characters(payload):
    assert reports.rendered_bytes(payload) == len(payload.encode("utf-8"))


def payload_bytes(fixed: str, files: dict[str, str], context: str, group: list[str]) -> int:
    return reports.rendered_bytes(reports.render_dispatch(fixed, {p: files[p] for p in group}, context))


EURO_FILES = {f"/r/tests/autopilot/test_part_{i}.py": "€" * 6000 for i in range(4)}
EURO_FIXED, EURO_CONTEXT = "F" * 2000, "C" * 1000


def test_oversized_dispatch_splits_by_embedded_utf8_bytes_under_the_plan_limit():
    paths = list(EURO_FILES)
    assert reports.rendered_bytes(reports.render_dispatch(EURO_FIXED, EURO_FILES, EURO_CONTEXT)) > 50000
    groups = reports.split_by_prompt_bytes(EURO_FIXED, EURO_FILES, EURO_CONTEXT)
    assert groups == [paths[:2], paths[2:]]
    for group in groups:
        assert payload_bytes(EURO_FIXED, EURO_FILES, EURO_CONTEXT, group) <= 45000


def test_split_honors_a_smaller_limit_argument():
    paths = list(EURO_FILES)
    groups = reports.split_by_prompt_bytes(EURO_FIXED, EURO_FILES, EURO_CONTEXT, limit=25000)
    assert groups == [[path] for path in paths]
    for group in groups:
        assert payload_bytes(EURO_FIXED, EURO_FILES, EURO_CONTEXT, group) <= 25000


def test_split_counts_the_file_wrappers_in_each_group():
    fixed, context = "F" * 1000, "C" * 1000
    base = reports.rendered_bytes(reports.render_dispatch(fixed, {}, context))
    size = (45000 - base) // 2
    files = {"/r/src/a.py": "é" * (size // 2) + "x" * (size % 2), "/r/src/b.py": "ü" * (size // 2)}
    assert base + sum(len(c.encode("utf-8")) for c in files.values()) <= 45000
    groups = reports.split_by_prompt_bytes(fixed, files, context)
    assert groups == [["/r/src/a.py"], ["/r/src/b.py"]]


def test_split_keeps_insertion_order_and_covers_every_file_once():
    sizes = (("z", 9000), ("a", 4000), ("m", 9000), ("b", 100))
    files = {f"/r/src/mod_{name}.py": "€" * size for name, size in sizes}
    groups = reports.split_by_prompt_bytes("F" * 500, files, "C" * 500)
    order = list(files)
    assert len(groups) >= 2
    assert sorted(p for g in groups for p in g) == sorted(order)
    for group in groups:
        assert group == sorted(group, key=order.index)
        assert payload_bytes("F" * 500, files, "C" * 500, group) <= 45000


def test_split_of_no_files_returns_no_groups():
    assert reports.split_by_prompt_bytes("F" * 500, {}, "C" * 500) == []


def test_fixed_and_context_at_the_limit_fit_but_one_byte_more_raises():
    context = "C" * 50
    base = reports.rendered_bytes(reports.render_dispatch("F" * 100, {}, context))
    fixed = "F" * 100 + "G" * (45000 - base)
    assert reports.split_by_prompt_bytes(fixed, {}, context) == []
    with pytest.raises(ValueError, match="fixed and context exceed the limit"):
        reports.split_by_prompt_bytes(fixed + "G", {"/r/src/a.py": "a"}, context)


def test_multibyte_context_over_the_limit_raises_even_when_its_characters_fit():
    with pytest.raises(ValueError, match="fixed and context exceed the limit"):
        reports.split_by_prompt_bytes("F" * 10, {"/r/src/a.py": "a"}, "€" * 15001)


def test_a_file_that_fits_exactly_is_kept_but_one_byte_more_raises_naming_it():
    fixed, context, path = "F" * 500, "C" * 500, "/r/src/edge.py"
    base = reports.rendered_bytes(reports.render_dispatch(fixed, {path: ""}, context))
    content = "x" * (45000 - base)
    assert reports.split_by_prompt_bytes(fixed, {path: content}, context) == [[path]]
    with pytest.raises(ValueError, match=re.escape(path)):
        reports.split_by_prompt_bytes(fixed, {path: content + "é"}, context)


def test_a_single_unfittable_file_raises_naming_that_file():
    files = {"/r/src/big.py": "a", "/r/src/big.py.orig": "é" * 23000, "/r/src/c.py": "c"}
    with pytest.raises(ValueError, match=re.escape("/r/src/big.py.orig")) as raised:
        reports.split_by_prompt_bytes("F" * 500, files, "C" * 500)
    rest = str(raised.value).replace("/r/src/big.py.orig", "")
    assert "/r/src/big.py" not in rest
    assert "/r/src/c.py" not in rest


def test_a_limit_above_the_cap_still_never_returns_a_group_over_the_cap():
    fixed, context, path = "F" * 500, "C" * 500, "/r/src/wide.py"
    base = reports.rendered_bytes(reports.render_dispatch(fixed, {path: ""}, context))
    assert reports.split_by_prompt_bytes(fixed, {path: "x" * (50000 - base)}, context, limit=55000) == [[path]]
    with pytest.raises(AssertionError):
        reports.split_by_prompt_bytes(fixed, {path: "x" * (52000 - base)}, context, limit=55000)


@pytest.mark.parametrize(("count", "budget"), [(1, 75000), *((n, 65000) for n in range(2, 64))])
def test_replan_budget_halves_from_75000_with_a_65000_floor(count, budget):
    assert reports.replan_budget(count) == budget


@pytest.mark.parametrize("count", range(1, 64))
def test_repeated_replans_leave_content_room_above_the_estimator_overhead(count):
    assert reports.replan_budget(count) - 55000 >= 10000


@pytest.mark.parametrize("count", [0, -1])
def test_replan_budget_rejects_a_count_below_one(count):
    with pytest.raises(ValueError):
        reports.replan_budget(count)


# --- path bases -------------------------------------------------------------------------------


def git_repo(path: Path) -> Path:
    path.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(path)], check=True, capture_output=True, timeout=60)
    return path


def test_path_bases_from_a_subdirectory(tmp_path, monkeypatch):
    skill = tmp_path / "plugin" / "skills" / "plan-tasks"
    skill.mkdir(parents=True)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    for name in ("repo-one", "repo-two"):
        repo = git_repo(tmp_path / name)
        for cwd in (repo, repo / "sub" / "deeper", repo / "a" / "b" / "c"):
            cwd.mkdir(parents=True, exist_ok=True)
            expected = {
                ("packaged", "references/recovery.md"): skill.resolve() / "references" / "recovery.md",
                ("artifact", "docs/dev/tmp/plan.md"): repo.resolve() / "docs" / "dev" / "tmp" / "plan.md",
                ("caller", "docs/dev/tmp/plan.md"): cwd.resolve() / "docs" / "dev" / "tmp" / "plan.md",
                ("caller", "notes.md"): cwd.resolve() / "notes.md",
            }
            for (kind, rel), want in expected.items():
                got = Path(reports.resolve_paths(skill, cwd, kind, rel)).resolve()
                assert got == want, (name, cwd, kind, rel)
    assert list(elsewhere.iterdir()) == []


@pytest.mark.parametrize("kind", ["Packaged", "artifacts", "call", "", "repo"])
def test_resolve_paths_rejects_an_unknown_kind(tmp_path, kind):
    repo = git_repo(tmp_path / "repo")
    with pytest.raises(ValueError):
        reports.resolve_paths(tmp_path, repo, kind, "notes.md")
