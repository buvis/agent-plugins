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

- The probe now gives Codex a separate home and uses a session config override
  for the active scratch checkout. It grants the workspace-write sandbox only
  one extra directory, the local bare remote for that run.
  Verify the Autopilot trace and a successful control push before reading the
  bound results as evidence of interception.
  [Codex CLI source for project trust](https://github.com/openai/codex/blob/rust-v0.172.0/codex-rs/config/src/loader/mod.rs)
- The probe now limits Claude to project settings and asks for a foreground
  general-purpose Agent call before the push. Its headless permissions approve
  the exact scratch push and allow the general-purpose Agent only in bound runs.
  Check for an allowed parent
  dispatch followed by a nested `recursion_depth` refusal in the same bound run.
  [Claude CLI settings reference](https://code.claude.com/docs/en/cli-reference),
  [Claude permission rules](https://code.claude.com/docs/en/permissions)
- Run the selected Codex and Gemini lifecycle scenarios on the unpublished
  AP 00017 candidate to produce certification evidence.

### Repeat the host probes

The installed Codex 0.172.0 app server listed the copied Autopilot hooks from
both scratch checkouts with the same project setting used by the probe.
Live hook execution and the control push still need an operator run.

1. Open a terminal outside `run-agent`.
2. Run `cd ~/git/src/github.com/buvis/agent-plugins`.
3. Run `mkdir -p docs/dev/tmp/autopilot/probes`.
4. Run `CLAUDE_CODE_OAUTH_TOKEN="$(<"$HOME/.local/secrets/claude-setup-token")" uv run --no-project --python 3.12 python tools/autopilot/probe-host.py claude`.
5. Run `probe_codex_home="$(mktemp -d)"`.
6. Run `CODEX_HOME="$probe_codex_home" codex login`.
7. Run `uv run --no-project --python 3.12 python tools/autopilot/probe-host.py codex --codex-home "$probe_codex_home"`.
8. Share the two printed evidence paths.

## Local evidence records

Files stay under `docs/dev/tmp/autopilot/probes/`. The matching subdirectories
hold the probe streams and scratch repos.

| Record | SHA-256 |
| --- | --- |
| `claude-20261205T105750Z.json` | `bed35f209b86e43d1e995aed33b0c8c9304aa81a98b0b1c13bb706d5f026d04f` |
| `codex-20261205T105852Z.json` | `5f4338db0dc31a03bf3636247b3a1c3dca1ddad2d182852157fc8899a713f2fa` |
