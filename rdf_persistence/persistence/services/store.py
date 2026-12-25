"""The triple-store port (PD-1): adapters implement it, the session and tenancy services use it.

Every method is async. SPARQL text arrives already built from ``domain.sparql``. A dataset is
a Fuseki database, named as in ``services.iris``.
"""

from collections.abc import Iterable, Sequence
from contextlib import AbstractContextManager
from typing import Protocol

from opentelemetry.trace import Span, SpanKind
from rdflib import Graph, URIRef
from rdflib.query import Result, ResultRow

from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import traced
from rdf_persistence.core.domain.exceptions import BadQuery, SparqlError

GENERIC_SYSTEM_NAME = "sparql"


class Store(Protocol):
    """A SPARQL 1.1 store with a Graph Store endpoint and dataset administration."""

    async def query(self, dataset: str, sparql: str) -> Result:
        """Run a SELECT, ASK or CONSTRUCT.

        Returns:
            An rdflib ``Result``: iterate it for SELECT rows (``row.name``), read ``askAnswer`` for
            ASK, ``graph`` for CONSTRUCT.

        Raises:
            DatabaseGone: The dataset does not exist.
            BadQuery: The store refused the text.
            StoreUnavailable: The store is unreachable or failed.
        """
        ...

    async def query_within(  # noqa: PLR0913 -- the port of D-3: the text, its dataset and the three limits
        self,
        dataset: str,
        sparql: str,
        *,
        graphs: Sequence[str],
        accept: str,
        timeout_seconds: int,
        max_bytes: int,
    ) -> tuple[bytes, str]:
        """Run a client's read with the dataset ``graphs`` names (its default graph their merge, its
        named graphs those), answering the store's bytes and media type.

        ``OxigraphStore`` does not merge as a set: a triple that more than one of ``graphs`` holds
        is answered once per graph, so a count over it is larger than on Fuseki.

        Raises:
            ValueError: ``graphs`` is empty (an empty protocol dataset would mean the whole database).
            DatabaseGone, StoreUnavailable: As ``query``.
            BadQuery: The store refused the text.
            QueryRefused: The query ran past ``timeout_seconds`` or its answer past ``max_bytes``.
        """
        ...

    async def update(self, dataset: str, sparql: str) -> None:
        """Run a SPARQL update; raises as ``query`` does."""
        ...

    async def put_graph(self, dataset: str, graph_iri: URIRef, graph: Graph) -> None:
        """Replace the named graph with ``graph`` (Graph Store PUT); raises as ``query`` does."""
        ...

    async def export_quads(self, dataset: str) -> bytes:
        """Every quad of the dataset as N-Quads, read once; the default graph passes through.

        Raises:
            DatabaseGone: The dataset does not exist.
            StoreUnavailable: The store is unreachable or failed.
        """
        ...

    async def import_quads(self, dataset: str, nquads: bytes) -> None:
        """Add the N-Quads to the dataset; raises as ``export_quads`` does."""
        ...

    async def create_dataset(self, name: str) -> None:
        """Create an empty dataset. Raises ``Conflict`` if it exists."""
        ...

    async def drop_dataset(self, name: str) -> None:
        """Delete a dataset and its data. Raises ``NotFound`` if it does not exist."""
        ...

    async def list_datasets(self) -> list[str]:
        """The names of all datasets."""
        ...


