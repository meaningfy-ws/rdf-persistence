"""Kills the mutation survivors of `persistence/services/typed_decoding.py` (assurance-retrofit 5.5)."""

from types import SimpleNamespace

import pytest
from rdflib import RDF, Graph, URIRef

from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.typed_decoding import decode_typed
from tests.fixtures.library.domain.generated.books import Book

pytestmark = pytest.mark.spec(
    "rp-catalogue", "Reads that find aggregates go through the Catalogue", confidence="medium"
)

TYPE = URIRef("http://example.org/Book")
IRI = "http://example.org/book/1"


def _typed() -> Graph:
    return Graph().add((URIRef(IRI), RDF.type, TYPE))


def test_a_typed_root_is_read_from_its_own_graph() -> None:
    mapper = SimpleNamespace(from_graph=lambda *asked: asked)
    graph = _typed()

    assert decode_typed(mapper, Book, TYPE, IRI, graph) == (Book, IRI, graph, graph_iri(IRI))


def test_a_root_of_another_type_is_not_decoded() -> None:
    other = URIRef("http://example.org/Other")

    assert decode_typed(SimpleNamespace(), Book, other, IRI, _typed()) is None


@pytest.mark.parametrize("refusal", [ValueError("no"), StoredDataInvalid("no")])
def test_triples_the_class_refuses_read_as_nothing(refusal: Exception) -> None:
    def refuse(*_asked: object) -> None:
        raise refusal

    assert decode_typed(SimpleNamespace(from_graph=refuse), Book, TYPE, IRI, _typed()) is None
