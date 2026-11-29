# Review Context

## Completed Tasks

| ID | Task | Status | Commit | Description | Shared with |
|----|------|--------|--------|-------------|-------------|
| 1 | Create worktree scope parsing and filtering | completed |  | Create worktree scope parsing and filtering  Location: plugins/autopilot/controller/autopilot_state/scope.py, tests/autopilot/test_controller_scope.py  Reuse: lifecycle.selectable, select, _regular_names, evaluate; main.Parser/emit; existing exporters and successor receipt patterns.  Premise: `plugins/autopilot/controller/autopilot_state/lifecycle.py` exists (PRD 00019); if it does not, stop and report.  Contract (verbatim): ### Capability: Worktree scope  #### Feature: Scope file - **Description**: A per-worktree list of the PRDs that worktree may run, kept out of git history. - **Inputs**: The project root. - **Outputs**: `frozenset[str]` of PRD basenames, or `None` when the file is absent. - **Behavior**:   - Path: the output of `git rev-parse --git-path autopilot-scope`, run in the project root. In a linked worktree that is `<common-dir>/worktrees/<name>/autopilot-scope`; in the main checkout it is `.git/autopilot-scope`. Git never tracks it, and each worktree has its own.   - Format: UTF-8 text, one PRD basename per line (`00005-runway-lanes-housekeeping-v1.md`, a herdr-app PRD; link-ok: example). Surrounding whitespace is stripped. Empty lines and lines starting with `#` are ignored.   - A line that is not a basename matching `^[0-9]{5}-[A-Za-z0-9._-]+\.md$` makes the whole file invalid. Reading it raises `ScopeError` naming the path and the 1-based line number: `autopilot scope file <path> line <n> is not a PRD file name: <line>`.   - An existing file with no entries is a valid empty scope, so selection finds nothing and reports drained.   - Other tools may write this file directly. herdr-app Runway will write it when it opens a lane. The format above is the public contract.  #### Feature: Scoped selection - **Description**: Selection honours the scope, and refuses to guess in an unscoped linked worktree. - **Inputs**: `wip/` and `backlog/` names, the scope (`frozenset[str] \| None`), and `linked` (true when `git rev-parse --git-dir` differs from `git rev-parse --git-common-dir`). - **Integration point**: `lifecycle.select_eligible(project_root)` from PRD 00019 (design `designs/00019-autopilot-controller-lifecycle-v1-design.md`, "Candidate selection"). It returns `{"prd", "source", "skipped"}` with `source` in `wip \| backlog \| drained`, moves no file and writes no state. This PRD calls `filter_candidates` inside it, after listing `wip/` and `backlog/` and before the wip-first rule, so an out-of-scope backlog PRD never runs its `eligibility:` command and never appears in `skipped`. - **Outputs**: the `select_eligible` result plus `scope`, or a raised `ScopeRefusal`. - **Behavior**:   - Scope present (main checkout or linked worktree): keep only the `wip/` and `backlog/` names that are in the scope, then apply the unchanged wip-first, lowest-number rule. Scope entries that match no file in `wip/` or `backlog/` (for example a PRD already in `done/`) are ignored. No scoped candidate means `drained`.   - Scope absent, main checkout: preserve the selected PRD, source and skipped values. Add the field `scope: null` to the result.   - Scope absent, linked worktree:     - `wip/` holds two or more selectable PRDs: refuse with `ScopeRefusal` and the message `worktree <root> has <n> PRDs in wip/ and no autopilot scope; run: autopilot scope add <basename>`.     - `wip/` holds exactly one: select it. This keeps today's behaviour for a worktree that has only its own PRD.     - `wip/` is empty: report `drained`. Never pull from `backlog/` in an unscoped linked worktree, or that worktree would start the lowest backlog PRD, which is the same defect.   - A refusal starts nothing: `select_eligible` raises `ScopeRefusal` before any eligibility command runs, no PRD moves and no state is written. How a host loop reports the refusal is host wiring (PRD 00016) and out of scope here.   - The `eligibility:` gate still runs only on the backlog candidate that survives the scope filter.   - The selection result carries `scope`: the sorted list of scope entries, or `null` when no file exists, so every host and status view can show the active scope.  #### Feature: Scope command - **Description**: One command to read and edit the scope file, so nobody needs to know the git path. - **Inputs**: `scope show`, `scope add <basename>...`, `scope remove <basename>...`, run in the project root. - **Outputs**: one JSON line on stdout, `{"path": <scope file path>, "scope": [<sorted basenames>] \| null}`, and exit 0. Invalid input prints the error on stderr and exits 2. - **Behavior**: `add` creates the file when absent, rejects a basename that fails the format rule above, and adds each name once. `remove` drops names, and keeps the file even when it becomes empty (an empty scope stays a deliberate "nothing to run"). `show` never creates the file. Writes replace the file atomically (write a sibling temp file, then `os.replace`). `add` does not require the PRD to exist yet, because a lane may scope a PRD before it moves into `wip/`.  ### Module: Scope - **Maps to capability**: Worktree scope - **Responsibility**: Locate, parse and write the scope file; apply the scope and the refusal rule to selection candidates. - **Location**: `plugins/autopilot/controller/autopilot_state/scope.py` - **Exports**:   - `scope_path(root: Path) -> Path` - the `git rev-parse --git-path autopilot-scope` result, made absolute against `root`   - `is_linked_worktree(root: Path) -> bool` - `--git-dir` differs from `--git-common-dir` after both are resolved   - `read_scope(root: Path) -> frozenset[str] \| None` - parse per the format; raises `ScopeError`   - `write_scope(root: Path, names: Iterable[str]) -> Path` - atomic write, sorted, one name per line   - `filter_candidates(wip, backlog, scope, linked) -> tuple[list[str], list[str]]` - apply the scope, or raise `ScopeRefusal` per the rule   - `ScopeError`, `ScopeRefusal` - exception classes New symbols: `plugins/autopilot/controller/autopilot_state/scope.py`, `scope_path`, `is_linked_worktree`, `read_scope`, `write_scope`, `filter_candidates`, `ScopeError`, `ScopeRefusal`, `tests/autopilot/test_controller_scope.py`, `test_scoped_worktree_picks_only_scoped_prd`, `test_scope_with_two_prds_runs_lowest_scoped_first`, `test_main_checkout_selection_unchanged`, `test_main_checkout_honours_scope`, `test_unscoped_worktree_refuses_two_wip`, `test_unscoped_worktree_single_wip_selected`, `test_unscoped_worktree_never_pulls_backlog`, `test_scope_entry_in_done_is_ignored`, `test_empty_scope_file_drains`, `test_scope_file_invalid_line_errors`, `test_scope_file_is_per_worktree`, `test_scope_command_add_remove_show`  ### Module: Lifecycle selection - **Maps to capability**: Worktree scope - **Responsibility**: Inside `select_eligible`, call `filter_candidates` before the existing wip-first rule and the eligibility gate, and add `scope` to its result. - **Location**: `plugins/autopilot/controller/autopilot_state/lifecycle.py` (created by PRD 00019) Existing selection entry point: `select_eligible`.  ### Module: Controller CLI - **Maps to capability**: Worktree scope - **Responsibility**: The `scope show\|add\|remove` subcommand. - **Location**: `plugins/autopilot/controller/main.py`   The basename/comment grammar is scope format v1 and remains backward compatible. Any incompatible successor must use a different git-path filename and an explicit migration that retains v1 readers during migration. No version marker is added to v1.  CLI retains required --json and gains scope show\|add\|remove with --project-root (default current directory) and positional basenames for add/remove. Scope handling prints the specified JSON directly, errors to stderr with exit 2, without protocol.execute or StateStore initialization. A missing scope remove writes an empty scope. Validate all requested names before any write. ScopeError wraps git, decoding and file errors; fail closed on git inspection failure. Resolve git paths against root before comparing. filter_candidates receives selectable candidates; lifecycle attaches root to ScopeRefusal's exact message, since the pure filter signature has no root argument.   Details: Implement only scope file and pure filter behavior. Tess writes scope_file and test_filter tests only. Selection and command tests belong to later tasks.  Acceptance criteria: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_controller_scope.py -k "scope_file or filter"` passes.  Verify: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_controller_scope.py -k "scope_file or filter"` passes. |  |
| 2 | Filter lifecycle selection by worktree scope | completed |  | Filter lifecycle selection by worktree scope  Location: plugins/autopilot/controller/autopilot_state/lifecycle.py, tests/autopilot/test_controller_scope.py, tests/autopilot/test_controller_lifecycle.py  Reuse: lifecycle.selectable, select, _regular_names, evaluate; main.Parser/emit; existing exporters and successor receipt patterns.  Contract (verbatim): ### Capability: Worktree scope  #### Feature: Scope file - **Description**: A per-worktree list of the PRDs that worktree may run, kept out of git history. - **Inputs**: The project root. - **Outputs**: `frozenset[str]` of PRD basenames, or `None` when the file is absent. - **Behavior**:   - Path: the output of `git rev-parse --git-path autopilot-scope`, run in the project root. In a linked worktree that is `<common-dir>/worktrees/<name>/autopilot-scope`; in the main checkout it is `.git/autopilot-scope`. Git never tracks it, and each worktree has its own.   - Format: UTF-8 text, one PRD basename per line (`00005-runway-lanes-housekeeping-v1.md`, a herdr-app PRD; link-ok: example). Surrounding whitespace is stripped. Empty lines and lines starting with `#` are ignored.   - A line that is not a basename matching `^[0-9]{5}-[A-Za-z0-9._-]+\.md$` makes the whole file invalid. Reading it raises `ScopeError` naming the path and the 1-based line number: `autopilot scope file <path> line <n> is not a PRD file name: <line>`.   - An existing file with no entries is a valid empty scope, so selection finds nothing and reports drained.   - Other tools may write this file directly. herdr-app Runway will write it when it opens a lane. The format above is the public contract.  #### Feature: Scoped selection - **Description**: Selection honours the scope, and refuses to guess in an unscoped linked worktree. - **Inputs**: `wip/` and `backlog/` names, the scope (`frozenset[str] \| None`), and `linked` (true when `git rev-parse --git-dir` differs from `git rev-parse --git-common-dir`). - **Integration point**: `lifecycle.select_eligible(project_root)` from PRD 00019 (design `designs/00019-autopilot-controller-lifecycle-v1-design.md`, "Candidate selection"). It returns `{"prd", "source", "skipped"}` with `source` in `wip \| backlog \| drained`, moves no file and writes no state. This PRD calls `filter_candidates` inside it, after listing `wip/` and `backlog/` and before the wip-first rule, so an out-of-scope backlog PRD never runs its `eligibility:` command and never appears in `skipped`. - **Outputs**: the `select_eligible` result plus `scope`, or a raised `ScopeRefusal`. - **Behavior**:   - Scope present (main checkout or linked worktree): keep only the `wip/` and `backlog/` names that are in the scope, then apply the unchanged wip-first, lowest-number rule. Scope entries that match no file in `wip/` or `backlog/` (for example a PRD already in `done/`) are ignored. No scoped candidate means `drained`.   - Scope absent, main checkout: preserve the selected PRD, source and skipped values. Add the field `scope: null` to the result.   - Scope absent, linked worktree:     - `wip/` holds two or more selectable PRDs: refuse with `ScopeRefusal` and the message `worktree <root> has <n> PRDs in wip/ and no autopilot scope; run: autopilot scope add <basename>`.     - `wip/` holds exactly one: select it. This keeps today's behaviour for a worktree that has only its own PRD.     - `wip/` is empty: report `drained`. Never pull from `backlog/` in an unscoped linked worktree, or that worktree would start the lowest backlog PRD, which is the same defect.   - A refusal starts nothing: `select_eligible` raises `ScopeRefusal` before any eligibility command runs, no PRD moves and no state is written. How a host loop reports the refusal is host wiring (PRD 00016) and out of scope here.   - The `eligibility:` gate still runs only on the backlog candidate that survives the scope filter.   - The selection result carries `scope`: the sorted list of scope entries, or `null` when no file exists, so every host and status view can show the active scope.  #### Feature: Scope command - **Description**: One command to read and edit the scope file, so nobody needs to know the git path. - **Inputs**: `scope show`, `scope add <basename>...`, `scope remove <basename>...`, run in the project root. - **Outputs**: one JSON line on stdout, `{"path": <scope file path>, "scope": [<sorted basenames>] \| null}`, and exit 0. Invalid input prints the error on stderr and exits 2. - **Behavior**: `add` creates the file when absent, rejects a basename that fails the format rule above, and adds each name once. `remove` drops names, and keeps the file even when it becomes empty (an empty scope stays a deliberate "nothing to run"). `show` never creates the file. Writes replace the file atomically (write a sibling temp file, then `os.replace`). `add` does not require the PRD to exist yet, because a lane may scope a PRD before it moves into `wip/`.  ### Module: Scope - **Maps to capability**: Worktree scope - **Responsibility**: Locate, parse and write the scope file; apply the scope and the refusal rule to selection candidates. - **Location**: `plugins/autopilot/controller/autopilot_state/scope.py` - **Exports**:   - `scope_path(root: Path) -> Path` - the `git rev-parse --git-path autopilot-scope` result, made absolute against `root`   - `is_linked_worktree(root: Path) -> bool` - `--git-dir` differs from `--git-common-dir` after both are resolved   - `read_scope(root: Path) -> frozenset[str] \| None` - parse per the format; raises `ScopeError`   - `write_scope(root: Path, names: Iterable[str]) -> Path` - atomic write, sorted, one name per line   - `filter_candidates(wip, backlog, scope, linked) -> tuple[list[str], list[str]]` - apply the scope, or raise `ScopeRefusal` per the rule   - `ScopeError`, `ScopeRefusal` - exception classes New symbols: `plugins/autopilot/controller/autopilot_state/scope.py`, `scope_path`, `is_linked_worktree`, `read_scope`, `write_scope`, `filter_candidates`, `ScopeError`, `ScopeRefusal`, `tests/autopilot/test_controller_scope.py`, `test_scoped_worktree_picks_only_scoped_prd`, `test_scope_with_two_prds_runs_lowest_scoped_first`, `test_main_checkout_selection_unchanged`, `test_main_checkout_honours_scope`, `test_unscoped_worktree_refuses_two_wip`, `test_unscoped_worktree_single_wip_selected`, `test_unscoped_worktree_never_pulls_backlog`, `test_scope_entry_in_done_is_ignored`, `test_empty_scope_file_drains`, `test_scope_file_invalid_line_errors`, `test_scope_file_is_per_worktree`, `test_scope_command_add_remove_show`  ### Module: Lifecycle selection - **Maps to capability**: Worktree scope - **Responsibility**: Inside `select_eligible`, call `filter_candidates` before the existing wip-first rule and the eligibility gate, and add `scope` to its result. - **Location**: `plugins/autopilot/controller/autopilot_state/lifecycle.py` (created by PRD 00019) Existing selection entry point: `select_eligible`.  ### Module: Controller CLI - **Maps to capability**: Worktree scope - **Responsibility**: The `scope show\|add\|remove` subcommand. - **Location**: `plugins/autopilot/controller/main.py`   The basename/comment grammar is scope format v1 and remains backward compatible. Any incompatible successor must use a different git-path filename and an explicit migration that retains v1 readers during migration. No version marker is added to v1.  CLI retains required --json and gains scope show\|add\|remove with --project-root (default current directory) and positional basenames for add/remove. Scope handling prints the specified JSON directly, errors to stderr with exit 2, without protocol.execute or StateStore initialization. A missing scope remove writes an empty scope. Validate all requested names before any write. ScopeError wraps git, decoding and file errors; fail closed on git inspection failure. Resolve git paths against root before comparing. filter_candidates receives selectable candidates; lifecycle attaches root to ScopeRefusal's exact message, since the pure filter signature has no root argument.   Details: Wire selection only. Update exact legacy assertions, preserving prd/source/skipped, and initialize temporary git repositories in affected fixtures. Test all named selection scenarios and out-of-scope eligibility nonexecution.  Acceptance criteria: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_controller_scope.py -k "selection or scoped or unscoped or main_checkout or drains or ignored"` passes, including `test_main_checkout_selection_unchanged`. Update and run the existing exact-result assertions in `tests/autopilot/test_controller_lifecycle.py` with the same pytest command and `-k select_eligible`; preserve all three existing field assertions.  Verify: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_controller_scope.py -k "selection or scoped or unscoped or main_checkout or drains or ignored"` passes, including `test_main_checkout_selection_unchanged`. Update and run the existing exact-result assertions in `tests/autopilot/test_controller_lifecycle.py` with the same pytest command and `-k select_eligible`; preserve all three existing field assertions.  Necessary existing caller coverage: tests/autopilot/test_controller_integration.py:198 has an exact selection result assertion and non-git temporary roots. Update only that selection scenario for the new scope field and real Git fixture. Keep historical behavior checks. Add or extend the scope Added changelog entry in the same feature commit. |  |
| 3 | Add controller scope command | completed |  | Add controller scope command  Location: plugins/autopilot/controller/main.py, tests/autopilot/test_controller_scope.py  Reuse: lifecycle.selectable, select, _regular_names, evaluate; main.Parser/emit; existing exporters and successor receipt patterns.  Contract (verbatim): ### Capability: Worktree scope  #### Feature: Scope file - **Description**: A per-worktree list of the PRDs that worktree may run, kept out of git history. - **Inputs**: The project root. - **Outputs**: `frozenset[str]` of PRD basenames, or `None` when the file is absent. - **Behavior**:   - Path: the output of `git rev-parse --git-path autopilot-scope`, run in the project root. In a linked worktree that is `<common-dir>/worktrees/<name>/autopilot-scope`; in the main checkout it is `.git/autopilot-scope`. Git never tracks it, and each worktree has its own.   - Format: UTF-8 text, one PRD basename per line (`00005-runway-lanes-housekeeping-v1.md`, a herdr-app PRD; link-ok: example). Surrounding whitespace is stripped. Empty lines and lines starting with `#` are ignored.   - A line that is not a basename matching `^[0-9]{5}-[A-Za-z0-9._-]+\.md$` makes the whole file invalid. Reading it raises `ScopeError` naming the path and the 1-based line number: `autopilot scope file <path> line <n> is not a PRD file name: <line>`.   - An existing file with no entries is a valid empty scope, so selection finds nothing and reports drained.   - Other tools may write this file directly. herdr-app Runway will write it when it opens a lane. The format above is the public contract.  #### Feature: Scoped selection - **Description**: Selection honours the scope, and refuses to guess in an unscoped linked worktree. - **Inputs**: `wip/` and `backlog/` names, the scope (`frozenset[str] \| None`), and `linked` (true when `git rev-parse --git-dir` differs from `git rev-parse --git-common-dir`). - **Integration point**: `lifecycle.select_eligible(project_root)` from PRD 00019 (design `designs/00019-autopilot-controller-lifecycle-v1-design.md`, "Candidate selection"). It returns `{"prd", "source", "skipped"}` with `source` in `wip \| backlog \| drained`, moves no file and writes no state. This PRD calls `filter_candidates` inside it, after listing `wip/` and `backlog/` and before the wip-first rule, so an out-of-scope backlog PRD never runs its `eligibility:` command and never appears in `skipped`. - **Outputs**: the `select_eligible` result plus `scope`, or a raised `ScopeRefusal`. - **Behavior**:   - Scope present (main checkout or linked worktree): keep only the `wip/` and `backlog/` names that are in the scope, then apply the unchanged wip-first, lowest-number rule. Scope entries that match no file in `wip/` or `backlog/` (for example a PRD already in `done/`) are ignored. No scoped candidate means `drained`.   - Scope absent, main checkout: preserve the selected PRD, source and skipped values. Add the field `scope: null` to the result.   - Scope absent, linked worktree:     - `wip/` holds two or more selectable PRDs: refuse with `ScopeRefusal` and the message `worktree <root> has <n> PRDs in wip/ and no autopilot scope; run: autopilot scope add <basename>`.     - `wip/` holds exactly one: select it. This keeps today's behaviour for a worktree that has only its own PRD.     - `wip/` is empty: report `drained`. Never pull from `backlog/` in an unscoped linked worktree, or that worktree would start the lowest backlog PRD, which is the same defect.   - A refusal starts nothing: `select_eligible` raises `ScopeRefusal` before any eligibility command runs, no PRD moves and no state is written. How a host loop reports the refusal is host wiring (PRD 00016) and out of scope here.   - The `eligibility:` gate still runs only on the backlog candidate that survives the scope filter.   - The selection result carries `scope`: the sorted list of scope entries, or `null` when no file exists, so every host and status view can show the active scope.  #### Feature: Scope command - **Description**: One command to read and edit the scope file, so nobody needs to know the git path. - **Inputs**: `scope show`, `scope add <basename>...`, `scope remove <basename>...`, run in the project root. - **Outputs**: one JSON line on stdout, `{"path": <scope file path>, "scope": [<sorted basenames>] \| null}`, and exit 0. Invalid input prints the error on stderr and exits 2. - **Behavior**: `add` creates the file when absent, rejects a basename that fails the format rule above, and adds each name once. `remove` drops names, and keeps the file even when it becomes empty (an empty scope stays a deliberate "nothing to run"). `show` never creates the file. Writes replace the file atomically (write a sibling temp file, then `os.replace`). `add` does not require the PRD to exist yet, because a lane may scope a PRD before it moves into `wip/`.  ### Module: Scope - **Maps to capability**: Worktree scope - **Responsibility**: Locate, parse and write the scope file; apply the scope and the refusal rule to selection candidates. - **Location**: `plugins/autopilot/controller/autopilot_state/scope.py` - **Exports**:   - `scope_path(root: Path) -> Path` - the `git rev-parse --git-path autopilot-scope` result, made absolute against `root`   - `is_linked_worktree(root: Path) -> bool` - `--git-dir` differs from `--git-common-dir` after both are resolved   - `read_scope(root: Path) -> frozenset[str] \| None` - parse per the format; raises `ScopeError`   - `write_scope(root: Path, names: Iterable[str]) -> Path` - atomic write, sorted, one name per line   - `filter_candidates(wip, backlog, scope, linked) -> tuple[list[str], list[str]]` - apply the scope, or raise `ScopeRefusal` per the rule   - `ScopeError`, `ScopeRefusal` - exception classes New symbols: `plugins/autopilot/controller/autopilot_state/scope.py`, `scope_path`, `is_linked_worktree`, `read_scope`, `write_scope`, `filter_candidates`, `ScopeError`, `ScopeRefusal`, `tests/autopilot/test_controller_scope.py`, `test_scoped_worktree_picks_only_scoped_prd`, `test_scope_with_two_prds_runs_lowest_scoped_first`, `test_main_checkout_selection_unchanged`, `test_main_checkout_honours_scope`, `test_unscoped_worktree_refuses_two_wip`, `test_unscoped_worktree_single_wip_selected`, `test_unscoped_worktree_never_pulls_backlog`, `test_scope_entry_in_done_is_ignored`, `test_empty_scope_file_drains`, `test_scope_file_invalid_line_errors`, `test_scope_file_is_per_worktree`, `test_scope_command_add_remove_show`  ### Module: Lifecycle selection - **Maps to capability**: Worktree scope - **Responsibility**: Inside `select_eligible`, call `filter_candidates` before the existing wip-first rule and the eligibility gate, and add `scope` to its result. - **Location**: `plugins/autopilot/controller/autopilot_state/lifecycle.py` (created by PRD 00019) Existing selection entry point: `select_eligible`.  ### Module: Controller CLI - **Maps to capability**: Worktree scope - **Responsibility**: The `scope show\|add\|remove` subcommand. - **Location**: `plugins/autopilot/controller/main.py`   The basename/comment grammar is scope format v1 and remains backward compatible. Any incompatible successor must use a different git-path filename and an explicit migration that retains v1 readers during migration. No version marker is added to v1.  CLI retains required --json and gains scope show\|add\|remove with --project-root (default current directory) and positional basenames for add/remove. Scope handling prints the specified JSON directly, errors to stderr with exit 2, without protocol.execute or StateStore initialization. A missing scope remove writes an empty scope. Validate all requested names before any write. ScopeError wraps git, decoding and file errors; fail closed on git inspection failure. Resolve git paths against root before comparing. filter_candidates receives selectable candidates; lifecycle attaches root to ScopeRefusal's exact message, since the pure filter signature has no root argument.   Details: Implement scope show/add/remove only. Keep --json required. No controller state access. Test CLI errors and no mutation on invalid inputs.  Acceptance criteria: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_controller_scope.py -k command` passes.  Verify: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_controller_scope.py -k command` passes. |  |
| 4 | Document worktree scope contract | completed |  | Document worktree scope contract  Location: plugins/autopilot/README.md, plugins/autopilot/CHANGELOG.md  Reuse: lifecycle.selectable, select, _regular_names, evaluate; main.Parser/emit; existing exporters and successor receipt patterns.  Contract (verbatim): ### Capability: Worktree scope  #### Feature: Scope file - **Description**: A per-worktree list of the PRDs that worktree may run, kept out of git history. - **Inputs**: The project root. - **Outputs**: `frozenset[str]` of PRD basenames, or `None` when the file is absent. - **Behavior**:   - Path: the output of `git rev-parse --git-path autopilot-scope`, run in the project root. In a linked worktree that is `<common-dir>/worktrees/<name>/autopilot-scope`; in the main checkout it is `.git/autopilot-scope`. Git never tracks it, and each worktree has its own.   - Format: UTF-8 text, one PRD basename per line (`00005-runway-lanes-housekeeping-v1.md`, a herdr-app PRD; link-ok: example). Surrounding whitespace is stripped. Empty lines and lines starting with `#` are ignored.   - A line that is not a basename matching `^[0-9]{5}-[A-Za-z0-9._-]+\.md$` makes the whole file invalid. Reading it raises `ScopeError` naming the path and the 1-based line number: `autopilot scope file <path> line <n> is not a PRD file name: <line>`.   - An existing file with no entries is a valid empty scope, so selection finds nothing and reports drained.   - Other tools may write this file directly. herdr-app Runway will write it when it opens a lane. The format above is the public contract.  #### Feature: Scoped selection - **Description**: Selection honours the scope, and refuses to guess in an unscoped linked worktree. - **Inputs**: `wip/` and `backlog/` names, the scope (`frozenset[str] \| None`), and `linked` (true when `git rev-parse --git-dir` differs from `git rev-parse --git-common-dir`). - **Integration point**: `lifecycle.select_eligible(project_root)` from PRD 00019 (design `designs/00019-autopilot-controller-lifecycle-v1-design.md`, "Candidate selection"). It returns `{"prd", "source", "skipped"}` with `source` in `wip \| backlog \| drained`, moves no file and writes no state. This PRD calls `filter_candidates` inside it, after listing `wip/` and `backlog/` and before the wip-first rule, so an out-of-scope backlog PRD never runs its `eligibility:` command and never appears in `skipped`. - **Outputs**: the `select_eligible` result plus `scope`, or a raised `ScopeRefusal`. - **Behavior**:   - Scope present (main checkout or linked worktree): keep only the `wip/` and `backlog/` names that are in the scope, then apply the unchanged wip-first, lowest-number rule. Scope entries that match no file in `wip/` or `backlog/` (for example a PRD already in `done/`) are ignored. No scoped candidate means `drained`.   - Scope absent, main checkout: preserve the selected PRD, source and skipped values. Add the field `scope: null` to the result.   - Scope absent, linked worktree:     - `wip/` holds two or more selectable PRDs: refuse with `ScopeRefusal` and the message `worktree <root> has <n> PRDs in wip/ and no autopilot scope; run: autopilot scope add <basename>`.     - `wip/` holds exactly one: select it. This keeps today's behaviour for a worktree that has only its own PRD.     - `wip/` is empty: report `drained`. Never pull from `backlog/` in an unscoped linked worktree, or that worktree would start the lowest backlog PRD, which is the same defect.   - A refusal starts nothing: `select_eligible` raises `ScopeRefusal` before any eligibility command runs, no PRD moves and no state is written. How a host loop reports the refusal is host wiring (PRD 00016) and out of scope here.   - The `eligibility:` gate still runs only on the backlog candidate that survives the scope filter.   - The selection result carries `scope`: the sorted list of scope entries, or `null` when no file exists, so every host and status view can show the active scope.  #### Feature: Scope command - **Description**: One command to read and edit the scope file, so nobody needs to know the git path. - **Inputs**: `scope show`, `scope add <basename>...`, `scope remove <basename>...`, run in the project root. - **Outputs**: one JSON line on stdout, `{"path": <scope file path>, "scope": [<sorted basenames>] \| null}`, and exit 0. Invalid input prints the error on stderr and exits 2. - **Behavior**: `add` creates the file when absent, rejects a basename that fails the format rule above, and adds each name once. `remove` drops names, and keeps the file even when it becomes empty (an empty scope stays a deliberate "nothing to run"). `show` never creates the file. Writes replace the file atomically (write a sibling temp file, then `os.replace`). `add` does not require the PRD to exist yet, because a lane may scope a PRD before it moves into `wip/`.  ### Module: Scope - **Maps to capability**: Worktree scope - **Responsibility**: Locate, parse and write the scope file; apply the scope and the refusal rule to selection candidates. - **Location**: `plugins/autopilot/controller/autopilot_state/scope.py` - **Exports**:   - `scope_path(root: Path) -> Path` - the `git rev-parse --git-path autopilot-scope` result, made absolute against `root`   - `is_linked_worktree(root: Path) -> bool` - `--git-dir` differs from `--git-common-dir` after both are resolved   - `read_scope(root: Path) -> frozenset[str] \| None` - parse per the format; raises `ScopeError`   - `write_scope(root: Path, names: Iterable[str]) -> Path` - atomic write, sorted, one name per line   - `filter_candidates(wip, backlog, scope, linked) -> tuple[list[str], list[str]]` - apply the scope, or raise `ScopeRefusal` per the rule   - `ScopeError`, `ScopeRefusal` - exception classes New symbols: `plugins/autopilot/controller/autopilot_state/scope.py`, `scope_path`, `is_linked_worktree`, `read_scope`, `write_scope`, `filter_candidates`, `ScopeError`, `ScopeRefusal`, `tests/autopilot/test_controller_scope.py`, `test_scoped_worktree_picks_only_scoped_prd`, `test_scope_with_two_prds_runs_lowest_scoped_first`, `test_main_checkout_selection_unchanged`, `test_main_checkout_honours_scope`, `test_unscoped_worktree_refuses_two_wip`, `test_unscoped_worktree_single_wip_selected`, `test_unscoped_worktree_never_pulls_backlog`, `test_scope_entry_in_done_is_ignored`, `test_empty_scope_file_drains`, `test_scope_file_invalid_line_errors`, `test_scope_file_is_per_worktree`, `test_scope_command_add_remove_show`  ### Module: Lifecycle selection - **Maps to capability**: Worktree scope - **Responsibility**: Inside `select_eligible`, call `filter_candidates` before the existing wip-first rule and the eligibility gate, and add `scope` to its result. - **Location**: `plugins/autopilot/controller/autopilot_state/lifecycle.py` (created by PRD 00019) Existing selection entry point: `select_eligible`.  ### Module: Controller CLI - **Maps to capability**: Worktree scope - **Responsibility**: The `scope show\|add\|remove` subcommand. - **Location**: `plugins/autopilot/controller/main.py`   The basename/comment grammar is scope format v1 and remains backward compatible. Any incompatible successor must use a different git-path filename and an explicit migration that retains v1 readers during migration. No version marker is added to v1.  CLI retains required --json and gains scope show\|add\|remove with --project-root (default current directory) and positional basenames for add/remove. Scope handling prints the specified JSON directly, errors to stderr with exit 2, without protocol.execute or StateStore initialization. A missing scope remove writes an empty scope. Validate all requested names before any write. ScopeError wraps git, decoding and file errors; fail closed on git inspection failure. Resolve git paths against root before comparing. filter_candidates receives selectable candidates; lifecycle attaches root to ScopeRefusal's exact message, since the pure filter signature has no root argument.   Details: Document stable v1 grammar, worktree-local path, refusal, missing/empty distinction and complete python controller/main.py --json scope commands.  Acceptance criteria: `rg -n "autopilot-scope" plugins/autopilot/README.md` and `rg -n -i "scope" plugins/autopilot/CHANGELOG.md` both find a match.  Verify: `rg -n "autopilot-scope" plugins/autopilot/README.md` and `rg -n -i "scope" plugins/autopilot/CHANGELOG.md` both find a match. |  |
| 5 | Refresh branch-local controller delivery evidence | completed |  | Refresh branch-local controller delivery evidence  Location: plugins/autopilot/contracts/controller-v1.json, plugins/autopilot/README.md, tools/autopilot/source-map.json, docs/dev/project-management/autopilot/reports/00085-controller-delivery-receipts.json  Reuse: lifecycle.selectable, select, _regular_names, evaluate; main.Parser/emit; existing exporters and successor receipt patterns.  Contract (verbatim): ### Capability: Worktree scope  #### Feature: Scope file - **Description**: A per-worktree list of the PRDs that worktree may run, kept out of git history. - **Inputs**: The project root. - **Outputs**: `frozenset[str]` of PRD basenames, or `None` when the file is absent. - **Behavior**:   - Path: the output of `git rev-parse --git-path autopilot-scope`, run in the project root. In a linked worktree that is `<common-dir>/worktrees/<name>/autopilot-scope`; in the main checkout it is `.git/autopilot-scope`. Git never tracks it, and each worktree has its own.   - Format: UTF-8 text, one PRD basename per line (`00005-runway-lanes-housekeeping-v1.md`, a herdr-app PRD; link-ok: example). Surrounding whitespace is stripped. Empty lines and lines starting with `#` are ignored.   - A line that is not a basename matching `^[0-9]{5}-[A-Za-z0-9._-]+\.md$` makes the whole file invalid. Reading it raises `ScopeError` naming the path and the 1-based line number: `autopilot scope file <path> line <n> is not a PRD file name: <line>`.   - An existing file with no entries is a valid empty scope, so selection finds nothing and reports drained.   - Other tools may write this file directly. herdr-app Runway will write it when it opens a lane. The format above is the public contract.  #### Feature: Scoped selection - **Description**: Selection honours the scope, and refuses to guess in an unscoped linked worktree. - **Inputs**: `wip/` and `backlog/` names, the scope (`frozenset[str] \| None`), and `linked` (true when `git rev-parse --git-dir` differs from `git rev-parse --git-common-dir`). - **Integration point**: `lifecycle.select_eligible(project_root)` from PRD 00019 (design `designs/00019-autopilot-controller-lifecycle-v1-design.md`, "Candidate selection"). It returns `{"prd", "source", "skipped"}` with `source` in `wip \| backlog \| drained`, moves no file and writes no state. This PRD calls `filter_candidates` inside it, after listing `wip/` and `backlog/` and before the wip-first rule, so an out-of-scope backlog PRD never runs its `eligibility:` command and never appears in `skipped`. - **Outputs**: the `select_eligible` result plus `scope`, or a raised `ScopeRefusal`. - **Behavior**:   - Scope present (main checkout or linked worktree): keep only the `wip/` and `backlog/` names that are in the scope, then apply the unchanged wip-first, lowest-number rule. Scope entries that match no file in `wip/` or `backlog/` (for example a PRD already in `done/`) are ignored. No scoped candidate means `drained`.   - Scope absent, main checkout: preserve the selected PRD, source and skipped values. Add the field `scope: null` to the result.   - Scope absent, linked worktree:     - `wip/` holds two or more selectable PRDs: refuse with `ScopeRefusal` and the message `worktree <root> has <n> PRDs in wip/ and no autopilot scope; run: autopilot scope add <basename>`.     - `wip/` holds exactly one: select it. This keeps today's behaviour for a worktree that has only its own PRD.     - `wip/` is empty: report `drained`. Never pull from `backlog/` in an unscoped linked worktree, or that worktree would start the lowest backlog PRD, which is the same defect.   - A refusal starts nothing: `select_eligible` raises `ScopeRefusal` before any eligibility command runs, no PRD moves and no state is written. How a host loop reports the refusal is host wiring (PRD 00016) and out of scope here.   - The `eligibility:` gate still runs only on the backlog candidate that survives the scope filter.   - The selection result carries `scope`: the sorted list of scope entries, or `null` when no file exists, so every host and status view can show the active scope.  #### Feature: Scope command - **Description**: One command to read and edit the scope file, so nobody needs to know the git path. - **Inputs**: `scope show`, `scope add <basename>...`, `scope remove <basename>...`, run in the project root. - **Outputs**: one JSON line on stdout, `{"path": <scope file path>, "scope": [<sorted basenames>] \| null}`, and exit 0. Invalid input prints the error on stderr and exits 2. - **Behavior**: `add` creates the file when absent, rejects a basename that fails the format rule above, and adds each name once. `remove` drops names, and keeps the file even when it becomes empty (an empty scope stays a deliberate "nothing to run"). `show` never creates the file. Writes replace the file atomically (write a sibling temp file, then `os.replace`). `add` does not require the PRD to exist yet, because a lane may scope a PRD before it moves into `wip/`.  ### Module: Scope - **Maps to capability**: Worktree scope - **Responsibility**: Locate, parse and write the scope file; apply the scope and the refusal rule to selection candidates. - **Location**: `plugins/autopilot/controller/autopilot_state/scope.py` - **Exports**:   - `scope_path(root: Path) -> Path` - the `git rev-parse --git-path autopilot-scope` result, made absolute against `root`   - `is_linked_worktree(root: Path) -> bool` - `--git-dir` differs from `--git-common-dir` after both are resolved   - `read_scope(root: Path) -> frozenset[str] \| None` - parse per the format; raises `ScopeError`   - `write_scope(root: Path, names: Iterable[str]) -> Path` - atomic write, sorted, one name per line   - `filter_candidates(wip, backlog, scope, linked) -> tuple[list[str], list[str]]` - apply the scope, or raise `ScopeRefusal` per the rule   - `ScopeError`, `ScopeRefusal` - exception classes New symbols: `plugins/autopilot/controller/autopilot_state/scope.py`, `scope_path`, `is_linked_worktree`, `read_scope`, `write_scope`, `filter_candidates`, `ScopeError`, `ScopeRefusal`, `tests/autopilot/test_controller_scope.py`, `test_scoped_worktree_picks_only_scoped_prd`, `test_scope_with_two_prds_runs_lowest_scoped_first`, `test_main_checkout_selection_unchanged`, `test_main_checkout_honours_scope`, `test_unscoped_worktree_refuses_two_wip`, `test_unscoped_worktree_single_wip_selected`, `test_unscoped_worktree_never_pulls_backlog`, `test_scope_entry_in_done_is_ignored`, `test_empty_scope_file_drains`, `test_scope_file_invalid_line_errors`, `test_scope_file_is_per_worktree`, `test_scope_command_add_remove_show`  ### Module: Lifecycle selection - **Maps to capability**: Worktree scope - **Responsibility**: Inside `select_eligible`, call `filter_candidates` before the existing wip-first rule and the eligibility gate, and add `scope` to its result. - **Location**: `plugins/autopilot/controller/autopilot_state/lifecycle.py` (created by PRD 00019) Existing selection entry point: `select_eligible`.  ### Module: Controller CLI - **Maps to capability**: Worktree scope - **Responsibility**: The `scope show\|add\|remove` subcommand. - **Location**: `plugins/autopilot/controller/main.py`   The basename/comment grammar is scope format v1 and remains backward compatible. Any incompatible successor must use a different git-path filename and an explicit migration that retains v1 readers during migration. No version marker is added to v1.  CLI retains required --json and gains scope show\|add\|remove with --project-root (default current directory) and positional basenames for add/remove. Scope handling prints the specified JSON directly, errors to stderr with exit 2, without protocol.execute or StateStore initialization. A missing scope remove writes an empty scope. Validate all requested names before any write. ScopeError wraps git, decoding and file errors; fail closed on git inspection failure. Resolve git paths against root before comparing. filter_candidates receives selectable candidates; lifecycle attaches root to ScopeRefusal's exact message, since the pure filter signature has no root argument.   Details: Use unchanged exporters and full-map generator. Never read complete map into model context. Read only docs/dev/tmp/00085-map-projection.json plus bounded additional projections measured before reads. Count generator/support code and exact projections. Preserve historical receipts and AP00014 bytes. Keep full generated diff on disk; inspect complete diff using programmatic field/path/identity/digest checks and bounded summaries. Reconcile current delivery successor pins if needed without rewriting historical host observations. Commit package bytes before pinning revision. Run exact package/provenance gates without exclusions.  Acceptance criteria: `tests/autopilot/test_helper_provenance_real.py` and `tests/autopilot/test_package.py` pass against current bytes; no path exemption or test exclusion is introduced.  Verify: `tests/autopilot/test_helper_provenance_real.py` and `tests/autopilot/test_package.py` pass against current bytes; no path exemption or test exclusion is introduced. |  |