class ToolkitStore:
    """A ``Store`` for the SPARQL the toolkit writes itself, which no request can make malformed.

    Every value in such a text is a term (``domain.sparql``), so a store that refuses the text found
    a fault of the service, not a bad request: ``BadQuery`` becomes a ``SparqlError``, whose answer
    carries no detail. Everything else passes through.
    """

    def __init__(self, store: Store) -> None:
        self._store = store

    async def query(self, dataset: str, sparql: str) -> Result:
        try:
            return await self._store.query(dataset, sparql)
        except BadQuery as error:
            raise SparqlError("the store refused a query the toolkit wrote") from error

    async def query_within(  # noqa: PLR0913 -- the port of D-3
        self,
        dataset: str,
        sparql: str,
        *,
        graphs: Sequence[str],
        accept: str,
        timeout_seconds: int,
        max_bytes: int,
    ) -> tuple[bytes, str]:
        """Passes through, ``BadQuery`` included: the text is the client's, so its refusal is a 400."""
        return await self._store.query_within(
            dataset,
            sparql,
            graphs=graphs,
            accept=accept,
            timeout_seconds=timeout_seconds,
            max_bytes=max_bytes,
        )

    async def update(self, dataset: str, sparql: str) -> None:
        try:
            await self._store.update(dataset, sparql)
        except BadQuery as error:
            raise SparqlError("the store refused an update the toolkit wrote") from error

    async def put_graph(self, dataset: str, graph_iri: URIRef, graph: Graph) -> None:
        await self._store.put_graph(dataset, graph_iri, graph)

    async def export_quads(self, dataset: str) -> bytes:
        return await self._store.export_quads(dataset)

    async def import_quads(self, dataset: str, nquads: bytes) -> None:
        await self._store.import_quads(dataset, nquads)

    async def create_dataset(self, name: str) -> None:
        await self._store.create_dataset(name)

    async def drop_dataset(self, name: str) -> None:
        await self._store.drop_dataset(name)

    async def list_datasets(self) -> list[str]:
        return await self._store.list_datasets()


def result_rows(result: Iterable[object]) -> list[ResultRow]:
    """The rows of a ``SELECT`` answer: what ``query`` returns, without anything that is no row."""
    return [row for row in result if isinstance(row, ResultRow)]


def system_name_of(store: object) -> str:
    """The ``db.system.name`` of a store: its ``db_system_name`` attribute, else ``sparql``."""
    return getattr(store, "db_system_name", GENERIC_SYSTEM_NAME)


class TracedStore:
    """A ``Store`` that runs each call of the port inside a CLIENT span (otel-observability DEC-6).

    The span is named after the method and carries the system, the dataset and the operation; it
    never carries the SPARQL, which can hold a tenant's data (DEC-6).
    """

    def __init__(self, store: Store, system_name: str) -> None:
        self._store = store
        self._system_name = system_name

    def _span(self, method: str, dataset: str | None = None) -> AbstractContextManager[Span]:
        context = LogContext(
            step=method,
            db_system_name=self._system_name,
            db_namespace=dataset,
            db_operation_name=method,
        )
        return traced(method, context, kind=SpanKind.CLIENT)

    async def query(self, dataset: str, sparql: str) -> Result:
        with self._span("query", dataset):
            return await self._store.query(dataset, sparql)

    async def query_within(  # noqa: PLR0913 -- the port of D-3
        self,
        dataset: str,
        sparql: str,
        *,
        graphs: Sequence[str],
        accept: str,
        timeout_seconds: int,
        max_bytes: int,
    ) -> tuple[bytes, str]:
        with self._span("query_within", dataset) as span:
            span.set_attribute("rp.sparql.graphs", len(graphs))  # the count, never the IRIs
            return await self._store.query_within(
                dataset,
                sparql,
                graphs=graphs,
                accept=accept,
                timeout_seconds=timeout_seconds,
                max_bytes=max_bytes,
            )

    async def update(self, dataset: str, sparql: str) -> None:
        with self._span("update", dataset):
            await self._store.update(dataset, sparql)

    async def put_graph(self, dataset: str, graph_iri: URIRef, graph: Graph) -> None:
        with self._span("put_graph", dataset):
            await self._store.put_graph(dataset, graph_iri, graph)

    async def export_quads(self, dataset: str) -> bytes:
        with self._span("export_quads", dataset):
            return await self._store.export_quads(dataset)

    async def import_quads(self, dataset: str, nquads: bytes) -> None:
        with self._span("import_quads", dataset):
            await self._store.import_quads(dataset, nquads)

    async def create_dataset(self, name: str) -> None:
        with self._span("create_dataset", name):
            await self._store.create_dataset(name)

    async def drop_dataset(self, name: str) -> None:
        with self._span("drop_dataset", name):
            await self._store.drop_dataset(name)

    async def list_datasets(self) -> list[str]:
        with self._span("list_datasets"):
            return await self._store.list_datasets()
