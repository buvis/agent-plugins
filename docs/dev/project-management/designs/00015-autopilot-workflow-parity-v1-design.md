# AP 00015 design: skill procedures and runtime boundaries

PRD: `prds/wip/00015-autopilot-workflow-parity-v1.md`. Measured 2026-11-30 at
`03cbea7` on `feature/00015-autopilot-workflow-parity`. Source repo
`buvis/claude-autopilot` is frozen; its final commit `7e17947b` is the repin
target.

## Architecture fit

Three layers (design 00011 table, lines 26-29):

- **Plugin content** (this PRD): skills, references, personas, prompts,
  semantic staging and grouping. It prepares artifacts and proposals. It never
  owns workflow state, PRD moves, attempts, transitions or record-store commits.
- **Controller** (`plugins/autopilot/controller/`, AP 00018/00019, wired into
  skills by AP 00016): selection, tasks, attempts, transitions, custody,
  verification records. Until AP 00016 lands, every command that needs it
  refuses before it reads or writes workflow state.
- **OVCAQ/Tower** (other repos): cross-session scheduling, unattended loops,
  waves, dashboards. Never vendored here.

Today all 11 `SKILL.md` carry the same 742-byte "STOP - unavailable" gate
(`tests/autopilot/test_package.py:33-34`, `GATE_SIZE`/`GATE_SHA`), and the rest
of each file equals the pinned source bytes. This PRD replaces that whole-skill
refusal with a per-command capability header backed by one packaged contract,
`contracts/capabilities.json`, and adapts the procedure sections in place.

Existing pieces this lands on:

- `scripts/roles.py:111` `roster(policy, lane, facts)` already computes the
  full/fast-track/solo rosters from `contracts/review-policy-v1.json`
  (`full`: alice, blake, bob + conditional carl, eve; `fast-track`: alice,
  blake, eve, bob + conditional carl; `solo`: alice).
- `scripts/autopilot.py --controller-action NAME` already prints
  `{"schema_version":1,"ok":false,"error":"controller-required","operation":NAME}`
  and exits 3 (`autopilot.py:405-408`). That is the refusal the adapted skills
  call. `autopilot.py` itself is not changed.
- `scripts/review_stage.py:613` `stage_review(...)` writes per-reviewer prompts.
- `tools/autopilot/source-map.json` holds 417 behaviors and 431 regression
  cases with `delivery_prd: "00015"`.

## Module placement

New files (map rows per the rule at the end of this section):

| Path | Kind | Purpose |
|---|---|---|
| `plugins/autopilot/contracts/capabilities.json` | contract | per-command capability map |
| `plugins/autopilot/scripts/integrations.py` | helper | runner-result classes, lens routing with fallbacks, optional-integration table |
| `plugins/autopilot/scripts/reports.py` | helper | local plan artifact render/check, prompt-byte split and replan budget |
| `plugins/autopilot/skills/use-codex/scripts/codex-run.sh` | runner | port of source `skills/use-codex/scripts/codex-run.sh` (393 lines) plus the intake 00086 sandbox checks |
| `tools/autopilot/owner-classes.json` | maintainer data | owner class and command id for every 00015-owned behavior and regression |
| `tests/autopilot/test_procedures.py` | test | local_design_plan_artifacts, local_explicit_task_work, controller_entry_not_yet_wired, fast_track_dispatch_defects, no_plugin_supervisor, replan budget D1-D3 |
| `tests/autopilot/test_blind_inputs.py` | test | blind_input_exclusion |
| `tests/autopilot/test_review_rosters.py` | test | fast_track_roster, full and solo rosters |
| `tests/autopilot/test_integrations.py` | test | optional_integrations_absent, provider_runner_auth_expired |
| `tests/autopilot/test_inventory.py` | test | source_behavior_coverage |

Edited files:

- All 11 `plugins/autopilot/skills/*/SKILL.md` and the references the
  adaptation touches (listed per skill in `## Interfaces & contracts` §3).
- `plugins/autopilot/skills/work/references/subagent-dispatch.md`: apply
  `reviews/00012-post-pin-source-drift/subagent-dispatch-fix.patch`.
- `plugins/autopilot/skills/run-autopilot/references/recovery.md` (line 159),
  `plugins/autopilot/skills/plan-tasks/SKILL.md` (step 4.5, lines 157-196),
  `plugins/autopilot/skills/run-autopilot/references/state-schema.md` (line 206):
  D1-D3.
- `plugins/autopilot/skills/fast-track/SKILL.md`,
  `plugins/autopilot/skills/fast-track/references/lane-dispatch.md`: intake 00086.
- `plugins/autopilot/README.md`, `plugins/autopilot/CHANGELOG.md`.
- `tools/autopilot/source-pin.json`, `tools/autopilot/check-source.py`,
  `tools/autopilot/source-inventory.json`, `tools/autopilot/source-map.json`:
  repin and map rows.
- `tools/autopilot/update_helper_map.py`, `tools/autopilot/helper_map_successor.py`:
  a 00015 procedure receipt kind.
- `tools/autopilot/map_slice.py`: `relines` subcommand (§13).
- `docs/dev/project-management/autopilot/reports/00015-procedure-delivery-receipts.json`: new receipt.
- Tests whose frozen constants pin the old bytes (intended updates, each named
  in the task that changes the bytes): `tests/autopilot/test_package.py`,
  `tests/autopilot/test_resource_closure.py`,
  `tests/autopilot/test_helper_provenance_real.py`,
  `tests/autopilot/test_provenance.py`, `tests/autopilot/test_contract.py`.

Not changed: `plugins/autopilot/controller/**`, `scripts/autopilot.py`,
`scripts/roles.py`, `scripts/review_stage.py` and the other AP 00013 helpers,
`contracts/review-policy-v1.json`, any OVCAQ code.

Map rows: files inside `plugins/autopilot/` get an asset row plus an
`authored_file_owners` row; files under `tools/` and `tests/` get an
`authored_file_owners` row only (`test_package.py:305-312` requires asset
paths to be exactly the package files).

## Interfaces & contracts

### 1. Owner classes and capability availability

Owner class (behaviors, regressions): exactly one of
`local`, `controller-dependent`, `advanced-runtime`.

Command availability (capability map): exactly one of
`local`, `controller-required`, `ovcaq-required`, `unavailable`.

Fixed correspondence: `local` -> `local`; `controller-dependent` ->
`controller-required`; `advanced-runtime` -> `ovcaq-required`. `unavailable`
is for a command whose external runner is not shipped (no owner-class
equivalent; its behaviors stay `local` with the native fallback).

Derived class for rows NOT owned by 00015 (no per-row data needed):

| `owner_repository` / `delivery_prd` | class |
|---|---|
| `buvis/ovcaq` or `buvis/lantern`, any PRD | `advanced-runtime` |
| `buvis/agent-plugins`, `00016`, `00018`, `00019`, `00020`, `00021`, and the split PRDs of 00020 that own map rows: `00111`, `00114`, `00116` | `controller-dependent` |
| `buvis/agent-plugins`, `00002`, `00012`, `00013`, `00014` | `local` |

Rows with `delivery_prd: "00015"` take their class from
`tools/autopilot/owner-classes.json`.

### 2. `plugins/autopilot/contracts/capabilities.json`

```json
{
  "schema_version": 1,
  "commands": [
    {
      "id": "plan-tasks.plan",
      "skill": "plan-tasks",
      "availability": "local",
      "inputs": ["prd_path"],
      "writes": ["docs/dev/project-management/plans/<prd-stem>-tasks.md"],
      "mutates": [],
      "integrations": [],
      "fallback": null,
      "refusal": null
    }
  ]
}
```

