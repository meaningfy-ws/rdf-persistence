"""Run the tests that cover the files changed against a base branch.

See the how-to ``howto/test.adoc``, section *Test control for your project*.

A project supplies a classifier, a module or object with ``classify(path)`` and
``is_testmon_visible(path)`` (the ``Classifier`` protocol), and a ``ChangedTestsLayout``; then
``sys.exit(changed_tests.main(classifier, layout))`` in its own ``tests/changed.py`` and
``python -m tests.changed`` runs the tests of the change. ``BASE`` names the base (default
``develop``), ``PYTEST_CHANGED_N`` the workers.

The planner makes the pytest runs and exits with their status: 0 passed or nothing to run,
pytest's 1, 2 and 4 as they are, pytest's 3 as 2, 2 for a bad ``PYTEST_CHANGED_N``, and 75 for "run
the project's full fast suite"; reasons, hints and messages go to stderr. Run on its own, with no
classifier, the module prints its usage and exits 2.

With sound selection data the planner also reads the seed's commit (``.testmondata.commit``, written
by the seed) and lists the files that differ from it: a file that falls back to the full suite
(a ``Makefile``, a lock file) but is unchanged since the seed gives a hint instead, since the data was
recorded with that file as it is. A file changed after the seed still falls back, as does a shared
file reverted to the base's content after the seed. The data check and the commit are read under
one shared lock. A seed that swaps between the plan and a testmon run gives that run newer data than
the plan read (the race of before, not a new one).
"""

import os
import subprocess
import sys
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path

from rdf_persistence.testkit.generated.rp_testkit import (
    ChangedTestsInvocation,
    ChangedTestsLayout,
    SelectionDataOutcome,
)
from rdf_persistence_test_control.changed_git import (
    GitError,
    changed_files,
    changed_since,
    git,
    seed_commit,
)
from rdf_persistence_test_control.changed_selection import TESTMON, Classifier, plan, select
from rdf_persistence_test_control.selection_files import (
    MESSAGES,
    check,
    current_packages,
    worktree_lock,
)

__all__ = [
    "FALLBACK_EXIT",
    "Classifier",
    "GitError",
    "UsageError",
    "changed_files",
    "changed_since",
    "main",
    "plan",
    "seed_commit",
    "select",
]

FALLBACK_EXIT = 75
NO_TESTS_EXIT = 5  # pytest: no test collected
USAGE_EXIT = 2
# pytest's exit status to ours (PD-4); a status not listed (a crash, a signal) is 1.
PYTEST_STATUS = {0: 0, 1: 1, 2: 2, 3: 2, 4: 4, NO_TESTS_EXIT: 0}


# nosemgrep: mfy-exception-outside-exceptions-module -- exported by this command module, the one that raises it (D-4)
class UsageError(Exception):
    """An input of the run is wrong (PYTEST_CHANGED_N); the exit status is 2."""


Runner = Callable[[Sequence[str]], int]
DataState = Callable[[Path], SelectionDataOutcome]
Lock = Callable[[Path], AbstractContextManager[None]]


def _run_pytest(arguments: Sequence[str]) -> int:
    return subprocess.run([sys.executable, "-m", "pytest", *arguments], check=False).returncode


def _data_state(root: Path) -> SelectionDataOutcome:
    return check(root, current_packages())


def _say_waiting() -> None:
    print("waiting for the worktree lock: a seed swap holds it", file=sys.stderr, flush=True)


def _shared_lock(root: Path) -> AbstractContextManager[None]:
    return worktree_lock(root, exclusive=False, on_wait=_say_waiting)


def exit_status(pytest_exit: int) -> int:
    """Our exit status for one pytest run: 5 passes, 3 becomes 2, 1, 2 and 4 stay, the rest is 1."""
    return PYTEST_STATUS.get(pytest_exit, 1)


