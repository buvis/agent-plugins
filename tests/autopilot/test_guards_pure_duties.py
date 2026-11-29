"""Tests for the five pure guard duties in guards.py.

Each duty decides from its own named context keys alone, denies with a reason
naming the duty and the missing input when a key is absent or mistyped, and
gives `{"ok": True}` no special meaning (missing_guard_refused).
"""

from __future__ import annotations

import importlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "plugins" / "autopilot" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

guards = importlib.import_module("guards")

GuardDuty = guards.GuardDuty

STORE = "docs/dev/project-management"

KNOWN_DIRS = frozenset(
    {
        "prds", "designs", "reviews", "plans", "autopilot", "meta", "discovery",
        "intake", "specs", "notes", "walkthroughs", "audit-results", "spikes",
    }
)  # fmt: skip
META_KEEPERS = (
    "project-capsule.md",
    "decisions.md",
    "troubleshooting.md",
    "assumptions.md",
    "agoge-profile.md",
    "ecc-cursor",
    "upstream-cursor",
)


def _run(duty, context):
    return guards.run_guard(duty, context, seam=None)


class _DutyTestCase(unittest.TestCase):
    duty: GuardDuty

    def assertAllowed(self, context) -> None:
        outcome = _run(self.duty, context)
        self.assertIs(outcome.duty, self.duty)
        self.assertIs(outcome.allowed, True, msg=f"{context!r} -> {outcome.reason}")
        self.assertIsNone(outcome.reason)
        self.assertIs(outcome.stateful, False)

    def assertDenied(self, context, *, names: str | None = None) -> None:
        outcome = _run(self.duty, context)
        self.assertIs(outcome.duty, self.duty)
        self.assertIs(outcome.allowed, False, msg=f"{context!r} should be denied")
        self.assertIsInstance(outcome.reason, str)
        self.assertIn(self.duty.value, outcome.reason)
        if names is not None:
            self.assertIn(names, outcome.reason)
        self.assertIs(outcome.stateful, False)

    def assertFailsClosed(self, context, key: str) -> None:
        self.assertDenied(context, names=key)


