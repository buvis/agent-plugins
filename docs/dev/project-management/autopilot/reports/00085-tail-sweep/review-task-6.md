CLOSURE | resolved | `git`, `selection_tree`, `ROOT` and `CONTROLLER` are byte-identical copies in both test modules | The diff deletes all four from `test_controller_scope.py` and `scope_command_cases.py`. They now live once in `scope_test_helpers.py`, and both modules import `CONTROLLER, git, selection_tree` from it. `ROOT` now exists only as the base for `CONTROLLER`.

CLOSURE | resolved | The PRD names the test `test_scope_file_invalid_line_errors`, but it exists only as `test_scope_file_invalid_line_errors_name_path_and_physical_line` | The diff renames the function to `def test_scope_file_invalid_line_errors(`. Its parametrization and body are unchanged.

CLOSURE | resolved | The test creates only one linked worktree, so linked-to-linked isolation is not pinned | The diff adds `second_linked` as a second linked worktree. It asserts three distinct scope paths and a separate read and write for each. After `write_scope(second_linked, [])`, it asserts that `project` and `linked` keep their scopes and `second_linked` reads `frozenset()`.

NO FINDINGS

The failed split-hygiene stamp ("UNUSED CONTROLLER") is consistent with the diff: `CONTROLLER` is imported and used by both modules, and `test_controller_scope.py` uses it for `sys.path.insert`. The recorded 193 passes agree.
