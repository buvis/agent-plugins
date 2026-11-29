# Decision Audit Log: 00014-autopilot-host-execution-v2

PRD: `00014-autopilot-host-execution-v2.md`
Started: 2026-11-29T15:21:38Z
Completed: 2026-11-29T15:21:38Z
Autonomous: 8  |  Deferred: 3  |  Doubts: 0

### [autonomous] 2026-11-29T15:21:38Z

**Decision**: Attempt 3 re-entered the build gate with an empty state.tasks, although the PRD's nine tasks are already implemented and gate-verified on this branch

**Choice**: Planned three verification tasks instead of re-running /autopilot:plan-tasks, and completed them in this session without dispatching an implementor

**Rationale**: The operator admitted the PRD with the instruction to verify the nine cycle-3 repairs rather than redo them. A fresh plan-tasks run would have re-planned the nine PRD tasks and Phase 3 would have re-implemented committed, gate-verified code. Attempt 2 took the same shape: its review-1.md records three post-hoc record tasks and no code written in the build.

### [autonomous] 2026-11-29T15:21:38Z

**Decision**: work_start_sha had to be chosen for a PRD whose work landed across two earlier attempts

**Choice**: Set work_start_sha to 3a2c5a1a, the 2026-11-15 v2 task-plan commit, the same base attempt 2 reviewed from

**Rationale**: The invariant forbids shrinking the review diff. Taking the branch base 7a68da0 would have shown the fresh roster only the nine repairs and hidden the whole v2 delivery the completion review must judge.

### [autonomous] 2026-11-29T15:21:38Z

**Decision**: R1/R3/R8 (guards.py): is_git_push is 51 lines and its command-substitution shortcut matches 'push' as a substring, so pushd and pushed classify as pushes

**Choice**: auto-fix via the converged cycle's tail sweep

**Rationale**: Medium with a clear behaviour-preserving mechanical fix; R1 carries [3/4] consensus and R3+R8 are one defect raised by two reviewers (the consolidator split them on wording), so neither is single-voice

### [autonomous] 2026-11-29T15:21:38Z

**Decision**: Cycle 1 single-voice tail: 27 Medium/Low rows raised by exactly one reviewer (R4-R7, R9-R19, R22-R33)

**Choice**: discarded, each appended to reviews/00014-autopilot-host-execution-v2-ledger.json with its reason

**Rationale**: Phase 5 single-voice rule: a Medium or Low row whose Consensus cell is [1/N] is discarded, never a task. Ten of them are the known replay-tool subTest artifact (RESULT_RE lacks SUBFAIL) and three name files owned by closed PRD 00019, so none is a defect in this PRD's diff

### [autonomous] 2026-11-29T15:21:38Z

**Decision**: R2 (HIGH): duty coverage reports 'intercepted' from HOOK_REGISTRATIONS while both generated registrations declare activated: false and nothing shipped registers the hooks

**Choice**: settled deferral - excluded from the convergence test, recorded in deferred_decisions and the ledger

**Rationale**: Cycle-3 decision R2 plus v1c1-R19 and v1c2-R4 assign hook activation to the publication and installation PRD; the ledger already carries this settlement at contracts/hosts.json:7. A decision already taken does not block convergence (Phase 5 settled-deferral exclusion)

### [autonomous] 2026-11-29T15:21:38Z

**Decision**: `is_git_push` is 51 lines (def to last return, mechanical count) and breaks the 50-line limit. The cycle-3 R11 repair added the `_split_segments`, `_is_push_like` and early-return code to it. Move the per-segment tokenize and `git ... push` scan (lines 572-589) into a helper such as `_segment_names_git_push(segment)`. That leaves `is_git_push` as split, then loop, then indirect-marker fallback, and changes no behavior.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-11-29T15:21:38Z

**Decision**: The R11 repair leaves the old indirect-marker fallback only partly needed. The early return at line 567 now catches every `$(` or backtick command that contains `push`. `_is_push_like` also covers `eval`, `xargs`, `sh -c` and the other push-capable executables. The comment "a substitution's own segments are split apart above" reads backwards, because the check runs after the split. Fold the early return into `_is_push_like`, or drop the markers it already covers from `_INDIRECT_MARKERS`. Reword the comment either way.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-11-29T15:21:38Z

**Decision**: `is_git_push`'s command-substitution shortcut tests `"push" in command.translate(_QUOTE_CHARS)` as a substring, so `pushd $(mktemp -d)` and an `echo` of a substitution piped to `rg pushed` are classified as pushes; with `run_hook` passing `seam=None` in a bound session that refuses unrelated Bash work

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [deferred] 2026-11-29T15:21:38Z

**Decision**: Duty coverage says "intercepted" for Claude (all nine duties) and Codex (seven). It is derived from HOOK_REGISTRATIONS, not observed. The bundles also say `activated: false`, and plugin.json has no hooks field. `host_duty_coverage` uses these strings to unblock implementor roles. The PRD says to retain Claude hooks through supported packaging and prove interception. Nothing shipped registers the hooks, and no real run proved interception.

**Choice**: deferred

**Rationale**: deferred by review-close

### [deferred] 2026-11-29T15:21:38Z

**Decision**: The shipped Codex hook asset resolves `${AUTOPILOT_PLUGIN_ROOT}`, which no real Codex session sets (Codex exports `PLUGIN_ROOT` and `CLAUDE_PLUGIN_ROOT`); README states the launching environment must set it and the registration is `activated: false`

**Choice**: deferred

**Rationale**: deferred by review-close

### [deferred] 2026-11-29T15:21:38Z

**Decision**: No real-host probe observed any capability at the tested revision; identity, isolation and interception are unobserved on every host and the receipt records `unavailable` honestly

**Choice**: deferred

**Rationale**: deferred by review-close
