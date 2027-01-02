"""The object-level unit of work over a session (PD-7a, PD-8a, PD-10, PD-12 D-2)."""

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from contextlib import suppress
from typing import cast

from pydantic import BaseModel
from rdflib import Graph, URIRef
from rdflib.compare import isomorphic

from rdf_persistence.core.domain.exceptions import CommitTooLarge, NotFound, PersistenceError
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.iris.domain.layout import unskolemised
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.stored_triples import without_bookkeeping
from rdf_persistence.persistence.services.transaction import Transaction
from rdf_persistence.provenance.services.provenance import Served


class UnitOfWork:
    """Object-level access to one session: ``get`` roots, ``add`` new or changed ones, ``commit``.

    A root read twice is the same object, so edits cannot race with themselves. ``commit`` writes
    every added root, with the version it read (``replace_graph``) or as new (``add_graph``), and
    removes every root passed to ``remove``, in one session transaction: all or nothing. On a
    ``Conflict`` nothing is stored and nothing in the unit of work changes, so the caller can read
    ``Conflict.iris``, ``get`` again from a new unit of work for the fresh values, and retry.
    The held objects keep the tracking they were read with. A commit of more than ``max_roots``
    roots is refused (``CommitTooLarge``); ``commit(batches=True)`` takes it in several transactions.
    ``max_roots`` is the mapper's.
    """

    def __init__(
        self,
        session: Session,
        mapper: Mapper,
        *,
        served: Served | None = None,
    ) -> None:
        self._served = served  # the command this unit of work commits for (message-bus PD-16)
        self._session = session
        self._mapper = mapper
        self._max_roots = mapper.max_roots
        self._objects: dict[str, BaseModel] = {}
        self._versions: dict[str, str] = {}  # of the roots that are stored
        self._dirty: set[str] = set()
        self._removed: set[str] = set()

    async def get[M: BaseModel](self, cls: type[M], iri: str) -> M:
        """The root ``iri`` as an object of ``cls``.

        Raises:
            NotFound: The aggregate has no graph.
            TypeError: The root was already read as another class.
        """
        iri = str(iri)  # a URIRef never equals a str, so the held roots are keyed by str (PD-12)
        if iri not in self._objects:
            graph, graph_iri, version = await self._session.get_graph(iri)
            self._objects[iri] = self._mapper.from_graph(cls, iri, graph, graph_iri)
            self._versions[iri] = version
        obj = self._objects[iri]
        if not isinstance(obj, cls):
            raise TypeError(f"{iri} was read as {type(obj).__name__}, not {cls.__name__}")
        return obj

    def add(self, obj: BaseModel) -> None:
        """Take a new root, or a changed one read here, to be written by the next ``commit``.

        Raises:
            ValueError: ``obj`` is not an aggregate root or the tenant root, or it was removed here.
        """
        iri = self._root_iri(obj)
        if iri in self._removed:
            raise ValueError(f"{iri} was removed in this unit of work")
        self._objects[iri] = obj
        self._dirty.add(iri)

    def remove(self, obj: BaseModel) -> None:
        """Take a root read here to be removed by the next ``commit``; it leaves the added ones.

        Raises:
            ValueError: ``obj`` is not an aggregate root, or was not read by this unit of work.
        """
        iri = self._root_iri(obj)
        if iri not in self._versions:
            raise ValueError(f"{iri} was not read by this unit of work; read it to remove it")
        self._dirty.discard(iri)
        self._removed.add(iri)

    def discard(self, iri: str) -> None:
        """Take the root ``iri`` out of the pending changes: the next ``commit`` neither writes nor
        removes it. A new root is forgotten; a root read here stays held at the version read.

        Use it after a ``Conflict`` to leave the roots in ``Conflict.iris`` out and commit the rest.

        Raises:
            LookupError: The root is not held by this unit of work.
        """
        key = str(iri)
        if key not in self._objects:
            raise LookupError(key)
        self._dirty.discard(key)
        self._removed.discard(key)
        if key not in self._versions:
            del self._objects[key]

    def version(self, iri: str) -> str:
        """The version token of the stored root ``iri``, as read or as last committed here.

        Raises:
            LookupError: The root was not read or committed by this unit of work.
        """
        key = str(iri)
        if key not in self._versions:
            raise LookupError(iri)
        return self._versions[key]

    def _root_iri(self, obj: BaseModel) -> str:
        if not self._mapper.is_root(type(obj)):
            raise ValueError(f"{type(obj).__name__} is not an aggregate root")
        return str(getattr(obj, "id"))  # noqa: B009 -- BaseModel declares no id; a root has one

    async def commit(
        self,
        *,
        batches: bool = False,
        also: Callable[[Transaction], Awaitable[None]] | None = None,
    ) -> None:
        """Write every added root and remove every removed one, in one transaction, in the order
        of the first ``get`` or ``add`` of each root.

        With ``batches=True`` the same list is cut into batches of ``max_roots``, each its own
        transaction, committed in order: the way to store more roots than one request holds. This is
        **not atomic overall**: a failure leaves the earlier batches stored. The batch that fails
        raises its own exception, same type and fields, its message extended with how many batches
        were committed; the unit of work keeps the rest, so ``commit(batches=True)`` again (or a new
        one with the same roots) carries on, unless a stored change of that batch is refused as below.

        After a ``StoreUnavailable``, ``CommitUnconfirmed`` included, the changes may be stored. If
        they are, committing again is refused against the caller's own write: ``NotFound`` for a
        remove, ``Conflict`` for a replace or an add. With ``batches`` an add stored as this commit
        would write it is skipped instead. With ``served`` the command is spent once its request is
        sent, so ``RuntimeError`` takes the place of that ``Conflict``. Read the roots in a new unit
        of work first, and ``discard`` here those whose change is stored.

        A re-run converges for **adds** only: before a batch, a root to add whose stored graph already
        equals what the commit would write (the object, with its workflow's initial state if it names
        none) is taken as committed and left out. Equal means the same triples, with the stored skolem
        IRIs read as blank nodes, so it holds when the parts get the same IRIs on the re-run: anonymous
        parts, or IRIs derived from the source. A part made with ``new_part`` has a random IRI, so such
        a root conflicts on the re-run (safe: nothing is duplicated). Replaces and removes are not
        idempotent; read the roots again. A validator may run more than once for a batch. It still judges
        a root without its state first, so a uniqueness rule must leave out the root itself (``new.id``).

        A mapper given ``expand_iri`` first replaces each added root by its ``expanded`` copy (compact
        IRIs in IRI slots become full IRIs), so an edit made after ``add`` is kept, every check sees
        the full IRI, and a later ``get`` of the root in this unit of work returns the copy. The unit
        of work keeps the copy after a ``Conflict`` too, so a retry edits the root ``get`` returns,
        not a reference held from before the commit.

        ``also`` is awaited once, with the commit's transaction, after the roots are collected, so
        whatever it collects (for example comments, through ``Collaboration.comment(...,
        transaction=)``) is stored in the same request: all or nothing. An error from it stores
        nothing. A guarded caller's commit judges what it collects as it judges the roots.

        Raises:
            ValueError: ``batches`` is set on a unit of work that serves a command (``served``): one
                command is one commit; or ``batches`` is set with ``also`` (batches are not
                atomic); nothing was read or written.
            CommitTooLarge: More than ``max_roots`` roots were added, changed or removed, and
                ``batches`` is not set; nothing was read or written.
            Conflict: A new root already exists, or a read one changed since it was read; nothing
                was written (in batch mode: nothing of that batch) and the unit of work keeps the
                roots not yet committed.
            CommitUnconfirmed: (a ``StoreUnavailable``) The changes were sent and the store did not
                confirm them, so they may be stored (in batch mode: those of that batch); the unit
                of work still holds them as not committed. Any other ``StoreUnavailable`` raised
                once the changes are sent leaves the same doubt.
        """
        if batches:
            self._refuse_batches(also)
        for iri in self._dirty:  # every guard, validator and write below sees the full IRIs
            self._objects[iri] = self._mapper.expanded(self._objects[iri])
        order = [i for i in self._objects if i in self._dirty or i in self._removed]
        if not batches:
            if len(order) > self._max_roots:
                raise CommitTooLarge(
                    f"{len(order)} roots to commit, more than the limit of {self._max_roots}"
                )
            await self._write(order, also)
            return
        await self._write_batches(order)

    def _refuse_batches(self, also: Callable[[Transaction], Awaitable[None]] | None) -> None:
        """Batches are not atomic: a command's commit, or one with a step to run, takes none."""
        if self._served is not None:
            raise ValueError(
                "a unit of work that serves a command commits once: batches is not allowed"
            )
        if also is not None:
            raise ValueError("a commit with a step to run (also) is atomic: batches is not allowed")

    async def _write_batches(self, order: list[str]) -> None:
        """Commit ``order`` in batches of ``max_roots``; a failing batch says how many went before."""
        slices = [order[n : n + self._max_roots] for n in range(0, len(order), self._max_roots)]
        for done, batch in enumerate(slices):
            try:
                await self._write_batch(batch)
            except Exception as error:
                _add_count(error, f"{done} of {len(slices)} batches committed before it")
                raise

    async def _write_batch(self, batch: list[str]) -> None:
        """Commit ``batch`` without the roots to add that are stored as they would be written (PD-9):
        as the object says, or as the write guards complete it (a workflow's initial state)."""
        read = await asyncio.gather(*(self._stored_to_add(iri) for iri in batch))
        found = {iri: stored for iri, stored in zip(batch, read, strict=True) if stored is not None}
        self._take(found, lambda iri: self._mapper.to_triples(self._objects[iri]))

        async def drop_if_stored(transaction: Transaction) -> None:
            if self._take(found, lambda iri: transaction.collected_triples(iri) or ()):
                raise _AlreadyStored  # nothing is sent; the rest is collected once more

        with suppress(_AlreadyStored):
            await self._write(batch, drop_if_stored)
            return
        await self._write(batch)

    async def _stored_to_add(self, iri: str) -> Stored | None:
        """What is stored of the root ``iri`` if it is to be added; None if nothing is."""
        if iri in self._removed or iri in self._versions:
            return None
        try:
            return await self._session.stored_graph(iri)
        except NotFound:
            return None

    def _take(self, found: dict[str, Stored], written: Callable[[str], Iterable[Triple]]) -> bool:
        """Count each root of ``found`` stored as ``written`` says as committed, and drop it from
        ``found``; whether there was one. Done before the write, so a retry never rewrites them."""
        equal = [i for i, (g, at, _) in found.items() if _same_triples(at, g, written(i))]
        for iri in equal:
            self._versions[iri] = found.pop(iri)[2]
        self._dirty.difference_update(equal)
        return bool(equal)

    async def _write(
        self, order: list[str], also: Callable[[Transaction], Awaitable[None]] | None = None
    ) -> None:
        order = [iri for iri in order if iri in self._dirty or iri in self._removed]
        written: dict[str, str] = {}
        async with self._session.transaction(served=self._served) as transaction:
            for iri in order:
                if iri in self._removed:
                    await transaction.remove(iri, self._versions[iri])
                    continue
                triples = self._mapper.to_triples(self._objects[iri])
                if iri in self._versions:
                    written[iri] = await transaction.replace_graph(
                        iri, triples, self._versions[iri]
                    )
                else:
                    written[iri] = await transaction.add_graph(iri, triples)
            if also is not None:
                await also(transaction)
        self._versions.update(written)
        for iri in self._removed & self._objects.keys() & set(order):  # stays in _removed
            del self._objects[iri], self._versions[iri]
        self._dirty.difference_update(order)


class _AlreadyStored(Exception):  # noqa: N818 -- leaves a transaction unsent, no error
    """A batch collected a root that is stored already as the library would write it."""


def _add_count(error: Exception, count: str) -> None:
    """Say ``count`` on ``error`` and keep its type, fields and arguments (PD-20d): a toolkit error
    gets it appended to its first argument; any other error gets it as a note."""
    if isinstance(error, PersistenceError) and error.args:
        error.args = (f"{error.args[0]}; {count}", *error.args[1:])
    elif isinstance(error, PersistenceError):
        error.args = (count,)
    else:
        error.add_note(count)


def _same_triples(graph_iri: URIRef, stored: Graph, written: Iterable[Triple]) -> bool:
    """Whether ``stored`` holds what ``written`` says: the statements about the graph IRI that the
    session adds are left out, and the skolem IRIs of the graph read as blank nodes."""

    def comparable(triples: Iterable[Triple]) -> Graph:
        copy = Graph()
        for s, p, o in without_bookkeeping(graph_iri, triples):
            copy.add((unskolemised(graph_iri, s), p, unskolemised(graph_iri, o)))
        return copy

    return isomorphic(comparable(cast(Iterable[Triple], stored)), comparable(written))
