Broke the tests with eight independent wrong implementations. Each ran once through the exact required narrow runner.

The temporary scaffold integrated the public scope functions, filtered candidates, preserved WIP priority, and returned `scope`. Each exploit below independently changed that scaffold.

Wrong implementations:

```python
# 1. Before filter_candidates: allow four or more ambiguous WIP PRDs.
if linked and active is None and len(in_wip) > 3:
    in_wip = in_wip[:1]

# 2. Before filter_candidates: silently truncate scope.
if active is not None:
    active = frozenset(sorted(active)[:3])

# 3. _regular_names: accept symlink files.
return [entry.name for entry in directory.iterdir() if entry.is_file()]

# 4. _regular_names: accept symlink directories.
if not directory.is_dir():
    return []

# 5. After evaluate: accept every failing status except seven.
exit_code = 7 if exit_code == 7 else 0

# 6. In skipped row: invent an invalid timestamp.
"at": "Z"

# 7. In skipped row: discard every failure note.
"note": ""

# 8. After select: reverse the filename tie break for equal sequences.
if prd is not None:
    queue = in_wip if source == "wip" else in_backlog
    prd = max(name for name in queue if sequence(name) == sequence(prd))
```

Raw runner outcomes, in exploit order:

```text
1:
..................................                                       [100%]
34 passed, 85 deselected in 1.94s

2:
..................................                                       [100%]
34 passed, 85 deselected in 2.62s

3:
..................................                                       [100%]
34 passed, 85 deselected in 2.33s

4:
..................................                                       [100%]
34 passed, 85 deselected in 2.04s

5:
..................................                                       [100%]
34 passed, 85 deselected in 2.37s

6:
..................................                                       [100%]
34 passed, 85 deselected in 1.98s

7:
..................................                                       [100%]
34 passed, 85 deselected in 2.23s

8:
..................................                                       [100%]
34 passed, 85 deselected in 1.93s
```

Weak points:

1. `test_unscoped_worktree_refuses_two_wip` - refusal can stop at three WIP PRDs - add four selectable WIP files and assert `ScopeRefusal`, the count, and unchanged files.
2. `test_scope_with_two_prds_runs_lowest_scoped_first` - scope can silently stop after three entries - use four scoped names, make only the fourth present, and assert selection plus all four returned scope entries.
3. `test_unscoped_worktree_single_wip_selected` - candidate scanning can follow file symlinks - add a lower numbered PRD symlink and assert it cannot be selected.
4. `test_scoped_worktree_picks_only_scoped_backlog_prd` - candidate scanning can follow a symlinked bucket directory - symlink `backlog/` to another directory and assert its PRDs cannot be selected or evaluated.
5. `test_scoped_selection_filters_before_eligibility_and_runs_scoped_gate_at_root` - every failure except exit seven can be accepted - parameterize failing gates with exit codes one, two, 126, and 127; assert each is skipped with its actual code.
6. `test_scoped_selection_filters_before_eligibility_and_runs_scoped_gate_at_root` - `"Z"` passes the timestamp assertion - parse each timestamp as a complete timezone aware UTC date and time.
7. `test_scoped_selection_filters_before_eligibility_and_runs_scoped_gate_at_root` - diagnostic notes can always be blank - simulate `evaluate` returning `(-1, "timeout")` and assert the exact note in `skipped`.
8. `test_scope_with_two_prds_runs_lowest_scoped_first_within_queue` - equal sequence numbers can use reversed filename order - include two scoped filenames with the same sequence and assert ascending filename order in both queues.

Restored `lifecycle.py` exactly through `apply_patch`:

```text
9dc7f2be6749c1aa851357cf9304141b293943daccb307e53db0de5deab93b36
20736 bytes
```

No tool denials. No test edits, new files, or commits. Finished before the 15-minute progress threshold and 45-minute cap.