class DocumentLocationTest(_DutyTestCase):
    duty = GuardDuty.DOCUMENT_LOCATION

    def test_allows_a_path_outside_the_store(self) -> None:
        for path in ("src/app.py", "README.md", "/repo/docs/guide.md", "src/backlog/x.md"):
            with self.subTest(path=path):
                self.assertAllowed({"document_path": path})

    def test_allows_a_path_that_only_resembles_the_store_segment(self) -> None:
        for path in (
            f"{STORE}-old/prds/x.md",
            "docs/dev/project-management2/x.md",
            "docs/dev/project/prds/x.md",
        ):
            with self.subTest(path=path):
                self.assertAllowed({"document_path": path})

    def test_allows_a_prd_in_each_lifecycle_directory(self) -> None:
        for stage in ("backlog", "wip", "hold", "done"):
            for prefix in ("", "/home/me/repo/"):
                path = f"{prefix}{STORE}/prds/{stage}/00014-x.md"
                with self.subTest(path=path):
                    self.assertAllowed({"document_path": path})

    def test_allows_a_file_in_a_known_store_directory(self) -> None:
        for name in KNOWN_DIRS - {"prds", "meta"}:
            for rel in (f"{name}/note.md", f"{name}/sub/deep/note.md"):
                with self.subTest(path=rel):
                    self.assertAllowed({"document_path": f"{STORE}/{rel}"})

    def test_denies_a_top_level_directory_outside_the_closed_known_set(self) -> None:
        # decisions and audits are NOT store directories; audit-results is.
        for name in ("decisions", "audits", "audit-result", "audit_results", "Reviews", "spike"):
            with self.subTest(directory=name):
                self.assertDenied({"document_path": f"{STORE}/{name}/x.md"})
                self.assertDenied({"document_path": f"{STORE}/{name}/adr-1/x.md"})

    def test_allows_each_keeper_file_directly_under_meta(self) -> None:
        for name in META_KEEPERS:
            with self.subTest(name=name):
                self.assertAllowed({"document_path": f"{STORE}/meta/{name}"})

    def test_denies_a_near_miss_of_a_meta_keeper_name(self) -> None:
        for name in ("project-capsule.md.bak", "Decisions.md", "ecc-cursor.md", "upstream-cursor.md"):
            with self.subTest(name=name):
                self.assertDenied({"document_path": f"{STORE}/meta/{name}"})

    def test_denies_a_bare_file_at_the_store_root(self) -> None:
        for path in (f"{STORE}/notes.md", f"/repo/{STORE}/todo.md"):
            with self.subTest(path=path):
                self.assertDenied({"document_path": path})

    def test_denies_a_prd_outside_a_lifecycle_directory(self) -> None:
        for path in (
            f"{STORE}/prds/00014-x.md",
            f"{STORE}/prds/backlog",
            f"{STORE}/prds/draft/00014-x.md",
            f"{STORE}/prds/wip-old/00014-x.md",
            f"{STORE}/prds/WIP/00014-x.md",
        ):
            with self.subTest(path=path):
                self.assertDenied({"document_path": path})

    def test_denies_a_file_in_trash_or_a_foreign_store_directory(self) -> None:
        for path in (
            f"{STORE}/.trash/x.md",
            f"{STORE}/.trash/prds/wip/x.md",
            f"{STORE}/scratch/x.md",
            f"{STORE}/prd/wip/x.md",
            f"{STORE}/prdsx/wip/x.md",
        ):
            with self.subTest(path=path):
                self.assertDenied({"document_path": path})

    def test_denies_an_unknown_or_nested_meta_file(self) -> None:
        for path in (f"{STORE}/meta/random-notes.md", f"{STORE}/meta/sub/x.md", f"{STORE}/meta"):
            with self.subTest(path=path):
                self.assertDenied({"document_path": path})

    def test_denies_a_lifecycle_directory_at_the_repo_root(self) -> None:
        for path in ("backlog/00014-x.md", "wip/00014-x.md", "hold/x.md", "done/x.md"):
            with self.subTest(path=path):
                self.assertDenied({"document_path": path})

    def test_fails_closed_when_document_path_is_absent_or_mistyped(self) -> None:
        self.assertFailsClosed({}, "document_path")
        self.assertFailsClosed({"ok": True}, "document_path")
        for value in (None, 5, ["docs/x.md"], Path("src/app.py")):
            with self.subTest(value=value):
                self.assertFailsClosed({"document_path": value}, "document_path")

    def test_denies_a_traversal_that_resolves_to_the_store_root(self) -> None:
        traversal = f"{STORE}/prds/wip/../../x.md"
        resolved = f"{STORE}/x.md"
        self.assertDenied({"document_path": resolved})
        self.assertDenied({"document_path": traversal})
        self.assertDenied({"document_path": f"/repo/{STORE}/prds/wip/../../x.md"})

    def test_denies_a_traversal_that_resolves_to_a_foreign_store_directory(self) -> None:
        for path in (
            f"{STORE}/prds/wip/../../scratch/x.md",
            f"{STORE}/prds/wip/../../.trash/x.md",
            f"{STORE}/designs/../prds/00014-x.md",
        ):
            with self.subTest(path=path):
                self.assertDenied({"document_path": path})

    def test_allows_a_traversal_that_resolves_to_an_allowed_location(self) -> None:
        for path in (
            f"{STORE}/designs/../prds/wip/00014-x.md",
            f"{STORE}/prds/backlog/../wip/00014-x.md",
            f"{STORE}/prds/wip/../../designs/x.md",
        ):
            with self.subTest(path=path):
                self.assertAllowed({"document_path": path})

    def test_denies_a_path_that_still_climbs_after_normalisation(self) -> None:
        for path in (
            "../../etc/x.md",
            "../x.md",
            f"../{STORE}/prds/wip/x.md",
            f"../../{STORE}/prds/wip/x.md",
        ):
            with self.subTest(path=path):
                self.assertDenied({"document_path": path})

    def test_treats_dotdot_lookalike_segments_as_ordinary_names(self) -> None:
        for path in (
            f"{STORE}/prds/wip/..foo/x.md",
            f"{STORE}/designs/foo..bar/x.md",
            f"{STORE}/designs/..foo/x.md",
            "src/..foo/x.md",
        ):
            with self.subTest(path=path):
                self.assertAllowed({"document_path": path})
        self.assertDenied({"document_path": f"{STORE}/..foo/x.md"})
        self.assertDenied({"document_path": f"{STORE}/prds/..wip/x.md"})

    def test_collapses_single_dot_segments(self) -> None:
        self.assertAllowed({"document_path": f"{STORE}/./prds/wip/x.md"})
        self.assertAllowed({"document_path": f"{STORE}/prds/./wip/./x.md"})
        self.assertDenied({"document_path": f"{STORE}/./x.md"})
        self.assertDenied({"document_path": f"{STORE}/prds/./x.md"})

    def test_absolute_and_relative_spellings_decide_alike(self) -> None:
        pairs = (
            (f"/repo/{STORE}/prds/wip/00014-x.md", f"{STORE}/prds/wip/00014-x.md", True),
            (f"/repo/{STORE}/prds/00014-x.md", f"{STORE}/prds/00014-x.md", False),
            ("/repo/backlog/x.md", "backlog/x.md", False),
            ("/repo/src/app.py", "src/app.py", True),
        )
        for absolute, relative, allowed in pairs:
            with self.subTest(path=absolute):
                outcome = guards.run_guard(
                    self.duty,
                    {"document_path": absolute, "project_root": "/repo"},
                    seam=None,
                )
                self.assertIs(outcome.allowed, allowed)
                if allowed:
                    self.assertAllowed({"document_path": relative})
                else:
                    self.assertDenied({"document_path": relative})

    def test_an_absolute_path_outside_the_root_keeps_the_whole_path_check(self) -> None:
        self.assertDenied(
            {"document_path": f"/elsewhere/{STORE}/prds/00014-x.md", "project_root": "/repo"}
        )
        self.assertAllowed(
            {"document_path": f"/elsewhere/{STORE}/prds/wip/00014-x.md", "project_root": "/repo"}
        )

    def test_absolute_lifecycle_paths_use_the_actual_repository_boundary(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory) / "repo"
            (repo / ".git").mkdir(parents=True)
            sub = repo / "src"
            sub.mkdir()
            for cwd in (repo, sub):
                self.assertAllowed({"document_path": str(repo.parent / "done/notes.md"),
                                    "project_root": str(cwd)})
                self.assertAllowed({"document_path": str(repo.parent / STORE / "prds/misplaced.md"),
                                    "project_root": str(cwd)})
                self.assertDenied({"document_path": str(repo / "done/notes.md"),
                                   "project_root": str(cwd)})

    def test_an_equivalent_project_root_subdirectory_still_denies(self) -> None:
        for project_root in ("/r", "/r/."):
            with self.subTest(project_root=project_root):
                self.assertDenied({"document_path": "/r/backlog/x.md", "project_root": project_root})

    def test_a_double_slash_does_not_escape_the_store_check(self) -> None:
        self.assertDenied({"document_path": "/r//backlog/x.md", "project_root": "/r"})

    def test_fails_closed_when_project_root_is_mistyped(self) -> None:
        self.assertFailsClosed(
            {"document_path": "src/app.py", "project_root": 5}, "project_root"
        )

    def test_fails_closed_when_both_document_path_and_command_are_given(self) -> None:
        self.assertDenied({"document_path": "src/app.py", "command": "echo hi"})

    def test_fails_closed_when_neither_document_path_nor_command_is_given(self) -> None:
        self.assertFailsClosed({}, "document_path")
        self.assertFailsClosed({"ok": True}, "document_path")

    def test_command_mode_allows_a_command_that_touches_no_lifecycle_path(self) -> None:
        for command in ("echo hi", "cat src/app.py", "echo text >README.md"):
            with self.subTest(command=command):
                self.assertAllowed({"command": command})

    def test_command_mode_denies_a_bare_lifecycle_path_outside_the_store(self) -> None:
        for command in (
            "echo text >backlog/x.md",
            "cp a.md --target-directory=wip/",
            "mv x.md\ndone/x.md",
        ):
            with self.subTest(command=command):
                self.assertDenied({"command": command})

    def test_command_mode_allows_a_lifecycle_path_inside_the_store(self) -> None:
        self.assertAllowed({"command": f"echo text >{STORE}/prds/wip/x.md"})

    def test_command_mode_normalizes_an_absolute_token_with_project_root(self) -> None:
        self.assertDenied({"command": "echo text >/repo/backlog/x.md", "project_root": "/repo"})
        self.assertAllowed(
            {"command": f"echo text >/repo/{STORE}/prds/wip/x.md", "project_root": "/repo"}
        )

    def test_command_mode_denies_the_same_path_the_edit_path_mode_denies(self) -> None:
        """D2: a direct shell write to a PRD-tree path that is fully inside
        docs/dev/project-management but outside a lifecycle directory (e.g.
        prds/<file>.md with no backlog/wip/hold/done stage) is denied by the
        document_path check. The identical path given to the Bash command
        check (command mode) must be denied too, not merely waved through
        because it never starts with a bare lifecycle directory name."""
        for path in (
            f"{STORE}/prds/00014-x.md",
            f"{STORE}/prds/draft/00014-x.md",
            f"{STORE}/scratch/x.md",
            f"{STORE}/notes.md",
        ):
            with self.subTest(path=path):
                self.assertDenied({"document_path": path})  # control: the edit path already denies this
                self.assertDenied({"command": f"echo x > {path}"})

    def test_command_mode_denies_an_out_of_place_prd_write_example_from_the_finding(self) -> None:
        self.assertDenied({"command": "echo x > docs/dev/project-management/prds/bogus.md"})

    def _store_root(self, *dirs: str) -> str:
        """A temporary project root holding only the named store directories."""
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        for name in dirs:
            (Path(holder.name) / STORE / name).mkdir(parents=True)
        return holder.name

    def test_command_mode_allows_naming_a_store_directory_with_no_file_segment(self) -> None:
        root = self._store_root("reviews", "prds/wip")
        for command in (
            "ls docs/dev/project-management",
            "rg foo docs/dev/project-management/reviews",
            "git add docs/dev/project-management/reviews",
            "ls docs/dev/project-management/prds/wip",
            "git log -- docs/dev/project-management/prds",
        ):
            with self.subTest(command=command):
                self.assertAllowed({"command": command, "project_root": root})

    def test_an_absolute_store_dir_operand_is_allowed_from_a_repo_subdirectory(self) -> None:
        """Attempt-3 review R7: _normalize_rel rebases an absolute token on
        the ancestor git top-level, but the existence check joined the
        rebased path to project_root, so a real store directory named by
        absolute path was denied whenever project_root was a subdirectory."""
        repo = Path(self._store_root("prds/wip"))
        (repo / ".git").mkdir()
        sub = repo / "src"
        sub.mkdir()
        context = {"command": f"git add {repo}/{STORE}/prds/wip", "project_root": str(sub)}
        self.assertAllowed(context)
        self.assertDenied({"command": f"touch {repo}/{STORE}/prds/hold", "project_root": str(sub)})

    def test_command_mode_denies_creating_a_file_at_a_missing_lifecycle_path(self) -> None:
        """Cycle-3 R10: an extensionless operand names a directory only when
        that directory exists. At a missing prds/<stage> path, touch, cp and
        mv create a regular file there, which file-edit mode refuses. A move
        into the existing lifecycle directory stays allowed."""
        root = self._store_root("prds/wip")
        missing = f"{STORE}/prds/hold"
        wrong = [
            command
            for command in (f"touch {missing}", f"cp a.md {missing}", f"mv x.md {missing}",
                            f"mv x.md {root}/{missing}")
            if _run(self.duty, {"command": command, "project_root": root}).allowed
        ]
        self.assertEqual(wrong, [])
        self.assertAllowed({"command": f"mv x.md {STORE}/prds/wip", "project_root": root})
        self.assertAllowed({"command": f"mv x.md {root}/{STORE}/prds/wip", "project_root": root})
        self.assertAllowed({"command": f"mv x.md {missing}/", "project_root": root})

    def test_command_mode_still_denies_an_actual_disallowed_file_under_the_store(self) -> None:
        # Same shape as the directory-only commands above, but each names a
        # real FILE the store does not allow, so a fix that simply stops
        # denying anything under the store must not pass this.
        for command in (
            "cat docs/dev/project-management/scratch/notes.md",
            "git add docs/dev/project-management/prds/bogus.md",
        ):
            with self.subTest(command=command):
                self.assertDenied({"command": command})

    def test_command_mode_allows_each_extensionless_meta_keeper(self) -> None:
        for keeper in ("upstream-cursor", "ecc-cursor"):
            path = f"{STORE}/meta/{keeper}"
            with self.subTest(keeper=keeper):
                self.assertAllowed({"document_path": path})  # control: path mode allows it
                self.assertAllowed({"command": f"git add {path}"})
                self.assertAllowed({"command": f"echo x > {path}"})

    def test_command_mode_denies_a_redirect_write_onto_a_bare_lifecycle_dir(self) -> None:
        root = self._store_root("prds/done", "prds/wip")
        for stage in ("done", "wip"):
            path = f"{STORE}/prds/{stage}"
            with self.subTest(stage=stage):
                self.assertDenied({"command": f"echo x > {path}", "project_root": root})
                self.assertDenied({"command": f"echo x >>{path}", "project_root": root})
                # a non-write operand naming an existing directory
                self.assertAllowed({"command": f"mv x.md {path}", "project_root": root})
                self.assertAllowed({"command": f"mv x.md {path}/", "project_root": root})


