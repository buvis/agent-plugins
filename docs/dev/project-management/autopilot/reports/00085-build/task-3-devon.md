Broke the command tests with eight independent mutants. Each replaced only `main.py` temporarily. Restored exact original bytes:

`42675eb51c2e9353e09b291e88dcf64cc2ca4d77ffb03cbbacea36a053e6272e`

No other files changed. No commits. No permission denials.

All runs used exactly:

```text
uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_controller_scope.py -k command -q --tb=line
```

Wrong implementations, applied independently to a temporary working CLI baseline:

```python
# 1. Reject valid Unicode checkout paths.
if not str(root).isascii():
    parser.error("unsupported checkout path")

# 2. Ignore explicit roots for ordinary checkouts.
if (root / ".git").is_dir():
    root = Path.cwd()

# 3. Reject valid larger batches.
if len(names) > 4:
    parser.error("too many scope names")

# 4. Remove case-distinct names together.
active = {
    name for name in active
    if name.lower() not in {item.lower() for item in names}
}

# 5. Clear populated scopes when every requested removal is absent.
active = active.difference(names) if active.intersection(names) else set()

# 6. Clear scope on an idempotent add.
if set(names).issubset(active):
    active.clear()
else:
    active.update(names)

# 7. Return successful output after a failed write.
try:
    path = scope.write_scope(root, active)
except scope.ScopeError:
    path = scope.scope_path(root)
current = frozenset(active)

# 8. Follow a scope symlink and overwrite its target.
if path.is_symlink():
    path.resolve().write_text(
        "".join(name + "\n" for name in sorted(active)),
        encoding="utf-8",
    )
else:
    path = scope.write_scope(root, active)
```

Raw runner outcomes, in mutant order:

```text
1:
...............................................                          [100%]
47 passed, 132 deselected in 3.04s
exit_code: 0

2:
...............................................                          [100%]
47 passed, 132 deselected in 3.15s
exit_code: 0

3:
...............................................                          [100%]
47 passed, 132 deselected in 3.40s
exit_code: 0

4:
...............................................                          [100%]
47 passed, 132 deselected in 3.33s
exit_code: 0

5:
...............................................                          [100%]
47 passed, 132 deselected in 3.43s
exit_code: 0

6:
...............................................                          [100%]
47 passed, 132 deselected in 3.32s
exit_code: 0

7:
...............................................                          [100%]
47 passed, 132 deselected in 3.36s
exit_code: 0

8:
...............................................                          [100%]
47 passed, 132 deselected in 3.42s
exit_code: 0
```

Weak points:

1. `test_scope_command_add_remove_show` - rejects every Unicode checkout path - parameterize a root such as `projéct root` and require successful commands.
2. `test_scope_command_add_remove_show` - ignores explicit ordinary-checkout roots because explicit-root coverage uses only linked worktrees - test `(linked=False, explicit_root=True)` from a separate working directory.
3. `test_scope_command_add_remove_show` - rejects batches exceeding four names - add and remove at least five distinct valid names and assert the full scope.
4. `test_scope_command_add_remove_show` - removes names without case sensitivity - seed `00005-own.md` and `00005-OWN.md`, remove one, and assert the other remains.
5. `test_scope_command_remove_absent_scope_creates_deliberate_empty_scope` - clears a populated scope when all removal names are absent - remove only unmatched names from a populated scope and assert existing entries remain.
6. `test_scope_command_add_remove_show` - clears scope when adding names already present - repeat the same add command and assert unchanged scope membership.
7. `test_scope_command_surfaces_scope_errors_without_mutation` - reports successful persistence after a write failure because tested failures occur before writing - inject `write_scope` failure through an in-process `main()` call and require exit 2, empty stdout, and unchanged scope bytes.
8. `test_scope_command_add_remove_show` - overwrites a scope symlink target despite module-level symlink tests - invoke CLI add/remove against a scope symlink and assert the target bytes remain unchanged and the link becomes a regular scope file.
