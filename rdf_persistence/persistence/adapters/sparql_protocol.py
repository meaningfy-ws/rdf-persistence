"""A ``Store`` over the SPARQL 1.1 Protocol and the Graph Store Protocol, whatever the server.

The base holds what the protocols fix: the query, update and graph PUT requests, their headers and
the mapping of an HTTP status to the toolkit's errors. A subclass names its server (``service``),
the paths of a dataset's endpoints and the operations the protocols leave out: creating, dropping and
listing datasets, and the dataset-level N-Quads.
"""

import logging
import time
from abc import ABC, abstractmethod
from collections.abc import Sequence
from http import HTTPMethod, HTTPStatus
from io import BytesIO
from typing import Any, ClassVar, Self

import httpx
from rdflib import Graph, URIRef
from rdflib.query import Result

from rdf_persistence.core.adapters._http import HttpAdapter
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import log_extra
from rdf_persistence.core.domain.exceptions import (
    BadQuery,
    Conflict,
    DatabaseGone,
    PersistenceError,
    QueryRefused,
    StoreUnavailable,
)
from rdf_persistence.core.domain.media import ACCEPT, CONTENT_TYPE, TURTLE

SPARQL_QUERY = "application/sparql-query"
SPARQL_UPDATE = "application/sparql-update"
RESULTS_JSON = "application/sparql-results+json"
GRAPH_PARAM = "graph"
DEFAULT_GRAPH_URI, NAMED_GRAPH_URI = "default-graph-uri", "named-graph-uri"

log = logging.getLogger(__name__)


