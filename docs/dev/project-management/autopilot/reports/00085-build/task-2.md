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
