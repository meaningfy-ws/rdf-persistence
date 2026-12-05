"""Swap and check the test-selection data; see the how-to ``howto/test.adoc``,
section *Test control for your project*.

Run from the repository root as
``uv run python -m rdf_persistence_test_control.selection_data swap <pytest-exit-code>`` or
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
import os
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from rdf_persistence.testkit.generated.rp_testkit import SelectionDataOutcome
from rdf_persistence_test_control.seed_cache import (
    default_cache_dir,
    entry_name,
    store,
    store_or_warn,
)
from rdf_persistence_test_control.selection_files import (
    CHECK_EXIT,
    DATA,
    MESSAGES,
    RED_SEED_MESSAGE,
    SEED,
    SEED_COMMIT,
    SIDE_FILES,
    _delete_seed_files,
    check,
    check_file,
    current_packages,
    delete,
    fold_into_one_file,
    seed_commit,
    worktree_lock,
)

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

FINISHED_RUN_EXITS = (0, 1)  # pytest: all passed, some failed; the data is complete either way
NO_SEED_EXIT = 70
USAGE_EXIT = 64
MISS_EXIT = 75  # ``restore`` found no usable cached seed: the caller seeds as before


def _say_waiting() -> None:
    print("waiting for the worktree lock: a builder's run holds it", file=sys.stderr, flush=True)


def _write_commit(root: Path, commit: str) -> None:
    temporary = root / f"{SEED_COMMIT}.tmp"
    temporary.write_text(commit + "\n")
    os.replace(temporary, root / SEED_COMMIT)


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
    copied into the per-machine cache, inside the exclusive section and before the rename; a seed
    of exit 1 says it is not shared; a failing store warns and leaves the exit code as it is.
    """
    seed = root / SEED
    if pytest_exit not in FINISHED_RUN_EXITS:
        _delete_seed_files(root)
        return pytest_exit
    if not seed.exists():
        print(f"no {SEED} to swap in", file=sys.stderr)
        return NO_SEED_EXIT
    fold_into_one_file(seed)
    with worktree_lock(root, exclusive=True, on_wait=_say_waiting):
        delete(*(root / name for name in SIDE_FILES))
        delete(root / SEED_COMMIT)
        if share and pytest_exit == 0 and commit is not None:
            store_or_warn(seed, commit, cache_dir)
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
    commit = seed_commit(root)  # before the run: a commit made during it counts as later
    try:
        returncode = run(list(command), check=False, close_fds=False).returncode
    except KeyboardInterrupt:
        return swap(root, 130, commit=commit)
    except OSError as error:
        print(f"cannot run {command[0]}: {error}", file=sys.stderr)
        return 127
    exit_code = 128 - returncode if returncode < 0 else returncode
    return swap(root, exit_code, commit=commit)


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
        commit = seed_commit(root)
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
            delete(entry)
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
                "usage: python -m rdf_persistence_test_control.selection_data swap <pytest-exit-code> | check"
                " | restore | seed -- <command...>",
                file=sys.stderr,
            )
            return USAGE_EXIT


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
