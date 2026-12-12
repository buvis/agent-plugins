"""Design §7 blind_input_exclusion: Blake's staged prompt and his separate
blind root carry no builder narrative, and stage_blind_inputs refuses a
non-blind artifact."""

from __future__ import annotations

import hashlib
import importlib
import re
import sys
from pathlib import Path
from typing import Any

import pytest
import test_review_helpers as helpers

SCRIPTS = helpers.SCRIPTS
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

reports = importlib.import_module("reports")
review_stage = importlib.import_module("review_stage")

stage = helpers.stage
root = helpers.root

TASKS = [
    {
        "id": 1,
        "name": "TASK-ROW-MARKER-b7e1 parse ledger",
        "status": "done",
        "commit": "abc1234",
        "description": "TASK-DESC-MARKER-d8f2 builder notes",
        "companions": [],
    },
    {
        "id": 2,
        "name": "TASK-ROW-MARKER-c9a3 wire ledger",
        "status": "done",
        "commit": "def5678",
        "description": "second row",
        "companions": [1],
    },
]
SENTINELS = (
    "DESIGN-MARKER-7f3a",
    "CONTEXT-MARKER-91c2",
    "DIFF-MARKER-55d0",
    "PACK-MARKER-a1b2",
    "SETTLED-MARKER-c3d4",
    "PRIOR-FINDINGS-MARKER-e5f6",
    "TASK-ROW-MARKER-b7e1",
    "TASK-ROW-MARKER-c9a3",
    "TASK-DESC-MARKER-d8f2",
)
# Sentinels the shared staging carries for the non-blind jobs (proves they were supplied).
STAGED_SENTINELS = (
    "DESIGN-MARKER-7f3a",
    "CONTEXT-MARKER-91c2",
    "DIFF-MARKER-55d0",
    "PACK-MARKER-a1b2",
    "TASK-ROW-MARKER-b7e1",
    "TASK-ROW-MARKER-c9a3",
    "TASK-DESC-MARKER-d8f2",
)


def shared_root(project: Path, cycle: str) -> Path:
    return project / "docs" / "dev" / "tmp" / f"00019-review-review-{cycle}"


def blind_root(project: Path, cycle: str) -> Path:
    return project / "docs" / "dev" / "tmp" / f"00019-review-blind-{cycle}"


def artifact_path(staged: dict[str, Any], kind: str) -> str:
    paths = [row["path"] for row in staged["artifacts"] if row["kind"] == kind]
    assert len(paths) == 1, (kind, paths)
    return paths[0]


def files_under(base: Path) -> set[Path]:
    return {p.resolve() for p in base.rglob("*") if p.is_file()}


@pytest.mark.parametrize(("case", "cycle"), [("full-clean", "c1"), ("fast-track-clean", "ft2")])
def test_blake_prompt_excludes_builder_narrative(stage, root, case, cycle):
    context = helpers.context_for(helpers.PRD, case)
    staged = helpers.call(
        stage, root, cycle_id=cycle, expected_context=context,
        input_texts=helpers.texts_for(context, helpers.PRD), tasks=TASKS,
        artifact_root=shared_root(root, cycle),
    )
    assert staged["ok"] is True, staged
    assert {"alice", "blake"} <= set(staged["prompts"])
    blake_path = staged["prompts"]["blake"]
    shared_text = "".join(
        helpers.text(row["path"]) for row in staged["artifacts"] if row["path"] != blake_path
    )
    blake = helpers.text(blake_path)
    for sentinel in STAGED_SENTINELS:
        assert sentinel in shared_text, f"{sentinel} never reached the shared staging"
    for sentinel in SENTINELS:
        assert sentinel not in blake, sentinel
    assert "literal heading inside the actual PRD" in blake
    for row in staged["artifacts"]:
        path = Path(row["path"])
        if row["path"] in blake or path.name in blake:
            assert row["kind"] in review_stage.BLIND_KINDS, row
    alice = helpers.text(staged["prompts"]["alice"])
    assert artifact_path(staged, "review-diff") in alice
    assert artifact_path(staged, "review-context") in alice


def test_blind_root_holds_no_builder_narrative(stage, root):
    shared, blind = shared_root(root, "c1"), blind_root(root, "c1")
    staged = helpers.call(stage, root, tasks=TASKS, artifact_root=shared)
    assert staged["ok"] is True, staged
    result = reports.stage_blind_inputs(staged, blind)
    inside = files_under(blind)
    prompt = Path(result["prompt"])
    assert prompt.resolve() in inside
    for path in inside:
        body = helpers.text(path)
        for sentinel in SENTINELS:
            assert sentinel not in body, (path, sentinel)
    assert not inside & files_under(shared)
    assert shared.resolve() not in blind.resolve().parents
    assert blind.resolve() not in shared.resolve().parents
    rewritten = helpers.text(prompt)
    assert rewritten == helpers.text(staged["prompts"]["blake"])
    for row in staged["artifacts"]:
        assert row["path"] not in rewritten, row
    assert str(shared.resolve()) not in rewritten
    for copied in result["files"]:
        assert blind.resolve() in Path(copied).resolve().parents
    for kind, marker in (("review-diff", "DIFF-MARKER-55d0"), ("review-context", "CONTEXT-MARKER-91c2")):
        kept = Path(artifact_path(staged, kind))
        assert kept.resolve().parent == shared.resolve()
        assert marker in helpers.text(kept)
        assert str(kept) in helpers.text(staged["prompts"]["alice"])