class DelegationTest(_DutyTestCase):
    duty = GuardDuty.DELEGATION

    def test_denies_dispatching_a_whole_phase_skill(self) -> None:
        for skill in (
            "autopilot:work",
            "autopilot:plan-tasks",
            "autopilot:design-solution",
            "autopilot:review-work-completion",
            "autopilot:run-autopilot",
            "git-ferry:catchup",
        ):
            with self.subTest(skill=skill):
                self.assertDenied({"dispatch_skill": skill, "child_depth": 0})

    def test_allows_any_other_skill_and_persona_dispatch(self) -> None:
        for skill in ("autopilot:use-codex", "persona:devon", "tess", "git-ferry:status"):
            with self.subTest(skill=skill):
                self.assertAllowed({"dispatch_skill": skill, "child_depth": 0})

    def test_matches_the_exact_skill_name_only(self) -> None:
        for skill in (
            "autopilot:work-item",
            "autopilot:worker",
            "my-autopilot:work",
            "autopilot:plan",
            "git-ferry:catchup-all",
            "autopilot",
            "",
        ):
            with self.subTest(skill=skill):
                self.assertAllowed({"dispatch_skill": skill, "child_depth": 0})

    def test_fails_closed_when_dispatch_skill_is_absent_or_mistyped(self) -> None:
        self.assertFailsClosed({"child_depth": 0}, "dispatch_skill")
        self.assertFailsClosed({"ok": True, "child_depth": 0}, "dispatch_skill")
        for value in (None, 7, ["autopilot:use-codex"]):
            with self.subTest(value=value):
                self.assertFailsClosed(
                    {"dispatch_skill": value, "child_depth": 0}, "dispatch_skill"
                )

    def test_fails_closed_when_child_depth_is_absent_or_mistyped(self) -> None:
        self.assertFailsClosed({"dispatch_skill": "persona:devon"}, "child_depth")
        for value in (None, "0", 1.0, True):
            with self.subTest(value=value):
                self.assertFailsClosed(
                    {"dispatch_skill": "persona:devon", "child_depth": value}, "child_depth"
                )

    def test_denies_recursion_at_or_beyond_max_child_depth_whatever_the_skill(self) -> None:
        for skill in ("persona:devon", "autopilot:work"):
            with self.subTest(skill=skill):
                self.assertDenied(
                    {"dispatch_skill": skill, "child_depth": 1}, names="recursion_depth"
                )

    def test_allows_a_non_phase_skill_below_max_child_depth(self) -> None:
        self.assertAllowed({"dispatch_skill": "persona:devon", "child_depth": 0})


