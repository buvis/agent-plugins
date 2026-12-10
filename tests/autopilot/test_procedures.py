"""Packaged procedure helpers, grouped by behavior.

reports.py (design §6): local design plan artifacts, the replan D1-D3
rendered-byte split and budget, and path bases."""

from __future__ import annotations

import copy
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from procedure_checks import (
    CAPABILITIES, CAPTURE_CAP, EURO_CONTEXT, EURO_FILES, EURO_FIXED, FIELD_ORDER, LIFECYCLE_TOKENS,
    MARKER_BODIES, NOT_PERSISTED, OLD_GATE_SIZE, PLAN_TASKS, POLICY_LOOP, PREFLIGHT_ARGV, REQUIRES_QUEUE,
    SANDBOX_ERROR, SANDBOX_MARKER, SCRIPTS, SKILL_NAMES, SKILLS, THREAD_BODY, TIMEOUT_ERROR,
    adapted_skill_dir, availability_contract_errors, codex_env, codex_mode_args, drop_field, git_repo,
    header_errors, lifecycle_errors, marker_errors, parse_plan, payload_bytes, placeholder_errors,
    portable_header, recorded_argv, render, reports, run_codex_runner, skill_is_gated, stderr_lines,
    write_exe, write_skill,
)
from test_procedures_review import RWC, entry_errors


# --- local_design_plan_artifacts: render_local_plan / check_local_plan ------------------------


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


def test_multiline_name_cannot_fake_a_field_or_split_a_task():
    tasks = copy.deepcopy(PLAN_TASKS[1:2])
    del tasks[0]["model"]
    tasks[0]["name"] = "Document ledger CLI\n- model: opus\n## Task 9: Forged"
    text = render(tasks=tasks)
    assert [line for line in text.splitlines() if line.startswith("## Task ")] == ["## Task 1: Document ledger CLI"]
    assert any("model" in problem for problem in reports.check_local_plan(text))
    assert tasks[0]["name"].replace("\n", "\n  ") in text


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
    with pytest.raises(ValueError, match="wide.py"):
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


# --- codex runner (fast_track_dispatch_defects part 3) ---


@pytest.mark.parametrize("mode", ["plain", "plain-o", "allow-tools", "thread"])
@pytest.mark.parametrize("prompt", ["Review the staged diff.\n", "FILES INLINED_BELOW\n", "FILES INLINED\nBELOW\n"],
                         ids=["no-marker", "underscore-near-miss", "split-near-miss"])
@pytest.mark.parametrize("sandbox_rc", [71, 1])
def test_codex_preflight_failure_exits_3_before_codex_runs(tmp_path, mode, prompt, sandbox_rc):
    env, logs = codex_env(tmp_path, THREAD_BODY, sandbox_rc=sandbox_rc)
    args = ["-a"] if mode == "allow-tools" else codex_mode_args(mode, tmp_path)
    result = run_codex_runner(tmp_path, env, args, prompt=prompt)
    assert result.returncode == 3, stderr_lines(result)
    assert SANDBOX_ERROR in stderr_lines(result)
    assert recorded_argv(logs, "sandbox") == PREFLIGHT_ARGV
    assert recorded_argv(logs, "codex") is None
    assert list((tmp_path / "tmp").iterdir()) == []


def test_codex_preflight_success_probes_the_sandbox_once_then_runs_codex(tmp_path):
    env, logs = codex_env(tmp_path, "echo preflight-passed-output\n")
    result = run_codex_runner(tmp_path, env, prompt="Check the sandbox path.\n")
    assert result.returncode == 0, stderr_lines(result)
    assert recorded_argv(logs, "sandbox") == PREFLIGHT_ARGV
    assert recorded_argv(logs, "codex") is not None
    assert (logs / "codex.stdin").read_text() == "Check the sandbox path.\n"
    assert b"preflight-passed-output" in result.stdout
    assert SANDBOX_ERROR not in stderr_lines(result)


@pytest.mark.parametrize(("args", "uname", "prompt"), [
    (["-y"], "Darwin", "Review the staged diff.\n"),
    ([], "Darwin", "Context first.\n## FILES INLINED BELOW\nfile body\n"),
    ([], "Linux", "Review the staged diff.\n"),
], ids=["yolo", "inlined-below", "linux"])
def test_codex_preflight_is_skipped_for_yolo_inlined_prompt_or_non_darwin(tmp_path, args, uname, prompt):
    env, logs = codex_env(tmp_path, "echo skipped-preflight-output\n", uname=uname, sandbox_rc=71)
    result = run_codex_runner(tmp_path, env, args, prompt=prompt)
    assert result.returncode == 0, stderr_lines(result)
    assert recorded_argv(logs, "sandbox") is None
    assert (logs / "codex.stdin").read_text() == prompt
    assert ("--dangerously-bypass-approvals-and-sandbox" in recorded_argv(logs, "codex")) is (args == ["-y"])
    assert b"skipped-preflight-output" in result.stdout
    assert SANDBOX_ERROR not in stderr_lines(result)


