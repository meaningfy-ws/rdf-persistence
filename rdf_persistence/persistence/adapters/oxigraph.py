"""The embedded Oxigraph implementation of the ``Store`` port: one directory per database."""

import logging
import re
import shutil
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from typing import Self

import anyio.to_thread
import pyoxigraph
from rdflib import Graph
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

# A letter or digit first and no separator, so a name is one plain directory under the root.
DATABASE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
DROPPED_PREFIX = ".dropped-"

log = logging.getLogger(__name__)


@contextmanager
def _toolkit_errors() -> Iterator[None]:
    """Map what the library and the disk raise to the toolkit's errors."""
    try:
        yield
    except SyntaxError as error:
        raise BadQuery("Oxigraph refused the text as malformed") from error
    except (OSError, RuntimeError) as error:
        raise StoreUnavailable(f"Oxigraph failed: {type(error).__name__}") from error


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
    """A ``Store`` over ``pyoxigraph``, each database an embedded store in ``root / name``.

    One process holds a database at a time. Entering makes ``root`` and removes what an interrupted
    drop left; leaving releases every directory.
    """

    db_system_name = "oxigraph"

    def __init__(self, root: Path) -> None:
        self._root = root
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
        with _toolkit_errors():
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
                    self._stores[name] = pyoxigraph.Store(path)
                except OSError as error:
                    raise StoreUnavailable(f"Oxigraph cannot open {path}") from error
            return self._stores[name]

    async def query(self, dataset: str, sparql: str) -> Result:
        self._path(dataset)
        return await anyio.to_thread.run_sync(self._query, dataset, sparql)

    def _query(self, dataset: str, sparql: str) -> Result:
        store = self._store(dataset)
        with _toolkit_errors():
            answer = store.query(sparql)  # lazy: serialising is what evaluates it
            if isinstance(answer, pyoxigraph.QueryTriples):
                triples = answer.serialize(format=pyoxigraph.RdfFormat.N_TRIPLES)
                result = Result("CONSTRUCT")
                result.graph = Graph().parse(data=triples, format="nt")
                return result
            rows = BytesIO()
            answer.serialize(rows, format=pyoxigraph.QueryResultsFormat.JSON)
        rows.seek(0)
        return Result.parse(rows, format="json")

    async def update(self, dataset: str, sparql: str) -> None:
        self._path(dataset)
        await anyio.to_thread.run_sync(self._update, dataset, sparql)

    def _update(self, dataset: str, sparql: str) -> None:
        # The store is looked up under the lock: a write that waited behind a drop finds no directory.
        with self._write_lock(dataset):
            store = self._store(dataset)
            with _toolkit_errors():
                store.update(sparql)

    async def create_dataset(self, name: str) -> None:
        await anyio.to_thread.run_sync(self._create, name, self._path(name))

    def _create(self, name: str, path: Path) -> None:
        with self._guard, _toolkit_errors():
            try:
                path.mkdir()
            except FileExistsError as error:
                raise Conflict(f"the database {name} exists") from error
            self._stores[name] = pyoxigraph.Store(path)

    async def drop_dataset(self, name: str) -> None:
        await anyio.to_thread.run_sync(self._drop, name, self._path(name))

    def _drop(self, name: str, path: Path) -> None:
        dropped = self._root / f"{DROPPED_PREFIX}{uuid.uuid4()}"
        with self._write_lock(name), self._guard, _toolkit_errors():
            if not path.is_dir():
                raise NotFound(f"no database {name}")
            self._stores.pop(name, None)
            path.rename(dropped)  # this is the drop: the name is free and no longer listed
        _remove_dropped(dropped)

    async def list_datasets(self) -> list[str]:
        return await anyio.to_thread.run_sync(self._list)

    def _list(self) -> list[str]:
        with _toolkit_errors():
            return sorted(
                path.name
                for path in self._root.iterdir()
                if DATABASE_NAME.fullmatch(path.name) and path.is_dir()
            )