class PostHandoffTest(_DutyTestCase):
    duty = GuardDuty.POST_HANDOFF

    def test_denies_a_guarded_skill_after_the_leave_row(self) -> None:
        for skill in ("autopilot:work", "autopilot:use-codex", "git-ferry:catchup"):
            with self.subTest(skill=skill):
                self.assertDenied({"requested_skill": skill, "leave_recorded": True})

    def test_allows_any_skill_before_the_leave_row(self) -> None:
        for skill in ("autopilot:work", "git-ferry:catchup", "persona:devon"):
            with self.subTest(skill=skill):
                self.assertAllowed({"requested_skill": skill, "leave_recorded": False})

    def test_allows_an_unguarded_skill_after_the_leave_row(self) -> None:
        for skill in ("persona:devon", "git-ferry:status", "xautopilot:work", "autopilot", ""):
            with self.subTest(skill=skill):
                self.assertAllowed({"requested_skill": skill, "leave_recorded": True})

    def test_matches_git_ferry_catchup_by_equality_only(self) -> None:
        self.assertAllowed({"requested_skill": "git-ferry:catchup-all", "leave_recorded": True})
        self.assertAllowed({"requested_skill": "git-ferry:catch", "leave_recorded": True})

    def test_a_leave_row_of_another_session_never_denies(self) -> None:
        for mine, theirs in (("s2", "s1"), ("run-b", "run-a")):
            with self.subTest(session=mine, leave_session=theirs):
                self.assertAllowed(
                    {
                        "requested_skill": "autopilot:work",
                        "leave_recorded": True,
                        "session": mine,
                        "leave_session": theirs,
                    }
                )

    def test_a_leave_row_of_the_same_session_denies(self) -> None:
        for session in ("s1", "run-a"):
            with self.subTest(session=session):
                self.assertDenied(
                    {
                        "requested_skill": "autopilot:work",
                        "leave_recorded": True,
                        "session": session,
                        "leave_session": session,
                    }
                )

    def test_denies_when_only_one_session_key_is_present(self) -> None:
        # Deliberate divergence from the source hook, which lets a malformed
        # marker pass because prose backs it up. A client-native guard has no
        # prose behind it, so it fails closed: it cannot show the leave row
        # belongs to a different session.
        for extra in ({"session": "s1"}, {"leave_session": "s1"}):
            with self.subTest(extra=extra):
                self.assertDenied(
                    {"requested_skill": "autopilot:work", "leave_recorded": True, **extra}
                )

    def test_denies_a_junk_session_value_as_proof_of_another_session(self) -> None:
        for junk in (None, "", 5, "  "):
            with self.subTest(session=junk):
                self.assertDenied(
                    {
                        "requested_skill": "autopilot:work",
                        "leave_recorded": True,
                        "session": junk,
                        "leave_session": "s1",
                    }
                )

    def test_denies_a_junk_leave_session_value_as_proof_of_another_session(self) -> None:
        for junk in (None, "", 5, "  "):
            with self.subTest(leave_session=junk):
                self.assertDenied(
                    {
                        "requested_skill": "autopilot:work",
                        "leave_recorded": True,
                        "session": "s1",
                        "leave_session": junk,
                    }
                )

    def test_allows_two_different_non_empty_session_strings(self) -> None:
        self.assertAllowed(
            {
                "requested_skill": "git-ferry:catchup",
                "leave_recorded": True,
                "session": "s2",
                "leave_session": "s1",
            }
        )

    def test_fails_closed_when_a_required_key_is_absent_or_mistyped(self) -> None:
        self.assertFailsClosed({}, "requested_skill")
        self.assertFailsClosed({"ok": True}, "requested_skill")
        self.assertFailsClosed({"leave_recorded": True}, "requested_skill")
        self.assertFailsClosed({"requested_skill": "autopilot:work"}, "leave_recorded")
        for value in (None, "true", 1):
            with self.subTest(leave_recorded=value):
                self.assertFailsClosed(
                    {"requested_skill": "persona:devon", "leave_recorded": value},
                    "leave_recorded",
                )
        for value in (None, 3):
            with self.subTest(requested_skill=value):
                self.assertFailsClosed(
                    {"requested_skill": value, "leave_recorded": False}, "requested_skill"
                )


