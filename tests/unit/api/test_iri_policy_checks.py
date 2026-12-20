"""Checks and ownership go through ``Iris`` (iri-policy PD-4, PD-7, PD-11).

Under the flat policy a root, a part and a loaded graph are all minted beside each other under the
tenant's id, so no check can walk IRI parents: the session matches the policy's templates, the
registry says who owns a loaded graph, and a body may name only the parts its aggregate stores.
"""

import json

import pytest
from rdflib import RDF, URIRef

from rdf_persistence import Action, GrantSet
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.api.services.aggregates import Aggregates
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.domain.exceptions import InvalidBody, InvalidGrant, InvalidIri, NotFound
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.files.domain.generated.rp_files import RdfFormat
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import GENERATED, ROLES, caller, direct, held
from tests.unit.api.iri_policy_helpers import (
    ADA,
    BASE,
    BOOK_CLASS,
    DOCUMENTS,
    IRIS,
    TENANT,
    TTL,
    VIEW,
    TenancyDouble,
    body,
    book,
    chapter_ids,
    create,
    loaded,
    replace,
    session_on,
)

pytestmark = pytest.mark.spec("rp-iri-policy", "Only IRIs the policy would mint are accepted")


@pytest.fixture
async def store():
    fake = FakeStore()
    await fake.create_dataset(FAKE_DATABASE)
    return fake


# -- "a hand-made IRI", "an aggregate IRI with a part's type" -------------------------------------


# Class: no aggregate template matches; hand-made and a part's type are scenarios of their own
@pytest.mark.parametrize(
    "iri",
    [
        f"{TENANT}/books/hand-made",
        f"{BASE}p4x8k2m/chapter/{1:013d}",
        f"{BASE}q9y7j1n/book/{1:013d}",
    ],
    ids=["hand-made", "a part's type", "another tenant"],
)
@pytest.mark.parametrize("call", ["add_graph", "replace_graph", "get_graph"])
async def test_an_iri_the_policy_would_not_mint_is_refused_and_nothing_is_sent(store, iri, call):
    session = session_on(store)
    arguments = {"add_graph": ([],), "replace_graph": ([], "v"), "get_graph": ()}[call]
    with pytest.raises(InvalidIri):
        await getattr(session, call)(iri, *arguments)
    assert store.sent("update") == [], "the store was not reached"
    assert store.sent("query") == [], "the store was not reached"


@pytest.mark.spec("rp-iri-policy", "Ownership does not depend on IRI nesting")
async def test_a_flat_aggregate_is_accepted_though_it_is_not_under_the_tenant_iri(store):
    iri = book(1)
    assert not iri.startswith(f"{TENANT}/"), "the premise: flat objects are beside the tenant"
    await session_on(store).add_graph(iri, [])


# -- "a loaded graph of another aggregate" --------------------------------------------------------


@pytest.mark.spec(
    "rp-iri-policy",
    "Only IRIs the policy would mint are accepted",
    "a loaded graph of another aggregate",
)
async def test_a_loaded_graph_another_aggregate_owns_is_refused_and_nothing_is_written(store):
    session = session_on(store)
    await session.add_graph(book(1), [], loaded_graphs=[loaded(1)])
    updates = len(store.sent("update"))
    with pytest.raises(InvalidIri, match="owned by another aggregate"):
        await session.add_graph(book(2), [], loaded_graphs=[loaded(1)])
    assert len(store.sent("update")) == updates, "no update was sent"


@pytest.mark.spec(
    "rp-iri-policy",
    "Only IRIs the policy would mint are accepted",
    "a loaded graph of another aggregate",
)
async def test_a_replace_naming_a_loaded_graph_of_another_aggregate_is_refused(store):
    session = session_on(store)
    await session.add_graph(book(1), [], loaded_graphs=[loaded(1)])
    await session.add_graph(book(2), [])
    _, _, version = await session.get_graph(book(2))
    updates = len(store.sent("update"))
    with pytest.raises(InvalidIri):
        await session.replace_graph(book(2), [], version, loaded_graphs=[loaded(1)])
    assert len(store.sent("update")) == updates, "no update was sent"


async def test_the_aggregate_that_owns_a_loaded_graph_may_keep_naming_it(store):
    session = session_on(store)
    await session.add_graph(book(1), [], loaded_graphs=[loaded(1)])
    _, _, version = await session.get_graph(book(1))
    await session.replace_graph(book(1), [], version, loaded_graphs=[loaded(1)])


@pytest.mark.spec("rp-iri-policy", confidence="medium")
async def test_a_session_without_loaded_graphs_asks_the_registry_nothing(store):
    session = session_on(store)
    await session.add_graph(book(1), [])
    assert len(store.sent("query")) == 1, "only the confirming ASK for the version token"


# -- "a flat object" end to end -------------------------------------------------------------------


@pytest.mark.spec("rp-iri-policy", "Each kind of IRI follows its configured template")
async def test_a_loaded_graph_is_minted_flat_and_registered_by_the_next_commit(store):
    session = session_on(store)
    graph = await session.load_graph(book(1), TTL, rdf_format=RdfFormat.NTRIPLES)
    assert str(graph).startswith(f"{BASE}p4x8k2m/content/"), (
        "the loaded graph is minted flat under the tenant"
    )
    await session.add_graph(book(1), [], loaded_graphs=[graph])
    with pytest.raises(InvalidIri):
        await session.add_graph(book(2), [], loaded_graphs=[graph])


# -- "a body that names another aggregate's part" -------------------------------------------------


@pytest.fixture
def aggregates(store) -> Aggregates:
    return Aggregates(DOCUMENTS, TenancyDouble(lambda: session_on(store)), iris=IRIS)  # type: ignore[arg-type]


