"""Custody rows: a `cap_critical` review close holds its PRD until a later
discharge (PRD 00116). Pure functions over the `workflow` sub-document; a
row holds no finding copies (its findings are the `batch.review_deferrals`
rows with the same `prd` and `close_revision`)."""

from __future__ import annotations


def open_entry(workflow: dict, prd: str, *, site: str, commit_range: str, branch: str | None,
               cycle: int, close_seq: int, close_revision: int) -> dict:
    """`workflow` with one pending custody row appended to `custody`
    (default `[]`); the input is never changed."""
    row = {"op_id": f"{prd.removesuffix('.md')}-r{close_revision}-custody", "prd": prd,
           "site": site, "commit_range": commit_range, "branch": branch, "cycle": cycle,
           "close_seq": close_seq, "close_revision": close_revision, "follow_up": None,
           "discharge": None}
    return {**workflow, "custody": [*workflow.get("custody", []), row]}


def pending(workflow: dict, prd: str) -> list[dict]:
    return [row for row in workflow.get("custody", [])
            if row["prd"] == prd and row["discharge"] is None]


def stall_refusal(workflow: dict, prd: str) -> str | None:
    """`custody_required` unless a `cap_critical` stall of `prd` has its proof: a
    pending row whose `op_id` is the last review close's `custody_op_id`."""
    closes = (workflow.get("review") or {}).get("closes") or []
    op_id = closes[-1].get("custody_op_id") if closes else None
    if op_id is not None and any(row["op_id"] == op_id for row in pending(workflow, prd)):
        return None
    return "custody_required"
