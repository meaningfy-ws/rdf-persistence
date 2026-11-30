"""Swap and check the test-selection data; see the user manual, ``user-manual/test.adoc``,
section *Test control for your project*.

Run from the repository root as
``uv run python -m rdf_persistence.testkit.selection_data swap <pytest-exit-code>`` or
``... check``. ``swap`` moves ``.testmondata.seed`` over ``.testmondata`` after a seed run that
ended with pytest's exit 0 or 1, under the exclusive worktree lock; any other exit deletes the seed
files. ``check`` exits 0 for sound data and a distinct code, with a message, for each other
outcome. ``seed -- <command...>`` is the seed's whole cycle in one process: it deletes the seed
files, reads the commit ``HEAD`` is on, runs the command, then swaps and records that commit in
``.testmondata.commit`` (``SEED_COMMIT``), beside the data it describes: a swap deletes the file
first and writes it back only when it was given a commit, so a ``swap <exit>`` from the command
line, a worktree with no readable commit, or one whose tracked files differ from ``HEAD`` when the
seed starts (``git status --porcelain --untracked-files=no``), leaves none: ``HEAD`` would not
describe the data. The queue holds its lock throughout. ``worktree_lock`` is the shared/exclusive
``.testmondata.lock``, also used by ``changed_tests``.

The per-machine cache of green seeds (test-time-cuts PD-2): ``swap`` of a seed that ended with
exit 0 and has a commit also copies the folded seed, inside its exclusive section and before the
rename, to ``seeds/<commit>-<digest>.testmondata`` beside the queue's lock (``digest`` is the first
16 hex characters of the sha256 of ``current_packages()``), and keeps the newest 8 entries. A seed
of exit 1 stays in its worktree and says so; a failing store warns and leaves the exit code.
``restore`` (outside the queue) takes the entry of ``HEAD`` and these packages as the selection
data: exit 0 on a hit, 75 on a miss with one line why.
"""

import contextlib
import fcntl
import hashlib
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from rdf_persistence.testkit.generated.rp_testkit import SelectionDataOutcome

__all__ = [
    "CHECK_EXIT",
    "MESSAGES",
    "MISS_EXIT",
    "SEED_COMMIT",
    "check",
    "check_file",
    "current_packages",
    "default_cache_dir",
    "entry_name",
    "main",
    "restore",
    "seed",
    "store",
    "swap",
    "worktree_lock",
]

DATA = ".testmondata"
SEED = ".testmondata.seed"
LOCK = ".testmondata.lock"
SEED_COMMIT = ".testmondata.commit"  # the sha of HEAD the seed ran on, beside the data it describes
SIDE_FILES = (".testmondata-wal", ".testmondata-shm")
FINISHED_RUN_EXITS = (0, 1)  # pytest: all passed, some failed; the data is complete either way
NO_SEED_EXIT = 70
USAGE_EXIT = 64
MISS_EXIT = 75  # ``restore`` found no usable cached seed: the caller seeds as before
ENTRY_SUFFIX = ".testmondata"
DIGEST_LENGTH = 16
KEPT_ENTRIES = 8
TEMPORARY_MAX_AGE = 600  # seconds: an older ``<entry>.<pid>.tmp`` is left by an interrupted store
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


def _delete(*paths: Path) -> None:
    for path in paths:
        path.unlink(missing_ok=True)


def _delete_seed_files(root: Path) -> None:
    _delete(*(p for p in root.iterdir() if p.name.startswith(SEED)))


def _fold_into_one_file(seed: Path) -> None:
    con = sqlite3.connect(seed)
    try:
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        con.execute("PRAGMA journal_mode = DELETE").fetchall()
    finally:
        con.close()


def _say_waiting() -> None:
    print("waiting for the worktree lock: a builder's run holds it", file=sys.stderr, flush=True)


def _write_commit(root: Path, commit: str) -> None:
    temporary = root / f"{SEED_COMMIT}.tmp"
    temporary.write_text(commit + "\n")
    os.replace(temporary, root / SEED_COMMIT)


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


