# Task 2 build evidence

Base: 2d21cd4d0a514bb98c88ee92406baaad0969314b.
Scope, branch and PRD rechecked before task dispatch.

Initial Tess b819b7bb: 34,716 bytes, native gpt-6.1-sol/high, logical opus.
The false context-overrun claim was investigated and disproved; see
`task-2-context-diagnosis.md` and its raw evidence. No cap change or exception.
Observed initial narrow reds: scope selection 23 failed / 9 passed / 85
deselected; legacy lifecycle selection 4 failed / 29 deselected; integration
selection 1 failed / 4 deselected.

Quality retry e58fe257: 14,385 bytes. Added the exact two-wip scoped selection
and sequential wip-to-backlog scenarios. Shape check: 69 test functions, no
tautologies. Style exit 0. Tests committed dbbfb96 before Devon.

Devon pre-dispatch row f7a6d27e was superseded before execution to narrow the
runner. Corrected measured prompt: 28,618 bytes, dispatch 6c1ce614. No agent
ran on the superseded row.

Necessary existing consumer: `test_controller_integration.py` has an exact
selection-result assertion. Its test fixture now initializes Git and preserves
the three old fields with the required `scope: null`. No extra feature or
production module was introduced.

## Attended recovery and completion

Operator authorized apply_patch-only Devon recovery. Dispatch 725f2c81 completed with eight independent passing mutants; source restored exactly to SHA256 9dc7f2be6749c1aa851357cf9304141b293943daccb307e53db0de5deab93b36. All eight weak points strengthened by Tess, committed 88ca155. Its false cap report is disproved by raw metadata (69,138 input tokens); diagnosis retained. Independent red check: 38 failed, 9 passed, 85 deselected. No cap change.

Ivan 5931e07e: native gpt-6.1-sol/high, logical opus, source backend-opus route, supported independent Anthropic completion roster. Selection and changelog committed a40fbe5. Individual narrow checks: 47/4/1 passed; coordinator combined targeted run 52 passed, 118 deselected in 3.47s, exit 0. Shape checked 70 functions; style and split hygiene exit 0. Self-deslop skipped:trivial, net 10 implementation lines in two files.

Pat 7e4353de: real use-sonnet wrapper, Sonnet requested at high, tool-free session 5868bad9-ece5-4892-8b57-ce9e78f8b053; exit 0, parser exit 0, two LOW findings retained in task-2-pat.md. Changelog placement rejected: existing Added scope entry remains, new Fixed entry describes the corrected selection defect. Suggested result helper rejected: three short literals do not justify an extra abstraction. No unresolved correctness finding. Prompt includes complete task-owned code/test/changelog diff; unrelated durable pause/session records omitted as low-priority context under dispatch budget. Full repository diff remains on disk.
