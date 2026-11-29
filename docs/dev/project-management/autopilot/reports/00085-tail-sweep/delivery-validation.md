# Task 9 delivery metadata checkpoint

Measured 2026-11-29 at 16:24:44 UTC against package revision
`8efdec4ed3009a13f2878959e1d728386e748fdb` on
`feature/ap00085-worktree-prd-scope`.
CODEX_THREAD_ID: `01a2281e-2f07-7540-941c-2bdc4ec1ad00`.
Logical implementor tier: sonnet. Actual backend: OpenAI gpt-6.1-sol, medium.

Metadata is ready for the coordinator commit. The current exact gate is pending.
No archive tests, full suite, commit, workflow-state edit, frozen-source execution,
or product edit ran in this checkpoint. Earlier test measurements remain intact.

## Commands and current-byte checks

Each command ran once and exited 0:

1. `python3 tools/autopilot/export-controller-contract.py`
2. `python3 tools/autopilot/export-controller-contract.py --check`
3. `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json`
4. `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json --check`

The unchanged generators processed the complete map. Exported bundle and README
bytes equal package HEAD. Bundle SHA256 remains
`48bc64f54530b1cf81b4953b93dc9487c271b5fd3167bc4595a39b7e5a22930a`.
README SHA256 remains
`49935a00e917f10ec14faccc7dac15c0224113109b29f0b7faee87efe2060528`.
README contains the bundle digest. Generator and support bytes equal HEAD.

The complete generated git diff against package HEAD is retained at
`source-map.diff` beside this report: 22541 bytes, SHA256
`fcf57bbd0cd22eed3ea98ebe44959b475d1c082499616dd6cd29344c8559c4e2`.
The complete resulting map is 14168622 bytes, SHA256
`bbccef018ca78e5c655ea8987c95b2e8ece784b170c26367ba5e47c1653d9487`.
No full map entered model context. Deterministic assertions inspected the complete
documents and complete diff, not a filtered asset subset.

Only the top-level `assets` key changed. All 144 asset identities and their order,
source digests, acceptance cases, adaptation prose, plans, gates, dispositions,
and other fields remain equal. All 990 `resource_edges`, all 70
`authored_file_owners`, and every other top-level field remain equal.

Exactly 37 assets changed `evidence.tested_package_revision`; 36 changed
`evidence.artifact_sha256`. These are exactly the union of current controller and
host receipt paths. The README changes only its tested revision. Exactly three
assets also changed `destination_blob_sha256`: `plugins/autopilot/CHANGELOG.md`,
`plugins/autopilot/controller/main.py`, and
`plugins/autopilot/controller/autopilot_state/scope.py`.
No other nested asset field changed. Each of the 37 destination digests equals
the current file digest. The retained 7943-byte projection lists every changed
asset and field; the complete diff retains each old and new value.

All 16 AP00014 implementation paths in the current host receipt, excluding shared
README and CHANGELOG, equal package base
`e3aea5d8c4cf6866c066c530db3678296dd54861` byte for byte.

## Delivery links and historical evidence

Current controller receipt changed only `package_revision` to the package HEAD.
Its new SHA256 is
`603fb80a12a3ec411cf6f23e9a3af4c77cd55f24de45765ce3e09876ccc54d3e`.
Current host receipt changed only `package_revision` and the
`supersedes.artifact_sha256` link to that controller receipt. All other fields,
including `tasks` and `real_host`, remain equal to their prior values.

The archived original controller receipt remains 5536 bytes, SHA256
`6736624eb765143e4495eb080c29f65a46aaca73d39a8816b2f4dc1135e3bd61`.
The archived original host receipt remains 12212 bytes, SHA256
`c34ba65f2d906c48a87f12b51cd25a06134c05da4dd6a217158abdab30811c1b`.
Both equal their HEAD bytes and the historical pins in the current links.
Current-link `tasks` and `real_host` also equal their archived originals.
Their historical observations remain bound to controller revision
`d06c7b5373f79b6b18c34af73ee21b30a69a185c` and host revision
`46d27cf4b5412671ae26e1abe52fe6b00f86ac69`.
No new test observation or host certification is claimed.

