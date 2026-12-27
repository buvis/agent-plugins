---
name: review-work-completion
description: Use after all tasks are completed to validate implementation against PRD requirements via multi-agent consensus review; for a spec-only blind lens use review-blindly. Triggers on "review work", "check completed work", "are we done".
compatibility: "Runs one review in a host that can dispatch sub-agents and run git and python3; certification is a controller-required command."
---
## Portable entry point

Paths have three bases. Packaged files (helpers, contracts, references)
are relative to this skill's folder; resolve them to absolute paths before
you run them. Project artifacts this skill writes are relative to the
project root (`git rev-parse --show-toplevel`). Paths the caller gives you
(PRD, task file, card, review file) are used as given, relative to the
current directory. Command availability is declared in
`../../contracts/capabilities.json` (skill `review-work-completion`).

- `local`: run the command as written.
- `controller-required`: run
  `python3 <absolute path of ../../scripts/autopilot.py> --controller-action <command id>`,
  print its JSON line, and stop before you read or write any workflow state.
- `ovcaq-required`: print the command's `refusal` string and stop.
- `unavailable`: run the command's `fallback` instead and record the route.

> **Paths in this pack.** Packaged paths here and in `references/` are relative
> to this skill's folder. Resolve each one to an absolute path before you run
> anything or hand it to a subagent or CLI with another working directory.

> Claude reviewer effort: Alice and Blake use their named agent definitions
> with `effort: high`. If rendering their persona into a generic prompt, dispatch
> it through `autopilot:worker-opus` (high effort), passing the source-selected
> reviewer model explicitly. External Claude reviewers pass `--effort high`.
> Preserve all lenses, isolation, rubrics, and the independent provider voice.

# Review Work Completion

## What This Does

Validates completed implementation work against PRD requirements using independent AI reviewers (tools may change in the future). Each reviewer analyzes the code changes and PRD criteria separately, then findings are consolidated by consensus - issues flagged by multiple reviewers get higher priority. Under autopilot, the decision gate in `run-autopilot/references/phase-review.md` turns the findings into follow-up tasks.

**Why multiple reviewers:** Different models catch different issues. Consensus scoring surfaces real problems while filtering noise from single-model false positives.

> **Note for anyone reviewing/auditing this skill:** See `references/design-rationale.md` for settled design decisions
> before suggesting changes. This doesn't apply to skill users, as it doesn't add any useful information
> to perform the skill.

## Dependencies

Step 1 (Validate prerequisites) owns the reviewer-CLI checks and their
degradation rules - see it, this list does not repeat them. What step 1 does
not name:

- Personal skills: `use-codex` (hard - `scripts/codex-run.sh`, STOP if missing)
- The agent registry `../../references/personas/` (hard - every reviewer prompt is
  assembled from it; conventions and the roster in
  `references/agent-registry.md`). A missing or unparseable roster file is a
  failed reviewer, never a fallback prompt.
- Files read from other skill dirs:
  - `../review-blindly/references/rubric.md` - inlined into
    Blake's blind prompt at its `{RUBRIC}` placeholder
- CLIs: `python3`, `git`
- Optional (graceful degradation, detailed in step 1): `use-gemini`

## Reviewers

Every review cycle runs all lenses (PRD 00015) — consensus, blind, and doubt
are prompt disciplines carried by the roster, not separate phases:

- **Alice** → Claude subagent (direct, not nested CLI); implementation-aware consensus lens. Her leg runs on the engine the PRD's `consensus_engine` flag selects (step 1): the legacy single subagent by default, or the `review-fanout` workflow — dimension fan-out, dedup, adversarial verification — when the flag opts in
- **Blake** → Claude subagent, **blind lens**: PRD-only prompt — no diff, no file list, no review history, no design doc (persona: `agents/blake.md`)
- **Bob** → Codex, **doubt lens**: carries the doubt rubric (D1-D5) and the de-slop lens every cycle; when codex is unavailable, a Claude subagent runs the same prompt so the lens never silently drops
- **Carl** → Gemini (frontend & design specialist; skipped when the Gemini CLI is unavailable)
- **Eve** → Claude Fable 5 Task subagent, opt-in fifth lens: joins the batch when the resolved doubt reviewer says so (step 1), running the same doubt prompt as Bob (see `references/agent-invocation.md` "Eve (Fable 5)"); absent otherwise

## Workflow

### 1. Validate prerequisites

Start only as the first skill of a new session. If this session already ran `work.task`,
`fast-track.card` or `design-solution` for this PRD, stop and print
`review-work-completion: start a fresh session for this review`.

**Resolve the inputs.** The handoff is files only: the review-target PRD path, the diff range
`<base>..HEAD` (the caller passes `--base <sha>`), and the task files or local plan; nothing from the
work session's conversation is passed. The lane is the explicit `--lane full|fast-track|solo` argument;
when absent, the PRD frontmatter `lane:` value; when absent, `full`. Hold it as `LANE` for step 3.

Check these exist:

1. `../use-codex/scripts/codex-run.sh` - executable
2. `docs/dev/project-management/prds/wip/` contains at least one `.txt` or `.md` file

(Alice is a native Claude subagent - no CLI prerequisite.)

**Ambiguous-target guard (standalone runs).** This skill reviews **one** PRD's work per run. When the caller names no PRD path (a manual/standalone `/autopilot:review-work-completion`) AND `docs/dev/project-management/prds/wip/` holds **2+** PRDs, the target is ambiguous. Do NOT merge them into one review:

- **Interactive:** name every wip PRD and ask which to review via `AskUserQuestion`; scope the run to the chosen one (its path is the "review-target PRD" step 3 reads).
- **Unattended (`CLAUDE_UNATTENDED` set, or otherwise no human to ask):** STOP and report the ambiguity, naming all wip PRDs — never guess which one (`rules/communication.md` unattended rule).

Under autopilot, `state.prd` names the PRD, so this guard does not apply — review that PRD's work. A single wip PRD is unambiguous and passes straight through.

**Carl binary check (only when not batch-skipped):** check the `use-gemini` skill's `gemini-run.sh` runner is executable AND a backend CLI resolves - `copilot` (preferred; pin owned by the helper) OR native `gemini` (`mise which`/`command -v` succeeds for either). If both pass, Carl is active; binary presence alone does not establish model availability. If neither CLI resolves, skip Carl and record `Carl: unavailable (no backend CLI)` in the final review file. Do not run a live probe here; the opt-in operator probe lives in `use-gemini/SKILL.md`. Step 5 classifies dispatch results: exit 4 records `Carl: permanently unavailable` with the stderr reason; a quota or other runtime failure records a one-off failure. Carl on copilot spends Copilot AI credits.

Create if missing: `docs/dev/tmp/`, `docs/dev/project-management/reviews/`

**Path convention:** All `docs/dev/project-management/` paths in this skill are relative to the project root. When passing file paths to subagents or external scripts, always use absolute paths (e.g. `$PWD/docs/dev/tmp/...`) so they resolve correctly regardless of the subagent's working directory.

**Resolve the consensus engine.** Alice's leg runs on one of three engines. Read `consensus_engine` straight from the wip PRD's frontmatter.

| value | Alice's leg |
|-------|-------------|
| `legacy` (default — also every absent or invalid value) | Today's single Task subagent. No Workflow call, nothing else changes. |
| `workflow` | The `review-fanout` workflow **is** Alice's leg (step 5). |
| `shadow` | Both. Legacy Alice gates the cycle; the workflow runs beside her, non-gating, and its result is recorded as an observation (step 8). |

An invalid value falls back to `legacy` with one logged warning line (same rule as `rework_cap` / `doubt_reviewer`). Hold the resolved value as `CONSENSUS_ENGINE` for steps 5 and 8.

