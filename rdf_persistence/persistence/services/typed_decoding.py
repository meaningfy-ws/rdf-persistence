"""Reading a model at a root IRI only when the graph types it as expected."""

from pydantic import BaseModel
from rdflib import RDF, Graph, URIRef

from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.mapper import Mapper


def decode_typed[M: BaseModel](
    mapper: Mapper, model: type[M], type_iri: URIRef, iri: str, graph: Graph
) -> M | None:
    """The ``model`` at the root ``iri`` of ``graph``, or None when the root is not typed ``type_iri``
    or the class refuses the triples (a foreign aggregate that borrows the type)."""
    if (URIRef(iri), RDF.type, type_iri) not in graph:
        return None
    try:
        return mapper.from_graph(model, iri, graph, graph_iri(iri))
    except (ValueError, StoredDataInvalid):  # pydantic's refusal of the triples, or the mapper's
        return None
