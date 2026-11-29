# AP00085 build completion

Build complete on feature/ap00085-worktree-prd-scope. All five tasks completed.
The PRD remains in wip for its required fresh-session completion review.

Scope file API, selection filtering/refusal and scope commands are implemented
and tested. README documents stable v1 and portable complete commands.
Controller bundle and README digest were regenerated/checked and stayed equal.
Current package delivery pins, a new AP00085 receipt and the full source map
were refreshed. Original receipt bytes and historical host observations remain
preserved separately from current delivery pins. No AP00014 implementation,
installed workflow, generator or test gate was changed or excluded.

Verification:

- Full Autopilot suite: 2460 passed, 1 xfailed, 0 failed/skipped; exit 0,
  564.39 seconds. Existing strict expected failure is AP00020 acceptance.
- Exact package/provenance files: 25 passed, zero failed/skipped/xfailed.
- Validator unit tests: 59 passed. Repository validator: four packages,
  16 skills. Marketplace check current. Whitespace, schema and task counts pass.
- Per-task quality, adversarial, style, cleanup and review gates are recorded
  in 00085-build/task-1.md through task-5.md. All supported correctness findings
  were repaired with fail-first tests. Rejected LOW findings have evidence.
- Complete map comparison preserves all 990 original edges and old owners;
  only the necessary asset/digest/evidence/owner refresh remains. Both failed
  and final complete diffs, exact projections and failed raw gates are retained.

Limitations and next gate:

- The installed verification wrapper exited 3 after the green suite because
  it does not parse pytest summaries. No cache record was written or fabricated.
  See 00085-build/verification-record-gap.md; fresh review owns its normal gate.
- The source hook doctor reports four broken targets and seven stale copies.
  No hooks were changed. Its native fallback is documented in
  00085-build/host-hook-doctor.md; host repair is outside this PRD.
- Completion review has not run. The log-backed model audit validates 19
  contributing dispatches, all OpenAI. Fresh review requires the complete
  independent Anthropic Alice/Blake/Bob roster, with all rubrics and receipts.
  Regenerate the audit if normal review entry initializes cycle 1.
- Keep PRD 00085 as the only scope. Finalization after review must close this
  PRD and drain; never select or evaluate another PRD. The supervisor owns
  AP00014 merge and the later combined evidence refresh.

Caps remain unchanged: task 150000 tokens, dispatch 50000 bytes, worker 100000
tokens, rework cap 2. Final conservative task-5 estimate: 147836 tokens.
Actual task-5 worker input peaks: 94164 and 80952. Only the generated map used
the operator-authorized estimator exception. No full map entered model context.
No task-created worktree, orphan branch or executed plan needs cleanup.
Required map projections and review evidence remain available.