@pytest.mark.parametrize(("mode", "where"), [
    ("plain", "stdout"), ("plain", "stderr"), ("plain-o", "stdout"), ("plain-o", "stderr"),
    ("thread", "json-stdout"), ("thread", "stderr"), ("thread", "last-message"),
])
def test_codex_zero_exit_with_sandbox_marker_in_output_exits_4(tmp_path, mode, where):
    env, logs = codex_env(tmp_path, THREAD_BODY + MARKER_BODIES[where])
    result = run_codex_runner(tmp_path, env, codex_mode_args(mode, tmp_path))
    assert result.returncode == 4, stderr_lines(result)
    assert SANDBOX_ERROR in stderr_lines(result)
    assert recorded_argv(logs, "codex") is not None
    assert list((tmp_path / "tmp").iterdir()) == []


@pytest.mark.parametrize("near_miss", ["sandbox_apply: Operation not permit", "sandbox_apply Operation not permitted"])
@pytest.mark.parametrize(("mode", "stream"), [("plain", ""), ("plain", " >&2"), ("plain-o", " >&2"), ("thread", "")])
def test_codex_near_miss_sandbox_text_keeps_exit_0(tmp_path, near_miss, mode, stream):
    env, logs = codex_env(tmp_path, THREAD_BODY + f'echo "note: {near_miss}"{stream}\n')
    result = run_codex_runner(tmp_path, env, codex_mode_args(mode, tmp_path))
    assert result.returncode == 0, stderr_lines(result)
    assert SANDBOX_ERROR not in stderr_lines(result)
    assert list((tmp_path / "tmp").iterdir()) == []
    if mode == "thread":
        assert b"review text R1" in result.stdout
        assert (tmp_path / "thread-id.txt").read_text() == "thread-42"


@pytest.mark.parametrize("code", [2, 7])
@pytest.mark.parametrize("mode", ["plain", "plain-o", "thread"])
def test_codex_nonzero_exit_passes_through_even_with_sandbox_marker(tmp_path, code, mode):
    env, logs = codex_env(tmp_path, THREAD_BODY + MARKER_BODIES["stderr"], rc=code)
    result = run_codex_runner(tmp_path, env, codex_mode_args(mode, tmp_path))
    assert result.returncode == code, stderr_lines(result)
    assert SANDBOX_ERROR not in stderr_lines(result)
    assert recorded_argv(logs, "codex") is not None
    assert list((tmp_path / "tmp").iterdir()) == []


def test_codex_watchdog_stops_a_hung_codex_and_exits_124(tmp_path):
    import time

    env, logs = codex_env(tmp_path, "exec sleep 20\n")
    started = time.monotonic()
    result = run_codex_runner(tmp_path, env, extra={"AUTOPILOT_CODEX_TIMEOUT": "1"})
    elapsed = time.monotonic() - started
    assert result.returncode == 124, stderr_lines(result)
    assert TIMEOUT_ERROR in stderr_lines(result)
    assert elapsed < 10, elapsed
    assert recorded_argv(logs, "codex") is not None
    assert list((tmp_path / "tmp").iterdir()) == []


def test_codex_watchdog_exits_124_on_time_when_a_codex_subprocess_holds_its_output(tmp_path):
    import time

    env, _ = codex_env(tmp_path, "sleep 20 &\nexec sleep 20\n")
    started = time.monotonic()
    result = run_codex_runner(tmp_path, env, extra={"AUTOPILOT_CODEX_TIMEOUT": "1"})
    elapsed = time.monotonic() - started
    assert result.returncode == 124, stderr_lines(result)
    assert TIMEOUT_ERROR in stderr_lines(result)
    assert elapsed < 10, elapsed