# --- synthetic staged dicts: copy only the blind artifacts Blake's prompt names ---------------


BODIES = {
    "prd": "spec body PRD-BODY-11aa",
    "rubric": "rubric body RUBRIC-BODY-22bb",
    "review-prd": "rendered prd REVIEW-PRD-BODY-33cc",
    "review-diff": "diff body DIFF-BODY-44dd",
    "review-context": "context body CONTEXT-BODY-55ee",
    "review-prd-raw": "raw prd REVIEW-PRD-RAW-BODY-66ff",
    "review-tasks": "task table REVIEW-TASKS-BODY-7700",
    "review-pack": "pack body REVIEW-PACK-BODY-8811",
    "prompt": "alice prompt ALICE-PROMPT-BODY-9922",
    "mystery-notes": "unknown kind MYSTERY-BODY-aa33",
}
# Every non-blind kind stage_review stages, plus a kind it never stages.
NON_BLIND_KINDS = (
    "review-diff", "review-prd", "review-prd-raw", "review-context", "review-tasks", "review-pack", "prompt",
    "mystery-notes",
)


def write_artifact(shared: Path, kind: str) -> dict[str, str]:
    suffix = ".diff" if kind == "review-diff" else ".md"
    stem = "alice-prompt" if kind == "prompt" else kind
    path = shared / f"{stem}-s1{suffix}"
    path.write_text(BODIES[kind], encoding="utf-8")
    return {"kind": kind, "path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def synthetic_staged(shared: Path, named: list[str], unnamed: list[str]) -> dict[str, Any]:
    shared.mkdir(parents=True)
    rows = [write_artifact(shared, kind) for kind in [*named, *unnamed]]
    lines = [f"Read {row['path']} for the {row['kind']} input." for row in rows[: len(named)]]
    prompt = shared / "blake-prompt-s1.md"
    prompt.write_text("You are Blake.\n" + "\n".join(lines) + "\nEnd of prompt.\n", encoding="utf-8")
    digest = hashlib.sha256(prompt.read_bytes()).hexdigest()
    rows.append({"kind": "prompt", "path": str(prompt), "sha256": digest})
    return {
        "schema_version": 1,
        "ok": True,
        "artifacts": rows,
        "prompts": {"blake": str(prompt)},
        "input_manifest": {"blake": []},
    }


def test_blind_root_copies_only_the_blind_artifacts_blakes_prompt_names(tmp_path):
    shared = tmp_path / "docs" / "dev" / "tmp" / "00099-x-review-s1"
    blind = tmp_path / "docs" / "dev" / "tmp" / "00099-x-blind-s1"
    staged = synthetic_staged(shared, ["prd", "rubric"], ["review-prd", "review-diff", "review-context"])
    originals = {row["kind"]: row["path"] for row in staged["artifacts"]}
    result = reports.stage_blind_inputs(staged, blind)
    copies = [Path(p) for p in result["files"]]
    assert len(copies) == 2
    assert sorted(helpers.text(p) for p in copies) == sorted([BODIES["prd"], BODIES["rubric"]])
    prompt = Path(result["prompt"])
    assert files_under(blind) == {p.resolve() for p in copies} | {prompt.resolve()}
    rewritten = helpers.text(prompt)
    assert rewritten.startswith("You are Blake.\n")
    assert rewritten.endswith("End of prompt.\n")
    for copy in copies:
        assert blind.resolve() in copy.resolve().parents
        assert str(copy) in rewritten
    for kind in ("prd", "rubric"):
        assert originals[kind] not in rewritten
        assert helpers.text(originals[kind]) == BODIES[kind]


def test_blind_root_of_a_prompt_naming_no_artifact_holds_only_the_prompt(tmp_path):
    shared = tmp_path / "docs" / "dev" / "tmp" / "00099-y-review-s1"
    blind = tmp_path / "docs" / "dev" / "tmp" / "00099-y-blind-s1"
    staged = synthetic_staged(shared, [], ["review-diff", "prd"])
    result = reports.stage_blind_inputs(staged, blind)
    assert result["files"] == []
    assert files_under(blind) == {Path(result["prompt"]).resolve()}
    assert helpers.text(result["prompt"]) == helpers.text(staged["prompts"]["blake"])


@pytest.mark.parametrize("bad_kind", NON_BLIND_KINDS)
def test_blind_root_refuses_non_blind_artifact(tmp_path, bad_kind):
    assert bad_kind not in review_stage.BLIND_KINDS
    shared = tmp_path / "docs" / "dev" / "tmp" / "00099-z-review-s1"
    blind = tmp_path / "docs" / "dev" / "tmp" / "00099-z-blind-s1"
    staged = synthetic_staged(shared, ["prd", bad_kind], ["rubric"])
    bad_row = staged["artifacts"][1]  # named second, after a blind prd that a lazy check copies first
    assert bad_row["kind"] == bad_kind
    with pytest.raises(ValueError, match=re.escape(Path(bad_row["path"]).name)):
        reports.stage_blind_inputs(staged, blind)
    assert not blind.exists()