def _workers(default: int) -> int:
    """The workers of PYTEST_CHANGED_N: a decimal integer of 1 or more, or `default` if unset."""
    value = os.environ.get("PYTEST_CHANGED_N")  # noqa: TID251 -- the command line is this module's config boundary
    if not value:
        return default
    if not (value.isascii() and value.isdigit() and int(value) >= 1):
        raise UsageError(f"PYTEST_CHANGED_N must be a positive integer, got '{value}'")
    return int(value)


def _run_plan(
    invocations: Sequence[ChangedTestsInvocation], root: Path, run: Runner, lock: Lock
) -> int:
    for invocation in invocations:
        uses_data = TESTMON[0] in invocation.arguments
        with lock(root) if uses_data else nullcontext():
            pytest_exit = run(invocation.arguments)
        if pytest_exit == NO_TESTS_EXIT:
            what = "testmon selected no test" if uses_data else "no test collected"
            print(what, file=sys.stderr)
        status = exit_status(pytest_exit)
        if status != 0:
            return status
    return 0


def _since_seed(commit: str | None) -> list[str] | None:
    """The paths that differ from the seed's commit; ``None`` without a commit.

    Raises ``GitError`` when git cannot say; ``main`` turns that into a hint.
    """
    return None if commit is None else changed_since(commit)


def main(
    classifier: Classifier,
    layout: ChangedTestsLayout,
    *,
    run: Runner = _run_pytest,
    data_state: DataState = _data_state,
    lock: Lock = _shared_lock,
) -> int:
    """Run the tests of the files changed against BASE; the exit codes are in the module docstring.

    ``run``, ``data_state`` and ``lock`` are test seams, not stable API: a project passes only the
    classifier and the layout.
    """
    try:
        workers = _workers(layout.default_workers)
    except UsageError as error:
        print(error, file=sys.stderr)
        return USAGE_EXIT
    base = os.environ.get("BASE", "develop")  # noqa: TID251 -- the command line is this module's config boundary
    try:
        root = Path(git("rev-parse", "--show-toplevel").strip())
        os.chdir(root)
        changed = changed_files(base)
    except GitError as error:
        print(f"{error}; running make test-fast", file=sys.stderr)
        return FALLBACK_EXIT
    with lock(root):  # one seed's data with its own commit (PD-8)
        outcome = data_state(root)
        commit = seed_commit(root)
    if outcome in MESSAGES:
        print(MESSAGES[outcome], file=sys.stderr)
    with_data = outcome is SelectionDataOutcome.SOUND
    seed_hints: list[str] = []
    try:
        since_seed = _since_seed(commit if with_data else None)
    except GitError as error:
        since_seed = None
        seed_hints.append(f"cannot read the seed's commit {commit}: {error}")
    tests_plan = plan(
        changed,
        with_data,
        lambda p: Path(p).exists(),
        workers,
        classifier,
        layout,
        since_seed=since_seed,
    )
    for hint in [*seed_hints, *tests_plan.hints]:
        print(hint, file=sys.stderr)
    if tests_plan.fallback_reasons:
        print(*tests_plan.fallback_reasons, sep="\n", file=sys.stderr)
        return FALLBACK_EXIT
    if not tests_plan.invocations:
        print(f"nothing to run against {base}", file=sys.stderr)
        return 0
    return _run_plan(tests_plan.invocations, root, run, lock)


def _usage() -> int:
    """What running the module by name does: it has no classifier, so it says how to use it."""
    try:
        _workers(1)  # a bad PYTEST_CHANGED_N is reported first, as ``main`` does
    except UsageError as error:
        print(error, file=sys.stderr)
        return USAGE_EXIT
    print(
        "usage: a project's tests/changed.py calls "
        "sys.exit(changed_tests.main(classifier, layout)); see the how-to guides, "
        "'Test control for your project'",
        file=sys.stderr,
    )
    return USAGE_EXIT


if __name__ == "__main__":
    sys.exit(_usage())