class DepartureTest(_DutyTestCase):
    duty = GuardDuty.DEPARTURE

    def test_denies_when_no_leave_row_was_written(self) -> None:
        for last, leave in ((1, 5), (4, 9)):
            with self.subTest(last=last, leave=leave):
                self.assertDenied(
                    {
                        "leave_row_written": False,
                        "last_store_write_at": last,
                        "leave_row_at": leave,
                    }
                )

    def test_allows_a_leave_row_written_after_the_last_store_write(self) -> None:
        for last, leave in ((1, 2), (10, 11), (0, 100)):
            with self.subTest(last=last, leave=leave):
                self.assertAllowed(
                    {
                        "leave_row_written": True,
                        "last_store_write_at": last,
                        "leave_row_at": leave,
                    }
                )

    def test_allows_a_leave_row_written_at_the_same_moment(self) -> None:
        self.assertAllowed(
            {"leave_row_written": True, "last_store_write_at": 7, "leave_row_at": 7}
        )

    def test_denies_a_store_write_that_landed_after_the_leave_row(self) -> None:
        for last, leave in ((3, 2), (11, 10), (101, 0)):
            with self.subTest(last=last, leave=leave):
                self.assertDenied(
                    {
                        "leave_row_written": True,
                        "last_store_write_at": last,
                        "leave_row_at": leave,
                    }
                )

    def test_fails_closed_when_a_required_key_is_absent_or_mistyped(self) -> None:
        full = {"leave_row_written": True, "last_store_write_at": 1, "leave_row_at": 2}
        self.assertFailsClosed({}, "leave_row_written")
        self.assertFailsClosed({"ok": True}, "leave_row_written")
        for key in full:
            with self.subTest(missing=key):
                partial = {k: v for k, v in full.items() if k != key}
                self.assertFailsClosed(partial, key)
        for value in (None, "yes", 1):
            with self.subTest(leave_row_written=value):
                self.assertFailsClosed({**full, "leave_row_written": value}, "leave_row_written")


