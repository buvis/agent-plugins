"""The helper map generator applies an explicit AP00018 successor receipt.

README.md, CHANGELOG.md and the controller assets changed after AP00013, so a
successor receipt bound to a later revision owns them while the AP00013
receipt stays immutable. Shared synthetic builders live in
test_helper_provenance.py.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest
from controller_test_support import commit_all
from test_helper_provenance import (
    REFRESHED,
    ROOT,
    asset_row,
    by_key,
    canon,
    digest,
    encode,
    load_tool,
    make_repo,
    owner_row,
    run_tool,
    synthetic_map,
    valid_receipts,
)

REPORTS = "docs/dev/project-management/autopilot/reports/"
AP00013 = REPORTS + "00013-helper-delivery-receipts.json"
SUCCESSOR = REPORTS + "00018-v2-controller-delivery-receipts.json"
OVERRIDE = "reports/successor-override.json"
CONTRACT = "plugins/autopilot/contracts/controller-v1.json"
CONTROLLER = (
    "plugins/autopilot/controller/main.py",
    "plugins/autopilot/contracts/controller/state.json",
)
SHARED = REFRESHED[1:]
# Prefix, suffix and substring near-misses of controller paths are not
# controller assets.
NEAR_MISSES = (
    "plugins/autopilot/contracts/controller-v2.json",
    "plugins/autopilot/controllers/main.py",
    "plugins/autopilot/scripts/controller_shim.py",
    "docs/controller-notes.md",
)
NOT_APPLICABLE_GATE = {
    "status": "not-applicable",
    "operation": "none",
    "entry_point": None,
}
PLANNED = {
    "status": "planned",
    "artifact_id": None,
    "artifact_sha256": None,
    "tested_package_revision": None,
}
REVISIONS = ("c" * 40, "0123456789abcdef0123456789abcdef01234567")


@pytest.fixture(scope="module")
def tool() -> ModuleType:
    return load_tool()


def write_json(path: Path, data: object) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")
    return path.read_bytes()


def build_repo(root: Path, tag: str) -> Path:
    document = synthetic_map("4" * 40)
    for path in CONTROLLER + NEAR_MISSES:
        document["assets"].append({**asset_row(path), "evidence": dict(PLANNED)})
    document["authored_file_owners"] += [owner_row(p, "00018") for p in CONTROLLER]
    mapping = make_repo(root, "4" * 40, tag, document)
    for path in (CONTRACT, *NEAR_MISSES):
        write_json(root / path, {"tag": f"{tag} {path}"})
    write_json(root / AP00013, {**valid_receipts(), "package_revision": "a" * 40})
    return mapping


def valid_successor(root: Path, revision: str = REVISIONS[0]) -> dict:
    tests = (
        "tests/autopilot/test_controller_bundle.py",
        "tests/autopilot/test_helper_provenance_successor.py",
    )
    return {
        "schema_version": 1,
        "prd": "00018",
        "supersedes": {
            "artifact_id": AP00013,
            "artifact_sha256": digest((root / AP00013).read_bytes()),
        },
        "package_revision": revision,
        "paths": [*SHARED, CONTRACT, *CONTROLLER],
        "tasks": [
            {"tests": tests[0], "command": f"pytest -q {tests[0]}", "passed": 31, "failed": 0, "exit_code": 0},
            {"tests": tests[1], "command": f"pytest -q {tests[1]}", "passed": 9, "failed": 0, "exit_code": 0},
        ],
        "real_host": {
            "status": "unavailable",
            "reason": "No real host is reachable from the sandbox.",
        },
    }


def generate(
    tool: ModuleType,
    root: Path,
    mapping: Path,
    successor: dict | None = None,
    successor_id: str = SUCCESSOR,
) -> dict:
    document = json.loads(mapping.read_bytes())
    raw = (root / AP00013).read_bytes()
    artifact = {"artifact_id": AP00013, "artifact_sha256": digest(raw)}
    if successor is None:
        return tool.apply(document, json.loads(raw), root, artifact)
    written = write_json(root / successor_id, successor)
    return tool.apply(
        document,
        json.loads(raw),
        root,
        artifact,
        successor=successor,
        successor_artifact={
            "artifact_id": successor_id,
            "artifact_sha256": digest(written),
        },
    )


def assert_contract_rows(document: dict, path: str = CONTRACT) -> None:
    rows = [r for r in document["assets"] if r["destination_path"] == path]
    assert len(rows) == 1, rows
    row = rows[0]
    assert set(row) == set(asset_row(path))
    assert row["source_asset_id"] is None
    assert row["source_blob_sha256"] is None
    # A new authored asset: adapted, no section plan, no entry point.
    assert row["disposition"] == "adapted"
    assert row["section_plan"] == []
    assert row["entry_point_gate"] == NOT_APPLICABLE_GATE
    cases = row["acceptance_cases"]
    assert isinstance(cases, list) and cases, cases
    assert any(case.get("status") == row["evidence"]["status"] for case in cases)
    owners = [r for r in document["authored_file_owners"] if r["path"] == path]
    assert len(owners) == 1, owners
    assert set(owners[0]) == set(owner_row(path))
    assert owners[0]["delivery_prd"] == "00018"
    assert owners[0]["owner_repository"] == "buvis/agent-plugins"
    assert owners[0]["source_asset_id"] is None
    assert owners[0]["acceptance_cases"]


def assert_other_rows_unchanged(baseline: dict, document: dict) -> None:
    moved = {*SHARED, *CONTROLLER, CONTRACT}
    kept = {"destination_blob_sha256", "evidence"}

    def rest(doc: dict) -> list[dict]:
        return [r for r in doc["assets"] if r["destination_path"] not in moved]

    assert canon(rest(document)) == canon(rest(baseline))
    old, new = (by_key(d["assets"], "destination_path") for d in (baseline, document))
    for path in (*SHARED, *CONTROLLER):
        trimmed = [
            {k: v for k, v in rows[path].items() if k not in kept}
            for rows in (old, new)
        ]
        assert canon(trimmed[0]) == canon(trimmed[1]), path
    owners = [r for r in document["authored_file_owners"] if r["path"] != CONTRACT]
    assert canon(owners) == canon(baseline["authored_file_owners"])
    assert set(document) == set(baseline)
    for key in set(baseline) - {"assets", "authored_file_owners"}:
        assert canon(document[key]) == canon(baseline[key]), key
    assert new[REFRESHED[0]]["evidence"]["artifact_id"] == AP00013
    for path in NEAR_MISSES:
        assert new[path]["evidence"] == PLANNED, path


@pytest.mark.parametrize("revision", REVISIONS)
def test_valid_successor_moves_shared_docs_and_controller_rows_to_it(
    tool: ModuleType, tmp_path: Path, revision: str
) -> None:
    root = tmp_path / revision[:4]
    mapping = build_repo(root, revision[:4])
    baseline = generate(tool, root, mapping)
    document = generate(tool, root, mapping, valid_successor(root, revision))
    assets = by_key(document["assets"], "destination_path")
    for path in SHARED:
        sha = digest((root / path).read_bytes())
        assert assets[path]["destination_blob_sha256"] == sha, path
        assert assets[path]["evidence"] == {
            "status": "passed",
            "artifact_id": path,
            "artifact_sha256": sha,
            "tested_package_revision": revision,
        }, path
    cited = {
        "status": "passed",
        "artifact_id": SUCCESSOR,
        "artifact_sha256": digest((root / SUCCESSOR).read_bytes()),
        "tested_package_revision": revision,
    }
    for path in (*CONTROLLER, CONTRACT):
        sha = digest((root / path).read_bytes())
        assert assets[path]["destination_blob_sha256"] == sha, path
        assert assets[path]["evidence"] == cited, path
    assert_contract_rows(document)
    assert_other_rows_unchanged(baseline, document)


# `paths` is binding: the successor certifies exactly the paths it lists.
NARROW = {
    "contract-only": (CONTRACT,),
    "changelog-and-one-controller": (SHARED[1], CONTROLLER[1]),
}


@pytest.mark.parametrize("listed", NARROW.values(), ids=NARROW.keys())
def test_successor_certifies_only_the_paths_it_lists(
    tool: ModuleType, tmp_path: Path, listed: tuple[str, ...]
) -> None:
    mapping = build_repo(tmp_path, "narrow")
    baseline = generate(tool, tmp_path, mapping)
    successor = {**valid_successor(tmp_path), "paths": list(listed)}
    document = generate(tool, tmp_path, mapping, successor)
    old, new = (by_key(d["assets"], "destination_path") for d in (baseline, document))
    cited = {
        "status": "passed",
        "artifact_id": SUCCESSOR,
        "artifact_sha256": digest((tmp_path / SUCCESSOR).read_bytes()),
        "tested_package_revision": REVISIONS[0],
    }
    for path in (*SHARED, *CONTROLLER):
        if path not in listed:
            # Unlisted rows keep exactly what the generator gives them today.
            assert canon(new[path]) == canon(old[path]), path
            continue
        sha = digest((tmp_path / path).read_bytes())
        assert new[path]["destination_blob_sha256"] == sha, path
        own = {**cited, "artifact_id": path, "artifact_sha256": sha}
        assert new[path]["evidence"] == (cited if path in CONTROLLER else own), path
    for path in set(SHARED) - set(listed):
        assert new[path]["evidence"]["tested_package_revision"] == "a" * 40, path
    for path in set(CONTROLLER) - set(listed):
        assert new[path]["evidence"] == PLANNED, path
    if CONTRACT in listed:
        assert_contract_rows(document)
        assert new[CONTRACT]["evidence"] == cited
    else:
        assert CONTRACT not in new
        owners = {row["path"] for row in document["authored_file_owners"]}
        assert CONTRACT not in owners
    assert_other_rows_unchanged(baseline, document)


def test_listed_controller_file_without_a_map_row_is_registered_once(
    tool: ModuleType, tmp_path: Path
) -> None:
    mapping = build_repo(tmp_path, "unmapped")
    listed = "plugins/autopilot/controller/autopilot_state/owner.py"
    unlisted = "plugins/autopilot/controller/autopilot_state/other.py"
    for path in (listed, unlisted):
        write_json(tmp_path / path, {"tag": path})
    successor = valid_successor(tmp_path)
    successor["paths"].append(listed)
    document = generate(tool, tmp_path, mapping, successor)
    assert_contract_rows(document, listed)
    row = by_key(document["assets"], "destination_path")[listed]
    assert "AP00018" in row["adaptation_reason"]
    assert row["destination_blob_sha256"] == digest((tmp_path / listed).read_bytes())
    assert row["evidence"] == {
        "status": "passed",
        "artifact_id": SUCCESSOR,
        "artifact_sha256": digest((tmp_path / SUCCESSOR).read_bytes()),
        "tested_package_revision": REVISIONS[0],
    }
    owners = {r["path"] for r in document["authored_file_owners"]}
    assets = {r["destination_path"] for r in document["assets"]}
    assert unlisted not in assets and unlisted not in owners
    mapping.write_bytes(encode(document))
    again = generate(tool, tmp_path, mapping, successor)
    assert_contract_rows(again, listed)
    assert canon(again) == canon(document)


INVALID = {
    "wrong-prd": lambda d: d.update(prd="00013"),
    "prd-near-miss": lambda d: d.update(prd="000180"),
    "bool-schema": lambda d: d.update(schema_version=True),
    "future-schema": lambda d: d.update(schema_version=2),
    "upper-revision": lambda d: d.update(package_revision="C" * 40),
    "short-revision": lambda d: d.update(package_revision="c" * 39),
    "long-revision": lambda d: d.update(package_revision="c" * 41),
    "revision-trailing-junk": lambda d: d.update(package_revision="c" * 40 + "-x"),
    "revision-trailing-newline": lambda d: d.update(package_revision="c" * 40 + "\n"),
    "empty-tasks": lambda d: d.update(tasks=[]),
    "zero-passed": lambda d: d["tasks"][1].update(passed=0),
    "negative-passed": lambda d: d["tasks"][1].update(passed=-1),
    "string-passed": lambda d: d["tasks"][0].update(passed="31"),
    "bool-passed": lambda d: d["tasks"][0].update(passed=True),
    "blank-tests": lambda d: d["tasks"][1].update(tests="  "),
    "blank-command": lambda d: d["tasks"][0].update(command=""),
    "real-host-passed": lambda d: d["real_host"].update(status="passed"),
    "real-host-skipped": lambda d: d["real_host"].update(status="skipped"),
    "real-host-blank-status": lambda d: d["real_host"].update(status=""),
    "blank-real-host-reason": lambda d: d["real_host"].update(reason=" "),
    "supersedes-digest-mismatch": lambda d: d["supersedes"].update(
        artifact_sha256=digest(b"other receipts")
    ),
    "supersedes-other-artifact": lambda d: d["supersedes"].update(
        artifact_id=AP00013 + ".bak"
    ),
    "missing-supersedes": lambda d: d.pop("supersedes"),
    "empty-paths": lambda d: d.update(paths=[]),
    "duplicate-path": lambda d: d["paths"].append(SHARED[0]),
    "non-string-path": lambda d: d["paths"].append(7),
    "helper-path": lambda d: d["paths"].append(REFRESHED[0]),
    "contract-near-miss": lambda d: d["paths"].append(NEAR_MISSES[0]),
    "controller-near-miss": lambda d: d["paths"].append(NEAR_MISSES[1]),
    "controller-substring-script": lambda d: d["paths"].append(NEAR_MISSES[2]),
    "controller-substring-doc": lambda d: d["paths"].append(NEAR_MISSES[3]),
    "dotdot-escape-from-controller": lambda d: d["paths"].append(
        "plugins/autopilot/controller/../scripts/autopilot.py"
    ),
    "absolute-controller-path": lambda d: d["paths"].append("/" + CONTROLLER[0]),
    "readme-suffix-near-miss": lambda d: d["paths"].append(SHARED[0] + ".bak"),
}


@pytest.mark.parametrize("change", INVALID.values(), ids=INVALID.keys())
def test_successor_breaking_a_rule_is_refused_without_writing(
    tool: ModuleType, tmp_path: Path, change
) -> None:
    mapping = build_repo(tmp_path, "bad")
    good = valid_successor(tmp_path)
    accepted = generate(tool, tmp_path, mapping, good, OVERRIDE)
    readme = by_key(accepted["assets"], "destination_path")[SHARED[0]]
    assert readme["evidence"]["tested_package_revision"] == REVISIONS[0]
    bad = copy.deepcopy(good)
    change(bad)
    with pytest.raises(ValueError):
        generate(tool, tmp_path, mapping, bad, OVERRIDE)
    write_json(tmp_path / OVERRIDE, bad)
    before = mapping.read_bytes()
    receipts = (tmp_path / AP00013).read_bytes()
    result = run_tool(
        "--map",
        mapping,
        "--root",
        tmp_path,
        "--successor-receipts",
        tmp_path / OVERRIDE,
        cwd=tmp_path,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert "update_helper_map failed" in result.stderr
    assert mapping.read_bytes() == before
    assert (tmp_path / AP00013).read_bytes() == receipts


@pytest.mark.parametrize(
    "text",
    ["[]\n", "{not json\n", "", "null\n"],
    ids=["array", "malformed", "empty", "null"],
)
def test_default_successor_that_is_not_a_json_object_is_refused(
    tmp_path: Path, text: str
) -> None:
    mapping = build_repo(tmp_path, "strict")
    (tmp_path / SUCCESSOR).write_text(text)
    before = mapping.read_bytes()
    receipts = (tmp_path / AP00013).read_bytes()
    result = run_tool("--map", mapping, "--root", tmp_path, cwd=tmp_path)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "update_helper_map failed" in result.stderr
    assert mapping.read_bytes() == before
    assert (tmp_path / AP00013).read_bytes() == receipts


def test_cli_applies_the_default_successor_idempotently(
    tool: ModuleType, tmp_path: Path
) -> None:
    root, elsewhere = tmp_path / "repo", tmp_path / "cwd"
    mapping = build_repo(root, "cli")
    elsewhere.mkdir()
    original = json.loads(mapping.read_bytes())
    successor = write_json(root / SUCCESSOR, valid_successor(root, REVISIONS[1]))
    receipts = (root / AP00013).read_bytes()
    arguments = (
        json.loads(receipts),
        root,
        {"artifact_id": AP00013, "artifact_sha256": digest(receipts)},
    )
    options = {
        "successor": json.loads(successor),
        "successor_artifact": {
            "artifact_id": SUCCESSOR,
            "artifact_sha256": digest(successor),
        },
    }
    result = run_tool("--map", mapping, "--root", root, cwd=elsewhere)
    assert result.returncode == 0, result.stderr
    written = mapping.read_bytes()
    assert written == encode(tool.apply(original, *arguments, **options))
    again = run_tool("--map", mapping, "--root", root, cwd=elsewhere)
    assert again.returncode == 0, again.stderr
    assert mapping.read_bytes() == written
    regenerated = tool.apply(json.loads(written), *arguments, **options)
    assert canon(regenerated) == canon(json.loads(written))
    assert_contract_rows(json.loads(written))
    check = run_tool("--map", mapping, "--root", root, "--check", cwd=elsewhere)
    assert check.returncode == 0, check.stderr
    assert (root / AP00013).read_bytes() == receipts
    assert (root / SUCCESSOR).read_bytes() == successor
    # Changing only the successor receipt makes the written map stale.
    write_json(root / SUCCESSOR, valid_successor(root, REVISIONS[0]))
    stale = run_tool("--map", mapping, "--root", root, "--check", cwd=elsewhere)
    assert stale.returncode == 1, stale.stdout + stale.stderr
    assert mapping.read_bytes() == written


def test_successor_flag_overrides_the_default_successor_path(tmp_path: Path) -> None:
    mapping = build_repo(tmp_path, "flag")
    write_json(tmp_path / SUCCESSOR, valid_successor(tmp_path, REVISIONS[0]))
    override = write_json(tmp_path / OVERRIDE, valid_successor(tmp_path, REVISIONS[1]))
    result = run_tool(
        "--map",
        mapping,
        "--root",
        tmp_path,
        "--successor-receipts",
        tmp_path / OVERRIDE,
        cwd=tmp_path,
    )
    assert result.returncode == 0, result.stderr
    assets = by_key(json.loads(mapping.read_bytes())["assets"], "destination_path")
    for path in SHARED:
        assert assets[path]["evidence"]["tested_package_revision"] == REVISIONS[1]
    for path in (*CONTROLLER, CONTRACT):
        assert assets[path]["evidence"] == {
            "status": "passed",
            "artifact_id": OVERRIDE,
            "artifact_sha256": digest(override),
            "tested_package_revision": REVISIONS[1],
        }, path


def test_without_a_successor_receipt_the_generator_behaves_as_today(
    tmp_path: Path,
) -> None:
    mapping = build_repo(tmp_path, "none")
    original = by_key(json.loads(mapping.read_bytes())["assets"], "destination_path")
    receipts = (tmp_path / AP00013).read_bytes()
    result = run_tool("--map", mapping, "--root", tmp_path, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    document = json.loads(mapping.read_bytes())
    assets = by_key(document["assets"], "destination_path")
    for path in CONTROLLER + NEAR_MISSES:
        assert canon(assets[path]) == canon(original[path]), path
    assert CONTRACT not in assets
    assert CONTRACT not in {row["path"] for row in document["authored_file_owners"]}
    for path in SHARED:
        sha = digest((tmp_path / path).read_bytes())
        assert assets[path]["evidence"] == {
            "status": "passed",
            "artifact_id": path,
            "artifact_sha256": sha,
            "tested_package_revision": "a" * 40,
        }, path
    assert (tmp_path / AP00013).read_bytes() == receipts


def test_successor_is_refused_when_a_listed_file_changed_since_its_revision(
    tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mapping = build_repo(tmp_path, "stale")
    committed_revision = commit_all(tmp_path, monkeypatch)
    (tmp_path / CONTROLLER[0]).write_text("# edited after the receipt's revision\n")

    successor = valid_successor(tmp_path, revision=committed_revision)
    with pytest.raises(ValueError, match="stale"):
        generate(tool, tmp_path, mapping, successor)


def test_successor_is_accepted_when_listed_files_match_its_revision(
    tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mapping = build_repo(tmp_path, "fresh")
    committed_revision = commit_all(tmp_path, monkeypatch)

    successor = valid_successor(tmp_path, revision=committed_revision)
    document = generate(tool, tmp_path, mapping, successor)
    assets = by_key(document["assets"], "destination_path")
    assert assets[CONTROLLER[0]]["evidence"]["tested_package_revision"] == committed_revision


# AP00015 procedure receipts (design 00015 section 12): the validator and the
# path predicate live in helper_map_successor.py.
HOST = REPORTS + "00014-v2-host-delivery-receipts.json"
HOST_REFS = (
    {"artifact_id": HOST, "artifact_sha256": digest(b"host receipts one")},
    {"artifact_id": "reports/host-override.json", "artifact_sha256": digest(b"two")},
)
PROCEDURE_NAMED = (
    "plugins/autopilot/README.md",
    "plugins/autopilot/CHANGELOG.md",
    "plugins/autopilot/contracts/capabilities.json",
    "plugins/autopilot/scripts/integrations.py",
    "plugins/autopilot/scripts/reports.py",
)
PROCEDURE_SKILLS = (
    "plugins/autopilot/skills/work/SKILL.md",
    "plugins/autopilot/skills/work/references/guide.md",
    "plugins/autopilot/skills/use-codex/scripts/codex-run.sh",
)
# Near misses of procedure paths: prefix, suffix, sibling and escape forms.
PROCEDURE_NEAR_MISSES = (
    "plugins/autopilot/scripts/hosts.py",
    "plugins/autopilot/scripts/review_stage.py",
    "plugins/autopilot/scripts/autopilot.py",
    "plugins/autopilot/scripts/reports.py.bak",
    "plugins/autopilot/README.md.bak",
    "plugins/autopilot/CHANGELOG",
    "plugins/autopilotx/skills/work/SKILL.md",
    "plugins/autopilot/skillsx/work/SKILL.md",
    "plugins/autopilot/skills",
    "plugins/autopilot/skills/../scripts/hosts.py",
    "plugins/autopilot/skills/*/SKILL.md",
    "/plugins/autopilot/README.md",
    "x/plugins/autopilot/README.md",
    "",
    "plugins/autopilot/skills/./work/SKILL.md",
    "plugins/autopilot/skills/work//SKILL.md",
    "plugins/autopilot/skills/work/",
    "plugins/autopilot/skills/work/SKILL?.md",
    "plugins/autopilot/skills/[w]ork/SKILL.md",
)
# Every helper target stays on the 00013 chain, and no other script is a procedure file.
HELPER_PATHS = load_tool().HELPER_PATHS
SCRIPT_SIBLINGS = (
    "plugins/autopilot/scripts/jobs.py",
    "plugins/autopilot/scripts/integration.py",
    "plugins/autopilot/scripts/report.py",
    "plugins/autopilot/scripts/integrations.pyc",
)


def load_successor_module() -> ModuleType:
    folder = str(ROOT / "tools/autopilot")
    added = folder not in sys.path
    if added:
        sys.path.insert(0, folder)
    try:
        spec = importlib.util.spec_from_file_location(
            "helper_map_successor_under_test", ROOT / "tools/autopilot/helper_map_successor.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        if added:
            sys.path.remove(folder)


@pytest.fixture(scope="module")
def successor_module() -> ModuleType:
    return load_successor_module()


def valid_procedure(host_ref: dict = HOST_REFS[0], revision: str = REVISIONS[0]) -> dict:
    tests = ("tests/autopilot/test_procedures_work.py", "tests/autopilot/test_package.py")
    return {
        "schema_version": 1,
        "prd": "00015",
        "supersedes": dict(host_ref),
        "package_revision": revision,
        "paths": [*PROCEDURE_NAMED, *PROCEDURE_SKILLS],
        "tasks": [
            {"tests": tests[0], "command": f"pytest -q {tests[0]}", "passed": 40},
            {"tests": tests[1], "command": f"pytest -q {tests[1]}", "passed": 3},
        ],
        "real_host": {
            "status": "unavailable",
            "reason": "No real host is reachable from the sandbox.",
        },
    }


@pytest.mark.parametrize("path", (*PROCEDURE_NAMED, *PROCEDURE_SKILLS))
def test_procedure_path_accepts_the_five_named_files_and_any_skills_file(
    successor_module: ModuleType, path: str
) -> None:
    assert successor_module.is_procedure_path(path) is True


@pytest.mark.parametrize("path", PROCEDURE_NEAR_MISSES)
def test_procedure_path_rejects_near_misses_escapes_and_globs(
    successor_module: ModuleType, path: str
) -> None:
    assert successor_module.is_procedure_path(path) is False


@pytest.mark.parametrize("path", (*HELPER_PATHS, *SCRIPT_SIBLINGS))
def test_procedure_path_rejects_every_helper_target_and_other_scripts(
    successor_module: ModuleType, path: str
) -> None:
    assert "plugins/autopilot/scripts/review_stage.py" in HELPER_PATHS
    assert successor_module.is_procedure_path(path) is False


@pytest.mark.parametrize("index", (0, 1), ids=("default-host", "other-host"))
def test_well_formed_procedure_receipt_has_no_problems(
    successor_module: ModuleType, index: int
) -> None:
    receipt = valid_procedure(HOST_REFS[index], REVISIONS[index])
    snapshot = copy.deepcopy(receipt)
    assert successor_module.validate_procedure_receipts(receipt, HOST_REFS[index]) == []
    single = {**receipt, "paths": [PROCEDURE_SKILLS[2]], "tasks": receipt["tasks"][:1]}
    assert successor_module.validate_procedure_receipts(single, HOST_REFS[index]) == []
    assert receipt == snapshot
    # The same receipt checked against the other host receipt supersedes the wrong one.
    other = HOST_REFS[1 - index]
    assert successor_module.validate_procedure_receipts(receipt, other) != []


def add_path(path: str):
    return lambda d: d["paths"].append(path)


# Each case breaks one rule; the value is the text its single problem must name.
PROCEDURE_INVALID = {
    "future-schema": (lambda d: d.update(schema_version=2), "schema_version"),
    "zero-schema": (lambda d: d.update(schema_version=0), "schema_version"),
    "wrong-prd": (lambda d: d.update(prd="00014"), "prd"),
    "prd-near-miss": (lambda d: d.update(prd="000150"), "prd"),
    "supersedes-other-id": (
        lambda d: d["supersedes"].update(artifact_id=HOST + ".bak"),
        "supersedes",
    ),
    "supersedes-other-sha": (
        lambda d: d["supersedes"].update(artifact_sha256=digest(b"other")),
        "supersedes",
    ),
    "missing-package-revision": (lambda d: d.pop("package_revision"), "package_revision"),
    "glob-path": (add_path(PROCEDURE_NEAR_MISSES[10]), PROCEDURE_NEAR_MISSES[10]),
    "hosts-path": (add_path(PROCEDURE_NEAR_MISSES[0]), PROCEDURE_NEAR_MISSES[0]),
    "helper-target-path": (add_path(PROCEDURE_NEAR_MISSES[1]), PROCEDURE_NEAR_MISSES[1]),
    "readme-suffix": (add_path(PROCEDURE_NEAR_MISSES[4]), PROCEDURE_NEAR_MISSES[4]),
    "plugin-prefix": (add_path(PROCEDURE_NEAR_MISSES[6]), PROCEDURE_NEAR_MISSES[6]),
    "dotdot-escape": (add_path(PROCEDURE_NEAR_MISSES[9]), PROCEDURE_NEAR_MISSES[9]),
    "empty-tasks": (lambda d: d.update(tasks=[]), "tasks"),
    "zero-passed": (lambda d: d["tasks"][1].update(passed=0), "passed"),
    "missing-tests": (lambda d: d["tasks"][0].pop("tests"), "tests"),
    "missing-command": (lambda d: d["tasks"][1].pop("command"), "command"),
    "real-host-passed": (lambda d: d["real_host"].update(status="passed"), "real_host"),
    "real-host-skipped": (lambda d: d["real_host"].update(status="skipped"), "real_host"),
    # The shared rules match the successor INVALID table above.
    "bool-schema": (lambda d: d.update(schema_version=True), "schema_version"),
    "upper-revision": (lambda d: d.update(package_revision="C" * 40), "package_revision"),
    "short-revision": (lambda d: d.update(package_revision="c" * 39), "package_revision"),
    "long-revision": (lambda d: d.update(package_revision="c" * 41), "package_revision"),
    "revision-trailing-junk": (
        lambda d: d.update(package_revision="c" * 40 + "-x"),
        "package_revision",
    ),
    "revision-trailing-newline": (
        lambda d: d.update(package_revision="c" * 40 + "\n"),
        "package_revision",
    ),
    "duplicate-path": (add_path(PROCEDURE_NAMED[0]), "paths"),
    "non-string-path": (lambda d: d["paths"].append(7), "paths"),
    "blank-real-host-reason": (lambda d: d["real_host"].update(reason=" "), "real_host"),
    "bool-passed": (lambda d: d["tasks"][0].update(passed=True), "passed"),
    "float-passed": (lambda d: d["tasks"][0].update(passed=3.0), "passed"),
    "blank-tests": (lambda d: d["tasks"][1].update(tests="  "), "tests"),
}


@pytest.mark.parametrize("change,named", PROCEDURE_INVALID.values(), ids=PROCEDURE_INVALID.keys())
def test_procedure_receipt_breaking_one_rule_returns_one_named_problem(
    successor_module: ModuleType, change, named: str
) -> None:
    receipt = valid_procedure()
    change(receipt)
    problems = successor_module.validate_procedure_receipts(receipt, HOST_REFS[0])
    assert isinstance(problems, list) and len(problems) == 1, problems
    assert isinstance(problems[0], str) and named in problems[0], problems


def test_procedure_receipt_reports_every_broken_rule(successor_module: ModuleType) -> None:
    receipt = valid_procedure()
    receipt.update(prd="00018")
    receipt["real_host"].update(status="passed")
    problems = successor_module.validate_procedure_receipts(receipt, HOST_REFS[0])
    assert len(problems) == 2, problems
    assert any("prd" in p for p in problems) and any("real_host" in p for p in problems)
    empty = successor_module.validate_procedure_receipts({}, HOST_REFS[0])
    for field in ("schema_version", "prd", "supersedes", "package_revision", "paths", "tasks"):
        assert any(field in problem for problem in empty), (field, empty)
