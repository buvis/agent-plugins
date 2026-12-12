# autopilot

**Current package: gated foundation, version 0.10.0.** No host execution, host support, certification, or publication is claimed. Every quoted block below is historical documentation from pinned source revision `7e17947b948375ac43c2ea6aacf4a2ec3a25d42a`; its commands and runtime claims are unavailable in this package. Do not execute those examples. Only the operations documented from Current local facade onward and the skill commands that the Skill command capabilities section marks `local` are current; that section also names the commands that need the AP controller or the OVCAQ runtime.

<!-- Historical source body begins. -->
> 
> 
> A PRD-driven build and review pipeline for Claude Code. Hand it a spec; it plans
> the tasks, implements them one at a time, and then refuses to call the work done
> until three independent review lenses agree.
> 
> The point is the review, not the build. Anything can write code that looks right.
> This pack is built around the assumption that the code is subtly wrong until a
> reviewer who cannot see your reasoning says otherwise.
> 
<!-- Historical source body ends. -->

## What's inside

The eleven skill documents and eighteen persona references preserve source contracts as gated documentation. The historical worker, reviewer, and nine hook roles below are not agent or hook registrations; their controllers, runners, and host integrations are unavailable.

<!-- Historical source body begins. -->
> 
> 
> Eleven skills:
> 
> | Skill | Does |
> |---|---|
> | `run-autopilot` | Drives the whole lifecycle: catchup, design, plan, work, review-rework loop |
> | `design-solution` | Turns a PRD into a reviewed design doc before planning |
> | `plan-tasks` | Breaks a PRD into sequenced, session-sized tasks |
> | `work` | Executes one task at a time, dispatching an implementor and committing after each |
> | `review-work-completion` | Consensus review of finished work against the PRD |
> | `review-blindly` | Spec-only lens: never sees the diff, finds the code itself |
> | `review-plan` | Critiques a plan before implementation |
> | `fast-track` | Runs one spec card through the full review roster, skipping the loop phases |
> | `use-codex`, `use-gemini`, `use-sonnet` | Non-interactive dispatch to external model CLIs |
> 
> Eighteen agents. One implementor (`ivan`), four worker tiers (`worker-haiku`,
> `worker-sonnet`, `worker-opus`, `worker-fable`) that run an assembled persona
> at a set model and effort, and thirteen reviewers across four lenses: consensus (`alice`, `bob`, `carl`), blind (`blake`), doubt (`eve`), and
> dimensions (`rita` requirements, `cora` correctness, `grace` quality, `toby`
> tests, `mallory` security, `trent` rubric, `victor` adversarial verification,
> `pat` per-task patches).
> 
> Nine hooks. Seven keep a loop session on its contract:
> `guard_phase_delegation.py` (no phase skill handed to a subagent),
> `guard_skill_after_leave.py` (no autopilot skill after a hand-off),
> `note_session_leave.py` (records which session wrote its `leave` row),
> `guard_stop_on_live_lanes.py` (no stop while a codex or gemini lane runs),
> `autopilot_context_cap_hook.py` (hands off before the context cap),
> `review_coverage_hook.py` (no exit with an incomplete review file) and
> `validate_state_json_hook.py` (catches an unparseable `state.json` write). The
> other two are below.
> 
> `enforce_prd_location.py` keeps working documents in their
> declared homes instead of scattered through the repo. It runs on `PreToolUse`
> for `Edit`, `Write`, `MultiEdit` and `Bash`: file mode blocks a PRD written
> outside a `docs/dev/project-management/prds/` lifecycle directory, and Bash mode blocks a command
> that references a repo-root `backlog/`, `wip/`, `hold/` or `done/`.
> `guard_push_on_critical.py` runs on `PreToolUse` for `Bash` and denies a
> `git push` into a repository with pending cap_critical custody (a capped-out
> batch left an unresolved CRITICAL on master); run `autopilot custody resolve`
> first.
> 
> **If you already run this hook from your own config, disable one of them** —
> otherwise both fire and you get the same block twice.
> 
<!-- Historical source body ends. -->

## Recursion guard

The historical recursion guards and host markers below are documentation, not available runners. Recording a failed or unavailable source reviewer preserves history; it does not satisfy REQUIRED review evidence. A complete permitted replacement is required, otherwise the review must refuse acceptance. Continuing other reviews never authorizes accepting an incomplete required roster.

