# AP 00014 v2 closeout

PRD `00014-autopilot-host-execution-v2.md` reached `prds/done/` on
2026-11-29 through batch `202611291453`: build, review cycle 1 converged
(cap 3), tail sweep, finalize. Recovery record:
`00014-v2-cycle-3-reconciliation.md`; dispositions:
`00014-v2-finding-dispositions.md`; review:
`00014-autopilot-host-execution-v2-review-1.md`.

## Delivery evidence

- Receipt `autopilot/reports/00014-v2-host-delivery-receipts.json`,
  `package_revision` `3dd2ca8`, real probes at the same revision
  (2026-11-29 15:10 UTC): no host observed a capability; status
  `unavailable`, never certified. Earlier agent runs (`a1dfcee`,
  `63fc135`) and operator runs (`330b17e`) stay separate.
- Gate on `23915a2` (clean checkout, read-only `AUTOPILOT_SOURCE_ROOT`):
  2286 passed, 1 xfailed (AP 00020 strict), 0 skipped. Validator 4
  packages, 16 skills; validator suite 59 OK; compatibility and
  source-map `--check` clean.

## Triage stubs closed

Each stub's own success criterion is "this file is no longer under
`prds/hold/`". Every row below is fixed and verified by the converged
review and the gate, or carries a recorded disposition and owner.

| Stub | Ledger row | Finding | Closure |
|---|---|---|---|
| 00068 | `202611151706` stall `eb9e7d070d06` | attempt-1 cycle-3 `cap_regression` | Resolved: recovery 2026-11-28 and this attempt; PRD accepted. |
| 00069 | `eb9e7d070d06-dd0` | controller-keyed duties refuse when unbound | Fixed: unbound hooks skip controller-keyed duties (design §8); cycle-3 decision R5. |
| 00070 | `eb9e7d070d06-dd1` | cycle-1 rework left the gate red | Fixed: gate green (2286 passed). |
| 00071 | `eb9e7d070d06-dd2` | `test_new_helper_files_are_owned_and_digested_from_current_bytes` unmet | Fixed: passes in the gate without AP 00014 exclusions. |
| 00072 | `eb9e7d070d06-dd3` | shipped hooks deny unrelated work | Fixed with 00069 (unbound skip). |
| 00073 | `eb9e7d070d06-dd4` | live probe cannot observe interception | Deferred: live certification, AP 00017 (v1c2-R23); probes rerun at `3dd2ca8`, unavailable. |
| 00074 | `eb9e7d070d06-dd5` (attempt-1 R1) | `run_live_gemini` preparation without handler | Fixed `aa7814e`. |
| 00075 | `eb9e7d070d06-dd6` (R2) | Claude hooks not activated | Rejected: activation belongs to a publication/install PRD (v1c1-R19, v1c2-R4, cycle-3 R2). |
| 00076 | `eb9e7d070d06-dd7` (R3) | capability constants | Rejected: v1c2-R10; observed evidence is separate (cycle-3 R3). |
| 00077 | `eb9e7d070d06-dd8` (R4) | Phase 2 live evidence missing | Fixed as evidence: real probes recorded in the receipt; certification deferred to AP 00017. |
| 00078 | `eb9e7d070d06-dd9` (R5) | stateful guards unbound vs bound | Rejected: design §8, seam owned by AP 00016 (cycle-3 R5). |
| 00079 | `eb9e7d070d06-dd10` (R6) | Gemini launch argv | Fixed `aa7814e`; prompt transport `c8e459c`. |
| 00080 | `eb9e7d070d06-dd11` (R7) | Gemini `resource_check` | Fixed `aa7814e`. |
| 00081 | `eb9e7d070d06-dd12` (R8) | `recorded_session` host check | Fixed `aa7814e`. |
| 00082 | `eb9e7d070d06-dd13` (R9) | delegation across runs | Fixed `aa7814e`. |
| 00083 | `eb9e7d070d06-dd14` (R10) | push classification | Fixed `ac421b8`, `5bd09f4`, `c157064`. |
| 00084 | `eb9e7d070d06-dd15` (R11) | declared-resource validation | Fixed `aa7814e`, `72c5f45`. |
| 00095 | `202611282319` stall `990968dc58b8` | attempt-2 cycle-3 `cap_regression` | Resolved: all nine rows fixed, PRD accepted. |
| 00098 | `990968dc58b8-dd6` (R8) | hook event key interpolation | Fixed `72c5f45`. |
| 00099 | `990968dc58b8-dd7` (R9) | builder path reuse after validation | Fixed `38585d2`. |
| 00100 | `990968dc58b8-dd8` (R10) | extensionless operand as directory | Fixed `5bd09f4`, `491f434`. |
| 00101 | `990968dc58b8-dd9` (R11) | push grammar superset | Fixed `5bd09f4`, `c157064`, `3dd2ca8`. |
| 00102 | `990968dc58b8-dd0` | no real host observed | Deferred: AP 00017; fresh probes at `3dd2ca8`, unavailable. |
| 00103 | `990968dc58b8-dd2` (R2) | reseal stamped old evidence | Fixed `77f511f`, `23915a2` (probe revision and time recorded, test pins it). |
| 00105 | `202611291453` deferred decision | duty coverage says intercepted while `activated: false` | Rejected for this PRD: activation and live interception belong to the publication/install PRD and AP 00017 (cycle-3 R2). Renumbered from 00104 (`3ef14ee`). |

00096 and 00097 are backlog PRDs owned by other work and stay untouched.

## Still open, durable elsewhere

- AP 00015 lane owner: merge `origin/master` when the worktree is idle.
  The lane was at build task 3 of 17 on 2026-12-04. The merge brings in
  `d3bf21a`, `831c602`, `2664db6` and the [00104 drift row](00012-post-pin-source-drift.md#fixes-made-outside-the-source-repo)
  from `2217023`. Check the 00104 row against the repin evidence before
  re-sealing the AP 00015 source map.
- Live host certification: [AP 00017](../prds/backlog/00017-autopilot-profile-conformance-v1.md).
  The operator probes observed identity, isolation, interception, and resources
  on both hosts. The 2026-12-06 Claude run also verified delegation. The results
  and remaining certification checks are in the
  [AP 00017 probe evidence](00017-real-host-probe-evidence-2026-12-05.md).
- Hook activation and installation: [intake 00110](../intake/new/00110-autopilot-hook-activation-and-install-owner/idea.md).
  Both compatibility registrations are inactive. Codex and Claude have
  separate hook assets, so a shared release PRD can use per-host acceptance
  after AP 00017. R20 and the related doctor gap in intake 00107 remain recorded.
  The user owns the decision to draft the release PRD and to publish.
- Codex prompt size and pytest subtest evidence: [PRD 00108](../prds/backlog/00108-autopilot-review-input-and-evidence-v1.md)
  covers intakes 00108 and 00109 and waits for AP 00015 and AP 00016.

## Closed after acceptance (2026-11-30, branch `bugfix/ap00014-followups`)

- Review-1 Bob R9: the successor and host receipt validators now refuse a
  task row unless `failed` and `exit_code` are the integer 0
  (`require_clean_tasks`). The AP 00013 receipt keeps its historical failed
  row and is not checked this way. Red first: 4 failing cases.
- Review-1 Bob R10: the test now pins the `codex.json escapes the plugin
  root` refusal and the untouched symlink. The unchanged test already failed
  against the pre-containment builder (`bff4bd6^`), so R10's replay came from
  a base that already had the check; the tightening only narrows which
  failure counts.