def test_codex_watchdog_lets_a_fast_codex_finish_without_waiting_for_the_deadline(tmp_path):
    import time

    env, logs = codex_env(tmp_path, "echo fast-codex-output\n")
    started = time.monotonic()
    result = run_codex_runner(tmp_path, env, extra={"AUTOPILOT_CODEX_TIMEOUT": "20"})
    elapsed = time.monotonic() - started
    assert result.returncode == 0, stderr_lines(result)
    assert elapsed < 10, elapsed
    assert b"fast-codex-output" in result.stdout
    assert TIMEOUT_ERROR not in stderr_lines(result)


@pytest.mark.parametrize("value", ["0", "-3", "abc", "1.5", "10s"])
def test_codex_rejects_a_timeout_that_is_not_a_positive_integer(tmp_path, value):
    env, logs = codex_env(tmp_path, "echo should-not-run\n")
    result = run_codex_runner(tmp_path, env, extra={"AUTOPILOT_CODEX_TIMEOUT": value})
    assert result.returncode == 1, stderr_lines(result)
    assert stderr_lines(result) != []
    assert recorded_argv(logs, "codex") is None
    assert b"should-not-run" not in result.stdout
    assert list((tmp_path / "tmp").iterdir()) == []


@pytest.mark.parametrize(("marker_end", "expected"), [
    (CAPTURE_CAP + 8192, 0), (CAPTURE_CAP, 4), (CAPTURE_CAP + 1, 0), (len(SANDBOX_MARKER), 4),
], ids=["beyond-cap", "ends-at-cap", "straddles-cap", "at-start"])
@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_codex_marker_check_reads_only_the_first_mib_of_each_stream(tmp_path, marker_end, expected, stream):
    marker = SANDBOX_MARKER.encode()
    payload = b"x" * (marker_end - len(marker)) + marker + b"\n" + b"y" * 4096
    payload += b"z" * 3 * CAPTURE_CAP
    env, logs = codex_env(tmp_path, f'cat "@LOG@/payload.bin"{" >&2" if stream == "stderr" else ""}\nsleep 0.2\n'
                          'for F in $(find "$TMPDIR" -type f); do wc -c < "$F"; done > "@LOG@/capture.sizes"\n')
    (logs / "payload.bin").write_bytes(payload)
    result = run_codex_runner(tmp_path, env)
    assert result.returncode == expected, stderr_lines(result)[-3:]
    assert (SANDBOX_ERROR in stderr_lines(result)) is (expected == 4)
    sizes = [int(size) for size in (logs / "capture.sizes").read_text().split()]
    assert len(sizes) >= 2 and max(sizes) <= CAPTURE_CAP, sizes
    if stream == "stdout":
        assert result.stdout == payload
    else:
        assert payload in result.stderr


def test_codex_run_writes_no_lane_marker_inside_an_autopilot_loop(tmp_path):
    project = git_repo(tmp_path / "project")
    autopilot = project / "docs" / "dev" / "project-management" / "autopilot"
    autopilot.mkdir(parents=True)
    (autopilot / "state.json").write_text("{}\n")
    env, logs = codex_env(tmp_path, f'ls -R "{project}" > "@LOG@/during.ls"\n')
    result = run_codex_runner(tmp_path, env, extra={"_AUTOPILOT_LOOP": "1"}, cwd=project)
    assert result.returncode == 0, stderr_lines(result)
    during = (logs / "during.ls").read_text()
    assert "state.json" in during
    assert "lanes" not in during
    assert list(project.rglob("lanes")) == []
    assert sorted(p.name for p in autopilot.iterdir()) == ["state.json"]


@pytest.mark.parametrize(("extra", "refused"), [
    ({"AUTOPILOT_DISPATCH_DEPTH": "1"}, True),
    ({"AUTOPILOT_DISPATCH_DEPTH": "3"}, True),
    ({"CODEX_SESSION_ID": "sess-1"}, True),
    ({"COPILOT_CLI": "1"}, True),
    ({"AUTOPILOT_DISPATCH_DEPTH": "0"}, False),
    ({}, False),
], ids=["depth-1", "depth-3", "codex-session", "copilot-cli", "depth-0", "clean"])
def test_codex_nested_dispatch_is_refused_with_exit_3(tmp_path, extra, refused):
    env, logs = codex_env(tmp_path, "echo nested-check-output\n")
    result = run_codex_runner(tmp_path, env, extra=extra)
    err = result.stderr.decode(errors="replace")
    assert result.returncode == (3 if refused else 0), err
    assert ("refusing nested dispatch" in err) is refused
    assert SANDBOX_ERROR not in err
    assert (recorded_argv(logs, "codex") is None) is refused
    if not refused:
        assert (logs / "codex.depth").read_text() == "1"