## Code Changes

### Changed Files
_Diff scope: incremental review (changes since f2358090f7cf9ad752e633ebc8d230ae7ca1cdf4)_

```
 .../autopilot/autocodex-metrics.jsonl              |   2 +
 .../589c47122ae64ef3ba90e7453ba94149.jsonl         | 732 +++++++++++++++++++++
 .../589c47122ae64ef3ba90e7453ba94149.prompt.md     | 292 ++++++++
 .../589c47122ae64ef3ba90e7453ba94149.stderr        |  13 +
 .../64add9b697014b29b188ea38e3642e89.jsonl         | 529 +++++++++++++++
 .../64add9b697014b29b188ea38e3642e89.prompt.md     | 290 ++++++++
 .../64add9b697014b29b188ea38e3642e89.stderr        |  57 ++
 .../autopilot/dispatch-metrics.jsonl               |  74 +++
 .../autopilot/ledger/dispatch-metrics.jsonl        |  74 +++
 .../reports/00014-v2-host-delivery-receipts.json   |  12 +-
 .../00018-v2-controller-delivery-receipts.json     |  11 +-
 ...orktree-prd-scope-v1-implementation-models.json | 245 +++++++
 ...-worktree-prd-scope-v1-implementation-models.md |  41 ++
 .../autopilot/reports/00085-bounded-plan.json      | 118 ++++
 .../autopilot/reports/00085-bounded-plan.md        |  37 ++
 .../reports/00085-build-complete-state.json        | 317 +++++++++
 .../autopilot/reports/00085-build-completion.md    |  49 ++
 .../autopilot/reports/00085-build-pause.md         |  47 ++
 .../reports/00085-build-paused-state.json          | 203 ++++++
 .../reports/00085-build/deslop_1-metadata.jsonl    |   2 +
 .../reports/00085-build/deslop_5-metadata.jsonl    |   2 +
 .../reports/00085-build/devon_1-raw.jsonl          |  77 +++
 .../reports/00085-build/devon_2-raw.jsonl          |  69 ++
 .../00085-build/devon_2_recovery-metadata.jsonl    |   2 +
 .../reports/00085-build/devon_2_recovery-raw.jsonl | 108 +++
 .../reports/00085-build/devon_3-raw.jsonl          | 106 +++
 .../reports/00085-build/dispatch-models.jsonl      |  19 +
 .../autopilot/reports/00085-build/full-suite.txt   |  36 +
 .../00014-v2-host-delivery-receipts.json           | 283 ++++++++
 .../00018-v2-controller-delivery-receipts.json     |  77 +++
 .../reports/00085-build/host-hook-doctor.md        |  21 +
 .../reports/00085-build/ivan_1-metadata.jsonl      |   2 +
 .../00085-build/ivan_1_repair-metadata.jsonl       |   2 +
 .../reports/00085-build/ivan_2-metadata.jsonl      |   2 +
 .../reports/00085-build/ivan_3-metadata.jsonl      |   2 +
 .../reports/00085-build/ivan_3_cwd-metadata.jsonl  |   2 +
 .../reports/00085-build/ivan_4-metadata.jsonl      |   2 +
 .../reports/00085-build/ivan_5-metadata.jsonl      |   2 +
 .../autopilot/reports/00085-build/ivan_5-raw.jsonl | 382 +++++++++++
 .../00085-build/ivan_5_retry-metadata.jsonl        |   2 +
 .../reports/00085-build/ivan_5_retry-raw.jsonl     | 201 ++++++
 .../autopilot/reports/00085-build/task-1-pat-1.md  |  11 +
 .../reports/00085-build/task-1-pat-2-raw.md        |   8 +
 .../autopilot/reports/00085-build/task-1-pat-2.md  |   4 +
 .../autopilot/reports/00085-build/task-1.md        |  37 ++
 .../00085-build/task-2-context-diagnosis.md        |  33 +
 .../reports/00085-build/task-2-context-raw.jsonl   |   2 +
 .../reports/00085-build/task-2-devon-recovery.md   |  92 +++
 .../00085-build/task-2-dispatch-diagnosis.md       |  49 ++
 .../autopilot/reports/00085-build/task-2-pat.md    |   3 +
 .../00085-build/task-2-strengthen-diagnosis.md     |  28 +
 .../autopilot/reports/00085-build/task-2.md        |  32 +
 .../autopilot/reports/00085-build/task-3-devon.md  | 113 ++++
 .../autopilot/reports/00085-build/task-3-pat-1.md  |   9 +
 .../autopilot/reports/00085-build/task-3-pat-2.md  |  11 +
 .../autopilot/reports/00085-build/task-3.md        |  23 +
 .../autopilot/reports/00085-build/task-4.md        |   7 +
 .../reports/00085-build/task-5-final-pytest.log    |   7 +
 .../00085-build/task-5-retry-final-pytest.txt      |   2 +
 .../reports/00085-build/task-5-retry-validation.md | 101 +++
 .../reports/00085-build/task-5-sizing.json         | 168 +++++
 .../00085-build/task-5-source-map-final.diff       | 481 ++++++++++++++
 .../reports/00085-build/task-5-source-map.diff     | 518 +++++++++++++++
 .../reports/00085-build/task-5-validation.md       |  93 +++
 .../autopilot/reports/00085-build/task-5.md        |  65 ++
 .../reports/00085-build/tess_1-metadata.jsonl      |   2 +
 .../00085-build/tess_1_regression-metadata.jsonl   |   2 +
 .../00085-build/tess_1_strengthen-metadata.jsonl   |   2 +
 .../reports/00085-build/tess_2-metadata.jsonl      |   3 +
 .../00085-build/tess_2_quality-metadata.jsonl      |   2 +
 .../00085-build/tess_2_strengthen-metadata.jsonl   |   2 +
 .../00085-build/tess_2_strengthen-raw.jsonl        |  90 +++
 .../reports/00085-build/tess_3-metadata.jsonl      |   2 +
 .../reports/00085-build/tess_3_cwd-metadata.jsonl  |   2 +
 .../00085-build/tess_3_exports-metadata.jsonl      |   2 +
 .../00085-build/tess_3_strengthen-metadata.jsonl   |   2 +
 .../reports/00085-build/verification-record-gap.md |  31 +
 .../00085-build/verification-wrapper-result.json   |   1 +
 .../00085-controller-delivery-receipts.json        |  57 ++
 docs/dev/project-management/meta/assumptions.md    |  23 +-
 .../dev/project-management/meta/project-capsule.md |  24 +-
 .../00085-autopilot-worktree-prd-scope-v1.md       |   0
 plugins/autopilot/CHANGELOG.md                     |   5 +
 plugins/autopilot/README.md                        |  55 ++
 .../controller/autopilot_state/lifecycle.py        |  21 +-
 .../autopilot/controller/autopilot_state/scope.py  | 112 ++++
 plugins/autopilot/controller/main.py               |  24 +
 tests/autopilot/scope_command_cases.py             | 277 ++++++++
 tests/autopilot/test_controller_integration.py     |   8 +-
 tests/autopilot/test_controller_lifecycle.py       |  10 +-
 tests/autopilot/test_controller_scope.py           | 676 +++++++++++++++++++
 tools/autopilot/source-map.json                    | 192 +++---
 92 files changed, 7960 insertions(+), 108 deletions(-)
```