**Resolve the doubt reviewer.** Read `doubt_reviewer` straight from the wip PRD's frontmatter. An invalid value falls back to `codex` with one logged warning line. Hold the resolved value for the later roster and consolidation steps. Eve joins the batch when the resolved value is `fable`.

**If CLI/script check fails, STOP and report:**

```text
Cannot proceed: {missing prerequisite}
```

The local run reads no batch record and no task attempts: it goes straight to the Carl binary check,
and the codex doubt-roster guard below runs only under the controller.

#### Controller batch state

> Requires: `review-work-completion.certify` (controller-required).

**Optional - Carl (Gemini), batch check first:** read
`state.batch.unavailable_reviewers` before probing any binary. Missing field
means `[]`. When it contains `carl`, Carl is inactive for this cycle: no dispatch,
no retry, and no `ui` key in `state.review_lenses` when step 3 replaces the lens
roster. Retain `state.batch.unavailable_reviewer_details.carl` as the skip origin
for step 6 and omit Carl from `reviewers:`. This applies to every later cycle
and PRD in the same batch. On a standalone run with no `state.json`, do not
create state; fall through to the binary check below.

**Codex doubt-roster guard.** After resolving `doubt_reviewer`, when `docs/dev/project-management/autopilot/state.json` exists and `any(state.tasks[]?.attempts[]?.implementor == "codex")` is true, force the resolved value to `fable` — the doubt leg must not be codex alone. This adds **Eve** as the fifth lens alongside Bob; Bob/codex still runs, so the guard adds a voice rather than removing one. This override is in-memory only: do NOT write `state.doubt_reviewer` or invoke `statectl` for it. The stored field keeps whatever Phase 0 parsed, and Phase 0 remains its single writer. Count the codex-implemented tasks for step 6's review-file record.

`/autopilot:work` writes `attempts[].implementor` into the same `state.json` via `statectl`, whether invoked directly or under autopilot, so the guard fires on this path too whenever the file exists. The real gap: `state.json` exists only from `/autopilot:run-autopilot`'s Phase 0 (which creates it) until batch end (which deletes or archives it), so a PRD that never ran under autopilot, or whose batch has already closed, leaves the guard with no attempts record to consult.

### 2. Check task status

Read the task files or local plan from the handoff (step 1) — they are the complete task list for this PRD, so nothing needs hydrating first. The gates below read each entry's `status`; an empty list, or no task files at all (a standalone run may have none), is "no tasks exist".

**If no tasks exist:** proceed without task context, noting the absence in the review file.

**If ANY task is `in_progress`:** STOP and report:

```text
Cannot review: {N} task(s) still in progress
- Task {id}: {subject}
```

**If ALL tasks are `pending`:** STOP and report:

```text
Cannot review: no completed tasks found. Complete tasks first.
```

### 3. Gather context

Read the **review-target PRD** from `docs/dev/project-management/prds/wip/` — `state.prd`'s PRD under autopilot, the PRD step 1's ambiguous-target guard resolved on a standalone multi-PRD run, else the single wip PRD. Extract success criteria, acceptance criteria, required features. (Only when the target is genuinely one PRD and wip legitimately holds several — an autopilot batch mid-flight — read the others for cross-PRD context, but scope the review to the target.)

**Determine review scope (full vs incremental).** List existing review files for this PRD with Bash `ls` (the native `Glob` tool is absent in this build): `docs/dev/project-management/reviews/<prd-name>-review-*.md` (PRD filename without the `.md` extension).

- **No prior review file** → cycle 1, a **full review**. When the caller passed `--base <sha>` (step 1), pass `--since <sha>` to `review-stage` — the PRD's whole work range, the same value `COVERAGE_DIFF_RANGE` uses below. The packaged `review-stage` call has no `gather-context.sh` step and detects no base branch: the range you give is the only source of the diff. Without `--base` (an interactive run with no handoff), omit `--since`.
- **A prior review file exists** → this is a rework cycle, an **incremental review**. Read the highest-numbered prior file's `head_sha` frontmatter field.
  - `head_sha` present → pass `--since <head_sha>` to `review-stage`. The diff then covers only the rework commits since that cycle, not the whole PRD branch — the prior cycle already reviewed the full diff. Also read that file's consolidated findings; step 4 hands them to the reviewers to verify.
  - `head_sha` absent (file predates this field) → fall back to a full review (omit `--since`).
  - Also read that same prior file's `codex_thread_id` frontmatter field (stamped in step 8 of the prior cycle). Present → step 5 adds `--resume-thread <codex_thread_id>` to Bob's launch so codex resumes his prior session instead of re-reviewing from zero. Absent (pre-change file, or Bob was skipped / thread-id capture failed last cycle) → Bob runs a fresh review, no resume flag.

Capture the current HEAD now — `git rev-parse HEAD` — and hold it; step 8 stamps it into this cycle's review file as `head_sha`.

Also capture the diff range for the review scope (recorded in the review file; the doubt lens reviews this range). For an **incremental review** the diff range is `<prior-cycle-head-sha>` (the same SHA passed to `review-stage --since`). For a **full review**: when the caller passed `--base <sha>`, use `<base>..HEAD` (the PRD's whole work range — this is the scope the doubt lens reviews); otherwise compute it via `git merge-base HEAD origin/HEAD` (fallback: `git merge-base HEAD master`, then `git merge-base HEAD develop`). Store this as `COVERAGE_DIFF_RANGE`.

**Build the roster.** Build it with `integrations.plan_lenses` (one lens per `roles.roster` job of `LANE`),
passing step 1's Carl binary check and resolved doubt reviewer. Record, in the review file, one line
`route: <role> <integration id|native> <model>` per lens; when `diversity_gap` is true write
`diversity: gap (implementor <provider>, reviewers <provider>)`. When an integration is absent,
every lens still runs on the native route at the same model. The `--roster` flag below names the
lenses it returns.

The local run takes the `plan_lenses` inputs from what it can read: `implementor_provider` from the
caller or the task files (the provider of the model that implemented the work), `native_provider`
from the host running this skill, the review policy from `../../contracts/review-policy-v1.json`, and
the models from the lane's procedure. When the implementor is unknown, the run treats it as the native
provider and says so in the review file. The local `codex_rung_guard:` line comes from the same input:
`fired (N codex-implemented task(s))` when the caller-named implementor is codex or openai
(`plan_lenses` then adds Eve), else `not fired`. N is the count of codex-implemented tasks the caller
or the task files name; when they give no count, N is 1. Step 6 takes N from here on a local run.

**Reviewer runs.** Classify each reviewer run with `integrations.classify_runner_result` and act on
`integrations.next_action`. On `route_unavailable` run the same role as the native agent at the same
model and spend no retry.

**Solo lane escalation.** On the solo lane, once step 6 has consolidated the findings, call
`integrations.solo_escalation(policy, signals)` with the signals the run observed (`unnamed_path`,
`security_diff`, `check_failed`, `critical_finding`, `high_unresolved`, `suite_red`, `review_failed`,
`review_invalid`). On `escalate_full` write the line `escalation: escalate_full (<signal>, ...)` into
the review file and stop with `solo review escalated: rerun with --lane full`. On `retry_once` run
Alice's consensus pass once more. Routing stays with the controller: the local run proposes; it never
switches lanes itself.

**Stage the cycle with one call (PRD 00249).** From the project root, run:

```bash
python3 ../../scripts/autopilot.py --stage-review <request.json>
```

`<request.json>` carries the `review_stage.stage_review` fields (`cycle_id`, `tasks`, the PRD, design, context and diff texts, and `expected_context` with the resolved roster), built from the inputs below.

The packaged call writes files from the texts it is given and does nothing else: it gathers no diff, runs no test suite, builds no engram pack, opens no dispatch row, reads no workflow state and starts no reviewer. The local run prepares every input itself. The request's keyword fields are: `schema_version` (the integer `1`; the call refuses a request without it), `project_root`, `artifact_root` (the cycle's shared root, `docs/dev/tmp/<prd-stem>-review-<cycle>/`), `cycle_id`, `tasks`, `prd_text`, `design_text`, `context_text`, `diff_text`, `expected_context` (the resolved roster and input manifest, in the form the packaged evidence contract defines), `input_texts` (each input ref `expected_context` lists, mapped to its text), and the optional `pack_text`, `settled_text`, `prior_findings_text` and `test_gate_text`. Write it to `docs/dev/tmp/review-request-{id}.json` with the Write tool. The rest of this procedure calls this call `review-stage` and names some inputs as flags, as the source command did; here each is a request field you fill in by hand. It also names the staged files and prompts as `docs/dev/tmp/...-{id}.*`: on a local run each lies under that shared root, and its real path is in the call's summary.

