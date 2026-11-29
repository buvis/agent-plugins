# Autopilot worktree PRD scope design

## Architecture fit
Selection remains controller-owned. Add worktree-local scope before eligibility evaluation, without changing the installed workflow driver or AP00014. The operator owns local scope files. Rollback is removal or restoration of that file; no workflow state migration occurs.

## Module placement
Add controller/autopilot_state/scope.py and tests/autopilot/test_controller_scope.py. Edit lifecycle.py and controller/main.py, existing lifecycle assertions, plugin README and CHANGELOG. Refresh controller contract, README digest, a new AP00085 successor receipt and source-map with existing tools. Preserve historical receipts.

## Interfaces & contracts
### Capability: Worktree scope

#### Feature: Scope file
- **Description**: A per-worktree list of the PRDs that worktree may run, kept out of git history.
- **Inputs**: The project root.
- **Outputs**: `frozenset[str]` of PRD basenames, or `None` when the file is absent.
- **Behavior**:
  - Path: the output of `git rev-parse --git-path autopilot-scope`, run in the project root. In a linked worktree that is `<common-dir>/worktrees/<name>/autopilot-scope`; in the main checkout it is `.git/autopilot-scope`. Git never tracks it, and each worktree has its own.
  - Format: UTF-8 text, one PRD basename per line (`00005-runway-lanes-housekeeping-v1.md`, a herdr-app PRD; link-ok: example). Surrounding whitespace is stripped. Empty lines and lines starting with `#` are ignored.
  - A line that is not a basename matching `^[0-9]{5}-[A-Za-z0-9._-]+\.md$` makes the whole file invalid. Reading it raises `ScopeError` naming the path and the 1-based line number: `autopilot scope file <path> line <n> is not a PRD file name: <line>`.
  - An existing file with no entries is a valid empty scope, so selection finds nothing and reports drained.
  - Other tools may write this file directly. herdr-app Runway will write it when it opens a lane. The format above is the public contract.

#### Feature: Scoped selection
- **Description**: Selection honours the scope, and refuses to guess in an unscoped linked worktree.
- **Inputs**: `wip/` and `backlog/` names, the scope (`frozenset[str] | None`), and `linked` (true when `git rev-parse --git-dir` differs from `git rev-parse --git-common-dir`).
- **Integration point**: `lifecycle.select_eligible(project_root)` from PRD 00019 (design `designs/00019-autopilot-controller-lifecycle-v1-design.md`, "Candidate selection"). It returns `{"prd", "source", "skipped"}` with `source` in `wip | backlog | drained`, moves no file and writes no state. This PRD calls `filter_candidates` inside it, after listing `wip/` and `backlog/` and before the wip-first rule, so an out-of-scope backlog PRD never runs its `eligibility:` command and never appears in `skipped`.
- **Outputs**: the `select_eligible` result plus `scope`, or a raised `ScopeRefusal`.
- **Behavior**:
  - Scope present (main checkout or linked worktree): keep only the `wip/` and `backlog/` names that are in the scope, then apply the unchanged wip-first, lowest-number rule. Scope entries that match no file in `wip/` or `backlog/` (for example a PRD already in `done/`) are ignored. No scoped candidate means `drained`.
  - Scope absent, main checkout: preserve the selected PRD, source and skipped values. Add the field `scope: null` to the result.
  - Scope absent, linked worktree:
    - `wip/` holds two or more selectable PRDs: refuse with `ScopeRefusal` and the message `worktree <root> has <n> PRDs in wip/ and no autopilot scope; run: autopilot scope add <basename>`.
    - `wip/` holds exactly one: select it. This keeps today's behaviour for a worktree that has only its own PRD.
    - `wip/` is empty: report `drained`. Never pull from `backlog/` in an unscoped linked worktree, or that worktree would start the lowest backlog PRD, which is the same defect.
  - A refusal starts nothing: `select_eligible` raises `ScopeRefusal` before any eligibility command runs, no PRD moves and no state is written. How a host loop reports the refusal is host wiring (PRD 00016) and out of scope here.
  - The `eligibility:` gate still runs only on the backlog candidate that survives the scope filter.
  - The selection result carries `scope`: the sorted list of scope entries, or `null` when no file exists, so every host and status view can show the active scope.

