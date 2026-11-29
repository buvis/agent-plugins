# Task 2 context diagnosis

## Failure Capture
- Session / task: native `/root/tess_2`, AP00085 task 2.
- Goal in progress: selection regression tests before implementation.
- Error: worker returned `abort_reason: context_overrun` after completing its test draft.
- Last successful step: test draft and narrow fail-first runs in three authorized test files.
- Last failed tool / command: none; this was a worker's self-reported cap calculation.
- Repeated pattern seen: none. The coordinator investigated before any retry or task split.
- Environment assumptions to verify: current context input, dispatch size, and the unit the worker used.

## Recovery Action
- Diagnosis chosen: wrong measurement unit, not a context-limit breach.
- Smallest action taken: inspect the exact session's raw `token_count` record and ask for a clarification with no file reads or work.
- Why this is safe: raw last input was 62,027 tokens. The worker confirmed it had estimated cumulative bytes of reads/output, including repeated reads, against 100,000 bytes. It had not measured context tokens. Cumulative API input of 580,612 includes repeated cached context and is not the current context size.
- What evidence would prove the fix worked: retain raw usage and clarification, keep the 100K-token input and 50,000-byte dispatch caps, use a fresh measured quality retry for only the two missing PRD scenarios.

The original rendered prompt was 34,716 bytes. Its work was independently
inspected: shape check found no tautologies; style gate exited 0. Two exact
PRD scenarios were still missing, so the normal quality retry was required.
The retry renders to 14,385 bytes. No task scope, estimator, runtime, skill,
or cap changed. The source Context-exceeded split path does not apply to a
cap assertion disproved by raw metadata and the worker's explicit correction.

## Agent Self-Debug Report
- Session / task: AP00085 task 2 test author.
- Failure: false context-overrun report.
- Root cause: bytes were compared to a token threshold.
- Recovery action: verify actual metadata, preserve the correction, continue with a fresh bounded quality retry.
- Result: success for diagnosis; task implementation remains pending.
- Token / time burn risk: avoid whole-task replays and unnecessary splitting; retry only the missing cases.
- Follow-up needed: finish all normal task gates and the fresh completion review.
- Preventive change to encode later: none in this PRD. The existing source already distinguishes byte and token caps; no workflow edit is authorized here.
