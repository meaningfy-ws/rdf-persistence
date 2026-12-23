"""The session's catalogue: the one given is the one every read of many aggregates goes through (split-the-session D-3)."""

from collections.abc import AsyncIterator

import pytest
from rdflib import Graph, URIRef

from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.catalogue import CataloguePage
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ListPlan,
    ListProjection,
    LookupPlan,
)
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.sparql_catalogue import SparqlCatalogue
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.fixtures.library.domain.generated.books import Book
from tests.toy import TENANT, TOY_SCHEMA, book_iri

pytestmark = pytest.mark.spec(
    "rp-aggregate-store",
    "A session reads listings through the catalogue it is given",
    "a session given a catalogue",
)

PRINCIPAL = Principal(id="https://example.org/people/ada")


class RecordingCatalogue:
    """A ``Catalogue`` that records the plans it is given and answers one book and an empty graph."""

    def __init__(self) -> None:
        self.walked: list[ListPlan] = []
        self.constructed: list[ListPlan] = []
        self.answer = Graph()

    async def page(self, plan: ListPlan) -> CataloguePage:
        return CataloguePage([], 0)

    async def lookup(self, plan: LookupPlan) -> list[URIRef]:
        return []

    async def walk(self, plan: ListPlan) -> AsyncIterator[CataloguePage]:
        self.walked.append(plan)
        yield CataloguePage([(URIRef(book_iri(1)), Graph())], 0)

    async def construct(self, plan: ListPlan) -> Graph:
        self.constructed.append(plan)
        return self.answer


def opened(store: FakeStore, catalogue: RecordingCatalogue | None = None):
    return open_session(
        store,
        database=FAKE_DATABASE,
        tenant_iri=TENANT,
        principal=PRINCIPAL,
        listings=Listings(load_schema(TOY_SCHEMA)),
        catalogue=catalogue,
    )


async def test_find_walks_the_given_catalogue_and_returns_the_iris_it_yields():
    """TC-2.2a."""
    catalogue = RecordingCatalogue()
    async with opened(FakeStore(), catalogue) as session:
        found = await session.find(Book, label="Dune")
    assert len(catalogue.walked) == 1, "the catalogue's walk got one plan"
    assert catalogue.walked[0].projection == ListProjection.IRI, "an IRI walk"
    assert found == [book_iri(1)], "the IRIs it yields are returned"


async def test_page_reaches_construct_of_the_given_catalogue_with_the_plan():
    """TC-2.2b."""
    catalogue = RecordingCatalogue()
    plan = ListPlan(target="https://example.org/ns/library#Book", limit=1, offset=0)
    async with opened(FakeStore(), catalogue) as session:
        answer = await session.page(plan)
    assert catalogue.constructed == [plan], "construct got the plan"
    assert answer is catalogue.answer, "its graph is the answer"


@pytest.mark.spec(
    "rp-aggregate-store",
    "A session reads listings through the catalogue it is given",
    "a session given no catalogue",
)
async def test_a_session_without_a_catalogue_builds_one_sparql_catalogue_once():
    """TC-2.2c."""
    store = FakeStore()
    async with opened(store) as session:
        first, second = session.catalogue, session.catalogue
    assert isinstance(first, SparqlCatalogue), "the default is a SparqlCatalogue"
    assert first is second, "built once"
    assert first._store is store, "over the session's store"
    assert first._database == FAKE_DATABASE, "its database"
    assert first._registry == DEFAULT_IRIS.registry(TENANT), "its registry"


async def test_session_catalogue_is_the_one_given():
    """TC-2.2d."""
    catalogue = RecordingCatalogue()
    async with opened(FakeStore(), catalogue) as session:
        assert session.catalogue is catalogue, "the given object"