def _seed_commit(root: Path) -> str | None:
    """The sha the seed can vouch for: ``HEAD``, when no tracked file differs from it."""
    return _head_commit(root) if _tracked_tree_is_clean(root) else None


def default_cache_dir() -> Path:
    """``seeds/`` beside the queue's lock, so ``XDG_CACHE_HOME`` moves both."""
    # The directory of ``run_queue.lock_path``, repeated here: this module may import no other
    # testkit module (``test_test_control_imports.py``: a consumer may lack them).
    cache = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")  # noqa: TID251 - the cache location is this module's config boundary
    return Path(cache) / "meaningfy" / "seeds"


def entry_name(commit: str, packages: str) -> str:
    """The cache entry of a commit and a package string: ``<commit>-<digest>.testmondata``."""
    digest = hashlib.sha256(packages.encode()).hexdigest()[:DIGEST_LENGTH]
    return f"{commit}-{digest}{ENTRY_SUFFIX}"


def store(seed: Path, commit: str, cache_dir: Path | None = None) -> None:
    """Copy the folded ``seed`` into the cache as the entry of ``commit``, then keep the newest few.

    The copy goes to a per-process temporary file and is renamed whole, so a reader or a second
    store never sees half an entry. Raises ``OSError`` when the cache cannot be written.
    """
    cache = cache_dir or default_cache_dir()
    cache.mkdir(parents=True, exist_ok=True)
    entry = cache / entry_name(commit, current_packages())
    temporary = cache / f"{entry.name}.{os.getpid()}.tmp"
    try:
        shutil.copyfile(seed, temporary)  # a new mtime, so eviction by age works
        os.replace(temporary, entry)
    finally:
        temporary.unlink(missing_ok=True)
    try:
        _evict(cache)
    except OSError as error:  # the entry is stored; only the housekeeping failed
        print(f"cannot evict old seeds from the cache: {error}", file=sys.stderr)


def _mtime(path: Path) -> float | None:
    """The modification time of ``path``; ``None`` when a concurrent store evicted it meanwhile."""
    try:
        return path.stat().st_mtime
    except FileNotFoundError:
        return None


def _evict(cache: Path) -> None:
    """Keep the newest ``KEPT_ENTRIES`` entries; delete the temporary files of interrupted stores."""
    timed = [(p, _mtime(p)) for p in cache.glob(f"*{ENTRY_SUFFIX}")]
    entries = sorted(((m, p) for p, m in timed if m is not None), reverse=True)
    _delete(*(p for _, p in entries[KEPT_ENTRIES:]))
    oldest_in_progress = time.time() - TEMPORARY_MAX_AGE
    stale = [
        p for p in cache.glob(f"*{ENTRY_SUFFIX}.*.tmp") if (_mtime(p) or 0) < oldest_in_progress
    ]
    _delete(*stale)


def _store_or_warn(seed: Path, commit: str, cache_dir: Path | None) -> None:
    try:
        store(seed, commit, cache_dir)
    except OSError as error:
        print(
            f"cannot store the seed in the cache, it stays in this worktree: {error}",
            file=sys.stderr,
        )


def swap(
    root: Path,
    pytest_exit: int,
    *,
    commit: str | None = None,
    share: bool = True,
    cache_dir: Path | None = None,
) -> int:
    """Make the seed the selection data; returns the code ``main`` exits with.

    The commit file goes before the rename and, when ``commit`` is given, comes back after it, so
    it always describes the data beside it. With ``share``, a seed of exit 0 and a commit is also
    copied into the per-machine cache, inside the exclusive section and before the rename; a seed of
    exit 1 says it is not shared; a failing store warns and leaves the exit code as it is.
    """
    seed = root / SEED
    if pytest_exit not in FINISHED_RUN_EXITS:
        _delete_seed_files(root)
        return pytest_exit
    if not seed.exists():
        print(f"no {SEED} to swap in", file=sys.stderr)
        return NO_SEED_EXIT
    _fold_into_one_file(seed)
    with worktree_lock(root, exclusive=True, on_wait=_say_waiting):
        _delete(*(root / name for name in SIDE_FILES))
        _delete(root / SEED_COMMIT)
        if share and pytest_exit == 0 and commit is not None:
            _store_or_warn(seed, commit, cache_dir)
        seed.rename(root / DATA)
        if commit is not None:
            _write_commit(root, commit)
    if share and pytest_exit == 1:
        print(RED_SEED_MESSAGE, file=sys.stderr)
    return pytest_exit


