"""The reader of one guarded write or removal (aggregate-validators PD-5)."""

from collections.abc import Callable, Iterable, Mapping

from pydantic import BaseModel
from rdflib import RDF, Graph, URIRef

from rdf_persistence.collaboration.services.file_reads import FileReads
from rdf_persistence.collaboration.services.find_checks import (
    find_items,
    refuse_values_not_of_the_slot,
)
from rdf_persistence.collaboration.services.hidden_referrers import any_hidden_referrer
from rdf_persistence.collaboration.services.rule_types import Decode
from rdf_persistence.core.domain.exceptions import NotFound
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.persistence.services.guard_port import GuardContext
from rdf_persistence.persistence.services.session import Session


class Reader:
    """The reader of one guarded write (PD-5): built from the session, the context, the view's class IRI to
    name map, the function that decodes a root and the one that names its model class."""

    def __init__(  # noqa: PLR0913 -- the reader's collaborators, and the root it guards (D-2)
        self,
        session: Session,
        context: GuardContext,
        names: Mapping[str, str],
        decode: Decode,
        model_class: Callable[[Iterable[str]], str | None],
        root: str | None = None,
        files: FileReads | None = None,
    ) -> None:
        self._files = files
        self._root = root
        self._session = session
        self._context = context
        self._names = names
        self._decode = decode
        self._model_class = model_class

    async def classes_of(self, iri: str) -> frozenset[str]:
        if not self._visible(iri) or iri in self._context.removed:
            return frozenset()  # also what a removal collected earlier answers: the two reads agree
        return frozenset(self._names[t] for t in await self._types(iri) if t in self._names)

    async def aggregate(self, iri: str) -> BaseModel | None:
        """The aggregate at ``iri`` as its model, a copy that is the rule's own; None when there is none.

        None also when the writer may not read it, when this transaction removed it earlier, and when
        its root types name no single class. The stored aggregate is read once per transaction and
        the commit fails, naming it, if it changed meanwhile (the version the reader saw is relied on).
        A removal that the transaction collects after the read is not seen: the rule judged the aggregate
        as it was (the commit then holds both changes).

        Raises:
            RuntimeError: The aggregate, stored or collected, does not decode.
            Conflict: The aggregate is relied on already, in this transaction, at another version.
        """
        cache = self._context.read_cache
        if not self._visible(iri) or iri in self._context.removed:
            return None
        model = cache.get(iri)
        if model is None:
            model = await self._read(iri)
            if model is None:
                return None
            cache[iri] = model
        return model.model_copy(deep=True)

    async def find(self, cls: type[BaseModel], **equals: object) -> list[str]:
        refuse_values_not_of_the_slot(cls, find_items(cls, equals))  # before any query
        context = self._context
        return [
            iri
            for iri in await self._session.find(cls, **equals)
            if self._visible(iri) and iri not in context.removed and iri not in context.collected
        ]

    async def file_content(self, iri: str) -> bytes | None:
        if self._files is None:
            raise RuntimeError("this reader has no file store")
        if not self._visible(iri) or iri in self._context.removed:
            return None
        return await self._files.content(self._session, self._context, iri, self._model_class)

    async def any_hidden_referrer(self, cls: type[BaseModel], slot: str) -> bool:
        return await any_hidden_referrer(self._session, self._context, self._root, cls, slot)

    def _visible(self, iri: str) -> bool:
        """Whether ``iri`` is an aggregate IRI of the tenant the writer may read (no query)."""
        if self._session.not_aggregates([iri]):
            return False
        may_read = self._session.may_read
        return may_read is None or may_read(iri)  # a refusal is the answer for an absent aggregate

    async def _read(self, iri: str) -> BaseModel | None:
        """The model of ``iri`` as collected earlier in this transaction (no tracking), else as stored
        (tracked, and relied on at the version read)."""
        collected = self._context.collected.get(iri)
        if collected is not None:
            graph = Graph()
            for triple in collected:
                graph.add(triple)
            return self._decoded(iri, graph, None, "collected")
        try:
            graph, tracked_in, version = await self._session.get_graph(iri)
        except NotFound:
            return None
        model = self._decoded(iri, graph, tracked_in, "stored")
        if model is not None:
            self._context.rely_on(iri, version)
        return model

    def _decoded(
        self, iri: str, graph: Graph, tracked_in: URIRef | None, where: str
    ) -> BaseModel | None:
        """The root as its model; None when its root types name no single class. A body that does not
        decode is a bug (D-3): ``RuntimeError``."""
        name = self._model_class(str(t) for t in graph.objects(URIRef(iri), RDF.type))
        if name is None:
            return None
        try:
            return self._decode(name, iri, graph, tracked_in)
        except ValueError as error:
            raise RuntimeError(f"the {where} {iri} does not decode: {error}") from error

    async def _types(self, iri: str) -> list[str]:
        """The type IRIs of ``iri``: as collected earlier in this transaction, else as stored."""
        collected = self._context.collected.get(iri)
        if collected is not None:
            return root_types(iri, collected)
        return [t for head in await self._session.heads([iri]) for t in head.head_types]


def root_types(iri: str, triples: Iterable[Triple]) -> list[str]:
    """The ``rdf:type`` IRIs the triples give the subject ``iri``."""
    root = URIRef(iri)
    return [str(o) for s, p, o in triples if s == root and p == RDF.type]


def ignore(iri: str, version: str) -> None:
    """The ``rely_on`` of a transformer's reader: it relies on nothing, its reads are a snapshot (DEC-6)."""