### Diff Content
Full diff available at: /Users/bob/git/src/worktrees/agent-plugins/ap00085-worktree-prd-scope/docs/dev/project-management/autopilot/reports/00085-review-1/review-diff-ap00085-c1-20261129.diff

(9061 lines)

## PRD Requirements

---
default_model: sonnet
model_tier_rationale: the scope file format, refusal predicate and messages are given verbatim; tests on temporary git worktrees fail loudly on a wrong pick
eligibility: ls docs/dev/project-management/prds/done/00019-* # link-ok: lifecycle output
---
# Autopilot worktree PRD scope

Source: user decision 2026-11-24 in a herdr-app session (Runway PRD 00005 review finding R1, `~/.config/herdr-app/docs/dev/project-management/reviews/00005-runway-lanes-housekeeping-v1-review-01.md`). Requirements were settled in that conversation; no discovery doc. link-ok: the review file lives in the herdr-app repo.

## Overview

### Problem Statement
PRD selection takes the lowest `00XXX-` number in `wip/`, else in `backlog/`. A linked git worktree inherits every committed `wip/` PRD of the branch it starts from. Opening a worktree for one PRD while `master` has other PRDs in `wip/` is allowed, but then every loop in that worktree (autoclaude, autocodex, and any later host) starts the lowest-numbered PRD, not the one the worktree exists for. Nothing tells a worktree which PRDs it owns, and one worktree may need several PRDs, so the branch name cannot carry the scope.

