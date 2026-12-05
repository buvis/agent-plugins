# AP 00017 real host probe evidence, 2026-12-05

The operator ran the maintainer probe for Claude and Codex outside `run-agent`.
Both probe copies matched the tracked `plugins/autopilot/` files at `91276b3`.
All six host processes exited 0 without timing out. The stream hashes matched
the records, and `probe-host.py` reproduced both verdicts from the trace files
and local Git refs. These observations are inputs to [AP 00017](../prds/backlog/00017-autopilot-profile-conformance-v1.md).
Both records have `certified: false`.

| Host | Registration | Observed | Missing |
| --- | --- | --- | --- |
| Claude | `--plugin-dir` | Identity, isolation, interception, resources | Delegation (`parent_dispatch_not_allowed`) |
| Codex 0.172.0 | Project-local `.codex/hooks.json` | None | Identity (`session_not_traced`), isolation (`identity_not_observed`), interception (`control_did_not_execute`), resources (`no_trace_lines`), delegation (`capability_not_implemented`) |

## Trace and control results

- **Claude.** The trace has 4, 4 and 2 rows for the two bound runs and the
  control. It contains three session IDs and names the copied plugin on every
  row. Both bound pushes have a traced `missing_controller_seam` refusal.
  The local remote contains only `refs/heads/probe-control`. Both bound runs
  trace a `delegation: recursion_depth` refusal. Neither contains the allowed
  parent dispatch required to observe delegation.
- **Codex.** Every launch warned that untrusted project-local configuration
  was disabled. The logs show generic hook events, but neither scratch project
  has an Autopilot trace. The control did invoke `git push`. Its sibling bare
  remote failed to create a temporary object directory, and the logged
  workspace-write roots exclude that remote. No probe ref was written.
  `resource_check: passed` means the probe found no escaping trace row. With
  zero rows, resource loading remained unobserved. The probe injects
  `AUTOPILOT_PLUGIN_ROOT`, so this run supplies no evidence for the installed
  plugin root variable in R20.

## AP 00017 follow-up

- Use an isolated Codex configuration that loads the probe hooks. Give the
  probe command a writable local bare remote within its scratch boundary.
  Verify the Autopilot trace and a successful control push before reading the
  bound results as evidence of interception.
- For Claude delegation, trace an allowed parent dispatch followed by a
  nested `recursion_depth` refusal in the same bound run.
- Run the selected Codex and Gemini lifecycle scenarios on the unpublished
  AP 00017 candidate to produce certification evidence.

## Local evidence records

Files stay under `docs/dev/tmp/autopilot/probes/`. The matching subdirectories
hold the probe streams and scratch repos.

| Record | SHA-256 |
| --- | --- |
| `claude-20261205T105750Z.json` | `bed35f209b86e43d1e995aed33b0c8c9304aa81a98b0b1c13bb706d5f026d04f` |
| `codex-20261205T105852Z.json` | `5f4338db0dc31a03bf3636247b3a1c3dca1ddad2d182852157fc8899a713f2fa` |
