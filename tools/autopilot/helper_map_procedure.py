"""AP00015 procedure receipt step of update_helper_map.py.

Without --procedure-receipts, update_helper_map.py uses DEFAULT_PROCEDURE_RECEIPTS
under the root when that file exists. A valid AP00015 procedure receipt
supersedes the exact AP00014 host receipts loaded and comes last in the chain:
the earlier receipts skip their revision check for the paths it lists, it checks
those paths against its own package_revision, and it refreshes or registers
exactly those rows. Rows it does not list keep their evidence and owners.
"""

from __future__ import annotations

import argparse
import importlib.util
from collections.abc import Callable
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Loaded by path: tools/autopilot is not a package and is not on sys.path.
SUCCESSOR_SPEC = importlib.util.spec_from_file_location(
    "helper_map_successor", HERE / "helper_map_successor.py"
)
helper_map_successor = importlib.util.module_from_spec(SUCCESSOR_SPEC)
SUCCESSOR_SPEC.loader.exec_module(helper_map_successor)
PROCEDURE_RECEIPT_PRD = helper_map_successor.PROCEDURE_RECEIPT_PRD
DEFAULT_PROCEDURE_RECEIPTS = (
    "docs/dev/project-management/autopilot/reports/00015-procedure-delivery-receipts.json"
)


def add_procedure_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--procedure-receipts",
        type=Path,
        help="AP00015 procedure receipts JSON; defaults to "
        f"ROOT/{DEFAULT_PROCEDURE_RECEIPTS} when that file exists",
    )


def check_procedure_receipts(
    procedure: object, procedure_artifact: dict | None, host_artifact: dict | None
) -> frozenset[str]:
    """Refuse an invalid procedure receipt; return the paths it lists, none without one."""
    if procedure is None and procedure_artifact is None:
        return frozenset()
    problems = helper_map_successor.validate_procedure_receipts(procedure, host_artifact)
    if problems:
        raise ValueError("procedure receipts: " + "; ".join(problems))
    return frozenset(procedure["paths"])


def apply_procedure_receipts(
    result: dict,
    root: Path,
    procedure: dict | None,
    artifact: dict | None,
    register: Callable[..., None],
    refresh_rows: Callable[..., None],
) -> None:
    """Apply a checked AP00015 procedure receipt last: it owns every path it lists."""
    if procedure is None:
        return
    revision = procedure["package_revision"]
    cited = {"status": "passed", **artifact, "tested_package_revision": revision}
    listed = set(procedure["paths"])
    helper_map_successor.verify_listed_paths_match_revision(root, revision, listed)
    known = {row["destination_path"] for row in result["assets"]}
    for path in sorted(listed - known):
        register(
            result, root, path, cited,
            adaptation_reason=(
                "Newly authored AP00015 procedure asset; no pinned source asset or "
                "source sections. Delivery evidence records packaged bytes, not "
                "host certification."
            ),
            expected_outcome=(
                "The packaged AP00015 procedure asset exists at the recorded digest; "
                "it certifies no host execution."
            ),
            owner_expected_outcome=(
                "The packaged AP00015 procedure asset exists at the recorded digest."
            ),
            delivery_prd=PROCEDURE_RECEIPT_PRD,
        )
    refresh_rows(result["assets"], root, listed, cited, PROCEDURE_RECEIPT_PRD)