#### Feature: Scope command
- **Description**: One command to read and edit the scope file, so nobody needs to know the git path.
- **Inputs**: `scope show`, `scope add <basename>...`, `scope remove <basename>...`, run in the project root.
- **Outputs**: one JSON line on stdout, `{"path": <scope file path>, "scope": [<sorted basenames>] | null}`, and exit 0. Invalid input prints the error on stderr and exits 2.
- **Behavior**: `add` creates the file when absent, rejects a basename that fails the format rule above, and adds each name once. `remove` drops names, and keeps the file even when it becomes empty (an empty scope stays a deliberate "nothing to run"). `show` never creates the file. Writes replace the file atomically (write a sibling temp file, then `os.replace`). `add` does not require the PRD to exist yet, because a lane may scope a PRD before it moves into `wip/`.

### Module: Scope
- **Maps to capability**: Worktree scope
- **Responsibility**: Locate, parse and write the scope file; apply the scope and the refusal rule to selection candidates.
- **Location**: `plugins/autopilot/controller/autopilot_state/scope.py`
- **Exports**:
  - `scope_path(root: Path) -> Path` - the `git rev-parse --git-path autopilot-scope` result, made absolute against `root`
  - `is_linked_worktree(root: Path) -> bool` - `--git-dir` differs from `--git-common-dir` after both are resolved
  - `read_scope(root: Path) -> frozenset[str] | None` - parse per the format; raises `ScopeError`
  - `write_scope(root: Path, names: Iterable[str]) -> Path` - atomic write, sorted, one name per line
  - `filter_candidates(wip, backlog, scope, linked) -> tuple[list[str], list[str]]` - apply the scope, or raise `ScopeRefusal` per the rule
  - `ScopeError`, `ScopeRefusal` - exception classes
New symbols: `plugins/autopilot/controller/autopilot_state/scope.py`, `scope_path`, `is_linked_worktree`, `read_scope`, `write_scope`, `filter_candidates`, `ScopeError`, `ScopeRefusal`, `tests/autopilot/test_controller_scope.py`, `test_scoped_worktree_picks_only_scoped_prd`, `test_scope_with_two_prds_runs_lowest_scoped_first`, `test_main_checkout_selection_unchanged`, `test_main_checkout_honours_scope`, `test_unscoped_worktree_refuses_two_wip`, `test_unscoped_worktree_single_wip_selected`, `test_unscoped_worktree_never_pulls_backlog`, `test_scope_entry_in_done_is_ignored`, `test_empty_scope_file_drains`, `test_scope_file_invalid_line_errors`, `test_scope_file_is_per_worktree`, `test_scope_command_add_remove_show`

### Module: Lifecycle selection
- **Maps to capability**: Worktree scope
- **Responsibility**: Inside `select_eligible`, call `filter_candidates` before the existing wip-first rule and the eligibility gate, and add `scope` to its result.
- **Location**: `plugins/autopilot/controller/autopilot_state/lifecycle.py` (created by PRD 00019)
Existing selection entry point: `select_eligible`.

### Module: Controller CLI
- **Maps to capability**: Worktree scope
- **Responsibility**: The `scope show|add|remove` subcommand.
- **Location**: `plugins/autopilot/controller/main.py`


The basename/comment grammar is scope format v1 and remains backward compatible. Any incompatible successor must use a different git-path filename and an explicit migration that retains v1 readers during migration. No version marker is added to v1.

