# Task 3 build evidence

Base: a40fbe5ab4ecc25aa130e6f8812773ac13cecdff. Scope, branch and PRD verified before dispatch.

Tess 14c48110: native gpt-6.1-sol/high, logical opus. Prompt 42,553 bytes. Initial author review removed an unspecified invalid-name diagnostic assertion before committing; the CLI contract requires an error but does not pin that diagnostic. Final initial runner: 11 failed, 36 passed, 132 deselected. Tests committed 5dc0c7e.

Devon 9bde383b: prompt 37,816 bytes, same native tier. All eight independent mutants passed the exact narrow runner, 47 passed and 132 deselected each. Raw sessions and numbered findings retained. Original main.py restored with apply_patch, SHA256 42675eb51c2e9353e09b291e88dcf64cc2ca4d77ffb03cbbacea36a053e6272e. No denials or test edits.

Tess strengthen 3238cc45: 17,506 bytes; all eight numbered weak points strengthened, none dismissed. CLI cases moved into scope_command_cases.py to respect the 800-line cap and re-exported through the required original test path. Existing non-CLI tests unchanged. Quality correction ee0b205f (12,843 bytes) declared the nine public test exports with __all__ and removed the split-orphaned json import. No assertion changed in that correction. Shape gate: 34 functions in the normal test module plus nine functions in the non-discovered case module, zero findings. The unchanged shape checker skips non-test-prefixed files, so its existing AST helper functions checked that case module directly. Style and split hygiene exit 0. Strengthened tests committed 6bd9366. Independent red: 24 failed, 36 passed, 132 deselected in 2.55s; all 60 CLI cases collect through the exact required original path.

Ivan b7b52fe5: prompt 22,664 bytes, native gpt-6.1-sol/high, logical opus. Source backend-opus route; host driver supports independent Anthropic completion review. No unsupported-provider fallback. Implementation and later gates remain in progress.

## Completion

Initial implementation committed 472f79d. Narrow post-commit verification: 60 passed, 132 deselected in 7.75s. Initial and final style/hygiene exit 0. Self-deslop skipped:trivial (initial implementation 25 net lines / two files; repair one net line / two files). Pat 7214cf76 ran real Sonnet/high tool-free session 4ca8f47d-fca2-4293-a3e2-df579fed04f7, exit 0 and parser exit 0.

Adjudicated its cwd default finding as a correctness regression despite LOW label. Fourth/final Tess dispatch 2e85cb3e added a regression; unchanged production failed once with FileNotFoundError, 1 failed in 0.06s. Test committed 5eb4a4d. No established contract result shape was available in the allowed Tess test files, so that optional additional case was omitted; scope explicit-root case proves the defect.

Bounded repair 0deb7bae used gpt-6-astra/high after the concrete gpt-6.1-sol opus defect, as host policy requires. Logical tier stays opus; both actual model contributions remain in the ledger. An earlier prompt telemetry row eee049e9 was superseded before dispatch to include the exact regression body. Repair committed 4c5e8d1. Exact CLI runner: 61 passed, 132 deselected in 7.38s, exit 0. A codebase search found the eager cwd default only here. Final style/hygiene exit 0.

Pat delta cd07165c resumed the same tool-free session, exit 0/parser exit 0, and no longer reports the cwd defect. LOW dispositions: duplicate pinned v1 regex and repeated public scope calls are small stable code, not correctness defects; function span passes the mandatory style gate and body nesting meets the limit. Explicit case imports fail loudly on rename, and the case-module docstring states the collection reason; no silent test loss exists. The ancillary git/directory path assertion does not replace the actual no-mutation tree assertion. Two short entrypoint loaders do not justify a new helper. Retain the Fixed entry to describe the verified explicit-root correction; the Added entry still covers the feature. Full raw findings retained in task-3-pat-1.md and task-3-pat-2.md. No open correctness finding.

Provenance normalization before the first audit: split the initially flattened completion record into log-backed initial gpt-6.1-sol/full (escalated on the verified regression) and final gpt-6-astra/lean (completed) attempts, following task 1 precedent. No previously reviewed snapshot exists or changed. Original raw dispatch evidence, tier, caps and task status remain unchanged.
