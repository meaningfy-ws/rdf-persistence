"""The embedded Oxigraph implementation of the ``Store`` port: one directory per database."""

import logging
import re
import shutil
import tempfile
import threading
from collections.abc import Iterable, Sequence
from functools import partial
from io import BytesIO
from pathlib import Path
from typing import Self, cast

import anyio.to_thread
import pyoxigraph
from rdflib import Graph, URIRef
from rdflib.query import Result

from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import log_extra
from rdf_persistence.core.domain.exceptions import (
    BadQuery,
    Conflict,
    DatabaseGone,
    NotFound,
    StoreUnavailable,
)
from rdf_persistence.core.domain.media import N_TRIPLES
from rdf_persistence.core.domain.sparql import Triple, fill, term, triples_block
from rdf_persistence.persistence.adapters.oxigraph_query import answer_within, toolkit_errors

RESULTS_JSON = "application/sparql-results+json"
DROP_GRAPH = "DROP SILENT GRAPH $graph"
INSERT_GRAPH = "INSERT DATA { GRAPH $graph { $triples } }"
# A letter or digit first and no separator, so a name is one plain directory under the root.
DATABASE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
DROPPED_PREFIX = ".dropped-"
# The files of a database are in ``root / name / <generation>``. An empty ``root / name`` (a create
# cut short) gets this one, the same for every process, so a second process still finds the lock.
FIRST_GENERATION = "0"
# The library's parser recurses on nested triple terms and overflows the stack (D-14).
MAX_TRIPLE_TERM_DEPTH = 8
# The opening and closing of a triple term, and what may hold the same characters as data.
TRIPLE_TERM_TOKENS = re.compile(rb'"(?:[^"\\\n]++|\\.)*+"|<[^<>"\s]*+>|#[^\r\n]*+|<<\(|\)>>')

log = logging.getLogger(__name__)


def _refuse_deep_triple_terms(nquads: bytes) -> None:
    depth = 0
    for token in TRIPLE_TERM_TOKENS.finditer(nquads):
        if token[0] == b"<<(":
            depth += 1
            if depth > MAX_TRIPLE_TERM_DEPTH:
                raise BadQuery(f"triple terms nest past {MAX_TRIPLE_TERM_DEPTH}")
        elif token[0] == b")>>":
            depth -= 1


def _remove_dropped(tree: Path) -> None:
    """Remove a dropped database's tree; what cannot be removed waits for the next entering."""
    try:
        shutil.rmtree(tree)
    except OSError:
        log.exception(
            "a dropped database's tree was not removed",
            extra=log_extra(
                LogContext(step="oxigraph-drop", db_system_name=OxigraphStore.db_system_name)
            ),
        )


