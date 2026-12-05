"""What the fakes share: failure injection and call recording, the update splitter, the hold."""

import asyncio
import re
from collections import defaultdict
from typing import ClassVar

from rdflib import Dataset, Literal
from rdflib.namespace import XSD

from rdf_persistence.core.domain.exceptions import PersistenceError


class Instrumented:
    """Failure injection and call recording, shared by the fakes.

    ``on(operation, error, times, after)`` makes ``times`` calls of ``operation`` raise ``error``,
    starting ``after`` calls from now; ``sent(operation)`` lists what each call was given, including
    the calls that failed. A name that is not in ``OPERATIONS`` raises ``ValueError``, so a typo
    cannot silently inject nothing.
    """

    OPERATIONS: ClassVar[frozenset[str]] = frozenset()

    def __init__(self) -> None:
        self._failures: defaultdict[str, dict[int, PersistenceError]] = defaultdict(dict)
        self._sent: defaultdict[str, list[str]] = defaultdict(list)

    def on(self, operation: str, error: PersistenceError, times: int = 1, after: int = 0) -> None:
        """Raise ``error`` on ``times`` calls of ``operation``, the first one ``after`` calls from now."""
        self._known(operation)
        first = len(self._sent[operation]) + after
        self._failures[operation].update({first + n: error for n in range(times)})

    def sent(self, operation: str) -> list[str]:
        """What each call of ``operation`` was given, in order."""
        self._known(operation)
        return list(self._sent[operation])

    def _known(self, operation: str) -> None:
        if operation not in self.OPERATIONS:
            raise ValueError(f"unknown operation {operation!r}; known: {sorted(self.OPERATIONS)}")

    def _enter(self, operation: str, payload: str) -> None:
        call = len(self._sent[operation])
        self._sent[operation].append(payload)
        if call in self._failures[operation]:
            raise self._failures[operation].pop(call)


# What a ';' inside must not split: an IRI, a string (short or long, with escapes), a comment.
# The branches of a long string are disjoint (a plain character, an escape, or a quote that does not
# start the closing three), so an unterminated one is scanned in linear time.
# shortcut: a splitter of our own for the fake, since rdflib's update parser recurses once per
# operation and fails from about 50 to 100 (rdflib#3710); drop it when a fixed rdflib is pinned.
_OPEN_BRACE, _CLOSE_BRACE, _SEMICOLON = "{", "}", ";"
_SPARQL_TOKENS = re.compile(
    r"""<[^<>"{}|^`\\\s]*>|\"\"\"(?:[^"\\]|\\.|"(?!""))*\"\"\"|'''(?:[^'\\]|\\.|'(?!''))*'''"""
    r"""|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|#[^\n]*|([;{}])""",
    re.DOTALL,
)
PROLOGUE = re.compile(r"\s*(?:(?:PREFIX\s+[^\s:]*:\s*<[^>]*>|BASE\s*<[^>]*>)\s*)+", re.IGNORECASE)


def operations(request: str) -> list[str]:
    """The operations of an update request, split at its top-level ``;`` (not one inside braces,
    where it joins predicate lists), empty ones dropped."""
    parts, start, depth = [], 0, 0
    for token in _SPARQL_TOKENS.finditer(request):
        mark = token.group(1)
        depth += (mark == _OPEN_BRACE) - (mark == _CLOSE_BRACE)
        if mark == _SEMICOLON and depth == 0:
            parts.append(request[start : token.start()])
            start = token.end()
    return [part for part in [*parts, request[start:]] if part.strip()]


def plain_strings(data: Dataset) -> None:
    """Read each ``xsd:string`` literal of ``data`` as the plain literal of its text, as Fuseki does."""
    typed = [q for q in data.quads() if isinstance(q[2], Literal) and q[2].datatype == XSD.string]
    for s, p, o, g in typed:
        graph = data.graph(g)
        graph.remove((s, p, o))
        graph.add((s, p, Literal(str(o))))


class Hold:
    """The state of one open ``FakeStore.hold``: who waits, how many calls came, whether it is spent."""

    def __init__(self, until: int, timeout: float) -> None:
        self.until = until
        self.timeout = timeout
        self.seen = 0
        self.seen_at_release = (
            0  # the calls that came before the hold was spent: the only ones that fill it
        )
        self.spent = False
        self._waiters: list[asyncio.Future[None]] = []
        self._timer: asyncio.Task[None] | None = None

    async def arrive(self) -> None:
        """Count a call; make it wait for its turn unless the hold is spent."""
        self.seen += 1
        if self.spent:
            return
        mine: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self._waiters.append(mine)
        if self.seen >= self.until:
            await self.release()
        elif self._timer is None:
            self._timer = asyncio.create_task(self._expire())
        await mine

    async def release(self) -> None:
        """Resolve the waiters one at a time, in arrival order, each one running before the next."""
        if not self.spent:
            self.seen_at_release = self.seen
        self.spent = True
        if self._timer is not None and self._timer is not asyncio.current_task():
            self._timer.cancel()
        while self._waiters:
            waiter = self._waiters.pop(0)
            if not waiter.done():
                waiter.set_result(None)
            await asyncio.sleep(0)

    async def close(self) -> None:
        await self.release()
        if self._timer is not None:
            await asyncio.wait([self._timer])

    async def _expire(self) -> None:
        await asyncio.sleep(self.timeout)
        await self.release()
