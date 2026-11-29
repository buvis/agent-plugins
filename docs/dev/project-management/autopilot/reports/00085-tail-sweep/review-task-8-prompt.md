
You are Pat, the per-task code reviewer. Review the single task's committed
diff below. This review is READ-ONLY: report findings, change nothing.

## Task

Subject: [D1] Tail sweep: plugins/autopilot/controller/main.py


Description:
### Findings (verbatim)
- 🟡 plugins/autopilot/controller/main.py:54: main.py repeats the scope grammar regex inline (`re.fullmatch(r"[0-9]{5}-[A-Za-z0-9_.-]+\.md", ...)`), so it can drift from `scope._PRD_NAME`. Its error, "invalid PRD file name", does not name the rejected basename. Separately, the `write_scope` error says "autopilot scope file <path> is not a PRD file name", which blames the file instead of the name. Fix: expose one validator in scope.py that raises a message naming the bad basename, call it for add and remove, and drop `import re` (found by: ALICE, BLAKE, BOB)


Acceptance criteria:
The quoted finding no longer reproduces. Validate names consistently in CLI add/remove and writer, use one grammar, preserve atomic no-write-on-invalid behavior, and name the rejected value without blaming the scope path. All committed tests pass.


## Diff under review

```diff
diff --git a/plugins/autopilot/CHANGELOG.md b/plugins/autopilot/CHANGELOG.md
index 7c24942..48a4fab 100644
--- a/plugins/autopilot/CHANGELOG.md
+++ b/plugins/autopilot/CHANGELOG.md
@@ -8,6 +8,7 @@
 
 ### Fixed
 
+- **autopilot**: Report the exact invalid PRD name consistently in scope commands and scope writes before changing the scope file.
 - **autopilot**: Allow scope commands with an explicit project root when the current directory is unavailable.
 - **autopilot**: Apply each checkout's PRD scope before eligibility checks, refuse ambiguous unscoped worktrees, and report the active scope with each selection.
 - **autopilot**: Keep scope comments and error line numbers tied to physical LF newlines, preserve lone carriage returns, reject dangling scope-file symlinks, and replace a scope-file symlink without changing its target.
diff --git a/plugins/autopilot/controller/autopilot_state/scope.py b/plugins/autopilot/controller/autopilot_state/scope.py
index c71911f..dd699ac 100644
--- a/plugins/autopilot/controller/autopilot_state/scope.py
+++ b/plugins/autopilot/controller/autopilot_state/scope.py
@@ -20,6 +20,12 @@ class ScopeRefusal(ScopeError):
     """An unscoped linked worktree has ambiguous work in progress."""
 
 
+def validate_name(name: str) -> None:
+    """Reject a requested name unless it is a complete PRD basename."""
+    if _PRD_NAME.fullmatch(name) is None:
+        raise ScopeError(f"invalid PRD file name: {name}")
+
+
 def _git_path(root: Path, *args: str) -> Path:
     try:
         result = subprocess.run(
@@ -77,12 +83,11 @@ def read_scope(root: Path) -> frozenset[str] | None:
 
 def write_scope(root: Path, names: Iterable[str]) -> Path:
     """Atomically replace this checkout's scope with sorted, unique PRD names."""
-    path = scope_path(root)
     unique_names = set()
     for name in names:
-        if _PRD_NAME.fullmatch(name) is None:
-            raise ScopeError(f"autopilot scope file {path} is not a PRD file name: {name}")
+        validate_name(name)
         unique_names.add(name)
+    path = scope_path(root)
     temporary = None
     try:
         try:
diff --git a/plugins/autopilot/controller/main.py b/plugins/autopilot/controller/main.py
index ee81999..e5eb6ed 100644
--- a/plugins/autopilot/controller/main.py
+++ b/plugins/autopilot/controller/main.py
@@ -1,7 +1,6 @@
 """Syntax-neutral entry point; reject unsupported Python before runtime imports."""
 
 import json
-import re
 import sys
 
 
@@ -50,9 +49,9 @@ def main() -> int:
             path = scope.scope_path(arguments.project_root)
             selected = scope.read_scope(arguments.project_root)
             if arguments.operation != "show":
+                for name in arguments.names:
+                    scope.validate_name(name)
                 requested = set(arguments.names)
-                if any(re.fullmatch(r"[0-9]{5}-[A-Za-z0-9_.-]+\.md", name) is None for name in requested):
-                    raise scope.ScopeError("invalid PRD file name")
                 current = set(selected or ())
                 selected = current | requested if arguments.operation == "add" else current - requested
                 path = scope.write_scope(arguments.project_root, selected)
diff --git a/tests/autopilot/scope_command_cases.py b/tests/autopilot/scope_command_cases.py
index a771fcd..4e1dfb8 100644
--- a/tests/autopilot/scope_command_cases.py
+++ b/tests/autopilot/scope_command_cases.py
@@ -163,6 +163,9 @@ def test_scope_command_invalid_names_never_change_scope(
     result = run_scope_command(project, operation, "00005-valid.md", invalid, "00009-last.md")
     assert result.returncode == 2 and result.stdout == ""
     assert result.stderr.strip() and "Traceback" not in result.stderr
+    assert f"invalid PRD file name: {invalid}\n" in result.stderr
+    assert "autopilot scope file" not in result.stderr
+    assert str(path) not in result.stderr
     assert path.read_bytes() == previous if existing else not path.exists()
     assert not (project / ".autopilot").exists()
 
diff --git a/tests/autopilot/test_scope_validation.py b/tests/autopilot/test_scope_validation.py
new file mode 100644
index 0000000..a4edbc4
--- /dev/null
+++ b/tests/autopilot/test_scope_validation.py
@@ -0,0 +1,81 @@
+"""Requested scope names share one public validation contract."""
+
+from __future__ import annotations
+
+import sys
+from pathlib import Path
+
+import pytest
+
+from scope_test_helpers import CONTROLLER, git
+
+sys.path.insert(0, str(CONTROLLER))
+
+from autopilot_state import scope
+
+
+VALID_NAMES = [
+    "00000-first.md", "99999-last.md", "00005-A_b.c-2.md",
+    "00005-own.md", "00005-own-more.md", "00005-OWN.md", "00001-_.-.md",
+]
+INVALID_NAMES = [
+    "", "0005-own.md", "000005-own.md", "x00005-own.md", "00005-.md",
+    "00005-own.md.bak", "folder/00005-own.md", "../00005-own.md",
+    "folder\\00005-own.md", "00005-own.MD", "00005-bad name.md",
+    " 00005-own.md", "00005-own.md ", "00005-own.md\n",
+    "00005-café.md", "００００５-own.md",
+]
+
+
+@pytest.mark.parametrize("name", VALID_NAMES)
+def test_validate_name_accepts_full_v1_basenames(name: str) -> None:
+    assert scope.validate_name(name) is None
+
+
+@pytest.mark.parametrize("name", INVALID_NAMES)
+def test_validate_name_reports_the_exact_rejected_value(name: str) -> None:
+    with pytest.raises(scope.ScopeError) as caught:
+        scope.validate_name(name)
+    assert str(caught.value) == f"invalid PRD file name: {name}"
+
+
+@pytest.mark.parametrize("root_name", ["project root", "projéct two"])
+@pytest.mark.parametrize("names", [
+    [], ["00005-own.md", "00005-own-more.md", "00005-OWN.md"],
+    ["99999-last.md", "00005-A_b.c-2.md", "00000-first.md"],
+])
+def test_write_scope_accepts_valid_lists_at_the_passed_root(
+    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, root_name: str, names: list[str],
+) -> None:
+    root = tmp_path / root_name
+    root.mkdir()
+    git(root, "init", "--initial-branch=master")
+    monkeypatch.chdir(tmp_path)
+    path = root / ".git" / "autopilot-scope"
+    assert scope.write_scope(root, names) == path
+    assert path.is_file()
+    assert path.read_bytes() == "".join(f"{name}\n" for name in sorted(names)).encode("utf-8")
+    assert not (tmp_path / ".git" / "autopilot-scope").exists()
+
+
+@pytest.mark.parametrize("invalid", INVALID_NAMES)
+@pytest.mark.parametrize("position", [0, 1, 2])
+@pytest.mark.parametrize("previous", [None, b"", b"# keep bytes\r\n00007-other.md\r\n"])
+def test_write_scope_rejects_the_whole_list_without_creating_or_changing_scope(
+    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, invalid: str,
+    position: int, previous: bytes | None,
+) -> None:
+    root = tmp_path / "project root"
+    root.mkdir()
+    git(root, "init", "--initial-branch=master")
+    monkeypatch.chdir(tmp_path)
+    path = root / ".git" / "autopilot-scope"
+    if previous is not None:
+        path.write_bytes(previous)
+    names = ["00005-own.md", "00009-last.md"]
+    names.insert(position, invalid)
+    with pytest.raises(scope.ScopeError) as caught:
+        scope.write_scope(root, names)
+    assert str(caught.value) == f"invalid PRD file name: {invalid}"
+    assert path.read_bytes() == previous if previous is not None else not path.exists()
+    assert not (tmp_path / ".git" / "autopilot-scope").exists()

```

## Recorded verification

The task's tests were run before this review. This is what they reported:

Command: uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_scope_validation.py tests/autopilot/test_controller_scope.py -q --tb=line
Worker pre-implementation: 187 failed, 187 passed in 15.71s, exit 1.
Coordinator committed red check: 187 failed, 187 passed in 15.83s, exit 1.
Worker final: 374 passed in 14.47s, exit 0.
Coordinator post-commit: 374 passed in 14.45s, exit 0.
Test shape, test style, final style, split hygiene and reflow exit 0. Manual quality review passed behavior, assertions, boundary/near-miss values, absent/empty/populated scope, whole-list atomic rejection and explicit-root plumbing. Self-deslop skipped:trivial, implementation net +5 lines.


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


