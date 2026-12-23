# Discovery: Runner signal window and two text conflicts (review 5 of PRD 00015)

## Classification
Depth: standard | Date: 2026-12-23

Source: `idea.md` beside this file. The rows are R1, R3 and R5 of
`docs/dev/project-management/reviews/00015-autopilot-workflow-parity-v1-review-5.md`.
The file and line numbers below were checked on master at `0438db59` on 2026-12-23. PR #41 moved the lines that
the review names (`c622ff78` split `capture_run`).

## Problem

Review 5 of PRD 00015 left three rows as follow-ups. None blocks a run, and each is a small defect of the shipped
package.

- R1: a signal can end the codex runner and leave its backend alive. `capture_run` starts the backend in its own
  session and sets the signal traps only later. A TERM, INT or HUP that arrives between the two ends the runner with
  the default action, and nothing stops the backend.
- R3: two packaged texts give different answers for an authentication failure of a runner. An agent that reads the
  dispatch contract marks the step FAILED. An agent that reads the lane text routes to the native agent.
- R5: two steps of the review skill disagree on how often the suite runs on a local review.

## Requirements

### Must have
- R1: a TERM, INT or HUP that reaches the runner at any time after the backend start stops the backend (TERM, then
  KILL after the 10 s grace), and the runner exits with 143, 130 or 129. No window without a trap exists between the
  start of the backend and `arm_abort`.
- R1: a test sends the signal inside the window and asserts that the backend is dead. It fails on the current runner.
- R3: the dispatch contract and the lane texts state one rule. The rule is the one that the code has: an
  authentication failure on a non-zero exit is `route_unavailable` for a caller that has a native route at the same
  model. A caller with no native route (a direct `use-codex`, `use-sonnet` or `use-gemini` run) marks the step FAILED
  and prints the re-auth hint, as today.
- R3: a prose test binds the two texts to that rule.
- R5: step 3 and step 6 of the review skill state the same thing about the suite run on a local review. A prose
  test fails on the old wording.
- The delivery pins are re-sealed once, at the end, for all three changes.

### Nice to have
- R1: the same guard for the copilot route, which uses the same `capture_run`.

### Out of scope
- Any change to `integrations.classify_runner_result` or `integrations.next_action`. The code is the reference.
- The Gemini runner. It reports an authentication failure as exit 4, which is `route_unavailable` already.
- Row R8 of review 5. It is in the re-seal task of backlog PRD 00119.
- A rework of the runner. Its size rows (R2, R7 of review 5) are fixed or settled.

## Constraints
- `plugins/autopilot/skills/review-work-completion/SKILL.md`: change text inside existing lines only, and do not
  reword a source flag line of step 3. `test_each_local_review_step_keeps_most_of_its_base_lines_unmarked`
  (`tests/autopilot/test_procedures_review.py:721`) keeps most base lines of each local step, and the step sits at
  the floor of that guard.
- `plugins/autopilot/skills/use-codex/references/dispatch-contract.md` is in `TASK_FILES` of
  `tests/autopilot/test_procedures_small_skills.py:26`: its guards compare the file with the text of commit
  `d2070148`. Change the text inside the existing table row.
- The design of PRD 00015 lists the deltas of the runner port
  (`docs/dev/project-management/designs/00015-autopilot-workflow-parity-v1-design.md:554`). The trap fix is one more
  delta: the PRD states it.
- The runner is bash and must work with bash 3.2 (macOS) and without `python3` (then the backend has no own group).
- A pull request that re-seals a receipt merges with a merge commit (`AGENTS.md`, section Verification).

## Codebase Context
- **Relevant code (R1)**: `plugins/autopilot/skills/use-codex/scripts/codex-run.sh:303-343` is `capture_run`. The
  backend starts at lines 319-320 (`child=$!`). The watchdog subshell starts at lines 321-338. `arm_abort` runs at
  line 339. Until then the shell has only `trap cleanup EXIT` (line 202). `arm_abort` (lines 264-268) puts the pids
  into the trap text, so it needs both pids. `abort_run` (lines 243-260) stops the backend and exits with the code.
