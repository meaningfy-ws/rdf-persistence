"""``collection_class``: a collection stored with a class and its parent is the most specific one (D-16, RISK-8).

T15 is the function; T15b is what a stored two-type collection does to the nesting guard, the deep read and
the cascade (spec: rp-reference-collections, "a collection stored as a class and its parent is read as the
class"). The member is written past the guards, as the API cannot write two types.
"""

import pytest
from rdflib import RDF, Graph, URIRef

from rdf_persistence.reference_collections.services.collection_shape import (
    collection_class,
    collection_classes,
)
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore, fake_session
from tests.fixtures.library.domain.generated.books import StudyShelf
from tests.toy import TENANT, TOY_SCHEMA, book_iri, dune, shelf_iri, toy_mapper
from tests.unit.collaboration.collaboration_data import as_ada, guards, save, version_of

pytestmark = pytest.mark.spec(
    "rp-reference-collections",
    "A collection may nest collections of its own kind",
    "a collection stored as a class and its parent is read as the class",
)

VIEW = load_schema(TOY_SCHEMA)
CLASSES = collection_classes(VIEW)
HOLDER = shelf_iri(1)


def graph_typed(*names: str) -> Graph:
    graph = Graph()
    for name in names:
        graph.add((URIRef(HOLDER), RDF.type, URIRef(VIEW.get_uri(name, expand=True))))
    return graph


@pytest.mark.parametrize(
    ("types", "expected"),
    [
        pytest.param(("Shelf", "StudyShelf"), "StudyShelf", id="the-parent-first"),
        pytest.param(("StudyShelf", "Shelf"), "StudyShelf", id="the-child-first"),
        pytest.param(("Shelf", "BookCollection"), "BookCollection", id="two-unrelated-by-name"),
        pytest.param(("Book",), None, id="no-collection-type"),
    ],
)
def test_the_collection_class_is_the_most_specific_of_the_collection_types(types, expected):
    assert collection_class(VIEW, CLASSES, HOLDER, graph_typed(*types)) == expected, (
        f"the types {types}"
    )


S_NESTED, S_LEAF = shelf_iri(2), shelf_iri(3)
BOOK = book_iri(1)


def study(iri: str, **slots) -> StudyShelf:
    return StudyShelf(id=iri, label="Study", description="A shelf.", member_class="Book", **slots)


async def stored_as_shelf_and_study_shelf(store: FakeStore) -> None:
    """A nesting collection typed ``Shelf`` and ``StudyShelf``, past the API, holding a study shelf of books."""
    async with fake_session(store, tenant_iri=TENANT, guards=guards()) as session:
        await save(session, dune(BOOK))
        await save(session, study(S_LEAF, has_part=[BOOK]))
    async with fake_session(store, tenant_iri=TENANT, guards=None) as raw:
        triples = toy_mapper().to_triples(study(S_NESTED, nests=True, has_part=[S_LEAF]))
        parent = (URIRef(S_NESTED), RDF.type, URIRef(VIEW.get_uri("Shelf", expand=True)))
        await raw.add_graph(S_NESTED, [parent, *triples])  # the parent type first


@pytest.mark.spec(
    "rp-reference-collections",
    "A collection may nest collections of its own kind",
    "a collection stored as a class and its parent is read as the class",
    part=True,
)
async def test_a_nesting_study_shelf_accepts_a_collection_stored_as_shelf_and_study_shelf(
    collaboration,
):
    store = FakeStore()
    await stored_as_shelf_and_study_shelf(store)
    async with fake_session(store, tenant_iri=TENANT, guards=guards()) as session:
        await save(session, study(HOLDER, nests=True, has_part=[S_NESTED]))  # accepted by the guard

        members = await as_ada(collaboration, session).members(HOLDER, deep=True)

    assert members.member_iris == [BOOK], (
        "the two-type collection is read as a StudyShelf: entered as structure, so its leaf is entered too"
    )


@pytest.mark.spec(
    "rp-reference-collections",
    "A collection may nest collections of its own kind",
    "a collection stored as a class and its parent is read as the class",
    part=True,
)
async def test_a_cascade_deletes_a_collection_stored_as_shelf_and_study_shelf_as_a_nested_member(
    collaboration,
):
    store = FakeStore()
    await stored_as_shelf_and_study_shelf(store)
    async with fake_session(store, tenant_iri=TENANT, guards=guards()) as session:
        await save(session, study(HOLDER, nests=True, has_part=[S_NESTED]))

        await as_ada(collaboration, session).delete_cascade(
            HOLDER, await version_of(session, HOLDER)
        )

        assert await session.heads([HOLDER, S_NESTED]) == [], "the holder and its nested member go"
        assert [str(h.head_iri) for h in await session.heads([S_LEAF])] == [S_LEAF], (
            "its members stay: the cascade is not deep"
        )
