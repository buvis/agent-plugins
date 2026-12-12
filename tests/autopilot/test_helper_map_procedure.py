"""The helper map generator applies the AP00015 procedure receipt last in its chain.

Design 00015 section 12: the chain runs 00013 helper -> 00018 successor ->
00014 host -> 00015 procedure. Each earlier receipt checks its listed paths
against its own revision minus the paths a later receipt lists, and a path the
procedure receipt lists takes its digest and evidence from it. Shared builders
come from test_helper_provenance.py and test_helper_provenance_successor.py.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from controller_test_support import commit_all
from test_helper_provenance import asset_row, by_key, canon, digest, encode, run_tool
from test_helper_provenance_successor import (
    CONTROLLER,
    HOST,
    PROCEDURE_NAMED,
    REPORTS,
    SHARED,
    SUCCESSOR,
    build_repo,
    valid_successor,
    write_json,
)

PROCEDURE = REPORTS + "00015-procedure-delivery-receipts.json"
OVERRIDE = "reports/procedure-override.json"
README, CHANGELOG = SHARED
SKILL = "plugins/autopilot/skills/work/SKILL.md"
REFERENCE = "plugins/autopilot/skills/work/references/guide.md"
NEW_ASSETS = (
    *PROCEDURE_NAMED[2:],
    "plugins/autopilot/skills/use-codex/scripts/codex-run.sh",
)
LISTED = (README, SKILL, REFERENCE, *NEW_ASSETS)
HELPER_TARGET = "plugins/autopilot/scripts/review_stage.py"
HOST_REVISION = "b" * 40
PROCEDURE_REVISIONS = ("1" * 40, "fedcba9876543210fedcba9876543210fedcba98")


def build_chain_repo(root: Path, tag: str) -> Path:
    mapping = build_repo(root, tag)
    document = json.loads(mapping.read_bytes())
    document["assets"].append(asset_row(REFERENCE, "skills/work/references/guide.md"))
    mapping.write_bytes(encode(document))
    for path in (SKILL, REFERENCE, *NEW_ASSETS):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(f"# {tag} {path}\n")
    return mapping


def write_host(root: Path, revision: str, paths: tuple[str, ...] = SHARED) -> None:
    write_json(root / SUCCESSOR, valid_successor(root, revision))
    test = "tests/autopilot/test_hosts_contract.py"
    write_json(
        root / HOST,
        {
            "schema_version": 1,
            "prd": "00014",
            "supersedes": {
                "artifact_id": SUCCESSOR,
                "artifact_sha256": digest((root / SUCCESSOR).read_bytes()),
            },
            "package_revision": revision,
            "paths": list(paths),
            "tasks": [{"tests": test, "command": f"pytest -q {test}", "passed": 5, "failed": 0, "exit_code": 0}],
            "real_host": {"status": "unavailable", "reason": "No real host is reachable."},
        },
    )


def procedure(root: Path, revision: str, paths: tuple[str, ...] = LISTED) -> dict:
    test = "tests/autopilot/test_procedures_work.py"
    return {
        "schema_version": 1,
        "prd": "00015",
        "supersedes": {
            "artifact_id": HOST,
            "artifact_sha256": digest((root / HOST).read_bytes()),
        },
        "package_revision": revision,
        "paths": list(paths),
        "tasks": [{"tests": test, "command": f"pytest -q {test}", "passed": 12, "failed": 0, "exit_code": 0}],
        "real_host": {"status": "unavailable", "reason": "No real host is reachable."},
    }


def cited(artifact_id: str, raw: bytes, revision: str) -> dict:
    return {
        "status": "passed",
        "artifact_id": artifact_id,
        "artifact_sha256": digest(raw),
        "tested_package_revision": revision,
    }


def refresh(root: Path, mapping: Path, *extra: object):
    # Run from below the root so a default resolved against the cwd is not found.
    return run_tool("--map", mapping, "--root", root, *extra, cwd=root / "plugins")


def own_evidence(root: Path, path: str, revision: str) -> dict:
    """README and CHANGELOG evidence names the file itself, as every receipt writes it."""
    return cited(path, (root / path).read_bytes(), revision)


def assert_unlisted_rows_unchanged(baseline: dict, document: dict, listed: tuple[str, ...]) -> None:
    """Only listed asset rows change; existing owner rows and other keys never do."""
    old, new = (by_key(d["assets"], "destination_path") for d in (baseline, document))
    registered = set(new) - set(old)
    assert registered == set(listed) - set(old), registered
    for path, row in old.items():
        if path not in listed:
            assert canon(new[path]) == canon(row), path
    owners_old, owners_new = (by_key(d["authored_file_owners"], "path") for d in (baseline, document))
    for path, row in owners_old.items():
        assert canon(owners_new[path]) == canon(row), path
    assert set(owners_new) - set(owners_old) == registered
    assert set(document) == set(baseline)
    for key in set(baseline) - {"assets", "authored_file_owners"}:
        assert canon(document[key]) == canon(baseline[key]), key


def assert_procedure_rows(root: Path, document: dict, evidence: dict) -> None:
    assets = by_key(document["assets"], "destination_path")
    for path in LISTED:
        sha = digest((root / path).read_bytes())
        assert assets[path]["destination_blob_sha256"] == sha, path
    # README is listed again by 00015, so it moves to the procedure revision.
    revision = evidence["tested_package_revision"]
    assert assets[README]["evidence"] == own_evidence(root, README, revision)
    # CHANGELOG is not listed, so it stays on the host receipt.
    assert assets[CHANGELOG]["evidence"]["tested_package_revision"] == HOST_REVISION
    for path in (SKILL, REFERENCE, *NEW_ASSETS):
        assert assets[path]["evidence"] == evidence, path
    for path in NEW_ASSETS:
        rows = [r for r in document["assets"] if r["destination_path"] == path]
        assert len(rows) == 1 and set(rows[0]) == set(asset_row(path)), rows
        assert rows[0]["source_asset_id"] is None, path
    owners = [r for r in document["authored_file_owners"] if r["delivery_prd"] == "00015"]
    assert sorted(r["path"] for r in owners) == sorted(NEW_ASSETS), owners
    for row in owners:
        assert row["owner_repository"] == "buvis/agent-plugins", row
        assert row["source_asset_id"] is None and row["acceptance_cases"], row
    kept = by_key(document["authored_file_owners"], "path")[CHANGELOG]
    assert kept["delivery_prd"] == "00012", kept


@pytest.mark.parametrize("revision", PROCEDURE_REVISIONS)
def test_default_procedure_receipt_refreshes_and_registers_its_listed_rows(
    tmp_path: Path, revision: str
) -> None:
    root = tmp_path / revision[:4]
    mapping = build_chain_repo(root, revision[:4])
    write_host(root, HOST_REVISION)
    assert refresh(root, mapping).returncode == 0
    baseline = json.loads(mapping.read_bytes())
    raw = write_json(root / PROCEDURE, procedure(root, revision))
    result = refresh(root, mapping)
    assert result.returncode == 0, result.stderr
    document = json.loads(mapping.read_bytes())
    assert_procedure_rows(root, document, cited(PROCEDURE, raw, revision))
    assert_unlisted_rows_unchanged(baseline, document, LISTED)
    controller = by_key(document["assets"], "destination_path")[CONTROLLER[0]]
    assert controller["evidence"]["artifact_id"] == SUCCESSOR
    assert controller["evidence"]["tested_package_revision"] == HOST_REVISION


def test_procedure_refresh_is_idempotent_and_check_notices_a_changed_receipt(
    tmp_path: Path,
) -> None:
    mapping = build_chain_repo(tmp_path, "again")
    write_host(tmp_path, HOST_REVISION)
    write_json(tmp_path / PROCEDURE, procedure(tmp_path, PROCEDURE_REVISIONS[0]))
    assert refresh(tmp_path, mapping).returncode == 0
    written = mapping.read_bytes()
    again = refresh(tmp_path, mapping)
    assert again.returncode == 0, again.stderr
    assert mapping.read_bytes() == written
    check = refresh(tmp_path, mapping, "--check")
    assert check.returncode == 0, check.stdout + check.stderr
    write_json(tmp_path / PROCEDURE, procedure(tmp_path, PROCEDURE_REVISIONS[1]))
    stale = refresh(tmp_path, mapping, "--check")
    assert stale.returncode == 1, stale.stdout + stale.stderr
    assert mapping.read_bytes() == written


def test_procedure_flag_overrides_the_default_procedure_path(tmp_path: Path) -> None:
    mapping = build_chain_repo(tmp_path, "flag")
    write_host(tmp_path, HOST_REVISION)
    assert refresh(tmp_path, mapping).returncode == 0
    baseline = json.loads(mapping.read_bytes())
    write_json(tmp_path / PROCEDURE, procedure(tmp_path, PROCEDURE_REVISIONS[0]))
    override = write_json(
        tmp_path / OVERRIDE, procedure(tmp_path, PROCEDURE_REVISIONS[1], (SKILL,))
    )
    result = refresh(tmp_path, mapping, "--procedure-receipts", tmp_path / OVERRIDE)
    assert result.returncode == 0, result.stderr
    document = json.loads(mapping.read_bytes())
    assets = by_key(document["assets"], "destination_path")
    assert assets[SKILL]["evidence"] == cited(OVERRIDE, override, PROCEDURE_REVISIONS[1])
    # The default receipt was not read, so its listed new assets are not registered.
    for path in NEW_ASSETS:
        assert path not in assets, path
    assert assets[README]["evidence"]["tested_package_revision"] == HOST_REVISION
    # The unlisted skills/ reference keeps its baseline row.
    old = by_key(baseline["assets"], "destination_path")
    assert canon(assets[REFERENCE]) == canon(old[REFERENCE])
    assert_unlisted_rows_unchanged(baseline, document, (SKILL,))


def test_an_explicit_missing_procedure_receipt_is_refused_without_writing(tmp_path: Path) -> None:
    # Only the default path may be absent; a named receipt that does not exist fails.
    mapping = build_chain_repo(tmp_path, "missing")
    write_host(tmp_path, HOST_REVISION)
    assert refresh(tmp_path, mapping).returncode == 0
    before = mapping.read_bytes()
    result = refresh(tmp_path, mapping, "--procedure-receipts", tmp_path / OVERRIDE)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "update_helper_map failed" in result.stderr
    assert mapping.read_bytes() == before


BAD_PROCEDURES = {
    "lists-a-helper-target": lambda d: d["paths"].append(HELPER_TARGET),
    "lists-findings-py": lambda d: d["paths"].append("plugins/autopilot/scripts/findings.py"),
    "wrong-prd": lambda d: d.update(prd="00014"),
    "supersedes-another-host-receipt": lambda d: d["supersedes"].update(
        artifact_sha256=digest(b"another host receipt")
    ),
    "glob-path": lambda d: d["paths"].append("plugins/autopilot/skills/*/SKILL.md"),
    "real-host-passed": lambda d: d["real_host"].update(status="passed"),
}


@pytest.mark.parametrize("change", BAD_PROCEDURES.values(), ids=BAD_PROCEDURES.keys())
def test_invalid_procedure_receipt_is_refused_without_writing(
    tmp_path: Path, change
) -> None:
    mapping = build_chain_repo(tmp_path, "bad")
    write_host(tmp_path, HOST_REVISION)
    good = procedure(tmp_path, PROCEDURE_REVISIONS[0])
    write_json(tmp_path / OVERRIDE, good)
    accepted = refresh(tmp_path, mapping, "--procedure-receipts", tmp_path / OVERRIDE)
    assert accepted.returncode == 0, accepted.stderr
    before = mapping.read_bytes()
    change(good)
    write_json(tmp_path / OVERRIDE, good)
    result = refresh(tmp_path, mapping, "--procedure-receipts", tmp_path / OVERRIDE)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "update_helper_map failed" in result.stderr
    assert mapping.read_bytes() == before


def committed_chain(
    root: Path, monkeypatch: pytest.MonkeyPatch, edited: str, mapping: Path | None = None
) -> str:
    """Commit the host chain, edit one path after it and commit again.

    Given a map, refresh it from the host chain before the edit, as a baseline.
    """
    first = commit_all(root, monkeypatch)
    write_host(root, first)
    if mapping is not None:
        baseline = refresh(root, mapping)
        assert baseline.returncode == 0, baseline.stderr
    (root / edited).write_text(f"# {edited} edited after the host revision\n")
    return commit_all(root, monkeypatch)


@pytest.mark.parametrize("edited", SHARED)
def test_a_host_path_changed_later_passes_only_when_the_procedure_lists_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, edited: str
) -> None:
    mapping = build_chain_repo(tmp_path, "chain")
    second = committed_chain(tmp_path, monkeypatch, edited, mapping)
    before = mapping.read_bytes()
    baseline = json.loads(before)
    write_json(tmp_path / PROCEDURE, procedure(tmp_path, second, (SKILL,)))
    refused = refresh(tmp_path, mapping)
    assert refused.returncode == 1, refused.stdout + refused.stderr
    assert "stale" in refused.stderr and edited in refused.stderr, refused.stderr
    assert mapping.read_bytes() == before
    write_json(tmp_path / PROCEDURE, procedure(tmp_path, second, (edited, SKILL)))
    accepted = refresh(tmp_path, mapping)
    assert accepted.returncode == 0, accepted.stderr
    document = json.loads(mapping.read_bytes())
    assets = by_key(document["assets"], "destination_path")
    sha = digest((tmp_path / edited).read_bytes())
    assert assets[edited]["destination_blob_sha256"] == sha
    assert assets[edited]["evidence"]["tested_package_revision"] == second
    # The 00015 receipt alone supplies the evidence, in the shared-file form.
    assert assets[edited]["evidence"] == own_evidence(tmp_path, edited, second)
    assert_unlisted_rows_unchanged(baseline, document, (edited, SKILL))
    owner = by_key(document["authored_file_owners"], "path")[CHANGELOG]
    assert owner["delivery_prd"] == "00012", owner


def test_the_procedure_exemption_leaves_other_earlier_paths_checked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mapping = build_chain_repo(tmp_path, "unrelated")
    second = committed_chain(tmp_path, monkeypatch, README)
    write_json(tmp_path / PROCEDURE, procedure(tmp_path, second, (README, SKILL)))
    target = tmp_path / CONTROLLER[0]
    body = target.read_text()
    target.write_text(body + "# edited after the successor revision\n")
    before = mapping.read_bytes()
    refused = refresh(tmp_path, mapping)
    assert refused.returncode == 1, refused.stdout + refused.stderr
    assert "stale" in refused.stderr and CONTROLLER[0] in refused.stderr, refused.stderr
    assert mapping.read_bytes() == before
    target.write_text(body)
    accepted = refresh(tmp_path, mapping)
    assert accepted.returncode == 0, accepted.stderr


def test_the_procedure_receipt_is_checked_against_its_own_revision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mapping = build_chain_repo(tmp_path, "own")
    second = committed_chain(tmp_path, monkeypatch, README)
    (tmp_path / SKILL).write_text("# skill edited after the procedure revision\n")
    write_json(tmp_path / PROCEDURE, procedure(tmp_path, second, (README, SKILL)))
    before = mapping.read_bytes()
    refused = refresh(tmp_path, mapping)
    assert refused.returncode == 1, refused.stdout + refused.stderr
    assert "stale" in refused.stderr and SKILL in refused.stderr, refused.stderr
    assert mapping.read_bytes() == before
    third = commit_all(tmp_path, monkeypatch)
    write_json(tmp_path / PROCEDURE, procedure(tmp_path, third, (README, SKILL)))
    accepted = refresh(tmp_path, mapping)
    assert accepted.returncode == 0, accepted.stderr
    skill = by_key(json.loads(mapping.read_bytes())["assets"], "destination_path")[SKILL]
    assert skill["evidence"]["tested_package_revision"] == third
    # A path an earlier receipt lists too is still checked against this revision.
    written = mapping.read_bytes()
    (tmp_path / README).write_text("# readme edited after the procedure revision\n")
    stale = refresh(tmp_path, mapping)
    assert stale.returncode == 1, stale.stdout + stale.stderr
    assert "stale" in stale.stderr and README in stale.stderr, stale.stderr
    assert mapping.read_bytes() == written
