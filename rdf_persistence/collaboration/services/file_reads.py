"""What a validator's reader does to give the bytes of a stored file (file-routes-per-class D-9)."""

from collections.abc import Callable, Iterable

from rdflib import RDF, Graph, URIRef

from rdf_persistence.core.domain.exceptions import NotFound, PayloadTooLarge
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.persistence.services.guard_port import GuardContext
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services import vocabulary as v

BYTE_SIZE = v.predicate("byte_size")


class FileReads:
    """The blobs of the stored files a reader may read: the file store and the byte limit of a class, by name."""

    def __init__(self, files: FileStore, limit_of: Callable[[str], int]) -> None:
        self._files = files
        self._limit_of = limit_of

    async def content(
        self,
        session: Session,
        context: GuardContext,
        iri: str,
        model_class: Callable[[Iterable[str]], str | None],
    ) -> bytes | None:
        """The bytes of the file the aggregate ``iri`` keeps; ``None`` when it keeps none.

        The aggregate is the one collected earlier in this transaction, else the stored one, relied
        on at the version read, so the commit fails with a ``Conflict`` if it changes before it.
        The caller has checked that the writer may read it and that this transaction removed nothing.

        Raises:
            PayloadTooLarge: The stored ``byte_size`` is over the limit of the aggregate's class, or
                the class or the size is not known (no bound to apply); the blob is not read.
            NotFound: The aggregate names a blob the file store does not have.
        """
        graph = await self._graph(session, context, iri)
        key = None if graph is None else graph.value(URIRef(iri), v.FILE_KEY)
        if graph is None or key is None:
            return None
        name = model_class(str(t) for t in graph.objects(URIRef(iri), RDF.type))
        size = graph.value(URIRef(iri), BYTE_SIZE)
        if name is None or size is None:
            raise PayloadTooLarge(f"the file of {iri} has no known class or size to bound it by")
        if int(str(size)) > self._limit_of(name):
            raise PayloadTooLarge(f"the file of {iri} is over the limit of its class {name}")
        try:
            return await self._files.get(session.database, str(key))
        except NotFound:
            raise NotFound(f"the file of {iri} is missing") from None

    @staticmethod
    async def _graph(session: Session, context: GuardContext, iri: str) -> Graph | None:
        """The graph of ``iri`` as collected earlier in the transaction, else as stored (and relied on)."""
        collected: tuple[Triple, ...] | None = context.collected.get(iri)
        if collected is not None:
            graph = Graph()
            for triple in collected:
                graph.add(triple)
            return graph
        try:
            graph, _, version = await session.get_graph(iri)
        except NotFound:
            return None
        context.rely_on(iri, version)
        return graph