class ContextReinjectionTest(_DutyTestCase):
    duty = GuardDuty.CONTEXT_REINJECTION

    def test_allows_a_present_card_with_content(self) -> None:
        for body in ("card body", "x", "  indented card  \n"):
            with self.subTest(body=body):
                self.assertAllowed({"contract_card_present": True, "contract_card_body": body})

    def test_denies_when_the_card_is_not_present(self) -> None:
        for body in ("card body", ""):
            with self.subTest(body=body):
                self.assertDenied({"contract_card_present": False, "contract_card_body": body})

    def test_denies_a_present_card_with_an_empty_or_blank_body(self) -> None:
        for body in ("", " ", "\n\t  \n"):
            with self.subTest(body=body):
                self.assertDenied({"contract_card_present": True, "contract_card_body": body})

    def test_fails_closed_when_a_required_key_is_absent_or_mistyped(self) -> None:
        self.assertFailsClosed({}, "contract_card_present")
        self.assertFailsClosed({"ok": True}, "contract_card_present")
        self.assertFailsClosed({"contract_card_body": "card body"}, "contract_card_present")
        self.assertFailsClosed({"contract_card_present": True}, "contract_card_body")
        for value in (None, "yes", 1):
            with self.subTest(contract_card_present=value):
                self.assertFailsClosed(
                    {"contract_card_present": value, "contract_card_body": "card body"},
                    "contract_card_present",
                )
        for value in (None, 5, ["card"]):
            with self.subTest(contract_card_body=value):
                self.assertFailsClosed(
                    {"contract_card_present": True, "contract_card_body": value},
                    "contract_card_body",
                )


