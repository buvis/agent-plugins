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


def test_prompt_cap_and_plan_constants_are_pinned():
    assert reports.PROMPT_CAP_BYTES == 50000
    assert reports.PROMPT_PLAN_BYTES == 45000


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
    files = {
        "one.md": content_rendering_to(20000, "one.md"),
        "two.md": content_rendering_to(21000, "two.md"),
    }
    groups = reports.split_by_prompt_bytes(FIXED, files, CONTEXT, limit=60000)
    assert sorted(path for group in groups for path in group) == ["one.md", "two.md"]
    for group in groups:
        size = rendered_size({path: files[path] for path in group})
        assert size <= reports.PROMPT_CAP_BYTES
        assert size <= 60000


def test_split_honours_the_limit_the_caller_passes():
    files = {"mid.md": content_rendering_to(48000, "mid.md")}
    with pytest.raises(ValueError):
        reports.split_by_prompt_bytes(FIXED, files, CONTEXT)
    assert reports.split_by_prompt_bytes(FIXED, files, CONTEXT, limit=60000) == [["mid.md"]]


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


def build_staged(shared: Path, artifacts: list[tuple[str, Path]], named: list[str]) -> dict[str, Any]:
    shared.mkdir(parents=True, exist_ok=True)
    rows = []
    for kind, path in artifacts:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(BODIES[kind], encoding="utf-8")
        rows.append({"kind": kind, "path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    prompt = shared / PROMPT_NAME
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


def test_blind_staging_refuses_two_named_artifacts_with_the_same_basename(tmp_path):
    shared, blind = roots(tmp_path, "clash")
    prd, rubric = shared / "a" / "spec.md", shared / "b" / "spec.md"
    staged = build_staged(shared, [("prd", prd), ("rubric", rubric)], [str(prd), str(rubric)])
    with pytest.raises(ValueError, match=re.escape("spec.md")):
        reports.stage_blind_inputs(staged, blind)
    assert not blind.exists()


def test_blind_staging_refuses_a_named_artifact_sharing_the_prompt_basename(tmp_path):
    shared, blind = roots(tmp_path, "self")
    prd, rubric = shared / "a" / "spec.md", shared / "b" / PROMPT_NAME
    staged = build_staged(shared, [("prd", prd), ("rubric", rubric)], [str(prd), str(rubric)])
    with pytest.raises(ValueError, match=re.escape(PROMPT_NAME)):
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


def test_blind_staging_refuses_a_non_blind_artifact_named_by_its_resolved_path(tmp_path):
    shared, blind = roots(tmp_path, "resolved-bad")
    _, via = symlinked_store(shared)
    prd, diff = shared / "spec.md", via / "review-diff-s1.diff"
    assert "review-diff" not in review_stage.BLIND_KINDS
    staged = build_staged(shared, [("prd", prd), ("review-diff", diff)], [])
    resolved = str(diff.resolve())
    assert resolved != str(diff)
    Path(staged["prompts"]["blake"]).write_text(
        f"You are Blake.\nRead {prd} first.\nRead {resolved} next.\nEnd of prompt.\n", encoding="utf-8",
    )
    with pytest.raises(ValueError, match=re.escape("review-diff-s1.diff")):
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


def test_blind_staging_copies_a_blind_artifact_named_by_its_resolved_path(tmp_path):
    shared, blind = roots(tmp_path, "resolved-good")
    _, via = symlinked_store(shared)
    prd, diff = via / "spec.md", shared / "review-diff-s1.diff"
    staged = build_staged(shared, [("prd", prd), ("review-diff", diff)], [])
    resolved = str(prd.resolve())
    assert resolved != str(prd)
    Path(staged["prompts"]["blake"]).write_text(
        f"You are Blake.\nRead {resolved} for the spec.\nEnd of prompt.\n", encoding="utf-8",
    )
    result = reports.stage_blind_inputs(staged, blind)
    copies = [Path(p) for p in result["files"]]
    assert [helpers.text(p) for p in copies] == [BODIES["prd"]]
    assert blind.resolve() in copies[0].resolve().parents
    rewritten = helpers.text(result["prompt"])
    assert str(copies[0]) in rewritten
    assert resolved not in rewritten
    assert str(prd) not in rewritten
    assert rewritten.startswith("You are Blake.\n")
    assert rewritten.endswith("End of prompt.\n")
    assert files_under(blind) == {copies[0].resolve(), Path(result["prompt"]).resolve()}