Rejected alternatives (user, 2026-11-24): scope from the branch name (cannot hold several PRDs); a `branch:` claim in PRD frontmatter (a committed claim goes stale on every merge).

### Target Users
Users who run several autopilot loops in parallel, one per worktree, from Runway (herdr-app) or by hand; and every host that selects PRDs through the controller.

### Success Metrics
- `test_scoped_worktree_picks_only_scoped_prd`, `test_unscoped_worktree_refuses_two_wip`, `test_main_checkout_selection_unchanged` and the other tests in `tests/autopilot/test_controller_scope.py` pass.
- No host carries its own selection rule: every loop gets the scope through the controller's selection operation.

## Functional Decomposition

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

## Structural Decomposition

### Repository Structure

```
plugins/autopilot/
├── controller/
│   ├── main.py                          # Maps to: Scope command (new `scope` subcommand)
│   └── autopilot_state/
│       ├── scope.py                     # Maps to: Scope file, Scoped selection
│       └── lifecycle.py                 # Maps to: Scoped selection (wire into the selection operation)
├── contracts/controller-v1.json         # Re-sealed delivery evidence
├── README.md                            # Scope file contract and command; digest re-sealed
└── CHANGELOG.md                         # Added entry
tools/autopilot/
├── source-map.json                      # Regenerated by update_helper_map.py
├── update_helper_map.py                 # Run, not edited
└── export-controller-contract.py        # Run, not edited
tests/autopilot/
├── test_controller_lifecycle.py         # Existing exact selection-result assertions
├── test_controller_scope.py             # All scenarios below, on temporary git repositories
├── test_package.py                      # Must pass against the re-sealed bytes
└── test_helper_provenance_real.py       # Must pass against the re-sealed bytes
```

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

