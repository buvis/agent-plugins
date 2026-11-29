# AP00085 delivery refresh feedback retry

Package revision: `d5177a1ede115b1204adf7f4cef50afbdf26f840`.
The coordinator committed the portable installed-argv README correction before
this refresh. The three commands retain their complete arguments and line
numbers. No runtime, tool or test bytes changed in this retry.

## Complete generated diff

The unchanged exporter, generator refresh and generator `--check` each exited 0:

- `python3 tools/autopilot/export-controller-contract.py`
- `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json`
- `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json --check`

The bundle remains unchanged, and README records its SHA256:
`48bc64f54530b1cf81b4953b93dc9487c271b5fd3167bc4595a39b7e5a22930a`.
Direct invocation of the unchanged resource-closure checker returned `[]`.
This is a current-byte check, not the pending archive-based exact gate.

Complete final diff against `e3aea5d` is saved in
`docs/dev/tmp/00085-source-map-final.diff` and byte-identical durable copy
`task-5-source-map-final.diff` beside this report. It is 24752 bytes, SHA256
`99d23ee6d2f14335a7a0130cd6668f7c58438f58cfd2e2728f3e1928adb0e886`.
The failed original diff remains unchanged at `docs/dev/tmp/00085-source-map.diff`
and `task-5-source-map.diff`, SHA256
`f2bbab4a636e4398ae6dfbda9c1675ce193815e8f577b5c1f17c5162e124d515`.

Deterministic complete-document comparison found only `assets` and
`authored_file_owners` changed. Counts: assets 143 to 144, owners 69 to 70,
resource edges 990 to 990. All 990 original resource edges and all 69 original
owner rows remain equal and in order. Only the three added AP00085 edge rows
were removed before running the unchanged generator.

Every original asset remains in order with unchanged identity, source digest,
section plan, gate, disposition, acceptance cases and adaptation prose.
Exactly 36 original assets changed evidence or destination digest.
The sole added asset and owner are `controller/autopilot_state/scope.py`.
Its generator compatibility owner label remains 00018; actual delivery identity
is AP00085. Controller and README destination and evidence digests match current
files. Current successor links match their referenced receipt digests.
Every AP00014 implementation path listed in its receipt, excluding shared
README and CHANGELOG, remains byte-identical to `e3aea5d`.

## Current pins and historical observations

Current controller and host delivery links pin the committed package revision
above. Their `tasks` and `real_host` objects remain exactly equal to the archived
originals. Their historical metadata still binds the controller observations to
`d06c7b5373f79b6b18c34af73ee21b30a69a185c` and host observations to
`46d27cf4b5412671ae26e1abe52fe6b00f86ac69`. Earlier operator pins remain unchanged.
No new host observation or certification is claimed.

Immutable archived original receipt SHA256 values remain:

- Controller: `6736624eb765143e4495eb080c29f65a46aaca73d39a8816b2f4dc1135e3bd61`.
- Host: `c34ba65f2d906c48a87f12b51cd25a06134c05da4dd6a217158abdab30811c1b`.

The original validation report and failed raw gate log remain unchanged.
AP00085 receipt tasks still describe their actual old measurements; its
`metadata_revision_tested` still identifies that historical failed gate.
The current status is `retry_metadata_ready_exact_gate_pending`.

## Retry sizing and pending gate

Read-only generator/support input sizes: update_helper_map.py 30797 bytes,
helper_map_successor.py 10478 bytes, export-controller-contract.py 4790 bytes,
test_resource_closure.py 7997 bytes. The exact base map projection is 35304
bytes. Retry edge projection is 1821 bytes; final validation projection is
1594 bytes. Additional projections were measured before their text was exposed.
No full map text entered model context; complete parsing and diff inspection
ran deterministically. Retry input stays below its 100000-token guard.

Stop at this checkpoint for the coordinator metadata commit. Then run the two
exact test files with Python 3.12 and no exclusions, setting the read-only
`AUTOPILOT_SOURCE_ROOT=/Users/bob/git/src/github.com/buvis/claude-autopilot`.
Keep all prior failures and skips as historical evidence. No exact gate,
whole-suite run or commit was performed during this checkpoint.

## Final exact gate

The coordinator committed metadata at `17a765d` and retained the previous raw
gate log at `1ef15b8`. The exact gate tested HEAD
`1ef15b8e9e243199606053a7be60a53e3ada6889`:

`AUTOPILOT_SOURCE_ROOT=/Users/bob/git/src/github.com/buvis/claude-autopilot uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_helper_provenance_real.py tests/autopilot/test_package.py -q --tb=line -ra`

Result: exit 0, 25 passed, 0 failed, 0 skipped, 0 xfailed, 10.14 seconds.
Raw combined output is `task-5-retry-final-pytest.txt` beside this report.
It was captured from tool session 86405 and saved with apply_patch.
The first launch was blocked before execution because the shell redirect hook
requires development artifacts to use the write/edit tool. The same command
then ran once without redirection; no gate was retried to recover counts.
No exclusions, filters or plugin disabling were used. The existing pinned
source audit ran with its read-only checkout, so the earlier environmental skip
did not recur. Earlier failed measurements and skipped results remain intact.

AP00085 current status is now `passed`; its newest task records these counts
and the tested metadata revision. No current map, package pin, successor receipt,
historical observation or final diff changed after the gate. No full-suite run
or commit was performed by this worker.
