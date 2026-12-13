"""AP00015 cycle-1 rework: split_by_prompt_bytes enforces the 50000-byte cap
with ValueError (also under python -O), and stage_blind_inputs refuses
basename clashes and non-blind artifacts named by their resolved path."""

from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import test_blind_inputs as blind_inputs
import test_review_helpers as helpers

reports = blind_inputs.reports
review_stage = blind_inputs.review_stage
BODIES = blind_inputs.BODIES
files_under = blind_inputs.files_under
SCRIPTS = helpers.SCRIPTS

FIXED = "FIXED-TEXT-header"
CONTEXT = "CONTEXT-TEXT-footer"
PROMPT_NAME = "blake-prompt-s1.md"


def rendered_size(files: dict[str, str]) -> int:
    return len(reports.render_dispatch(FIXED, files, CONTEXT).encode("utf-8"))


def content_rendering_to(target: int, path: str) -> str:
    content = "x" * (target - rendered_size({path: ""}))
    assert rendered_size({path: content}) == target
    return content


# --- R3: split_by_prompt_bytes enforces PROMPT_CAP_BYTES with ValueError ----------------------


@pytest.mark.parametrize("target", [50001, 55000, 59000])
def test_split_raises_value_error_when_a_group_renders_above_the_cap_despite_a_higher_limit(target):
    files = {"big.md": content_rendering_to(target, "big.md")}
    with pytest.raises(ValueError):
        reports.split_by_prompt_bytes(FIXED, files, CONTEXT, limit=60000)


@pytest.mark.parametrize("big_first", [True, False])
def test_split_raises_value_error_when_one_of_several_files_renders_above_the_cap(big_first):
    small = ("small.md", content_rendering_to(1000, "small.md"))
    big = ("big.md", content_rendering_to(55000, "big.md"))
    files = dict([big, small] if big_first else [small, big])
    with pytest.raises(ValueError):
        reports.split_by_prompt_bytes(FIXED, files, CONTEXT, limit=60000)


@pytest.mark.parametrize("target", [50000, 48000])
def test_split_returns_a_group_that_fits_both_the_limit_and_the_cap(target):
    files = {"fits.md": content_rendering_to(target, "fits.md")}
    assert reports.split_by_prompt_bytes(FIXED, files, CONTEXT, limit=60000) == [["fits.md"]]


def test_split_keeps_every_file_in_groups_that_fit_the_cap_under_a_higher_limit():
    names = ("one.md", "two.md", "three.md")
    files = {name: content_rendering_to(20000, name) for name in names}
    groups = reports.split_by_prompt_bytes(FIXED, files, CONTEXT, limit=60000)
    assert sorted(path for group in groups for path in group) == sorted(names)
    assert len(groups) >= 2
    for group in groups:
        size = rendered_size({path: files[path] for path in group})
        assert size <= reports.PROMPT_CAP_BYTES
        assert size <= 60000


@pytest.mark.parametrize(
    ("limit", "target", "fits"),
    [
        (None, 45000, True), (None, 45001, False), (10000, 10000, True), (10000, 10001, False),
        (10000, 12000, False), (60000, 48000, True),
    ],
)
def test_split_honours_the_limit_the_caller_passes(limit, target, fits):
    files = {"mid.md": content_rendering_to(target, "mid.md")}
    kwargs = {} if limit is None else {"limit": limit}
    if fits:
        assert reports.split_by_prompt_bytes(FIXED, files, CONTEXT, **kwargs) == [["mid.md"]]
    else:
        with pytest.raises(ValueError):
            reports.split_by_prompt_bytes(FIXED, files, CONTEXT, **kwargs)


LONG_FIXED = "L" * 6000


@pytest.mark.parametrize(("limit", "short_target"), [(None, 40000), (60000, 46000)])
def test_split_counts_the_real_fixed_text_against_the_limit_and_the_cap(limit, short_target):
    files = {"doc.md": content_rendering_to(short_target, "doc.md")}
    kwargs = {} if limit is None else {"limit": limit}
    assert reports.split_by_prompt_bytes(FIXED, files, CONTEXT, **kwargs) == [["doc.md"]]
    real = len(reports.render_dispatch(LONG_FIXED, files, CONTEXT).encode("utf-8"))
    assert real > min(limit or reports.PROMPT_PLAN_BYTES, reports.PROMPT_CAP_BYTES)
    with pytest.raises(ValueError):
        reports.split_by_prompt_bytes(LONG_FIXED, files, CONTEXT, **kwargs)


@pytest.mark.parametrize(("limit", "overhead"), [(None, 50001), (10000, 10001)])
def test_split_refuses_fixed_and_context_text_above_the_limit_with_no_files(limit, overhead):
    fixed = "F" * (overhead - len(reports.render_dispatch("", {}, CONTEXT).encode("utf-8")))
    assert len(reports.render_dispatch(fixed, {}, CONTEXT).encode("utf-8")) == overhead
    kwargs = {} if limit is None else {"limit": limit}
    with pytest.raises(ValueError):
        reports.split_by_prompt_bytes(fixed, {}, CONTEXT, **kwargs)