## Dependency Graph

### Foundation Layer (Phase 0)
PRD 00019 is done (the `eligibility:` line checks this): the controller owns PRD selection in `plugins/autopilot/controller/autopilot_state/lifecycle.py`.
- **Scope**: no dependency inside this PRD; built first.

### Core Layer (Phase 1)
- **Lifecycle selection**: Depends on [Scope].
- **Controller CLI**: Depends on [Scope].

### Integration Layer (Phase 2)
- **README.md, CHANGELOG.md**: Depend on [Lifecycle selection, Controller CLI].

## Implementation Phases

### Phase 0: Foundation
**Goal**: The scope file and the refusal rule exist as tested pure logic plus git lookups.

**Tasks**:
- [ ] Create `plugins/autopilot/controller/autopilot_state/scope.py` with the exports above, and `tests/autopilot/test_controller_scope.py` covering the file and filter scenarios. Name the pure filter tests with the prefix test_filter so the Phase 0 check selects them. Premise: `plugins/autopilot/controller/autopilot_state/lifecycle.py` exists (PRD 00019); if it does not, stop and report. (no deps) - Acceptance: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_controller_scope.py -k "scope_file or filter"` passes.

**Exit Criteria**: Scope parsing, writing, linked-worktree detection and the filter rule pass their tests on temporary repositories with a real `git worktree add`.

### Phase 1: Core
**Goal**: Every selection goes through the scope, and the command edits it.

**Tasks**:
- [ ] Wire `filter_candidates` into `select_eligible` in `plugins/autopilot/controller/autopilot_state/lifecycle.py`, before the eligibility gate, and add `scope` to its result. (depends on: Phase 0) - Acceptance: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_controller_scope.py -k "selection or scoped or unscoped or main_checkout or drains or ignored"` passes, including `test_main_checkout_selection_unchanged`. Update and run the existing exact-result assertions in `tests/autopilot/test_controller_lifecycle.py` with the same pytest command and `-k select_eligible`; preserve all three existing field assertions.
- [ ] Add the `scope` subcommand to `plugins/autopilot/controller/main.py`. (depends on: Phase 0) - Acceptance: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_controller_scope.py -k command` passes.

**Exit Criteria**: A loop in a scoped worktree can only pick a scoped PRD; an unscoped linked worktree with two `wip/` PRDs stops with the refusal message.

### Phase 2: Integration
**Goal**: The contract is documented for other tools.

**Tasks**:
- [ ] Document the scope file path, format, refusal rule and command in `plugins/autopilot/README.md`; add an `Added` entry in `plugins/autopilot/CHANGELOG.md`. (depends on: Phase 1) - Acceptance: `rg -n "autopilot-scope" plugins/autopilot/README.md` and `rg -n -i "scope" plugins/autopilot/CHANGELOG.md` both find a match.
- [ ] Refresh delivery evidence for final package bytes: the controller, README and CHANGELOG edits change the controller bundle digest, so regenerate `plugins/autopilot/contracts/controller-v1.json` with `tools/autopilot/export-controller-contract.py`, its README digest, the successor receipt and `tools/autopilot/source-map.json` with `tools/autopilot/update_helper_map.py`, without changing historical receipts, as PRD 00019 Phase 2 task 2 does. (depends on: Phase 2 task 1) - Acceptance: `tests/autopilot/test_helper_provenance_real.py` and `tests/autopilot/test_package.py` pass against current bytes; no path exemption or test exclusion is introduced.

**Exit Criteria**: `uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot -q` and `python3 scripts/validate.py` pass once, after the last task.

## Test Strategy

### Critical Scenarios
All run on a temporary repository with a real `git worktree add`; never on the batch's own checkout. PRD names below are fixture names inside that temporary repository (link-ok: fixtures).
- **Happy path** (`test_scoped_worktree_picks_only_scoped_prd`): worktree with `00003-a`, `00005-b` in `wip/`, scope `00005-b-v1.md` → selects `00005-b-v1.md`, source `wip`. (link-ok: fixtures)
- **Several PRDs** (`test_scope_with_two_prds_runs_lowest_scoped_first`): scope holds `00007` and `00009`, `wip/` holds `00003`, `00007`, `backlog/` holds `00009` → `00007` from `wip`; after `00007` leaves `wip/`, `00009` from `backlog`.
- **Main checkout** (`test_main_checkout_selection_unchanged`): no scope file, two `wip/` PRDs in the main checkout → the lowest, as today.
- **Main checkout scoped** (`test_main_checkout_honours_scope`): scope file present in `.git/autopilot-scope` → only scoped PRDs.
- **Refusal** (`test_unscoped_worktree_refuses_two_wip`): linked worktree, no scope, two `wip/` PRDs → `ScopeRefusal` with the exact message, and no file moves.
- **Single wip** (`test_unscoped_worktree_single_wip_selected`): linked worktree, no scope, one `wip/` PRD → selected.
- **No backlog pull** (`test_unscoped_worktree_never_pulls_backlog`): linked worktree, no scope, empty `wip/`, one `backlog/` PRD → `drained`.
- **Stale entry** (`test_scope_entry_in_done_is_ignored`): scoped PRD only in `done/` → `drained`.
- **Empty scope** (`test_empty_scope_file_drains`): file with only comments → `drained`.
- **Invalid line** (`test_scope_file_invalid_line_errors`): line `../x.md` → `ScopeError` naming the line number.
- **Isolation** (`test_scope_file_is_per_worktree`): scope written in one worktree is not seen by the main checkout or a second worktree.
- **Command** (`test_scope_command_add_remove_show`): `add` twice keeps one entry, `remove` to empty keeps an empty file, `show` on no file prints `"scope": null` and creates nothing; an invalid name exits 2.

## Risks

- **The loops running today do not use the controller.** autoclaude and autocodex still run the frozen buvis/claude-autopilot 0.10.0 `cli/selection.py`, which this PRD does not change (that repo is frozen). The scope takes effect at cutover to the controller. Until then, the safe practice stays: run a loop only in a worktree whose `wip/` holds that worktree's PRDs alone.
- **A tool that makes worktrees does not write the scope.** The refusal rule turns that into a loud stop with the fix command, never a wrong pick.
- **The scope file is hidden.** The `scope` field in every selection result and `autopilot scope show` make it visible.

## Design Doc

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

## Mechanical facts (computed, do not re-count)

Function line counts from `ast`. Cite these for countable claims; a
finding that contradicts this block is discarded at the review gate.

- `docs/dev/project-management/autopilot/autocodex-metrics.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/autocodex-sessions/589c47122ae64ef3ba90e7453ba94149.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/autocodex-sessions/589c47122ae64ef3ba90e7453ba94149.prompt.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/autocodex-sessions/589c47122ae64ef3ba90e7453ba94149.stderr` — skipped (non-python)
- `docs/dev/project-management/autopilot/autocodex-sessions/64add9b697014b29b188ea38e3642e89.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/autocodex-sessions/64add9b697014b29b188ea38e3642e89.prompt.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/autocodex-sessions/64add9b697014b29b188ea38e3642e89.stderr` — skipped (non-python)
- `docs/dev/project-management/autopilot/dispatch-metrics.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/ledger/dispatch-metrics.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00018-v2-controller-delivery-receipts.json` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-autopilot-worktree-prd-scope-v1-implementation-models.json` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-autopilot-worktree-prd-scope-v1-implementation-models.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-bounded-plan.json` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-bounded-plan.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build-complete-state.json` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build-completion.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build-pause.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build-paused-state.json` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/deslop_1-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/deslop_5-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/devon_1-raw.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/devon_2-raw.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/devon_2_recovery-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/devon_2_recovery-raw.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/devon_3-raw.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/dispatch-models.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/full-suite.txt` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/historical/00014-v2-host-delivery-receipts.json` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/historical/00018-v2-controller-delivery-receipts.json` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/host-hook-doctor.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/ivan_1-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/ivan_1_repair-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/ivan_2-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/ivan_3-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/ivan_3_cwd-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/ivan_4-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/ivan_5-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/ivan_5-raw.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/ivan_5_retry-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/ivan_5_retry-raw.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-1-pat-1.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-1-pat-2-raw.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-1-pat-2.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-1.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-2-context-diagnosis.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-2-context-raw.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-2-devon-recovery.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-2-dispatch-diagnosis.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-2-pat.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-2-strengthen-diagnosis.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-2.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-3-devon.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-3-pat-1.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-3-pat-2.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-3.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-4.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-5-final-pytest.log` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-5-retry-final-pytest.txt` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-5-retry-validation.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-5-sizing.json` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-5-source-map-final.diff` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-5-source-map.diff` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-5-validation.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/task-5.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/tess_1-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/tess_1_regression-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/tess_1_strengthen-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/tess_2-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/tess_2_quality-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/tess_2_strengthen-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/tess_2_strengthen-raw.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/tess_3-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/tess_3_cwd-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/tess_3_exports-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/tess_3_strengthen-metadata.jsonl` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/verification-record-gap.md` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-build/verification-wrapper-result.json` — skipped (non-python)
- `docs/dev/project-management/autopilot/reports/00085-controller-delivery-receipts.json` — skipped (non-python)
- `docs/dev/project-management/meta/assumptions.md` — skipped (non-python)
- `docs/dev/project-management/meta/project-capsule.md` — skipped (non-python)
- `docs/dev/project-management/prds/wip/00085-autopilot-worktree-prd-scope-v1.md` — skipped (non-python)
- `plugins/autopilot/CHANGELOG.md` — skipped (non-python)
- `plugins/autopilot/README.md` — skipped (non-python)
- `plugins/autopilot/controller/autopilot_state/lifecycle.py`
  - `require_recovery_idle` — line 49, 6 lines
  - `reset_prd_fields` — line 57, 12 lines
  - `completed_prd_summary` — line 71, 6 lines
  - `_to_review` — line 82, 4 lines
  - `_rework` — line 88, 4 lines
  - `_converged` — line 94, 6 lines
  - `_drained` — line 102, 4 lines
  - `apply` — line 120, 16 lines
  - `next_phase` — line 138, 7 lines
  - `phase_complete` — line 147, 7 lines
  - `phase_complete.mutate` — line 150, 2 lines
  - `sequence` — line 159, 4 lines
  - `_has_line_break_or_control` — line 165, 3 lines
  - `selectable` — line 170, 6 lines
  - `select` — line 178, 9 lines
  - `resume_target` — line 192, 37 lines
  - `evaluate` — line 234, 14 lines
  - `_regular_names` — line 250, 5 lines
  - `select_eligible` — line 257, 33 lines
  - `_replay` — line 295, 18 lines
  - `_payload` — line 315, 7 lines
  - `_rejected` — line 324, 4 lines
  - `_present` — line 330, 13 lines
  - `_require_in_wip` — line 345, 3 lines
  - `_head_commit` — line 350, 9 lines
  - `_work_metadata` — line 361, 8 lines
  - `_commit_entry` — line 371, 16 lines
  - `_commit_entry.commit` — line 373, 11 lines
  - `_verify_entered` — line 389, 6 lines
  - `_enter_backlog` — line 397, 17 lines
  - `enter` — line 416, 45 lines
  - `handoff` — line 463, 20 lines
  - `complete` — line 485, 26 lines
