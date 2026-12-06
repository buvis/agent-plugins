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