Field rules (checked by `test_inventory.py` and `test_procedures.py`):

- `id`: `<skill>.<verb>`, unique, kebab-case parts.
- `skill`: one of the 11 skill directory names.
- `mutates`: subset of `["workflow_state", "task_queue", "attempts",
  "prd_lifecycle", "records", "schedule"]`. `local` and `unavailable` commands
  MUST have `mutates == []`.
- `writes`: artifact path patterns, relative to the project root. Never
  `docs/dev/project-management/autopilot/state.json`, never a path under
  `prds/`.
- `integrations`: subset of the ids in `integrations.OPTIONAL_INTEGRATIONS`.
- `refusal`: `null` for `local`; otherwise a string that starts with
  `controller-required: ` (availability `controller-required`),
  `ovcaq-required: ` (`ovcaq-required`) or `unavailable: ` (`unavailable`).
- `fallback`: `null`, or for `unavailable` the id of the command or native
  route that replaces it (string).

The full command list (all 11 skills, exactly these ids):

| id | availability | mutates |
|---|---|---|
| `design-solution.design` | local | - |
| `design-solution.design-rework` | local | - |
| `plan-tasks.plan` | local | - |
| `plan-tasks.persist-tasks` | controller-required | task_queue, workflow_state |
| `plan-tasks.replan` | controller-required | task_queue, workflow_state |
| `review-plan.review` | local | - |
| `work.task` | local | - |
| `work.queue` | controller-required | task_queue, attempts, workflow_state |
| `work.handoff` | controller-required | workflow_state |
| `review-work-completion.review` | local | - |
| `review-work-completion.certify` | controller-required | records, workflow_state, prd_lifecycle |
| `review-blindly.review` | local | - |
| `fast-track.card` | local | - |
| `fast-track.record` | controller-required | records, attempts |
| `run-autopilot.run` | controller-required | workflow_state, prd_lifecycle, task_queue |
| `run-autopilot.status` | controller-required | - |
| `run-autopilot.review-batch` | controller-required | records |
| `run-autopilot.loop` | ovcaq-required | schedule |
| `run-autopilot.wave` | ovcaq-required | schedule |
| `use-codex.run` | local | - |
| `use-codex.hook-doctor` | local | - |
| `use-sonnet.run` | unavailable | - (fallback `native-agent-same-model`) |
| `use-gemini.run` | unavailable | - (fallback `native-agent-same-model`) |

`run-autopilot.status` mutates nothing but reads controller state, so it is
controller-required. `use-codex.hook-doctor` runs
`scripts/autopilot.py --diagnose` (AP 00014); intake 00107's misread is out of
scope and stays in `intake/new/00107-*`.

### 3. Skill header (replaces the 742-byte gate)

Every `SKILL.md` body starts, right after the frontmatter, with exactly:

```markdown
## Portable entry point

Paths have three bases. Packaged files (helpers, contracts, references)
are relative to this skill's folder; resolve them to absolute paths before
you run them. Project artifacts this skill writes are relative to the
project root (`git rev-parse --show-toplevel`). Paths the caller gives you
(PRD, task file, card, review file) are used as given, relative to the
current directory. Command availability is declared in
`../../contracts/capabilities.json` (skill `<skill>`).

- `local`: run the command as written.
- `controller-required`: run
  `python3 <absolute path of ../../scripts/autopilot.py> --controller-action <command id>`,
  print its JSON line, and stop before you read or write any workflow state.
- `ovcaq-required`: print the command's `refusal` string and stop.
- `unavailable`: run the command's `fallback` instead and record the route.
```

(`<skill>` is the directory name, literal in each file. The bullet list is the
same in all 11 files.)

The header's first paragraph is the single statement of the three path bases;
`test_every_skill_has_the_portable_header` checks it byte for byte, and
`test_procedures.py::test_path_bases_from_a_subdirectory` resolves a
packaged helper, a `writes` pattern and a caller path from a project
subdirectory with a helper `reports.resolve_paths(skill_dir, cwd, kind, path)`
(`kind` in `packaged`, `artifact`, `caller`) and checks each base.

Section markers. There are no file-level markers. Every section (heading to
the next heading of the same or higher level) that holds a lifecycle token
carries, as its first body line, exactly one of:

```markdown
> Requires: `<command id>` (<availability>).
> Policy reference: `<command id>` (<availability>); not executable here.
```

The first form marks executable steps of that command; the second marks prose
(rationale, policy tables) that only describes it. In both, `<command id>`
exists in `capabilities.json`, its availability is not `local`, and the
parenthesized availability equals the contract's. A section that holds steps
of two commands is split into two sections. So `run-autopilot` sections about
the loop or waves name `run-autopilot.loop` / `run-autopilot.wave`
(ovcaq-required), and the rest name `run-autopilot.run`, `.status` or
`.review-batch` (controller-required); the table in §3 above is the
authority for which command each skill section belongs to.

Rule checked by `test_procedures.py::test_lifecycle_text_sits_only_in_marked_sections`:
scan every line of `plugins/autopilot/skills/**/*.md` after the frontmatter
block (the YAML between the first two `---` lines is out of scope; its
`compatibility:` value is rewritten by the adaptation task so it no longer
claims an unshipped environment or bundled helpers). A line that contains one
of `statectl`, `state.json`, `record_dispatch`, `task-add`, `task-done`,
`task-start`, `phase-done`, `record-store`, `_AUTOPILOT_LOOP`, `autoclaude`
must sit in a section carrying one of the two markers. No file is exempt.

Placeholder rule (AGENTS.md portable plugins): no `${CLAUDE_PLUGIN_ROOT}`,
`${CLAUDE_SKILL_DIR}` or `~/.claude/` path remains in any adapted file outside
a marked section, with exactly one allowlisted exception:
`~/.claude/workflows/review-fanout.workflow.js` in
`fast-track/SKILL.md` and `fast-track/references/lane-dispatch.md` (the
optional host-local consensus workflow probe, §8). The allowlist is a constant
in `test_procedures.py` (`HOST_PATH_ALLOWLIST = {(file, path)}`). Cross-skill
helpers are named `../<skill>/scripts/<file>`. A helper that is not shipped
(every `skills/*/scripts/` path except `use-codex/scripts/codex-run.sh`) only
appears in marked sections.

Lane and fresh-session entry for `review-work-completion.review`:

- Lane: explicit `--lane full|fast-track|solo` argument; when absent, the PRD
  frontmatter `lane:` value; when absent, `full`.
- Fresh session: the procedure's first step reads "Start only as the first
  skill of a new session. If this session already ran `work.task`,
  `fast-track.card` or `design-solution` for this PRD, stop and print
  `review-work-completion: start a fresh session for this review`." The
  handoff from the work session is files only: the PRD path, the diff range
  `<base>..HEAD` (the caller passes `--base <sha>`), and the task files or
  local plan. Nothing from the work session's conversation is passed.
- Solo lane: alice runs as the zero-context consensus pass (roster from
  `roles.roster`). The procedure then calls
  `integrations.solo_escalation(policy, signals)` (§4) with the signals it
  observed (`unnamed_path`, `security_diff`, `check_failed`,
  `critical_finding`, `high_unresolved`, `suite_red`, `review_failed`,
  `review_invalid`). On `escalate_full` it writes the line
  `escalation: escalate_full (<signal>, ...)` into the review file and stops
  with the message `solo review escalated: rerun with --lane full`; routing
  stays controller-owned, so the local run proposes and never switches lanes
  itself. On `retry_once` it re-runs alice once.

Per-skill local adaptation (the semantic content stays; only runtime
references change):

