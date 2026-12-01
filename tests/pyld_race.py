"""A race on pyld's shared caches, made reliable (#640).

pyld keeps module-level, unlocked ``LRUCache``s. At their own sizes a race is rare; at two entries
every insert evicts, so threads that start together collide on almost every call. No sleep, no retry.
"""

import threading
from collections.abc import Callable

import pytest
from cachetools import LRUCache
from pyld import jsonld

CACHES = ("_inverse_context_cache", "_resolved_context_cache")
START_TIMEOUT = 30  # seconds the threads wait for each other at the barrier
JOIN_TIMEOUT = 60  # seconds a thread may take before it counts as stuck


def tiny_pyld_caches(monkeypatch: pytest.MonkeyPatch) -> None:
    """Shrink pyld's two module caches to two entries until the test ends (``monkeypatch`` undoes it)."""
    for name in CACHES:
        assert hasattr(jsonld, name), f"pyld.jsonld no longer has {name}: update tests/pyld_race.py"
    for name in CACHES:
        monkeypatch.setattr(jsonld, name, LRUCache(maxsize=2))


def race(work: Callable[[], object], threads: int = 8, calls: int = 50) -> list[BaseException]:
    """Run ``work`` ``calls`` times in each of ``threads`` threads that start together.

    Returns every exception a thread raised, and a ``TimeoutError`` for each thread still alive
    after its join timeout; an empty list means no call failed.
    """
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

    workers = [threading.Thread(target=run, daemon=True) for _ in range(threads)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=JOIN_TIMEOUT)
        if worker.is_alive():
            failures.append(TimeoutError(f"{worker.name} did not end within {JOIN_TIMEOUT} s"))
    return failures
