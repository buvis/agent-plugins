# Assumptions ledger (batch 202611301243, PRD 00020)

## 1: Freeze source lane/review/custody equivalence fixtures (review_policy_equivalence)

- Tess (initial): "Both pins" means source e960ef1 (`cli/lane.py` `classify`) and controller f40004a (`policy.route`), from design lines 627-634.
- Tess (initial): "Withheld `accept`" means the custody-discharge `accept` resolution, taken from attempt-1 design text and from custody staying unavailable until PRD 00116.
- Tess (initial): R in the cap table is the unresolved critical, high or doubt-unmet items, and the source cap branches follow `phase-review.md:57-66,168-170` at e960ef1.
- Tess (initial): the future `lane.classify` returns `named_paths` comparable as a tuple and `cards` as a list whose length is the card count; card id strings are not asserted.
- Tess (initial): the xfail reasons use the plan task names and numbers from `state.json` (tasks 4, 12, 13).
- Tess (initial): read `policy.py` (`route`) and `lifecycle.py` (`TRANSITIONS`, `TransitionRow`) although not listed, because the brief requires pinning against them.
- Tess (strengthen): a drained row (`next_phase ""`) ends the batch, and the PRD record stays at `work.phase == "done"`, taken from the `_drained` effect in `lifecycle.py`.
- Tess (strengthen): a malformed `production_paths` value falls back to treating every named path as production, per the `route` docstring.
- Tess (strengthen): exact defect names for mutations (`policy_digest_mismatch`, `schema_invalid`) taken from `review_evidence.check_evidence` and `binding_defects`, not found in a fixture expectation.
- Tess (strengthen): used `"0" * 64` as a well-formed digest value that differs from the real one.

## 2: Add bounded.py (bounded git/process runner, read_bounded) and route every PRD read through it

- Tess (initial): the design's `ProtocolError.rule = "prd_too_large"` does not exist today; the wire response exposes only the error code, so the integration test asserts `rejected_evidence` only.
- Tess (initial): `ReadBudget` is built with no arguments; to test the 256 MiB limit without allocating it, the test sets the public `spent` attribute directly.
- Tess (initial): the 1 MiB PRD limit is 1024*1024 bytes and inclusive (exactly 1 MiB plans, 1 MiB + 1 is refused).
- Tess (initial): the refusal exception type for read_bounded (too large, `..`, symlink, absolute path, missing file) is asserted as `(OSError, RuntimeError, ValueError)`, not a specific class.
- Tess (initial): `bounded.run` is tested with `sys.executable -I` children, not git, because only Python can express a hang, a flood or a grandchild portably.
- Ivan (initial): `run` passes HOME through as well as PATH, so git can still find the user's global config (later removed by the review fix - HOME is no longer passed).
- Ivan (initial): every PRD read uses a deadline of `time.monotonic() + 30`, because callers have no deadline to pass on.
- Ivan (initial): a PRD read refused for size or deadline is treated as unreadable in `select_eligible`, matching the old behavior for unreadable PRDs.
- Ivan (initial): the scope file read is bounded separately from `read_bounded` (not routed through it) because the scope file may legitimately sit outside the repo and may be a symlink - the review fix instead reused `bounded.PRD_LIMIT` as the byte bound while keeping scope.py's own read.
- Ivan (review fix): `PATH` and `TMPDIR` are read from `os.environ` at `run()` call time, not frozen into `SAFE_ENV` at import time, so tests that change `PATH` still see the change.
- Ivan (review fix): the scope file byte limit reuses `bounded.PRD_LIMIT` rather than a separate constant.