- `plugins/autopilot/controller/autopilot_state/scope.py`
  - `_git_path` — line 23, 13 lines
  - `scope_path` — line 38, 2 lines
  - `is_linked_worktree` — line 42, 8 lines
  - `read_scope` — line 52, 21 lines
  - `write_scope` — line 75, 24 lines
  - `filter_candidates` — line 101, 12 lines
- `plugins/autopilot/controller/main.py`
  - `emit` — line 8, 8 lines
  - `main` — line 18, 49 lines
  - `main.Parser.error` — line 26, 2 lines
- `tests/autopilot/scope_command_cases.py`
  - `git` — line 19, 5 lines
  - `selection_tree` — line 26, 4 lines
  - `run_scope_command` — line 32, 7 lines
  - `assert_scope_command` — line 41, 6 lines
  - `test_scope_command_add_remove_show` — line 55, 44 lines
  - `test_scope_command_show_preserves_external_scope` — line 106, 7 lines
  - `test_scope_command_show_with_explicit_root_works_without_current_directory` — line 115, 29 lines
  - `test_scope_command_show_with_explicit_root_works_without_current_directory.unavailable_cwd` — line 127, 2 lines
  - `test_scope_command_remove_absent_scope_creates_deliberate_empty_scope` — line 146, 7 lines
  - `test_scope_command_remove_unmatched_names_preserves_populated_scope` — line 155, 10 lines
  - `test_scope_command_invalid_names_never_change_scope` — line 171, 12 lines
  - `test_scope_command_surfaces_scope_errors_without_mutation` — line 187, 20 lines
  - `test_scope_command_write_failure_exits_without_success_or_mutation` — line 210, 29 lines
  - `test_scope_command_write_failure_exits_without_success_or_mutation.deny_write` — line 222, 2 lines
  - `test_scope_command_write_replaces_symlink_and_preserves_target` — line 245, 15 lines
  - `test_scope_command_rejects_missing_json_and_invalid_arguments` — line 267, 11 lines
