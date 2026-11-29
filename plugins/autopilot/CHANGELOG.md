# Changelog

## [Unreleased]

### Changed

- **autopilot**: The Gemini host adapter now runs Gemini models through the Copilot CLI (`copilot --model gemini-4-neon`) because the native Gemini CLI is discontinued. Host id `gemini` is unchanged.

### Fixed

- **autopilot**: Report the exact invalid PRD name consistently in scope commands and scope writes before changing the scope file.
- **autopilot**: Allow scope commands with an explicit project root when the current directory is unavailable.
- **autopilot**: Apply each checkout's PRD scope before eligibility checks, refuse ambiguous unscoped worktrees, and report the active scope with each selection.
- **autopilot**: Keep scope comments and error line numbers tied to physical LF newlines, preserve lone carriage returns, reject dangling scope-file symlinks, and replace a scope-file symlink without changing its target.
- **autopilot**: Bash guards no longer treat a commit message, search pattern or test filter that names `push` as a push, allow the extensionless meta keepers `upstream-cursor` and `ecc-cursor`, and refuse a redirect write onto a bare `prds/<stage>` path. A Gemini job's `-p` prompt now carries the runnable `--bind-job` command. `--resolve-roles` blocks an implementor whose host bundle does not intercept a required duty.

### Added

- **autopilot**: Add `scope show`, `scope add`, and `scope remove` controller commands to inspect and update each checkout's PRD scope without loading workflow state.
- **autopilot**: Add per-worktree PRD scope files with atomic updates and exact candidate filtering. Unscoped linked worktrees resume a sole WIP PRD and do not pull backlog work.
- **autopilot**: Implement the controller's `workflow.lifecycle.v1`, `workflow.tasks.v1`, `workflow.policy.v1` and `workflow.jobs.v1` capabilities: PRD entry, phase handoff, stall, park, defer and completion with recoverable bucket moves; task replace, start, finish and attempt tracking; lane routing and policy binding; and deterministic job plans, exclusive job claims and recorded exit facts. The controller never launches processes, and exit facts never replace review acceptance. No host execution or certification is claimed.
- **autopilot**: Add host adapters that read each host's real native session variable, with `--probe-host`, `--record-session` and the `--run-guard` guard duties, which always pass `seam=None`, so every stateful duty refuses there. No host execution or certification is claimed.
- **autopilot**: Add `--request-job`, `--bind-job` and `--close-child` for job requests, child session bindings and in-session child closes, refusing with `missing_native_session` when no native host session is present. No host execution or certification is claimed.
- **autopilot**: Add generated Claude and Codex hook assets that call `--hook`; they are not activated (each registration declares `activated: false`).
- **autopilot**: Add `--resolve-roles` role resolution against each adapter's implemented capabilities and the read-only `--diagnose` doctor.
- **autopilot**: Document the per-client unavailable duties: Codex's `delegation` and `post_handoff` are not applicable, Gemini has every duty blocked (`no_package_local_registration_surface`), and every stateful duty refuses in a bound session until the controller seam lands (AP 00016). No host is certified.
- **autopilot**: Add the committed controller contract bundle `contracts/controller-v1.json`, its deterministic exporter with `--check` (which refuses symlinked or oversized inputs and a symlinked bundle path), and the README pin of its SHA-256 and installed controller argv.
- **autopilot**: Add explicit AP00018 successor delivery receipts to the helper map generator. A successor supersedes the exact AP00013 receipts without rewriting them and certifies only the README, CHANGELOG and controller assets it lists, bound to its package revision and the current file bytes, and registers a listed controller asset that has no map row yet. A successor file that is not a valid JSON object, including `null`, is refused. No host execution or certification is claimed.
- **autopilot**: Document the controller's Python 3.12 floor, commands, implemented operations, private store, receipt capacity, the manual sealed-workflow exit, and bounded-orphan recovery. No host execution or certification is claimed.
- **autopilot**: Add static host adapters for Claude, Codex and Gemini with a declared-capability contract and generated compatibility bundles. A declared capability is one the adapter implements, so the contract and the bundles are identical on every machine; auth presence appears only in per-run probe evidence, never in a committed artifact. Claude declares identity, delegation, isolation and interception; Codex declares identity, isolation and interception. Gemini declares identity and isolation. Capability status is a static observation (binary on PATH plus auth presence), never a live invocation. No host execution or certification is claimed.
- Add stdlib-only, read-only dirty-tree checks and verify log-sink refusal with a descriptor-pinned sink opener, keeping the pinned semantics.
- Add the advisory local AP00012 review evidence checker that validates policy invariants, closed wire shapes, and every semantic defect against an independent expected context, without certifying host execution.
- Add stdlib-only session helpers that read consolidated review findings, strip finding-line leads, and group findings into rework tasks with the pinned semantics.
- **autopilot**: add packaged review staging helper (review_stage)
- Add a stdlib-only review-close helper that prepares task and decision proposals from validated review evidence.
- Add stdlib-only cap-check and custody proposal helpers.
- Add a stateless optional catchup probe for gh and engram.
- Add a bounded verification runner and artifact reuse check.
- Add versioned local facade operations for review staging, grouping, evidence checks, close proposals, catchup probes and verification, with a controller-required refusal.
- Add helper provenance (`helper_dispositions`) to the source map, which keeps controller-owned functions controller-only and reassigns no regression owner, plus a README section on the local helper operations and their limits.
- Add the bounded public controller CLI with private workflow bootstrap, authenticated exact replay, read-only snapshots, installed contract metadata, and durable matching-request credential-intent recovery.
- Add read-only explicit project-root resolution with descriptor-based private path and fixed artifact alias checks.
- Add the locked, atomic controller state store with fsynced state/backup publication, exact failure repair, revision checks, artifact alias guards, directory binding, and security-identical offline restore.