class IsGitPushTest(unittest.TestCase):
    DENY_CASES = (
        "git push",
        "git push origin HEAD",
        "git push --force",
        "git status\ngit push origin HEAD",
        "FOO=1 git -C x push",
        "sh -c 'git push'",
        "echo $(git push)",
        "/usr/bin/git push origin HEAD",
        "git --git-dir .git push origin HEAD",
        "nohup env A=1 git push",
        "sudo -u x git push",
        "env -i git push",
        "nice -n 5 git push",
        "timeout 5 git push",
        "(git push)",
        "{ git push; }",
        "if true; then git push; fi",
        "! git push",
        "git 'push'",
        '"git" push',
        # Tolerated false positive (§7): git option spellings are not parsed.
        "git log --grep push",
        # Redirection attached to the subcommand (cycle-3 R10).
        "git push>push.log",
        "git push 2>&1",
        "git push origin HEAD:refs/heads/x>out.log",
        # A `#` inside a word is not a shell comment.
        "env A=b#c git push",
    )

    ALLOW_CASES = (
        "git status",
        "git pushd-notes",
        "echo git push",
        # Quoted text or an ordinary argument naming push is not a push.
        'git commit -m "fix push guard"',
        'rg "git push" docs',
        "cat docs/push-policy.md",
        "pytest -k push",
    )

    def test_denies_every_push_fixture(self) -> None:
        for command in self.DENY_CASES:
            with self.subTest(command=command):
                self.assertTrue(guards.is_git_push(command))

    def test_allows_every_non_push_fixture(self) -> None:
        for command in self.ALLOW_CASES:
            with self.subTest(command=command):
                self.assertFalse(guards.is_git_push(command))

    def test_denial_fixtures_reach_the_seam_or_refuse_without_one(self) -> None:
        import host_fakes

        for command in self.DENY_CASES:
            with self.subTest(command=command):
                self.assertTrue(guards.is_git_push(command))
                seam = host_fakes.FakeSeam(
                    guard_rules={"custody_push": (False, "pending_critical")}
                )
                outcome = guards.run_guard(GuardDuty.CUSTODY_PUSH, {"command": command}, seam=seam)
                self.assertIs(outcome.allowed, False)
                self.assertEqual(outcome.reason, "pending_critical")
                refused = guards.run_guard(GuardDuty.CUSTODY_PUSH, {"command": command}, seam=None)
                self.assertEqual(refused.reason, "missing_controller_seam")