<!-- Historical source body begins. -->
> 
> 
> Two reviewers dispatch out to external CLIs: `bob` through `codex-run.sh` and
> `carl` through `gemini-run.sh`. Since this pack is reachable from those same
> CLIs, a lane could spawn codex inside codex.
> 
> Both runners now refuse. They exit 3 when `AUTOPILOT_DISPATCH_DEPTH` is already
> set, and again when a host marker (`CODEX_SESSION_ID`, `COPILOT_CLI`) says the
> process is already inside a CLI agent. `review-work-completion` treats a non-zero
> runner exit as a failed reviewer and continues with the rest, so the refusal
> degrades instead of halting a cycle. Markers are documented in
> `skills/use-codex/references/host-markers.md`.
> 
> **Known ceiling:** the native Gemini CLI could not be probed (it refuses to
> authenticate with `IneligibleTierError` as of 2026-08-25), so no marker is known
> for it. `gemini-run.sh` defaults to the Copilot backend, which is covered. If you
> force `GEMINI_BACKEND=gemini`, recursion through that path is bounded only by the
> depth counter, which permits exactly one nested call before refusing.
> 
<!-- Historical source body ends. -->

## Paths

Current resources stay inside this package root: `skills/`, `references/` (including `references/personas/`), `contracts/`, and `scripts/autopilot.py`. The local facade resolves packaged resources from its own location, without source-checkout or author-home fallback. The legacy substitution and helper-script rules below describe the source host only; they do not activate runtime paths. The codex hook registration resolves `${AUTOPILOT_PLUGIN_ROOT}`, which the launching environment must set to this package root.

<!-- Historical source body begins. -->
> 
> 
> Skill bodies use `${CLAUDE_PLUGIN_ROOT}`, which Claude Code substitutes when the
> skill loads. Files under `references/` are read at runtime and are **not**
> substituted — the four skills that have such references carry a note saying so
> and naming the resolved root. Scripts locate their own siblings from `$0` or
> `__file__` and never read an install path.
> 
<!-- Historical source body ends. -->

## Install

Host installation and execution are gated and unavailable. The native marketplace commands below are preserved historical examples, not installation instructions for this package. A local package copy permits only the current facade operations.

<!-- Historical source body begins. -->
> 
> 
> ```
> /plugin marketplace add buvis/claude-plugins
> /plugin install autopilot@buvis-plugins
> ```
> 
<!-- Historical source body ends. -->

## Update

Host update and version-distribution commands remain gated. The source update example below is unavailable here; replacing a local package copy does not certify a host or enable its historical controller.

<!-- Historical source body begins. -->
> 
> 
> ```
> /plugin update autopilot@buvis-plugins
> ```
> 
<!-- Historical source body ends. -->

## Alternative: install directly from this repo

Direct native installation is unavailable and gated. The source marketplace example below is historical; a local clone is not host certification or publication.

<!-- Historical source body begins. -->
> 
> 
> ```
> /plugin marketplace add buvis/claude-autopilot
> ```
> 
<!-- Historical source body ends. -->

## What intentionally stays out

All source exclusions below remain documented as historical boundaries. External controllers, wrappers, notification glue, storage workflows, Qwen routing, fan-out engines, and personal rules are unavailable. Historical fallback statements are not current execution promises or permission to load omitted files from source or home.

<!-- Historical source body begins. -->
> 
> 
> - **The `autoclaude` wrapper.** The shell front-end that relaunches headless
>   sessions across a batch lives in the author's dotfiles. A plugin cannot install
>   shell functions. Drive `/autopilot:run-autopilot` from your own automation instead.
> - **Run state.** Everything under `docs/dev/project-management/**` — `state.json`, reports,
>   transcripts — belongs to the repo being worked on, not to this pack.
> - **`notify.py`.** Desktop notification glue, host-specific, stays personal.
> - **`save-session` / `resume-session` / `restore-tasks`.** Codex storage
>   workflows with no meaningful Claude projection.
> - **The qwen lane.** `work` can route a task to a local Qwen model through
>   `use-qwen`, which is not part of this pack. Without it that route is simply
>   unavailable; nothing else changes.
> - **`review-fanout.workflow.js`.** The fan-out consensus engine is a host-local
>   workflow file, conventionally `~/.claude/workflows/review-fanout.workflow.js`.
>   It is needed only by the opt-in `workflow` and `shadow` values of a PRD's
>   `consensus_engine`. Absent, both fall back to `legacy`, which is the default
>   and needs no such file.
> - **`rules-library/rationalizations.md`.** `design-solution` reads it for the
>   synonym sets that drive its reuse sweep. Absent, the sweep runs on the model's
>   own synonyms and says so in its summary line.
> 
<!-- Historical source body ends. -->

