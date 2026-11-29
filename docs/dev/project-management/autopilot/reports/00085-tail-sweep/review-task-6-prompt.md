
You are Pat, the per-task code reviewer. Review the single task's committed
diff below. This review is READ-ONLY: report findings, change nothing.

## Task

Subject: [D1] Tail sweep: tests/autopilot/test_controller_scope.py


Description:
### Findings (verbatim)
- 🟡 tests/autopilot/test_controller_scope.py:20: `git`, `selection_tree`, `ROOT` and `CONTROLLER` are byte-identical copies in both test modules. (found by: ALICE, BOB)
- ⚪ tests/autopilot/test_controller_scope.py:109: The PRD names the test `test_scope_file_invalid_line_errors`, but it exists only as `test_scope_file_invalid_line_errors_name_path_and_physical_line`. The `-k` filter still matches, but the PRD's named-symbol list does not (found by: ALICE, BLAKE, BOB)
- 🟡 tests/autopilot/test_controller_scope.py:46: The PRD isolation scenario says a scope must not be seen by the main checkout "or a second worktree". The test creates only one linked worktree, so linked-to-linked isolation is not pinned. (found by: BLAKE, BOB)


Acceptance criteria:
Every quoted finding no longer reproduces. Preserve existing assertions and all test behavior.


## Diff under review

```diff
diff --git a/tests/autopilot/scope_command_cases.py b/tests/autopilot/scope_command_cases.py
index fc64a5b..a771fcd 100644
--- a/tests/autopilot/scope_command_cases.py
+++ b/tests/autopilot/scope_command_cases.py
@@ -11,22 +11,7 @@ from pathlib import Path
 import pytest
 
 from autopilot_state import scope
-
-ROOT = Path(__file__).resolve().parents[2]
-CONTROLLER = ROOT / "plugins" / "autopilot" / "controller"
-
-
-def git(root: Path, *args: str) -> str:
-    return subprocess.run(
-        ["git", "-C", str(root), *args], check=True, capture_output=True,
-        text=True, timeout=30,
-    ).stdout.strip()
-
-
-def selection_tree(root: Path) -> dict[str, bytes]:
-    return {str(path.relative_to(root)): path.read_bytes()
-            for path in root.rglob("*")
-            if path.is_file() and ".git" not in path.relative_to(root).parts}
+from scope_test_helpers import CONTROLLER, git, selection_tree
 
 
 def run_scope_command(root: Path, *args: str, cwd: Path | None = None,
diff --git a/tests/autopilot/scope_test_helpers.py b/tests/autopilot/scope_test_helpers.py
new file mode 100644
index 0000000..783ac33
--- /dev/null
+++ b/tests/autopilot/scope_test_helpers.py
@@ -0,0 +1,22 @@
+"""Shared helpers for scope file, selection, and command tests."""
+
+from __future__ import annotations
+
+import subprocess
+from pathlib import Path
+
+ROOT = Path(__file__).resolve().parents[2]
+CONTROLLER = ROOT / "plugins" / "autopilot" / "controller"
+
+
+def git(root: Path, *args: str) -> str:
+    return subprocess.run(
+        ["git", "-C", str(root), *args], check=True, capture_output=True,
+        text=True, timeout=30,
+    ).stdout.strip()
+
+
+def selection_tree(root: Path) -> dict[str, bytes]:
+    return {str(path.relative_to(root)): path.read_bytes()
+            for path in root.rglob("*")
+            if path.is_file() and ".git" not in path.relative_to(root).parts}
diff --git a/tests/autopilot/test_controller_scope.py b/tests/autopilot/test_controller_scope.py
index 1fe55d5..997f906 100644
--- a/tests/autopilot/test_controller_scope.py
+++ b/tests/autopilot/test_controller_scope.py
@@ -3,27 +3,19 @@
 from __future__ import annotations
 
 import os
-import subprocess
 import sys
 from datetime import datetime, timedelta
 from pathlib import Path
 
 import pytest
 
-ROOT = Path(__file__).resolve().parents[2]
-CONTROLLER = ROOT / "plugins" / "autopilot" / "controller"
+from scope_test_helpers import CONTROLLER, git, selection_tree
+
 sys.path.insert(0, str(CONTROLLER))
 
 from autopilot_state import lifecycle, scope
 
 
-def git(root: Path, *args: str) -> str:
-    return subprocess.run(
-        ["git", "-C", str(root), *args], check=True, capture_output=True,
-        text=True, timeout=30,
-    ).stdout.strip()
-
-
 @pytest.fixture
 def project(tmp_path: Path) -> Path:
     root = tmp_path / "project root"
@@ -51,20 +43,35 @@ def test_scope_file_is_per_worktree(
         "commit", "--allow-empty", "-m", "test: initialize scope fixture")
     linked = tmp_path / linked_name
     git(project, "worktree", "add", "-b", "feature/scope-test", str(linked))
+    second_linked = tmp_path / "second linked tree"
+    git(project, "worktree", "add", "-b", "feature/second-scope-test", str(second_linked))
     main_path = scope.scope_path(project)
     linked_path = scope.scope_path(linked)
+    second_linked_path = scope.scope_path(second_linked)
     assert main_path == project / ".git" / "autopilot-scope"
     assert linked_path == Path(git(linked, "rev-parse", "--git-path", "autopilot-scope"))
     assert linked_path.is_absolute() and linked_path != main_path
+    assert second_linked_path == Path(git(second_linked, "rev-parse", "--git-path", "autopilot-scope"))
+    assert second_linked_path.is_absolute()
+    assert len({main_path, linked_path, second_linked_path}) == 3
     assert scope.is_linked_worktree(project) is False
     assert scope.is_linked_worktree(linked) is True
+    assert scope.is_linked_worktree(second_linked) is True
     assert scope.read_scope(linked) is None
+    assert scope.read_scope(second_linked) is None
     assert scope.write_scope(project, ["00001-main.md"]) == main_path
     assert scope.write_scope(linked, ["00002-linked.md"]) == linked_path
+    assert scope.write_scope(second_linked, ["00003-second-linked.md"]) == second_linked_path
     assert scope.read_scope(project) == frozenset({"00001-main.md"})
     assert scope.read_scope(linked) == frozenset({"00002-linked.md"})
+    assert scope.read_scope(second_linked) == frozenset({"00003-second-linked.md"})
+    assert scope.write_scope(second_linked, []) == second_linked_path
+    assert scope.read_scope(project) == frozenset({"00001-main.md"})
+    assert scope.read_scope(linked) == frozenset({"00002-linked.md"})
+    assert scope.read_scope(second_linked) == frozenset()
     assert git(project, "status", "--porcelain") == ""
     assert git(linked, "status", "--porcelain") == ""
+    assert git(second_linked, "status", "--porcelain") == ""
 
 
 @pytest.mark.parametrize("text,expected", [
@@ -106,7 +113,7 @@ def test_scope_file_reads_v1_names_comments_whitespace_and_empty_scope(
     ("# header\n\n00005-valid.md\n", 4),
     ("# header\n\n00005-valid.md\n# middle\n\n00007-valid.md\n\n", 8),
 ])
-def test_scope_file_invalid_line_errors_name_path_and_physical_line(
+def test_scope_file_invalid_line_errors(
     project: Path, invalid: str, prefix: str, line: int,
 ) -> None:
     path = project / ".git" / "autopilot-scope"
@@ -348,12 +355,6 @@ def selection_candidates(root: Path, **buckets: dict[str, str | None]) -> None:
             (directory / name).write_text(f"---\n{line}---\n# PRD\n", encoding="utf-8")
 
 
-def selection_tree(root: Path) -> dict[str, bytes]:
-    return {str(path.relative_to(root)): path.read_bytes()
-            for path in root.rglob("*")
-            if path.is_file() and ".git" not in path.relative_to(root).parts}
-
-
 @pytest.mark.parametrize("allowed,near_miss", [
     ("00005-own.md", "00005-own-more.md"),
     ("00009-other.md", "00001-other.md"),

```

