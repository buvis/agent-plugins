# PRD 00146 planning blocker

Measured 2026-12-19T09:42:12.677963+00:00.

The installed plan-tasks step 4.5 counts each touched file in full. tools/autopilot/source-map.json is 14288307 bytes, giving 3,572,077 tokens before overhead. The delivery task estimates 3,639,325 tokens against the 150,000 limit.

One split pass assessed file boundaries: receipt (7,737 bytes), source map (14288307 bytes), provenance tests (35,326 bytes). The source-map-only piece remains above 3.6 million tokens. Capability splitting the map refresh still touches the same file and cannot reduce this mandated estimate. No eligible split satisfies the installed rule.

The canonical oversized_task recovery parks this PRD and removes orphan planning tasks. No implementation or regression tests ran. Catchup validator passed; full-suite gate did not run. The design has both native OpenAI and independent Anthropic review evidence; three non-blockers and two questions remain in its review log. Native Claude weekly and Copilot monthly quota failures are retained; Kiro completed with observed claude-sonnet-5.5/xhigh. Its raw metadata also reports an unrelated calcard MCP connection error; no reviewer tool calls were used.

Only PRD 00146 is authorized. End this scoped batch after parking; do not select another PRD. Resume requires resolving the estimator policy for generated source-map edits, then returning the held PRD to WIP through the normal workflow. Do not silently discount file bytes or raise the cap.

## Approved retry

On 2026-12-19 the operator selected the generator-only exception for PRD 00146. Requeue the PRD and use named selection. The exception applies only to the context estimate for regenerating `tools/autopilot/source-map.json` with `tools/autopilot/update_helper_map.py`. Keep the map in the task's writable files. Count the bytes of any bounded excerpts or summaries intended for the model. Let the generator read and rewrite the full map on disk. Do not hand-edit the map or load its full contents into the model context. If regeneration requires either action, stop and record the reason.

Run the generator's `--check`, verify the scoped map changes and delivery receipts, and retain the normal task tests, full-suite, repository validation, and fresh-session review gates. The 150,000-token cap and the installed skill remain in effect. The exception applies to this file and this PRD only.

On 2026-12-20 the resumed AutoCodex wrapper selected PRD 00021 before loading the session scope. The session paused before dispatch. The recovery restored the unchanged 00021 file to the backlog and used `autopilot enter --prd 00146-autopilot-report-inactive-reviewers-v1.md` to select 00146 before relaunch.

The next run paused after Task 2 because the Task 1 native Codex worker did not record its served model. The first run's commits and `00146-build-provenance-pause.md` remain on `bugfix/autopilot-inactive-reviewers` at `8c35a08a`. This retry starts at pre-implementation commit `0b2dec1f` so no code or test from the unresolved attempt contributes. Use a worker route with observed model evidence for each task. Keep the original PRD budget start at `2026-12-20T09:49:04Z` and every required review gate.