## Development

Current repository integration validates the package and runs the maintained tests. The source release-check and publishing commands below are historical and unavailable here; they are not this package's development or release procedure.

<!-- Historical source body begins. -->
> 
> 
> ```
> bash dev/bin/release-checks     # the gate: registry + runner guards
> dev/bin/release minor           # bump, tag, stamp the central marketplace
> ```
> 
<!-- Historical source body ends. -->

## License

The package retains the MIT license. The source license statement below is preserved.

<!-- Historical source body begins. -->
> 
> 
> MIT. See [LICENSE](LICENSE).
> 
<!-- Historical source body ends. -->

### Autoclaude role effort

The source role and effort settings below are historical documentation only. They do not launch workers, select models, or authorize Fable in this gated package. Packaged policy provider profiles remain source-bound and are not rewritten to match a development host.

<!-- Historical source body begins. -->
> 
> 
> Coordinator effort defaults to `low` for build, review, and finalization.
> `_AUTOPILOT_COORDINATOR_EFFORT` overrides that default; existing phase effort
> settings override it for their phase. Invalid nonempty effort values fail before
> launch; empty values use the default. Model promotions and Fable authorization
> are unchanged. Unknown recovery phases retain Opus/xhigh.
> 
> Native worker agent definitions explicitly set Haiku/low, Sonnet/medium,
> Opus/high, and authorized Fable/xhigh. Alice and Blake use high effort. Worker
> and reviewer settings do not inherit coordinator effort. External Claude reviews
> pass `--effort high` to `sonnet-run.sh`; implementations use their tier default.
> These defaults require the updated plugin, not merely a lower launcher setting.
<!-- Historical source body ends. -->

## Current local facade

These are the original public operations; the local helper operations follow in the next section. Run them from this repository root,
or replace `plugins/autopilot` with the absolute path of your local package copy:

```sh
python3 plugins/autopilot/scripts/autopilot.py --list-capabilities
python3 plugins/autopilot/scripts/autopilot.py --export-policy
python3 plugins/autopilot/scripts/autopilot.py --export-policy --out /tmp/autopilot-policy.json
```

`--list-capabilities` lists the contract format IDs `review-policy-v1`,
`review-evidence-v1`, and `review-fixtures-v1`. These identify packaged contract
formats, not host capabilities or certification. `--export-policy` writes the
canonical packaged policy to standard output; `--out PATH` writes it to a file.
Relative output paths resolve against the caller's working directory.

The package includes the policy, evidence schema, expected-context definition,
and golden fixtures under `contracts/`. The facade reads its own packaged policy
without network access, a source checkout, author-home files, or a controller.
Skill execution remains gated: preserved source instructions and references
cannot establish runtime availability. Failed or unavailable required review
slots must receive a complete permitted replacement or cause refusal.

## Local helper operations

The facade also runs local helper operations. Pass one of the options below to
the packaged facade script, run the same way as the original operations above.
Each request file is a JSON object with `"schema_version": 1`, and each
operation prints one JSON report with `"schema_version": 1`:

```text
--stage-review REQUEST.json
--group-findings REQUEST.json
--check-evidence REQUEST.json --expected-context CONTEXT.json [--policy POLICY.json]
--prepare-close REQUEST.json
--catchup-probe --project-root PATH
--verify --project-root PATH --head-sha SHA --artifact PATH --log PATH [--timeout SECONDS] [--git-dir PATH --work-tree PATH] -- ARGV...
--controller-action NAME
```

