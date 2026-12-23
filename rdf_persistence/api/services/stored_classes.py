"""What a write checks against the aggregate as stored: its class, its parts and its ``internal`` values."""

from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import RDF, URIRef

from rdf_persistence.access.services.body_completion import not_a_part_message
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.domain.exceptions import InvalidBody, NotFound
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.persistence.services.aggregate_reads import Stored


class StoredClasses:
    """Holds a stored aggregate to the class of the route and to the parts it has."""

    def __init__(self, documents: Documents) -> None:
        self._documents = documents

    def require_class(self, stored: Stored, iri: str, cls: ClassDefinition) -> None:
        """A route answers only for an aggregate of its own class, or one derived from it (PD-30).

        The refusal reads as a missing aggregate, so it tells nothing of what else has the IRI.
        """
        graph, graph_iri, _ = stored
        if not self._documents.serves(cls, (str(t) for t in graph.objects(URIRef(iri), RDF.type))):
            raise NotFound(f"no graph {graph_iri}")

    def replace_class(self, found: Stored, iri: str, cls: ClassDefinition) -> ClassDefinition:
        """The class a replace body is read as, the class the aggregate ``iri`` is stored as (DEC-2, DEC-3).

        ``found`` is the aggregate as the caller read it; nothing is read here. A class without a
        descendant is its own stored class.

        Raises:
            NotFound: ``found`` is not of ``cls`` (a class derived from it will do).
        """
        if len(self._documents.family(cls)) == 1:
            return cls
        self.require_class(found, iri, cls)
        types = (str(t) for t in found[0].objects(URIRef(iri), RDF.type))
        return self._documents.stored_class(cls, types)

    def replacement(
        self,
        found: Stored,
        cls: ClassDefinition,
        named: set[URIRef],
        iri: str,
        triples: list[Triple],
    ) -> list[Triple]:
        """The triples a replace stores: the body's, and the service's ``internal`` values kept.

        Raises:
            NotFound: ``found`` is not an aggregate of ``cls``.
            InvalidBody: The body names a part ``found`` does not have.
        """
        self.require_class(found, iri, cls)
        self.require_own_parts(found, named, iri)
        return [*triples, *self._documents.internal_values(found[0], triples)]

    @staticmethod
    def require_own_parts(found: Stored, named: set[URIRef], iri: str) -> None:
        """A body may name only parts the stored aggregate has."""
        foreign = named - set(found[0].subjects())
        if foreign:
            raise InvalidBody(not_a_part_message(min(foreign), iri))