async def test_a_create_naming_a_part_is_refused_and_nothing_is_written(aggregates, store):
    with pytest.raises(InvalidBody, match="cannot name its parts"):
        await create(aggregates, body({"id": f"{BASE}p4x8k2m/chapter/{9:013d}", "number": 1}))
    assert store.sent("update") == [], "nothing was written"


@pytest.mark.spec(
    "rp-iri-policy",
    "Only IRIs the policy would mint are accepted",
    "a body that names another aggregate's part",
)
async def test_a_replace_naming_a_part_of_another_aggregate_is_refused_and_nothing_is_written(
    aggregates, store
):
    first = await create(aggregates, body({"number": 1}))
    second = await create(aggregates, body({"number": 1}))
    foreign = next(
        iter(chapter_ids(await aggregates.read(TENANT, ADA, second, BOOK_CLASS, guard=None)))
    )
    updates = len(store.sent("update"))
    with pytest.raises(InvalidBody, match="is not a part of the aggregate"):
        await replace(aggregates, first, body({"id": foreign, "number": 1}))
    assert len(store.sent("update")) == updates, "nothing was written"


async def test_a_replace_naming_a_part_the_aggregate_already_stores_is_accepted(aggregates):
    iri = await create(aggregates, body({"number": 1}))
    (own,) = chapter_ids(await aggregates.read(TENANT, ADA, iri, BOOK_CLASS, guard=None))
    stored = await replace(aggregates, iri, body({"id": own, "number": 2}))
    assert chapter_ids(stored) == {own}, "the part keeps its IRI"


async def test_a_replace_may_add_a_part_without_naming_it(aggregates):
    iri = await create(aggregates, body({"number": 1}))
    (own,) = chapter_ids(await aggregates.read(TENANT, ADA, iri, BOOK_CLASS, guard=None))
    stored = await replace(aggregates, iri, body({"id": own, "number": 1}, {"number": 2}))
    assert len(chapter_ids(stored)) == 2, "the replace added a part, so two parts are stored"
    assert own in chapter_ids(stored), "the replace kept the part it already had"


# -- the part rule of the default policy stays nested ---------------------------------------------


async def test_the_default_policy_still_accepts_a_part_a_client_names_under_the_root():
    documents = Documents(VIEW, GENERATED)
    root = URIRef(
        "https://example.org/libraries/6f1c0c1e/books/00000000-0000-4000-8000-000000000001"
    )
    given = json.dumps(
        {
            "label": "Dune",
            "description": "A planet.",
            "chapters": [{"id": f"{root}/mine", "number": 1}],
        }
    ).encode()
    graph, named = await documents.parse(
        given, JSON, documents.aggregates["books"], str(root), creating=False, tenant=TENANT
    )
    assert (
        URIRef(f"{root}/mine"),
        RDF.type,
        URIRef("http://purl.org/ontology/bibo/Chapter"),
    ) in graph, "the part named by the client is stored under the root"
    assert named == set(), "the nested rule has nothing to track"


# -- PD-11: grant targets -------------------------------------------------------------------------


def rules() -> AccessRules:
    return AccessRules(load_role_definitions(ROLES), iris=IRIS)


@pytest.mark.spec("rp-iri-policy", "Ownership does not depend on IRI nesting", confidence="medium")
def test_a_grant_on_the_graph_of_a_flat_aggregate_validates():
    rules().validate_grants(
        GrantSet(grants=[direct(Action.MODIFY, str(graph_iri(book(1))), str(ADA.id))]), TENANT
    )


@pytest.mark.spec("rp-iri-policy", "Ownership does not depend on IRI nesting", confidence="medium")
@pytest.mark.parametrize(
    "target",
    [f"{TENANT}/graph", f"{BASE}p4x8k2m/chapter/{1:013d}/graph", f"{BASE}p4x8k2m/book/{1:013d}"],
    ids=["the tenant's own graph", "a part's graph", "a root that is not its graph"],
)
def test_a_grant_on_what_is_not_an_aggregate_graph_is_refused(target):
    with pytest.raises(InvalidGrant):
        rules().validate_grants(
            GrantSet(grants=[direct(Action.MODIFY, target, str(ADA.id))]), TENANT
        )


@pytest.mark.spec("rp-iri-policy", "Ownership does not depend on IRI nesting", confidence="medium")
def test_the_check_scopes_a_flat_aggregate_by_its_graph():
    graph = str(graph_iri(book(1)))
    access = held(direct(Action.READ, graph, str(ADA.id))).model_copy(update={"tenant": TENANT})
    rules().require(caller(principal=str(ADA.id)), access, book(1), Action.READ)
    with pytest.raises(NotFound):
        rules().require(caller(principal=str(ADA.id)), access, book(2), Action.READ)


# -- PD-12h: the aggregate IRI of a route ---------------------------------------------------------


@pytest.mark.spec("rp-iri-policy", "Each kind of IRI follows its configured template")
def test_the_aggregate_iri_of_a_route_is_the_policys_for_its_class_not_its_path(aggregates):
    """``books`` is the path, ``book`` the ``{type}`` the flat template writes."""
    assert aggregates.iri_of(TENANT, "books", f"{1:013d}") == book(1), (
        "the aggregate IRI of the route is the policy's IRI for the class"
    )
    assert f"/book/{1:013d}" in aggregates.iri_of(TENANT, "books", f"{1:013d}"), (
        "the aggregate IRI of the route carries the class segment, not the path"
    )


def test_the_aggregate_iri_of_a_route_for_an_id_the_policy_does_not_mint_is_not_found(aggregates):
    with pytest.raises(NotFound):
        aggregates.iri_of(TENANT, "books", "NOT-AN-ID")