`--verify` takes `--git-dir` and `--work-tree` as a pair. Pass them when the
project root is tracked by a bare repository with a separate work tree
(`~/.claude` under `~/.buvis` with work tree `$HOME`), the same pair
`state.git_dir` and `state.repo_root` record. The verifier's own git reads use
them; the verified command's environment is unchanged. In that mode untracked
files are not dirt, because such a repository tracks a few chosen files of a
shared tree. Edits to tracked files still refuse the record.

`--list-capabilities` prints the three legacy IDs `review-policy-v1`,
`review-evidence-v1` and `review-fixtures-v1` first. The helper operation IDs
follow: `stage-review-v1`, `group-findings-v1`, `check-evidence-v1`,
`prepare-close-v1`, `catchup-probe-v1`, `verification-artifact-v1` and
`controller-required-v1`. A missing, unknown or higher request `schema_version`
is a usage error that exits with `2` before any effect.

`--controller-action NAME` never runs a workflow action. It prints
`{"schema_version": 1, "ok": false, "error": "controller-required", "operation": NAME}`
and exits with `3` before it reads or writes a request file. A helper step that
needs the controller returns the same `controller-required` report and exit code 3.

The helpers never run the cap or custody workflow; cap ranges, custody markers,
journals and locks stay with the controller. They do not find the project root on
their own, read or write `docs/dev/project-management/autopilot/`, move PRDs,
dispatch reviewers or start supervisors. Every artifact path is explicit, and
relative paths resolve against the explicit project root.

Review staging applies each reviewer's input manifest to the prompt and every
context file it references. `implementation-audit` grants broad context, `plan`
grants the tasks, `prd` grants the raw PRD, and `test-results` grants the test
gate. Design text reaches a reviewer's context only when `plan` and `prd` are
both granted, because the merged PRD file is the one that carries the design
text; `prd` on its own points at the raw PRD. Pack and history inputs require
their own grants. A tail sweep may select a subset of validated findings without
closing reviewer results. Verification spawn failures return `ok: false` and
`error: spawn-failed` while preserving existing outputs. Output guards compare
filesystem identity so case aliases and hard links cannot overwrite command
inputs or live state.

Two helpers refuse more up front. `--verify` proves both its log sink and its
result-artifact sink openable before it spawns the child, and reports a sink
open, write or close failure as its own controlled error with the child killed.
It judges an output path by its components after the leading spelling of the
project root: any symlink there, including one that leaves and returns or one to
the root itself, or a `..` component below the root is refused with
`unsafe-artifact-path`, whichever way the root is spelled. A symlinked ancestor
of the root stays allowed. After a failed run it removes only the result
artifact that run created. A file
that took the artifact's name during the run, a leaf that became a directory,
or a parent that became a symlink is left untouched and never replaces the
run's own reported failure. After a failed result-artifact write or close it
empties (or makes unparseable) the written file through its descriptor, wherever
the file was moved, and reports in its reason when even that fails. When the
child cannot be spawned, a run log that did not exist before stays absent, and a
run log that did exist keeps its bytes. Review staging refuses a
destination whose Git check cannot answer, and refuses a reviewer whose grant
omits the PRD instead of inlining an empty one.

`tools/autopilot/source-map.json` records each helper function and regression in
`helper_dispositions`. Controller-owned functions stay controller-only, and no
existing regression owner is reassigned.

This package is not published to any marketplace. No installation is supported
yet; the historical Install and Update sections describe the source plugin.
Real-host evidence is unavailable: the helpers are tested in a sandbox only, and
no host profile is certified.

## Host adapters and guards

The facade also carries host adapter, guard and job operations. Run them the
same way as the helper operations above:

```text
--hook HOST --event EVENT
--probe-host HOST --project-root PATH
--run-guard DUTY --context CONTEXT.json
--diagnose --project-root PATH
--request-job REQUEST.json --project-root PATH --out PATH
--bind-job REQUEST.json --project-root PATH
--close-child REQUEST.json --project-root PATH
--resolve-roles --profile ID --lane LANE [--facts FACTS.json]
--record-session HOST --project-root PATH
```

`--list-capabilities` prints their IDs after the helper operation IDs:
`hosts-v1`, `guards-v1`, `diagnose-v1`, `request-job-v1`, `bind-job-v1`,
`close-child-v1`, `resolve-roles-v1` and `record-session-v1`.

