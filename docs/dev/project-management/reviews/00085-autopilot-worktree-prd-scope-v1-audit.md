# Decision Audit Log: 00085-autopilot-worktree-prd-scope-v1

PRD: `00085-autopilot-worktree-prd-scope-v1.md`
Started: 2026-11-29T16:41:43Z
Completed: 2026-11-29T16:41:43Z
Autonomous: 8  |  Deferred: 0  |  Doubts: 0

### [autonomous] 2026-11-29T16:41:43Z

**Decision**: A scope file that is a dangling symlink reads as an absent scope. `path.read_text` raises `FileNotFoundError` for a symlink whose target is missing, and `read_scope` returns `None`. The main checkout then runs unscoped selection, and `scope show` prints `"scope": null`. Symlinked scope files are a supported case (see `test_scope_file_path_keeps_symlink_at_git_path`), and the design says unreadable files must fail closed. Fix: on `FileNotFoundError`, raise `ScopeError` when `path.is_symlink()` is true, and add a test for it

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-11-29T16:41:43Z

**Decision**: `read_scope` uses `Path.read_text`, which turns a lone `\r` into a newline. `# note\r00002-x.md` then activates `00002-x.md` and shifts error line numbers. This contradicts the CHANGELOG claim "tied to physical newlines" and differs from readers of the public format that split only on LF.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-11-29T16:41:43Z

**Decision**: main.py repeats the scope grammar regex inline (`re.fullmatch(r"[0-9]{5}-[A-Za-z0-9_.-]+\.md", ...)`), so it can drift from `scope._PRD_NAME`. Its error, "invalid PRD file name", does not name the rejected basename. Separately, the `write_scope` error says "autopilot scope file <path> is not a PRD file name", which blames the file instead of the name. Fix: expose one validator in scope.py that raises a message naming the bad basename, call it for add and remove, and drop `import re`

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-11-29T16:41:43Z

**Decision**: CHANGELOG files three entries for the unreleased scope feature under "Fixed". These are the explicit-root/cwd entry, the "Apply each checkout's PRD scope…" entry and the physical-newline/symlink entry. Users will read them as fixes to released behavior. The second entry also repeats the Added "per-worktree PRD scope files…" entry. Fix: fold all three into the two Added bullets

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-11-29T16:41:43Z

**Decision**: `git`, `selection_tree`, `ROOT` and `CONTROLLER` are byte-identical copies in both test modules.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-11-29T16:41:43Z

**Decision**: The PRD names the test `test_scope_file_invalid_line_errors`, but it exists only as `test_scope_file_invalid_line_errors_name_path_and_physical_line`. The `-k` filter still matches, but the PRD's named-symbol list does not

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-11-29T16:41:43Z

**Decision**: The PRD isolation scenario says a scope must not be seen by the main checkout "or a second worktree". The test creates only one linked worktree, so linked-to-linked isolation is not pinned.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-11-29T16:41:43Z

**Decision**: R11 validator runtime verification

**Choice**: routed to verification

**Rationale**: python3 scripts/validate.py passed in review and is queued for the sweep mandatory verification; no duplicate task
