CLOSURE | resolved | 🟡 scope.py:56 "A scope file that is a dangling symlink reads as an absent scope... `read_scope` returns `None`" | The `except FileNotFoundError as exc:` branch now raises `ScopeError` when `path.is_symlink()` is true. `is_symlink()` uses lstat, so a dangling link is caught, and a truly absent path still returns `None`. `test_scope_file_dangling_symlink_raises_and_valid_symlink_reads_target` covers the dangling, valid, empty-target and removed-link cases.

CLOSURE | resolved | 🟡 scope.py:56 "`read_scope` uses `Path.read_text`, which turns a lone `\r` into a newline" | `path.open(encoding="utf-8", newline="")` replaces `read_text`, so universal-newline translation is off and a lone `\r` reaches the parser unchanged. The three new lone-CR tests cover comment, error-line and in-name cases. The recorded red check showed 8 failures before the production edit and 201 passes after.

NO FINDINGS
