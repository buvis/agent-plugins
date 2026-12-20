"""Code lane: lane.py ports, classify's card deviations, floor, diff_signal, escalate, bind."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CONTROLLER = ROOT / "plugins" / "autopilot" / "controller"
sys.path.insert(0, str(CONTROLLER))

STORE = "docs/dev/project-management"
SCRATCH = "docs/dev/tmp"
SAME = "same content for rename detection\n" * 20
GIT_ENV = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")} | {
    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.com",
}
SOLO_SIGNALS = ("unnamed_path", "security_diff", "check_failed",
                "critical_finding", "high_unresolved", "suite_red", "review_failed")


@pytest.fixture
def lane():
    from autopilot_state import lane as module
    return module


@pytest.fixture
def policy():
    from autopilot_state import policy as module
    return module


@pytest.fixture
def protocol():
    from autopilot_state import protocol as module
    return module


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True, timeout=30, env=GIT_ENV)
    return done.stdout.strip()


def write(repo: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)


def commit(repo: Path, message: str) -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", message)
    return git(repo, "rev-parse", "HEAD")


def make_repo(path: Path, files: dict[str, str] | None = None) -> Path:
    path.mkdir(parents=True)
    git(path, "init", "-q", "--initial-branch=master")
    repo = path.resolve()
    write(repo, files or {"README.md": "readme\n"})
    commit(repo, "initial")
    return repo


def deadline() -> float:
    return time.monotonic() + 30


def prd(paths, *, front=("design: skip",), problem="Keep the build green.",
        items=1, phases=None) -> str:
    """A PRD: optional flat frontmatter, a problem, one Location line, task items."""
    lines = [] if front is None else ["---", *front, "---"]
    lines += ["# PRD", "", "## Problem", problem, ""]
    if paths:
        lines.append("- **Location**: " + ", ".join(f"`{path}`" for path in paths))
    lines += ["", "## Tasks", ""]
    if phases is None:
        lines += [f"- [ ] task {index}" for index in range(items)]
    else:
        for number, count in enumerate(phases, start=1):
            lines.append(f"### Phase {number}: part {number}")
            lines += [f"- [ ] phase {number} task {index}" for index in range(count)]
    return "\n".join(lines) + "\n"


TREE_PRD = """- **Location**: `CHANGELOG.md`, `render_brief()`, `docs/`
### Repository Structure

```
src/
├── app.py  # entry point
└── lib/
    └── util.py, extra.py
```

- **Location**: `src/app.py:12-20`, `dev/bin/release-checks`
"""

DEEP_TREE_PRD = """- **Location**: `plugins/cli.sh`, `Makefile.am`
### Repository Structure

