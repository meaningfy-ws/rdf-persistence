"""A race on pyld's shared caches, made reliable (#640).

pyld keeps module-level, unlocked ``LRUCache``s. At their own sizes a race is rare; at two entries
every insert evicts, so threads that start together collide on almost every call. No sleep, no retry.
"""

import sys
import threading
import time
import traceback
from collections.abc import Callable

import pytest
from cachetools import LRUCache
from pyld import jsonld

CACHES = ("_inverse_context_cache", "_resolved_context_cache")
START_TIMEOUT = 30  # seconds the threads wait for each other at the barrier
# Seconds the whole race may take before a thread still running counts as stuck: a hang, not a
# speed. All calls run one at a time under the lock; a nightly runner took 83 s (#703), local 2 s.
RACE_TIMEOUT = 240
WORKER_NAME = "race-"  # the prefix of the race's thread names


def tiny_pyld_caches(monkeypatch: pytest.MonkeyPatch) -> None:
    """Shrink pyld's two module caches to two entries until the test ends (``monkeypatch`` undoes it)."""
    for name in CACHES:
        assert hasattr(jsonld, name), f"pyld.jsonld no longer has {name}: update tests/pyld_race.py"
    for name in CACHES:
        monkeypatch.setattr(jsonld, name, LRUCache(maxsize=2))


def race(
    work: Callable[[], object], threads: int = 8, calls: int = 50, timeout: float = RACE_TIMEOUT
) -> list[BaseException]:
    """Run ``work`` ``calls`` times in each of ``threads`` threads that start together.

    Returns every exception a thread raised, and a ``TimeoutError`` for each thread still alive
    ``timeout`` seconds after the race started, with every thread's stack; an empty list means no
    call failed.
    """
    deadline = time.monotonic() + timeout
    barrier = threading.Barrier(threads, timeout=START_TIMEOUT)
    failures: list[BaseException] = []
    guard = threading.Lock()

    def run() -> None:
        try:
            barrier.wait()
            for _ in range(calls):
                work()
        except BaseException as error:  # noqa: BLE001  (the race reports whatever a thread raised)
            with guard:
                failures.append(error)

    workers = [
        threading.Thread(target=run, name=f"{WORKER_NAME}{index}", daemon=True)
        for index in range(threads)
    ]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=max(0.0, deadline - time.monotonic()))
        if worker.is_alive():
            failures.append(
                TimeoutError(
                    f"{worker.name} still running {timeout} s after the race started;"
                    f" threads:\n{_stacks()}"
                )
            )
    return failures


def _stacks() -> str:
    """Every thread's stack, named, so a thread stuck on a lock shows who holds it."""
    names = {thread.ident: thread.name for thread in threading.enumerate()}
    return "\n".join(
        f"--- {names.get(ident, ident)}:\n" + "".join(traceback.format_stack(frame))
        for ident, frame in sys._current_frames().items()
    )
