"""Tree observation: verification.observe_tree, refused_shape and ShapeRefused."""

from __future__ import annotations

import os
import re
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
HEX40 = re.compile(r"[0-9a-f]{40}")
SAME = "same content for rename detection\n" * 20
GIT_ENV = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")} | {
    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.com",
}
NESTED = {"README.md": "top\n", f"{STORE}/a.md": "top store\n",
          "proj/README.md": "nested\n", f"proj/{STORE}/a.md": "nested store\n"}


@pytest.fixture
def verification():
    from autopilot_state import verification as module
    return module


@pytest.fixture
def bounded():
    from autopilot_state import bounded as module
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


def link(repo: Path, rel: str, target: str) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    os.symlink(target, path)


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


def observed_clean(verification, repo_root: Path) -> bool:
    return verification.observe_tree(str(repo_root), deadline=deadline())["clean"]


def shape_rule(verification, repo_root: Path) -> str | None:
    """The rule observe_tree refuses on, or None after checking it saw a clean tree."""
    try:
        observed = verification.observe_tree(str(repo_root), deadline=deadline())
    except verification.ShapeRefused as refused:
        assert isinstance(refused.rule, str)
        return refused.rule
    assert observed["clean"] is True
    return None


# -- ShapeRefused and refused_shape over a plain listing ------------------------


def test_shape_refused_is_an_exception_carrying_its_rule(verification):
    for rule in ("store_link", "submodule_unsupported"):
        refused = verification.ShapeRefused(rule)
        assert isinstance(refused, Exception)
        assert refused.rule == rule


def test_submodule_refused(verification, tmp_path, monkeypatch):
    repo = make_repo(tmp_path / "repo", {"README.md": "r\n", "lib/a.txt": "a\n"})
    monkeypatch.chdir(repo)
    blob, head = git(repo, "rev-parse", "HEAD:lib/a.txt"), git(repo, "rev-parse", "HEAD")
    plain = [("README.md", 100644, blob), ("bin/run", 100755, blob)]
    assert verification.refused_shape([]) is None
    assert verification.refused_shape(plain) is None
    assert verification.refused_shape([("vendor/lib", 100644, blob), *plain]) is None
    for listing in ([("vendor/lib", 160000, head), *plain],
                    [*plain, ("deep/x/vendor", 160000, head)],
                    [*plain, ("mid/vendor", 160000, head), ("lib/a.txt", 100644, blob), *plain]):
        assert verification.refused_shape(listing) == "submodule_unsupported"
    assert shape_rule(verification, repo) is None
    git(repo, "update-index", "--add", "--cacheinfo", f"160000,{head},vendor/lib")
    (repo / "vendor" / "lib").mkdir(parents=True)
    git(repo, "commit", "-q", "-m", "gitlink")
    assert shape_rule(verification, repo) == "submodule_unsupported"


def test_refused_shape_refuses_a_store_link_entry_beside_a_gitlink(
        verification, tmp_path, monkeypatch):
    repo = make_repo(tmp_path / "repo", {"README.md": "r\n", f"{STORE}/a.md": "s\n"})
    link(repo, "src/readme.md", "../README.md")
    link(repo, "src/notes.md", f"../{STORE}/a.md")
    head = commit(repo, "one harmless link and one store link")
    monkeypatch.chdir(repo)
    harmless = git(repo, "rev-parse", "HEAD:src/readme.md")
    bad = git(repo, "rev-parse", "HEAD:src/notes.md")
    plain = ("README.md", 100644, git(repo, "rev-parse", "HEAD:README.md"))
    assert verification.refused_shape([plain, ("src/readme.md", 120000, harmless)]) is None
    assert verification.refused_shape(
        [plain, ("src/notes.md", 120000, bad), ("src/readme.md", 120000, harmless)]) == "store_link"
    both = verification.refused_shape(
        [plain, ("src/notes.md", 120000, bad), ("vendor/lib", 160000, head)])
    assert both in ("store_link", "submodule_unsupported")


# -- store_link: symlinks seen through observe_tree ---------------------------


