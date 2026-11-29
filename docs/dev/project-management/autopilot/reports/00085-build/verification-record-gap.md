# Verification record gap

The required full suite ran once through the installed `autopilot verify` CLI
at 95f30c0e34b2f89468ecce207b95124bff4371a7:

`env AUTOPILOT_SOURCE_ROOT=/Users/bob/git/src/github.com/buvis/claude-autopilot uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q`

Actual runner result: `2460 passed, 1 xfailed in 564.39s (0:09:24)`.
Exit 0, zero failures and skips. No filters or exclusions. The strict expected
failure belongs to the existing AP00020 acceptance test. Raw full output is
retained in full-suite.txt. The source checkout was used read-only.

The wrapper exited 3, not 0. Its exact result is retained in
verification-wrapper-result.json: gate exit 0, clean tree, unchanged HEAD,
no timeout, but no parsed summary and no record. The installed
skills/run-autopilot/cli/verification.py:57 recognizes only
`PASS <n> FAIL <n> SKIP <n> EXIT <n>`; pytest emits its native summary instead.
This is a deterministic parser-format mismatch, not a red suite.

Followed the installed work/references/final-verification.md exit-3 procedure:
do not reopen a task, do not rerun merely to recover counts, and proceed with
the raw result and gap reported. No last-verification.json was hand-written,
and no installed skill/runtime/test was changed. Its absence remains real.

The fresh review session must follow its normal test gate. It cannot claim
reuse of a missing cache record. If it needs another verify invocation, its
command can run the actual suite and emit the installed summary format from
the actual runner result within that same invocation; it must never certify
a replayed log as a new test execution. A durable fix to the installed
summary parser is outside AP00085. No cap increase or approval is needed to
follow the documented exit-3 path.