def seed(
    root: Path,
    command: Sequence[str],
    run: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> int:
    """Clean the seed files, run ``command`` (it writes the seed), swap; the swap's code (PD-7).

    The child inherits the environment, so ``TESTMON_DATAFILE`` reaches pytest, and the inheritable
    descriptors, so the queue's lock stays held (``close_fds=False``). A child killed by signal n
    counts as ``128 + n``, an interrupt of this process as 130; both leave the earlier data. A
    command that cannot start exits 127 with no swap.
    """
    try:
        _delete_seed_files(root)
    except OSError as error:
        print(f"cannot clean the seed files: {error}", file=sys.stderr)
        return 1
    commit = _seed_commit(root)  # before the run: a commit made during it counts as later
    try:
        returncode = run(list(command), check=False, close_fds=False).returncode
    except KeyboardInterrupt:
        return swap(root, 130, commit=commit)
    except OSError as error:
        print(f"cannot run {command[0]}: {error}", file=sys.stderr)
        return 127
    exit_code = 128 - returncode if returncode < 0 else returncode
    return swap(root, exit_code, commit=commit)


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
    from testmon.common import (  # type: ignore[import-untyped]  # testmon ships no types
        drop_patch_version,
        get_system_packages,
    )

    return str(drop_patch_version(get_system_packages()))


def _miss(why: str) -> int:
    print(f"no cached seed used: {why}", file=sys.stderr)
    return MISS_EXIT


def restore(root: Path, cache_dir: Path | None = None) -> int:
    """Take the cached seed of ``HEAD`` and these packages as the selection data; 0 on a hit.

    Outside the queue: a hit needs no workers. A miss exits 75 with one line why (no commit, no
    entry, a damaged entry, other packages); an ``OSError`` deletes the seed files and is a miss.
    The data goes in through ``swap``, so the worktree lock and the commit file are its own.
    """
    cache = cache_dir or default_cache_dir()
    try:
        _delete_seed_files(root)  # a killed seed's -wal must never be folded in
        commit = _seed_commit(root)
        if commit is None:
            return _miss("tracked files differ from HEAD, or HEAD is unknown")
        packages = current_packages()
        entry = cache / entry_name(commit, packages)
        if not entry.exists():
            return _miss(f"no cached seed for commit {commit[:12]} and these packages")
        copy = root / SEED
        shutil.copyfile(entry, copy)
        outcome = check_file(copy, packages)
        if outcome is SelectionDataOutcome.DAMAGED:
            _delete_seed_files(root)
            _delete(entry)
            return _miss("the cached seed is damaged and was deleted")
        if outcome is not SelectionDataOutcome.SOUND:
            _delete_seed_files(root)
            return _miss("the cached seed was recorded under other packages")
        return swap(root, 0, commit=commit, share=False)
    except OSError as error:
        with contextlib.suppress(OSError):
            _delete_seed_files(root)
        return _miss(f"the cache could not be read: {error}")


def main(argv: Sequence[str], root: Path | None = None) -> int:
    root = root or Path.cwd()
    match list(argv):
        case ["restore"]:
            return restore(root)
        case ["swap", code] if code.isascii() and code.isdigit():
            return swap(root, int(code))
        case ["seed", "--", first, *rest]:
            return seed(root, [first, *rest])
        case ["check"]:
            outcome = check(root, current_packages())
            if outcome in MESSAGES:
                print(MESSAGES[outcome])
            return CHECK_EXIT[outcome]
        case _:
            print(
                "usage: python -m rdf_persistence.testkit.selection_data swap <pytest-exit-code> | check"
                " | restore | seed -- <command...>",
                file=sys.stderr,
            )
            return USAGE_EXIT


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
