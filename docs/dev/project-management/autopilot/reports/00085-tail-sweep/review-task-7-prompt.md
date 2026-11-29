
You are Pat, the per-task code reviewer. Review the single task's committed
diff below. This review is READ-ONLY: report findings, change nothing.

## Task

Subject: [D1] Tail sweep: plugins/autopilot/controller/autopilot_state/scope.py


Description:
### Findings (verbatim)
- 🟡 plugins/autopilot/controller/autopilot_state/scope.py:56: A scope file that is a dangling symlink reads as an absent scope. `path.read_text` raises `FileNotFoundError` for a symlink whose target is missing, and `read_scope` returns `None`. The main checkout then runs unscoped selection, and `scope show` prints `"scope": null`. Symlinked scope files are a supported case (see `test_scope_file_path_keeps_symlink_at_git_path`), and the design says unreadable files must fail closed. Fix: on `FileNotFoundError`, raise `ScopeError` when `path.is_symlink()` is true, and add a test for it (found by: ALICE, BOB)
- 🟡 plugins/autopilot/controller/autopilot_state/scope.py:56: `read_scope` uses `Path.read_text`, which turns a lone `\r` into a newline. `# note\r00002-x.md` then activates `00002-x.md` and shifts error line numbers. This contradicts the CHANGELOG claim "tied to physical newlines" and differs from readers of the public format that split only on LF. (found by: ALICE, BOB)


Acceptance criteria:
Every quoted finding no longer reproduces. All committed tests pass. Preserve the absent/empty distinction, symlink behavior and file permission errors. The original test's permission mock was moved from Path.read_text to the external Path.open boundary on Python 3.12, preserving every failure assertion.


## Diff under review