## Recorded verification

The task's tests were run before this review. This is what they reported:

uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_controller_scope.py -q --tb=line
Worker run: 193 passed in 12.92s, exit 0.
Coordinator run: 193 passed in 12.89s, exit 0.
Style limits: exit 0.
Split hygiene: exit 1, UNUSED CONTROLLER in scope_test_helpers.py. Rejected as false positive: both changed test modules import and use CONTROLLER. Deleting it breaks test imports. Retain the honest failed gate stamp; no suppression or test weakening.


Judge only from this prompt: the diff above, the task text, and this recorded
result. Do not read other files, run commands, or re-run the tests. What is not
in this prompt is not evidence, and a finding you cannot ground in what is here
is one you should not report.

# Simplification Mandate (step 5.7 reviewer-prompt appendix)

Append this block **verbatim** to every per-task code-reviewer prompt (see
`SKILL.md` step 5.7). It ships inside the prompt, so it must stay
self-contained.

> Beyond bugs, actively hunt for simplification in the diff under review. For
> every added or changed file, ask "what would make this simpler to read
> without changing what it does?" and flag concrete behavior-preserving
> opportunities to: reduce complexity (needless indirection, dead branches,
> single-caller abstractions, nesting deeper than 4 levels, functions over 50
> lines); eliminate redundancy (logic duplicated within the diff or against
> existing code, a helper that reimplements a stdlib or existing utility);
> improve naming (names that state intent, no opaque abbreviations); and
> remove dead code. Follow CLAUDE.md / AGENTS.md conventions and the
> surrounding code's style.
>
> Report each concrete behavior-preserving simplification as a LOW finding,
> with file:line, the current shape, and the simpler replacement. LOW findings
> are carried to the PRD-level review, never retried here.
>
> Do not over-simplify: never propose a change that trades clarity for
> brevity, drops error handling, collapses a deliberate boundary, or removes a
> documented invariant. Simpler means easier to read and maintain, not shorter
> at any cost. If a change would alter behavior, it is out of scope — do not
> flag it.


## Reporting contract

Report one finding per line, in exactly this shape:

SEVERITY | file:line | issue | fix

Severities are CRITICAL, HIGH, MEDIUM, LOW.

Severity has a fixed meaning here, and it decides what happens next. MEDIUM is
reserved for a correctness or security defect this diff introduces that its own
tests do not catch: a wrong result, an unhandled error path, data loss,
injection, secret exposure, or a missing authorization check. Style, naming,
duplication, structure and maintainability are LOW, and so is every
behavior-preserving simplification, whatever its size. A LOW is noted and
carried to the PRD-level review; it is never retried in this loop.

If the diff has no findings, emit the literal line:

NO FINDINGS

## Closure verdicts (only when the description carries a findings block)

When the Description above contains a `### Findings (verbatim)` block, this is
a rework task and each quoted finding is a claim to check. Before your findings
lines, emit one verdict per quoted finding, in this shape:

CLOSURE | resolved|unresolved | <the finding, quoted> | <one line of evidence from the diff>

Judge each finding against the diff, not against the commit message and not
against how clean the code reads. A diff that improves the file while leaving
the quoted defect reachable is `unresolved`. Quote the line that resolves it,
or say what still reaches the defect. Emit a verdict for every quoted finding,
including ones you judge already fixed elsewhere.