| Skill | Local command behavior |
|---|---|
| design-solution | Unchanged procedure. Dispatch 2/3 runs `../use-codex/scripts/codex-run.sh`; on `route_unavailable` (§5 rule) the existing Claude fallback runs (`dispatch <n>: codex unavailable, Claude fallback`). `await_reviewer_outputs.py` is replaced by a foreground wait on the output file with the same 570 s budget. |
| plan-tasks | `plan.local`: analyze, create, estimate, split, tier, dependencies, plan-expansion check run as written but the result is rendered by `reports.render_local_plan` into `plans/<prd-stem>-tasks.md`. Step 4.5 adds the byte pre-check (§6). Writing tasks into state is `plan-tasks.persist-tasks`. |
| review-plan | Unchanged; already local. Header only. |
| work | `work.task` takes one explicit task file or card path. It keeps isolated roles (Tess, Devon, Ivan, Pat, de-slop), test-first, adversarial and red checks, and runs the verification command, keeping its real output as evidence. It never selects the next task, never writes attempts or task status, never hands off. Pat's step-5.7 route: runner auth failure goes to the native `autopilot:pat` agent at the same model (§5). |
| review-work-completion | `review` writes the review file with all lenses of the lane (roster from `roles.roster`), Blake blind (§7), Bob doubt R1-R5, lane and fresh-session entry as below, solo escalation as below. It never certifies; `certify` is controller-required. |
| review-blindly | `review` local; prompt built only from PRD, rubric and allowed source files (§7). |
| fast-track | `card` local per intake 00086 (§8). Ledgers and `record_item.py` calls are `fast-track.record`. |
| run-autopilot | No local command. Loop, wave, session-loop and unattended sections are `run-autopilot.loop`/`.wave` (ovcaq-required); selection, phases, gates and recovery are `run-autopilot.run`; status and review-batch sections their own ids. Policy files other skills read (`doubt-review-rubric.md`, `decision-framework.md`, `model-ladder.md`, `lane-solo.md`, `lane-fast-track.md`, `design-rationale.md`) keep their prose and mark each lifecycle-token section with the `Policy reference:` form or `Requires:` form as it describes or prescribes steps. |
| use-codex | `run` local through the shipped runner. |
| use-sonnet, use-gemini | `run` unavailable; the header names the fallback: run the same role as a native agent at the same model and record the route. |

### 4. `plugins/autopilot/scripts/integrations.py`

Python 3.10 stdlib only (same floor as other `scripts/`). Public API:

```python
OPTIONAL_INTEGRATIONS: dict[str, str]
# id -> one-line fallback rule. Exactly these ids:
# "codex", "gemini", "sonnet-runner", "qwen", "engram", "catchup",
# "consensus-workflow", "notification"

RUNNER_OK = "ok"
RUNNER_ROUTE_UNAVAILABLE = "route_unavailable"
RUNNER_REFUSAL_SHAPE = "refusal_shape"
RUNNER_FAILED = "failed"

AUTH_FAILURE_MARKERS: tuple[str, ...] = (
    "Failed to authenticate",
    "OAuth session expired",
)
SANDBOX_FAILURE_MARKER = "sandbox_apply: Operation not permitted"

def classify_runner_result(exit_code: int, output: str) -> str:
    """exit 3 or 4 -> route_unavailable; a non-zero exit (other than 124)
    with an AUTH_FAILURE_MARKERS substring -> route_unavailable; exit 124 ->
    failed; exit 0 whose output names at least one
    R<n> verdict, every R<n> verdict is fail, and some line contains
    "cannot verify" (case-insensitive) -> refusal_shape; exit 0 otherwise -> ok;
    any other exit -> failed."""

def next_action(result: str, retries_left: int) -> dict:
    """Return {"action": ..., "spends_retry": bool}.
    route_unavailable -> {"action": "native_same_model", "spends_retry": False}
    refusal_shape, retries_left > 0 -> {"action": "retry_inlined", "spends_retry": True}
    failed, retries_left > 0 -> {"action": "retry", "spends_retry": True}
    refusal_shape or failed, retries_left == 0 -> {"action": "lane_failed", "spends_retry": False}
    ok -> {"action": "accept", "spends_retry": False}"""

def plan_lenses(policy: dict, lane: str, *, gemini_cli_available: bool,
                doubt_reviewer: str | None, implementor_provider: str,
                native_provider: str, models: dict[str, str],
                available: frozenset[str], profile_id: str = "source-parity") -> dict:
    """Build roles.ProfileFacts(gemini_cli_available, doubt_reviewer,
    implementor_codex_present=(implementor_provider == "openai")) and return
    {"lenses": [{"role": job, "route": "<integration id>" or "native",
                 "provider": "anthropic"|"openai"|"google",
                 "model": models[job], "fallback_used": bool}, ...],
     "diversity_gap": bool}
    with one lens per job of roles.roster(policy, policy["procedure"]["lanes"][lane], facts).
    `native_provider` is the provider of the host running the skill
    ("anthropic" on Claude Code, "openai" on Codex, "google" on Gemini).
    `models` maps every roster job to the model the procedure assigned it
    (KeyError naming the job when one is missing). A role whose preferred
    integration is not in `available` gets route "native", provider
    native_provider, the same model, and fallback_used True. Never omits a
    role. diversity_gap is True when
    policy["execution_profiles"][profile_id]["implementor_diversity_guard"] is
    true and every lens provider equals implementor_provider. Raises
    ValueError for an unknown lane, profile, implementor_provider or
    native_provider (allowed: "anthropic", "openai", "google")."""

def solo_escalation(policy: dict, signals: set[str]) -> dict:
    """Apply policy["procedure"]["lanes"]["solo"]["rework_policy"]["escalation_rules"]
    in their listed order. Return {"action": "escalate_full", "signals": [...]}
    when any matched rule's action is escalate_full (signals in rule order),
    else {"action": "retry_once", "signals": ["review_invalid"]} when
    review_invalid is present, else {"action": "none", "signals": []}.
    Unknown signal names raise ValueError."""
```

Preferred integration per role (constant `ROLE_INTEGRATION` in the module):
`bob` -> `codex` (provider `openai`), `carl` -> `gemini` (provider `google`),
`alice` -> `consensus-workflow` (provider `anthropic`), others -> `None`
(always native, provider `anthropic`).

Implementor-diversity guard (source parity): the implementor's provider feeds
`implementor_codex_present`, which adds Eve to the full roster exactly as
`review-policy-v1.json` predicates say. A fallback never removes that lens.
When fallbacks leave every reviewer on the implementor's provider
(`diversity_gap: true`), the procedure writes
`diversity: gap (implementor <provider>, reviewers <provider>)` into the
review file; it does not invent a provider and does not drop the review.

Recorded route string (written into a review file or attempt evidence by the
procedure text): `route: <role> <integration id|native> <model>`, for example
`route: pat native sonnet`.

### 5. Runner auth failure (provider_runner_auth_expired)

One rule for every runner dispatch in every skill (design-solution dispatch
2/3, fast-track codex and gemini lanes, work step 5.7 Pat, Tess/Devon/Ivan
runner routes, review-work-completion and review-blindly reviewer lanes):
classify the result with `integrations.classify_runner_result` and act on
`integrations.next_action`. On `route_unavailable` (exit 3, exit 4, or an
auth failure on any non-zero exit) run the same role as the host's native
agent (`autopilot:pat` for step 5.7; the existing Claude fallback reviewer in
design-solution; the existing `general-purpose` substitute in fast-track) with
the model that lens was assigned (`plan_lenses` row `model`), record
`route: <role> native <model>`, spend no retry, and never record
`review: failed:<cause>` for it. When the native host cannot run that model,
the lens is recorded `failed: model_unavailable` and the review is
incomplete; there is no silent downgrade. The texts in
`work/references/per-task-review.md`, `review-work-completion/references/retry-policy.md`,
`design-solution/SKILL.md` §4 and `fast-track/references/lane-dispatch.md`
name this rule instead of exit-code lists. Test
`test_integrations.py::test_exit_one_auth_failure_routes_native_without_retry`:
`classify_runner_result(1, "Failed to authenticate: OAuth session expired")`
then `next_action(..., retries_left=1)` gives `native_same_model` with
`spends_retry: False`, and `plan_lenses` keeps the assigned model on the
native row.

