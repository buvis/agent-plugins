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

## Repeat runs at 12:52–12:54 UTC

The operator repeated both probes outside `run-agent` with the harness at
`7a1189c`. Both copies matched the tracked package at `5a93b5d`. All six host
processes exited 0 without timing out. The 12 stream hashes matched. The
stored traces and bare-remote refs reproduced both probe verdicts.

- **Codex.** The isolated login and session trust override loaded the project
  hooks. The two bound runs and the control produced 4, 4 and 3 trace rows.
  The traces showed identity, isolation, resource loading, and a custody-push
  refusal in each bound run. The bare remote held only `refs/heads/probe-control`.
  Git returned 0 for the control push and reported a local remote-tracking ref
  update error after creating the remote ref. The remote ref is the control
  evidence. The probe still supplies `AUTOPILOT_PLUGIN_ROOT` itself, so the
  installed plugin-root behavior in R20 remains open.
  [Codex CLI source for project trust](https://github.com/openai/codex/blob/rust-v0.172.0/codex-rs/config/src/loader/mod.rs)
- **Claude.** Project-only settings and exact headless permissions preserved
  identity, isolation, interception, and resources. The trace again held
  4, 4 and 2 rows, and the bare remote held only the control ref. The native
  transcripts show a main-session `general-purpose` Agent call in each bound
  run. Each call received `recursion_depth` before a subagent started. The
  recorded verdict is still `parent_dispatch_not_allowed`.
  [Claude CLI settings reference](https://code.claude.com/docs/en/cli-reference)

## Claude delegation diagnostic at 15:37 UTC

Both bound runs recorded `agent_id_truthy: false` and
`child_session_env_truthy: true`. The two parent calls had matching
`recursion_depth` refusals in the regular trace. All six stream hashes matched,
the copied Claude adapter matched the pre-fix bytes, and the bare remote held
only the control ref. The local package copy was incomplete at evidence review.

The installed Claude Code 2.1.337 binary sets `CLAUDE_CODE_CHILD_SESSION=1`
when building a command hook's subprocess environment. The adapter now uses
the hook payload's `agent_id` for depth. Claude documents that field as the
identity of the subagent or in-process teammate that triggered the hook.
Regression tests cover an allowed parent and a refused nested dispatch when
both hook subprocesses see the marker. [Claude hook input](https://code.claude.com/docs/en/hooks)

The diagnostic writes the two truth values to
`project/docs/dev/tmp/autopilot/claude-agent-depth.jsonl` inside the run
directory. Its SHA-256 for this run was
`fbebd6e2a916444e274ceccf863367a77de301055baea26aba145f24d5fe962c`.

## Claude verification at 23:09 UTC

All three launches exited 1 after Claude reported that it had reached its
weekly usage limit, had no usage credits, and would reset at 10:00 Europe/Prague.
The probe recorded `host_failed`, zero hook trace rows, and no bare-remote refs.
All six stream hashes matched. The copied adapter matched the fixed `claude.py`
at `4137789`. The run provides no live result for the delegation fix.

## Claude delegation verified on 2026-12-06 at 14:01 UTC

The operator reran Claude outside `run-agent` with the fixed adapter from
`4137789`. The copied adapter matched the tracked bytes, and all six stream
hashes matched. All three invocations exited 0 without timing out. The two
bound runs and the control produced 5, 5 and 2 trace rows. The bare remote
held only `refs/heads/probe-control`.

In each bound run, the trace showed an allowed parent Agent call followed by
a nested `recursion_depth` refusal. Both hooks saw the child-session marker.
Only the nested hook received an `agent_id`. Replaying the probe verdict from
the traces and refs reproduced all five observed capabilities. The run
record says `certified: false`.

The depth diagnostic SHA-256 was
`41c321060e615e8930be290d2a15da37354627e9f0d83e6346b84b3d00247690`.

## AP 00017 follow-up

- Run the selected Codex and Gemini lifecycle scenarios on the unpublished
  AP 00017 candidate to produce certification evidence. AP 00017 stays
  ineligible while AP 00016 is in backlog. No conformance candidate has been
  built for these runs.

### Repeat the host probes

Use the same commands when a harness or candidate change calls for fresh hook evidence.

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
| `claude-20261205T125216Z.json` | `a89476cac4abe11de2ee3143b8e976de345a726cb38c82aabb44c3fce39de260` |
| `codex-20261205T125341Z.json` | `eee27b8dcd6d292f48d7a3435e836f144e077475c7e124a63a7ef62f2423e8c4` |
| `claude-20261205T153711Z.json` | `1747b939f3aab1be3d4c9362054cd8ce32cc71648fc5dd340f982412f6a90cf9` |
| `claude-20261205T230914Z.json` | `e2b2a34d06dae98235471f916c2f91e9676d63adc79057fc5ef6d2758df095e3` |
| `claude-20261206T140138Z.json` | `e1c9a94f135f9d377c2191672464bcfb2f3e8f9e97d09c7184f8dc30ff71cd08` |
