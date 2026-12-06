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

## 3: Add verification.py tree observation: observe_tree, refused_shape, store_only_between, same_code

- Tess (initial): tests placed in sibling files `test_controller_evidence_tree.py` and `test_controller_evidence_between.py`, not in `test_controller_evidence.py`, because of the 800-line cap.
- Tess (initial): a direct `refused_shape` call on a listing with no symlinks needs no git context, but the test still chdirs into a temp git repo for those calls.
- Tess (initial): rule (e) (a7-d2-8) refuses any intermediate work-tree symlink component, whatever it points at.
- Tess (initial): a target that resolves to a directory symlink like `docs/dev/` (trailing slash) normalizes to the same path as `docs/dev`.
- Tess (initial): when `store_only_between` raises `ShapeRefused`, `same_code` may either propagate it or return False - the test accepts either.
- Tess (initial): `store_only_between` with an unknown sha returns False ("any git failure means False"), not a raised `GitError`.
- Tess (initial): left unpinned whether a change under `docs/dev/tmp/` counts as store-only in `store_only_between` (the contract names only `docs/dev/project-management/` there but both roots for `observe_tree`).
- Tess (initial): `observe_tree` with an expired deadline raises `bounded.BudgetError`.
- Tess (initial): `same_code` takes `tree` as a keyword argument.
- Tess (strengthen): `refused_shape()` reads blobs and does lstat checks relative to the process cwd, because its signature has no `repo_root` (follows the existing `monkeypatch.chdir` pattern).
- Tess (strengthen): added a toplevel-store-file dirt case for the nested-project hidden-flag test, inferred from "store roots joined with show-prefix".
- Tess (strengthen): used a second product file (`lib/b.txt`) for the "product file moves into the store" case instead of moving `lib/a.txt`, to keep `base_repo`'s harmless link target intact.
- Ivan (initial): `refused_shape` takes an optional `repo_root` (default `"."`) and `deadline` (default now + 60s); the tests call it with only the listing after a chdir.
- Ivan (initial): store roots are `prefix + docs/dev/project-management` and `prefix + docs/dev/tmp`, defined locally as `STORE_ROOTS`, not imported from `scripts/dirty_tree`; `store_only_between` uses only the first root, per the design text.
- Ivan (initial): `observe_tree` raises `ShapeRefused` on a refused shape instead of returning `clean: False` - required by the tests' `shape_rule` helper.
- Ivan (initial): `store_only_between` returns False for any non-zero `merge-base` exit (fails closed) rather than raising `GitError`.
- Ivan (initial): `same_code`'s `tree` parameter compares against `head^{tree}` (the recorded head's own tree), not against the current HEAD's tree - this is what the strengthened tests require and what defeats a `git replace` swap at the recorded head (a7-d2-7).
- Ivan (initial): link targets are read with one `git show <empty-tree> <blob>...` call per listing instead of `git cat-file --batch` (a7-d1-7's letter), because `bounded.run` feeds no stdin to the child process and extending it was outside this task's file allowlist; the one-call property and the stdout cap are preserved. Flagged for a follow-up PRD or task if `bounded.run` later gains a stdin parameter.
- Ivan (initial): the work-tree symlink check (a7-d2-8) covers only target components before the last one; a link whose own final component is itself a symlink is taken at face value.
- Ivan (initial): a target containing a newline, or longer than 4096 bytes, is treated as `store_link` rather than raising.
