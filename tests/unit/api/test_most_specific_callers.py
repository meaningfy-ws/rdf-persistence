"""Characterisation: of two unrelated types, every caller of ``most_specific`` that takes its default
answers the first by name (class-hierarchy-parts D-8, DEC-5: the strict mode must not change them).

Each caller is reached through its smallest public entry on the toy schema.
"""

from collections.abc import Callable

import pytest
from rdflib import RDF, Graph, URIRef

from rdf_persistence.api.entrypoints.reach_queries import collection_items
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.api.services.part_types import named_part_class
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.generated.rp_persistence_services import AggregateHead
from rdf_persistence.persistence.services.part_class import PartClasses
from rdf_persistence.reference_collections.services.collection_shape import (
    collection_class,
    collection_classes,
)
from rdf_persistence.reference_collections.services.generated.rp_reference_collections_services import (
    MemberList,
)
from rdf_persistence.schema.services.schema import load_schema
from tests.toy import GENERATED, TOY_SCHEMA

pytestmark = pytest.mark.spec(none="design decision DD-16")

VIEW = load_schema(TOY_SCHEMA)
DOCUMENTS = Documents(VIEW, GENERATED)
TENANT = "https://example.org/data/library/t1"


def _iri(name: str) -> str:
    return str(VIEW.get_uri(name, expand=True))


def _served_class() -> str:
    return DOCUMENTS.served_class([_iri("Shelf"), _iri("BookCollection")]).name


def _stored_class() -> str:
    shelf = DOCUMENTS.aggregates["shelves"]
    return DOCUMENTS.stored_class(shelf, [_iri("StudyShelf"), _iri("SpecialShelf")]).name


def _collections_route() -> str:
    holder = str(DEFAULT_IRIS.mint_aggregate(TENANT, "shelf", "shelves"))
    head = AggregateHead(
        head_iri=holder,
        head_types=[_iri("Shelf"), _iri("BookCollection")],
        head_version="v1",
    )
    (item,) = collection_items(
        VIEW, DEFAULT_IRIS, MemberList(member_iris=[holder], hidden_count=0), [head]
    )
    return item.collection_class


def _collection_class() -> str | None:
    graph = Graph()
    holder = URIRef(TENANT + "/h")
    for name in ("Shelf", "BookCollection"):
        graph.add((holder, RDF.type, URIRef(_iri(name))))
    return collection_class(VIEW, collection_classes(VIEW), str(holder), graph)


def _named_part_class() -> str:
    return named_part_class(VIEW, ["PrintFormat", "DigitalFormat"], "Format", lambda name: name)


def _part_class() -> str:
    graph = Graph()
    part = URIRef(TENANT + "/p")
    for name in ("PrintFormat", "DigitalFormat"):
        graph.add((part, RDF.type, URIRef(_iri(name))))
    slot = VIEW.induced_slot("formats", "Book")
    return PartClasses(VIEW).of("Book", slot, part, graph)


@pytest.mark.parametrize(
    ("caller", "expected"),
    [
        pytest.param(_served_class, "BookCollection", id="documents-served-class"),
        pytest.param(_stored_class, "SpecialShelf", id="documents-stored-class"),
        pytest.param(_collections_route, "BookCollection", id="router-collections"),
        pytest.param(_collection_class, "BookCollection", id="reference-collection-class"),
        pytest.param(_named_part_class, "DigitalFormat", id="named-part-class"),
        pytest.param(_part_class, "DigitalFormat", id="part-class"),
    ],
)
def test_two_unrelated_types_answer_the_first_by_name(
    caller: Callable[[], str | None], expected: str
) -> None:
    assert caller() == expected, f"{caller.__name__} of two unrelated types"
