# PRD 00146 planning blocker

Measured 2026-12-19T09:42:12.677963+00:00.

The installed plan-tasks step 4.5 counts each touched file in full. tools/autopilot/source-map.json is 14288307 bytes, giving 3,572,077 tokens before overhead. The delivery task estimates 3,639,325 tokens against the 150,000 limit.

One split pass assessed file boundaries: receipt (7,737 bytes), source map (14288307 bytes), provenance tests (35,326 bytes). The source-map-only piece remains above 3.6 million tokens. Capability splitting the map refresh still touches the same file and cannot reduce this mandated estimate. No eligible split satisfies the installed rule.

The canonical oversized_task recovery parks this PRD and removes orphan planning tasks. No implementation or regression tests ran. Catchup validator passed; full-suite gate did not run. The design has both native OpenAI and independent Anthropic review evidence; three non-blockers and two questions remain in its review log. Native Claude weekly and Copilot monthly quota failures are retained; Kiro completed with observed claude-sonnet-5.5/xhigh. Its raw metadata also reports an unrelated calcard MCP connection error; no reviewer tool calls were used.

Only PRD 00146 is authorized. End this scoped batch after parking; do not select another PRD. Resume requires resolving the estimator policy for generated source-map edits, then returning the held PRD to WIP through the normal workflow. Do not silently discount file bytes or raise the cap.
