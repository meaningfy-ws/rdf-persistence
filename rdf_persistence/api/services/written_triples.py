"""The validated triples a create or replace body gives, completed and checked for its caller."""

from typing import cast

from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import Graph, URIRef

from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import Reference
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.persistence.services.session import Session


class WrittenTriples:
    """Turns a body into the triples a write stores, with the parts it names and its references."""

    def __init__(self, documents: Documents) -> None:
        self._documents = documents

    @staticmethod
    def require_no_parts(cls: ClassDefinition, named: set[URIRef]) -> None:
        """A new aggregate may name no part: none is stored yet (PD-7)."""
        if named:
            raise InvalidBody(f"a new {cls.name} cannot name its parts, found {min(named)}")

    async def triples(
        self,
        tenant: str,
        data: bytes,
        media_type: str,
        cls: ClassDefinition,
        iri: str,
        *,
        creating: bool,
    ) -> tuple[list[Triple], set[URIRef], list[Reference]]:
        """The validated triples of the body, rooted at ``iri``, the subjects it names (see ``Documents.parse``) and its references (#932)."""
        graph, named = await self._documents.parse(
            data, media_type, cls, iri, creating=creating, tenant=tenant
        )
        triples = await self._validated(graph, completed=False)
        return triples, named, self._documents.references_in(graph)

    async def replace_triples(
        self,
        session: Session,
        data: bytes,
        media_type: str,
        cls: ClassDefinition,
        iri: str,
        stored: Stored | None,
    ) -> tuple[list[Triple], set[URIRef], list[Reference]]:
        """The triples a replace body gives: parsed, completed with what its caller may not read, then validated (D-5).

        ``stored`` is the aggregate as the write read it in ``session``; a guard with slot rules always has it.
        With the references of the body as sent: the statements added to complete it are no body's.

        Raises:
            InvalidBody: See ``triples``; the body names a part outside the caller's view; or the
                completed body does not conform (no slot is named).
            NotFound: The caller may not see the aggregate.
            Forbidden: The body drops, re-mints or states a hidden slot.
        """
        graph, named = await self._documents.parse(
            data, media_type, cls, iri, creating=False, tenant=session.tenant
        )
        whole, added = await self._completed(session, iri, graph, session.guard, stored)
        triples = await self._validated(whole, completed=added)
        return triples, named, self._documents.references_in(graph)

    @staticmethod
    async def _completed(
        session: Session, iri: str, graph: Graph, guard: ScopeGuard | None, stored: Stored | None
    ) -> tuple[Graph, bool]:
        """``graph``, a replace body, with the statements its caller may not read kept, and whether any was added (D-5).

        System reach (``guard`` none) keeps nothing apart. ``stored`` is not read again (DD-12).
        """
        if guard is None:
            return graph, False
        whole = await session.completed(iri, graph, stored=stored)
        return whole, whole is not graph

    async def _validated(self, graph: Graph, *, completed: bool) -> list[Triple]:
        """The triples of ``graph``, once it conforms; a ``completed`` graph never has its failure name a slot (D-5).

        Raises:
            InvalidBody: A shape is violated.
        """
        try:
            await self._documents.validate(graph)
        except InvalidBody:
            if completed:  # the message could quote a value the caller may not read
                raise InvalidBody("the body does not conform") from None
            raise
        # rdflib types a graph's terms as Node; a parsed body holds only URIs, literals and blank nodes
        return cast(list[Triple], list(graph))