class OxigraphStore:
    """A ``Store`` over ``pyoxigraph``, each database an embedded store under ``root / name``.

    One process holds a database at a time. Entering makes ``root`` and removes what an interrupted
    drop left; leaving releases every directory.
    """

    db_system_name = "oxigraph"

    def __init__(self, root: Path, *, client_queries: int = 4) -> None:
        """``client_queries`` is the number of client queries that may run at once."""
        self._root = root
        self._slots = threading.BoundedSemaphore(client_queries)
        self._guard = threading.Lock()  # guards the two dicts and the opening of a directory
        self._stores: dict[str, pyoxigraph.Store] = {}
        self._write_locks: dict[str, threading.Lock] = {}

    async def __aenter__(self) -> Self:
        await anyio.to_thread.run_sync(self._enter)
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        with self._guard:
            self._stores.clear()

    def _enter(self) -> None:
        with toolkit_errors():
            self._root.mkdir(parents=True, exist_ok=True)
            for tree in self._root.glob(f"{DROPPED_PREFIX}*"):
                _remove_dropped(tree)

    def _path(self, name: str) -> Path:
        """The directory of the database ``name``; every member checks the name before it acts."""
        if not DATABASE_NAME.fullmatch(name):
            raise ValueError(f"not a database name: {name!r}")
        return self._root / name

    def _write_lock(self, name: str) -> threading.Lock:
        with self._guard:
            return self._write_locks.setdefault(name, threading.Lock())

    def _store(self, name: str) -> pyoxigraph.Store:
        """The one open object of the database: a directory cannot be opened a second time."""
        path = self._path(name)
        with self._guard:
            if not path.is_dir():
                raise DatabaseGone(f"no database {name}")
            if name not in self._stores:
                try:
                    self._stores[name] = self._open(path)
                except OSError as error:
                    raise StoreUnavailable(f"Oxigraph cannot open {path}") from error
            return self._stores[name]

    @staticmethod
    def _open(path: Path) -> pyoxigraph.Store:
        generation = next(
            (entry for entry in path.iterdir() if entry.is_dir()), path / FIRST_GENERATION
        )
        return pyoxigraph.Store(generation)

    async def query(self, dataset: str, sparql: str) -> Result:
        self._path(dataset)
        return await anyio.to_thread.run_sync(self._query, dataset, sparql)

    def _query(self, dataset: str, sparql: str) -> Result:
        store = self._store(dataset)
        with toolkit_errors():
            answer = store.query(sparql)  # lazy: serialising is what evaluates it
            try:
                if isinstance(answer, pyoxigraph.QueryTriples):
                    triples = answer.serialize(format=pyoxigraph.RdfFormat.N_TRIPLES)
                    result = Result("CONSTRUCT")
                    result.graph = Graph().parse(data=triples, format=N_TRIPLES)
                    return result
                rows = BytesIO()
                answer.serialize(rows, format=pyoxigraph.QueryResultsFormat.JSON)
            finally:
                del answer  # as in _query_within
        rows.seek(0)
        return Result.parse(rows, format=RESULTS_JSON)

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
        """Run a client's read with the dataset ``graphs`` names, whatever the text says.

        A query that produces rows stops at its next write past the time; one that produces nothing
        until its end cannot be stopped: it is refused at the time, runs on and keeps its slot.

        Raises:
            ValueError: ``graphs`` is empty, or ``accept`` names no format of the library.
            DatabaseGone, StoreUnavailable: As ``query``.
            BadQuery: The text does not parse, or its answer does not fit ``accept``.
            QueryRefused: The query ran past ``timeout_seconds`` or its answer past ``max_bytes``.
        """
        self._path(dataset)
        return await answer_within(
            self._slots,
            partial(self._store, dataset),
            sparql,
            graphs=graphs,
            accept=accept,
            timeout_seconds=timeout_seconds,
            max_bytes=max_bytes,
        )

    async def update(self, dataset: str, sparql: str) -> None:
        self._path(dataset)
        await anyio.to_thread.run_sync(self._update, dataset, sparql)

    def _update(self, dataset: str, sparql: str) -> None:
        # The store is looked up under the lock: a write that waited behind a drop finds no directory.
        with self._write_lock(dataset):
            store = self._store(dataset)
            with toolkit_errors():
                store.update(sparql)

    async def put_graph(self, dataset: str, graph_iri: URIRef, graph: Graph) -> None:
        # One request, so one transaction: a reader never sees the graph half replaced.
        target = term(graph_iri)
        text = fill(DROP_GRAPH, graph=target)
        if len(graph):
            text = f"{text} ; {fill(INSERT_GRAPH, graph=target, triples=triples_block(cast(Iterable[Triple], graph)))}"
        await self.update(dataset, text)

    async def export_quads(self, dataset: str) -> bytes:
        self._path(dataset)
        return await anyio.to_thread.run_sync(self._export, dataset)

    def _export(self, dataset: str) -> bytes:
        store = self._store(dataset)
        with toolkit_errors():
            # bytes whenever no output is given
            return cast(bytes, store.dump(format=pyoxigraph.RdfFormat.N_QUADS))

    async def import_quads(self, dataset: str, nquads: bytes) -> None:
        self._path(dataset)
        await anyio.to_thread.run_sync(self._import, dataset, nquads)

    def _import(self, dataset: str, nquads: bytes) -> None:
        _refuse_deep_triple_terms(nquads)
        with self._write_lock(dataset):
            store = self._store(dataset)
            with toolkit_errors():
                store.load(nquads, format=pyoxigraph.RdfFormat.N_QUADS)

    async def create_dataset(self, name: str) -> None:
        await anyio.to_thread.run_sync(self._create, name, self._path(name))

    def _create(self, name: str, path: Path) -> None:
        with self._guard, toolkit_errors():
            try:
                path.mkdir()
            except FileExistsError as error:
                raise Conflict(f"the database {name} exists") from error
            try:
                # A new path each time: the library locks a path while any object of it is held,
                # so a dropped database still being read would block its name.
                self._stores[name] = pyoxigraph.Store(tempfile.mkdtemp(dir=path))
            except (OSError, RuntimeError):
                shutil.rmtree(path, ignore_errors=True)  # no half-made database stays listed
                raise

    async def drop_dataset(self, name: str) -> None:
        await anyio.to_thread.run_sync(self._drop, name, self._path(name))

    def _drop(self, name: str, path: Path) -> None:
        with self._write_lock(name), self._guard, toolkit_errors():
            if not path.is_dir():
                raise NotFound(f"no database {name}")
            # Held until the rename: the lock of a database another process holds is not ours.
            held = self._stores.pop(name, None)
            if held is None:  # not ``or``: an empty store is false
                try:
                    held = self._open(path)
                except FileNotFoundError:
                    pass  # damaged: a file it names is gone, and it is dropped all the same
                except OSError as error:
                    raise StoreUnavailable(f"Oxigraph cannot open {path}") from error
                except RuntimeError:
                    pass  # damaged
            dropped = Path(tempfile.mkdtemp(prefix=DROPPED_PREFIX, dir=self._root))
            path.rename(dropped / name)  # the drop: the name is free and no longer listed
            del held
        _remove_dropped(dropped)

    async def list_datasets(self) -> list[str]:
        return await anyio.to_thread.run_sync(self._list)

    def _list(self) -> list[str]:
        with toolkit_errors():
            return sorted(
                path.name
                for path in self._root.iterdir()
                if DATABASE_NAME.fullmatch(path.name) and path.is_dir()
            )