@pytest.mark.parametrize("target", [f"../{STORE}/notes.md", f"../{SCRATCH}/notes.md"])
def test_product_link_to_store_file_refused(verification, tmp_path, target):
    repo = make_repo(tmp_path / "repo", {
        f"{STORE}/notes.md": "n\n", f"{SCRATCH}/notes.md": "t\n",
        "docs/dev/project-management-other/notes.md": "o\n", "src/a.py": "a\n"})
    link(repo, "src/near.md", "../docs/dev/project-management-other/notes.md")
    commit(repo, "near miss")
    assert shape_rule(verification, repo) is None
    link(repo, "src/notes.md", target)
    commit(repo, "product link")
    assert shape_rule(verification, repo) == "store_link"


@pytest.mark.parametrize("target", ["/etc/hosts", "ABSOLUTE_README"])
def test_absolute_link_refused(verification, tmp_path, target):
    repo = make_repo(tmp_path / "repo", {"README.md": "r\n", "src/a.py": "a\n"})
    link(repo, "src/readme.md", "../README.md")
    commit(repo, "relative link")
    assert shape_rule(verification, repo) is None
    link(repo, "src/abs", str(repo / "README.md") if target == "ABSOLUTE_README" else target)
    commit(repo, "absolute link")
    assert shape_rule(verification, repo) == "store_link"


@pytest.mark.parametrize("store_root", [STORE, SCRATCH])
def test_link_located_in_the_store_refused(verification, tmp_path, store_root):
    repo = make_repo(tmp_path / "repo", {f"{store_root}/a.md": "a\n", "lib/b.md": "b\n"})
    link(repo, "lib/alias.md", "b.md")
    commit(repo, "product link to a product file")
    assert shape_rule(verification, repo) is None
    link(repo, f"{store_root}/alias.md", "../../../lib/b.md")
    commit(repo, "link inside the store")
    assert shape_rule(verification, repo) == "store_link"


@pytest.mark.parametrize("target", ["../docs/dev", "../docs", "../docs/dev/", ".."])
def test_intermediate_store_dir_link_refused(verification, tmp_path, target):
    repo = make_repo(tmp_path / "repo", {f"{STORE}/a.md": "a\n", "docs/dev/other/a.md": "o\n",
                                         "docs/devx/a.md": "x\n", "src/a.py": "a\n"})
    link(repo, "src/other", "../docs/dev/other")
    link(repo, "src/devx", "../docs/devx")
    commit(repo, "near misses")
    assert shape_rule(verification, repo) is None
    link(repo, "src/ancestor", target)
    commit(repo, "ancestor link")
    assert shape_rule(verification, repo) == "store_link"


@pytest.mark.parametrize("target", [f"../{STORE}", f"../{STORE}/", f"../{SCRATCH}",
                                    f"../lib/../{STORE}"])
def test_link_to_store_root_itself_refused(verification, tmp_path, target):
    repo = make_repo(tmp_path / "repo", {
        f"{STORE}/a.md": "a\n", f"{SCRATCH}/a.md": "t\n",
        "docs/dev/project-management-other/a.md": "o\n", "lib/a.py": "a\n"})
    link(repo, "src/sibling", "../docs/dev/project-management-other")
    commit(repo, "prefix-sharing sibling")
    assert shape_rule(verification, repo) is None
    link(repo, "src/store", target)
    commit(repo, "store root link")
    assert shape_rule(verification, repo) == "store_link"


@pytest.mark.parametrize("alias_target", [STORE, "lib"])
def test_ignored_dir_link_into_store_refused(verification, tmp_path, alias_target):
    repo = make_repo(tmp_path / "repo", {".gitignore": "/alias\n", f"{STORE}/a.md": "a\n",
                                         "lib/a.md": "l\n"})
    link(repo, "src/real.md", "../lib/a.md")
    commit(repo, "link through a real directory")
    assert shape_rule(verification, repo) is None
    link(repo, "alias", alias_target)  # ignored work-tree symlink, never tracked
    link(repo, "src/note.md", "../alias/a.md")
    commit(repo, "link through an ignored directory link")
    assert "alias" not in git(repo, "ls-files").splitlines()
    assert shape_rule(verification, repo) == "store_link"


def test_link_escaping_the_toplevel_refused(verification, tmp_path):
    repo = make_repo(tmp_path / "repo", {"lib/a.md": "a\n"})
    link(repo, "lib/up.md", "../lib/a.md")
    commit(repo, "stays inside")
    assert shape_rule(verification, repo) is None
    link(repo, "lib/out.md", "../../outside.md")
    commit(repo, "escapes")
    assert shape_rule(verification, repo) == "store_link"