```diff
diff --git a/plugins/autopilot/CHANGELOG.md b/plugins/autopilot/CHANGELOG.md
index 7fa0c92..7c24942 100644
--- a/plugins/autopilot/CHANGELOG.md
+++ b/plugins/autopilot/CHANGELOG.md
@@ -10,7 +10,7 @@
 
 - **autopilot**: Allow scope commands with an explicit project root when the current directory is unavailable.
 - **autopilot**: Apply each checkout's PRD scope before eligibility checks, refuse ambiguous unscoped worktrees, and report the active scope with each selection.
-- **autopilot**: Keep scope comments and error line numbers tied to physical newlines, and replace a scope-file symlink without changing its target.
+- **autopilot**: Keep scope comments and error line numbers tied to physical LF newlines, preserve lone carriage returns, reject dangling scope-file symlinks, and replace a scope-file symlink without changing its target.
 - **autopilot**: Bash guards no longer treat a commit message, search pattern or test filter that names `push` as a push, allow the extensionless meta keepers `upstream-cursor` and `ecc-cursor`, and refuse a redirect write onto a bare `prds/<stage>` path. A Gemini job's `-p` prompt now carries the runnable `--bind-job` command. `--resolve-roles` blocks an implementor whose host bundle does not intercept a required duty.
 
 ### Added
diff --git a/plugins/autopilot/controller/autopilot_state/scope.py b/plugins/autopilot/controller/autopilot_state/scope.py
index c21f2cb..c71911f 100644
--- a/plugins/autopilot/controller/autopilot_state/scope.py
+++ b/plugins/autopilot/controller/autopilot_state/scope.py
@@ -53,8 +53,11 @@ def read_scope(root: Path) -> frozenset[str] | None:
     """Read exact PRD names, distinguishing an absent scope from an empty one."""
     path = scope_path(root)
     try:
-        content = path.read_text(encoding="utf-8")
-    except FileNotFoundError:
+        with path.open(encoding="utf-8", newline="") as source:
+            content = source.read()
+    except FileNotFoundError as exc:
+        if path.is_symlink():
+            raise ScopeError(f"cannot read autopilot scope file {path}: {exc}") from exc
         return None
     except (OSError, UnicodeError) as exc:
         raise ScopeError(f"cannot read autopilot scope file {path}: {exc}") from exc
diff --git a/tests/autopilot/test_controller_scope.py b/tests/autopilot/test_controller_scope.py
index 997f906..a9bee0f 100644
--- a/tests/autopilot/test_controller_scope.py
+++ b/tests/autopilot/test_controller_scope.py
@@ -32,6 +32,32 @@ def test_scope_file_absent_is_none_and_read_does_not_create_it(project: Path) ->
     assert not expected.exists()
 
 
+@pytest.mark.parametrize("target_name", ["missing scope", "another scope target"])
+def test_scope_file_dangling_symlink_raises_and_valid_symlink_reads_target(
+    project: Path, tmp_path: Path, target_name: str, monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    path = project / ".git" / "autopilot-scope"
+    target = tmp_path / target_name
+    monkeypatch.chdir(tmp_path)
+    assert scope.read_scope(project) is None
+    path.symlink_to(target)
+    with pytest.raises(scope.ScopeError) as caught:
+        scope.read_scope(project)
+    assert str(path) in str(caught.value)
+    assert path.is_symlink() and path.readlink() == target
+    assert not target.exists()
+    contents = b" 00001-allowed.md\r\n\t00002-allowed-more.md\t\n"
+    target.write_bytes(contents)
+    assert scope.read_scope(project) == frozenset({
+        "00001-allowed.md", "00002-allowed-more.md",
+    })
+    assert path.is_symlink() and target.read_bytes() == contents
+    target.write_bytes(b"")
+    assert scope.read_scope(project) == frozenset()
+    path.unlink()
+    assert scope.read_scope(project) is None
+
+
 @pytest.mark.parametrize("main_name,linked_name", [
     ("primary tree", "linked tree"), ("linked tree", "another lane"),
 ])
@@ -138,14 +164,14 @@ def test_scope_file_read_errors_raise_scope_error(
         path.mkdir()
     else:
         path.write_text("00005-valid.md\n", encoding="utf-8")
-        read_text = Path.read_text
+        open_file = Path.open
 
-        def deny_scope_read(file: Path, *args: object, **kwargs: object) -> str:
+        def deny_scope_read(file: Path, *args: object, **kwargs: object) -> object:
             if file == path:
                 raise PermissionError("scope read denied")
-            return read_text(file, *args, **kwargs)
+            return open_file(file, *args, **kwargs)
 
-        monkeypatch.setattr(Path, "read_text", deny_scope_read)
+        monkeypatch.setattr(Path, "open", deny_scope_read)
     with pytest.raises(scope.ScopeError):
         scope.read_scope(project)
 
@@ -308,6 +334,57 @@ def test_scope_file_error_after_comment_uses_physical_line_number(
     assert path.read_text(encoding="utf-8") == text
 
 
+@pytest.mark.parametrize("allowed,commented", [
+    ("00001-allowed.md", "00001-allowed-more.md"),
+    ("00009-other.md", "00009-other-copy.md"),
+])
+def test_scope_file_lone_cr_in_comment_does_not_activate_name(
+    project: Path, allowed: str, commented: str,
+) -> None:
+    path = project / ".git" / "autopilot-scope"
+    contents = (f"  # comment\r{commented}\r\n  {allowed}  \r\n"
+                "\t00003-second.md\t\n").encode("utf-8")
+    path.write_bytes(contents)
+    assert scope.read_scope(project) == frozenset({allowed, "00003-second.md"})
+    assert path.read_bytes() == contents
+
+
+@pytest.mark.parametrize("prefix,line", [
+    ("# comment\r00002-comment-only.md\n", 2),
+    ("# comment\r00008-comment-only.md\r\n\n00001-allowed.md\r\n", 4),
+])
+def test_scope_file_error_after_lone_cr_comment_uses_physical_lf_line(
+    project: Path, prefix: str, line: int,
+) -> None:
+    path = project / ".git" / "autopilot-scope"
+    contents = f"{prefix}invalid-name\n".encode("utf-8")
+    path.write_bytes(contents)
+    with pytest.raises(scope.ScopeError) as caught:
+        scope.read_scope(project)
+    assert str(caught.value) == (
+        f"autopilot scope file {path} line {line} is not a PRD file name: invalid-name"
+    )
+    assert path.read_bytes() == contents
+
+
+@pytest.mark.parametrize("invalid,prefix,line", [
+    ("00003-valid.md\r00004-other.md", "# header\n", 2),
+    ("00007-va\rlid.md", "# header\r\n\n00001-allowed.md\r\n", 4),
+])
+def test_scope_file_lone_cr_inside_name_is_invalid_on_physical_lf_line(
+    project: Path, invalid: str, prefix: str, line: int,
+) -> None:
+    path = project / ".git" / "autopilot-scope"
+    contents = f"{prefix}  {invalid}\t\n00009-later.md\n".encode("utf-8")
+    path.write_bytes(contents)
+    with pytest.raises(scope.ScopeError) as caught:
+        scope.read_scope(project)
+    assert str(caught.value) == (
+        f"autopilot scope file {path} line {line} is not a PRD file name: {invalid}"
+    )
+    assert path.read_bytes() == contents
+
+
 def test_scope_file_path_keeps_symlink_at_git_path(project: Path, tmp_path: Path) -> None:
     path = project / ".git" / "autopilot-scope"
     target = tmp_path / "scope target"

```

## Recorded verification

The task's tests were run before this review. This is what they reported:

Command: uv run --no-project --python 3.12 --with-requirements tools/autopilot/requirements-test.txt python -m pytest tests/autopilot/test_controller_scope.py -q --tb=line
Committed red check before production edit: 8 failed, 193 passed in 13.20s, exit 1.
Tess permission-boundary correction retained all eight failures and 193 passes.
Worker final run: 201 passed in 12.71s, exit 0.
Coordinator post-commit run: 201 passed in 12.82s, exit 0.
Test quality: behavior names, real assertions, error edges, near-misses, multiple values and external-boundary plumbing verified. Shape checker no MECH findings. Test style, final style, split hygiene and reflow all exit 0. Self-deslop skipped:trivial (implementation net +3 lines).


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


