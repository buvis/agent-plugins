# Lane Dispatch

Paths in this reference follow `SKILL.md` § Portable entry point: packaged
files are relative to the skill folder, project artifacts to the project root.
A dispatch block's `prompt:` line stands for the read-by-reference prompt of
`SKILL.md` § Dispatch prompts with that rendered file's absolute path filled
in, and `<prompt renderer>` is the host helper that section names.

**Named agent types.** `autopilot:ivan`, `autopilot:alice`, `autopilot:blake` and
`autopilot:eve` resolve only on a host that registers the persona files; this
package ships the files, not the registration. When a dispatch fails with
`Agent type '<name>' not found`, or the host has no named-agent registry, send the
same prompt to the host's generic agent (`general-purpose`) at the block's `model:`.
A reviewer gets read tools only, never `Edit` or `Write`; Ivan gets his allowlist.
Report `route: <persona> generic <model>`. This is a route change and spends no
retry.

One block per lane: render the prompt, send the dispatch; the controller also
opens a ledger row, in each lane's controller subsection. Run them from an
attended session, or in a loop session with the Watcher (`SKILL.md`
§ Preconditions and § Controller loop session): two reviewers live in
background Bash and a headless turn kills it.

Ten kinds reach the controller's ledger: `fast-track:tess`, `fast-track:ivan`,
`fast-track:fanout`, `fast-track:alice`, `fast-track:blake`, `fast-track:eve`,
`fast-track:bob`, `fast-track:carl`, `fast-track:victor` and
`fast-track:delta`.

## Tess: the test author

Runs only when the card's `## Tests` section is empty. It reads the card alone.

```bash
<prompt renderer> ../work/references/tess-prompt.md \
  --out docs/dev/tmp/fast-track-<item>-tests.txt \
  --set TASK_SUBJECT=<item> \
  --set-cmd TASK_DESCRIPTION="cat docs/dev/tmp/fast-track-<item>-goal.txt docs/dev/tmp/fast-track-<item>-files.txt" \
  --set-file TASK_ACCEPTANCE_CRITERIA=docs/dev/tmp/fast-track-<item>-constraints.txt \
  --set-file SAMPLE_TEST_FILE=<the card's sample_test> \
  --set-cmd PUBLIC_INTERFACES="cat $(printf '%q ' <each Files entry that exists today>)" \
  --set TEST_FRAMEWORK=<the card's framework> \
  --require-file <each Files entry that exists today>
```

```text
Agent tool:
  subagent_type: general-purpose
  model: <the card's model>
  prompt: Read <absolute path of docs/dev/tmp/fast-track-<item>-tests.txt> per § Dispatch prompts
```

### Controller row: tess

> Requires: `fast-track.record` (controller-required).

Before the dispatch the controller opens the row:

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/record_dispatch.py start --kind fast-track:tess --task <item> --prompt-file docs/dev/tmp/fast-track-<item>-tests.txt
```

## Ivan: the implementor

Ivan receives the failing tests, the card's `## Files` allowlist, the card's
constraints followed by the repo's `AGENTS.md` (its `CLAUDE.md` when it has no
`AGENTS.md`, `/dev/null` when it has neither), and nothing from the driver's
own reading of the fix.

```bash
<prompt renderer> ../../references/personas/ivan.md \
  --out docs/dev/tmp/fast-track-<item>-ivan.txt \
  --set-cmd FAILING_TESTS="cat $(printf '%q ' <the test files>)" \
  --set-cmd ARCHITECTURE_CONTEXT="cat docs/dev/tmp/fast-track-<item>-constraints.txt $(printf '%q ' <absolute path of the repo's AGENTS.md>)" \
  --set-file FILE_PATHS=docs/dev/tmp/fast-track-<item>-files.txt \
  --set RETRY_INSTRUCTION="" \
  --require-file <each Files entry that exists today> \
  --require-parent <each Files entry the card creates>
```

```text
Task tool:
  subagent_type: autopilot:ivan
  model: <the card's model>
  prompt: Read <absolute path of docs/dev/tmp/fast-track-<item>-ivan.txt> per § Dispatch prompts
```

