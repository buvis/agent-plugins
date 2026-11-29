# Optional CLI rung preflight

The installed source hook doctor exited 1: summary 4 ok, 7 stale, 4 broken.
Its first broken TSV row is `missing /Users/bob/.codex/codex-hook`.
Other broken rows: the revive shell command was classified as a missing path;
analyze-instincts.py and observe_tool.py were classified empty. Stale rows:
protect_config.py, enforce_prd_location.py, block-suppression-markers.py,
gateguard-fact-force.py, validate_commit_msg.py,
block_working_document_redirects.py and _common.py.

Per the installed source, cached the optional CLI rung as unhealthy and skipped
the live probe. No hook was edited, disabled or repaired. Native workers and
their safeguards remain enabled. This is a local doctor scan, not a permission
denial or a claim that any hook executed incorrectly.

Timing deviation: the coordinator ran this required lazy preflight after
dispatching task 4's native documentation worker. The observed unhealthy
verdict confirms that worker's fallback route; no external implementation ran.
Task 5 reuses this batch-scoped verdict before dispatch. No history or model
identity was rewritten. Host hook repair is outside PRD 00085; the operator can
review this report separately. It does not block the source's native fallback.