class SparqlProtocolStore(HttpAdapter, ABC):
    """The protocol half of a store; a subclass adds the layout of its server and its admin."""

    db_system_name: ClassVar[str]

    def __new__(cls, *args: object, **kwargs: object) -> Self:
        """Refuse a subclass that names no ``db_system_name``, as ABC refuses a missing method."""
        store = super().__new__(cls)  # the abstract methods are refused here first
        if not hasattr(cls, "db_system_name"):
            raise TypeError(f"Can't instantiate {cls.__name__} without a db_system_name attribute")
        return store

    @abstractmethod
    def query_path(self, dataset: str) -> str:
        """The path a SPARQL query on ``dataset`` is posted to."""

    @abstractmethod
    def update_path(self, dataset: str) -> str:
        """The path a SPARQL update on ``dataset`` is posted to."""

    @abstractmethod
    def graph_store_path(self, dataset: str) -> str:
        """The path of ``dataset``'s Graph Store endpoint."""

    @abstractmethod
    async def create_dataset(self, name: str) -> None:
        """Create an empty dataset."""

    @abstractmethod
    async def drop_dataset(self, name: str) -> None:
        """Drop a dataset with everything in it."""

    @abstractmethod
    async def list_datasets(self) -> list[str]:
        """The names of the datasets the server holds."""

    @abstractmethod
    async def export_quads(self, dataset: str) -> bytes:
        """Every quad of ``dataset``, as N-Quads."""

    @abstractmethod
    async def import_quads(self, dataset: str, nquads: bytes) -> None:
        """Add N-Quads to ``dataset``."""

    @property
    def unreadable(self) -> str:
        """The message of an answer that cannot be read."""
        return f"{self.service} answered with something unreadable"

    async def _send(
        self,
        method: HTTPMethod,
        path: str,
        *,
        on_missing: type[PersistenceError] = DatabaseGone,
        **kwargs: Any,
    ) -> httpx.Response:
        response = await self.request(method, path, **kwargs)
        self._raise_for_status(response, on_missing=on_missing)
        return response

    def _raise_for_status(
        self, response: httpx.Response, *, on_missing: type[PersistenceError]
    ) -> None:
        """Map a status to the toolkit's errors; ``on_missing`` is raised for 404 and 405."""
        status = response.status_code
        if status in (HTTPStatus.NOT_FOUND, HTTPStatus.METHOD_NOT_ALLOWED):
            raise on_missing(f"{self.service} answered {status} for {response.request.url.path}")
        if status == HTTPStatus.CONFLICT:
            raise Conflict(f"{self.service} answered {status} for {response.request.url.path}")
        if status == HTTPStatus.BAD_REQUEST:
            log.debug(
                "A SPARQL Protocol store refused a request with 400",
                extra=log_extra(
                    LogContext(
                        step="store-bad-request",
                        db_system_name=self.db_system_name,
                        db_response_status_code="400",
                        response_body=response.text,
                    )
                ),
            )
            raise BadQuery(f"{self.service} refused the SPARQL text as malformed")
        # 5xx, 401, 403, 415, a redirect...: not the caller's to tell apart
        if not response.is_success:
            raise StoreUnavailable(f"{self.service} answered {status}")

    @staticmethod
    def _read_result(response: httpx.Response) -> Result:
        if response.headers.get("content-type", "").startswith(RESULTS_JSON):
            return Result.parse(BytesIO(response.content), format=RESULTS_JSON)
        result = Result("CONSTRUCT")
        result.graph = Graph().parse(data=response.content, format=TURTLE)
        return result

    async def query(self, dataset: str, sparql: str) -> Result:
        response = await self._send(
            HTTPMethod.POST,
            self.query_path(dataset),
            content=sparql.encode(),
            headers={CONTENT_TYPE: SPARQL_QUERY, ACCEPT: f"{RESULTS_JSON}, {TURTLE};q=0.9"},
        )
        try:
            return self._read_result(response)
        except Exception as error:  # rdflib's parsers raise many types; none is the caller's
            raise StoreUnavailable(f"{self.unreadable}: {type(error).__name__}") from error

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
        """Run a client's read with the dataset ``graphs`` names; answer the store's bytes and media type.

        The protocol's dataset (its default graph the merge of ``graphs``, its named graphs those)
        is what the query reads, whatever it says.

        Raises:
            ValueError: ``graphs`` is empty (an empty protocol dataset would mean the whole database).
            DatabaseGone, StoreUnavailable: As ``query``; also an answer that breaks off.
            BadQuery: The store refused the text.
            QueryRefused: The query ran past ``timeout_seconds`` or its answer past ``max_bytes``.
        """
        if not graphs:
            raise ValueError("graphs is empty: an empty dataset would mean the whole database")
        form = {
            "query": sparql,
            "timeout": str(timeout_seconds),
            DEFAULT_GRAPH_URI: list(graphs),
            NAMED_GRAPH_URI: list(graphs),
        }
        ran_past = f"the query ran past {timeout_seconds} s"
        started = time.monotonic()
        try:
            status, headers, body = await self.stream_bytes(
                HTTPMethod.POST,
                self.query_path(dataset),
                max_bytes=max_bytes,
                data=form,
                headers={ACCEPT: accept},
                timeout=timeout_seconds + 2,
            )
        except self.unavailable as error:
            if isinstance(error.__cause__, httpx.TimeoutException):
                raise QueryRefused(ran_past) from error
            raise
        if (
            status == HTTPStatus.SERVICE_UNAVAILABLE
            and time.monotonic() - started >= timeout_seconds
        ):
            raise QueryRefused(ran_past)
        path = self.query_path(dataset)
        headers.pop("content-encoding", None)  # the body is decoded: httpx would decode it again
        self._raise_for_status(
            httpx.Response(
                status, headers=headers, content=body, request=httpx.Request(HTTPMethod.POST, path)
            ),
            on_missing=DatabaseGone,
        )
        if len(body) > max_bytes:
            raise QueryRefused(f"the answer passed {max_bytes} bytes")
        # Fuseki past its 200 can only cut the answer; its last line says so, a comment to a Turtle parser
        last_line = body.rstrip().rpartition(b"\n")[2]
        cut = last_line.startswith(b"##") and last_line.endswith(b"##")  # no whole answer ends so
        if cut and b"Incomplete results" in last_line:
            raise QueryRefused(ran_past)
        return body, headers.get(CONTENT_TYPE, "")

    async def update(self, dataset: str, sparql: str) -> None:
        await self._send(
            HTTPMethod.POST,
            self.update_path(dataset),
            content=sparql.encode(),
            headers={CONTENT_TYPE: SPARQL_UPDATE},
        )

    async def put_graph(self, dataset: str, graph_iri: URIRef, graph: Graph) -> None:
        await self._send(
            HTTPMethod.PUT,
            self.graph_store_path(dataset),
            params={GRAPH_PARAM: str(graph_iri)},
            content=graph.serialize(format=TURTLE).encode(),
            headers={CONTENT_TYPE: TURTLE},
        )