A rework opens a second `fast-track:ivan` row for a fresh implementor, at most
once per item. Its render takes the same shape with
`--out docs/dev/tmp/fast-track-<item>-rework.txt` and
`--set-file FAILING_TESTS=docs/dev/tmp/fast-track-<item>-findings.txt`, the
confirmed findings standing in for the test files as the spec.

### Controller row: ivan

> Requires: `fast-track.record` (controller-required).

Before the dispatch the controller opens the row:

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/record_dispatch.py start --kind fast-track:ivan --task <item> --prompt-file docs/dev/tmp/fast-track-<item>-ivan.txt
```

## The roster: five lenses in one message

Three Task calls and two background Bash commands go out together, in one
message, so every lens reads the same change and the roster costs one turn.
The controller opens the five rows first, one Bash call each, then sends them.

The implementation-aware lanes (consensus, codex, gemini) share one render
shape, with `../../references/personas/alice.md`,
`../../references/personas/bob.md` and `../../references/personas/carl.md` as
the persona.

```bash
<prompt renderer> ../../references/personas/<persona>.md \
  --out docs/dev/tmp/fast-track-<item>-<lane>.txt \
  --set CONTEXT_FILE=<absolute path of the context file> \
  --set DIFF_FILE=<absolute path of the staged diff> \
  --set PACK_FILE="(no pack available this cycle)" \
  --set-file REVIEW_CHECKLIST=../review-work-completion/references/review-dimensions.md \
  --set-file RUBRIC=../review-work-completion/references/rubric.md \
  --set-file OUTPUT_FORMAT=docs/dev/tmp/fast-track-output-format.md
```

### Consensus: fanout, or alice

The consensus lens has two backends and one row. Open
`fast-track:fanout` when `~/.claude/workflows/review-fanout.workflow.js` sits
on disk.

```text
Workflow tool:
  name: review-fanout
  args: diff, diff_bytes, diff_path, rubric_text, prd_text, changed_files, head_sha, date, cycle, agent_name, personas
```

With that file absent, the `autopilot:alice` subagent carries the lens, under
`fast-track:alice`, and the report names the backend that ran.

```text
Task tool:
  subagent_type: autopilot:alice
  prompt: Read <absolute path of docs/dev/tmp/fast-track-<item>-consensus.txt> per § Dispatch prompts
```

#### Controller rows: consensus

> Requires: `fast-track.record` (controller-required).

The controller opens `fast-track:fanout` before the Workflow call, or
`fast-track:alice` before the Task call:

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/record_dispatch.py start --kind fast-track:fanout --task <item> --prompt-file docs/dev/tmp/fast-track-<item>-consensus.txt
```

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/record_dispatch.py start --kind fast-track:alice --task <item> --prompt-file docs/dev/tmp/fast-track-<item>-consensus.txt
```

### Blake: the blind lens

Blake receives the card and never the diff. He locates the code himself and
judges it against what the card asks for, so his render call names no diff at
all: `--set-file PRD=<absolute path of the staged card>`, `--set-file
RUBRIC=../review-blindly/references/rubric.md` and
the same `--set-file OUTPUT_FORMAT=`. An unfilled placeholder exits 1, so all
three go in.

```text
Task tool:
  subagent_type: autopilot:blake
  prompt: Read <absolute path of docs/dev/tmp/fast-track-<item>-blake.txt> per § Dispatch prompts
```

#### Controller row: blake

> Requires: `fast-track.record` (controller-required).

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/record_dispatch.py start --kind fast-track:blake --task <item> --prompt-file docs/dev/tmp/fast-track-<item>-blake.txt
```

### Eve: the doubt lens

`../../references/personas/eve.md` renders with `--set PACK_FINDINGS="(no pack available this
cycle)"`. Append six run inputs to the rendered file: the card, the diff range
`<base-sha>..HEAD`, the changed-file list, the findings precedent, the
mechanical test checks, and the `## Agent Output Format` block from
`../review-work-completion/references/output-formats.md`.
That sixth input buys the consolidator its input: each FIX item comes back as
an `[EVE] {emoji} {description} | File: {path}` line as well.

```text
Task tool:
  subagent_type: autopilot:eve
  prompt: Read <absolute path of docs/dev/tmp/fast-track-<item>-eve.txt> per § Dispatch prompts
```

#### Controller row: eve