- **Relevant code (R3)**: `plugins/autopilot/scripts/integrations.py:41-50`: `classify_runner_result` returns
  `route_unavailable` for exit 3, exit 4, and a non-zero exit whose output holds `Failed to authenticate` or
  `OAuth session expired`. `next_action` (lines 59-62) answers `native_same_model` and spends no retry.
- **Texts (R3)**: `plugins/autopilot/skills/use-codex/references/dispatch-contract.md:56` (row "Auth expired": mark the
  step FAILED, print the re-auth hint). `plugins/autopilot/skills/use-sonnet/SKILL.md:45` applies that file verbatim.
  The lane rule is in `plugins/autopilot/skills/work/references/per-task-review.md:177` and
  `plugins/autopilot/skills/fast-track/references/lane-dispatch.md:236` and `:263`.
- **Texts (R5)**: `plugins/autopilot/skills/review-work-completion/SKILL.md:218` (step 3) says that `--verify` is the
  only run. Line 511 (step 6) says to run the verify call once more when the staged line is `counts unavailable`,
  `dirty` or `failed to run`, and calls it the sole writer of `last-verification.json`.
- **Conventions**: runner tests are in `tests/autopilot/test_codex_run_watchdog_drain.py`. Two of them send a signal:
  `test_a_signal_to_the_runner_process_group_stops_the_codex_session` and
  `test_a_signaled_runner_sends_term_to_the_run_and_exits_with_the_signal_code`. Prose pins of review fixes are in
  `tests/autopilot/test_procedures_review_c4.py`.
- **Integration points**: the 00015 receipt lists the three packaged files, so the re-seal is the one of PRD 00148:
  three receipts, `tools/autopilot/source-map.json` and the pin in `tests/autopilot/test_helper_provenance_real.py`.

## Success Criteria
- The new runner test passes, and it fails when line 339 of the runner is the first place that sets the traps.
- The two prose tests pass, and each fails on the text of master at `0438db59`.
- `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json --check` exits 0.

## Risks
- **A signal test of a short window is flaky**: make the window wide in the test. A stub backend start that waits, or
  a hook variable that delays the watchdog start, gives a window of seconds. Decide the means in the PRD.
- **A trap that runs before the pids exist stops nothing**: the early trap must record the signal and act when the
  pids are known. Decide the exact form in the PRD.
- **A text change breaks a guard that compares with the source text**: change inside existing lines, and run the two
  guard files named in Constraints.

## Open Questions
- R1: which form does the early trap take? Proposed: before the start of the backend, set traps that only store the
  exit code in a variable. After `arm_abort`, call `abort_run` at once when the variable is set.
- R3: where does the scope sentence go? Proposed: inside the "Auth expired" row of the dispatch contract.
- R5: which of the two statements is right on a local run? The code decides: read what the facade writes.

## Discovery Log

No question went to the user: the caller said to ask only what the context cannot answer.

### Q1: One PRD or three?
**Answer (inferred)**: one PRD with three tasks and one re-seal. The three rows share the re-seal, which costs a full
run of the suite and two commits. Source: the draft and the re-seal steps of PRD 00148.

### Q2: Which rule is right for an authentication failure?
**Answer (inferred)**: the rule of the code. `classify_runner_result` is shipped and tested, and the lane texts agree
with it. The dispatch contract row is the rule for a caller with no native route.

### Q3: Is the runner fix allowed by the design of PRD 00015?
**Answer (inferred)**: yes, as a new delta. PR #41 already added the signal traps (`3c4f770f`), and review 5 asked
for this fix "when touched".

### Q4: Which scope does the PRD get?
**Answer (given by the caller)**: `Scope: repo`.
