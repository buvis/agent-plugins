"""Code identity across commits: verification.store_only_between and same_code."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_controller_evidence_tree import (
    NESTED,
    SAME,
    STORE,
    commit,
    deadline,
    git,
    link,
    make_repo,
    write,
)


@pytest.fixture
def verification():
    from autopilot_state import verification as module
    return module


def between(verification, repo_root: Path, old: str, new: str) -> bool:
    return verification.store_only_between(str(repo_root), old, new, deadline=deadline())


def same(verification, repo_root: Path, head: str, tree: str | None = None) -> bool:
    return verification.same_code(str(repo_root), head, deadline=deadline(), tree=tree)


def base_repo(path: Path) -> Path:
    repo = make_repo(path, {"lib/a.txt": "a\n", f"{STORE}/a.md": "1\n"})
    link(repo, "bin/tool", "../lib/a.txt")
    commit(repo, "harmless product link")
    return repo


# -- store_only_between ------------------------------------------------------------


def test_store_only_between_true(verification, tmp_path):
    repo = base_repo(tmp_path / "repo")
    old = git(repo, "rev-parse", "HEAD")
    write(repo, {f"{STORE}/a.md": "2\n", f"{STORE}/sub/b.md": "b\n"})
    middle = commit(repo, "two store changes")
    (repo / STORE / "a.md").unlink()
    new = commit(repo, "store deletion")
    assert between(verification, repo, old, middle) is True
    assert between(verification, repo, old, new) is True
    assert between(verification, repo, new, new) is True


def test_store_only_between_false_non_ancestor(verification, tmp_path):
    repo = base_repo(tmp_path / "repo")
    base = git(repo, "rev-parse", "HEAD")
    git(repo, "checkout", "-q", "-b", "side")
    write(repo, {f"{STORE}/side.md": "side\n"})
    side = commit(repo, "store change on a side branch")
    git(repo, "checkout", "-q", "master")
    write(repo, {f"{STORE}/main.md": "main\n"})
    main = commit(repo, "store change on master")
    assert between(verification, repo, base, main) is True
    assert between(verification, repo, base, side) is True
    assert between(verification, repo, side, main) is False
    assert between(verification, repo, main, base) is False


@pytest.mark.parametrize("rel", ["lib/a.txt", "docs/dev/project-management-other/a.md",
                                 f"other/{STORE}/a.md", f"{STORE}.md", "README.md",
                                 "docs/dev/tmpfile.txt", "docs/dev/tmp-other/a.md"])
def test_store_only_between_false_product_change(verification, tmp_path, rel):
    repo = base_repo(tmp_path / "repo")
    old = git(repo, "rev-parse", "HEAD")
    write(repo, {f"{STORE}/a.md": "2\n", rel: "changed\n"})
    new = commit(repo, "store change plus one product change")
    assert between(verification, repo, old, new) is False


def test_store_only_between_false_when_a_product_file_moves_into_the_store(
        verification, tmp_path):
    repo = base_repo(tmp_path / "repo")
    write(repo, {"lib/b.txt": SAME})
    old = commit(repo, "a second product file")
    git(repo, "mv", "lib/b.txt", f"{STORE}/b.txt")
    new = commit(repo, "move the product file into the store")
    assert git(repo, "diff", "--name-status", "-M", old, new).startswith("R100")
    assert between(verification, repo, old, new) is False


def test_store_only_between_false_for_an_unknown_commit(verification, tmp_path):
    repo = base_repo(tmp_path / "repo")
    head = git(repo, "rev-parse", "HEAD")
    for missing in ("0" * 40, "1234abcd" * 5):
        assert between(verification, repo, missing, head) is False
        assert between(verification, repo, head, missing) is False


def test_store_only_between_uses_the_nested_project_store(verification, tmp_path):
    repo = make_repo(tmp_path / "repo", NESTED)
    old = git(repo, "rev-parse", "HEAD")
    write(repo, {f"proj/{STORE}/a.md": "nested 2\n"})
    nested_change = commit(repo, "nested store change")
    write(repo, {f"{STORE}/a.md": "top 2\n"})
    top_change = commit(repo, "toplevel store change")
    assert between(verification, repo / "proj", old, nested_change) is True
    assert between(verification, repo / "proj", nested_change, top_change) is False
    assert between(verification, repo, nested_change, top_change) is True
    assert between(verification, repo, old, nested_change) is False


def refused_rule(verification, repo: Path, old: str, new: str) -> str:
    with pytest.raises(verification.ShapeRefused) as caught:
        between(verification, repo, old, new)
    return caught.value.rule


def not_same_code(verification, repo: Path, head: str) -> bool:
    try:
        return same(verification, repo, head) is False
    except verification.ShapeRefused:
        return True


def test_store_link_removed_between_commits_not_same_code(verification, tmp_path):
    repo = base_repo(tmp_path / "repo")
    link(repo, f"{STORE}/alias.md", "a.md")
    old = commit(repo, "store link")
    (repo / STORE / "alias.md").unlink()
    write(repo, {f"{STORE}/b.md": "b\n"})
    new = commit(repo, "drop the store link")
    changed = git(repo, "diff", "--no-renames", "--name-only", old, new).splitlines()
    assert changed == [f"{STORE}/alias.md", f"{STORE}/b.md"]  # the diff is store-only
    assert refused_rule(verification, repo, old, new) == "store_link"
    assert not_same_code(verification, repo, old)


def test_store_link_added_between_commits_refused(verification, tmp_path):
    repo = base_repo(tmp_path / "repo")
    old = git(repo, "rev-parse", "HEAD")
    write(repo, {f"{STORE}/b.md": "b\n"})
    plain = commit(repo, "plain store change")
    assert between(verification, repo, old, plain) is True
    link(repo, f"{STORE}/alias.md", "a.md")
    new = commit(repo, "store link")
    assert refused_rule(verification, repo, old, new) == "store_link"
    assert refused_rule(verification, repo, plain, new) == "store_link"
    assert refused_rule(verification, repo, new, new) == "store_link"  # no old == new shortcut


# -- same_code -----------------------------------------------------------------------


def test_same_code_true(verification, tmp_path):
    repo = base_repo(tmp_path / "repo")
    head = git(repo, "rev-parse", "HEAD")
    assert same(verification, repo, head) is True
    write(repo, {f"{STORE}/a.md": "2\n", f"{STORE}/b.md": "b\n"})
    commit(repo, "store-only change")
    assert same(verification, repo, head) is True


def test_same_code_false_product_changed(verification, tmp_path):
    repo = base_repo(tmp_path / "repo")
    head = git(repo, "rev-parse", "HEAD")
    write(repo, {f"{STORE}/a.md": "2\n"})
    store_only = commit(repo, "store-only change")
    write(repo, {"lib/a.txt": "changed\n"})
    commit(repo, "product change")
    assert same(verification, repo, head) is False
    assert same(verification, repo, store_only) is False
    assert same(verification, repo, git(repo, "rev-parse", "HEAD")) is True


def test_same_code_false_when_the_tree_is_dirty(verification, tmp_path):
    repo = base_repo(tmp_path / "repo")
    head = git(repo, "rev-parse", "HEAD")
    write(repo, {"lib/new.py": "dirt\n"})
    assert same(verification, repo, head) is False
    (repo / "lib" / "new.py").unlink()
    write(repo, {f"{STORE}/scratch.md": "store dirt\n"})
    assert same(verification, repo, head) is True


def test_same_code_tree_mismatch_refused(verification, tmp_path):
    repo = base_repo(tmp_path / "repo")
    head = git(repo, "rev-parse", "HEAD")
    write(repo, {f"{STORE}/a.md": "2\n"})
    commit(repo, "store-only change")
    later_tree = git(repo, "rev-parse", "HEAD^{tree}")
    assert later_tree != git(repo, "rev-parse", f"{head}^{{tree}}")
    assert same(verification, repo, head) is True  # the path-diff check alone passes
    assert same(verification, repo, head, tree=later_tree) is False


def test_same_code_tree_match_passes(verification, tmp_path):
    repo = base_repo(tmp_path / "repo")
    head = git(repo, "rev-parse", "HEAD")
    head_tree = git(repo, "rev-parse", "HEAD^{tree}")
    write(repo, {f"{STORE}/a.md": "2\n"})
    later = commit(repo, "store-only change")
    later_tree = git(repo, "rev-parse", "HEAD^{tree}")
    assert same(verification, repo, head, tree=head_tree) is True
    assert same(verification, repo, later, tree=later_tree) is True
    assert same(verification, repo, later, tree=head_tree) is False
    write(repo, {"lib/a.txt": "changed\n"})
    commit(repo, "product change")
    assert same(verification, repo, head, tree=head_tree) is False  # a match never overrides