def test_sibling_link_into_nested_store(verification, tmp_path):
    sibling = make_repo(tmp_path / "sibling", NESTED)
    link(sibling, "tools/bin/notes.md", f"../../proj/{STORE}/a.md")
    commit(sibling, "sibling link into the nested store")
    assert shape_rule(verification, sibling / "proj") == "store_link"
    assert shape_rule(verification, sibling) is None  # proj's store is product to the top
    top = make_repo(tmp_path / "top", NESTED)
    link(top, "tools/bin/notes.md", f"../../{STORE}/a.md")
    commit(top, "link into the toplevel store")
    assert shape_rule(verification, top) == "store_link"
    assert shape_rule(verification, top / "proj") is None  # not the nested project's store


def test_store_symlink_makes_tree_unclean(verification, tmp_path):
    repo = make_repo(tmp_path / "repo", {"lib/v1/a.txt": "a\n", "README.md": "r\n"})
    link(repo, "lib/current", "v1/a.txt")
    link(repo, "bin/tool", "../lib/v1/a.txt")
    link(repo, "readme", "README.md")
    commit(repo, "harmless product links")
    observed = verification.observe_tree(str(repo), deadline=deadline())
    assert observed["clean"] is True
    assert observed["head"] == git(repo, "rev-parse", "HEAD")


@pytest.mark.parametrize("bad_name", ["0_first", "n_middle", "zz_last"])
def test_every_symlink_in_a_tree_is_checked(verification, tmp_path, bad_name):
    repo = make_repo(tmp_path / "repo", {"lib/a.txt": "a\n", "lib/b.txt": "b\n",
                                         "README.md": "r\n", f"{STORE}/a.md": "s\n"})
    for name, target in (("a_link", "lib/a.txt"), ("m_link", "lib/b.txt"),
                         ("z_link", "README.md")):
        link(repo, f"links/{name}", f"../{target}")
    commit(repo, "three harmless links")
    assert shape_rule(verification, repo) is None
    link(repo, f"links/{bad_name}", f"../{STORE}/a.md")
    commit(repo, "one store link among them")
    assert shape_rule(verification, repo) == "store_link"


# -- observe_tree: head, tree and dirt ------------------------------------------


def test_observe_tree_reports_head_tree_and_clean_for_each_repo(verification, tmp_path):
    trees = []
    for name in ("one", "two"):
        repo = make_repo(tmp_path / name, {"README.md": f"{name}\n", "lib/a.py": name})
        for _ in range(2):
            observed = verification.observe_tree(str(repo), deadline=deadline())
            assert observed == {"head": git(repo, "rev-parse", "HEAD"),
                                "tree": git(repo, "rev-parse", "HEAD^{tree}"), "clean": True}
            assert HEX40.fullmatch(observed["head"]) and HEX40.fullmatch(observed["tree"])
            trees.append(observed["tree"])
            write(repo, {"lib/a.py": f"{name} second\n"})
            commit(repo, "second")
    assert len(set(trees)) == 4


@pytest.mark.parametrize(("rel", "clean"), [
    (f"{STORE}/scratch.txt", True), (f"{SCRATCH}/scratch.txt", True),
    (f"{STORE}/deep/er/scratch.txt", True), ("scratch.txt", False),
    ("lib/new/scratch.txt", False), ("docs/dev/project-management-other/scratch.txt", False),
    ("docs/dev/tmpfile.txt", False), ("docs/dev/tmp-other/a.md", False),
    (f"other/{STORE}/scratch.txt", False),
])
def test_untracked_file_is_dirt_only_outside_the_store(verification, tmp_path, rel, clean):
    repo = make_repo(tmp_path / "repo", {"README.md": "r\n", "lib/a.py": "a\n"})
    write(repo, {rel: "scratch\n"})
    assert observed_clean(verification, repo) is clean


def test_one_product_change_among_store_changes_is_dirt(verification, tmp_path):
    repo = make_repo(tmp_path / "repo", {"lib/a.py": "a\n", f"{STORE}/a.md": "s\n"})
    write(repo, {f"{STORE}/a.md": "edited\n", f"{STORE}/b.md": "new\n", f"{SCRATCH}/c": "t\n"})
    assert observed_clean(verification, repo) is True
    write(repo, {"lib/a.py": "edited\n"})
    assert observed_clean(verification, repo) is False
    git(repo, "checkout", "--", "lib/a.py")
    (repo / "lib" / "a.py").unlink()
    assert observed_clean(verification, repo) is False  # a deletion is dirt too