```
plugins/
├── core/
│   ├── engine.rs
│   └── deep/
│       └── walker.go  # the walker
└── cli.sh
```
"""


# -- ported predicates ------------------------------------------------------------


def test_named_paths_reads_the_tree_and_location_lines_in_order(lane):
    assert lane.named_paths(TREE_PRD) == ("CHANGELOG.md", "src/app.py", "src/lib/util.py",
                                          "src/lib/extra.py", "dev/bin/release-checks")
    assert lane.named_paths(DEEP_TREE_PRD) == ("plugins/cli.sh", "Makefile.am",
                                               "plugins/core/engine.rs",
                                               "plugins/core/deep/walker.go")
    assert lane.named_paths(prd(["src/a.py", "lib/b.py"])) == ("src/a.py", "lib/b.py")
    assert lane.named_paths("") == ()
    assert lane.named_paths("Location: `src/a.py`\n- **Owner**: `src/b.py`\n") == ()


@pytest.mark.parametrize(("path", "hook"), [
    ("hooks/foo.py", True), ("plugins/x/hooks/run.sh", True), ("hooks.json", True),
    ("lib/guard_hook.py", True), ("hooks", False), ("src/hooksmith/a.py", False),
    ("webhooks/a.py", False), ("lib/guard_hook.pyc", False), ("lib/hooks.json.bak", False),
])
def test_is_hook_path_matches_segment_basename_and_suffix(lane, path, hook):
    assert lane.is_hook_path(path) is hook


@pytest.mark.parametrize(("path", "production"), [
    ("src/app.py", True), ("testing/x.py", True), ("contest/x.py", True),
    ("src/app.md.py", True), ("tests/test_app.py", False), ("src/test_app.py", False),
    ("README.md", False), ("docs/notes.TXT", False), ("guide.rst", False),
    ("plugin.json", False), ("pkg/pyproject.toml", False), ("x/.claude-plugin/a.json", False),
    ("requirements-dev.txt", False), ("web/app.js", True), ("dev/bin/release-checks", True),
])
def test_is_production_path_excludes_tests_docs_and_packaging(lane, path, production):
    assert lane.is_production_path(path) is production


@pytest.mark.parametrize(("text", "hit"), [
    ("authToken", True), ("passwords", True), ("login_form", True), ("x/permission.py", True),
    ("execute", False), ("hashmap", False), ("tokenizer", False), ("", False),
])
def test_securityish_splits_camel_case_and_respects_word_edges(lane, text, hit):
    assert lane.securityish(text) is hit


def diff_of(path: str, *body: str) -> str:
    return "\n".join([f"--- a/{path}", f"+++ b/{path}", "@@ -1 +1 @@", *body])


def test_security_triggered_reads_paths_and_changed_code_lines_only(lane):
    assert lane.security_triggered("", ["src/auth.py"]) is True
    assert lane.security_triggered("", ["src/app.py", "docs/auth.md"]) is True
    assert lane.security_triggered("", []) is False
    assert lane.security_triggered(diff_of("src/app.py", '+password = "x"'), ["src/app.py"])
    assert lane.security_triggered(diff_of("src/app.py", "-check_token()"), ["src/app.py"])
    assert not lane.security_triggered(diff_of("src/app.py", " password = 1"), ["src/app.py"])
    assert not lane.security_triggered(diff_of("README.md", "+password tips"), ["README.md"])
    assert not lane.security_triggered(diff_of("src/auth.py", "+x = 1"), [])  # header pair
    assert not lane.security_triggered(diff_of("src/app.py", "+tokenizer = 1"), ["src/app.py"])
    two_files = diff_of("src/app.py", "+x = 1") + "\n" + diff_of("src/lib.py", "+token = 1")
    assert lane.security_triggered(two_files, ["src/app.py", "src/lib.py"]) is True


def test_plan_cards_splits_whole_two_phase_or_nothing(lane):
    assert len(lane.plan_cards(prd(["src/app.py", "src/util.py"]))) == 1
    assert len(lane.plan_cards(prd(["src/app.py"], phases=(21, 21)))) == 2
    assert lane.plan_cards(prd(["src/app.py"], phases=(14, 14, 14))) == []
    assert lane.plan_cards(prd(["src/app.py"], items=42)) == []
    assert lane.plan_cards(prd(["src/*.py"])) == []
    assert lane.plan_cards(prd([])) == []


# -- classify ---------------------------------------------------------------------


STEM_A = "00020-autopilot-controller-review-v1"
STEM_B = "00031-lane-cards"
CARD_A = ["00020-autopilot-controller-review-v1#card-1"]
CARD_B = ["00031-lane-cards#card-1"]


@pytest.mark.parametrize(("text", "stem", "lane_name", "reason", "paths", "cards"), [
    (prd(["hooks/guard.py"], front=("lane: solo",)), STEM_A, "solo", "override",
     ("hooks/guard.py",), CARD_A),
    (prd(["README.md"], front=("lane: full",)), STEM_B, "full", "override", ("README.md",),
     CARD_B),
    (prd(["src/app.py"], front=("lane: fast-track", "design: skip")), STEM_A, "fast-track",
     "override", ("src/app.py",), CARD_A),
    (prd(["src/app.py"], front=("lane: turbo", "design: skip")), STEM_B, "fast-track",
     "card_sized", ("src/app.py",), CARD_B),
    (prd(["src/app.py", "hooks/guard.py"]), STEM_A, "full", "hook",
     ("src/app.py", "hooks/guard.py"), CARD_A),
    (prd(["src/auth.py"]), STEM_B, "full", "security_path", ("src/auth.py",), CARD_B),
    (prd([]), STEM_A, "full", "unparsed", (), []),
    (prd(["src/app.py"], front=("design: run",)), STEM_B, "full", "design", ("src/app.py",),
     CARD_B),
    (prd(["src/app.py"], front=None), STEM_A, "full", "design", ("src/app.py",), CARD_A),
    (prd(["README.md", "tests/test_app.py"]), STEM_B, "solo", "no_production_code",
     ("README.md", "tests/test_app.py"), CARD_B),
])
def test_classify_applies_the_ordered_source_rules(lane, text, stem, lane_name, reason, paths,
                                                   cards):
    assert lane.classify(text, stem) == {"lane": lane_name, "reason": reason,
                                         "named_paths": paths, "cards": cards}


def test_classify_without_the_prd_stem_raises_type_error(lane):
    with pytest.raises(TypeError):
        lane.classify(prd(["src/app.py"]))


def test_classify_card_refs_carry_the_given_stem_not_a_bare_card(lane):
    text = prd(["src/app.py"])
    assert lane.classify(text, STEM_A)["cards"] == CARD_A
    assert lane.classify(text, STEM_B)["cards"] == CARD_B
    assert lane.classify(text, "00020-autopilot-controller-review")["cards"] == [
        "00020-autopilot-controller-review#card-1"]


def test_classify_one_card_fast_track_stays_card_sized(lane):
    for paths, stem, cards in ((["src/app.py"], STEM_A, CARD_A),
                               (["src/app.py", "lib/util.py", "README.md"], STEM_B, CARD_B)):
        assert lane.classify(prd(paths), stem) == {"lane": "fast-track", "reason": "card_sized",
                                                   "named_paths": tuple(paths), "cards": cards}


@pytest.mark.parametrize(("text", "stem"), [(prd(["src/app.py"], phases=(14, 14, 14)), STEM_A),
                                            (prd(["src/*.py", "lib/util.py"]), STEM_B)])
def test_classify_zero_card_fast_track_routes_full_uncardable(lane, text, stem):
    result = lane.classify(text, stem)
    assert (result["lane"], result["reason"], result["cards"]) == ("full", "uncardable", [])


@pytest.mark.parametrize(("phases", "stem", "cards"), [
    ((21, 21), STEM_A, ["00020-autopilot-controller-review-v1#card-1",
                        "00020-autopilot-controller-review-v1#card-2"]),
    ((20, 25), STEM_B, ["00031-lane-cards#card-1", "00031-lane-cards#card-2"]),
])
def test_classify_multi_card_fast_track_routes_full(lane, phases, stem, cards):
    text = prd(["src/app.py", "lib/util.py"], phases=phases)
    assert lane.classify(text, stem) == {
        "lane": "full", "reason": "multi_card", "named_paths": ("src/app.py", "lib/util.py"),
        "cards": cards}


def test_classify_keeps_a_mixed_case_underscore_stem_verbatim(lane):
    two_phase = prd(["src/app.py", "lib/util.py"], phases=(21, 21))
    assert lane.classify(prd(["src/app.py"]), "00040-Mixed_Case")["cards"] == [
        "00040-Mixed_Case#card-1"]
    assert lane.classify(two_phase, "00041-Lane_Cards-V2")["cards"] == [
        "00041-Lane_Cards-V2#card-1", "00041-Lane_Cards-V2#card-2"]


@pytest.mark.parametrize(("text", "stem", "lane_name", "paths", "cards"), [
    (prd(["hooks/guard.py"], front=("lane: solo",), phases=(21, 21)), STEM_A, "solo",
     ("hooks/guard.py",), ["00020-autopilot-controller-review-v1#card-1",
                           "00020-autopilot-controller-review-v1#card-2"]),
    (prd(["src/app.py"], front=("lane: full",), phases=(21, 21)), STEM_B, "full",
     ("src/app.py",), ["00031-lane-cards#card-1", "00031-lane-cards#card-2"]),
    (prd(["README.md"], front=("lane: full",), items=42), STEM_A, "full", ("README.md",), []),
    (prd(["src/app.py"], front=("lane: solo",), phases=(14, 14, 14)), STEM_B, "solo",
     ("src/app.py",), []),
], ids=["solo-two-phase", "full-two-phase", "full-uncardable", "solo-uncardable"])
def test_classify_override_card_refs_follow_the_plan_cards(lane, text, stem, lane_name, paths,
                                                          cards):
    assert lane.classify(text, stem) == {"lane": lane_name, "reason": "override",
                                         "named_paths": paths, "cards": cards}


def test_security_word_in_prose_does_not_force_security_path(lane):
    prose = "Users forget their password and the auth token leaks into logs."
    assert lane.classify(prd(["src/app.py"], problem=prose), STEM_A)["reason"] == "card_sized"
    assert lane.classify(prd(["README.md"], problem=prose), STEM_B) == {
        "lane": "solo", "reason": "no_production_code", "named_paths": ("README.md",),
        "cards": CARD_B}
    assert lane.classify(prd(["docs/auth.md"]), STEM_A) == {
        "lane": "full", "reason": "security_path", "named_paths": ("docs/auth.md",),
        "cards": CARD_A}


# -- floor ------------------------------------------------------------------------


@pytest.mark.parametrize("code_lane", ["solo", "fast-track", "full"])
def test_floor_follows_code_lane_without_escalation(lane, code_lane):
    for extra in ({}, {"lane_escalated": None}, {"lane_escalated": {}}):
        work = {"lane": code_lane, "code_lane": {"lane": code_lane, "cards": []}, **extra}
        assert lane.floor(work) == code_lane


def test_floor_reads_code_lane_not_the_bound_lane(lane):
    assert lane.floor({"lane": "solo", "code_lane": {"lane": "full", "cards": []}}) == "full"
    assert lane.floor({"lane": "full", "code_lane": {"lane": "solo", "cards": []}}) == "solo"


@pytest.mark.parametrize("code_lane", ["solo", "fast-track"])
def test_floor_is_full_once_escalated(lane, code_lane):
    work = {"lane": "full", "code_lane": {"lane": code_lane, "cards": []},
            "lane_escalated": {"from": code_lane, "signal": "suite_red"}}
    assert lane.floor(work) == "full"


# -- diff_signal ------------------------------------------------------------------


def signal_after(lane, tmp_path: Path, files: dict[str, str]) -> str | None:
    repo = make_repo(tmp_path / "repo", {"README.md": "readme\n", "src/base.py": "b\n"})
    start = git(repo, "rev-parse", "HEAD")
    write(repo, files)
    commit(repo, "change after start")
    return lane.diff_signal(str(repo), start, deadline=deadline())


@pytest.mark.parametrize(("files", "expected"), [
    ({"hooks/foo.py": "x = 1\n"}, "unnamed_path"),
    ({"src/app.py": "x = 1\n"}, "unnamed_path"),
    ({"README.md": "readme\nmore words\n", "src/base.py": "c\n"}, "unnamed_path"),
    ({"lib/guard_hook.py": "x = 1\n"}, "unnamed_path"),
    ({"src/app.sh": "echo hi\n"}, "unnamed_path"),
    ({"README.md": "readme\nmore words\n"}, None),
    ({"tests/test_app.py": "x = 1\n", "pyproject.toml": "[x]\nversion = 2\n"}, None),
])
def test_diff_signal_flags_hook_or_production_change(lane, tmp_path, files, expected):
    assert signal_after(lane, tmp_path, files) == expected


@pytest.mark.parametrize(("files", "expected"), [
    ({"tests/test_app.py": 'token = "x"\n'}, "security_diff"),
    ({"pyproject.toml": '[x]\npassword = "y"\n'}, "security_diff"),
    ({"docs/auth.md": "plain notes\n"}, "security_diff"),
    ({"README.md": "x\n", "tests/test_z.py": 'token = "x"\n'}, "security_diff"),
    ({"tests/test_app.py": "tokenizer = 1\n"}, None),
    ({"README.md": "readme\npassword rotation notes\n"}, None),
])
def test_diff_signal_flags_security_diff_outside_production_paths(
        lane, tmp_path, files, expected):
    assert signal_after(lane, tmp_path, files) == expected


@pytest.mark.parametrize(("files", "expected"), [
    ({f"{STORE}/auth.py": "token = 1\n", f"{SCRATCH}/hooks/x.py": "x\n"}, None),
    ({f"{STORE}/prds/wip/a.md": "password\n"}, None),
    ({"docs/dev/tmp-other/a.py": "x\n"}, "unnamed_path"),
    ({"docs/dev/project-management-other/auth.md": "n\n"}, "security_diff"),
])
def test_diff_signal_ignores_store_only_changes(lane, tmp_path, files, expected):
    assert signal_after(lane, tmp_path, files) == expected


def test_diff_signal_reads_the_store_below_repo_root(lane, tmp_path, monkeypatch):
    repo = make_repo(tmp_path / "repo", {"README.md": "r\n", "proj/README.md": "p\n"})
    start = git(repo, "rev-parse", "HEAD")
    write(repo, {f"proj/{STORE}/a.py": "token = 1\n"})
    head = commit(repo, "nested store change")
    monkeypatch.chdir(make_repo(tmp_path / "elsewhere"))
    assert lane.diff_signal(str(repo / "proj"), start, deadline=deadline()) is None
    assert lane.diff_signal(str(repo), start, deadline=deadline()) == "unnamed_path"
    assert lane.diff_signal(str(repo), head, deadline=deadline()) is None


def test_diff_signal_sees_a_production_file_renamed_into_a_doc(lane, tmp_path):
    repo = make_repo(tmp_path / "repo", {"README.md": "r\n", "src/app.py": SAME,
                                         "docs/other.md": "o\n"})
    start = git(repo, "rev-parse", "HEAD")
    git(repo, "mv", "src/app.py", "docs/app.md")
    commit(repo, "rename production code into a doc")
    assert git(repo, "diff", "-M", "--name-only", f"{start}..HEAD") == "docs/app.md"
    assert lane.diff_signal(str(repo), start, deadline=deadline()) == "unnamed_path"


def test_diff_signal_fails_toward_check_failed(lane, tmp_path):
    repo = make_repo(tmp_path / "repo")
    head = git(repo, "rev-parse", "HEAD")
    assert lane.diff_signal(str(repo), head, deadline=deadline()) is None
    assert lane.diff_signal(str(repo), "deadbeef" * 5, deadline=deadline()) == "check_failed"
    plain = tmp_path / "plain"
    plain.mkdir()
    assert lane.diff_signal(str(plain), head, deadline=deadline()) == "check_failed"
    stale = time.monotonic() - 1
    assert lane.diff_signal(str(repo), head, deadline=stale) == "check_failed"


def test_color_ui_always_still_escalates(lane, tmp_path):
    repo = make_repo(tmp_path / "repo", {"README.md": "readme\n", "src/base.py": "b\n"})
    git(repo, "config", "color.ui", "always")
    start = git(repo, "rev-parse", "HEAD")
    write(repo, {"src/app.py": "x = 1\n"})
    commit(repo, "production change under color.ui=always")
    assert lane.diff_signal(str(repo), start, deadline=deadline()) == "unnamed_path"


def test_diff_signal_escalates_on_an_unreadable_non_doc_patch(lane, tmp_path):
    repo = make_repo(tmp_path / "repo", {"README.md": "readme\n", "src/base.py": "b\n"})
    start = git(repo, "rev-parse", "HEAD")
    write(repo, {"tests/fixture.bin": "\x00\x01binary\x00data"})
    commit(repo, "add a binary test fixture")
    assert lane.diff_signal(str(repo), start, deadline=deadline()) == "check_failed"


# -- escalate ---------------------------------------------------------------------


def row(job_id: str, *, claimed_by: str | None = None, session: str | None = None) -> dict:
    exit_fact = None if session is None else {"outcome": "succeeded",
                                               "native_session_id": session}
    return {"spec": {"job_id": job_id, "role": "reviewer", "depends_on": []},
            "claimed_by": claimed_by, "claim_epoch": None if claimed_by is None else 1,
            "exit_fact": exit_fact}


def workflow(work_lane: str = "solo", code_lane: str = "solo", *, stage=None, jobs=(),
             **work_extra) -> dict:
    work = {"phase": "review", "lane": work_lane, "lane_reason": "no_production_code",
            "code_lane": {"lane": code_lane, "cards": ["00020-x#card-1"]}, **work_extra}
    return {"work": work, "jobs": list(jobs),
            "review": {"cycle": 2, "cap": 1, "stage": stage, "rework_task_ids": ["T3"]}}


def effect(signal: str, left: str, cap: int = 2, sessions=(), removed=()) -> dict:
    return {"work": {"lane": "full", "lane_reason": f"escalated:{signal}",
                     "lane_escalated": {"from": left, "signal": signal}},
            "review": {"cycle": 1, "stage": None, "rework_task_ids": [], "cap": cap},
            "reviewer_sessions_appended": list(sessions), "jobs_removed": list(removed)}


@pytest.mark.parametrize("signal", SOLO_SIGNALS)
def test_every_solo_signal_escalates_solo_to_full(lane, signal):
    assert lane.escalate(workflow("solo", "solo"), signal) == effect(signal, "solo")


@pytest.mark.parametrize("signal", SOLO_SIGNALS)
def test_every_solo_signal_escalates_solo_classified_fast_track(lane, signal):
    assert lane.escalate(workflow("fast-track", "solo"), signal) == effect(signal, "fast-track")


@pytest.mark.parametrize(("work_lane", "code_lane"), [
    ("full", "solo"), ("full", "full"), ("fast-track", "fast-track"), ("fast-track", "full"),
    ("solo", "fast-track"), ("solo", "full")])
def test_escalate_refuses_an_ineligible_lane(lane, work_lane, code_lane):
    with pytest.raises(ValueError):
        lane.escalate(workflow(work_lane, code_lane), "unnamed_path")


@pytest.mark.parametrize("signal", ["made_up_signal", "", "UNNAMED_PATH", "unnamed_path ",
                                    "suite", "escalated:suite_red", None])
def test_escalate_refuses_a_signal_outside_solo_signals(lane, signal):
    for work_lane in ("solo", "fast-track"):
        with pytest.raises(ValueError):
            lane.escalate(workflow(work_lane, "solo"), signal)


@pytest.mark.parametrize(("extra", "cap"), [
    ({}, 2), ({"rework_cap": None}, 2), ({"rework_cap": 0}, 2), ({"rework_cap": 5}, 5),
    ({"rework_cap": 8}, 8), ({"rework_cap": 9}, 8), ({"rework_cap": 20}, 8)])
def test_escalate_sets_review_cap_to_rework_cap_or_two_at_most_eight(lane, extra, cap):
    result = lane.escalate(workflow("solo", "solo", **extra), "suite_red")
    assert result["review"] == {"cycle": 1, "stage": None, "rework_task_ids": [], "cap": cap}


def test_escalate_drops_the_open_stage_without_killing_live_rows(lane):
    stage = {"seq": 2, "cycle": 1, "lane": "solo", "closed": False,
             "jobs": {"alice": ["review-s2-alice-a1", "review-s2-alice-a2"],
                      "blake": ["review-s2-blake-a1"], "bob": ["review-s2-bob-a1"],
                      "carl": ["review-s2-carl-a1"], "dana": ["review-s2-dana-a1"]}}
    jobs = [row("build-1", claimed_by="owner-1", session="builder-session"),
            row("review-s1-alice-a1", session="old-stage-session"),
            row("review-s1-blake-a1"),
            row("review-s2-alice-a1", claimed_by="owner-1", session="reviewer-alice"),
            row("review-s2-alice-a2", claimed_by="owner-1"),
            row("review-s2-blake-a1", claimed_by="owner-1", session="reviewer-blake"),
            row("review-s2-bob-a1"),
            row("review-s2-carl-a1", claimed_by="owner-1"),
            row("review-s2-dana-a1"),
            row("docs-1")]
    result = lane.escalate(workflow("solo", "solo", stage=stage, jobs=jobs), "critical_finding")
    assert result == effect("critical_finding", "solo",
                            sessions=["reviewer-alice", "reviewer-blake"],
                            removed=["review-s2-bob-a1", "review-s2-dana-a1"])


def test_escalate_without_a_stage_appends_and_removes_nothing(lane):
    jobs = [row("build-1", claimed_by="owner-1", session="builder-session"), row("docs-1")]
    result = lane.escalate(workflow("fast-track", "solo", jobs=jobs, rework_cap=3), "suite_red")
    assert result == effect("suite_red", "fast-track", cap=3)


# -- policy.bind ------------------------------------------------------------------


def work(code_lane: str = "solo", *, cards: int = 1, phase: str = "build", **extra) -> dict:
    return {"phase": phase, "prd": "00020-x.md", "prd_sha256": "a" * 64, "lane": code_lane,
            "code_lane": {"lane": code_lane,
                          "cards": [f"00020-x#card-{index}" for index in range(1, cards + 1)]},
            **extra}


def refusal(policy, protocol, *args) -> str:
    with pytest.raises(protocol.ProtocolError) as caught:
        policy.bind(*args)
    return caught.value.code


def test_bind_constants_are_the_contract(policy):
    assert policy.REWORK_CAP_MAX == 8
    assert policy.CYCLE_CAP_DEFAULT == {"fast-track": 1, "solo": 1}


@pytest.mark.parametrize("phase", ["review", "done", "", None, "plan", "BUILD", "build "])
def test_bind_refuses_outside_the_build_phase(policy, protocol, phase):
    for lane_name in ("solo", "fast-track", "full"):
        assert refusal(policy, protocol, lane_name, "r", work(phase=phase)) == "bind_phase"
    assert refusal(policy, protocol, "solo", "r", work("full", phase="review")) == "bind_phase"


@pytest.mark.parametrize(("lane_name", "item"), [
    ("solo", work("fast-track")), ("solo", work("full")), ("fast-track", work("full")),
    ("solo", work("solo", lane_escalated={"from": "solo", "signal": "suite_red"})),
    ("fast-track", work("solo", lane_escalated={"from": "solo", "signal": "unnamed_path"})),
    ("solo", {**work("fast-track"), "lane": "solo"}),
    ("fast-track", {**work("full", cards=1), "lane": "fast-track"}),
])
def test_bind_refuses_a_lane_below_the_floor(policy, protocol, lane_name, item):
    assert refusal(policy, protocol, lane_name, "override", item) == "lane_below_floor"


@pytest.mark.parametrize("cards", [0, 2, 3])
def test_bind_refuses_a_fast_track_without_exactly_one_card(policy, protocol, cards):
    for code_lane in ("solo", "fast-track"):
        item = work(code_lane, cards=cards)
        assert refusal(policy, protocol, "fast-track", "card_sized", item) == "uncardable"
    assert policy.bind("full", "override", work("fast-track", cards=cards))["lane"] == "full"


@pytest.mark.parametrize(("code_lane", "reason"), [("fast-track", "card_sized"),
                                                   ("solo", "override")])
def test_bind_admits_a_one_card_fast_track_with_cap_one(policy, code_lane, reason):
    assert policy.bind("fast-track", reason, work(code_lane, rework_cap=5)) == {
        "lane": "fast-track", "lane_reason": reason, "review_cap": 1}


@pytest.mark.parametrize(("extra", "cap"), [
    ({}, 2), ({"rework_cap": None}, 2), ({"rework_cap": 0}, 2), ({"rework_cap": 5}, 5),
    ({"rework_cap": 8}, 8)])
def test_bind_full_takes_rework_cap_or_two(policy, extra, cap):
    for code_lane, reason in (("solo", "override"), ("full", "uncardable")):
        assert policy.bind("full", reason, work(code_lane, **extra)) == {
            "lane": "full", "lane_reason": reason, "review_cap": cap}


@pytest.mark.parametrize(("lane_name", "code_lane"), [("full", "full"), ("full", "solo"),
                                                       ("solo", "solo"), ("fast-track", "solo")])
def test_bind_refuses_rework_cap_above_eight(policy, protocol, lane_name, code_lane):
    for cap in (9, 20):
        item = work(code_lane, rework_cap=cap)
        assert refusal(policy, protocol, lane_name, "r", item) == "rework_cap_too_large"


def test_bind_admits_solo_with_cap_one(policy):
    for reason, extra in (("no_production_code", {}), ("override", {"rework_cap": 6})):
        assert policy.bind("solo", reason, work("solo", **extra)) == {
            "lane": "solo", "lane_reason": reason, "review_cap": 1}


def test_bind_refusals_apply_in_contract_order(policy, protocol):
    escalated = {"lane_escalated": {"from": "solo", "signal": "suite_red"}}
    assert refusal(policy, protocol, "solo", "r",
                   work("full", cards=0, phase="review", rework_cap=9)) == "bind_phase"
    assert refusal(policy, protocol, "fast-track", "r",
                   work("solo", cards=0, rework_cap=9, **escalated)) == "lane_below_floor"
    assert refusal(policy, protocol, "fast-track", "r",
                   work("solo", cards=2, rework_cap=9)) == "uncardable"


def test_bind_still_rejects_an_unknown_lane(policy, protocol):
    for lane_name in ("turbo", "FULL", "", None):
        assert refusal(policy, protocol, lane_name, "r", work("solo")) == "rejected_evidence"
