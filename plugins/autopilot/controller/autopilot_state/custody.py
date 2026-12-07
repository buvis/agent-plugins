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
    """Every custody row of `prd` not yet discharged."""
    return [row for row in workflow.get("custody", [])
            if row["prd"] == prd and row["discharge"] is None]