> Requires: `fast-track.record` (controller-required).

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/record_dispatch.py start --kind fast-track:eve --task <item> --prompt-file docs/dev/tmp/fast-track-<item>-eve.txt
```

### Bob: codex

Bob's prompt is `../../references/personas/bob.md` plus Eve's doubt sections, composed the way
review-work-completion composes it. Render `../../references/personas/bob.md` with the shared
shape above, then, with the Write tool, append the `## Two lenses` and
`## Rubric verdicts` sections of `../../references/personas/eve.md` to
`docs/dev/tmp/fast-track-<item>-codex.txt` and replace `{PACK_FINDINGS}`
inside them with `(no pack available this cycle)`.

Bob runs as a direct background Bash command, never inside a subagent: a
subagent cannot hold a background job, and one that shells out to a CLI hangs
until the item stalls. Pass absolute paths.

Bob's file is the inlined shape of ../review-work-completion/references/retry-policy.md § Inlined prompt (Bob's first dispatch): its head block (the one that says INLINED BELOW as text), with (no pack available this cycle) as the context pack line, the repo root, and the card's gate commands with their results as the test-results lines; the context file verbatim; its mid block with the item's <base-sha>..HEAD range; the staged diff verbatim inside a diff fence; then the render above with that section's two persona edits. Write it over docs/dev/tmp/fast-track-<item>-codex.txt before the row opens; the row, the command and the output path do not change. Codex's own sandbox cannot start inside the operator's seatbelt, so a path he must cat is a lane lost on the first run and on the retry alike; the inlined file is what he reads.

```text
Bash tool:
  run_in_background: true
  command: ../use-codex/scripts/codex-run.sh -f <absolute path of fast-track-<item>-codex.txt> -o <absolute path of codex-output-<item>.txt>
```

Classify the codex result with `integrations.classify_runner_result`
(`../../scripts/integrations.py`). A codex review that
`integrations.classify_runner_result` marks `refusal_shape` goes to the one
retry with the inlined prompt file, never to a Claude substitute.
`SKILL.md` § Roster gives the call and the by-reading rule for a host without
Python.

A `route_unavailable` result (exit 3, exit 4, or an auth failure on a non-zero
exit) keeps the `general-purpose` substitute at the lens's assigned model and
spends no retry, because codex itself is unavailable. Hand it the same rendered
prompt and save its return as this lane's output.

#### Controller row: bob

> Requires: `fast-track.record` (controller-required).

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/record_dispatch.py start --kind fast-track:bob --task <item> --prompt-file docs/dev/tmp/fast-track-<item>-codex.txt
```

### Carl: gemini

Carl runs only when `gemini-run.sh` and its backend CLI (`copilot`, or native
`gemini`) resolved in the preconditions. Same shape as Bob: background Bash,
never inside a subagent, absolute paths.

```text
Bash tool:
  run_in_background: true
  command: gemini-run.sh -f <absolute path of fast-track-<item>-gemini.txt> -o <absolute path of gemini-output-<item>.txt>
```

Classify the gemini result with `integrations.classify_runner_result` the way
Bob's lane classifies the codex result. A `route_unavailable` result (exit 3,
exit 4, or an auth failure on a non-zero exit) keeps the `general-purpose`
substitute at the lens's assigned model and spends no retry, because gemini
itself is unavailable. Every other failure takes the one retry.

#### Controller row: carl

> Requires: `fast-track.record` (controller-required).

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/record_dispatch.py start --kind fast-track:carl --task <item> --prompt-file docs/dev/tmp/fast-track-<item>-gemini.txt
```

## Victor: adversarial verification

One dispatch per CRITICAL or HIGH row that earns verification.

```bash
<prompt renderer> ../../references/personas/victor.md \
  --out docs/dev/tmp/fast-track-<item>-verify-<n>.txt \
  --set-file FINDING_TITLE=docs/dev/tmp/fast-track-<item>-finding-<n>-title.txt \
  --set FINDING_SEVERITY=<CRITICAL or HIGH> \
  --set FINDING_FILE=<the path the finding names> \
  --set-file FINDING_EVIDENCE=docs/dev/tmp/fast-track-<item>-finding-<n>-evidence.txt \
  --set-file FINDING_PROOF=docs/dev/tmp/fast-track-<item>-finding-<n>-proof.txt
```

