"""What a write costs: the SHACL share of a request and the wait on the two process-wide locks (DEC-4, D-6).

The tests print one row per figure (run with ``-s``); the budgets are the decision rules of DEC-4.
The fake store parses each request too, so the lock figures are an upper bound of a real store's.
"""

import asyncio
import statistics
import threading
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

import httpx
import pytest

from rdf_persistence.core.domain import sparql_parsing
from rdf_persistence.persistence.services import jsonld
from rdf_persistence.schema.services import shacl
from tests.toy_service import ADA, DUNE_BODY, TENANT_BODY, ToyService

pytestmark = pytest.mark.spec(none="design decision D-6")

RUNS = 5
SIZES = (1, 10, 100, 1000)
RULE_SIZE = 100
SHARE_AT_RULE_SIZE = 0.5
WRITERS = 8
LOCK_SHARE = 0.1
LOOP_WAIT_SECONDS = 0.05


def book_of(chapters: int) -> dict:
    """The toy book body with ``chapters`` chapters of one note each."""
    note = DUNE_BODY["chapters"][0]["notes"][0]
    return {
        **DUNE_BODY,
        "chapters": [{"number": n, "notes": [note]} for n in range(1, chapters + 1)],
    }


@dataclass
class Spy:
    """The summed time of the SHACL validation calls (they may run in worker threads)."""

    seconds: float = 0.0
    calls: int = 0
    _guard: threading.Lock = field(default_factory=threading.Lock)

    def add(self, seconds: float) -> None:
        with self._guard:
            self.seconds += seconds
            self.calls += 1

    def reset(self) -> None:
        with self._guard:
            self.seconds, self.calls = 0.0, 0


@dataclass
class TimingLock:
    """A lock that records how long each outermost acquire waited, and on which kind of thread.

    A nested acquire by the holder (the ``RLock`` case) is counted as nothing.
    """

    name: str
    inner: object
    loop_thread: int
    waits: list[tuple[float, bool]] = field(default_factory=list)
    _depth: threading.local = field(default_factory=threading.local)
    _guard: threading.Lock = field(default_factory=threading.Lock)

    def acquire(self, *args, **kwargs) -> bool:
        depth = getattr(self._depth, "n", 0)
        if depth:
            got = self.inner.acquire(*args, **kwargs)
            if got:
                self._depth.n = depth + 1
            return got
        started = time.perf_counter()
        got = self.inner.acquire(*args, **kwargs)
        waited = time.perf_counter() - started
        if got:
            self._depth.n = 1
            with self._guard:
                self.waits.append((waited, threading.get_ident() == self.loop_thread))
        return got

    def release(self) -> None:
        self._depth.n = getattr(self._depth, "n", 1) - 1
        self.inner.release()

    def __enter__(self) -> bool:
        return self.acquire()

    def __exit__(self, *exc) -> None:
        self.release()

    @property
    def total_wait(self) -> float:
        return sum(wait for wait, _ in self.waits)

    @property
    def max_loop_wait(self) -> float:
        return max((wait for wait, on_loop in self.waits if on_loop), default=0.0)


def install_timing_locks(patch: pytest.MonkeyPatch) -> dict[str, TimingLock]:
    """Put timing locks in place of the parser lock and the pyld lock; ``patch`` restores them."""
    loop_thread = threading.get_ident()
    locks = {
        "SPARQL_PARSER_LOCK": TimingLock(
            "SPARQL_PARSER_LOCK", sparql_parsing.SPARQL_PARSER_LOCK, loop_thread
        ),
        "_PYLD": TimingLock("_PYLD", jsonld._PYLD, loop_thread),
    }
    patch.setattr(sparql_parsing, "SPARQL_PARSER_LOCK", locks["SPARQL_PARSER_LOCK"])
    patch.setattr(jsonld, "_PYLD", locks["_PYLD"])
    return locks


@pytest.fixture
def timing_locks(monkeypatch: pytest.MonkeyPatch) -> dict[str, TimingLock]:
    return install_timing_locks(monkeypatch)


@pytest.fixture
def validate_spy(monkeypatch: pytest.MonkeyPatch) -> Spy:
    spy = Spy()
    real = shacl.validate_warm

    def timed(*args, **kwargs):
        started = time.perf_counter()
        try:
            return real(*args, **kwargs)
        finally:
            spy.add(time.perf_counter() - started)

    # _validate_on_a_copy looks validate_warm up in shacl's globals on each call (#838 moved it there)
    monkeypatch.setattr(shacl, "validate_warm", timed)
    return spy


