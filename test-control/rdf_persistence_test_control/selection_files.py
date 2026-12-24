"""The files of the test-selection data: their names, the worktree lock, the seed-file helpers and
the check of the data (see ``selection_data``, the tool that swaps them).

``worktree_lock`` is the shared/exclusive ``.testmondata.lock``, also used by ``changed_tests``.
"""

import fcntl
import os
import sqlite3
import subprocess
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from rdf_persistence.testkit.generated.rp_testkit import SelectionDataOutcome

DATA = ".testmondata"
SEED = ".testmondata.seed"
LOCK = ".testmondata.lock"
SEED_COMMIT = ".testmondata.commit"  # the sha of HEAD the seed ran on, beside the data it describes
SIDE_FILES = (".testmondata-wal", ".testmondata-shm")
RED_SEED_MESSAGE = "seed has failing tests: kept in this worktree, not shared"

DAMAGED_MESSAGE = "selection data is damaged: delete .testmondata and run make test-seed"
PACKAGES_MESSAGE = "packages changed since the seed: run make test-seed"


CHECK_EXIT: dict[SelectionDataOutcome, int] = {  # an index: the exit code of ``check`` per outcome
    SelectionDataOutcome.SOUND: 0,
    SelectionDataOutcome.DAMAGED: 3,
    SelectionDataOutcome.PACKAGES_CHANGED: 4,
    SelectionDataOutcome.NO_DATA: 5,
}
MESSAGES: dict[SelectionDataOutcome, str] = {  # an index: what ``check`` prints per outcome
    SelectionDataOutcome.DAMAGED: DAMAGED_MESSAGE,
    SelectionDataOutcome.PACKAGES_CHANGED: PACKAGES_MESSAGE,
}


@contextmanager
def worktree_lock(
    root: Path, *, exclusive: bool, on_wait: Callable[[], None] | None = None
) -> Iterator[None]:
    """Hold ``.testmondata.lock`` under ``root``, shared (builders) or exclusive (the swap).

    ``on_wait`` is called once when the lock is not free at once, before blocking.
    """
    fd = os.open(root / LOCK, os.O_RDWR | os.O_CREAT, 0o644)
    mode = fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
    try:
        try:
            fcntl.flock(fd, mode | fcntl.LOCK_NB)
        except BlockingIOError:
            if on_wait is not None:
                on_wait()
            fcntl.flock(fd, mode)
        yield
    finally:
        os.close(fd)  # closing releases the flock


def delete(*paths: Path) -> None:
    for path in paths:
        path.unlink(missing_ok=True)


def _delete_seed_files(root: Path) -> None:
    delete(*(p for p in root.iterdir() if p.name.startswith(SEED)))


def fold_into_one_file(seed: Path) -> None:
    con = sqlite3.connect(seed)
    try:
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        con.execute("PRAGMA journal_mode = DELETE").fetchall()
    finally:
        con.close()


def _head_commit(root: Path) -> str | None:
    """The sha of ``HEAD`` under ``root``; ``None`` without git, a repository or a commit."""
    try:
        done = subprocess.run(
            ["git", "rev-parse", "--verify", "HEAD"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    sha = done.stdout.strip()
    return sha if done.returncode == 0 and sha else None


def _tracked_tree_is_clean(root: Path) -> bool:
    """No tracked file differs from ``HEAD``; ``False`` when git cannot say."""
    try:
        done = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return False
    return done.returncode == 0 and not done.stdout.strip()


def seed_commit(root: Path) -> str | None:
    """The sha the seed can vouch for: ``HEAD``, when no tracked file differs from it."""
    return _head_commit(root) if _tracked_tree_is_clean(root) else None


def _seed_packages(con: sqlite3.Connection) -> list[str]:
    rows = con.execute("SELECT system_packages FROM environment").fetchall()
    return [row[0] for row in rows]


def check(root: Path, packages: str) -> SelectionDataOutcome:
    """Is ``.testmondata`` intact and recorded under the current ``packages``?"""
    return check_file(root / DATA, packages)


def check_file(data: Path, packages: str) -> SelectionDataOutcome:
    """Is the database ``data`` intact and recorded under the current ``packages``?"""
    if not data.exists():
        return SelectionDataOutcome.NO_DATA
    try:
        con = sqlite3.connect(f"{data.as_uri()}?mode=ro", uri=True)
        try:
            if con.execute("PRAGMA quick_check").fetchone() != ("ok",):
                return SelectionDataOutcome.DAMAGED
            seen = _seed_packages(con)
        finally:
            con.close()
    except sqlite3.DatabaseError:
        return SelectionDataOutcome.DAMAGED
    if seen and packages not in seen:
        return SelectionDataOutcome.PACKAGES_CHANGED
    return SelectionDataOutcome.SOUND


def current_packages() -> str:
    """The package string testmon records, by testmon's own functions (it drops patch versions)."""
    from testmon.common import (  # type: ignore[import-untyped]  # -- testmon ships no types
        drop_patch_version,
        get_system_packages,
    )

    return str(drop_patch_version(get_system_packages()))
