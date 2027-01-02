"""The write session of a stored file's aggregate: the document's triples, the values the service sets and the write (file-routes-per-class D-4, D-11, D-13).

``FileUpload`` builds one ``FileWrite`` from its own collaborators and delegates to it. A new
aggregate is parsed and checked before its bytes are put, then added; a replacement and a
document-only change read the stored aggregate, check its class, validate and write in one tenant
session.
"""

from collections.abc import Callable, Sequence
from typing import cast

from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import RDF, Graph, Literal, URIRef

from rdf_persistence.api.services.documents import Documents
from rdf_persistence.api.services.multipart_upload import SERVICE_SLOTS
from rdf_persistence.api.services.reference_check import require_references
from rdf_persistence.core.domain.exceptions import InvalidBody, NotFound
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.files.domain.generated.rp_files import RdfFormat
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import Reference
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_scope import Clock, utc_now
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.tenancy.services.tenancy import Tenancy

GraphLoad = tuple[bytes, RdfFormat]  # the bytes of a file and the RDF format they are loaded as
FILE_NAME = v.predicate("file_name")
MEDIA_TYPE = v.predicate("media_type")
BYTE_SIZE = v.predicate("byte_size")
SHA256 = v.predicate("sha256")
UPLOADED = v.predicate("uploaded")
UPLOADED_BY = v.predicate("uploaded_by")


