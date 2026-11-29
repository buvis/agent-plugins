# AP00085 build pause

Scope: `feature/ap00085-worktree-prd-scope`, PRD 00085 only.

Task 1 is complete: scope file API and pure filtering, committed tests,
adversarial strengthening, implementation, cleanup and Pat review. Two verified
review defects were repaired with fail-first tests. Final narrow verification:
94 passed in 10.73s. Style and test hygiene are clean. Model metadata is in
`00085-build/dispatch-models.jsonl`; both contributing OpenAI models are retained.

Task 2 tests are committed in dbbfb96. Its required Devon gate did not finish.
The first native turn was rejected by the platform. Its single source-authorized
infrastructure retry hit the host lifecycle-path hook on a literal string in
the required refusal message. No mutation or adversarial test ran. The target
selection implementation remains unchanged. See
`00085-build/task-2-dispatch-diagnosis.md` for exact evidence and the source stop rule.

The state CLI recorded task 2's aborted attempt, `subagent_infra_failure`, and
`phase == next_phase == paused` with a precise `pause_reason`. Task counts are
1/5 complete. The PRD remains in wip; no other PRD was selected. Caps remain
unchanged. The false byte-versus-token cap report was separately disproved by
raw metadata; see `00085-build/task-2-context-diagnosis.md`.

Verification before this pause:
- Repository validator: 4 packages, 16 skills, exit 0.
- Validator unit tests: 59 passed, exit 0.
- Diff whitespace and complete state/schema/task-count checks: passed.
- Full Autopilot suite, delivery/provenance reseal gates and completion review:
  not run because implementation is unfinished and the required gate is blocked.

Open work: finish task 2's normal gate and selection implementation, then task 3
CLI, task 4 documentation, and task 5 branch-local controller bundle, README
digest, current successor links and full-map regeneration. The unchanged full
generator and all package/provenance tests remain mandatory. The current source
map, delivery receipts, AP00014 implementation and historical receipts are
unchanged. No full map entered worker context. No implementation-model completion
audit is claimed; the next build must assemble it from retained raw contributors.

Recovery requires an operator decision after the host hook false positive is
resolved outside this PRD. Read the installed lifecycle Resume procedure before
any transition. Use its state CLI to resume task 2 from the committed tests;
preserve the aborted attempt and all evidence. Do not silently clear the pause,
raise a cap, bypass Devon, edit the installed workflow, or start another PRD.

The supervisor notified the AP00014 session that no reviewed AP00085 tip is available. AP00014 can continue independently. The agreed order still puts AP00014 first, with the combined evidence refresh after a reviewed AP00085 integration.

In an attended recovery, verify that the native reviewer can use the supported file-edit tool on the controller source before dispatch. The shell hook parsed the refusal message as a repository-root path. No lifecycle folder was part of the intended edit. Keep the hook and the review requirements in force.
