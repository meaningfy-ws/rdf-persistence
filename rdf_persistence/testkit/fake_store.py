"""The in-memory ``Store`` over rdflib datasets, with failure injection, holds and read hooks."""

import asyncio
import contextvars
from collections.abc import AsyncIterator, Awaitable, Callable, Iterable, Sequence
from contextlib import asynccontextmanager
from typing import cast

from pyparsing import ParseException
from rdflib import Dataset, Graph, URIRef
from rdflib.query import Result
from rdflib.term import Node

from rdf_persistence.core.domain.exceptions import (
    BadQuery,
    Conflict,
    DatabaseGone,
    NotFound,
    QueryRefused,
)
from rdf_persistence.core.domain.media import N_QUADS, TURTLE
from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.core.domain.sparql_parsing import prepare_query, prepare_update
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.aggregate_reads import READ_GRAPH
from rdf_persistence.testkit.fake_instruments import (
    PROLOGUE,
    Hold,
    Instrumented,
    operations,
    plain_strings,
)

_RESULTS_JSON = "application/sparql-results+json"
_IN_CALLBACK: contextvars.ContextVar[bool] = contextvars.ContextVar(
    "in_read_callback", default=False
)


class _ReadHook:
    """One armed ``after_read``: the read's query text, the reads still to see, the callback."""

    def __init__(self, text: str, left: int, callback: Callable[[], Awaitable[None]]) -> None:
        self.text = text
        self.left = left
        self.callback = callback


async def _run_callback(callback: Callable[[], Awaitable[None]]) -> None:
    await callback()