The AP00085 receipt changes only `package_revision`, `status`, and the new
`pending_exact_gate` object. Its status is
`task_9_metadata_ready_exact_gate_pending`. Its old `tasks`, `real_host`, and
`metadata_revision_tested` remain equal. The earlier passing gate describes its
old committed metadata, not this checkpoint.

## Projection accounting and procedure deviation

Retained bounded projections under `docs/dev/tmp/`:

| Projection | Bytes | SHA256 | Measurement |
| --- | ---: | --- | --- |
| `task9-delivery-projection.json` | 7943 | `37c5d8ab9332ddea12b14a9960d59f5afe41b101a5566eae40876c5541c43517` | Before exposure |
| `task9-delivery-fields.json` | 206 | `4aab9717b446b300ca446a55911f76e4ee415950fd2ab311f6a993990b9955af` | Before exposure |
| `task9-delivery-schema-projection.txt` | 460 | `c33dd4732e038c34d110705e1cf21445745af49c3813f6a3b8647b7328a58f6f` | Retrospective |

Procedure deviation: the schema-only output was printed before measuring its
exact size. Original output reference: tool chunk `6a760c`, containing
`MAP_SCHEMA`, `ASSET_KEYS`, and `FIRST_ID None`. The retained 460-byte artifact
reconstructs those exact lines. It contains key names only. This is not claimed
as a pre-measured projection. Both later projections were measured before their
text was exposed. Total map projections: 8609 bytes, below the unchanged
40000-byte projection budget and 50000-byte dispatch cap.

Fresh source/support/test/docs/receipt allowance is 189699 bytes. It includes
the entire generator/support files, not just exposed snippets: generator 30797,
successor support 10478, exporter 4790; allowed tests 7997, 27233, 29319;
README 29976, CHANGELOG 18670, bundle 784; current receipts 6327, 13030, 4516;
and prior validation prose 5782 bytes. Tests were sized, not executed.

The coordinator preflight estimate was
`floor((189085 + 40000 + 12000 + 15000) / 4) + 55000 = 119021` tokens.
For actual accounting, remove 64549 bytes of tests that were only sized and
never read. Add all 117588 AP00014 implementation bytes and 17748 archived
receipt bytes read only by deterministic comparison. Count each unique input
once; repeated hashing does not introduce new model input.
The fresh conservative actual-input estimate is
`floor((189699 - 64549 + 117588 + 17748 + 5017 + 18674 + 8609 + 12000 + 15000) / 4) + 55000 = 134946`
tokens. This counts full source/support and machine-audit inputs, exact map projections, the
earlier 5017-byte prose prompt, the earlier 18674-byte changelog read, a
12000-byte task/prose allowance, 15000-byte additional-context allowance, and
55000 tokens of execution/output overhead. It counts all machine-read implementation,
archived receipt and README bytes, although their full text was never exposed.
The input component is 79946 tokens, below the
unchanged 100000-token worker guard; total is below the unchanged 150000-token
task cap. Using the full projection allowance instead gives 142909 tokens.
No guard, source path, exclusion, or test was changed. The sole generated-output
estimator exception remains `tools/autopilot/source-map.json`.

## Pending exact gate

The coordinator must commit this metadata first. The next bounded dispatch runs
`tests/autopilot/test_helper_provenance_real.py` and
`tests/autopilot/test_package.py` with `-q --tb=line` and
`AUTOPILOT_SOURCE_ROOT=/Users/bob/git/src/github.com/buvis/claude-autopilot`.
That frozen checkout is read-only audit input. This report records no passing
measurement for the pending gate.

## Final exact gate

Coordinator committed metadata at `394c1f57eb0bf3d25a458197c9cfbc936575dd64`.
The fresh command used `-q --tb=line -ra` on the two exact files, with the
pinned read-only source root. Tool session 74663 returned exit 0:
`25 passed in 8.68s`, zero failures, skips or xfails. Combined native output is
retained in `exact-package-gate.txt`. No filter, exclusion, plugin disabling or
test edit was used. The current AP00085 receipt records this new measurement;
all previous task measurements remain intact. No package pin, historical
receipt, successor link or generated map changed after that gate.
