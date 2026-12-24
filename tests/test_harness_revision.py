"""L-CF6-01: the harness revision where git cannot run in the image."""
import runner as R

REV = "80c2963f777edf80da7f892a135238811c89f94b"
TREE = "2b66f63e80b06684f316907dafb27ad8aa212a4c926975c5eece59864aac240f"
OTHER = "0" * 64


def test_git_answers_first():
    assert R.resolve_harness_revision(REV, False, TREE) == (REV, False, "git", [])


def test_no_git_no_declaration_leaves_the_revision_empty():
    assert R.resolve_harness_revision(None, None, TREE) == (None, None, None, [])


UNVERIFIED = ("harness revision declared, not verified against its commit "
              "(compare source_tree_sha256 with tools/harness_tree.py <revision>)")


def test_declared_revision_written_but_unverified_when_the_tree_matches():
    assert R.resolve_harness_revision(None, None, TREE, REV, TREE) == (
        REV, None, "declared, unverified", [UNVERIFIED])


def test_any_revision_with_the_right_tree_is_never_called_bound():
    # Codex review of #99: the harness cannot tell which commit a tree belongs to.
    rev, clean, basis, problems = R.resolve_harness_revision(None, None, TREE, "a" * 40, TREE)
    assert (rev, clean, basis) == ("a" * 40, None, "declared, unverified")
    assert UNVERIFIED in problems


def test_declared_revision_refused_when_the_tree_differs():
    rev, clean, basis, problems = R.resolve_harness_revision(None, None, TREE, REV, OTHER)
    assert (rev, clean, basis) == (None, None, None)
    assert problems == ["harness source tree differs from the declared revision's tree"]


def test_revision_alone_is_not_enough():
    rev, _, _, problems = R.resolve_harness_revision(None, None, TREE, REV, "")
    assert rev is None and problems


def test_malformed_declaration_is_refused():
    rev, _, _, problems = R.resolve_harness_revision(None, None, TREE, "80c2963", TREE)
    assert rev is None and problems


def test_declaration_contradicting_git_is_reported():
    rev, _, basis, problems = R.resolve_harness_revision(REV, False, TREE, "f" * 40, TREE)
    assert (rev, basis) == (REV, "git")
    assert problems == ["declared harness revision or source tree differs from what git and the files say"]


def test_tree_function_ignores_run_and_checkout_directories(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    before = R.harness_source_tree_sha256(tmp_path)
    for d in ("results", "__pycache__", ".git"):
        (tmp_path / d).mkdir()
        (tmp_path / d / "f").write_text("noise")
    assert R.harness_source_tree_sha256(tmp_path) == before
    (tmp_path / "b.py").write_text("")
    assert R.harness_source_tree_sha256(tmp_path) != before