class FakeStore(Instrumented):
    """A ``Store`` over one rdflib ``Dataset`` per dataset name, with failure injection.

    Data that enters the store reads an ``xsd:string`` literal as the plain literal of the same
    text, so a query compares them as Fuseki does (one term).

    ``hold(operation, until, timeout)`` makes the first ``until`` calls of ``operation`` wait for
    each other, then releases them one by one in arrival order: the first arrival applies first, so
    a test can make two writers meet at one version. A call waits before it is recorded in ``sent``
    and before it takes an armed fault. Calls after the ``until``-th do not wait. A hold that has
    not filled ``timeout`` seconds after its first waiter arrived releases its waiters; a call that
    arrives after that release runs at once and does not fill the hold. Leaving the block releases
    any that remain, and raises ``AssertionError`` unless ``until`` calls came before the release
    (an exception that leaves the block is never masked by it). Hold ``update`` only inside
    ``kit.relay.paused()``: the relay's own mark is an ``update``, and it would fill the hold
    (RISK-3 of ``consumer-test-gaps``), so the test would be flaky.

    ``update`` applies a request to a copy of the dataset and keeps the copy only if every operation
    succeeds, so a request is atomic as on Fuseki; any failure is a ``BadQuery``. ``after_update``,
    when set, is awaited after a successful update and before it returns, so a test can make another
    writer act between an update and the caller's next read.

    ``after_read(iri, callback, nth=1)`` plants a change between a read and the write that follows
    it. It matches the exact query text ``Session.get_graph`` sends (built from the session's own
    ``READ_GRAPH``), so a read the session makes another way, a listing for one, does not fire it.
    """

    db_system_name = "rdflib"

    OPERATIONS = frozenset(
        {
            "query",
            "query_within",
            "update",
            "put_graph",
            "export_quads",
            "import_quads",
            "create_dataset",
            "drop_dataset",
            "list_datasets",
        }
    )

    def __init__(self) -> None:
        super().__init__()
        self._datasets: dict[str, Dataset] = {}
        self.after_update: Callable[[], Awaitable[None]] | None = None
        self._holds: dict[str, Hold] = {}
        self._read_hooks: list[_ReadHook] = []

    @asynccontextmanager
    async def hold(self, operation: str, until: int, timeout: float = 5.0) -> AsyncIterator[None]:
        """Make the first ``until`` calls of ``operation`` in the block meet before any applies.

        Raises:
            ValueError: ``operation`` is unknown, or ``until`` is below 1.
            RuntimeError: ``operation`` already has an open hold.
            AssertionError: On a clean exit, fewer than ``until`` calls came before the release
                (a call after the timeout does not count).
        """
        self._known(operation)
        if until < 1:
            raise ValueError(f"until must be at least 1, not {until}")
        if operation in self._holds:
            raise RuntimeError(f"{operation!r} is already held")
        held = self._holds[operation] = Hold(until, timeout)
        try:
            yield
        finally:
            del self._holds[operation]
            await held.close()
        if held.seen_at_release < until:
            raise AssertionError(
                f"hold({operation!r}, until={until}) saw {held.seen_at_release} call(s)"
            )

    async def _gate(self, operation: str) -> None:
        """The waiting point of a held operation; every async operation awaits it first."""
        held = self._holds.get(operation)
        if held is not None:
            await held.arrive()

    def _dataset(self, name: str) -> Dataset:
        if name not in self._datasets:
            raise DatabaseGone(f"no dataset {name}")
        return self._datasets[name]

    async def query(self, dataset: str, sparql: str) -> Result:
        await self._gate("query")
        self._enter("query", sparql)
        data = self._dataset(dataset)
        try:
            result = data.query(prepare_query(sparql))
        except ParseException as error:
            raise BadQuery(str(error)) from error
        if self._read_hooks and not _IN_CALLBACK.get():
            await self._fire_read_hooks(sparql)
        return result

    async def query_within(  # noqa: PLR0913 - the port of D-3: the text, its dataset and the three limits
        self,
        dataset: str,
        sparql: str,
        *,
        graphs: Sequence[str],
        accept: str,
        timeout_seconds: int,
        max_bytes: int,
    ) -> tuple[bytes, str]:
        """Run a client's read over a fresh dataset of ``graphs``: each one a named graph, all merged
        into the default graph. SELECT and ASK answer SPARQL results JSON, CONSTRUCT Turtle.

        ``max_bytes`` is applied (``QueryRefused``); ``timeout_seconds`` and ``accept`` are not (a fake
        has no runaway query, and the media type follows the form of the query).

        Raises:
            ValueError: ``graphs`` is empty.
            DatabaseGone: The dataset does not exist.
            BadQuery: The text does not parse; ``QueryRefused``: the answer passed ``max_bytes``.
        """
        if not graphs:
            raise ValueError("graphs is empty: an empty dataset would mean the whole database")
        await self._gate("query_within")
        self._enter("query_within", sparql)
        source = self._dataset(dataset)
        within = Dataset()
        for iri in graphs:
            for triple in source.get_context(URIRef(iri)):
                within.add(triple)
                within.graph(URIRef(iri)).add(triple)
        try:
            result = within.query(prepare_query(sparql))
        except ParseException as error:
            raise BadQuery(str(error)) from error
        if result.graph is not None:  # only a CONSTRUCT (or DESCRIBE) answers a graph
            body, media = cast(Graph, result.graph).serialize(format=TURTLE).encode(), TURTLE
        else:
            body, media = cast(bytes, result.serialize(format=_RESULTS_JSON)), _RESULTS_JSON
        if len(body) > max_bytes:
            raise QueryRefused(f"the answer passed {max_bytes} bytes")
        return body, media

    def after_read(
        self, iri: str, callback: Callable[[], Awaitable[None]], *, nth: int = 1
    ) -> None:
        """Await the async ``callback`` once, after the ``nth`` successful read of the aggregate ``iri``.

        The read is the query ``Session.get_graph(iri)`` sends. The callback runs before that read
        returns; the read returns what it computed before, so the caller holds the old state and
        its next write at that version conflicts. The hook is disarmed before the callback runs, and
        the calls the callback makes (and the tasks it starts) neither count nor fire any hook, but
        are recorded in ``sent`` and take armed faults. A read that fails neither counts nor fires.
        Hooks on one read fire in registration order; a callback's exception leaves the read and
        stops the hooks after it. The callback runs in a fresh context, as another user would.

        Raises:
            ValueError: ``nth`` is not an int of at least 1, ``iri`` is not a non-empty string, or
                ``iri`` cannot be written into a query (``SparqlError``); nothing is armed.
        """
        if isinstance(nth, bool) or not isinstance(nth, int) or nth < 1:
            raise ValueError(f"nth must be an int of at least 1, not {nth!r}")
        if not isinstance(iri, str) or not iri:
            raise ValueError(f"iri must be a non-empty string, not {iri!r}")
        text = fill(READ_GRAPH, graph=term(graph_iri(iri)))
        self._read_hooks.append(_ReadHook(text, nth, callback))

    async def _fire_read_hooks(self, sparql: str) -> None:
        due = []
        for hook in [h for h in self._read_hooks if h.text == sparql]:
            hook.left -= 1
            if hook.left == 0:
                due.append(hook)
        for hook in due:
            self._read_hooks.remove(hook)
        for hook in due:
            context = contextvars.Context()
            context.run(_IN_CALLBACK.set, True)
            await asyncio.create_task(_run_callback(hook.callback), context=context)

    async def update(self, dataset: str, sparql: str) -> None:
        await self._gate("update")
        self._enter("update", sparql)
        data = self._dataset(dataset)
        copy = Dataset()
        # rdflib's stubs type the graph of a quad as a Graph in addN, though quads() yields identifiers
        copy.addN(cast(Iterable[tuple[Node, Node, Node, Graph]], data.quads()))
        parts = operations(sparql)  # our own code: a failure here is not the caller's query
        prologue = ""  # PREFIX and BASE declarations apply to the operations after them
        try:
            for operation in parts:
                copy.update(prepare_update(prologue + operation))
                found = PROLOGUE.match(operation)
                prologue += found.group() if found else ""
        except RecursionError:
            raise
        except Exception as error:  # rdflib raises a bare Exception at run time (PD-13)
            raise BadQuery(str(error)) from error
        plain_strings(copy)
        self._datasets[dataset] = copy
        if self.after_update is not None:
            await self.after_update()

    async def put_graph(self, dataset: str, graph_iri: URIRef, graph: Graph) -> None:
        await self._gate("put_graph")
        self._enter("put_graph", str(graph_iri))
        target = self._dataset(dataset).graph(graph_iri)
        target.remove((None, None, None))
        for triple in graph:
            target.add(triple)
        plain_strings(self._dataset(dataset))

    async def export_quads(self, dataset: str) -> bytes:
        await self._gate("export_quads")
        self._enter("export_quads", dataset)
        return self._dataset(dataset).serialize(format=N_QUADS).encode()

    async def import_quads(self, dataset: str, nquads: bytes) -> None:
        await self._gate("import_quads")
        self._enter("import_quads", dataset)
        self._dataset(dataset).parse(data=nquads, format=N_QUADS)
        plain_strings(self._dataset(dataset))

    async def create_dataset(self, name: str) -> None:
        await self._gate("create_dataset")
        self._enter("create_dataset", name)
        if name in self._datasets:
            raise Conflict(f"dataset {name} exists")
        self._datasets[name] = Dataset()

    async def drop_dataset(self, name: str) -> None:
        await self._gate("drop_dataset")
        self._enter("drop_dataset", name)
        if name not in self._datasets:
            raise NotFound(f"no dataset {name}")
        del self._datasets[name]

    async def list_datasets(self) -> list[str]:
        await self._gate("list_datasets")
        self._enter("list_datasets", "")
        return list(self._datasets)