@pytest.mark.parametrize(("source", "destination", "clean"), [
    ("lib/a.txt", "lib/b.txt", False),
    (f"{STORE}/a.md", f"{STORE}/b.md", True),
    (f"{STORE}/a.md", f"{SCRATCH}/a.md", True),
    ("lib/a.txt", f"{STORE}/a.txt", False),
    (f"{STORE}/a.md", "lib/a.md", False),
])
def test_rename_is_excused_only_when_both_paths_are_in_the_store(
        verification, tmp_path, source, destination, clean):
    repo = make_repo(tmp_path / "repo", {"lib/a.txt": SAME, f"{STORE}/a.md": SAME + "s\n"})
    (repo / destination).parent.mkdir(parents=True, exist_ok=True)
    git(repo, "mv", source, destination)
    assert git(repo, "status", "--porcelain=1").startswith("R  ")  # a real rename record
    assert observed_clean(verification, repo) is clean


@pytest.mark.parametrize(("rel", "flag", "clean"), [
    ("lib/a.txt", "--skip-worktree", False), ("lib/a.txt", "--assume-unchanged", False),
    (f"{STORE}/a.md", "--skip-worktree", True), (f"{STORE}/a.md", "--assume-unchanged", True),
])
def test_hidden_flag_outside_the_store_is_dirt(verification, tmp_path, rel, flag, clean):
    repo = make_repo(tmp_path / "repo", {"lib/a.txt": "a\n", f"{STORE}/a.md": "s\n"})
    git(repo, "update-index", flag, rel)
    write(repo, {rel: "edited behind the index\n"})
    assert git(repo, "status", "--porcelain=1", "--untracked-files=all") == ""
    assert observed_clean(verification, repo) is clean


@pytest.mark.parametrize(("rel", "clean"), [
    ("README.md", False), (f"{STORE}/a.md", False), (f"proj/{STORE}/a.md", True),
])
def test_hidden_flag_is_checked_at_the_git_toplevel(verification, tmp_path, rel, clean):
    repo = make_repo(tmp_path / "repo", NESTED)
    git(repo, "update-index", "--skip-worktree", rel)
    write(repo, {rel: "edited behind the index\n"})
    assert git(repo, "status", "--porcelain=1", "--untracked-files=all") == ""
    assert observed_clean(verification, repo / "proj") is clean


def test_nested_project_sees_outside_change(verification, tmp_path):
    repo = make_repo(tmp_path / "repo", NESTED)
    nested = repo / "proj"
    observed = verification.observe_tree(str(nested), deadline=deadline())
    assert observed == {"head": git(repo, "rev-parse", "HEAD"),
                        "tree": git(repo, "rev-parse", "HEAD^{tree}"), "clean": True}
    write(repo, {f"proj/{STORE}/scratch.txt": "nested store dirt\n"})
    assert observed_clean(verification, nested) is True
    write(repo, {f"{STORE}/scratch.txt": "toplevel store dirt\n"})
    assert observed_clean(verification, nested) is False  # not the nested project's store
    assert observed_clean(verification, repo) is False  # proj/docs/... is product here
    (repo / STORE / "scratch.txt").unlink()
    (repo / "proj" / STORE / "scratch.txt").unlink()
    write(repo, {"README.md": "changed at the toplevel\n"})
    assert observed_clean(verification, nested) is False


def test_failed_dirt_probe_not_passed(verification, bounded, tmp_path):
    repo = make_repo(tmp_path / "repo")
    (repo / ".git" / "index").write_bytes(b"not an index file")
    assert HEX40.fullmatch(git(repo, "rev-parse", "HEAD"))  # only the dirt probes fail
    with pytest.raises(bounded.GitError):
        verification.observe_tree(str(repo), deadline=deadline())
    broken = tmp_path / "broken"
    broken.mkdir()
    (broken / ".git").write_text(f"gitdir: {tmp_path / 'missing'}\n")
    with pytest.raises(bounded.GitError):
        verification.observe_tree(str(broken), deadline=deadline())
    healthy = make_repo(tmp_path / "healthy")
    with pytest.raises(bounded.BudgetError):
        verification.observe_tree(str(healthy), deadline=time.monotonic() - 1)
    assert observed_clean(verification, healthy) is True