- `tests/autopilot/test_controller_integration.py`
  - `prd_text` — line 33, 3 lines
  - `make_buckets` — line 38, 5 lines
  - `bucket_of` — line 45, 2 lines
  - `record` — line 49, 2 lines
  - `spec` — line 53, 6 lines
  - `ManualSessionIntegrationTest.setUp` — line 64, 3 lines
  - `ManualSessionIntegrationTest.open_workflow` — line 70, 4 lines
  - `ManualSessionIntegrationTest.envelope` — line 75, 8 lines
  - `ManualSessionIntegrationTest.submit` — line 84, 2 lines
  - `ManualSessionIntegrationTest.call` — line 87, 10 lines
  - `ManualSessionIntegrationTest.refuse` — line 98, 9 lines
  - `ManualSessionIntegrationTest.acquire` — line 108, 6 lines
  - `ManualSessionIntegrationTest.test_manual_session_handoff` — line 117, 40 lines
  - `ManualSessionIntegrationTest.assert_complete_refused` — line 160, 4 lines
  - `ManualSessionIntegrationTest.test_false_success_no_advance` — line 165, 27 lines
  - `ManualSessionIntegrationTest.test_drained_vs_ineligible` — line 195, 29 lines
  - `ManualSessionIntegrationTest.test_job_claim_exclusive_and_record_exit_replay_through_apply` — line 227, 32 lines
  - `ManualSessionIntegrationTest.test_jobs_module_imports_no_spawn` — line 260, 16 lines
- `tests/autopilot/test_controller_lifecycle.py`
  - `ParseTest.test_reads_every_declared_field_from_the_frontmatter_block` — line 43, 11 lines
  - `ParseTest.test_fills_absent_fields_with_defaults` — line 55, 6 lines
  - `ParseTest.test_missing_block_defaults_with_malformed_warning` — line 62, 4 lines
  - `ParseTest.test_closing_fence_beyond_head_window_is_malformed` — line 67, 3 lines
  - `ParseTest.test_invalid_values_keep_defaults_and_warn` — line 71, 8 lines
  - `OverwriteWarningsTest.test_flags_only_values_that_replace_a_different_prior_value` — line 82, 5 lines
  - `OverwriteWarningsTest.test_unchanged_and_new_keys_are_silent` — line 88, 3 lines
  - `CommandForTest.test_returns_unquoted_eligibility_command` — line 94, 2 lines
  - `CommandForTest.test_strips_only_one_layer_of_matching_quotes` — line 97, 4 lines
  - `CommandForTest.test_returns_none_when_absent` — line 102, 4 lines
  - `prd_text` — line 118, 3 lines
  - `make_root` — line 123, 11 lines
  - `make_store` — line 136, 11 lines
  - `work` — line 149, 4 lines
  - `request` — line 155, 8 lines
  - `run` — line 165, 2 lines
  - `bucket_of` — line 169, 2 lines
  - `rejected` — line 173, 6 lines
  - `test_select_eligible_reports_drained_with_no_skips_when_queues_are_empty` — line 181, 4 lines
  - `test_select_eligible_distinguishes_ineligible_backlog_from_an_empty_one` — line 187, 13 lines
  - `test_select_eligible_takes_wip_before_a_lower_backlog_number` — line 202, 5 lines
  - `test_select_eligible_runs_checks_from_project_root_and_skips_unmet` — line 209, 10 lines
  - `test_evaluate_reports_a_check_that_cannot_answer_as_minus_one` — line 221, 3 lines
  - `test_enter_picks_wip_before_backlog_and_moves_nothing` — line 226, 12 lines
  - `test_enter_moves_the_lowest_backlog_sequence_into_wip` — line 240, 9 lines
  - `test_enter_never_reoffers_a_completed_prd` — line 251, 7 lines
  - `test_enter_rejects_when_every_candidate_is_already_completed` — line 260, 5 lines
  - `test_enter_replay_returns_the_cached_response_on_a_digest_match` — line 267, 22 lines
  - `test_enter_replay_returns_the_cached_response_on_a_digest_match.seed` — line 275, 4 lines
  - `test_handoff_applies_the_known_transition_rows` — line 291, 12 lines
  - `test_handoff_rejects_unknown_pairs_and_mismatched_evidence` — line 305, 9 lines
  - `test_handoff_requires_recovery_idle` — line 316, 10 lines
  - `test_handoff_requires_recovery_idle.stamp` — line 320, 2 lines
  - `test_false_success_cannot_complete_without_review` — line 331, 6 lines
  - `test_drained_build_reaches_done_but_still_cannot_complete` — line 339, 8 lines
  - `test_complete_rejects_without_an_active_prd` — line 349, 4 lines
  - `test_complete_after_review_moves_once_and_records_the_prd` — line 355, 13 lines
  - `test_reset_prd_fields_preserves_batch_and_clears_per_prd_fields` — line 370, 12 lines
  - `LifecycleProtocolTest.setUp` — line 390, 6 lines
  - `LifecycleProtocolTest.call` — line 397, 8 lines
  - `LifecycleProtocolTest.test_enter_handoff_and_complete_dispatch_and_cache_receipts` — line 406, 19 lines
  - `LifecycleProtocolTest.test_lifecycle_rejections_change_no_private_state_or_bucket` — line 426, 15 lines
  - `LifecycleProtocolTest.test_pending_owner_intent_refuses_saga_and_reducer_operations` — line 442, 11 lines