### 6. `plugins/autopilot/scripts/reports.py`

```python
PROMPT_CAP_BYTES = 50000
PROMPT_PLAN_BYTES = 45000
ESTIMATOR_OVERHEAD_TOKENS = 55000
MIN_CONTENT_TOKENS = 10000
REPLAN_BASE_TOKENS = 75000

def replan_budget(replan_count: int) -> int:
    """max(ESTIMATOR_OVERHEAD_TOKENS + MIN_CONTENT_TOKENS,
           REPLAN_BASE_TOKENS // 2 ** (replan_count - 1)) for replan_count >= 1.
    replan 1 -> 75000, replan 2 and later -> 65000. ValueError if < 1."""

def render_dispatch(fixed_text: str, files: dict[str, str], context_text: str) -> str:
    """The exact dispatch payload: fixed_text, then for each (abs_path, content)
    in insertion order the block f"FILE {abs_path}\n{content}", then
    context_text. Same wrapper as the source render (plans/00018-replan-3.md
    section 2)."""

def rendered_bytes(payload: str) -> int:
    """len(payload.encode("utf-8"))."""

def split_by_prompt_bytes(fixed_text: str, files: dict[str, str], context_text: str,
                          limit: int = PROMPT_PLAN_BYTES) -> list[list[str]]:
    """Greedy first-fit over `files` in insertion order. A group is accepted
    only when rendered_bytes(render_dispatch(fixed_text, group_files,
    context_text)) <= limit, measured on the real payload (wrappers included).
    Raises ValueError("fixed and context exceed the limit") when the payload
    with no files is over `limit`, and ValueError naming the path when one
    file alone cannot fit. Every returned group's payload is also asserted
    <= PROMPT_CAP_BYTES before return."""

def render_local_plan(prd_stem: str, tasks: list[dict]) -> str:
    """Markdown plan. Each task dict needs: name, description, files,
    blocked_by, estimated_tokens, model, tier_reason, plus optional
    rework_of, plan_expansion. Output keeps every field; header line
    `# Local task plan: <prd-stem>` and the line
    `Not persisted: run plan-tasks.persist-tasks with the controller to queue these tasks.`"""

def resolve_paths(skill_dir: Path, cwd: Path, kind: str, path: str) -> Path:
    """kind "packaged" -> (skill_dir / path).resolve();
    "artifact" -> (git toplevel of cwd / path) via `git -C cwd rev-parse --show-toplevel`;
    "caller" -> (cwd / path).resolve(). ValueError on any other kind."""

def check_local_plan(text: str) -> list[str]:
    """Return problems (empty list = valid): missing header, a task without
    model/tier_reason/estimated_tokens, or any 'state.json' mention."""
```

D1-D3 prose: `recovery.md:159` and `state-schema.md:206` replace the
`max(40000, int(75000 / (2 ** (replan_count - 1))))` schedule and the
"30K overhead" text with `reports.replan_budget` (floor 65000 = 55000 overhead
+ 10000 content) and add: "On `subagent_prompt_overrun`, re-split the task by
`reports.split_by_prompt_bytes` against 45000 bytes; do not only lower the
token budget." `plan-tasks/SKILL.md` step 4.5 adds the per-dispatch byte
pre-check with the same function before the token estimate.

### 7. Blind inputs (blind_input_exclusion)

`review_stage.stage_review` already builds Blake's prompt from the PRD, the
blind rubric, the output format and `BLIND_KINDS` references only
(`_plan`, `review_stage.py:269-278`). `review_stage.py` is NOT changed by this
PRD (it is an AP 00013 helper on the 00013 receipt chain). The test pins the
existing behavior:

`test_blind_inputs.py::test_blake_prompt_excludes_builder_narrative` passes a
distinct sentinel string in each of `design_text`, `context_text`,
`diff_text`, `prior_findings_text`, `settled_text`, `pack_text` and the task
rows, and asserts: no sentinel appears in Blake's returned prompt text; every
artifact path Blake's prompt names is one of the `BLIND_KINDS` artifacts; and
Alice's prompt still names the diff and context artifacts (so the test cannot
pass by staging nothing).

Read boundary for local runs. `_staged_files` (`review_stage.py:360-389`)
writes every artifact into one shared directory, so the local procedure does
not hand Blake that directory. New function in `reports.py`:

```python
def stage_blind_inputs(staged: dict, blind_root: Path) -> dict:
    """`staged` is the dict stage_review returned. Create `blind_root` (it must
    not exist and must not be inside the shared artifact root), copy into it
    only the artifact files Blake's prompt names (each must be a BLIND_KINDS
    artifact, else ValueError naming it), write Blake's prompt there with
    every artifact path rewritten to its copy, and return
    {"prompt": <path of rewritten prompt>, "files": [<copied paths>]}."""
```

`blind_root` is `docs/dev/tmp/<prd-stem>-blind-<cycle>/`; the shared root is
`docs/dev/tmp/<prd-stem>-review-<cycle>/`. The procedure dispatches Blake
with the read-by-reference prompt (§8 wording) pointing at the rewritten
prompt and names only `blind_root` as his staging directory. Blake still
reads the repository's code (source parity: he finds the implementation
himself); what he never receives is builder narrative (design, context,
diff, prior findings, settled text, pack, task table).

A host-enforced read deny on the shared root needs the AP 00014
`interception` capability, which no host has certified; the review file
records `blind_isolation: prompt-and-directory` so the boundary is visible,
and AP 00020 owns the controller-side isolation evidence.

Why this is source parity and not a gap that makes the blind lens
unavailable: the source Blake runs as an agentic Sonnet CLI with tools
auto-approved and reads the repository himself
(`plugins/autopilot/skills/review-blindly/SKILL.md:47`, "Sonnet runs
agentically via the CLI (`-a` auto-approves tools), so it finds and reads the
implementation itself"); the source never denied filesystem reads, and its
blindness is the exclusion of builder narrative from Blake's inputs
(design 00011:80, "blind reviewers receive PRD/rubric/allowed source, never
builder narrative"). The PRD scenario is named `blind_input_exclusion`. This
design keeps that guarantee and adds the separate blind root, which the
source did not have. Marking the blind route unavailable on every host would
drop a mandatory lens, which the PRD forbids ("do not remove required lenses
when tools are absent").

`test_blind_inputs.py::test_blind_root_holds_no_builder_narrative`: after
`stage_review` with sentinels and `stage_blind_inputs`, no file under
`blind_root` contains any sentinel, `blind_root` shares no path with the
shared root, every rewritten artifact path in Blake's prompt lies under
`blind_root`, and the shared root still holds the diff and context files for
Alice. A second case passes a `staged` dict whose Blake prompt names a diff
artifact and expects `ValueError`.

### 8. Fast-track (intake 00086)

- Consensus lane call in `fast-track/SKILL.md` and
  `fast-track/references/lane-dispatch.md`: `Workflow tool: name: review-fanout`
  with the same `args`. No `scriptPath` line remains. The on-disk check that
  sets `--workflow-available` stays (it is a `Requires:`-free local check of
  `~/.claude/workflows/review-fanout.workflow.js`, allowed by name as host
  provenance); when it is absent the existing Alice fallback runs.
- Every Task dispatch prompt is exactly:
  `Read <absolute path of the rendered file> in full, every line, before you do anything else. If one read does not return the whole file, read the next part until you have all of it. That file is your complete instructions. Follow it exactly.`
  The rule is stated once in `SKILL.md`; each dispatch line names its file.
  No line `prompt: the contents of` remains in either file.
- Codex lane: a codex review with `classify_runner_result(...) ==
  "refusal_shape"` goes to the one retry with the inlined prompt file, never to
  a Claude substitute. `route_unavailable` (§5 rule: exit 3, exit 4, or an
  auth failure on a non-zero exit) keeps the existing `general-purpose`
  substitute at the lens's assigned model and spends no retry.

### 9. `plugins/autopilot/skills/use-codex/scripts/codex-run.sh`

Port of the source script with these deltas only:

- Removed: lane marker (`_AUTOPILOT_LOOP`, `lanes/<pid>`, `_walk_up.py`)
  - it is OVCAQ behavior (`run-autopilot.loop`).
- Kept: all flags (`-m -a -y -s -d -f -o --emit-thread-id --resume-thread -h`),
  copilot backend fallback, nested-dispatch refusal (exit 3), exit 1 cases.
- Added sandbox preflight, in `run_codex`, before calling codex: when `-y` is
  not set, `uname -s` prints `Darwin`, and the prompt file does not contain
  the substring `INLINED BELOW`, run
  `"${AUTOPILOT_SANDBOX_EXEC:-/usr/bin/sandbox-exec}" -p "(version 1)(allow default)" /usr/bin/true`.
  On non-zero, print
  `ERROR: codex sandbox cannot start inside the parent Seatbelt sandbox (sandbox_apply: Operation not permitted)`
  to stderr and exit 3.
- Output capture in every mode: the child's stdout and stderr still go where
  they go today (`-o` tee, terminal, and on the
  `--emit-thread-id`/`--resume-thread` path the `--output-last-message` file
  and the JSON stream). In addition each stream is copied through
  `head -c 1048576` into a private temp file (`mktemp`, removed by an `EXIT`
  trap), so the retained capture is at most 1 MiB per stream whatever the
  child prints. The marker check reads only these capped captures and the
  `-o` file (which the caller already owns today).
- Deadline: the codex child runs under a watchdog. A background subshell
  sleeps `AUTOPILOT_CODEX_TIMEOUT` seconds (default 1800, integer > 0, else
  exit 1 with a usage error) and then sends `TERM` to the child, then `KILL`
  10 s later. A child killed by the watchdog makes the script exit 124 and
  print `ERROR: codex exceeded AUTOPILOT_CODEX_TIMEOUT` to stderr. The
  watchdog is killed in the `EXIT` trap. `integrations.classify_runner_result`
  treats 124 as `failed`.
- Added post-check: after codex exits 0, in every mode (with or without `-o`,
  plain or thread mode), if either capture file or the `-o` file contains
  `sandbox_apply: Operation not permitted`, print the same ERROR line and
  exit 4.
- `uname` and `codex` are resolved from `PATH`. The source's `mise env` PATH
  prepend runs only when `AUTOPILOT_NO_MISE` is unset; tests set
  `AUTOPILOT_NO_MISE=1` and put fakes first, so a real codex never runs in a
  test.

Exit codes: 0 success or help, 1 usage/prompt/CLI-missing, 3 nested refusal or
sandbox preflight failure, 4 sandbox failure seen in output, 124 watchdog
timeout, otherwise the codex exit code.

### 10. Owner classes file and coverage test

`tools/autopilot/owner-classes.json`:

```json
{
  "schema_version": 1,
  "behaviors": {"BEH-535": {"class": "controller-dependent", "command": "work.queue"}},
  "regressions": {"<source_regression_id>": {"class": "local", "command": "work.task"}}
}
```

Keys are exactly the 417 behavior ids and 431 regression ids with
`delivery_prd: "00015"` (counts after the repin are re-measured in task 1 and
written into the test as constants). `command` is an id from
`capabilities.json`.

Inventory types. In `source-inventory.json`, `expected_behavior_ids` (1381
before the repin) is exactly principal (42) + expanded (1034) +
configuration fields (302) + code-only (3); fields, defaults, failure rules
and options are behavior rows. So behavior coverage covers every field,
default and failure rule; assets and regressions are the other two types.

`test_inventory.py::test_inventory_reconciles_with_source` asserts, against
the independent `source-inventory.json`:

- map `behaviors` ids == inventory `expected_behavior_ids`, and the union of
  `principal_inventory_ids`, `expanded_inventory_ids`,
  `configuration_field_ids`, `code_only_ids` == `expected_behavior_ids`;
- map `regression_cases` ids == inventory `source_regression_ids`;
- map source asset ids == inventory `required_asset_ids`;
- every behavior row has exactly one acceptance case whose `case_id` equals
  `<repo name>-<delivery_prd>-<source_behavior_id>` (`<repo name>` is
  `owner_repository` after the `/`), and every regression row's
  `equivalent_target_scenario` equals
  `<repo name>-<delivery_prd>-regression-<source_regression_id>`. This is the
  existing convention (holds for all 1381 behaviors and 4950 regressions at
  `03cbea7`); the repin rows of §11 follow it, so a wrong but non-empty
  mapping fails.

`test_inventory.py::test_dropped_field_or_acceptance_fails`: on an in-memory
copy, deleting one configuration-field behavior row, blanking one row's
acceptance `case_id`, or replacing it with another row's valid `case_id`
makes the reconciliation function report that id.

`test_inventory.py::test_source_behavior_coverage` asserts:

1. Every behavior and regression row gets exactly one owner class (§1).
2. Every 00015 row's `command` exists in `capabilities.json`, and the class
   matches the command's availability by the §1 correspondence (`unavailable`
   commands take `local` rows).
3. Every command whose `mutates` is non-empty is not `local`
   ("lifecycle capabilities incorrectly advertised as local").
4. No 00015 row is unowned: a row missing from `owner-classes.json`, or an
   extra key there, fails with its id.

### 11. Repin (Phase 0)

Target `7e17947b29...` (full SHA read from the source repo at task time).
Changed source paths between `e960ef1c` and `7e17947b` (measured): `CHANGELOG.md`,
`dev/bin/release-checks`, source PRD 00371, `gather-context.sh`,
`test_gather_context_root.sh`, `cli/conftest.py`, `cli/loop_act.py`,
`cli/test_loop_act.py`, `cli/test_wave_assemble.py`, `cli/wave.py`,
`cli/wave_assemble.py`, `references/waves.md`.

- `source-inventory.json`: `source_commit`, blob shas of changed files, new
  source files per `inventory_basis`, and the rows the drift ledger plans
  (2 behaviors, 1 configuration field `environment:AUTOPILOT_WORKTREE_ROOT`,
  6 regression cases). New ids use the next free number in each id series.
- `source-map.json`: matching rows with the ledger's owners
  (`buvis/ovcaq` 00060/00061, `buvis/agent-plugins` 00016), `waves.md` asset
  re-copied from `7e17947b` and still `preserved`.
- `check-source.py` `PIN`, `source-pin.json`, and the hard-coded pin and
  inventory digest in `test_package.py:30`, `test_provenance.py:23-24`,
  `test_contract.py:229`, `test_helper_provenance_real.py:38-39` and the README
  pin text move together.
- The edit is a one-off: a scratch script under `docs/dev/tmp/` (not
  committed). The proof is `python3 tools/autopilot/check-source.py
  --source-root ~/git/src/github.com/buvis/claude-autopilot` exiting 0 at the
  new pin, plus the package tests.
- Then the drift ledger rows: apply `subagent-dispatch-fix.patch` (asset row
  `adapted`, reason "the pinned text names a phase the state schema rejects"),
  CHANGELOG `### Fixed` line "oversized dispatch recovery uses the valid
  `build` phase", and mark each ledger row landed in
  `reviews/00012-post-pin-source-drift.md`.

### 12. Delivery receipt and map refresh

- New validator in `helper_map_successor.py`:
  `validate_procedure_receipts(receipts: dict, host_receipts_ref: dict) -> list[str]`
  with `prd "00015"`, `supersedes` = `{artifact_id, artifact_sha256}` of
  `reports/00014-v2-host-delivery-receipts.json`, `package_revision`, and
  `paths` a list of concrete file paths (no globs). Path predicate
  `is_procedure_path(path)`: equal to one of
  `plugins/autopilot/README.md`, `plugins/autopilot/CHANGELOG.md`,
  `plugins/autopilot/contracts/capabilities.json`,
  `plugins/autopilot/scripts/integrations.py`,
  `plugins/autopilot/scripts/reports.py`, or starting with
  `plugins/autopilot/skills/`. Same shared checks as the other receipts
  (`schema_version 1`, `tasks[]` with `passed > 0`, `tests`, `command`,
  `real_host.status == "unavailable"`, `verify_listed_paths_match_revision`
  on its own `package_revision`).
- Chain order in `update_helper_map.py`: 00013 helper receipts -> 00018
  successor -> 00014 host -> 00015 procedure (last). Each earlier receipt's
  `verify_listed_paths_match_revision` call runs on its listed paths minus the
  paths any LATER receipt lists (generalizes today's
  `listed - host_listed` exemption at `update_helper_map.py:585` to the 00014
  host check too). A path listed again by 00015 takes its digest and evidence
  from the 00015 receipt.
- `update_helper_map.py` gains `--procedure-receipts` (default
  `docs/dev/project-management/autopilot/reports/00015-procedure-delivery-receipts.json`)
  and refreshes `destination_blob_sha256` and evidence for every path that
  receipt lists, including `SKILL.md` and `references/*` rows. It also
  registers new package assets for the listed paths that have no asset row
  (`capabilities.json`, `integrations.py`, `reports.py`,
  `use-codex/scripts/codex-run.sh` - the last one is added to the predicate as
  a `skills/` path) and their `authored_file_owners` rows with
  `delivery_prd "00015"`.
- `review_stage.py` and every other `HELPER_TARGETS` file stay on the 00013
  chain: this PRD does not change their bytes.
- Re-seal last: the receipt is minted after the final byte change, pinned to
  that commit; the map is regenerated with
  `python3 tools/autopilot/update_helper_map.py --map tools/autopilot/source-map.json`
  and `--check` must exit 0.

### 13. Test constant updates (intended)

- `test_package.py`: drop `GATE_SIZE`/`GATE_SHA` byte restore for adapted
  skills; assert instead that each `SKILL.md` body starts with the §3 header
  and that its asset row is `adapted` with a non-empty `section_plan`. Allow
  `adapted` reference rows when they carry a `section_plan` with a reason.
  New authored owner rows for `delivery_prd "00015"`. New CHANGELOG bullets.
- `test_resource_closure.py` and `resource_edges` (blocker fix: edges are
  matched by line today). `dependencies()` returns
  `(source_path, line, reference)` where `line` counts lines of the
  destination file with only the old gate stripped; adapted files shift every
  line. New rule:
  - Every edge keeps its frozen source identity
    `(source_path, source_line, reference)` unchanged (the 202 identities
    `test_package.py:364-368` requires, `tests/autopilot/frozen_edges.txt`,
    stay byte-identical).
  - Each edge whose source file is adapted gains `destination_line`: the
    1-based line in the destination file that holds `reference`, or `null`
    when adaptation removed the reference. A `null` edge gets
    `status: "adapted-out"` and must be covered by a `section_plan` entry of
    its asset row naming that reference in `reason`.
  - `closure_errors` indexes adapted-file edges by
    `(source_path, destination_line, reference)` and unadapted files by
    `(source_path, source_line, reference)`. `source_text()` strips the old
    gate only when the file still starts with it (unadapted files keep the
    old behavior), otherwise reads the file as is.
  - An `external-capability` edge with a non-null `destination_line` passes
    when that line sits in a section carrying either §3 marker form
    (`Requires:` or `Policy reference:`) whose command id exists in
    `capabilities.json` with the same, non-local availability; there are no
    file-level markers. Its `gate_entry_point` stays the skill's `SKILL.md`,
    and the "bad gate" check becomes "SKILL.md starts with the §3 header".
  - New edges: one per adapted `SKILL.md` for the header's
    `../../scripts/autopilot.py` reference, kind `packaged-resource`,
    status `resolved`, `destination_path`
    `plugins/autopilot/scripts/autopilot.py`; one per `../use-codex/scripts/codex-run.sh`
    reference, kind `packaged-resource`, status `resolved`. Their identity uses
    `source_line: null` and their `destination_line`. `capabilities.json`
    carries no script path, so it adds no edge.
  - `destination_line` values are computed by a helper added to
    `tools/autopilot/map_slice.py`:
    `map_slice.py relines --skill <name> [--map <source_line>=<destination_line|null> ...] [--write]`,
    run by each adaptation task for its own files, so the map and files never
    disagree at a task boundary. Matching per (source file, reference): when
    the number of frozen edges equals the number of destination occurrences,
    the k-th edge by `source_line` maps to the k-th occurrence by line;
    otherwise the pair is ambiguous and `relines` exits 2 listing each
    ambiguous edge, unless every such edge has an explicit `--map` entry.
    `--map` entries are validated (the destination line must hold the
    reference; `null` only when the reference count dropped). Test
    `test_resource_closure.py::test_relines_rejects_ambiguous_duplicates`:
    a reference twice in the source, once in the destination -> exit 2 without
    `--map`, correct mapping with it.
  - `test_dependency_mutations` builds its fixture from the §3 header instead
    of the old gate bytes.
- `test_helper_provenance_real.py`: re-pin `FROZEN` (the `resource_edges`
  digest changes; `behaviors`, `regression_cases` change only by the repin
  rows), `OTHER_ASSETS_SHA`, `REFRESHED_STABLE` to the new map;
  `assert_refreshed_evidence` (`:390-405`) learns the 00015 link for paths the
  00015 receipt lists. The 11 `Historical source body` README sections stay;
  the README gains one `## Skill command capabilities` section listing every
  command id with its availability, and only the gating sentence at
  `README.md:3` and the pin text change.

## Data flow

1. A user invokes a skill. The host loads `SKILL.md`; the header points at
   `capabilities.json`.
2. Local command: the procedure reads explicit inputs (PRD path, task file,
   card, review file), dispatches isolated roles, and writes artifacts
   (design doc, `plans/<prd-stem>-tasks.md`, review file, commits of the
   user's own task). Runner results pass through
   `integrations.classify_runner_result` -> `next_action`; lens routes come
   from `integrations.plan_lenses`.
3. `controller-required` command: the procedure runs
   `scripts/autopilot.py --controller-action <id>`, which prints the
   `controller-required` JSON and exits 3; the skill stops. No state file is
   opened. `ovcaq-required`: the skill prints the command's `refusal` string
   and stops. `unavailable`: the skill runs the command's `fallback` (the
   native agent at the same model) and records `route: <role> native <model>`.
4. Maintainer flow: repin -> owner classes -> adaptations -> tests ->
   receipt -> map regeneration (`update_helper_map.py`) -> `--check`.

## Reuse inventory

- `scripts/roles.py:111` `roster(policy, lane, facts)` and `ProfileFacts`
  (`:80`): rosters for `plan_lenses` and the roster tests.
- `scripts/autopilot.py:405-408` `--controller-action NAME`: the refusal for
  every non-local command.
- `scripts/review_stage.py:613` `stage_review` and `_plan` (`:269-278`):
  blind prompt staging, unchanged; `reports.stage_blind_inputs` consumes its
  return value.
- `scripts/rework_groups.py:102` `group(findings)`: semantic rework grouping,
  used unchanged by review-work-completion text.
- `scripts/custody.py` (`upsert_entry`, `marker_entry`, `refresh_hold_prd`,
  `migration_records`): custody classification stays here; persistence is
  `review-work-completion.certify`.
- `scripts/verification.py:459` `run_verification`: the "actual verification
  evidence" of `work.task`.
- `contracts/review-policy-v1.json` `procedure.lanes`: roster source of truth.
- `tools/autopilot/update_helper_map.py`, `helper_map_successor.py`: receipt
  chain, extended not replaced.
- `tools/autopilot/map_slice.py` (`show`, `update --snapshot --replacement`):
  edits to `assets` and `resource_edges`.
- `tools/autopilot/check-source.py`: repin audit.
- Source `skills/use-codex/scripts/codex-run.sh` at `7e17947b` (identical to
  `e960ef1c`): the runner port base.
- `reviews/00012-post-pin-source-drift/subagent-dispatch-fix.patch`.
- Searched and absent: a repin/inventory regeneration tool (rg `source_commit`
  writers in `tools/`: only readers), a capability map (rg `capabilities.json`,
  `availability`), an `owner_class` field (rg `owner_class|advanced-runtime`
  in `tools/` and `tests/`: none), a ported sonnet or gemini runner (no
  `skills/*/scripts/`).

## Alternatives considered

1. **Smallest diff: keep the whole-skill gate, add only the PRD's four named
   fixes (D1-D3, 00086, drift patch) and the tests.** Leaves every skill
   refusing, so `local_design_plan_artifacts` and `local_explicit_task_work`
   cannot pass. Rejected: fails the PRD's core capability.
2. **Per-skill local/controller split without a contract file; each
   `SKILL.md` lists its commands in prose.** Smaller (no JSON, no owner-classes
   file), but `source_behavior_coverage` then has to parse prose, and AP 00016
   (which edits the same files and `capabilities.json`, its PRD lines 49-56)
   would have no stable seam. Rejected.
3. **Chosen: one packaged `capabilities.json`, a fixed header per skill,
   section markers, owner classes in a maintainer file.** Extra size buys a
   machine-checked capability map, a single refusal path, and a seam AP 00016
   flips command by command (`controller-required` -> `local` with controller).

Owner classes as a new field on each `source-map.json` behavior row was
considered and rejected: it rewrites all 1381 rows and their frozen digest for
data only 848 rows need, while the separate file is checked against the map.

## Risks & edge cases

- **Scale.** 417 behaviors and ~578 external-capability edges. Mitigation:
  tasks split by skill; each task adapts its skill's files and updates only
  their asset rows and edges; the receipt and map regeneration happen once at
  the end.
- **Frozen digests churn.** Every byte change breaks `FROZEN` /
  `OTHER_ASSETS_SHA`. Intended; the re-pin of those constants is done once in
  the re-seal task, and earlier tasks run the package tests with those nodes
  expected red (listed by node id in each task), never weakened.
- **Prose tests can be gamed** (marker added without real adaptation). The
  marker rule only bounds where lifecycle text may sit; semantic preservation
  is the completion review's job (Alice/Blake/Bob), and `section_plan` reasons
  record each adapted section.
- **codex-run.sh is bash**, outside the Python-only hook rule (it is a runner,
  not a hook). Test on Darwin and Linux CI: the preflight only runs when
  `uname -s` is `Darwin`, and tests fake `uname`.
- **`~/.claude/workflows/review-fanout.workflow.js`** stays host-local
  (intake 00086 open question 1). The fast-track skill keeps it optional with
  the Alice fallback; no lens is lost.
- **Repin moves `waves.md`** (7 lines changed, contrary to the ledger's
  2026-11-01 "byte-identical" note): re-copy it and keep it `preserved`.
- **Next changes boxed in:** (a) AP 00016 flips `controller-required`
  commands to local-with-controller; the `availability` enum and the single
  refusal call make that a data change. (b) AP 00017 profile evidence reads
  owner classes; behaviors stay `planned` here for the standalone/managed
  profiles (no real host). (c) Intake 00106 (`cards_from_prd.py` drops fenced
  code) and 00107 (hook doctor) need ports this PRD does not ship; they stay in
  `intake/new/`.
- **No rollback beyond git**: all changes are files in this repo; revert the
  branch. No state, schema migration or publication.

## Test strategy outline

Command: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q`
and `python3 scripts/validate.py`.

| Scenario | Test |
|---|---|
| source_behavior_coverage | `test_inventory.py::test_inventory_reconciles_with_source`, `::test_dropped_field_or_acceptance_fails`, `::test_source_behavior_coverage` (§10) and `::test_unowned_rows_are_named` |
| local_design_plan_artifacts | `test_procedures.py`: `render_local_plan`/`check_local_plan` keep rework, expansion and tier fields; `plan-tasks.plan` writes no state path; plan-tasks SKILL text routes persistence to `plan-tasks.persist-tasks` |
| replan D1-D3 | `test_procedures.py`: a rendered dispatch over 50000 bytes (real `render_dispatch` payload with `FILE` wrappers, multi-byte UTF-8 content) splits so every group's measured payload is <= 45000; oversized fixed+context and a single unfittable file each raise; `replan_budget(n) - 55000 >= 10000` for n in 1..6; recovery/state-schema text no longer holds `max(40000` |
| local_explicit_task_work | `test_procedures.py`: `work.task` mutates nothing; work SKILL lifecycle text only in marked sections; verification uses `run_verification` evidence |
| controller_entry_not_yet_wired | `test_procedures.py`, one case per availability class: (a) every `controller-required` id: `autopilot.py --controller-action <id>` exits 3, its parsed JSON equals `{"schema_version": 1, "ok": false, "error": "controller-required", "operation": <id>}`, and a seeded temp `state.json` is byte-unchanged with no new file; (b) every `ovcaq-required` id has a `refusal` starting `ovcaq-required: ` and no section marker names it with `controller-required`; (c) every `unavailable` id has a non-null `fallback`; (d) every marker id in the skills exists in `capabilities.json` with the same availability, and every non-local id is named by at least one marker in its own skill |
| blind_input_exclusion | `test_blind_inputs.py::test_blake_prompt_excludes_builder_narrative`, `::test_blind_root_holds_no_builder_narrative`, `::test_blind_root_refuses_non_blind_artifact` (§7) |
| fast_track_roster | `test_review_rosters.py`: `roles.roster` for each lane and each predicate combination equals the expected lists; `plan_lenses` never drops a role when every integration is absent; implementor `openai` adds eve to full; implementor `anthropic` with no integrations yields `diversity_gap: true`; `solo_escalation` returns `escalate_full` for each escalate signal, `retry_once` for `review_invalid` alone, and raises on an unknown signal |
| fast_track_dispatch_defects | `test_procedures.py`: (1) no `scriptPath` and one `name: review-fanout` in both files; (2) no `prompt: the contents of` and the read-by-reference sentence present once in SKILL.md; (3) `codex-run.sh` with `AUTOPILOT_NO_MISE=1`, fake `uname` (Darwin), fake sandbox exec exiting 71 -> exit 3 and fake codex never called; fake codex exit 0 printing the marker to stdout -> exit 4 both with and without `-o`; fake codex exit 0 printing the marker to stderr in `--emit-thread-id` mode -> exit 4; `-y` or the `INLINED BELOW` marker skips the preflight; fake `uname` printing `Linux` skips it; (4) lane text routes `refusal_shape` to the inlined retry and `classify_runner_result` agrees on a sample all-R-failed "cannot verify" output |
| optional_integrations_absent | `test_integrations.py`: every id in `OPTIONAL_INTEGRATIONS` has a fallback; with `available=frozenset()` all mandatory roles remain |
| provider_runner_auth_expired | `test_integrations.py`: `classify_runner_result(1, "Failed to authenticate: OAuth session expired ...") == "route_unavailable"` and `next_action` spends no retry; per-task-review text names the native `autopilot:pat` route |
| no_plugin_supervisor | `test_procedures.py`: no packaged script spawns `claude -p` in a loop or writes `state.json`; no command with `mutates: ["schedule"]` is anything but `ovcaq-required` |
| header and markers | `test_procedures.py::test_every_skill_has_the_portable_header`, `::test_lifecycle_text_sits_only_in_marked_sections`, `::test_no_host_placeholders_outside_marked_sections` (with `HOST_PATH_ALLOWLIST`) |
| local completion review entry | `test_procedures.py::test_completion_review_requires_fresh_session_and_lane`: review-work-completion SKILL text holds the fresh-session first step, the `--lane` resolution order and the `--base` handoff |

Every new test is watched failing once before its implementation lands.

## Review log

Dispatch 1 (claude) fixed blockers: closure edges matched by line (§13
`destination_line` rule); receipt chain order and exemptions (§12);
per-reviewer staged dirs do not exist (§7 now pins existing Blake prompt,
`review_stage.py` unchanged, shared-dir gap deferred to AP 00020); one header
text sent ovcaq-required and unavailable commands to a controller-required
refusal (§3 header split by availability).

Open non-blockers (dispatch 1, recorded, not fixed):
- NB1 §3 marker rule scans frontmatter `compatibility:` lines (7 SKILL.md say "Requires Bob personal Claude/autoclaude environment") and 26 lifecycle-token hits in the six exempt run-autopilot references (lane-solo.md:36-75 statectl steps); rationale prose would need markers.
- NB2 §8 allows `~/.claude/workflows/review-fanout.workflow.js` while §3 forbids `~/.claude/` outside marked sections; needs an explicit allowlist.
- NB3 §4 auth markers checked on any exit can misroute an exit-0 review that quotes the marker; PRD 00104:57 also records "OAuth token revoked".
- NB4 `use-codex.hook-doctor` maps to `--diagnose` (doctor.py host diagnostic), not source `codex_hook_doctor.py check|repair`; `repair` has no id.
- NB5 codex-run.sh port: source prepends `mise env` PATH, so real codex can beat test fakes; the `--emit-thread-id`/`--resume-thread` path does not tee stderr into `-o`, so the exit-4 post-check misses it.
- NB6 use-sonnet/use-gemini frontmatter `compatibility:` still claims bundled helper scripts.
- NB7 replan floor 65000 leaves 10000 content tokens; replan-3 measured 20000 allowance (task 7d 69146); D2 suggests no token cut for this trigger.
- NB8 controller_entry_not_yet_wired as specified is near-tautological (autopilot.py ignores the id); add marker/capabilities cross-check; compare parsed JSON (output uses default `json.dumps` separators).
Questions (dispatch 1):
- Q1 resolved: README source bodies are kept (§13).
- Q2 resolved: receipt paths are concrete files (§12).
- Q3 resolved: header tells the agent to resolve paths against the skill folder (§3).
- Q4 Is solo review local, and where are the solo `escalation_rules` (security_diff, unnamed_path) applied? `plan_lenses` returns roles only.

dispatch 1 (claude): cardinal-sin 0, blocker 4, non-blocker 9, question 4

Dispatch 2 (codex, gpt-6.2-sol, read-only sandbox started) fixed blockers:
file-level markers conflicted with ovcaq-required loop/wave (§3: section
markers only, two forms, no exempt files); marker and placeholder rules
rejected the prescribed files (§3: frontmatter out of scope, `Policy
reference:` form, `HOST_PATH_ALLOWLIST`; closes dispatch-1 NB1, NB2, NB6);
blind reviewer could open the shared root (§7: `reports.stage_blind_inputs`
blind root, `blind_isolation: prompt-and-directory` recorded, host deny left
to the uncertified AP 00014 interception capability); solo escalation had no
contract (§4 `solo_escalation`, §3 propose-and-stop; closes Q4); no
fresh-session entry for local completion review (§3 entry step and file
handoff); split contract did not measure the rendered payload (§6
`render_dispatch`/`rendered_bytes`); runner output check missed modes (§9
capture in every mode, `AUTOPILOT_NO_MISE`; closes dispatch-1 NB5); inventory
coverage omitted fields and acceptance mapping (§10 reconciliation with the
independent inventory); implementor-diversity guard absent (§4
`plan_lenses` provider and `diversity_gap`).

Open non-blockers (dispatch 2, recorded, not fixed):
- NB9 `OPTIONAL_INTEGRATIONS` fallback texts are not named per id, so `optional_integrations_absent` can pass with wrong Qwen, engram, catchup or notification behavior; name each source fallback and test its outcome.
Questions (dispatch 2):
- Q5 resolved: path bases for packaged resources, project artifacts and caller paths are stated (§3).
- Q6 How does `map_slice.py relines` map a reference that occurs more than once in a file when one occurrence moves or is removed?

dispatch 2 (codex): cardinal-sin 0, blocker 9, non-blocker 1, question 2

Dispatch 3 (codex verification, gpt-6.2-sol; its shell tools failed at
sandbox startup, so it reviewed the inlined text only and could not verify
repository symbols, frozen counts or source parity). It confirmed the
dispatch-2 fixes for §3 refusals, frontmatter scope, host-path exception,
fresh-session handoff, solo escalation, roster retention, rendered-byte
measurement, blind prompt allowlist, fast-track invocation, zero-exit sandbox
checks, inventory ID reconciliation and receipt order. New findings and their
disposition (fixed after dispatch 3; no fourth dispatch exists under the
3-dispatch ceiling, so these fixes are author-verified only and the planning
and completion reviews must re-check them):
- cardinal sin, unbounded runner capture: fixed (§9: 1 MiB cap per stream via `head -c`, `AUTOPILOT_CODEX_TIMEOUT` watchdog, exit 124).
- blocker, closure rejected `Policy reference:` markers: fixed (§13 accepts both forms, checks id and availability, no file-level markers).
- blocker, `relines` duplicate occurrences (was Q6): fixed (§13 count-equal ordinal match, else exit 2 unless explicit `--map`; test added).
- blocker, header path base wrong for artifacts and caller paths: fixed (§3 header states three bases; `reports.resolve_paths`; subdirectory test).
- blocker, runner fallbacks disagreed on trigger and model: fixed (§5 single rule for every dispatch; `plan_lenses` carries `models` and `native_provider`; `failed: model_unavailable`, no downgrade; exit-1 auth test).
- blocker, new rows lacked acceptance linkage: fixed (§10 exact case-id convention, verified on all 1381 behaviors and 4950 regressions; wrong-but-valid id test).
- blocker, Blake can still read the shared root: rejected with evidence (§7: source Blake reads the repo agentically, source blindness is input exclusion per design 00011:80; the blind root plus recorded `blind_isolation: prompt-and-directory` exceeds source; a host read deny needs the uncertified AP 00014 interception capability, owned with isolation evidence by AP 00020).

dispatch 3 (codex): cardinal-sin 1, blocker 6, non-blocker 0, question 0