@pytest.mark.parametrize(("flags", "expected"), [
    ([], ["--sandbox", "read-only"]),
    (["-m", "gpt-5.1-codex", "-d", "/work/one"], ["-m", "gpt-5.1-codex", "--sandbox", "read-only", "--add-dir", "/work/one"]),
    (["-m", "o4-mini", "-a", "-s", "-d", "/work/one", "-d", "/work/two"],
     ["-m", "o4-mini", "--sandbox", "workspace-write", "--add-dir", "/work/one", "--add-dir", "/work/two"]),
], ids=["no-flags", "model-and-dir", "model-allow-silent-two-dirs"])
def test_codex_kept_flags_reach_codex_argv(tmp_path, flags, expected):
    env, logs = codex_env(tmp_path)
    result = run_codex_runner(tmp_path, env, flags, prompt="Flag prompt.\n")
    assert result.returncode == 0, stderr_lines(result)
    assert recorded_argv(logs, "codex") == ["exec", "--skip-git-repo-check", *expected, "-"]
    assert (logs / "codex.stdin").read_text() == "Flag prompt.\n"


def test_codex_output_flag_tees_both_streams_to_the_file_and_caller(tmp_path):
    env, logs = codex_env(tmp_path, 'echo "alpha-out"\necho "beta-err" >&2\n')
    out = tmp_path / "review-output.txt"
    result = run_codex_runner(tmp_path, env, ["-o", str(out)])
    assert result.returncode == 0, stderr_lines(result)
    assert sorted(out.read_text().splitlines()) == ["alpha-out", "beta-err"]
    assert b"alpha-out" in result.stdout
    assert b"beta-err" in result.stdout


def test_codex_thread_mode_writes_last_message_and_thread_id(tmp_path):
    env, logs = codex_env(tmp_path, THREAD_BODY)
    result = run_codex_runner(tmp_path, env, codex_mode_args("thread", tmp_path))
    assert result.returncode == 0, stderr_lines(result)
    argv = recorded_argv(logs, "codex")
    assert argv[argv.index("--output-last-message") + 1] == str(tmp_path / "out.txt")
    assert "--json" in argv
    assert (tmp_path / "out.txt").read_text() == "review text R1"
    assert (tmp_path / "thread-id.txt").read_text() == "thread-42"
    assert b"review text R1" in result.stdout
    assert b"thread.started" not in result.stdout


@pytest.mark.parametrize(("flags", "expected"), [
    ([], ["--model", "gpt-5.4"]),
    (["-m", "gpt-5.1", "-s", "-d", "/work/one"], ["--model", "gpt-5.1", "-s", "--add-dir", "/work/one"]),
    (["-a"], ["--model", "gpt-5.4", "--allow-all-tools"]),
    (["-y"], ["--model", "gpt-5.4", "--allow-all"]),
], ids=["default-model", "model-silent-dir", "allow-tools", "yolo"])
def test_codex_falls_back_to_copilot_when_codex_is_missing(tmp_path, flags, expected):
    env, logs = codex_env(tmp_path, codex=False, copilot=True, sandbox_rc=71)
    result = run_codex_runner(tmp_path, env, flags, prompt="Copilot prompt.\n")
    assert result.returncode == 0, stderr_lines(result)
    assert recorded_argv(logs, "copilot") == [*expected, "-p", "Copilot prompt.\n"]
    assert b"copilot-ran" in result.stdout


@pytest.mark.parametrize("case", ["missing-prompt-file", "blank-prompt", "emit-without-o", "resume-without-o", "no-cli"])
def test_codex_usage_errors_exit_1_without_running_codex(tmp_path, case):
    env, logs = codex_env(tmp_path, codex=case != "no-cli")
    args = {"missing-prompt-file": ["-f", str(tmp_path / "absent.md")], "emit-without-o": ["--emit-thread-id",
            str(tmp_path / "tid.txt")], "resume-without-o": ["--resume-thread", "thread-42"]}.get(case, [])
    prompt = {"missing-prompt-file": None, "blank-prompt": " \n\t\n"}.get(case, "Review the staged diff.\n")
    result = run_codex_runner(tmp_path, env, args, prompt=prompt)
    assert result.returncode == 1, stderr_lines(result)
    assert stderr_lines(result) != []
    assert recorded_argv(logs, "codex") is None
    assert list((tmp_path / "tmp").iterdir()) == []
    if case == "no-cli":
        assert "ERROR: neither 'codex' nor 'copilot' CLI found on PATH" in stderr_lines(result)


