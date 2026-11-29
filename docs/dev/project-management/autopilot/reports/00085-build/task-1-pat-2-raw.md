Both findings are resolved by this delta.

- **MEDIUM (`scope.py:56`):** The loop now iterates `content.split("\n")`, so `\u2028` and `\f` no longer end a line. `read_text` already normalizes `\r\n` and `\r`, so line numbers stay physical. The new tests `test_scope_file_comment_ends_only_at_physical_newline` and `test_scope_file_error_after_comment_uses_physical_line_number` cover both separators.
- **LOW (`scope.py:33`):** `_git_path` now returns `.absolute()` and no longer calls `.resolve()`. `scope_path` therefore keeps the symlink path, and `os.replace` swaps the link itself. The two new symlink tests assert this: the target bytes are unchanged and the path is no longer a symlink after `write_scope`. `is_linked_worktree` still resolves both git dirs before comparing, so that comparison is unaffected.

The delta adds no new findings.

NO FINDINGS
