"""The type check's mypy cache stays bounded (#537, test-and-cache-hygiene PD-1).

One cache per git repository, shared by its worktrees; a project in no repository (a temporary
folder) gets a cache removed when the check ends, so it leaves nothing in the user's cache folder.
"""

import subprocess
from pathlib import Path

import pytest

from rdf_persistence_generation.checks.importable import MYPY_CACHES, _mypy_cache

pytestmark = pytest.mark.spec(
    "rp-generation", "The type check's cache stays bounded", "a project in no git repository"
)


def _git(*args: str, cwd: Path) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
    )


def _repository(folder: Path) -> Path:
    folder.mkdir()
    _git("init", "-q", cwd=folder)
    _git("commit", "-q", "--allow-empty", "-m", "start", cwd=folder)
    return folder


@pytest.fixture
def caches(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The user's cache folder for the check, moved under ``tmp_path`` through the XDG setting."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "user-cache"))
    return tmp_path / "user-cache" / MYPY_CACHES


def _plain(folder: Path) -> Path:
    folder.mkdir()
    return folder


@pytest.mark.parametrize(
    ("make_base", "kept"),
    [(_repository, True), (_plain, False)],
    ids=["in-a-repository-kept", "in-no-repository-removed"],
)
def test_a_cache_is_kept_only_for_a_project_in_a_repository(tmp_path, caches, make_base, kept):
    base = make_base(tmp_path / "project")
    with _mypy_cache(base) as cache:
        assert cache.is_dir(), "mypy gets an existing cache folder while the check runs"
    assert cache.exists() is kept, "only a repository's cache outlives the check"
    left = list(caches.iterdir()) if caches.exists() else []
    assert len(left) == int(kept), f"the user's cache folder holds one cache at most, not {left}"


@pytest.mark.spec(
    "rp-generation", "The type check's cache stays bounded", "two worktrees of one repository"
)
def test_the_worktrees_of_one_repository_share_one_cache(tmp_path, caches):
    main = _repository(tmp_path / "main")
    _git("worktree", "add", "-q", "-b", "other", str(tmp_path / "other"), cwd=main)
    with _mypy_cache(main) as first, _mypy_cache(tmp_path / "other") as second:
        assert first == second, "a second worktree reuses the repository's cache"