- Add the versioned controller state schema with bounded JSON decoding and isolated state creation and validation.
- Add read-only local PRD prerequisite diagnostics based on completed PRD filenames.
- Add the local contract-capabilities and canonical policy-export facade, with packaged-policy digest and integer-domain checks and a delegating maintainer exporter.
- Add the explicit pinned-source provenance audit for source files, asset sections, behavior anchors, and regression identities and digests.
- Add 55 self-contained golden review evidence fixtures and alternate policy binding, covering complete lane rosters, fallback and retry histories, stale bindings, input isolation, attribution, artifacts, and rubric verdicts. No host execution or certification is claimed.
- Add the draft 2020-12 review evidence schema and expected-context definition, with closed wire shapes and conditional validation. No host execution or certification is claimed.
- Add gated review policy foundation data with pinned source bindings and test-only dependencies. No host execution or certification is claimed.
- Add the gated package README with preserved historical source sections, current local facade usage, delivery receipts, and a dedicated Python 3.12 integration CI job. No host execution or certification is claimed.

### Changed

- **autopilot**: relax the published controller schema so `owner.recover` accepts a non-empty `reconciled_job_ids` array, which the runtime already refused as rejected evidence rather than as an invalid request. `contracts/controller/workflow-v1.json` drops `maxItems: 0` from `recover_payload.reconciled_job_ids`, the `recover-nonempty-jobs` fixture now expects a valid request, and `contracts/controller-v1.json` carries the regenerated schema and fixture digests, so a pinned bundle must be re-pinned.

### Fixed

- **autopilot**: Role resolution reads capability and duty requirements from the host contract. Doctor refuses capability evidence when every recorded invocation failed.
- **autopilot**: Send the Gemini job request in the Copilot prompt and retain the pinned `gemini-4-neon` model.
- **autopilot**: Recognize wrapped and redirected Git pushes in the custody guard. Doctor reports missing capabilities when probe evidence is malformed.

