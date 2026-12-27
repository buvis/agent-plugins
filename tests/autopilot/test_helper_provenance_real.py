"""The committed map, package docs and generator hygiene honor the helper provenance contract.

The committed-map checks fail until the coordinator runs update_helper_map.py
against the committed package revision and commits the generated map.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest
from test_helper_provenance import (
    HELPER_ONLY,
    HELPER_TARGETS,
    REFRESHED,
    ROOT,
    SELECTORS,
    TOOL,
    assert_functions_follow_table,
    assert_regression_row,
    by_key,
    canon,
    digest,
    load_tool,
    make_repo,
    run_tool,
)

MAP = ROOT / "tools/autopilot/source-map.json"
PIN = "7e17947b948375ac43c2ea6aacf4a2ec3a25d42a"
INVENTORY_SHA = "486a439b8b6805737f1635c917e15093348be827baed24134f3450992fbd52c0"
# json.dumps(value, sort_keys=True) digests of the pre-generation committed map.
RESEALED_BEHAVIOR_IDS = frozenset({
    "CLI-066", "CLI-067", "CLI-068", "CLI-069", "CLI-070",
    "CLI-119", "CLI-120", "CLI-121", "CLI-122", "CLI-123", "CLI-124", "CLI-125",
    "CLI-177", "CLI-178", "CLI-179", "CLI-180", "CLI-181", "CLI-182", "CLI-183", "CLI-184",
    "BEH-377", "BEH-398",
})
# Master tip the AP00020 branch was merged onto: its map is the pre-reseal baseline.
PRE_RESEAL_SOURCE_COMMIT = "7d0ceda623ec5d38a7caeab9d8b6131bfd13d94a"
FROZEN = {
    # Re-pinned for AP00015: only the source re-pin rows changed. Re-pinned for
    # AP00020: the delivery_prd of the resealed CLI/BEH rows. Re-pinned when
    # AP00020 landed on master: the case id of those rows names their new
    # delivery PRD.
    "behaviors": "0961febfe255185842249864099d10d6acef6d1d941bdd720b1e9f784b05e011",
    # Re-pinned once, for the five compatibility/codex/hooks.json edges: the
    # packaged codex hook asset now spells its own ${AUTOPILOT_PLUGIN_ROOT},
    # so an edge still naming ${CLAUDE_PLUGIN_ROOT} no longer matches the
    # reference the closure test discovers in that asset.
    # Re-pinned again for AP00015: adapted-file edges gain destination_line,
    # adapted-out and reclassified statuses, and the new header and
    # packaged-resource edges with source_line null. Re-pinned for the AP00015
    # cycle-1 rework: relined edges, and the fast-track item-row and count
    # edges moved to lane-dispatch.md. Re-pinned for the AP00015 Copilot review
    # fixes: edges relined after the skill text edits. Re-pinned for PRD 00146:
    # eight destination_line values moved below the inactive-reviewer rule.
    "resource_edges": "4ffbdeb8491cf39103a5cc1c923731746b831e491f00946824d9feb13f0ee7ff",
    "evidence_policy": "661002b2cf3e89314a8da8c45cf8c9642a91a6e4429d24ff2ab349f8d8485339",
    "owner_bindings": "bbc225221cb8cdc514c1abddaa6e5cfd5aa69a5442103cd4b74f46b9f3b07e46",
    # Re-pinned for AP00015: only the source re-pin rows changed.
    "regression_cases": "141190f460a7acdb15054d9abdfba577eb474d90822b8fe303e4147ab31eb74e",
}
CONTROLLER_PREFIXES = ("plugins/autopilot/controller/", "plugins/autopilot/contracts/controller/")
CONTROLLER_CONTRACT = "plugins/autopilot/contracts/controller-v1.json"
AP00013_RECEIPTS = (
    "docs/dev/project-management/autopilot/reports/00013-helper-delivery-receipts.json"
)
SUCCESSOR_RECEIPTS = (
    "docs/dev/project-management/autopilot/reports/"
    "00018-v2-controller-delivery-receipts.json"
)
HOST_RECEIPTS = (
    "docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json"
)
PROCEDURE_RECEIPTS = (
    "docs/dev/project-management/autopilot/reports/00015-procedure-delivery-receipts.json"
)
AP00014_ASSET_PATHS = (
    "plugins/autopilot/compatibility/claude.json",
    "plugins/autopilot/compatibility/claude/hooks.json",
    "plugins/autopilot/compatibility/codex.json",
    "plugins/autopilot/compatibility/codex/hooks.json",
    "plugins/autopilot/compatibility/gemini.json",
    "plugins/autopilot/contracts/hosts.json",
    "plugins/autopilot/scripts/claude.py",
    "plugins/autopilot/scripts/codex.py",
    "plugins/autopilot/scripts/doctor.py",
    "plugins/autopilot/scripts/gemini.py",
    "plugins/autopilot/scripts/guards.py",
    "plugins/autopilot/scripts/hosts.py",
    "plugins/autopilot/scripts/interception.py",
    "plugins/autopilot/scripts/jobs.py",
    "plugins/autopilot/scripts/roles.py",
)
AP00014_TARGETS = frozenset(AP00014_ASSET_PATHS)
AP00014_OWNED = AP00014_TARGETS | frozenset({
    "tools/autopilot/probe-host.py",
    "tools/autopilot/build-compatibility.py",
})
# Re-pinned for task 14's review-policy-v1.json digest repin (the file
# changed under an earlier task without its map row's digest following), and
# again for the AP00020 merge onto AP00015. Re-pinned for the merge of the
# finished AP00020 branch: the review-policy-v1.json digest after the solo
# policy revert, and the receipt pins of the procedure rows. Re-pinned once
# more when the receipts moved to the commit that holds the landing fixes.
# Re-pinned for the merge of master into the AP00015 review-fix branch: the
# blobs of the fixed procedure files and the receipt pins changed. Re-pinned
# once more when the receipts moved to that re-seal commit, where the receipt
# commands pass. Re-pinned for PRD 00146: the procedure receipt moved to the
# commit with the inactive-reviewer rule.
OTHER_ASSETS_SHA = "c7b4b2c38bfb7b31829ca0adc587769efc75dca427b861adba51edff9468ab9f"
OLD_OWNERS_SHA = "2fd9c26dc6177f1fb38c6ea26fce2a7df9852892fb02632b07eac3e6925e4d20"
# Refreshed authored rows without destination_blob_sha256 and evidence.
REFRESHED_STABLE = {
    "plugins/autopilot/README.md": "703e0325df63a5d07d204f99c62a25d44fb98623524c905606ceb3ab13092b15",
    "plugins/autopilot/CHANGELOG.md": "370956d952b6d62ec837c35964ec43e72356bc5ff57683b40bd4126e4ea777db",
    "plugins/autopilot/scripts/autopilot.py": "10cd4760d9fb52e9c2cf603953e76e9ebfa9748a9dcfc1529e165b4aa8b996ab",
}
# Characterization: rows, sorted-id sha256 prefix and delivery owners per helper.
CHARACTERIZED = {
    "review_stage": (54, "0a1b270fc8bbbeb8", {"00020": 53, "00016": 1}),
    "findings_section": (125, "10a6dada3829e53b", {"00020": 125}),
    "rework_groups": (37, "3fd7f65b0f1c8e02", {"00020": 37}),
    "gate_lead": (89, "d264c0ef96ba5f33", {"00020": 89}),
    "review_close": (96, "214d42bccbb44019", {"00020": 72, "00019": 23, "00016": 1}),
    "cap_check": (41, "a7d9d655fdb21fae", {"00019": 41}),
    "custody": (134, "1a257dcd226c7ea9", {"00020": 115, "00019": 11, "00021": 8}),
    "catchup_probe": (26, "58a4a1a4a7adb501", {"00019": 26}),
    "verification": (37, "2a83a2af25367781", {"00021": 37}),
    "dirty_tree": (47, "5da0f66c02c992ce", {"00021": 47}),
    "log_sink_refusal": (4, "cca766d677c1fe51", {"00021": 4}),
}
CONTROLLER_OWNED_SHA = (
    "be27d9036a716e0140bd128010c842b2a4bf68d96c44a49d3fae74067759501d"
)
HISTORICAL_HEADINGS = (
    "autopilot",
    "What's inside",
    "Recursion guard",
    "Paths",
    "Install",
    "Update",
    "Alternative: install directly from this repo",
    "What intentionally stays out",
    "Development",
    "License",
    "Autoclaude role effort",
    "Current local facade",
)
NEW_CAPABILITIES = (
    "stage-review-v1",
    "group-findings-v1",
    "check-evidence-v1",
    "prepare-close-v1",
    "catchup-probe-v1",
    "verification-artifact-v1",
    "controller-required-v1",
)
LEGACY_CAPABILITIES = ("review-policy-v1", "review-evidence-v1", "review-fixtures-v1")
NEGATION = r"(?i)\b(?:no|not|never|unavailable|without|cannot)\b|n't\b"
HEADING = re.compile(r"^(#{1,6})[^\S\n]+(.+?)[^\S\n]*#*[^\S\n]*$", re.MULTILINE)


def is_controller(path: str) -> bool:
    return path.startswith(CONTROLLER_PREFIXES) or path == CONTROLLER_CONTRACT


def sha_of_ids(ids: list[str]) -> str:
    return hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()


@pytest.fixture(scope="module")
def mapping() -> dict:
    return json.loads(MAP.read_bytes())


def single_assets(mapping: dict, paths: list[str]) -> dict[str, dict]:
    # Two source assets share plugins/autopilot/plugin.json, so index only the named paths.
    found = {
        path: [row for row in mapping["assets"] if row["destination_path"] == path]
        for path in paths
    }
    for path, rows in found.items():
        assert len(rows) == 1, path
    return {path: rows[0] for path, rows in found.items()}


def selected(mapping: dict) -> dict[str, list[dict]]:
    return {
        helper: [
            row for row in mapping["regression_cases"] if row["source_path"] in files
        ]
        for helper, files in SELECTORS.items()
    }


def test_committed_map_carries_versioned_helper_dispositions(mapping: dict) -> None:
    dispositions = mapping["helper_dispositions"]
    assert set(dispositions) == {
        "schema_version",
        "source_commit",
        "functions",
        "regressions",
    }
    assert (
        type(dispositions["schema_version"]) is int
        and dispositions["schema_version"] == 1
    )
    assert mapping["source_commit"] == PIN
    assert dispositions["source_commit"] == mapping["source_commit"]
    assert_functions_follow_table(dispositions["functions"])
    evidence = {
        row["evidence"]
        for row in dispositions["functions"] + dispositions["regressions"]
    }
    assert evidence
    for path in evidence:
        assert (ROOT / path).is_file(), path


def test_committed_regressions_cover_exactly_the_characterized_union(
    mapping: dict,
) -> None:
    groups = selected(mapping)
    union: set[str] = set()
    for helper, (count, prefix, owners) in CHARACTERIZED.items():
        ids = [row["source_regression_id"] for row in groups[helper]]
        assert len(ids) == count, helper
        assert sha_of_ids(ids)[:16] == prefix, helper
        assert dict(Counter(row["delivery_prd"] for row in groups[helper])) == owners, (
            helper
        )
        union.update(ids)
    assert len(union) == 601
    rows = by_key(mapping["helper_dispositions"]["regressions"], "source_regression_id")
    assert set(rows) == union
    known = {row["source_regression_id"] for row in mapping["regression_cases"]}
    assert set(rows) <= known
    for identity, row in rows.items():
        helpers = {
            h
            for h, members in groups.items()
            if any(m["source_regression_id"] == identity for m in members)
        }
        expected = "helper-facet" if helpers <= HELPER_ONLY else "controller-only"
        assert_regression_row(row, helpers, expected)


def test_preexisting_regression_ownership_is_referenced_not_reassigned(
    mapping: dict,
) -> None:
    assert (
        hashlib.sha256(canon(mapping["regression_cases"]).encode()).hexdigest()
        == FROZEN["regression_cases"]
    )
    exact = {
        f"skills/run-autopilot/cli/test_{name}.py"
        for name in (
            "review_stage",
            "rework_groups",
            "custody",
            "catchup_probe",
            "verification",
            "cap_check",
        )
    }
    owned = [row for row in mapping["regression_cases"] if row["source_path"] in exact]
    assert len(owned) == 185
    assert (
        sha_of_ids([row["source_regression_id"] for row in owned])
        == CONTROLLER_OWNED_SHA
    )
    for row in owned:
        assert row["owner_repository"] == "buvis/agent-plugins"
        assert row["disposition"] == "replaced"
        assert row["delivery_prd"] in {"00019", "00020", "00021", "00111", "00114", "00116"}
    assert not [
        row for row in mapping["regression_cases"] if row["delivery_prd"] == "00013"
    ]
    helper_rows = [row for rows in selected(mapping).values() for row in rows]
    for row in helper_rows:
        statuses = [
            row["evidence"]["status"],
            *(p["status"] for p in row["evidence"]["profile_evidence"].values()),
        ]
        assert "passed" not in statuses, row["source_regression_id"]


def test_review_custody_behaviors_moved_to_their_delivery_prd(mapping: dict) -> None:
    """a7-task-14 reseal: exactly the 22 review/custody/cap-check/tail-sweep
    behavior rows change owner (CLI-066..070, CLI-119, CLI-120, CLI-121..125,
    CLI-177..184, BEH-377, BEH-398); every other behavior row, and every
    field but delivery_prd on these 22, stays byte-identical. The one
    exception is the case id: it names the delivery PRD
    (test_inventory.py::reconcile), so it moves with the row."""
    shown = subprocess.run(
        ["git", "-C", str(ROOT), "show", f"{PRE_RESEAL_SOURCE_COMMIT}:tools/autopilot/source-map.json"],
        capture_output=True,
        timeout=60,
    )
    assert shown.returncode == 0, shown.stderr
    before = by_key(json.loads(shown.stdout)["behaviors"], "source_behavior_id")
    after = by_key(mapping["behaviors"], "source_behavior_id")
    assert set(before) == set(after)
    expected_owner = {
        **{bid: "00111" for bid in ("CLI-121", "CLI-122", "CLI-123", "CLI-124", "CLI-125")},
        **{
            bid: "00116"
            for bid in (
                "CLI-119", "CLI-120", "CLI-177", "CLI-178", "CLI-179", "CLI-180",
                "CLI-181", "CLI-182", "CLI-183", "CLI-184", "BEH-398",
            )
        },
        **{
            bid: "00114"
            for bid in ("CLI-066", "CLI-067", "CLI-068", "CLI-069", "CLI-070", "BEH-377")
        },
    }
    assert set(expected_owner) == RESEALED_BEHAVIOR_IDS
    changed = {bid for bid in before if before[bid] != after[bid]}
    assert changed == RESEALED_BEHAVIOR_IDS
    for bid in RESEALED_BEHAVIOR_IDS:
        old_row, new_row = before[bid], after[bid]
        diff_keys = {key for key in new_row if new_row[key] != old_row.get(key)}
        assert diff_keys == {"delivery_prd", "acceptance_cases"}, bid
        assert new_row["delivery_prd"] == expected_owner[bid]
        assert [case["case_id"] for case in old_row["acceptance_cases"]] == [f"agent-plugins-00020-{bid}"], bid
        assert new_row["acceptance_cases"] == [
            {**case, "case_id": f"agent-plugins-{expected_owner[bid]}-{bid}"}
            for case in old_row["acceptance_cases"]
        ], bid
        for case in new_row["acceptance_cases"]:
            assert case["status"] == "planned", bid


def test_unrelated_arrays_and_original_owners_stay_byte_semantic(mapping: dict) -> None:
    assert mapping["source_inventory_sha256"] == INVENTORY_SHA
    for key, expected in FROZEN.items():
        assert hashlib.sha256(canon(mapping[key]).encode()).hexdigest() == expected, key
    skipped = set(REFRESHED) | HELPER_TARGETS | AP00014_TARGETS
    others = [
        row
        for row in mapping["assets"]
        if row["destination_path"] not in skipped
        and not is_controller(row["destination_path"])
    ]
    assert hashlib.sha256(canon(others).encode()).hexdigest() == OTHER_ASSETS_SHA
    assets = single_assets(mapping, list(REFRESHED_STABLE))
    for path, expected in REFRESHED_STABLE.items():
        stable = {
            k: v
            for k, v in assets[path].items()
            if k not in ("destination_blob_sha256", "evidence")
        }
        assert hashlib.sha256(canon(stable).encode()).hexdigest() == expected, path
    old = [
        row for row in mapping["authored_file_owners"] if row["delivery_prd"] == "00012"
    ]
    assert hashlib.sha256(canon(old).encode()).hexdigest() == OLD_OWNERS_SHA


def assert_receipts_file(evidence: dict) -> None:
    artifact = ROOT / evidence["artifact_id"]
    assert artifact.resolve().is_relative_to(ROOT.resolve())
    assert digest(artifact.read_bytes()) == evidence["artifact_sha256"]
    receipts = json.loads(artifact.read_bytes())
    assert receipts["schema_version"] == 1 and receipts["prd"] == "00013"
    assert receipts["tasks"]
    for task in receipts["tasks"]:
        assert type(task["passed"]) is int and task["passed"] > 0, task
        assert task["tests"].strip() and task["command"].strip()
    assert receipts["real_host"]["status"] == "unavailable"
    assert receipts["real_host"]["reason"].strip()


def assert_successor_tasks(tasks: list) -> None:
    # Truthful test results: positive counts for runs of test files that exist.
    assert isinstance(tasks, list) and tasks
    for task in tasks:
        assert type(task["passed"]) is int and task["passed"] > 0, task
        assert isinstance(task["command"], str) and task["command"].strip(), task
        assert isinstance(task["tests"], str) and task["tests"].strip(), task
        for name in task["tests"].split(", "):
            assert re.fullmatch(r"tests/(?:[\w-]+/)*test_\w+\.py", name), name
            assert (ROOT / name).is_file(), name
            assert name in task["command"], name


def load_successor_receipt() -> dict:
    """Validate the default AP00018 successor receipt and return it."""
    successor = json.loads((ROOT / SUCCESSOR_RECEIPTS).read_bytes())
    assert type(successor["schema_version"]) is int
    assert successor["schema_version"] == 1
    assert successor["prd"] == "00018"
    historical = {
        "artifact_id": AP00013_RECEIPTS,
        "artifact_sha256": digest((ROOT / AP00013_RECEIPTS).read_bytes()),
    }
    assert successor["supersedes"] == historical
    revision = successor["package_revision"]
    assert re.fullmatch(r"[0-9a-f]{40}", revision), revision
    paths = successor["paths"]
    assert isinstance(paths, list) and paths
    assert len(set(paths)) == len(paths), paths
    for path in paths:
        # Normalized repo-relative paths only: no '..', '.', '//' or leading '/'.
        assert isinstance(path, str) and Path(path).as_posix() == path, path
        assert not Path(path).is_absolute() and ".." not in Path(path).parts, path
        assert path in REFRESHED[1:] or is_controller(path), path
        assert (ROOT / path).is_file(), path
    assert_successor_tasks(successor["tasks"])
    assert successor["real_host"]["status"] == "unavailable"
    assert successor["real_host"]["reason"].strip()
    load_tool().validate_successor_receipts(successor, historical)
    return successor


def successor_evidence(successor: dict) -> dict:
    return {
        "status": "passed",
        "artifact_id": SUCCESSOR_RECEIPTS,
        "artifact_sha256": digest((ROOT / SUCCESSOR_RECEIPTS).read_bytes()),
        "tested_package_revision": successor["package_revision"],
    }


def load_host_receipt() -> dict | None:
    """Validate the default AP00014 host receipt and return it, or None if absent."""
    if not (ROOT / HOST_RECEIPTS).is_file():
        return None
    host = json.loads((ROOT / HOST_RECEIPTS).read_bytes())
    superseded = {
        "artifact_id": SUCCESSOR_RECEIPTS,
        "artifact_sha256": digest((ROOT / SUCCESSOR_RECEIPTS).read_bytes()),
    }
    load_tool().validate_host_receipts(host, superseded)
    return host


def host_evidence(host: dict) -> dict:
    return {
        "status": "passed",
        "artifact_id": HOST_RECEIPTS,
        "artifact_sha256": digest((ROOT / HOST_RECEIPTS).read_bytes()),
        "tested_package_revision": host["package_revision"],
    }


def load_procedure_receipt() -> dict | None:
    """Validate the default AP00015 procedure receipt and return it, or None if absent."""
    if not (ROOT / PROCEDURE_RECEIPTS).is_file():
        return None
    procedure = json.loads((ROOT / PROCEDURE_RECEIPTS).read_bytes())
    superseded = {
        "artifact_id": HOST_RECEIPTS,
        "artifact_sha256": digest((ROOT / HOST_RECEIPTS).read_bytes()),
    }
    assert load_tool().helper_map_successor.validate_procedure_receipts(
        procedure, superseded
    ) == []
    return procedure


def procedure_evidence(procedure: dict) -> dict:
    return {
        "status": "passed",
        "artifact_id": PROCEDURE_RECEIPTS,
        "artifact_sha256": digest((ROOT / PROCEDURE_RECEIPTS).read_bytes()),
        "tested_package_revision": procedure["package_revision"],
    }


def assert_refreshed_evidence(assets: dict, mapping: dict) -> None:
    receipts_evidence = assets[sorted(HELPER_TARGETS)[0]]["evidence"]
    # The historical AP00013 receipt stays cited by the helpers.
    assert receipts_evidence["artifact_id"] == AP00013_RECEIPTS
    receipts = json.loads((ROOT / receipts_evidence["artifact_id"]).read_bytes())
    assert re.fullmatch(r"[0-9a-f]{40}", receipts["package_revision"])
    successor = load_successor_receipt()
    host = load_host_receipt()
    procedure = load_procedure_receipt()
    assert procedure is not None, f"{PROCEDURE_RECEIPTS} is missing, yet the map cites it"
    # Every other path the AP00015 receipt lists cites that receipt.
    listed = [path for path in procedure["paths"] if path not in REFRESHED[1:]]
    for path, row in single_assets(mapping, listed).items():
        assert row["evidence"] == procedure_evidence(procedure), path
    # autopilot.py cites AP00013 until a host or procedure receipt lists it.
    if REFRESHED[0] in procedure["paths"]:
        assert assets[REFRESHED[0]]["evidence"] == procedure_evidence(procedure)
    elif host is not None and REFRESHED[0] in host["paths"]:
        assert assets[REFRESHED[0]]["evidence"] == host_evidence(host)
    else:
        assert assets[REFRESHED[0]]["evidence"] == receipts_evidence
    for path in REFRESHED[1:]:
        # The latest receipt in the chain that lists the path certifies it.
        if path in procedure["paths"]:
            latest = procedure
        elif host is not None and path in host["paths"]:
            latest = host
        elif path in successor["paths"]:
            latest = successor
        else:
            latest = receipts
        revision = latest["package_revision"]
        sha = digest((ROOT / path).read_bytes())
        assert assets[path]["evidence"] == {
            "status": "passed",
            "artifact_id": path,
            "artifact_sha256": sha,
            "tested_package_revision": revision,
        }, path
        shown = subprocess.run(
            ["git", "-C", str(ROOT), "show", f"{revision}:{path}"],
            capture_output=True,
            timeout=60,
        )
        assert shown.returncode == 0, shown.stderr
        assert digest(shown.stdout) == sha, path


def test_new_helper_files_are_owned_and_digested_from_current_bytes(
    mapping: dict,
) -> None:
    assets = single_assets(mapping, sorted(HELPER_TARGETS) + list(REFRESHED))
    owners = by_key(mapping["authored_file_owners"], "path")
    for path in sorted(HELPER_TARGETS) + list(REFRESHED):
        assert assets[path]["destination_blob_sha256"] == digest(
            (ROOT / path).read_bytes()
        ), path
    for path in sorted(HELPER_TARGETS):
        row = assets[path]
        assert row["source_asset_id"] is None and row["source_blob_sha256"] is None
        assert_receipts_file(row["evidence"])
        owner = owners[path]
        assert owner["delivery_prd"] == "00013"
        assert owner["owner_repository"] == "buvis/agent-plugins"
        assert owner["source_asset_id"] is None and owner["source_blob_sha256"] is None
        assert owner["acceptance_cases"]
    assert_refreshed_evidence(assets, mapping)
    # Controller files are registered by AP00018, never claimed by AP00013 helpers.
    controller = [
        row["destination_path"]
        for row in mapping["assets"]
        if is_controller(row["destination_path"])
    ]
    controller_assets = single_assets(mapping, controller)
    for path in controller:
        assert "AP00013" not in controller_assets[path]["adaptation_reason"], path
        assert owners[path]["delivery_prd"] == "00018", path


def test_successor_receipt_supersedes_the_exact_ap00013_receipts() -> None:
    historical = (ROOT / AP00013_RECEIPTS).read_bytes()
    successor = load_successor_receipt()
    assert successor["supersedes"]["artifact_sha256"] == digest(historical)
    tool = load_tool()
    default = Path(tool.DEFAULT_SUCCESSOR_RECEIPTS).as_posix()
    assert default.endswith(SUCCESSOR_RECEIPTS), default
    near_miss = {"artifact_id": AP00013_RECEIPTS, "artifact_sha256": "0" * 64}
    with pytest.raises(ValueError):
        tool.validate_successor_receipts(successor, near_miss)
    assert (ROOT / AP00013_RECEIPTS).read_bytes() == historical


@pytest.mark.parametrize(
    "change",
    [{"failed": 7}, {"exit_code": 1}, {"failed": None}, {"exit_code": None}],
    ids=["failures", "nonzero-exit", "no-failed-count", "no-exit-code"],
)
def test_successor_and_host_receipts_refuse_a_task_that_did_not_pass_cleanly(
    change: dict,
) -> None:
    tool = load_tool()
    historical = {
        "artifact_id": AP00013_RECEIPTS,
        "artifact_sha256": digest((ROOT / AP00013_RECEIPTS).read_bytes()),
    }
    successor_artifact = {
        "artifact_id": SUCCESSOR_RECEIPTS,
        "artifact_sha256": digest((ROOT / SUCCESSOR_RECEIPTS).read_bytes()),
    }
    cases = [
        (tool.validate_successor_receipts, SUCCESSOR_RECEIPTS, historical),
        (tool.validate_host_receipts, HOST_RECEIPTS, successor_artifact),
    ]
    for validate, path, supersedes in cases:
        receipts = json.loads((ROOT / path).read_bytes())
        validate(receipts, supersedes)
        task = receipts["tasks"][0]
        for key, value in change.items():
            if value is None:
                task.pop(key)
            else:
                task[key] = value
        with pytest.raises(ValueError, match="failed|exit_code"):
            validate(receipts, supersedes)


def test_controller_assets_digest_current_bytes_and_cite_the_successor(
    mapping: dict,
) -> None:
    successor = load_successor_receipt()
    expected = successor_evidence(successor)
    controller = [
        row["destination_path"]
        for row in mapping["assets"]
        if is_controller(row["destination_path"])
    ]
    assert CONTROLLER_CONTRACT in controller
    assert len(controller) > 1
    assets = single_assets(mapping, controller)
    owners = by_key(mapping["authored_file_owners"], "path")
    for path in controller:
        row = assets[path]
        assert row["destination_blob_sha256"] == digest((ROOT / path).read_bytes()), (
            path
        )
        assert row["evidence"] == expected, path
        assert path in successor["paths"], path
        assert owners[path]["delivery_prd"] == "00018", path
        assert owners[path]["owner_repository"] == "buvis/agent-plugins", path
    contract = assets[CONTROLLER_CONTRACT]
    assert contract["source_asset_id"] is None
    assert contract["source_blob_sha256"] is None
    # A new authored asset: adapted, no section plan, no entry point.
    assert contract["disposition"] == "adapted"
    assert contract["section_plan"] == []
    assert contract["entry_point_gate"] == {
        "status": "not-applicable",
        "operation": "none",
        "entry_point": None,
    }
    cases = contract["acceptance_cases"]
    assert isinstance(cases, list) and cases, cases
    assert any(case.get("status") == expected["status"] for case in cases), cases
    assert owners[CONTROLLER_CONTRACT]["source_asset_id"] is None
    assert owners[CONTROLLER_CONTRACT]["acceptance_cases"]


def test_ap00014_probe_evidence_names_its_own_revision_and_time() -> None:
    """Cycle-3 R2: a reseal moved the receipt's package_revision while the
    probe records and the reason kept describing an earlier revision as
    "the tested package revision". The probes must name the revision they
    ran against and the time each ran, and a reason must not claim the
    sealed revision when the probes ran at an earlier one."""
    host = load_host_receipt()
    assert host is not None
    real = host["real_host"]
    probed = real["probe_package_revision"]
    assert re.fullmatch(r"[0-9a-f]{40}", probed)
    ancestry = subprocess.run(
        ["git", "-C", str(ROOT), "merge-base", "--is-ancestor", probed, host["package_revision"]],
        capture_output=True, timeout=60,
    )
    assert ancestry.returncode == 0, "probe revision is not the sealed revision or its ancestor"
    for host_id, probe in real["probes"].items():
        stamp = probe["probed_at"]
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", stamp), host_id
        assert stamp.replace("-", "").replace(":", "") in probe["evidence_path"], host_id
    if probed != host["package_revision"]:
        assert probed[:7] in real["reason"]
        assert "tested package revision" not in real["reason"]


def test_ap00014_rows_cite_the_host_receipt_and_digest_current_bytes(
    mapping: dict,
) -> None:
    """Every AP00014 asset row digests its current bytes and cites the host
    receipt once it lists the path, planned evidence otherwise; every AP00014
    owner row is owned by 00014 - including the two maintainer tools, which
    are owned but deliberately not packaged assets."""
    host = load_host_receipt()
    planned = {
        "status": "planned",
        "artifact_id": None,
        "artifact_sha256": None,
        "tested_package_revision": None,
    }
    assets = single_assets(mapping, sorted(AP00014_TARGETS))
    owners = by_key(mapping["authored_file_owners"], "path")
    for path in sorted(AP00014_TARGETS):
        assert assets[path]["destination_blob_sha256"] == digest(
            (ROOT / path).read_bytes()
        ), path
        if host is not None and path in host["paths"]:
            assert assets[path]["evidence"] == host_evidence(host), path
        else:
            assert assets[path]["evidence"] == planned, path
    asset_paths = {row["destination_path"] for row in mapping["assets"]}
    for path in sorted(AP00014_OWNED):
        assert owners[path]["delivery_prd"] == "00014", path
        assert owners[path]["owner_repository"] == "buvis/agent-plugins", path
        assert owners[path]["source_asset_id"] is None, path
        assert owners[path]["source_blob_sha256"] is None, path
        assert owners[path]["acceptance_cases"], path
    for path in sorted(AP00014_OWNED - AP00014_TARGETS):
        assert path.startswith("tools/"), path
        assert path not in asset_paths, path


def test_generator_digests_exactly_the_ap00014_asset_rows_this_file_asserts() -> None:
    """The generator owns these digests, so its tuple and this file's
    expectation are one invariant kept in two places. Drift between them
    silently returns the staleness AP00014_DIGESTED exists to prevent."""
    assert set(load_tool().AP00014_DIGESTED) == AP00014_TARGETS


def pinned_source_root() -> Path | None:
    candidate = Path(
        os.environ.get("AUTOPILOT_SOURCE_ROOT", ROOT.parent / "claude-autopilot")
    )
    probe = subprocess.run(
        ["git", "-C", str(candidate), "cat-file", "-e", f"{PIN}^{{commit}}"],
        capture_output=True,
        timeout=60,
    )
    return candidate if probe.returncode == 0 else None


def test_source_audit_accepts_the_generated_map(tmp_path: Path) -> None:
    source = pinned_source_root()
    if source is None:
        pytest.skip("pinned source checkout unavailable; set AUTOPILOT_SOURCE_ROOT")
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools/autopilot/check-source.py"),
            "--source-root",
            str(source),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert PIN in result.stdout


def test_generator_check_accepts_the_committed_map(tmp_path: Path) -> None:
    result = run_tool("--map", MAP, "--check", cwd=tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr


def readme_sections(text: str) -> list[tuple[int, str, str]]:
    matches = list(HEADING.finditer(text))
    sections = []
    for index, match in enumerate(matches):
        level = len(match[1])
        end = next(
            (m.start() for m in matches[index + 1 :] if len(m[1]) <= level), len(text)
        )
        sections.append((level, match[2], text[match.end() : end]))
    return sections


def has_sentence(text: str, *patterns: str) -> bool:
    sentences = re.split(r"(?<=[.!?])\s+|\n\s*\n", text)
    return any(all(re.search(p, s) for p in patterns) for s in sentences)


def test_readme_keeps_every_historical_section() -> None:
    text = (ROOT / "plugins/autopilot/README.md").read_text()
    headings = [title for _, title, _ in readme_sections(text)]
    for heading in HISTORICAL_HEADINGS:
        assert headings.count(heading) == 1, heading
    assert text.count("<!-- Historical source body begins. -->") == 11
    assert text.count("<!-- Historical source body ends. -->") == 11
    assert PIN in text
    for option in ("--list-capabilities", "--export-policy"):
        assert re.search(r"python3[^\n]*scripts/autopilot\.py[^\n]*" + option, text), (
            option
        )


def test_readme_documents_delivered_helpers_and_their_limits() -> None:
    text = (ROOT / "plugins/autopilot/README.md").read_text()
    new = [
        body
        for _, title, body in readme_sections(text)
        if title not in HISTORICAL_HEADINGS
    ]
    assert new, "no new README section"
    body = "\n".join(new)
    for capability in NEW_CAPABILITIES + LEGACY_CAPABILITIES:
        assert capability in body, capability
    assert "controller-required" in body
    assert re.search(r"(?i)\bexit(?:s|\s+code|\s+status)?\s+(?:with\s+)?`?3\b", body)
    assert has_sentence(body, r"(?i)custody", r"(?i)\bcap", NEGATION)
    assert has_sentence(body, r"(?i)publi", NEGATION)
    assert has_sentence(body, r"(?i)install", NEGATION)
    assert has_sentence(body, r"(?i)real[- ]host", r"(?i)unavailable")


def test_changelog_adds_the_provenance_and_readme_entry() -> None:
    text = (ROOT / "plugins/autopilot/CHANGELOG.md").read_text()
    unreleased = text.split("## [Unreleased]", 1)[1].split("\n## ", 1)[0]
    added = unreleased.split("### Added", 1)[1].split("\n### ", 1)[0]
    bullets = [line for line in added.splitlines() if line.startswith("- ")]
    assert [
        b
        for b in bullets
        if re.search(r"(?i)provenance|helper_dispositions", b)
        and re.search(r"README", b)
    ]


def test_generator_is_an_unshipped_stdlib_only_tool() -> None:
    assert TOOL.relative_to(ROOT).as_posix() == "tools/autopilot/update_helper_map.py"
    assert not list((ROOT / "plugins").rglob("update_helper_map.py"))
    tree = ast.parse(TOOL.read_text())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative import"
            names.add(node.module.split(".")[0])
        elif isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
    assert names
    assert names <= set(sys.stdlib_module_names) | {"__future__"}, names - set(
        sys.stdlib_module_names
    )


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores directory permissions")
def test_generator_neither_reads_nor_writes_live_autopilot_state(
    tmp_path: Path,
) -> None:
    root, cwd = tmp_path / "repo", tmp_path / "cwd"
    mapping = make_repo(root, "9" * 40, "live")
    live_dirs = [base / "docs/dev/project-management/autopilot" for base in (root, cwd)]
    for live in live_dirs:
        live.mkdir(parents=True)
        (live / "state.json").write_text('{"phase": "work"}\n')
        live.chmod(0o000)
    try:
        result = run_tool("--map", mapping, "--root", root, cwd=cwd)
    finally:
        for live in live_dirs:
            live.chmod(0o755)
    assert result.returncode == 0, result.stderr
    for live in live_dirs:
        assert sorted(os.listdir(live)) == ["state.json"]
        assert (live / "state.json").read_text() == '{"phase": "work"}\n'
    assert "helper_dispositions" in json.loads(mapping.read_bytes())