- `{id}`: one id for the whole cycle (a timestamp or UUID; letters, digits, `.`, `_`, `-` only). Every `docs/dev/tmp/review-*-{id}.*` file, every prompt and every `-o` output path in step 5 shares it.
- `--gate-command` is `test_gate_text`: run the project's full test-gate command (this pack: `dev/bin/release-checks`) once yourself, in the foreground, with the facade's `--verify` flag (`--verify --project-root <project root> --head-sha <HEAD> --artifact docs/dev/tmp/review-verification-{id}.json --log docs/dev/tmp/review-gate-{id}.log -- <suite argv>`), and pass the one `Tests:` counts line from its printed result and log, suffixed `(suite run this cycle)`. `review-stage` itself runs no suite and reuses no record; `--verify` is the only run. A tree dirty with edits you must not touch is refused (`dirty-tree`): run the suite once bare and suffix the counts `(uncertified: dirty tree)`.
- `--roster` is the `resolved_roster` rows of `expected_context`: the reviewers step 1 made active (`alice,blake,bob`, plus `carl` when Carl is active and `eve` when the resolved doubt reviewer is `fable`), from `plan_lenses`, never from workflow state. The helper renders exactly the personas that roster names.
- `--since`: per the scope rules above; omit it for a full review with no `state.work_start_sha`.
- The diff range is `diff_text`. The request has no `--since` field: the range reaches the packaged call as that text and as `base_sha..head_sha` of the `source_bindings` in `expected_context` (the range Eve's prompt names), so give both the same range. A local run has no `state.work_start_sha`: read the line above as "no `--base`". The text is `git diff <since>..HEAD` per the scope rules above, else `git diff <COVERAGE_DIFF_RANGE>`. Write it to `docs/dev/tmp/review-diff-{id}.diff` and read it back for the text. An empty diff stops the run: a review of nothing must never converge, so fix the range and re-run once, else STOP and report.
- `--replay-cmd` has no packaged counterpart: the fail-first replay helper is not shipped, so leave it out.
- `--settled-ledger`, `--prior-findings`: pass the ledger path and the prior-findings path you already loaded straight to this call; `review-stage` builds the ledger/incremental block itself for every consensus/doubt-lens persona that is supposed to see it. Blake's blind-lens prompt deliberately stays history-free: his branch never reads the ledger or the incremental block, by design.
- In the request these are the texts `settled_text` and `prior_findings_text`: read each file and pass its content, not its path. The packaged call takes no path: the path wording of the line above is the source command's and does not apply to it.

**Task, PRD and design inputs.** The local run passes them as texts: `tasks` is a JSON array of `state.tasks`-shaped objects (`id`, `name`, `status`, `description`, plus `commit` and `companions` for a folded task), or `[]` when step 2 found no tasks; `prd_text` is the full text of the review-target PRD; `design_text` is the text of `docs/dev/project-management/designs/<prd-stem>-design.md` when that file exists (`<prd-stem>` = the wip PRD filename minus `.md`), else `null`.

**What the call does** (`../../scripts/review_stage.py`):

- Writes `docs/dev/tmp/review-tasks-{id}.md`, **one row per task — never merged**: a task folded into another's commit keeps its own row with the shared commit and companion task ids, so the cycle-N task→commit table stays unambiguous.
- Writes `docs/dev/tmp/review-prd-{id}.md`: the PRD, plus the design doc's full text under `## Design Doc` when one exists, so reviewers can tell "implemented as designed" from drift. The PRD remains the requirements authority. Blind review and doubt review must stay PRD-only (a blind reviewer tests requirements without design bias), so the design doc belongs on neither surface.
- Writes the diff you passed to `docs/dev/tmp/review-diff-{id}.diff` (nothing when `diff_text` is `null`) and the context you passed to `docs/dev/tmp/review-context-{id}.md`, with a `## Test gate` block from `test_gate_text`.
- Appends no mechanical-facts block and runs no tautology or fail-first replay check: those helpers are not shipped, and Eve's mechanical-checks input reads `(no mechanical test checks this cycle)`.
- Builds no engram context pack. It writes `docs/dev/tmp/review-pack-{id}.md` only when you pass `pack_text`; without one the prompts carry `(no pack available this cycle)`.
- Renders every roster prompt (step 4).

**Read its summary.** It prints one JSON line on stdout. Hold these keys:

- `ok`: `true` when the cycle was staged. On `false` the report carries `error` and `detail`, and nothing was written.
- `artifacts`: one `{kind, path, sha256}` row per staged file and prompt.
- `prompts`: `{persona: prompt path}`, one per roster persona. A persona the roster names but that has no prompt is a failed reviewer (step 4).
- `input_manifest`: the input refs each persona's prompt may reach.

It returns no test-gate line, no dispatch rows and no pack status: the gate counts are the line you passed as `test_gate_text`, and a missing pack is the `(no pack available this cycle)` text in the prompts, noted in the review file as a degraded review, not an invalid one. Blake never receives a pack, by design.

Pass every staged path to subagents and CLIs as an absolute path (resolve a relative one against the project root): subagents misresolve relative `docs/dev/project-management/` paths as `~/docs/dev/project-management/`.

**A non-zero exit stages nothing to review.** Read its stderr and the report's `error`. Exit 2 is a usage or input problem (a request without the integer `schema_version` 1, or `invalid-input`, `unsafe-output` or `write-failed`: a bad `cycle_id`, a PRD text that does not match `expected_context`, a path the helper refuses to write): fix the request and re-run once, else STOP and report. Exit 1 is another refusal (`persona-unavailable` or `invalid-expected-context`): STOP and report. One exception: on a bare-repo home the call refuses with `unsafe-output` because the project root is not inside a git work tree, and you take the fallback path below.

**Read the settled-decisions ledger (PRD 00095).** Read `docs/dev/project-management/reviews/<prd-stem>-ledger.json` (`<prd-stem>` = the review-target PRD's filename minus `.md`; absent on cycle 1, which is normal). When it exists and parses, hold its entries for step 4 — they become the "Settled decisions — do not re-raise" section of the implementation-aware prompts — and hold the path for step 6's `--ledger` flag. A malformed ledger is logged and skipped, never fatal.

**Bare-repo homes (e.g. `~/.buvis`: `git --git-dir=~/.buvis --work-tree=~`) — the fallback path.** `gather-context.sh` assumes a normal checkout, so `review-stage` fails here — do not fight it. Stage the cycle by hand instead; `review-stage` stays primary for normal repos.

1. Generate the diff with `git --git-dir=<bare-dir> --work-tree=<tree> diff <COVERAGE_DIFF_RANGE>` (the range captured above), and write it plus the tasks, PRD and context files to `/tmp/` with the Write tool (tasks one row per task, as above).
2. Leave the mechanical blocks out of that context file: their helpers are not in this package (the controller form of this item is below). The fail-first replay is skipped: there is no worktree to add.
3. Run `git rev-parse --show-toplevel` from the project root with no extra flags. The pack resolves `repo_root` the same way, and here it exits non-zero, so `engram pack` is never attempted: substitute `(no pack available this cycle)` for `{PACK_FILE}` and `{PACK_FINDINGS}` and write `pack: skipped (no git worktree)` in the review file — a skip, not a failure, and no retry.
4. Render the prompts per step 4's fallback. Under autopilot, the controller opens the roster and dispatch rows itself.

The local run stages from the files above only: it writes no lens records and opens no dispatch rows.

#### Controller staging

> Requires: `review-work-completion.certify` (controller-required).

The controller passes `--state docs/dev/project-management/autopilot/state.json` in place of `--tasks-json`, `--prd` and `--design-doc`. Under `--state`, `review-stage` reads `state.prd`, `state.tasks` and `state.design_doc` itself and refuses those three flags.

- With `--state` only: REPLACES `state.review_lenses` with one `"running"` key per active lens (tracon renders these as the review phase's sub-steps; step 6 flips them to `"done"`/`"failed"`), and opens one dispatch row per CLI reviewer on the roster (`record_dispatch.py start --kind bob|carl --task review-{id}`).

Bare-repo fallback, item 2 on the controller host:

2. Append the mechanical blocks to that context file, passing the changed-file list you built: `python3 ${CLAUDE_PLUGIN_ROOT}/skills/review-work-completion/scripts/compute_mech_facts.py <changed file>...`, then `python3 ${CLAUDE_PLUGIN_ROOT}/skills/review-work-completion/scripts/detect_tautological_tests.py <changed file>...`. Both need only readable paths and always exit 0. The fail-first replay is skipped: there is no worktree to add.

### 4. Prepare agent prompts

The `review-stage` call in step 3 already rendered one prompt per roster
persona to `docs/dev/tmp/{agent}-prompt-{id}.md`; their absolute paths are its
summary's `prompts`. Do not author prompt files: the settled decisions and the
incremental addendum below are `review-stage` flags, not hand edits (only the
bare-repo fallback appends them by hand).

**Every prompt is assembled from the agent registry.** `review-stage` reads the
persona's file under `../../references/personas/`, strips its frontmatter,
and substitutes its placeholders — the
substitution table and the conventions live in `references/agent-registry.md`.
There is no fallback prompt: a persona whose prompt is `null` in `prompts` is a
failed reviewer, handled by `references/retry-policy.md`.

**Fail-closed preflight.** Before rendering, `review-stage` verifies every
roster persona's file exists and its frontmatter carries non-empty `name`,
`description` and `tools`. A persona that fails it, or whose render fails
`render_prompt.py`'s placeholder check, never gets a prompt file written.

**Settled decisions — do not re-raise (PRD 00095).** When step 3 loaded ledger
entries, pass `--settled-ledger <path>` on the step-3 `review-stage` call; it
renders the settled-decisions section into **Alice's, Bob's, Carl's and Eve's**
prompts itself (Blake excluded), one line per entry (`disposition`, `severity`,
`issue`, `file`, `reason`), under the heading
`## Settled decisions — do not re-raise`:

> These calls were already made in an earlier cycle of this same review, with
> the reasons given. Do not re-raise them. Raise a NEW finding only if you can
> show the settled reason no longer holds.

**Blake never receives it.** His prompt is PRD-only by design, and a blind lens
fed the review's own history is no longer blind. His re-raises are absorbed
mechanically instead, by step 6's `--ledger-dismiss BLAKE`.

**Filesystem notes — Blake only (PRD 00141).** `review-stage` runs one check
on the project root: `test -L docs/dev/project-management` succeeds, OR the root's basename starts with `.`.
When either holds, it adds a `## Filesystem notes` block to Blake's run inputs
carrying the project root, the `docs/dev/project-management` realpath, and the sentence telling
him `rg --files` reaches neither. Paths only — no diff, no file list, no
review history, so the blind lens stays blind. The verbatim block lives in
`references/agent-invocation.md` § Blake: Filesystem notes.

**Blake's own root (design §7).** When Blake is in the roster, after the stage call, pass its summary and
`docs/dev/tmp/<prd-stem>-blind-<cycle>/` to `reports.stage_blind_inputs`
(`../../scripts/reports.py`). It copies only the files Blake's prompt names
into that root, refuses any file outside his blind inputs, and rewrites his
prompt there. Dispatch Blake on the returned `prompt` and hand him only that
root. Write `blind_isolation: prompt-and-directory` in the review file. A
roster without Blake (the solo lane runs Alice only) skips this step and writes
no `blind_isolation` line.

Per persona (the table `review-stage` applies):

| Persona | Source | Substitutions |
|---------|--------|---------------|
| Alice | `agents/alice.md` | `{CONTEXT_FILE}`, `{DIFF_FILE}`, `{PACK_FILE}`, `{REVIEW_CHECKLIST}`, `{RUBRIC}`, `{OUTPUT_FORMAT}` |
| Bob | `agents/bob.md` (carries the sandbox appendix) **plus** the "Two lenses" and "Rubric verdicts" sections of `agents/eve.md` appended | same as Alice (including `{PACK_FILE}`), plus `{PACK_FINDINGS}` |
| Carl | `agents/carl.md` (carries the frontend & design appendix) | same as Alice |
| Blake | `agents/blake.md` | `{PRD}` and `{RUBRIC}` (from `review-blindly/references/rubric.md`) **only** — no context file, no diff file, no incremental addendum; blind every cycle. Run inputs gain the `## Filesystem notes` block when this project's trigger holds (above) |
| Eve | `agents/eve.md` | `{PACK_FINDINGS}`; the PRD, diff range, changed-file list, the pack's Findings-precedent section and step 3's two mechanical test-check blocks are appended as her five run inputs (see `references/agent-invocation.md`) |

**For an incremental review** (step 3 found a prior cycle): pass `--prior-findings <path>` on the same call; it adds the addendum to Alice's, Bob's, Carl's and Eve's prompts — the prior cycle's consolidated findings, plus this instruction. Blake is blind every cycle and never gets it.

> This is an **incremental review** of the rework done since the previous review cycle — the diff is scoped to changes since then. Two jobs: (1) for each prior finding listed below, verify it is now resolved in the code; (2) review the scoped diff for any regression the rework introduced. You need not re-review unchanged code; the previous cycle already reviewed the full implementation.

**Bare-repo fallback (step 3's carve-out).** With no `review-stage` run, run the same fail-closed preflight yourself, then render each active persona by hand per the table above: take its file from the agent registry above, strip the frontmatter, and replace each placeholder with its value file's text, the paths pointing at the `/tmp` inputs. For Bob, the persona file is a `/tmp` copy of `agents/bob.md` with the two `agents/eve.md` sections appended; Eve's run inputs and Blake's Filesystem notes go after the render. A placeholder left unfilled fails that reviewer. Then make the same two appends (settled decisions, incremental addendum) by hand: with no `review-stage` run there are no flags, so on this path they remain hand edits.

#### Controller prompt rendering

> Requires: `review-work-completion.certify` (controller-required).

On the bare-repo fallback the controller renders each active persona with `python3 ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/render_prompt.py <persona file> --out <absolute prompt path> --set-file <PLACEHOLDER>=<value file>` per the table above, the paths pointing at the `/tmp` inputs. A non-zero exit fails that reviewer.

### 5. Run agent review

**Use the staged prompts, except Bob's and Blake's.** Each reviewer runs on its prompt path from step 3's summary `prompts` (absolute). Blake runs on the `prompt` that `reports.stage_blind_inputs` returned, from his own blind root, never on the shared staged path. A reviewer whose prompt is `null` is not dispatched; it counts as failed per `references/retry-policy.md`. Under autopilot, the controller records the lenses itself.

**Bob's prompt is always the inlined shape (`references/retry-policy.md` § Inlined prompt (Bob's first dispatch)).** Before dispatching him, build it at the same path his `prompts` entry already names (`docs/dev/tmp/bob-prompt-{id}.md`), overwriting the staged content `review-stage` rendered there — that staged render is never sent to codex. The Bash command in `references/agent-invocation.md` § Bob (Codex) then reads this path as `{bob_prompt_file_absolute_path}`, cycle-1 or incremental per that section. **`review-stage` measured the staged render for Bob's dispatch row, so that row's `prompt_bytes` understates what codex received** (9 KB against the inlined prompt's hundreds of KB): when the row's size matters, re-measure the file after the overwrite and open the row by hand (§ Controller dispatch rows below).

**Launch ALL active reviewers in a SINGLE message so they run concurrently.** Alice, Blake, and Eve (when active) are Task subagent calls (native Claude tools), dispatched as `autopilot:alice`, `autopilot:blake`, `autopilot:eve` - the bare persona name is not a registered agent type and fails the dispatch outright (`references/agent-registry.md` § Dispatch mechanism). This package ships the persona files, not the registrations: where `autopilot:<persona>` is unavailable, dispatch the generic agent as that section's fallback says. Every one of those Agent calls, and the Watcher below, carries `run_in_background: true` - never `false`, never omitted: an Agent dispatched with `run_in_background: false` makes the harness hold the background Bash calls in the same message until that Agent returns, while the Watcher only returns once those Bash lanes have written their outputs, so one `false` idles the cycle for the Watcher's whole 6-run budget (~57 min, seen twice on 2026-09-26). Bob and Carl are parallel **background Bash** commands (`run_in_background: true`) - never wrap a CLI reviewer (codex/gemini) in a subagent, it hangs and strands the whole cycle (see `references/agent-invocation.md`). Put the Task calls, the Watcher (below, on a controller loop run), and the background Bash calls in the one message - if any CLI reviewer is in the dispatch, the Watcher goes in the same message or nothing holds the session open to see it finish.

**Ledger each CLI reviewer dispatch.** The local run opens no dispatch rows: it records each CLI reviewer's exit code and `-o` output path in the review file. The controller's rows are in § Controller dispatch rows below.

**Eve unavailable (codex doubt-roster guard active).** When Eve's dispatch fails after her one-retry budget (`references/agent-invocation.md` for the retry/unavailability semantics), dispatch a Claude Task subagent with Bob's exact assembled doubt prompt as a substitute for her, so a non-codex doubt voice still exists, and use its output as Eve's. Step 6 records which of the three `codex_rung_guard` outcomes resulted.

**Watcher (headless keep-alive).** The local run dispatches no Watcher: it waits for each background reviewer's completion notice in this session. A rejected Carl deliberately publishes no output file; classify his process exit and do not wait for that missing file. The controller's Watcher is in § Controller watcher below.

**Do not Write or Edit ANY reviewer output (Alice's and Blake's included) until ALL reviewers have reported.** The CLIs self-write via `-o`; subagent-returned text is saved only in step 6, after every reviewer has completed - even if a subagent returns first.

**Bob fallback (the doubt lens never drops).** If `codex-run.sh` exits non-zero with exit 3 (codex unavailable), dispatch a Claude Task subagent with Bob's exact assembled prompt (doubt lens + rubric included) and use its output as Bob's. On exit 4 (codex ran but failed, e.g. quota), FIRST check the wrapper's `codex-review-last.jsonl` sidecar: exit 4 has a documented false-positive mode (quota markers matched in codex's own command args or gateguard noise) where codex actually finished — if the sidecar holds a complete review (findings plus all `D{n}:` verdict lines), salvage it as Bob's output and skip the fallback entirely. Only when no complete review is salvageable dispatch the Claude fallback; only if that also fails does Bob count as a failed reviewer per `references/retry-policy.md`. When dispatching the Claude fallback, replace the persona's read-only-shell reading instruction with the equivalent `Read`-tool instruction, so the subagent is told to open `{CONTEXT_FILE}`, `{DIFF_FILE}` and `{PACK_FILE}` with the tool it actually has.

**Carl availability.** Apply `references/agent-invocation.md`'s Carl exit-code
contract before retry policy. Exit 4 is permanent configuration unavailability,
not a one-off skip: record `Carl: permanently unavailable` and the backend/model
and stderr reason in the review file and user summary; do not retry unchanged
configuration or consolidate a pre-existing output file. Exit 3 is a dispatch
guard refusal. Other non-zero results are runtime failures (including quota),
recorded with their code and reason. Continue with the remaining reviewers.
On success, record the selected backend/model from the runner's stderr, including
any fallback, and require non-empty reviewer text before counting Carl as run.

**Latch Carl for the batch (autopilot only).** Standalone reviews create no
state and latch nothing; the controller's batch latch is in § Controller Carl
latch below.

**Alice on the workflow engine** (`CONSENSUS_ENGINE` is `workflow` or `shadow`; skip this whole block on `legacy`). The workflow call goes in the SAME single dispatch message as the other reviewers — it is a foreground tool call whose inner agents are live subagents, so it holds a headless session open exactly as a Task subagent does. The Watcher rule above is unchanged: it exists for the background-Bash CLI reviewers.

```
Workflow({
  scriptPath: "<absolute path to review-fanout.workflow.js>",
  args: { ... }
})
```

Invoke by absolute `scriptPath`, never by `name` — the named-workflow registry resolves `.claude/workflows/` relative to the project root, and when the project root *is* the config directory that path is ambiguous.

`review-fanout.workflow.js` is **not shipped with this pack**: it is a host-local workflow file, conventionally `workflows/review-fanout.workflow.js` in the host's user configuration directory. If it is absent, the `workflow` and `shadow` engines are unavailable — fall back to `legacy`, which is the default and needs no such file, and log one warning line.

Build `args` from the context already gathered in step 3:

| arg | value |
|-----|-------|
| `diff` | The diff file's text, **truncated by you to at most 400000 bytes** (`MAX_DIFF_BYTES`). The payload crosses the tool boundary as JSON, so the cap is the caller's job. |
| `diff_bytes` | The diff file's **real** byte size before truncation (`wc -c`). |
| `diff_path` | Absolute path to the full diff file. Mandatory whenever `diff_bytes` exceeds 400000; the dimension agents are told to read it. |
| `rubric_text` | `references/rubric.md`, verbatim — the consensus `R{n}` set (the workflow's verdict-line schema expects exactly these rules). Alice's `R{n}: pass\|fail` verdict lines are generated from it, and `references/retry-policy.md` fails a reviewer that omits them. The blind and doubt sets carry their own `B`/`D` prefixes since PRD 00108, so there is no longer a same-name collision to guard against. |
| `prd_text`, `prd_path`, `changed_files`, `context_path` | From step 3's gathered context. |
| `pack_path` | Absolute path to this cycle's engram context pack (`engram-pack-{id}.md`, produced by the pack step in step 3). Optional; when set, it puts the pack in front of every dimension persona, not just Alice's own top-level judgment. |
| `head_sha`, `date`, `cycle`, `agent_name` | `head_sha` from step 3; `date` as `YYYY-MM-DD` (the sandbox cannot call `Date()`); `cycle` = this review cycle; `agent_name` = `ALICE`. |
| `tests_line` | Omit on the live path — the counts are decided by step 3 and composed into the `Tests:` line at step 6. Shadow runs substitute it at step 8. |
| `personas` | **Required** (PRD 00109). An object mapping each of `rita`, `cora`, `grace`, `toby`, `mallory`, `trent`, `victor` to the body of `../../references/personas/<name>.md` with its frontmatter stripped. The workflow carries no prompt text of its own; a missing or blank body is an `INVALID_ARGS` throw, never a weaker review. Read all seven regardless of whether the security dimension arms — the workflow decides that itself. |

**Why the bodies travel as args rather than `agentType`.** The workflow could name a persona and let the harness supply it as the subagent's system prompt, but that splits the prompt into system + user and can only ever emit persona-then-inputs. Victor's prompt interleaves the finding's fields *between* persona text, so that split reorders his bytes and breaks the parity the goldens pin. Passing bodies keeps every lane byte-identical to its pre-registry prompt. The cost: the `tools` pins in those seven files do not apply on this path. Both facts are recorded in `references/agent-registry.md` § Dispatch mechanism.

On return, write the result's `agent_output` verbatim to `docs/dev/tmp/alice-output-{id}.txt`. Step 6 consolidates it unchanged: it already speaks the `[ALICE] {emoji} … | File: … | Task: …` line format, carries the twelve `R{n}` verdict lines, and ends with the engine's `stats_line`.

Three failure classes, three different answers — **only the last one may fall back to legacy**:

1. **`INVALID_ARGS` throw** (empty diff, missing `rubric_text`, an over-cap diff with no `diff_path`). A caller bug or a review with nothing valid to review — it must NOT degrade to legacy Alice, which would paper over it. Repairable (e.g. `rubric_text` was not passed) → repair and re-invoke once. An **empty diff STOPS the review**: a review of nothing must never reach `Verdict: converged`.
2. **`incomplete: true` in the return value** (a dimension agent or a verifier died). Re-invoke once with `resumeFromRunId: <runId>` — completed dimensions replay from cache, only the dead ones re-run. Still `incomplete` → its 🔴 `review incomplete` lines stand (a partial review cannot converge) and Alice counts as a degraded reviewer per `references/retry-policy.md`.
3. **Engine unavailable** (the `Workflow` tool is absent or the harness refuses the call). This — and only this — falls back to legacy Alice for the cycle, loudly, with the fallback noted in the review file.

On `shadow`, legacy Alice still runs and still gates; the workflow's output is never written to `alice-output-{id}.txt` and never consolidated. Step 8 records it.

Active reviewers: Alice, Blake, Bob, Carl, plus Eve when the resolved doubt-reviewer rule in step 1 activates her. Include Carl only if the optional Gemini check in step 1 passed; otherwise run the remaining reviewers. Use one `{id}` for the cycle so the `-o` output paths here match the consolidation paths in step 6.

Read these before proceeding:

- `references/agent-invocation.md` - invocation commands for each agent
- `references/retry-policy.md` - retry and format compliance rules

#### Controller dispatch rows

> Requires: `review-work-completion.certify` (controller-required).

When Bob's dispatch row's size matters, the controller opens it by hand with `record_dispatch.py start --kind bob --task review-{id} --prompt-file <the inlined prompt>`.

**Ledger each CLI reviewer dispatch.** Under autopilot, `review-stage` already opened one dispatch row per CLI reviewer; hold its `dispatch_rows` ids for step 6's `end` call. Open a row by hand with `python3 ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/record_dispatch.py start --kind bob --task review-{id} --prompt-file <absolute prompt path>` (`--kind carl` for Carl), and hold the printed id, in three cases: a dispatched CLI reviewer whose `dispatch_rows` id is `null` (the failure is in `errors`), a retry (`references/retry-policy.md`), which opens its row with `python3 ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/record_dispatch.py retry <original-id>` instead (`<original-id>` is the id already held from the first dispatch's `start` call), and the bare-repo fallback.

**Bare-repo fallback (step 3's carve-out), autopilot runs.** With no `review-stage` run, also REPLACE `state.review_lenses` yourself (merge into state.json, do NOT replace sibling fields) with one key per active lens set to `"running"`: `consensus` (Alice), `blind` (Blake), `doubt` (Bob), plus `ui` (Carl) and `fable` (Eve) only when active. tracon renders these as the review phase's sub-steps; step 6 flips them to `"done"`/`"failed"`.

#### Controller watcher

> Requires: `review-work-completion.certify` (controller-required).

**Watcher (headless keep-alive — dispatch only when `$_AUTOPILOT_LOOP` is set).** Headless `claude -p` kills background Bash tasks ~5s after the final result; only a live subagent holds the session open (2026-07-12 loop death: every Claude subagent reviewer finished first, the CLI exited at turn end and killed codex mid-review, the loop halted). So in the SAME dispatch message, launch one extra Task subagent named Watcher (general-purpose, `run_in_background: true`) whose entire prompt is:

> Run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/review-work-completion/scripts/await_reviewer_outputs.py --budget 570 <absolute -o output path of each CLI reviewer dispatched>` as ONE foreground Bash call with the Bash tool's timeout parameter set to 600000. If the last stdout line is `WAITING`, run the same command again — up to 6 times total. Return the script's final output verbatim (`DONE`, or `WAITING` plus the pending files after 6 runs (~57 min)). Do nothing else: no reading the output files, no review commentary.

The Watcher is scaffolding, not a reviewer: its return is never saved, consolidated, or counted by the retry policy. Once every reviewer has either produced output (including a Bob fallback's) or reached a terminal failure/unavailability result, `TaskStop` the Watcher if it is still running, then proceed to step 6. A rejected Carl deliberately publishes no output file; classify his process exit and do not wait for that missing file. A `WAITING` return after 6 runs (~57 min) means a still-running CLI reviewer stalled — treat that reviewer as failed per `references/retry-policy.md`. When the Watcher is skipped, the Stop hook `hooks/guard_stop_on_live_lanes.py` (PRD 00213) holds the session open while either background lane (codex or gemini) is alive and names the `-o` files to await.

#### Controller Carl latch

> Requires: `review-work-completion.certify` (controller-required).

**Latch Carl for the batch (autopilot only).** On exit 4 and when `state.json`
exists, append `carl` once to `state.batch.unavailable_reviewers` (default `[]`)
and set `state.batch.unavailable_reviewer_details.carl` to
`{"cycle": state.cycle, "prd": state.prd}`. Merge both into `state.json` in one
write, sibling fields untouched (including other batch fields and reviewer
entries); never overwrite the first failure's origin on subsequent cycles.
Do not latch exit 3, quota, transient failures, or a successful native fallback.
Standalone reviews create no state. The latch survives per-PRD reset because
`cli/records.py` preserves `batch` in full, and expires with the batch. A new
batch tries Carl again; an operator can remove his list entry and detail at a
session boundary after repair to re-enable him within this batch.

### 6. Consolidate findings

**Report the batch skip.** When step 1 batch-skipped Carl, write this line in
the review file's top matter, using the first failure's `cycle` and `prd` from
the controller's record of Carl's first failure, not this cycle's values:

`carl: skipped (permanently unavailable since cycle {n} of {prd})`

Write it on every later cycle, including cycle 1 of later PRDs in the batch;
omit Carl from `reviewers:` and the consolidation inputs. He has no `ui` lens
key this cycle. A manually populated legacy list without origin still suppresses
dispatch: use `unknown` for each missing origin value rather than inventing one.
The cycle that first receives exit 4 records the failure per step 5 instead.

**Close out the lens roster (autopilot runs).** When the controller recorded the lenses (in step 3, or on the bare-repo fallback), it sets each lens to `"done"`, or `"failed"` for a reviewer that failed per `references/retry-policy.md` (a lens rescued by a fallback — e.g. Bob's Claude fallback — is `"done"`). Skip on standalone runs.

Save each subagent reviewer's returned text to `docs/dev/tmp/` — **Alice** to `alice-output-{id}.txt`, **Blake** to `blake-output-{id}.txt`, **Eve** (when she ran) or her Claude substitute (when it ran instead) to `eve-output-{id}.txt`, and Bob's Claude fallback (when it ran) to `bob-output-{id}.txt`. Bob's and Carl's CLI outputs are already on disk - their `-o` flag wrote them straight to `bob-output-{id}.txt` / `carl-output-{id}.txt` in step 5.

**Close the CLI reviewer dispatch rows.** The local run opened none; it records each CLI reviewer's terminal state (exit code, usable output or not) in the review file. The controller closes its rows per § Controller dispatch close below.

Then run the host's consolidation helper (`consolidate_findings.py`; this package does not ship it, so without it use the model-side consolidation below):

```bash
consolidate_findings.py \
  ALICE:$PWD/docs/dev/tmp/alice-output-{id}.txt \
  BLAKE:$PWD/docs/dev/tmp/blake-output-{id}.txt \
  BOB:$PWD/docs/dev/tmp/bob-output-{id}.txt \
  CARL:$PWD/docs/dev/tmp/carl-output-{id}.txt \
  --ledger $PWD/docs/dev/project-management/reviews/<prd-stem>-ledger.json --ledger-dismiss BLAKE
```

**Model-side consolidation (no helper).** Read each reviewer's output file, merge the findings that
name the same issue at the same file, set each merged finding's consensus to the count of lenses that
raised it, and sort by consensus then severity. Read the mechanical facts in the context file and drop
a finding that they contradict. Note in the review file that consolidation was model-side.

**Drop the two `--ledger` flags when no ledger file exists** (cycle 1). With them, Blake findings matching a settled entry are excluded from the table and from task creation, and listed instead under a trailing `### Auto-dismissed (ledger)` section naming the reason each matched — copy that section into the review file, so a wrong dismissal is visible rather than silent. The filter is **Blake-only**: an implementation-aware reviewer re-raising despite the step-4 prompt feed is signal, not noise, and stays in the table.

Pass only agents that produced output (omit the `CARL:` pair when Carl was skipped; append an `EVE:` pair when Eve or her Claude substitute ran). The script computes consensus dynamically from the number of agent pairs provided, and **merges paraphrases**: two reviewers describing one defect in different words land in one row with the higher consensus, provided they name the same file (PRD 00095; the bash predecessor matched on exact strings, so real 3/4 agreement always read [1/4]).

**If `consolidate_findings.py` exits nonzero, or warden denies it:** do not skip consolidation (that would silently drop every finding). Read the deny/error reason from the tool result; a fixable invocation problem (a passed path that does not exist for a reviewer that did run) → fix and retry ONCE. Otherwise **fall back to model-side consolidation**: read each reviewer's `*-output-{id}.txt`, group the findings that name the same issue at the same `File:` across reviewers, set each finding's consensus to the count of distinct reviewers that flagged it, and sort by consensus then severity — the same shape the script emits. **Note in the review file that consolidation was model-side** (fail loud — a hand-rolled consolidation must not read as the script's). The `Verdict:`/`Tests:` composition below applies unchanged to the model-side result.

**Carry the previous cycle's failed checks forward.** Do this **before** composing the `Verdict:` line below — the count has to include what this adds, or a cycle whose only findings are carried-forward ones writes `Verdict: converged` over a non-empty table. Read the previous cycle's queue file (`<prd-stem>-checks-<state.cycle - 1>.json`; absent on cycle 1, and absent is never an error). **Every entry whose `result.exit` is anything but the integer `0` becomes a finding in this cycle's consolidated table** — a non-zero code, `"timeout"`, `"refused"`, or a missing `result` on an entry an earlier cycle queued: each means the check did not pass, and a refused or unrun one is exactly the case the decision gate created no task for. Severity from what the check proves, `Found by: verify-check`, the entry's `command` and its exit in the text. This is the mechanism behind "a failed check comes back through the normal path": without it a red check is written to a file nothing reads, and the cycle converges over it. Skip on standalone (non-autopilot) runs, which have no `state.cycle` to count back from.

**Absorb the mechanical test checks.** Also before composing the `Verdict:` line: every `[MECH]` line in the context file's two test-check blocks (step 3) is a finding. When a consolidated row already names the same test file and test, append `mech-check` to its finders; otherwise add the line as its own row — its own severity, consensus `[1/N]`, `Found by: mech-check`. A replay row states a computed fact (the test passes against the pre-change code); whether that is a defect depends on the PRD, since a behavior-preserving refactor's tests pass by design, so it stays 🟡 and the decision gate may ledger-dismiss it with that reason. It is never dropped silently — that silence is the failure these blocks exist to end.

**Compose the `Verdict:` line.** Zero consolidated findings → `Verdict: converged`; otherwise `Verdict: N findings` (the consolidated count, including any findings the carry-forward above just added and the mechanical test checks absorbed). Step 8 writes it into the review file.

**Write the verification-check queue.** After composing the `Verdict:` line, collect the **VERIFY** bucket of every doubt lens that emitted one — today that is **Eve, or whichever lane produced the doubt output in her place** (her Claude substitute). `agents/bob.md` mandates the `[BOB]` issue-line format plus `R{n}` verdicts and defines no FIX/VERIFY/KNOWN buckets, so `source: "bob"` applies only if his persona later gains one; do not invent buckets he did not emit. Write the entries whose text names an exact runnable command to `docs/dev/project-management/reviews/<prd-stem>-checks-<state.cycle>.json` with the **Write tool** (read the existing array, append, write back). Shape, the `source` values and the not-queued rule: `references/output-formats.md` § Verification-check queue. A VERIFY item that names no exact command is **not** queued — it stays an ordinary finding and is classified as today, because rubric rule D3 already fails a vague one. Skip this entirely on standalone (non-autopilot) runs, which have no `state.cycle` and no work phase to run the checks.

**Compose the `Tests:` line.** **Check docs-only first:** when the reviewed diff touches no code, the line is `Tests: none (docs-only)` — a first-class value, not a sentinel, and the one form that takes **no** suffix, because `cli/gate.py`'s `TESTS_RE` allows none there. Nothing below applies. That test comes before reading the `## Test gate` section, because a docs-only diff in this pack still has a matching `gate.tests_line` from the work phase's own suite run, and reading that section first would silently replace the sentinel with counts. Otherwise, read the `## Test gate` section of the staged context file (on a local run, the line you passed as `test_gate_text`; under the controller, `gate.tests_line` from `review-stage`'s `reuse_verdict` call in step 3). When its line is a counts line (matches `cli/gate.py`'s `TESTS_RE` — the `reused`, `suite run this cycle`, or `timed out` forms), take the `Tests:` line verbatim from it: step 3's `reuse_verdict` call is the only reuse decision (a local run reuses no record: its line is the one you passed), and its suffix is already baked into the line step 6 copies — never re-derive reuse from `sha`/counts here. Otherwise (the section is absent, or holds a `counts unavailable`/`dirty`/`failed to run` line that is not itself a counts line) run `autopilot verify --gate-command "<full suite command>" --cycle <state.cycle>` once in the FOREGROUND (on a local run: the facade's `--verify` call of step 3's `--gate-command` item, which takes no `--cycle`) and compose the line from that result, suffixed `(suite run this cycle)` exactly as today — it is the sole writer of `last-verification.json`; never fill in the record by hand or re-run the suite to capture output you can instead read from its printed `log` path with `rg`. Step 6 never appends a second suffix to a line it copied verbatim. The gate's pattern admits any suffix after the counts (`cli/gate.py` `TESTS_RE`), so this cannot fail `check_review_file.py`. Fail loud: a copied line keeps its provenance suffix exactly as the gate wrote it, never rewritten, and a non-counts line is never copied forward.

**Record the Codex doubt-roster guard.** Emit the fired rule in the cycle's review file as `codex_rung_guard: fired (N codex-implemented task(s))`, using the count from step 1, or emit `codex_rung_guard: not fired` when the predicate is false. When the guard fired, the fired form has three possible outcomes: Eve produced usable output → the plain fired form as above, with no suffix; Eve failed after her retry budget and the Claude-subagent fallback (step 5) recovered a non-codex doubt voice in her place → append `; eve unavailable, doubt lens fell back to claude`; neither Eve nor that fallback produced output → the constraint is NOT met, so append `; constraint UNMET` instead. The line must never report plain `fired` when the constraint did not hold. Consolidation owns this line; `run-autopilot` must not write it.

**Record the doubt-rubric verdicts (autopilot runs).** A standalone run keeps them only as Bob's `D{n}:` lines in the review file; the controller records them per § Controller doubt verdicts below.

Outputs consolidated issues sorted by consensus then severity. See `references/output-formats.md` for output format details.

#### Controller dispatch close

> Requires: `review-work-completion.certify` (controller-required).

The controller runs the consolidation helper as `python3 ${CLAUDE_PLUGIN_ROOT}/skills/review-work-completion/scripts/consolidate_findings.py` with the pairs and flags above.

**Close the CLI reviewer dispatch rows.** A `start` row closes when its dispatch reaches a terminal state — the background command exited — not when an output file is read: a terminal failure may publish no `-o` file at all (Carl's exit 4 publishes none), and an unclosed row makes the ledger under-report dispatches. The call is `python3 ${CLAUDE_PLUGIN_ROOT}/skills/work/scripts/record_dispatch.py end <id> <flags>`, taking the `<flags>` of the first row below that matches:

| Terminal state | `<flags>` |
|---|---|
| the output holds a usable review, first run | `--outcome ok` |
| the output holds a usable review, produced by the retry | `--outcome ok --detail retry` |
| the retry itself failed | `--outcome error --detail "retry: exit <n>"` |
| non-zero exit, nothing usable published | `--outcome error --detail "exit <n>"` |
| exit 0 but the output is unusable — malformed issue lines, or incomplete per-rule verdicts (`references/retry-policy.md` §§ Format Compliance, Per-Rule Verdict Completeness) | `--outcome error --detail "format-invalid"` |

The rows are mutually exclusive. Bob's Claude fallback (a Task subagent, not a CLI dispatch) gets no ledger row.

#### Controller doubt verdicts

> Requires: `review-work-completion.certify` (controller-required).

**Record the doubt-rubric verdicts (autopilot runs).** When `docs/dev/project-management/autopilot/state.json` exists, parse the five `D{n}: pass|fail` lines from Bob's output (or his Claude fallback's) and REPLACE `state.doubts_rubric_verdicts` with the five entries `{"rule_id": "D{n}", "verdict": "pass"|"fail"}`; when Eve also ran, read her raw `D{n}:` lines too and write one entry per rule per reviewer with `source` tags (`"codex"` / `"fable"`). Verdicts are re-recorded every cycle; the final cycle's are the durable ones (the batch report renders them). Skip this entirely on standalone (non-autopilot) runs.

### 7. Follow-up tasks (removed, PRD 00249)

This skill creates no tasks. Under autopilot, the decision gate in `run-autopilot/references/phase-review.md` classifies this cycle's consolidated findings and then makes one `autopilot review-close --batch-id decision-gate` call, which creates every task the cycle needs (🔴 rework and 🟠/🟡 follow-ups alike). The findings JSON that call takes must account for every row this cycle's consolidated table carries: every consolidated row gets one JSON row with its `ref` and a `classification`, `discard` included, or `review-close` refuses the batch for the row missing a disposition. On a standalone run, report the findings in the review file's consolidated table (step 8) and directly to the user, and say plainly that they were reported, not written as tasks; never fabricate the autopilot state no `/autopilot:run-autopilot` build phase wrote.

### 8. Save review file

Create at `docs/dev/project-management/reviews/`.

See `references/output-formats.md` for filename convention, frontmatter, and content format.

Stamp the `head_sha` frontmatter field with the HEAD sha captured in step 3 — the next rework cycle reads it to scope its diff via `--since`.

Stamp the `codex_thread_id` frontmatter field with the thread id from `docs/dev/tmp/bob-thread-{id}.txt` when that file exists and is non-empty AND Bob produced output this cycle — the next rework cycle reads it (step 3) to resume Bob's codex session via `--resume-thread`; omit the field otherwise (Bob was skipped, or thread-id capture failed).

Stamp the `reviewers:` frontmatter field with the comma-separated lowercase names of every reviewer that actually ran (e.g. `reviewers: alice,blake,bob,carl`) — `check_review_file.py` reads it to verify each section.

For each optional persona outside the resolved roster, write its status as `disabled` in the `agents` block. Omit it from the `reviewers` list and dispatch rows. For a persona on the roster, use the actual outcome. A missing result alone never establishes that a persona was disabled.

An inactive Carl, including a batch skip, is written `disabled` and keeps its recorded reason (step 1's `unavailable` line, or step 6's batch skip line). An active reviewer's timeout, exhausted retry or successful substitute keeps its existing outcome. A dispatched reviewer without a reported status can still be identified as lost.

**Stamp `consensus_run_id`** with the `runId` the Workflow tool returned, whenever the engine ran (`workflow` or `shadow`) — same pattern as `codex_thread_id`, and the forensic handle for that cycle's run. It is deliberately not written to the controller's run state: `resumeFromRunId` is same-session only, so a stored id would outlive its own usefulness.

**Shadow runs (`CONSENSUS_ENGINE == "shadow"`).** The workflow's `review_markdown` carries the literal token `{{TESTS_LINE}}` (step 5 passed no `tests_line`). Substitute the `Tests:` line composed in step 6 for that token — a file still carrying the token cannot pass `check_review_file.py` — then write the result to `docs/dev/tmp/<prd-base>-consensus-shadow-{cycle}.md`. **Never** to `docs/dev/project-management/reviews/`: step 3's `-review-*.md` glob finds the prior cycle there, and a shadow file in that directory would be mistaken for one. Gate the shadow file with the same shape check as the review file, limited to Alice's section, then record in the real review file, under Alice's section, the engine's `stats_line` and any verdict divergence from legacy Alice — as an observation, never as a finding. The shadow never gates.

Include all findings even if zero issues. Give each reviewer that ran a `## <Name>` section (their findings, or a one-line all-clear; Bob's keeps his `D{n}:` verdict lines), and end the file with the `Verdict:` and `Tests:` lines composed in step 6.

Place the `codex_rung_guard:` line composed in step 6 in the top matter: directly after the `Diff range:` block, before the body sections.

**Gate the saved file (PRD 00016).** Run the shape check and fix the file if it fails — do not report a completed review over a failing gate. The local run checks the file by reading it against `references/output-formats.md`: the frontmatter, one `## <Name>` section per reviewer in `reviewers:`, the `codex_rung_guard:` line, one `route:` line per lens, the `diversity:` line when the roster has a diversity gap, the `blind_isolation: prompt-and-directory` line when Blake ran, the `escalation:` line when a solo run escalated, and the closing `Verdict:` and `Tests:` lines. The controller's gate command is in § Controller review close below.

The local review writes the review file and stops; it never certifies.

#### Controller review close

> Requires: `review-work-completion.certify` (controller-required).

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/skills/review-work-completion/scripts/check_review_file.py --review-file $PWD/docs/dev/project-management/reviews/<review-file> --require-codex-guard
```

**Write the contract card** at this cycle transition (run-autopilot § Contract card): the current step, the active invariants, and the next gate (rework at cycle N+1, or converge → done), so a session compacted mid-review re-anchors to where the cycle stands. Write the body to `docs/dev/project-management/autopilot/contract-card.md` with the **Write tool**, then (autopilot only) load it with `statectl.py <state.json> set-contract-card docs/dev/project-management/autopilot/contract-card.md` — never as an inline shell argument, which fails on the card's own quotes and newlines. Then write the session brief — `python3 ${CLAUDE_PLUGIN_ROOT}/skills/run-autopilot/scripts/statectl.py <state.json> write-brief docs/dev/project-management/autopilot/session-brief.md` — so the next session orients from one page (PRD 00201); a failed write is one stderr line, never a phase failure.