def test_codex_help_exits_0_without_running_codex(tmp_path):
    env, logs = codex_env(tmp_path)
    result = run_codex_runner(tmp_path, env, ["-h"], prompt=None)
    assert result.returncode == 0, stderr_lines(result)
    assert b"Usage:" in result.stdout
    assert recorded_argv(logs, "codex") is None


def test_codex_default_deadline_lets_a_four_second_codex_finish(tmp_path):
    env, logs = codex_env(tmp_path, "sleep 4\necho slow-codex-output\n")
    assert "AUTOPILOT_CODEX_TIMEOUT" not in env
    result = run_codex_runner(tmp_path, env)
    assert result.returncode == 0, stderr_lines(result)
    assert b"slow-codex-output" in result.stdout
    assert TIMEOUT_ERROR not in stderr_lines(result)


def test_codex_positional_prompt_reaches_codex_stdin(tmp_path):
    env, logs = codex_env(tmp_path)
    result = run_codex_runner(tmp_path, env, ["Positional review prompt."], prompt=None)
    assert result.returncode == 0, stderr_lines(result)
    assert recorded_argv(logs, "codex") == ["exec", "--skip-git-repo-check", "--sandbox", "read-only", "-"]
    assert (logs / "codex.stdin").read_text() == "Positional review prompt."


@pytest.mark.parametrize("resume_rc", [0, 9], ids=["resume-ok", "resume-fails"])
def test_codex_resume_thread_resumes_the_file_id_and_falls_back_to_one_fresh_run(tmp_path, resume_rc):
    env, logs = codex_env(tmp_path, f'echo "$*" >> "@LOG@/calls.txt"\nif [ "$2" = resume ]; then\n'
                          f'    printf resumed > "$LAST"; exit {resume_rc}\nfi\nprintf fresh > "$LAST"\n')
    id_file, out = tmp_path / "resume-id.txt", tmp_path / "out.txt"
    id_file.write_text("  thread-old \nthread-other\n")
    result = run_codex_runner(tmp_path, env, ["-o", str(out), "--resume-thread", str(id_file)])
    tail = f"--json --output-last-message {out} -"
    resume = f"exec resume thread-old --skip-git-repo-check -c sandbox_mode=read-only {tail}"
    fresh = f"exec --skip-git-repo-check --sandbox read-only {tail}"
    calls = (logs / "calls.txt").read_text().splitlines()
    assert result.returncode == 0, stderr_lines(result)
    assert calls == ([resume] if resume_rc == 0 else [resume, fresh])
    assert result.stdout == (b"resumed" if resume_rc == 0 else b"fresh")
    warning = "WARNING: codex resume failed (exit 9); retrying with a fresh session"
    assert (warning in stderr_lines(result)) is (resume_rc != 0)
    assert (logs / "codex.stdin").read_text() == "Review the staged diff.\n"
    assert list((tmp_path / "tmp").iterdir()) == []


def test_codex_thread_mode_clears_a_stale_thread_id_when_no_thread_starts(tmp_path):
    env, logs = codex_env(tmp_path, 'printf "%s" "review text R2" > "$LAST"\necho \'{"type":"turn.completed"}\'\n')
    thread_file = tmp_path / "thread-id.txt"
    thread_file.write_text("old-id")
    result = run_codex_runner(tmp_path, env, codex_mode_args("thread", tmp_path))
    assert result.returncode == 0, stderr_lines(result)
    assert thread_file.read_text() == ""
    assert "WARNING: no thread.started event; thread id not captured" in stderr_lines(result)
    assert result.stdout == b"review text R2"


@pytest.mark.parametrize("no_mise", [True, False], ids=["no-mise-set", "no-mise-unset"])
def test_codex_mise_path_prepend_runs_only_without_autopilot_no_mise(tmp_path, no_mise):
    env, logs = codex_env(tmp_path, "echo fake-bin-codex\n")
    mise_bin = tmp_path / "mise-bin"
    mise_bin.mkdir()
    write_exe(mise_bin / "codex", "#!/bin/bash\ncat > /dev/null\necho mise-codex\n")
    write_exe(tmp_path / "fake-bin" / "mise",
              f"#!/bin/bash\necho \"$*\" >> \"{logs}/mise.calls\"\necho \"export PATH='{mise_bin}'\"\n")
    if not no_mise:
        env = {key: value for key, value in env.items() if key != "AUTOPILOT_NO_MISE"}
    result = run_codex_runner(tmp_path, env)
    assert result.returncode == 0, stderr_lines(result)
    assert (logs / "mise.calls").exists() is not no_mise
    assert (b"mise-codex" in result.stdout) is not no_mise
    assert (recorded_argv(logs, "codex") is not None) is no_mise