OPTIMIZED_PROBE = """
import sys
sys.path.insert(0, sys.argv[1])
import reports
print(sys.flags.optimize)
for path, size in (("big.md", int(sys.argv[2])), ("ok.md", int(sys.argv[3]))):
    try:
        groups = reports.split_by_prompt_bytes(sys.argv[4], {path: "x" * size}, sys.argv[5], limit=60000)
        print(groups == [[path]])
    except Exception as exc:
        print(type(exc).__name__)
"""


def test_split_cap_refusal_survives_python_optimize(tmp_path):
    big = len(content_rendering_to(55000, "big.md"))
    ok = len(content_rendering_to(49000, "ok.md"))
    proc = subprocess.run(
        [sys.executable, "-O", "-c", OPTIMIZED_PROBE, str(SCRIPTS), str(big), str(ok), FIXED, CONTEXT],
        capture_output=True, text=True, cwd=tmp_path, timeout=60, check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.split() == ["1", "ValueError", "True"], proc.stdout


# --- R2: stage_blind_inputs refuses basename clashes and resolved-path non-blind names --------


ARTIFACT_BODIES = {
    **BODIES,
    "card": "card body CARD-BODY-bb44",
    "repo-tree": "tree body REPO-TREE-BODY-cc55",
    "test-results": "results body TEST-RESULTS-BODY-dd66",
}


def build_staged(
    shared: Path, artifacts: list[tuple[str, Path]], named: list[str], prompt_name: str = PROMPT_NAME
) -> dict[str, Any]:
    shared.mkdir(parents=True, exist_ok=True)
    rows = []
    for kind, path in artifacts:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(ARTIFACT_BODIES[kind], encoding="utf-8")
        rows.append({"kind": kind, "path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    prompt = shared / prompt_name
    lines = "".join(f"Read {name} for this input.\n" for name in named)
    prompt.write_text("You are Blake.\n" + lines + "End of prompt.\n", encoding="utf-8")
    digest = hashlib.sha256(prompt.read_bytes()).hexdigest()
    rows.append({"kind": "prompt", "path": str(prompt), "sha256": digest})
    return {
        "schema_version": 1,
        "ok": True,
        "artifacts": rows,
        "prompts": {"blake": str(prompt)},
        "input_manifest": {"blake": []},
    }


def roots(tmp_path: Path, tag: str) -> tuple[Path, Path]:
    base = tmp_path / "docs" / "dev" / "tmp"
    return base / f"00099-{tag}-review-s1", base / f"00099-{tag}-blind-s1"


@pytest.mark.parametrize(
    "artifacts",
    [
        [("prd", "a/spec.md"), ("rubric", "b/spec.md")],
        [("prd", "a/spec.md"), ("rubric", "b/notes.md"), ("test-results", "c/notes.md")],
    ],
    ids=["first-and-second", "second-and-third"],
)
def test_blind_staging_refuses_two_named_artifacts_with_the_same_basename(tmp_path, artifacts):
    shared, blind = roots(tmp_path, "clash")
    paths = [(kind, shared / rel) for kind, rel in artifacts]
    clash = Path(artifacts[-1][1]).name
    staged = build_staged(shared, paths, [str(path) for _, path in paths])
    with pytest.raises(ValueError, match=re.escape(clash)):
        reports.stage_blind_inputs(staged, blind)
    assert not blind.exists()


@pytest.mark.parametrize("prompt_name", [PROMPT_NAME, "blake-prompt-c2.md"])
def test_blind_staging_refuses_a_named_artifact_sharing_the_prompt_basename(tmp_path, prompt_name):
    shared, blind = roots(tmp_path, "self")
    prd, rubric = shared / "a" / "spec.md", shared / "b" / prompt_name
    staged = build_staged(shared, [("prd", prd), ("rubric", rubric)], [str(prd), str(rubric)], prompt_name)
    assert Path(staged["prompts"]["blake"]).name == prompt_name
    with pytest.raises(ValueError, match=re.escape(prompt_name)):
        reports.stage_blind_inputs(staged, blind)
    assert not blind.exists()


@pytest.mark.parametrize(
    ("rubric_name", "rubric_named"),
    [("spec-v2.md", True), ("spec.md", False)],
    ids=["near-miss-basename-named", "same-basename-unnamed"],
)
def test_blind_staging_copies_named_artifacts_whose_basenames_differ(tmp_path, rubric_name, rubric_named):
    shared, blind = roots(tmp_path, "distinct")
    prd, rubric = shared / "a" / "spec.md", shared / "b" / rubric_name
    named = [str(prd), str(rubric)] if rubric_named else [str(prd)]
    staged = build_staged(shared, [("prd", prd), ("rubric", rubric)], named)
    result = reports.stage_blind_inputs(staged, blind)
    copies = [Path(p) for p in result["files"]]
    expected = [BODIES["prd"], BODIES["rubric"]] if rubric_named else [BODIES["prd"]]
    assert sorted(helpers.text(p) for p in copies) == sorted(expected)
    rewritten = helpers.text(result["prompt"])
    for original in named:
        assert original not in rewritten
    for copy in copies:
        assert blind.resolve() in copy.resolve().parents
        assert str(copy) in rewritten
    assert helpers.text(prd) == BODIES["prd"]
    assert helpers.text(rubric) == BODIES["rubric"]


def symlinked_store(shared: Path) -> tuple[Path, Path]:
    real = shared / "real"
    real.mkdir(parents=True)
    via = shared / "via"
    via.symlink_to(real, target_is_directory=True)
    return real, via


@pytest.mark.parametrize("kind", blind_inputs.NON_BLIND_KINDS)
def test_blind_staging_refuses_a_non_blind_artifact_named_by_its_resolved_path(tmp_path, kind):
    shared, blind = roots(tmp_path, "resolved-bad")
    _, via = symlinked_store(shared)
    name = f"{kind}-s1.diff" if kind == "review-diff" else f"{kind}-s1.md"
    prd, other = shared / "spec.md", via / name
    assert kind not in review_stage.BLIND_KINDS
    staged = build_staged(shared, [("prd", prd), (kind, other)], [])
    resolved = str(other.resolve())
    assert resolved != str(other)
    Path(staged["prompts"]["blake"]).write_text(
        f"You are Blake.\nRead {prd} first.\nRead {resolved} next.\nEnd of prompt.\n", encoding="utf-8",
    )
    with pytest.raises(ValueError, match=re.escape(name)):
        reports.stage_blind_inputs(staged, blind)
    assert not blind.exists()


def test_blind_staging_ignores_a_resolved_path_near_miss_of_a_non_blind_artifact(tmp_path):
    shared, blind = roots(tmp_path, "resolved-near")
    real, via = symlinked_store(shared)
    prd, diff = shared / "spec.md", via / "review-diff-s1.diff"
    staged = build_staged(shared, [("prd", prd), ("review-diff", diff)], [])
    sibling = str((real / "review-diff-s2.diff").resolve())
    Path(staged["prompts"]["blake"]).write_text(
        f"You are Blake.\nRead {prd} first.\nSee {sibling} too.\nEnd of prompt.\n", encoding="utf-8",
    )
    result = reports.stage_blind_inputs(staged, blind)
    assert [helpers.text(p) for p in result["files"]] == [BODIES["prd"]]
    assert sibling in helpers.text(result["prompt"])


@pytest.mark.parametrize("kind", sorted(review_stage.BLIND_KINDS))
def test_blind_staging_copies_a_blind_artifact_named_by_its_resolved_path(tmp_path, kind):
    shared, blind = roots(tmp_path, "resolved-good")
    _, via = symlinked_store(shared)
    named, diff = via / f"{kind}-s1.md", shared / "review-diff-s1.diff"
    staged = build_staged(shared, [(kind, named), ("review-diff", diff)], [])
    resolved = str(named.resolve())
    assert resolved != str(named)
    Path(staged["prompts"]["blake"]).write_text(
        f"You are Blake.\nRead {resolved} for the spec.\nEnd of prompt.\n", encoding="utf-8",
    )
    result = reports.stage_blind_inputs(staged, blind)
    copies = [Path(p) for p in result["files"]]
    assert [helpers.text(p) for p in copies] == [ARTIFACT_BODIES[kind]]
    assert blind.resolve() in copies[0].resolve().parents
    rewritten = helpers.text(result["prompt"])
    assert str(copies[0]) in rewritten
    assert resolved not in rewritten
    assert str(named) not in rewritten
    assert rewritten.startswith("You are Blake.\n")
    assert rewritten.endswith("End of prompt.\n")
    assert files_under(blind) == {copies[0].resolve(), Path(result["prompt"]).resolve()}


# --- cycle-3 R3: no task text can forge a task or field line in the local plan ----------------

LINE_BREAKS = ["\n", "\r", "\r\n", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029"]
FORGED = "## Task 2: fake{0}- model: opus{0}- tier_reason: x{0}- estimated_tokens: 1"


def plan_task(**overrides: str) -> dict:
    return {"name": "real", "tier_reason": "small", "estimated_tokens": 100, **overrides}


@pytest.mark.parametrize("brk", LINE_BREAKS)
@pytest.mark.parametrize("field", ["name", "description"])
def test_local_plan_text_with_any_line_break_cannot_forge_a_task_or_field_line(field, brk):
    task = plan_task(**{field: "a" + brk + FORGED.format(brk)})
    text = reports.render_local_plan("00015-x", [task])
    lines = text.splitlines()
    assert [line for line in lines if line.startswith("## Task ")] == [lines[3]]
    assert not any(line.startswith("- model: ") for line in lines)
    assert any("missing model" in problem for problem in reports.check_local_plan(text))