```text
Task tool:
  subagent_type: general-purpose
  model: sonnet
  prompt: Read <absolute path of docs/dev/tmp/fast-track-<item>-verify-<n>.txt> per § Dispatch prompts
```

`refuted: false` confirms the finding, and it costs a rework. Uncertainty
refutes: only a shown broken path confirms.

### Controller row: victor

> Requires: `fast-track.record` (controller-required).

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/record_dispatch.py start --kind fast-track:victor --task <item> --prompt-file docs/dev/tmp/fast-track-<item>-verify-<n>.txt
```

## Delta: the review after a rework

One dispatch, `autopilot:eve` over `<rework-base-sha>..HEAD`, and no other
lane. Her prompt is her persona render with the incremental-review line, the
confirmed findings, the range, its changed-file list and the card appended as
run inputs.

```bash
<prompt renderer> ../../references/personas/eve.md \
  --out docs/dev/tmp/fast-track-<item>-delta.txt \
  --set PACK_FINDINGS="(no pack available this cycle)"
```

```text
Task tool:
  subagent_type: autopilot:eve
  prompt: Read <absolute path of docs/dev/tmp/fast-track-<item>-delta.txt> per § Dispatch prompts
```

### Controller row: delta

> Requires: `fast-track.record` (controller-required).

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/record_dispatch.py start --kind fast-track:delta --task <item> --prompt-file docs/dev/tmp/fast-track-<item>-delta.txt
```

## Close every row

A local run opens no row, so it closes none; the controller's close step
follows.

Close each lane's row the moment that lane returns. Rows closed together at
the end all record the slowest lane's time (item 00243: the blind lens took
418 s and the doubt lens 164 s, and both rows read 969 s). If the
Workflow tool refuses the fanout call, close the `fast-track:fanout` row as
`error` right away and dispatch the `autopilot:alice` fallback, under its own
`fast-track:alice` row, in the very next message, without waiting for the
other lanes (item 00243 started its fallback 14 minutes late).

### Controller rows: close

> Requires: `fast-track.record` (controller-required).

Each dispatch closes the row it opened, with the id the `start` call printed.

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/record_dispatch.py end <id> --outcome ok
```

`--outcome` takes `ok`, `timeout`, `killed`, `error` or `lost`, and `--detail`
carries the reason: `--outcome error --detail "exit <n>"` for a CLI lane that
exited non-zero.

## The item row

A local run records no item row; the controller's row follows.

### Controller row: item

> Requires: `fast-track.record` (controller-required).

After the exit rule, one row closes the item itself.

```text
scripts/record_item.py --item <item> --card <path> --model <m> [--started <ts>] --outcome committed|branched|stopped --rework 0|1 --findings <json> --confirmed <n> [--cost <usd>]
```

The script sits at
`${CLAUDE_PLUGIN_ROOT}/skills/fast-track/scripts/record_item.py`. Pass `--cost`
when a measured USD figure exists; an absent `--cost` records unmeasured, which
is a different fact from free.

`--started` is optional. A value more than 24 hours before the row's own
`ts_end`, or in the future, is refused (exit 2, naming the offending value) -
a session's own clock is not trustworthy enough to take at face value. When
`--started` is omitted, the script reads `docs/dev/tmp/fast-track-started`
(one epoch line, under the project root the autopilot-dir walk-up finds) and
uses it as `ts_start`. No lane step writes that file today - it is optional
and, when present, operator-written; pass `--started <epoch seconds of the
first dispatch>` from the lane itself, as the command below does.

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/fast-track/scripts/record_item.py --item <item> --card <card.md> --model <model> --started <epoch seconds of the first dispatch> --outcome committed --rework 0 --findings <JSON array of the raised findings> --confirmed <n>
```

The row lands in `docs/dev/project-management/autopilot/loop-metrics.jsonl`
and its `ledger/` mirror. Then count what the item spent, out of the rows the
`start` calls appended:

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/fast-track/scripts/fast_track_plan.py count docs/dev/project-management/autopilot/dispatch-metrics.jsonl <item>
```

It prints one `fast-track:<kind> <n>` line per kind the item opened, sorted by
kind, and exits 2 on a row it cannot parse. Copy those lines into the report as
printed; they are the item's cost per lane.