# --- skill header, markers, placeholders and controller entry ---------------------------------


@pytest.mark.parametrize("skill", SKILL_NAMES)
def test_every_skill_has_the_portable_header(skill):
    assert header_errors(adapted_skill_dir(skill)) == []


@pytest.mark.parametrize("skill", SKILL_NAMES)
def test_lifecycle_text_sits_only_in_marked_sections(skill):
    assert lifecycle_errors(adapted_skill_dir(skill)) == []


@pytest.mark.parametrize("skill", SKILL_NAMES)
def test_no_host_placeholders_outside_marked_sections(skill):
    assert placeholder_errors(adapted_skill_dir(skill)) == []


@pytest.mark.parametrize("skill", SKILL_NAMES)
def test_controller_entry_markers_match_capabilities_in_each_skill(skill):
    assert marker_errors(adapted_skill_dir(skill), CAPABILITIES) == []


def test_portable_header_check_accepts_the_exact_header_and_rejects_near_misses(tmp_path):
    work = write_skill(tmp_path / "a", "work", "\n## Steps\n\nRun it.\n")
    fast_track = write_skill(tmp_path / "b", "fast-track", "")
    assert header_errors(work) == [] and header_errors(fast_track) == []
    assert not skill_is_gated(work)
    header = portable_header("work")
    assert "(skill `work`)" in header and "<skill>" not in header
    near_misses = {
        "one-byte": header.replace("three bases", "three basis"),
        "missing-bullet": header.replace("- `ovcaq-required`: print the command's `refusal` string and stop.\n", ""),
        "other-skill": portable_header("fast-track"),
        "leading-blank-line": "\n" + header,
        "absent": "## Steps\n",
    }
    for case, text in near_misses.items():
        assert text != header, case
        (work / "SKILL.md").write_text("---\nname: work\n---\n" + text + "\n## Steps\n")
        assert header_errors(work) == ["work/SKILL.md: body does not start with the portable header"], case
    (work / "SKILL.md").write_text(header + "\n## Steps\n")
    assert header_errors(work), "a header without frontmatter is not right after the frontmatter"


def test_old_gate_skill_is_reported_as_gated_and_fails_the_header_check(tmp_path):
    assert [name for name in SKILL_NAMES if skill_is_gated(SKILLS / name)] == []
    old = "d2070148ef3f7260ca19591d66518909f4c503aa:plugins/autopilot/skills/use-sonnet/SKILL.md"  # still gated
    data = subprocess.run(["git", "-C", str(SKILLS), "show", old], capture_output=True, check=True, timeout=60).stdout
    end = data.index(b"\n---\n", 4) + len(b"\n---\n")
    skill_dir = tmp_path / "work"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_bytes(b"---\nname: work\n---\n" + data[end:end + OLD_GATE_SIZE] + b"\n## Steps\n")
    assert skill_is_gated(skill_dir)
    assert header_errors(skill_dir) == ["work/SKILL.md: body does not start with the portable header"]


def test_lifecycle_scan_accepts_tokens_under_either_marker_form(tmp_path):
    body = ("\n## Queue\n\n" + REQUIRES_QUEUE + "\nRun `statectl task-add`.\n\n### Detail\n\nThen task-done.\n"
            "\n## Loop\n\n" + POLICY_LOOP + "\n```bash\n# _AUTOPILOT_LOOP is set by autoclaude\n"
            "export _AUTOPILOT_LOOP=1\n```\n\n## Plain\n\nNo lifecycle words: state-json, taskadd, phase done.\n")
    notes = "# Notes\n\n## Loop\n\n" + POLICY_LOOP + "\nstate.json\n"
    skill_dir = write_skill(tmp_path, "work", body, {"notes.md": notes})
    assert lifecycle_errors(skill_dir) == []


