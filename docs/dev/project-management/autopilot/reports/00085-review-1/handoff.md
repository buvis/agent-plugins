# AP00085 review-cycle 1 handoff

Review finished. Seven findings are queued in four canonical Tail sweep tasks,
IDs 6, 7, 8 and 9. Phase and next_phase remain review; cycle remains 1, cap 2.
The source Tail sweep step 3 requires a fresh work session before any repair.
No phase-done call is permitted at this pending-sweep handoff.

Required Anthropic Alice, Blake and Bob all completed through the host helper,
using Kiro / claude-opus-5.5 / xhigh. Every process was awaited. All receipts,
raw outputs, stderr and complete rubrics remain intact. Host adapter.review_gap
returned None after recording review_cycles. Carl's optional wrapper exited 3
before a backend ran; its nesting guard remains enabled.

The complete review, all 24 dispositions, all 41 raw source findings and
decision-gate/tail-sweep findings JSON are retained. Both batches are applied.
No Critical or High finding remains. Bob D1-D5 pass. Raw Alice R1/R10 and
Blake B7 failures remain visible and were not rewritten by adjudication.

Fresh verification: 2460 passed, 1 expected strict AP00020 xfail, zero failures
or skips, exit 0, 550.51 seconds. The installed verifier wrote its own record.
Validator passed (four packages, 16 skills); validator unit tests: 59 passed.
Schema and task counts pass. No new production or test changes ran here.

## Resume Tail sweep step 3

Run only the installed work pipeline for queued IDs 6 through 9, sequentially
because these groups share source, tests and delivery evidence. Use every
mandatory test-authoring, adversarial, style, per-task-review and final
verification gate. Use apply_patch for normal source/test edits and temporary
Devon mutations/restoration. Preserve guards, raw evidence and actual models.
Use native sonnet mapping gpt-6.1-sol/medium and the existing escalation policy.
Do not replay completed original tasks 1 through 5.

Task 6 owns minimal shared test helpers, the exact PRD test name and the second
real linked worktree assertion. Task 7 owns dangling-symlink and physical-LF
regressions and fixes. Task 8 owns one shared name-validation path and clear
invalid-name diagnostics, including the writer message quoted in its finding.
Task 9 owns the unreleased changelog correction. Preserve every verbatim
finding in each task; do not replace its acceptance scope with this summary.

After all byte changes, complete PRD-required delivery closure: run the
unchanged controller exporter and source-map generator, reconcile current
delivery pins and successor receipt, preserve historical receipts/observations,
and run exact package/provenance gates against current bytes. This closure is
part of the original PRD, not permission to edit generator/runtime or AP00014.
Use the same bounded map projections and estimator exception; never load the
whole generated map. Count generator code and exact projections. Caps remain
150000 task tokens, 50000 dispatch bytes and 100000 worker input tokens.

Use AUTOPILOT_SOURCE_ROOT=/Users/bob/git/src/github.com/buvis/claude-autopilot
for read-only pinned package audit. Use bash docs/dev/tmp/ap00085-verify.sh
for the full unfiltered suite and installed verification counters. Do not
fabricate or modify last-verification.json. The R11 validator check is queued.

## After sweep completion

Do not reopen completion review or increment cycle. Keep the original model
audit and receipts unchanged. Build the required companion
00085-autopilot-worktree-prd-scope-v1-tail-sweep-models.json audit for the entire
current task set, copying original evidence rows and adding every sweep test
writer, implementation, repair and model switch from raw logs. Every sweep
attempt must name review_cycle 1. Check adapter.review_gap against an in-memory
phase done candidate, then use canonical phase-done --outcome converged and
hand off to a fresh finalize session. Preserve verify/sweep escapes per source.

Finalize only 00085, with all single-PRD closeout steps and phase-done drained.
Never select or evaluate another PRD. The supervisor owns the coordinated
AP00014 merge and combined evidence refresh.
