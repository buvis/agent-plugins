# AP00085 delivery refresh validation

Package revision: `e3aea5d8c4cf6866c066c530db3678296dd54861`.
The unchanged controller exporter exited 0 and changed no package bytes.
README's controller bundle digest matches current bytes:
`48bc64f54530b1cf81b4953b93dc9487c271b5fd3167bc4595a39b7e5a22930a`.

## Complete generated diff

Full diff: `docs/dev/tmp/00085-source-map.diff` (27174 bytes), SHA256
`f2bbab4a636e4398ae6dfbda9c1675ce193815e8f577b5c1f17c5162e124d515`.
An identical durable copy is `task-5-source-map.diff` beside this report, so
independent read-only reviewers need no ignored-path access.
Deterministic full-document comparison found only assets, resource_edges and
authored_file_owners changed. Every other top-level value is equal.
Assets: 143 to 144. Owners: 69 to 70. Edges: 990 to 993.
Every old asset remains in order, with unchanged source identity, source digest,
section plan, gate and disposition. Of 143 old assets, 36 changed evidence;
README, CHANGELOG, controller/main.py and lifecycle.py also changed destination
digests. No old acceptance case or adaptation prose changed.
Every old owner row and all 990 old resource-edge rows remain equal and in order.
The existing duplicate plugin.json destination rows remain unchanged.
The sole new asset and owner are controller/autopilot_state/scope.py.
The unchanged generator assigns its compatibility owner label 00018.
Actual refresh identity is AP00085, recorded separately in the current receipts.
All controller asset destination digests match current files.

The three new edges bind delivered README lines 467, 468 and 469 to the packaged
controller/main.py. They use existing packaged-resource fields, explicit refusal
rules and delivered-line provenance. The unchanged generator preserves them.
Generator refresh and `--check` both exited 0 after adding those rows.

## Historical observations

Byte-exact originals were copied before current-link reconciliation:

- historical/00018-v2-controller-delivery-receipts.json:
  `6736624eb765143e4495eb080c29f65a46aaca73d39a8816b2f4dc1135e3bd61`.
- historical/00014-v2-host-delivery-receipts.json:
  `c34ba65f2d906c48a87f12b51cd25a06134c05da4dd6a217158abdab30811c1b`.

Current links retain identical tasks and real_host objects. Added metadata binds
those observations to the archived receipts and original observed revisions:
controller d06c7b5373f79b6b18c34af73ee21b30a69a185c; host
46d27cf4b5412671ae26e1abe52fe6b00f86ac69. Earlier operator observations retain
their own revision. Current package pins use e3aea5d8c4cf6866c066c530db3678296dd54861.
No live host measurement or certification was performed or claimed.

## Exact gate

Command: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_helper_provenance_real.py tests/autopilot/test_package.py -q --tb=line -p no:cacheprovider`

Initial run: exit 1, 21 passed, 3 failed, 1 skipped, 0 xfailed, 2.70 seconds.
Output was returned by tool session 90759, not redirected to a log file.
Failures: package roster, README adaptation digest, resource closure.
The package test archives HEAD, so it cannot see the uncommitted map refresh.
Current-byte closure check identified exactly the three README edges above.
Coordinator committed metadata at `6f485260917026aaa3cb3234fa0dc3fceac811e5`.

Final exact command: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_helper_provenance_real.py tests/autopilot/test_package.py -q --tb=line -ra`

Final result: exit 1, 23 passed, 1 failed, 1 skipped, 0 xfailed, 3.58 seconds.
Raw output: `task-5-final-pytest.log` beside this report.
Skip reason: pinned source checkout unavailable; set AUTOPILOT_SOURCE_ROOT.
No filter, exclusion or plugin-disabling option was used in the final gate.
All package tests pass. The remaining provenance test freezes the complete
resource_edges array hash at test_helper_provenance_real.py:267. Its required
old hash excludes the three edges required by package closure for the current
README. Removing those edges restores the package closure failure. The unchanged
generator preserves edges and cannot resolve that conflict. No test or tooling
change was made. Resolving this needs a separate authorized package README
change with a new package commit/pin, or a change to the frozen test contract.
Task 5 is blocked on that conflict and makes no passing-gate claim.

## Sizing and safeguards

Exact base projection: 35304 bytes. Base conservative estimate: 126310 tokens.
Additional projections were measured before reading:

- docs/dev/tmp/00085-edge-projection.json: 1377 bytes,
  SHA256 10474c362bbf002b9fd9955729018fec4ab31f6e1fcdceca0d44982988a1d332.
- docs/dev/tmp/00085-edge-pattern-projection.json: 3 bytes,
  SHA256 37517e5f3dc66819f61f5a7bb8ace1921282415f10551d2defa5c3eb0985b570.
- docs/dev/tmp/00085-edge-patterns.json: 1566 bytes,
  SHA256 05b47c5ef43f1dd27d0e950138b4294d1b522de2947d35bf44dfc58e5228736d.
- docs/dev/tmp/00085-edge-refresh-projection.json: 1909 bytes,
  SHA256 92aab6bc6170b211e6fbb45c523a903f365f5286786f0c357ef4642c6a16a178.

Extra projection bytes: 4855. Conservatively adding one token per byte gives
131165 tokens, below the unchanged 150000 task cap. Worker input cap remains
100000 tokens. No full-map model read occurred. Full map parsing and diff
inspection ran in code. No generator, runtime, tests or AP00014 implementation
bytes changed. No exclusions were used. No commits or full-suite run occurred.