`--hook` reads a host hook payload from standard input, prints the adapter's
reply as-is instead of a JSON report, and exits with the adapter's code. The
generated Claude and Codex hook assets call it; they are not activated. Each
asset's `hosts.json` `registration.activation` names the mechanism a future
publication/install PRD will wire it through (for Claude,
`client-manifest-hooks-field` is `plugin.json`'s `hooks` field); this package
ships no `.claude-plugin` manifest and no `hooks` field, so today the name
documents a planned wiring path, not a shipped one. Each registration carries
`activated: false` until a later publication PRD wires it.
`--probe-host` reports a static observation of one host, never a live
invocation. `--diagnose` reports read-only doctor findings for the project
root. `--run-guard` runs one guard duty against a context file.

`--request-job` reads the current host session from that host's native session
variable and refuses with `missing_native_session` when none is set. `--out`
names the job request file and must not exist yet. `--bind-job` binds the
current session of the request's host to a job request as its child.
`--close-child` closes an in-session child under a Claude parent session,
reads the child's raw output from standard input, and resolves its
`artifact_path` against the project root. `--resolve-roles` resolves a review
profile for one lane against each adapter's implemented capabilities and
optional profile facts; it exits with `0` when the profile is resolvable and
`1` otherwise. `--record-session` reports the host's current session and the
plugin root, always exits with `0`, and writes a trace only under
`AUTOPILOT_HOOK_TRACE`. A job refusal prints
`{"schema_version": 1, "ok": false, "error": CODE}` and exits with `1`; a usage
error exits with `2`.

`--run-guard` always passes `seam=None`, so every stateful guard duty refuses
there: the stateful duties need the controller's state, and the CLI has no
controller to reach it through.

The Gemini host runs through `copilot --model gemini-4-neon`. Its contract
declares identity and isolation. Live probes check whether the host supplies
a native session ID on each launch.

Some duties are unavailable on each client. Codex's `delegation` and
`post_handoff` are not applicable. Gemini has every duty blocked
(`no_package_local_registration_surface`). Every stateful duty refuses in a
bound session until the controller seam lands (AP 00016). No host is
certified, and no host execution is claimed.

## Controller contract bundle

`contracts/controller-v1.json` pins the controller protocol, package version,
schema and fixture digests, operations and capabilities. Maintainers regenerate
it in a repository checkout with the unshipped exporter
`tools/autopilot/export-controller-contract.py`, whose check mode verifies it.
Its `sha256sum` from the repository root is:

```text
454111e7e32dfa959111b47cf1652f8593a78ecfa0be93487ea87e6c969b213a  plugins/autopilot/contracts/controller-v1.json
```

The installed controller argv is:

```json
["python3", "<installed-plugin-root>/controller/main.py"]
```

### Runtime and commands

The controller needs Python 3.12 or newer. It uses the standard library only.
Run it with the installed argv and one of these commands:

```text
--json contract
--json snapshot --project-root PATH
--json apply --project-root PATH --request FILE [--actor-file PATH]
```

Exit code 0 means success. Exit code 1 means a structured rejection. Exit code
2 means argument misuse. Callers must bound execution time.

### Worktree scope (format v1)

Each checkout can restrict PRD selection with the file returned by
`git rev-parse --git-path autopilot-scope`, run in the project root. Relative
paths resolve against that root. The file is `.git/autopilot-scope` in the
main checkout and `<common-dir>/worktrees/<name>/autopilot-scope` in a linked
worktree. It stays outside git history and is separate for each worktree.

The stable v1 format is UTF-8 text with one PRD basename per line, such as
`00005-runway-lanes-housekeeping-v1.md`. Strip surrounding whitespace and
ignore empty lines and lines starting with `#`. Every other line must match
`^[0-9]{5}-[A-Za-z0-9._-]+\.md$`. An invalid line rejects the whole file with
`ScopeError`: `autopilot scope file <path> line <n> is not a PRD file name: <line>`.
Line numbers start at 1. Git inspection, decoding and file errors also raise
`ScopeError`; failed git inspection never permits unscoped selection.

Other tools, including herdr-app Runway, may write this public format directly.
V1 has no version marker. An incompatible successor must use a different
git-path filename and an explicit migration that retains v1 readers.

When the file exists, selection filters selectable `wip/` and `backlog/`
names to its entries before the usual wip-first, lowest-number rule and any
backlog eligibility command. Unmatched entries are ignored. No matching
candidate, including an existing empty scope file, reports `drained`.
Out-of-scope PRDs run no eligibility command and do not appear in `skipped`.

Without a scope file, the main checkout keeps its usual selection behavior.
A linked worktree selects its sole selectable WIP PRD, reports `drained` if
WIP is empty, and never pulls backlog work. Two or more selectable WIP PRDs
raise `ScopeRefusal` before eligibility checks, file moves or state writes:
`worktree <root> has <n> PRDs in wip/ and no autopilot scope; run: autopilot scope add <basename>`.
Selection results include `scope`, a sorted list of entries or `null` when
the file is absent. An empty list means deliberate empty scope.

Replace `<installed-plugin-root>` with the installed package path in these
complete commands. `--project-root` defaults
to the current directory; `--json` is required:

```sh
python3 "<installed-plugin-root>/controller/main.py" --json scope show --project-root PATH
python3 "<installed-plugin-root>/controller/main.py" --json scope add --project-root PATH 00005-runway-lanes-housekeeping-v1.md
python3 "<installed-plugin-root>/controller/main.py" --json scope remove --project-root PATH 00005-runway-lanes-housekeeping-v1.md
```

`add` and `remove` accept one or more basenames and validate them all before
writing. `add` creates a missing file, deduplicates entries and does not require
the PRD to exist. `remove` keeps an empty file, creating one if absent. `show`
never creates the file. Writes sort entries and atomically replace the file
using a sibling temporary and `os.replace`.

Each command prints one JSON line, `{"path": "<scope file path>", "scope": []}`,
with sorted names in `scope`, or `null` for an absent file, and exits 0.
Invalid input prints the error on stderr and exits 2. Scope commands do not
load workflow state or initialize its private store.

### Implemented operations

The controller implements 23 operations: `workflow.open`, `owner.acquire`,
`owner.release`, `owner.recover`, `prd.enter`, `phase.handoff`, `prd.stall`,
`prd.park`, `prd.defer`, `prd.complete`, `task.replace`, `task.start`,
`task.finish`, `task.attempt`, `lane.route`, `policy.bind`, `job.plan`,
`job.claim`, `job.record_exit`, `job.next`, `review.record_stage`,
`review.close` and `verification.record`. It advertises seven capabilities:
`workflow.core.v1`, `workflow.lifecycle.v1`, `workflow.tasks.v1`,
`workflow.policy.v1`, `workflow.jobs.v1`, `workflow.reviews.v1` and
`workflow.verification.v1`. Later operation families are unavailable until
implemented: custody and records. A request for one of them returns
`missing_capability` and writes nothing.

### Private store

The controller keeps its state in `<project-root>/.autopilot/controller/`, a
private directory with mode 0700. It holds `state.json`, `state.json.bak`,
`state.json.lock` and `actors/`. Credentials are files with mode 0600. Their
contents never appear in responses or logs.

### Receipt capacity

Normal receipt admission stops at 4094 entries. Two more slots are reserved
for `owner.release` and `owner.recover`. These may clear an active owner at
saturation, but they never acquire a new one. At 4096 entries the workflow is
sealed against all new mutations. Exact receipt retrieval and `snapshot` stay
available.

### Leave a sealed workflow

No archival or state removal runs automatically. Follow these steps by hand,
in order:

1. Finish or reconcile jobs with `job.plan`, `job.claim`, `job.record_exit`
   and `job.next`.
2. Release or recover ownership with `owner.release` or `owner.recover`. These
   use the reserve capacity.
3. Run `snapshot` and verify that the owner is null.
4. Copy the entire private controller directory to a private offline archive.
   Verify every file hash.
5. Rename the original private directory into a sibling private archive named
   by the workflow ID.
6. Open a new workflow with `workflow.open` at the fixed empty controller path.

Never delete the archive. Archived state, credentials, receipts and schema stay
replayable. To replay them, take the new workflow offline and place the
original directory back at its original project binding. Never merge
identities.

### Bounded orphans

A crash can leave controller-owned staging, rollback and temporary files. These
are credential `.stage` and `.rollback` files under `actors/`, plus
`.intent-*.tmp` files and state publication `.state.json.autopilot-*.tmp` files
in the private directory. The controller limits them to 64 files and 16777216
bytes in total. It refuses the request with `recovery_required`, and changes
nothing, when the limit would be exceeded. It does the same when it finds an
unsafe or unreadable owned artifact. The controller never deletes an orphan.

Every publishing path applies the limit, with two accounting shapes. A
bootstrap or owner mutation that stages new credential bytes counts those bytes
together with the retained files. A path that stages nothing counts the
retained files alone. There are three such paths: a `workflow.open` against
existing state, a bootstrap reconciliation of a pending credential intent, and
a reconciliation of a pending owner intent. A pending intent together with
over-budget orphans therefore refuses every request, the reconciliation
included. Only the manual procedure below clears that state.

The admitted proposal leaves out the transient state publication temporaries.
A crash at a publication boundary can therefore keep up to two more
temporaries, each up to the size of the state. The next mutation then refuses.

### Recover from orphans

Archive-based recovery requires the operator to take the workflow offline,
retain all bytes, and restore the verified consistent state and credentials
before retry. Follow these steps in order:

1. Stop all callers.
2. Copy the private directory to a private offline archive. Verify every file
   hash.
3. Move only the identified orphan files into that archive. Never delete them.
4. Keep `state.json`, `state.json.bak`, the credentials and
   `credential-intent.json` in place. Keep every `stage`, `rollback` and
   `final` file that `credential-intent.json` names. These files count against
   the limit, but the reconciliation still needs them, so they are not
   orphans.
5. Run `snapshot` and verify that the state is unchanged.
6. Resume the callers.

A pending `credential-intent.json` makes `snapshot` report
`recovery_required`. Only the identical original request, with its original
credential, finishes it.

### Host support

This section covers the local controller only. It claims no real host support
and no host certification. Host execution needs separate probe evidence.

## Skill command capabilities

Each skill command, its availability in this package, and what a plain host
does with it. The source of truth is `contracts/capabilities.json`. A `local`
command runs in a plain host. A `controller-required` command refuses and needs
the AP controller to read or change autopilot state. An `ovcaq-required` command
refuses and needs the OVCAQ runtime. An `unavailable` command has no shipped
runner; its fallback is a native agent at the same model.

| Command | Availability | In a plain host |
|---|---|---|
| `design-solution.design` | local | runs; writes the design file |
| `design-solution.design-rework` | local | runs; rewrites the design file from a review |
| `plan-tasks.plan` | local | runs; writes the task plan file |
| `plan-tasks.persist-tasks` | controller-required | refuses; needs the AP controller to change autopilot state |
| `plan-tasks.replan` | controller-required | refuses; needs the AP controller to change autopilot state |
| `review-plan.review` | local | runs; writes no file |
| `work.task` | local | runs one given task |
| `work.queue` | controller-required | refuses; needs the AP controller to change autopilot state |
| `work.handoff` | controller-required | refuses; needs the AP controller to change autopilot state |
| `review-work-completion.review` | local | runs; writes the review file |
| `review-work-completion.certify` | controller-required | refuses; needs the AP controller to change autopilot state |
| `review-blindly.review` | local | runs; writes the blind review file |
| `fast-track.card` | local | runs one card |
| `fast-track.record` | controller-required | refuses; needs the AP controller to change autopilot state |
| `run-autopilot.run` | controller-required | refuses; needs the AP controller to change autopilot state |
| `run-autopilot.status` | controller-required | refuses; needs the AP controller to read autopilot state |
| `run-autopilot.review-batch` | controller-required | refuses; needs the AP controller to change autopilot state |
| `run-autopilot.loop` | ovcaq-required | refuses; scheduling across sessions or PRDs needs the OVCAQ runtime |
| `run-autopilot.wave` | ovcaq-required | refuses; scheduling across sessions or PRDs needs the OVCAQ runtime |
| `use-codex.run` | local | runs through the shipped codex runner |
| `use-codex.hook-doctor` | local | runs the read-only hook doctor |
| `use-sonnet.run` | unavailable | the external runner is not shipped; run a native agent with the same model |
| `use-gemini.run` | unavailable | the external runner is not shipped; run a native agent with the same model |