CLI retains required --json and gains scope show|add|remove with --project-root (default current directory) and positional basenames for add/remove. Scope handling prints the specified JSON directly, errors to stderr with exit 2, without protocol.execute or StateStore initialization. A missing scope remove writes an empty scope. Validate all requested names before any write. ScopeError wraps git, decoding and file errors; fail closed on git inspection failure. Resolve git paths against root before comparing. filter_candidates receives selectable candidates; lifecycle attaches root to ScopeRefusal's exact message, since the pure filter signature has no root argument.

## Data flow
Read regular names, apply lifecycle.selectable, read scope and linked status, filter candidates, then execute the existing wip-first eligibility loop. Every return adds scope as sorted entries or None. Command reads scope, validates all additions/removals, computes a new set, writes using a sibling tempfile and os.replace. Always clean an unpublished temp on failure. No selection writes or moves.

## Reuse inventory
Searches scope/filter/select and rev-parse/git-path/replace/mkstemp found no existing worktree scope helper. Reuse lifecycle.selectable and select for candidate ordering, _regular_names for regular-file boundaries, evaluate for backlog checks. Reuse main.Parser and emit for CLI JSON. files.py uses atomic replacement but is lifecycle-specific; use standard-library tempfile and os.replace locally. No new dependency is needed. Git documentation confirms --git-path and worktree-specific private paths: https://git-scm.com/docs/git-rev-parse and https://github.com/git/git/blob/master/Documentation/git-worktree.adoc.

## Alternatives considered
Recommended: one scope module plus narrow lifecycle/CLI wiring. This is the smallest diff that centralizes the public file format and pure filter; the cost is a few git subprocess calls.
Inline all behavior into lifecycle/main reduces one file but duplicates validation and hides the reusable contract.
Use branch/frontmatter claims would avoid a scope file but cannot represent several PRDs safely and leaves stale committed ownership; the user rejected both.

## Risks & edge cases
Missing is distinct from empty. Invalid UTF-8, unreadable files and failed git commands must fail closed. Out-of-scope eligibility never runs. Relative git paths must resolve against root. Real worktree fixtures prove isolation. Non-git lifecycle fixtures need temporary git initialization, not a production fallback. Concurrent scope read-modify-write is last-writer-wins; atomic replacement prevents partial reads, and the operator/Runway owns write coordination. Future host refusal presentation, Runway scope writing and richer status views remain separate work and can consume the same scope contract. No schema migration or new public protocol operation is added.

## Test strategy outline
Use temporary real git repositories and git worktree add. Cover all named PRD scenarios, basename validation including traversal and control characters, comments/whitespace/duplicates, atomic writes, invalid input without mutation, missing versus empty, refusal before eligibility, unchanged legacy fields, and per-worktree scope isolation. Run each task's acceptance, then full autopilot suite and repository validator after final evidence refresh. Keep package provenance tests enabled.

## Review log
dispatch 1 (claude): cardinal-sin 0, blocker 0, non-blocker 1, question 0
Host adaptation: native Codex gpt-6.1-sol/high, isolated /root/design_review. Checked scope-before-eligibility and missing/empty semantics correct. Non-blocker: retain PRD refusal text but document complete controller invocation with --json beside examples.
dispatch 2: codex unavailable, Claude fallback
Host role swap: use-sonnet external review emitted only tool-call markup; no findings. Native gpt-6.1-sol/high isolated fallback /root/design_review_fallback returned one cardinal sin: missing public format version strategy. Fixed by declaring stable v1 grammar and distinct filename plus explicit migration for an incompatible successor. Three checked-correct notes confirm filtering, absence semantics and write ownership.
dispatch 2 (claude-fallback): cardinal-sin 1, blocker 0, non-blocker 0, question 0
dispatch 3: codex unavailable, Claude fallback
Native isolated gpt-6.1-sol/high /root/design_verify: no findings. Section-anchored checks confirm stable version strategy, filter-before-eligibility, missing/empty and error semantics, and atomic-write ownership.
dispatch 3 (claude-fallback): cardinal-sin 0, blocker 0, non-blocker 0, question 0