class FileWrite:
    """Reads, checks and writes the aggregate of a stored file in the tenant's session."""

    def __init__(self, documents: Documents, tenancy: Tenancy, *, now: Clock = utc_now) -> None:
        self._documents = documents
        self._tenancy = tenancy
        self._now = now

    async def new_triples(
        self, tenant: str, cls: ClassDefinition, iri: str, document: bytes, values: list[Triple]
    ) -> tuple[list[Triple], list[Reference]]:
        """The validated triples of the new aggregate ``iri`` (its ``document`` and the service's ``values``) and the references the document gives.

        Raises:
            InvalidBody: The aggregate is not valid, or it names its parts.
        """
        graph, named, references = await self._parsed(
            tenant, cls, iri, document, values, creating=True
        )
        if named:
            raise InvalidBody(f"a new {cls.name} cannot name its parts, found {min(named)}")
        return graph, references

    async def add(  # noqa: PLR0913 -- the aggregate's place, what to write and the caller's guard
        self,
        tenant: str,
        principal: Principal,
        iri: str,
        triples: list[Triple],
        references: list[Reference],
        *,
        guard: ScopeGuard | None,
        graph: GraphLoad | None = None,
    ) -> tuple[Stored, set[str]]:
        """Add the new aggregate ``iri`` in a session checked for ``guard``, its ``references`` checked in the same transaction; answers what was stored and no blob left over (as ``replace`` does).

        ``graph`` is the file's bytes and format when they are loaded as the aggregate's graph.

        Raises:
            InvalidBody: A reference names no aggregate of its slot's class the tenant holds (#932).
            InvalidGraph: ``graph`` does not parse; nothing is written.
        """
        async with self._tenancy.tenant_session(tenant, principal, guard=guard) as session:
            loaded = await self._loaded(session, iri, graph)
            async with session.transaction() as tx:  # check and write: one transaction (#932)
                await tx.add_graph(iri, triples, loaded or ())
                await require_references(tx, tenant, references)
            return await session.get_graph(iri), set()

    async def replace(  # noqa: PLR0913 -- the aggregate's place, what to write and the caller's guard
        self,
        tenant: str,
        principal: Principal,
        cls: ClassDefinition,
        iri: str,
        document: bytes,
        values: Callable[[Graph], list[Triple]],
        *,
        if_version: str,
        represented_as: str,
        guard: ScopeGuard | None,
        graph: GraphLoad | None = None,
    ) -> tuple[Stored, set[str], Stored]:
        """Replace the aggregate ``iri`` at ``if_version`` by ``document`` and the service's ``values`` (given the stored graph), in one session checked for ``guard``.

        With ``graph`` (the file's bytes and format) the loaded graphs afterwards are the new one
        alone, so the earlier ones are emptied in the same commit; without it they are kept.

        The session reads the stored aggregate, checks its class, parses and validates the document
        against the stored class, then writes. Answers what was stored, the blobs the replaced
        aggregate named that no graph names now, and the replaced aggregate.

        Raises:
            NotFound: The aggregate has no graph or is not of ``cls``.
            InvalidBody: The aggregate is not valid, or the document names a part it lacks.
            NotAcceptable: The aggregate has no form in ``represented_as``.
            Conflict: The aggregate is not at ``if_version``; nothing changed.
        """
        async with self._tenancy.tenant_session(tenant, principal, guard=guard) as session:
            found = await session.stored_graph(iri)
            kind = self._stored_class(found, cls, iri)
            triples, named, references = await self._parsed(
                tenant, kind, iri, document, values(found[0]), creating=False
            )
            if foreign := named - set(found[0].subjects()):
                raise InvalidBody(f"{min(foreign)} is not a part of the aggregate {iri}")
            self._documents.require_form(triples, represented_as)
            old = {str(k) for k in found[0].objects(predicate=v.FILE_KEY)}
            kept = self._documents.internal_values(found[0], triples)
            kept = [t for t in kept if t[1] != v.FILE_KEY]
            loaded = await self._loaded(session, iri, graph)
            async with session.transaction() as tx:  # check and write: one transaction (#932)
                await tx.replace_graph(iri, [*triples, *kept], if_version, loaded)
                if not tx.probe.is_stale(iri):  # a stale one is the commit's Conflict (#708)
                    await require_references(tx, tenant, references)
            return await session.get_graph(iri), old - await session.named_file_keys(old), found

    async def change_document(  # noqa: PLR0913 -- the aggregate's place, the document and the caller's guard
        self,
        tenant: str,
        principal: Principal,
        cls: ClassDefinition,
        iri: str,
        document: bytes,
        if_version: str,
        *,
        keeping: Sequence[URIRef] = (),
        represented_as: str,
        guard: ScopeGuard | None,
    ) -> tuple[Stored, Stored]:
        """Replace the document of the aggregate ``iri`` at ``if_version``, keeping its bytes, every value the service set and those of the predicates ``keeping``, in one session; answers what was stored and the aggregate as it was before.

        Raises:
            NotFound: The aggregate has no graph or is not of ``cls``.
            InvalidBody: The aggregate is not valid.
            Conflict: The aggregate is not at ``if_version``; nothing changed.
        """
        stored, _, earlier = await self.replace(
            tenant,
            principal,
            cls,
            iri,
            document,
            lambda found: self._kept_values(found, iri, keeping),
            if_version=if_version,
            represented_as=represented_as,
            guard=guard,
        )
        return stored, earlier

    async def _parsed(  # noqa: PLR0913 -- the aggregate's place, the document and the service's values
        self,
        tenant: str,
        kind: ClassDefinition,
        iri: str,
        document: bytes,
        values: list[Triple],
        *,
        creating: bool,
    ) -> tuple[list[Triple], set[URIRef], list[Reference]]:
        """The validated triples of the ``document`` read as ``kind`` with the service's ``values``, the subjects it names and the references it gives."""
        graph, named = await self._documents.parse(
            document, JSON, kind, iri, creating=creating, tenant=tenant
        )
        references = self._documents.references_in(graph)
        for triple in values:
            graph.add(triple)
        await self._documents.validate(graph)
        return cast(list[Triple], list(graph)), named, references

    @staticmethod
    async def _loaded(session: Session, iri: str, graph: GraphLoad | None) -> list[URIRef] | None:
        """The graph the file's bytes make, to register with the commit; ``None`` when the class loads none (the registered ones stay)."""
        if graph is None:
            return None
        content, rdf_format = graph
        return [await session.load_graph(iri, content, rdf_format=rdf_format)]

    def _stored_class(self, found: Stored, cls: ClassDefinition, iri: str) -> ClassDefinition:
        """The class the stored aggregate ``found`` is, of ``cls`` or a class derived from it.

        Raises:
            NotFound: ``found`` is not of ``cls`` or a class derived from it.
        """
        types = [str(t) for t in found[0].objects(URIRef(iri), RDF.type)]
        if not self._documents.serves(cls, types):
            raise NotFound(f"no graph {found[1]}")
        return self._documents.stored_class(cls, types)

    @staticmethod
    def _kept_values(stored: Graph, iri: str, keeping: Sequence[URIRef]) -> list[Triple]:
        """The statements the service made about the aggregate ``iri``, as ``stored`` holds them: the slots it sets, the file key and the predicates ``keeping``."""
        root = URIRef(iri)
        kept = [*(v.predicate(slot) for slot in SERVICE_SLOTS), v.FILE_KEY, *keeping]
        return cast(list[Triple], [(root, p, o) for p in kept for o in stored.objects(root, p)])

    def service_values(  # noqa: PLR0913 -- the six values the service sets
        self,
        iri: str,
        principal: Principal,
        measured: tuple[int, str],
        name: str | None,
        media_type: str,
        key: str,
    ) -> list[Triple]:
        """The statements the service makes about the file's aggregate: size, digest, time, uploader, type, key and name."""
        root = URIRef(iri)
        size, digest = measured
        values: list[Triple] = [
            (root, BYTE_SIZE, Literal(size)),
            (root, SHA256, Literal(digest)),
            (root, UPLOADED, Literal(self._now())),
            (root, UPLOADED_BY, URIRef(principal.id)),
            (root, MEDIA_TYPE, Literal(media_type)),
            (root, v.FILE_KEY, Literal(key)),
        ]
        if name is not None:
            values.append((root, FILE_NAME, Literal(name)))
        return values