@pytest.mark.parametrize("body, references, where", [
    ("\n## Plain\n\nWrite state.json here.\n", {}, "work/SKILL.md:"),
    ("\n## Queue\n\nIntro first.\n\n" + REQUIRES_QUEUE + "\nstatectl\n", {}, "work/SKILL.md:"),
    ("\n## Queue\n\n" + REQUIRES_QUEUE + "\nok\n\n## Next\n\nrecord-store\n", {}, "work/SKILL.md:"),
    ("\n## Queue\n\n> Requires: `work.queue` (controller-required)\n\ntask-start\n", {}, "work/SKILL.md:"),
    ("\n## Plain\n\nNothing.\n", {"notes.md": "# Notes\n\nphase-done\n"}, "work/references/notes.md:"),
    ("\n## Plain\n\n```bash\nstatectl task-add 3\n```\n", {}, "work/SKILL.md:"),
    ("\n## Plain\n\n```bash\n# Queue\n\n" + REQUIRES_QUEUE + "statectl\n```\n", {}, "work/SKILL.md:"),
    ("\n## Run\n\nIntro.\n\n> Requires: `use-sonnet.run` (unavailable).\n\nstatectl\n", {}, "work/SKILL.md:"),
    ("\n# Work\n\n" + REQUIRES_QUEUE + "\nstatectl\n", {}, "work/SKILL.md:"),
], ids=["unmarked", "marker-not-first", "sibling-section", "marker-without-period", "reference-file",
        "fenced-token", "fenced-hash-is-no-heading", "mid-section-marker", "h1-marker-is-file-level"])
def test_lifecycle_scan_rejects_tokens_outside_marked_sections(tmp_path, body, references, where):
    errors = lifecycle_errors(write_skill(tmp_path, "work", body, references))
    assert len(errors) == 1 and errors[0].startswith(where), errors


@pytest.mark.parametrize("token", LIFECYCLE_TOKENS)
def test_every_lifecycle_token_needs_a_marker(tmp_path, token):
    assert lifecycle_errors(write_skill(tmp_path, "work", f"\n## Plain\n\nUse {token} now.\n"))


def test_placeholder_scan_allows_marked_sections_and_the_allowlisted_probe_only(tmp_path):
    probe = "~/.claude/workflows/review-fanout.workflow.js"
    body = (f"\n## Probe\n\nCheck `{probe}`.\n\n## Host\n\n" + REQUIRES_QUEUE
            + "\nRun ${CLAUDE_PLUGIN_ROOT}/x.py in ${CLAUDE_SKILL_DIR} with ~/.claude/settings.json.\n"
            "\n## Other\n\nNotes live in ~/.claudex/notes.\n")
    skill_dir = write_skill(tmp_path, "fast-track", body, {"lane-dispatch.md": f"# Lane\n\nSee {probe}.\n"})
    assert placeholder_errors(skill_dir) == []


@pytest.mark.parametrize("skill, text, reference, found", [
    ("work", "Run ${CLAUDE_PLUGIN_ROOT}/scripts/x.py.", None, "${CLAUDE_PLUGIN_ROOT}"),
    ("work", "Open ${CLAUDE_SKILL_DIR}/a.md.", None, "${CLAUDE_SKILL_DIR}"),
    ("work", "Edit ~/.claude/settings.json now.", None, "~/.claude/settings.json"),
    ("work", "Check ~/.claude/workflows/review-fanout.workflow.js.", None,
     "~/.claude/workflows/review-fanout.workflow.js"),
    ("fast-track", "Nothing here.", "See ~/.claude/workflows/review-fanout.workflow.js.",
     "~/.claude/workflows/review-fanout.workflow.js"),
    ("fast-track", "Check ~/.claude/workflows/review-fanout.workflow.js.bak today.", None,
     "~/.claude/workflows/review-fanout.workflow.js.bak"),
    ("work", "```bash\npython3 ${CLAUDE_PLUGIN_ROOT}/scripts/x.py\n```", None, "${CLAUDE_PLUGIN_ROOT}"),
], ids=["plugin-root", "skill-dir", "home-claude", "probe-in-other-skill", "probe-in-other-file", "probe-near-miss",
        "fenced-placeholder"])
def test_placeholder_scan_rejects_host_paths_outside_marked_sections(tmp_path, skill, text, reference, found):
    references = {"other.md": f"# Other\n\n{reference}\n"} if reference else {}
    errors = placeholder_errors(write_skill(tmp_path, skill, f"\n## Plain\n\n{text}\n", references))
    assert len(errors) == 1 and errors[0].endswith(f": {found} outside a marked section"), errors
    assert errors[0].startswith(f"{skill}/references/other.md:" if reference else f"{skill}/SKILL.md:")


