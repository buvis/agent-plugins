"""Admin page, with the Export button of PRD 00005 (commit 3f2a9c1)."""

from export import write_csv

EXPORT_BUTTON = '<a class="button" href="/admin/export">Export</a>'


def admin_page() -> str:
    return f"<h1>Orders</h1>{EXPORT_BUTTON}"


def export_today(db, today: str) -> tuple[str, bytes]:
    """The download behind the Export button: the file name and its content."""
    return f"orders-{today}.csv", write_csv(db, today)