- `tests/autopilot/test_controller_scope.py`
  - `git` — line 20, 5 lines
  - `project` — line 28, 5 lines
  - `test_scope_file_absent_is_none_and_read_does_not_create_it` — line 35, 6 lines
  - `test_scope_file_is_per_worktree` — line 46, 22 lines
  - `test_scope_file_reads_v1_names_comments_whitespace_and_empty_scope` — line 80, 9 lines
  - `test_scope_file_invalid_line_errors_name_path_and_physical_line` — line 109, 12 lines
  - `test_scope_file_read_errors_raise_scope_error` — line 124, 20 lines
  - `test_scope_file_read_errors_raise_scope_error.deny_scope_read` — line 136, 4 lines
  - `test_scope_file_git_inspection_failure_is_not_treated_as_absence` — line 147, 15 lines
  - `test_scope_file_write_replaces_atomically_with_sorted_unique_names` — line 164, 28 lines
  - `test_scope_file_write_replaces_atomically_with_sorted_unique_names.inspect_replace` — line 171, 7 lines
  - `test_scope_file_invalid_write_preserves_existing_scope` — line 198, 9 lines
  - `test_scope_file_write_failure_preserves_existing_scope` — line 209, 13 lines
  - `test_scope_file_write_failure_preserves_existing_scope.deny_replace` — line 215, 2 lines
  - `test_filter_keeps_only_exact_scoped_names_in_both_queues` — line 225, 11 lines
  - `test_filter_empty_or_unmatched_scope_leaves_no_candidates` — line 240, 7 lines
  - `test_filter_unscoped_main_checkout_preserves_both_queues` — line 249, 5 lines
  - `test_filter_unscoped_linked_worktree_keeps_sole_wip_and_never_pulls_backlog` — line 257, 7 lines
  - `test_filter_unscoped_linked_worktree_refuses_multiple_wip` — line 270, 6 lines
  - `test_scope_file_comment_ends_only_at_physical_newline` — line 279, 8 lines
  - `test_scope_file_error_after_comment_uses_physical_line_number` — line 290, 12 lines
  - `test_scope_file_path_keeps_symlink_at_git_path` — line 304, 8 lines
  - `test_scope_file_write_replaces_symlink_and_preserves_target` — line 314, 14 lines
  - `linked_project` — line 334, 6 lines
  - `selection_candidates` — line 342, 7 lines
  - `selection_tree` — line 351, 4 lines
  - `test_scoped_worktree_picks_only_scoped_backlog_prd` — line 362, 20 lines
  - `test_scoped_worktree_picks_only_scoped_prd` — line 384, 11 lines
  - `test_scoped_selection_uses_lowest_sequence_then_filename_within_queue` — line 398, 17 lines
  - `test_scope_with_two_prds_runs_lowest_scoped_first` — line 417, 23 lines
  - `test_scoped_selection_keeps_wip_first_even_when_backlog_number_is_lower` — line 442, 12 lines
  - `test_main_checkout_selection_unchanged` — line 459, 12 lines
  - `test_main_checkout_honours_scope` — line 474, 9 lines
  - `test_unscoped_worktree_refuses_two_wip` — line 490, 16 lines
  - `test_unscoped_worktree_single_wip_selected` — line 509, 13 lines
  - `test_unscoped_worktree_never_pulls_backlog` — line 527, 9 lines
  - `test_scope_entry_in_done_is_ignored` — line 539, 14 lines
  - `test_empty_scope_file_drains` — line 556, 12 lines
  - `test_scoped_selection_filters_before_eligibility_and_runs_scoped_gate_at_root` — line 572, 36 lines
  - `test_scoped_selection_preserves_eligibility_timeout_note` — line 611, 18 lines
  - `test_scoped_selection_invalid_scope_fails_before_eligibility` — line 631, 11 lines
  - `test_selection_git_inspection_failure_fails_closed` — line 644, 6 lines
- `tools/autopilot/source-map.json` — skipped (non-python)

## Tautological test shapes (computed, do not re-judge)

Each `[MECH]` line is a test whose shape cannot fail as written. Raise
it; step 6 adds any line the table lacks. `mech-check` is the finder.


Checked 70 test function(s) in 3 test file(s).

## Fail-first replay (computed, do not re-judge)

Touched tests from HEAD, run against the pre-change code at `f2358090f7cf`
(HEAD's test files overlaid on a base worktree). A test that passes there
does not pin this change. A behavior-preserving refactor's tests pass by
design, so weigh the PRD's intent before raising one. `mech-check` is the finder.


Replay: 5 touched test(s) ran, 5 failed against base, 0 passed; 1 test file(s) could not be collected at base (their tests fail there). Command: uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest

## Context Pack

Pack file: /Users/bob/git/src/worktrees/agent-plugins/ap00085-worktree-prd-scope/docs/dev/project-management/autopilot/reports/00085-review-1/engram-pack-ap00085-c1-20261129.md

### Findings precedent

- findings:/Users/bob/git/src/github.com/buvis/agent-plugins/docs/dev/project-management/reviews/00004-artifact-state-contract-review-01.md
  | F20 | [2/4] | 🟡 | `workspace_config` is a one-line pass-through to `load_config`, kept for the design's interface name | plugins/specflow/skills/spec-workflow/scripts/specflow_helper/checks.py:107 | T-028 | ALICE, CARL |

- findings:/Users/bob/git/src/github.com/buvis/agent-plugins/docs/dev/project-management/reviews/00004-artifact-state-contract-review-01.md
  4. Accept: rely on the agent never recording such an approval (WF-002.7 is agent behaviour). Benefit: no change. Drawback: no tool backstop.

- findings:/Users/bob/git/src/github.com/buvis/agent-plugins/docs/dev/project-management/reviews/00004-artifact-state-contract-review-01.md
  - **Options:** (1, **Recommended**) Reword STATE-003.4 to "the helper writes no approval; it may compute the values the agent records". S. Against: it touches approved requirements. (2) Drop `approvedAt` and `workflowVersion` from `hash --json`. S; the agent then assembles more. (3) Accept as is.

- findings:/Users/bob/git/src/github.com/buvis/agent-plugins/docs/dev/project-management/reviews/00004-artifact-state-contract-review-07.md
  Tests: 357 passed, 0 failed, 0 skipped (suite run this cycle)

- findings:/Users/bob/git/src/github.com/buvis/agent-plugins/docs/dev/project-management/reviews/00004-artifact-state-contract-review-11.md
  - F1, confirmed by calling `unheld_citations` directly. Conforming lines pass: `REQ-001, REQ-002`; `REQ-001 criteria 1, 2; REQ-002 criterion 1`; `REQ-001.2`; the cross-spec `00004 WF-004 criterion 8`; Kiro's `1.1, 2.1`. Stray text fails: `criteria 1 and 2` and `criteria 1-2` cite `2`; `(see design §3)` cites `3`; `(T-003 covers the rest)` cites `T-003`; `decided 2026-10-14` cites `2026`, `10` and `14`; `criteria 1,  2` with two spaces, a tab, or ` ,` cites `2`. Typos pass: `REQ-0010` and `REQ-001a` beside a defined `REQ-001` are read as `REQ-001` (the ID alternative has no trailing boundary), while `traced_ids` ignores both tokens. The contract (`references/artifact-contract.md:98,105,122`) prescribes comma or semicolon lists only, so every false positive needs a line outside the contract grammar; the false negative does not.

- findings:/Users/bob/git/src/github.com/buvis/agent-plugins/docs/dev/project-management/reviews/00005-behavior-rules-review-01.md
  # Review: 00005-behavior-rules

- findings:/Users/bob/git/src/github.com/buvis/agent-plugins/docs/dev/project-management/reviews/00006-runtime-skill-review-01.md
  No reviewer found a 🔴. One 🟠 survives the lead's checks: SR-SKL-015 tells the agent to report fields that `status --json` does not hold while computing nothing (F3, 2/4). Five more 🟠 lines were downgraded to 🟡 with the evidence under "Lead's checks": each names a real wording or edge-case defect, but none breaks a required behavior. Three reviewers agree that `sketch_screens` is over the 50-line limit (F1) and that the README is stale (F2). The other confirmed defects are session and rule gaps: the `shared-dialogue` session approves over open markers without a named acceptance (F14), `bugfix-task-order` is looser than the design table says (F13), WF-002.8 is implemented in one phase (F10), the 2.x clause pattern accepts a preservation clause (F11), and a secret pasted into the first message reaches `idea.md` verbatim (F12).

- findings:/Users/bob/git/src/github.com/buvis/agent-plugins/docs/dev/project-management/reviews/00012-autopilot-package-contract-v1-review-01.md
  # Review: 00012-autopilot-package-contract-v1

- findings:/Users/bob/git/src/github.com/buvis/agent-plugins/docs/dev/project-management/reviews/00012-autopilot-package-contract-v1-review-02.md
  autocodex_blake_anthropic_receipt: /Users/bob/git/src/github.com/buvis/agent-plugins/docs/dev/tmp/blake-output-ap00012-c2.txt.receipt.json

## Test gate

Tests: 2460 passed, 0 failed, 0 skipped (suite run this cycle)
