# AP00085 bounded build plan

Scope: PRD 00085 only, branch `feature/ap00085-worktree-prd-scope`.
The reviewed design is reused. Prior stall records remain unchanged.

1. Create the scope file API and pure filter, with isolated contract tests.
2. Wire selection before eligibility and preserve the three existing result fields.
3. Add the scope CLI without controller state initialization.
4. Document the stable v1 format and commands.
5. Reseal current controller delivery bytes and regenerate the full source map.

Dependencies follow the PRD. Interface and test edits stay together because
they cannot pass independently. The first three tasks classify as opus/contract;
documentation and delivery refresh classify as sonnet. See the measured
`00085-bounded-plan.json` for estimates and unchanged caps.

The operator permits one estimator exception: the generated source-map output.
The estimate counts generator/support code and the exact bounded projection.
No worker or reviewer receives the complete map. The unchanged generator reads
the full map; final checks inspect every changed field and the complete diff
programmatically. The complete diff remains available on disk to reviewers.

Native workers use the host mappings. OpenAI implementation has an independent
Anthropic three-lens route in the host driver. Completion review runs in a fresh
session. Per-task Tess, Devon, Ivan, cleanup and Pat gates remain in force.

Risks: Git failure must fail closed; missing and empty scope differ; temporary
non-git selection fixtures need real Git initialization. Delivery pins describe
current package bytes, while historical host receipts retain their original
observations. AP00014 implementation and historical receipts stay unchanged.

Research: reuse inventory in the reviewed design; Git's worktree and rev-parse
documentation confirms private git paths; Python 3.12 os/tempfile documentation
confirms sibling-file atomic replacement. No dependency or utility package is
needed.

Unresolved questions: none.