class IsGitPushWrapperFormTest(unittest.TestCase):
    """The wrapper-option allowlist is a conservative superset: an
    unrecognized wrapper form must fail CLOSED to True, never open to False.
    """

    WRAPPED_PUSH_CASES = (
        "timeout -s KILL 5 git push",
        "sudo --user x git push",
        "sudo -h host git push",
        "ionice -c 2 git push",
        "stdbuf -o0 git push",
        "exec -a x git push",
        "/usr/bin/env git push",
        'FOO="a b" git push',
        # Wrappers no list names (cycle-3 R13): the set is open-ended.
        "doas git push",
        "setsid git push",
        "flock /tmp/l git push",
        "watch -n1 git push",
        "chrt 1 git push",
        "caffeinate git push",
        "unbuffer git push",
        "strace git push",
    )

    def test_denies_every_unfamiliar_wrapper_form(self) -> None:
        for command in self.WRAPPED_PUSH_CASES:
            with self.subTest(command=command):
                self.assertTrue(guards.is_git_push(command))

    def test_allows_a_command_with_no_git_or_push_tokens(self) -> None:
        self.assertFalse(guards.is_git_push("echo hello"))


class NormalizeRelTest(unittest.TestCase):
    CASES = (
        (("a/..", "rel"), "a/.."),
        (("/x/docs/a.md", "rel"), "/x/docs/a.md"),
        (("/wip/x.md", "rel"), "/wip/x.md"),
        (("/r/backlog/x.md", "/r"), "backlog/x.md"),
        (("/r/backlog/x.md", "/r/sub"), "/r/backlog/x.md"),
        (("/r//backlog/x.md", "/r"), "backlog/x.md"),
        (("a/b", "."), "a/b"),
        ((".", "."), ""),
        (("/a", "/"), "a"),
        (("x/y", "rel"), "x/y"),
    )

    def test_normalizes_each_path_and_project_root_pair(self) -> None:
        for (path, project_root), expected in self.CASES:
            with self.subTest(path=path, project_root=project_root):
                self.assertEqual(guards._normalize_rel(path, project_root), expected)


if __name__ == "__main__":
    unittest.main()