def test_marker_check_accepts_markers_that_match_the_contract(tmp_path):
    work = write_skill(tmp_path / "a", "work", "\n## Queue\n\n" + REQUIRES_QUEUE + "\nstatectl\n"
                       "\n## Handoff\n\n> Policy reference: `work.handoff` (controller-required); not executable here.\n"
                       "\n## Loop\n\n" + POLICY_LOOP)
    fast_track = write_skill(tmp_path / "b", "fast-track", "\n## Record\n\n"
                             "> Requires: `fast-track.record` (controller-required).\n")
    review_plan = write_skill(tmp_path / "c", "review-plan", "\n## Review\n\nNo markers needed.\n")
    assert marker_errors(work, CAPABILITIES) == []
    assert marker_errors(fast_track, CAPABILITIES) == []
    assert marker_errors(review_plan, CAPABILITIES) == []


@pytest.mark.parametrize("skill, extra, expected", [
    ("work", "> Requires: `work.queues` (controller-required).", "marker `work.queues` (controller-required)"),
    ("work", "> Requires: `work.queue` (ovcaq-required).", "marker `work.queue` (ovcaq-required)"),
    ("work", "> Requires: `work.task` (local).", "marker `work.task` (local)"),
    ("work", "> Policy reference: `run-autopilot.loop` (controller-required); not executable here.",
     "marker `run-autopilot.loop` (controller-required)"),
    ("use-sonnet", "Plain text.", "use-sonnet: no section marker names use-sonnet.run"),
    ("use-sonnet", "Intro.\n\n> Requires: `use-sonnet.run` (unavailable).",
     "use-sonnet: no section marker names use-sonnet.run"),
], ids=["unknown-id", "wrong-availability", "local-id", "ovcaq-as-controller", "missing-own-id",
        "mid-section-marker"])
def test_marker_check_rejects_markers_that_disagree_with_the_contract(tmp_path, skill, extra, expected):
    own = {"work": "\n## Queue\n\n" + REQUIRES_QUEUE
           + "\n## Handoff\n\n> Requires: `work.handoff` (controller-required).\n"}.get(skill, "")
    errors = marker_errors(write_skill(tmp_path, skill, own + f"\n## Extra\n\n{extra}\n"), CAPABILITIES)
    assert len(errors) == 1 and expected in errors[0], errors
    if skill == "work":
        no_handoff = write_skill(tmp_path / "x", "work", "\n## Queue\n\n" + REQUIRES_QUEUE)
        assert marker_errors(no_handoff, CAPABILITIES) == ["work: no section marker names work.handoff"]


def test_ovcaq_refusals_and_unavailable_fallbacks_follow_the_contract():
    ovcaq = [command for command in CAPABILITIES if command["availability"] == "ovcaq-required"]
    unavailable = [command for command in CAPABILITIES if command["availability"] == "unavailable"]
    assert ovcaq and unavailable
    assert availability_contract_errors(CAPABILITIES) == []
    assert availability_contract_errors([]) == []
    loop, sonnet = copy.deepcopy(ovcaq[0]), copy.deepcopy(unavailable[0])
    for refusal in ("controller-required: needs the AP controller.", "ovcaq-required:no space", None):
        assert availability_contract_errors([sonnet, {**loop, "refusal": refusal}]) == [
            f"{loop['id']}: refusal must start with 'ovcaq-required: '"]
    assert availability_contract_errors([loop, {**sonnet, "fallback": None}]) == [
        f"{sonnet['id']}: unavailable command has no fallback"]


def test_controller_required_commands_refuse_before_touching_state(tmp_path):
    commands = [command["id"] for command in CAPABILITIES if command["availability"] == "controller-required"]
    assert len(commands) > 1
    project = tmp_path / "project"
    state = project / "docs" / "dev" / "project-management" / "autopilot" / "state.json"
    state.parent.mkdir(parents=True)
    state.write_bytes(b'{"phase": "work", "next_phase": "review", "tasks": [1, 2]}\n')

    def tree() -> dict:
        return {path.relative_to(tmp_path): path.read_bytes() if path.is_file() else None
                for path in tmp_path.rglob("*")}

    before = tree()
    for command in commands:
        result = subprocess.run([sys.executable, str(SCRIPTS / "autopilot.py"), "--controller-action", command],
                                cwd=project, capture_output=True, text=True, timeout=30)
        assert result.returncode == 3, (command, result.stderr)
        lines = result.stdout.splitlines()
        assert len(lines) == 1, (command, result.stdout)
        assert json.loads(lines[0]) == {"schema_version": 1, "ok": False, "error": "controller-required",
                                        "operation": command}
        assert tree() == before, command


def test_completion_review_requires_fresh_session_and_lane():
    assert entry_errors(RWC / "SKILL.md") == []