- **autopilot**: `--verify` works on a project root tracked by a bare repository with a separate work tree (`~/.claude` under `~/.buvis`). Pass `--git-dir` and `--work-tree` together; untracked files in that work tree no longer refuse the record as `dirty-tree`, and edits to tracked files still do. Before, every such run failed with `unsafe-artifact-path`, or with `dirty-tree` when the git context came from the environment.
- **autopilot**: scope controller jobs to one PRD and harden saga admission. A PRD's jobs are cleared when it is stalled, parked, completed or replaced, so the next PRD plans its own jobs. A derived job no longer depends on a completed task that has no job row; an aborted dependency still blocks planning. A stall, park, defer or completion refuses with `revision_conflict` when another commit lands between admission and staging. A stall, park or defer that crashed before its ledger append resumes on retry of the same request instead of conflicting.
- **autopilot**: align the published controller contract with the runtime validator it drifted from. `workflow.batch`, `workflow.work` and `workflow.recovery` now declare their real object shapes instead of `null`, the persisted `workflow.pause` key is declared, `workflow.tasks` and `workflow.jobs` validate each row instead of accepting any array under a length cap, a caller job spec requires its `source_digest`, `resource_digest` and `permitted_operations` keys while a stored row keeps them optional, and `job.next` is declared in the request envelope with a closed empty payload. A state the controller writes no longer violates its own published schema.
- **autopilot**: stop the codex hook asset from naming the Claude-only `${CLAUDE_PLUGIN_ROOT}` (each adapter now declares `PLUGIN_ROOT_EXPR`), and make the host probe take the recorded session id from a real `--record-session` run instead of its echoed prompt, check gemini invocation outcomes before session ids, report `delegation`, and separate `resource_escape` from `preparation_failed`.
- **autopilot**: stop the helper-map generator's successor check from failing open. Verification is skipped only when the git probe fails for a directory outside every repository, decided from the file system (`GIT_DIR` and `GIT_WORK_TREE` unset, no `.git` entry at or above it), never from git's wording. Every other probe failure, a probe that answers anything but `true` (such as a bare repository), an absent `git` executable, an unresolvable `package_revision` and an unreadable listed path are each refused with git's own message, read in the C locale, and an unresolvable revision is no longer reported as stale bytes. Every listed path is compared byte for byte.
- **autopilot**: stop the helper-map generator from writing a source-map row that contradicts itself. A row the successor receipt certifies no longer keeps acceptance statuses or prose claiming its delivery evidence is planned, pending or on hold, and keeps every authored sentence of its reason that makes no such claim, while a row the receipt does not list is left untouched.
- **autopilot**: apply the retained-staging budget on the two controller publishing paths that still bypassed it, so a `workflow.open` against existing state and a bootstrap reconciliation of a pending credential intent both refuse with `recovery_required` under orphan pressure instead of publishing a revision.
- **autopilot**: enforce the frozen request binding rule in the controller parser, so a request whose `workflow_id` is null is accepted only as a `workflow.open` at revision 0 with no actor or lease epoch, a bound request requires both, and a request carrying a `job_id` is refused as `wrong_binding` before admission.
- **autopilot**: retry the controller state-lock open on a transient missing-file error, so a legitimate concurrent initializer loses the compare-and-set cleanly instead of surfacing an I/O failure, with the symlink, hard-link and regular-file guards applied on every attempt.
- **autopilot**: record the refused non-empty reconciliation evidence rule in the frozen controller fixtures, and correct the controller provenance document, which denied that a runtime had been extracted or certified and left eleven mapped runtime checks without a target test.
- **autopilot**: bound retained controller staging, rollback, intent and state-publication temporaries to 64 files and 16777216 bytes, refusing a mutation with `recovery_required` before staging when either limit would be exceeded or a retained artifact is unsafe or unreadable. A path that stages new credential bytes counts them together with the retained files; a path that stages nothing counts the retained files alone, so a pending intent plus over-budget orphans also refuses its own reconciliation. The state store no longer deletes crash-orphaned publication temporaries.
- **autopilot**: finish interrupted owner credential cleanup after state publication, while rejecting missing precommit evidence and corrupt remaining files.
- **autopilot**: report the current durable revision when snapshots refuse pending credential intents, without reconciling them.
- **autopilot**: rotate owner leases and operator credentials recoverably, retaining exact receipt replay without restoring retired mutation authority.
- **autopilot**: restore transaction publication guard checks at every durability boundary, preserving exact state and backup rollback when evidence changes.
- **autopilot**: `--verify` accepts a relative `--project-root` again and judges it exactly as its absolute spelling, instead of refusing every output path it resolves with `unsafe-artifact-path`.
- **autopilot**: `--verify` proves both its log sink and its result-artifact sink openable before it spawns the child and judges each sink by the file it actually opened; when the spawn fails, an existing log and result artifact stay byte-identical and a log this run created is removed; it reports a sink open, write or close failure as its own controlled error with the child killed, stops the child's leftover processes when a sink fails late, and removes only a leaf it created; `--export-policy --out` refuses a reader-less FIFO instead of hanging and refuses up front where `O_NOFOLLOW` is missing; the log sink judges containment before it reads a Git pointer.
- **autopilot**: `--verify` removes only the result artifact that its own failed run created; a file that took the artifact's name during the run, a leaf that became a directory, or a parent that became a symlink is left untouched and never replaces the run's own reported failure.
- **autopilot**: after a failed result-artifact write or close, `--verify` empties (or makes unparseable) the written file wherever it was moved, and reports in its reason when even that fails. A write that failed before it began leaves an existing artifact's earlier record in place.
- **autopilot**: `--verify` and the log-sink check judge an output path by its components after the leading spelling of the project root: any symlink below the root (including one that leaves the project and returns, or one to the root itself) or a `..` component below the root is refused with `unsafe-artifact-path`, whichever way the root is spelled; a symlinked ancestor of the root stays allowed.
- **autopilot**: `--verify` and the log-sink check no longer read a nested repository's Git pointer.
- **autopilot**: review staging refuses a destination whose Git check cannot answer, refuses a reviewer whose grant omits the PRD instead of inlining an empty one, and fills the shared context file with granted input kinds only.
- **autopilot**: review staging accepts a clean destination outside any repository under a non-English Git locale, writes no context content when no reviewer reads the shared context, and reports a missing PRD grant in the standard refusal shape.
- **autopilot**: session helpers refuse hardlinked policy outputs, case aliases of verification inputs and worktree Git pointers, and external Git metadata staging roots; failed process starts preserve outputs and return a controlled report.
- **autopilot**: staged context obeys every input-kind grant, tail sweeps accept selected finding subsets while preserving attribution checks, and attempt validation uses memory bounded by the submitted history.
- **autopilot**: `--verify` log-sink validation opens no file it refuses by location and refuses a path under a not-yet-created directory of a nested repository; review-close refuses a row whose issue differs from the review table and rejects malformed carry snapshot tasks.
- **autopilot**: review staging given a subdirectory as `project_root` writes its artifacts under the repo root, not a stray `docs/dev/tmp/` tree in that subdirectory.
- **autopilot**: malformed `--group-findings`, `--prepare-close` and `--stage-review` request values exit 2 as usage errors instead of crashing.
- **autopilot**: review staging and `--export-policy` refuse live workflow state in any spelling case, and staging applies the tracked-file, live-state and symlink checks to artifact roots outside the project.
- **autopilot**: a staged reviewer prompt omits the diff, pack and history its manifest does not list.
- **autopilot**: a staged reviewer prompt reaches pack findings and settled history only through a per-job context file that its manifest allows.
- **autopilot**: `--verify` refuses a log or artifact path that is an argv input file, and a modified store file named by a tracked product symlink makes the artifact non-reusable.
- **autopilot**: review staging refuses a destination with its standard controlled refusal, instead of a traceback, when the git-dir check times out or git cannot start.