@pytest.fixture
async def toy() -> AsyncIterator[ToyService]:
    service = ToyService()
    async with service.app.router.lifespan_context(service.app):
        yield service


async def tenant_of(client: httpx.AsyncClient, headers: dict[str, str]) -> str:
    made = await client.post("/libraries", json=TENANT_BODY, headers=headers)
    assert made.status_code == 201, made.text
    return made.headers["location"]


@pytest.mark.slow
@pytest.mark.timeout(600)  # one POST of 1,000 chapters takes about two minutes (DD-4)
async def test_the_shacl_share_of_a_book_write(toy: ToyService, validate_spy: Spy) -> None:
    """TC-1.1a: one row per size; at 100 chapters the validation is at most half the request."""
    shares: dict[int, float | None] = {}
    async with toy.client() as client:
        headers = toy.bearer(ADA)
        path = await tenant_of(client, headers)
        await client.post(f"{path}/books", json=book_of(1), headers=headers)  # the warm-up
        for size in SIZES:
            body = book_of(size)
            validated, requests = [], []
            status = 201
            for _ in range(RUNS if size <= RULE_SIZE else 1):  # 1,000 chapters take minutes
                validate_spy.reset()
                started = time.perf_counter()
                answer = await client.post(f"{path}/books", json=body, headers=headers)
                requests.append(time.perf_counter() - started)
                validated.append(validate_spy.seconds)
                status = answer.status_code
                if status != 201:
                    break
                assert validate_spy.calls >= 1, f"size={size}: the spy timed no validation"
            if status != 201:
                print(f"size={size} refused status={status}")
                shares[size] = None
                continue
            validate_s, request_s = statistics.median(validated), statistics.median(requests)
            shares[size] = validate_s / request_s
            print(
                f"size={size} median_validate_s={validate_s:.4f} "
                f"median_request_s={request_s:.4f} share={shares[size]:.3f}"
            )
    assert shares[RULE_SIZE] is not None, "100 chapters fit the default limits"
    assert shares[RULE_SIZE] <= SHARE_AT_RULE_SIZE, (
        "at 100 chapters SHACL is at most half the request"
    )


async def test_the_wait_on_the_two_locks(
    toy: ToyService, timing_locks: dict[str, TimingLock]
) -> None:
    """TC-1.1b: 8 concurrent writes of 100 chapters; each lock's share and its largest loop wait."""
    body = book_of(RULE_SIZE)
    async with toy.client() as client:
        headers = toy.bearer(ADA)
        path = await tenant_of(client, headers)
        await client.post(f"{path}/books", json=body, headers=headers)  # the warm-up
        for lock in timing_locks.values():
            lock.waits.clear()
        started = time.perf_counter()
        answers = await asyncio.gather(
            *(client.post(f"{path}/books", json=body, headers=headers) for _ in range(WRITERS))
        )
        wall = time.perf_counter() - started
    assert [a.status_code for a in answers] == [201] * WRITERS, "every concurrent write is created"
    for name, lock in timing_locks.items():
        share = lock.total_wait / (wall * WRITERS)
        print(
            f"lock={name} wait_s={lock.total_wait:.4f} wall_s={wall:.4f} share={share:.3f} "
            f"max_loop_wait_s={lock.max_loop_wait:.4f}"
        )
        assert share <= LOCK_SHARE, f"{name}: the writers wait at most a tenth of their time"
        assert lock.max_loop_wait <= LOOP_WAIT_SECONDS, f"{name}: the loop never waits over 50 ms"


def test_a_nested_acquire_adds_no_wait() -> None:
    """TC-1.1b (reentrancy): the holder's second acquire of the RLock is not timed."""
    lock = TimingLock("r", threading.RLock(), threading.get_ident())
    with lock, lock:
        pass
    assert len(lock.waits) == 1, "only the outermost acquire is recorded"


def test_the_timing_locks_are_taken_out_afterwards() -> None:
    """TC-1.1c: the module attributes are the originals once the patch ends."""
    parser, pyld = sparql_parsing.SPARQL_PARSER_LOCK, jsonld._PYLD
    with pytest.MonkeyPatch.context() as patch:
        install_timing_locks(patch)
        assert isinstance(sparql_parsing.SPARQL_PARSER_LOCK, TimingLock), "the lock is replaced"
    assert sparql_parsing.SPARQL_PARSER_LOCK is parser, "the parser lock is restored"
    assert jsonld._PYLD is pyld, "the pyld lock is restored"
