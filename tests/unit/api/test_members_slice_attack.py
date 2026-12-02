"""Attack on the members page's slice read (task 2.8, D-21, RISK-11, Q-25), on the ``FakeStore``.

``members_plan`` is attacked at the Catalogue (a hidden member, a type the targets do not name, a head named
twice); the route is attacked end to end (a slice whose members are all hidden or all gone, the edges of the
paging, an item against its own read, a hidden member next to a member that shares its subject, an item of a
class the service does not serve). The route's own behaviour is in ``test_collection_members_route``, the
visibility boundary in ``test_collection_members_attack``.
"""

import copy
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from rdflib import RDF, Graph, URIRef

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import MemberPage
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON, JSON_LD
from rdf_persistence.persistence.services.catalogue import members_plan
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.testkit import fake_session
from tests.toy import book_iri, dune, graph_of, shelf, shelf_iri
from tests.toy_service import ToyService, body_of, dune_book, nesting_shelf
from tests.unit.api.collection_members_library import (  # noqa: F401  (fixture)
    Library,
    build_library,
    service_written_schema,
)
from tests.unit.api.test_collection_members_route import add_members_route
from tests.unit.collaboration.collaboration_data import cascade_put

WATCHED = "members-watched"


# the Catalogue under the members plan


@pytest.fixture
async def stored(toy_session: Session) -> Session:
    """Two books and a shelf, stored."""
    for n in (1, 2):
        await cascade_put(toy_session, dune(book_iri(n), chapters=1))
    await cascade_put(toy_session, shelf(shelf_iri(1)))
    return toy_session


async def roots_of(session: Session, plan) -> list[str]:
    return [str(root) for root, _ in (await session.catalogue.page(plan)).items]


@pytest.mark.parametrize(
    ("hidden", "listed"),
    [
        pytest.param([], [1, 2], id="nothing-hidden"),
        pytest.param([graph_of(book_iri(2))], [1], id="a-hidden-graph"),
        pytest.param([graph_of(book_iri(1)), graph_of(book_iri(2))], [], id="every-graph-hidden"),
    ],
)
async def test_the_plan_never_reads_a_graph_it_was_told_to_hide(
    stored: Session, hidden: list[str], listed: list[int]
) -> None:  # probe of Q-25: the plan's own filter, whatever the walk let through
    heads = await stored.heads([book_iri(1), book_iri(2)])
    assert await roots_of(stored, members_plan(heads, hidden)) == [book_iri(n) for n in listed], (
        "only the heads whose graph is not hidden"
    )


async def test_a_head_the_plans_types_do_not_name_is_not_read(
    stored: Session,
) -> None:  # probe of D-21's skip rule: an IRI of a type outside targets
    books = await stored.heads([book_iri(1), book_iri(2)])
    plan = members_plan(books, []).model_copy(
        update={"iris": [book_iri(1), shelf_iri(1)], "limit": 2}
    )
    assert await roots_of(stored, plan) == [book_iri(1)], "the shelf is not of a target type"


async def test_a_head_named_twice_is_read_once(
    stored: Session,
) -> None:  # probe of D-21's skip rule: duplicate IRIs in the heads
    first, second = await stored.heads([book_iri(1), book_iri(2)])
    page = await stored.catalogue.page(members_plan([first, first, second], []))
    assert sorted(str(root) for root, _ in page.items) == [book_iri(1), book_iri(2)], (
        "each root once, and the duplicate costs the second book no place in the page"
    )


# the route


class Watching:
    """The session's Catalogue, which keeps each plan it is given and drops the IRIs in ``gone`` from its answer."""

    def __init__(self, real, plans: list, gone: set[str]) -> None:
        self._real, self._plans, self._gone = real, plans, gone

    async def page(self, plan):
        self._plans.append(plan)
        page = await self._real.page(plan)
        page.items[:] = [(root, graph) for root, graph in page.items if str(root) not in self._gone]
        return page

    def __getattr__(self, name: str):
        return getattr(self._real, name)


class WatchedSession:
    def __init__(self, real, plans: list, gone: set[str]) -> None:
        self._real, self._plans, self._gone = real, plans, gone

    @property
    def catalogue(self) -> Watching:
        return Watching(self._real.catalogue, self._plans, self._gone)

    def __getattr__(self, name: str):
        return getattr(self._real, name)


class Watch:
    def __init__(self) -> None:
        self.plans: list = []
        self.gone: set[str] = set()


@pytest.fixture
def watch() -> Watch:
    return Watch()


@pytest.fixture
async def library(scene, service: ToyService, watch: Watch) -> Library:
    made = await build_library(scene)
    watched = copy.copy(service.kit)  # X3: a member deleted between the heads and its graph

    @asynccontextmanager
    async def session(tenant: str, principal: str) -> AsyncIterator[WatchedSession]:
        async with service.kit.session(tenant, principal) as real:
            yield WatchedSession(real, watch.plans, watch.gone)

    watched.session = session  # type: ignore[method-assign]
    add_members_route(service, watched, WATCHED)
    return made


async def shelf_of(library: Library, name: str, *members: str) -> None:
    library.iris[name] = await library.make(
        "shelves",
        body_of(nesting_shelf(name, [library.iris[m] for m in members])),
    )


async def books(library: Library, *names: str) -> None:
    for name in names:
        library.iris[name] = await library.make("books", body_of(dune_book(name)))


async def test_a_slice_every_member_of_which_is_gone_is_an_empty_page(
    library: Library, watch: Watch
) -> None:  # probe of D-21's skip rule
    await books(library, "p1", "p2")
    await shelf_of(library, "own", "p1", "p2")
    watch.gone.update({library.iris["p1"], library.iris["p2"]})
    response = await library.read("own", suffix=WATCHED)
    assert response.status_code == 200, response.text
    page = MemberPage.model_validate(response.json())
    assert (page.items, page.total, page.hidden_count) == ([], 2, 0), (
        "no item, the total the heads gave"
    )


async def test_a_slice_every_member_of_which_is_hidden_is_an_empty_page(
    library: Library, watch: Watch
) -> None:  # probe of Q-25
    await books(library, "p1", "p2")
    await shelf_of(library, "own", "p1", "p2")
    await library.hide("p1", "p2")
    response = await library.read("own", who="rita", suffix=WATCHED)
    assert response.status_code == 200, response.text
    page = MemberPage.model_validate(response.json())
    assert (page.items, page.total, page.hidden_count) == ([], 0, 2), "all counted, none shown"
    assert not watch.plans, "an empty slice reads nothing"
    assert library.iris["p1"] not in response.text, "no hidden IRI in the answer"


async def test_the_plan_carries_the_callers_hidden_graphs_and_only_the_slice(
    library: Library, watch: Watch
) -> None:  # probe of Q-25
    await library.hide("b3")
    response = await library.read("root", "deep=true&limit=2", who="rita", suffix=WATCHED)
    assert response.status_code == 200, response.text
    (plan,) = watch.plans
    assert plan.hidden_graphs == [graph_of(library.iris["b3"])], "rita's prohibition, as a graph"
    assert library.iris["b3"] not in plan.iris, "a hidden member is not asked for"
    assert len(plan.iris) == 2, "the slice only"
    assert plan.limit == len(plan.iris), "a limit that cannot cut a member of the slice"
    watch.plans.clear()
    await library.read("root", "deep=true&limit=2", suffix=WATCHED)
    assert watch.plans[0].hidden_graphs == [], "ada hides nothing"


@pytest.mark.parametrize(
    ("offset", "limit"),
    [
        pytest.param(0, 1, id="limit-one-first"),
        pytest.param(2, 1, id="limit-one-last"),
        pytest.param(3, 1, id="offset-at-the-end"),
        pytest.param(1, 50, id="limit-past-the-end"),
    ],
)
async def test_the_edges_of_paging(
    library: Library, offset: int, limit: int
) -> None:  # probe of D-21: the slice is cut from the heads, not by the catalogue
    await books(library, "p1", "p2")
    library.iris["sub"] = await library.make("shelves", body_of(nesting_shelf("sub")))
    await shelf_of(library, "own", "p1", "p2", "sub")
    response = await library.read("own", f"limit={limit}&offset={offset}")
    assert response.status_code == 200, response.text
    page = MemberPage.model_validate(response.json())
    assert library.named(page) == library.ordered("p1", "p2", "sub")[offset : offset + limit], (
        "the slice of the members in IRI order"
    )
    assert (page.total, page.offset) == (3, offset), "the walk's total on every page"


async def test_a_member_named_twice_is_listed_once(
    library: Library,
) -> None:  # probe of D-21's skip rule: duplicate IRIs
    await books(library, "p1")
    await shelf_of(library, "own", "p1", "p1")
    page = await library.page("own")
    assert library.named(page) == ["p1"], "one item"
    assert page.total == 1, "one member"


@pytest.mark.parametrize("accept", [JSON, JSON_LD])
async def test_a_shelf_item_is_the_document_its_read_answers(
    library: Library, accept: str
) -> None:  # probe of RISK-11: an item that is a collection, in each form
    response = await library.read("root", Accept=accept)
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    shelves = [item for item in items if item["id"] == library.iris["mid"]]
    assert len(shelves) == 1, "the sub-shelf is a member of root"
    read = await library.scene.http.get(
        f"{library.scene.tenant}/shelves/{library.iris['mid'].rsplit('/', 1)[1]}",
        headers={**library.scene.headers("ada"), "Accept": accept},
    )
    assert shelves[0] == read.json(), "the item is the document of the shelf's own read"


async def test_a_hidden_member_sharing_a_subject_with_a_listed_one_is_nowhere(
    library: Library,
) -> None:  # probe of RISK-11 and Q-25
    scene, kit = library.scene, library.scene.service.kit
    first, second = (
        str(kit.iris.mint_aggregate(scene.tenant_iri, "book", "books")) for _ in range(2)
    )
    shared = dune(first, chapters=1)
    twin = dune(second, chapters=1).model_copy(update={"chapters": shared.chapters})
    async with fake_session(
        scene.service.store,
        database=await kit.bucket_of(scene.tenant_iri),
        tenant_iri=scene.tenant_iri,
        principal=Principal(id="ada"),
        iris=kit.iris,
        guards=None,
    ) as session:
        await cascade_put(session, shared)
        await cascade_put(session, twin)
    library.iris.update({"s1": first, "s2": second})
    await shelf_of(library, "twins", "s1", "s2")
    await library.hide("s2")
    response = await library.read("twins", who="rita")
    assert response.status_code == 200, response.text
    page = MemberPage.model_validate(response.json())
    assert library.named(page) == ["s1"], "the listed twin only"
    assert [c["id"] for c in page.items[0]["chapters"]] == [str(shared.chapters[0].id)], (
        "it keeps the chapter both state"
    )
    assert second not in response.text, "the hidden twin's IRI is nowhere, though its subject is"
    assert (page.total, page.hidden_count) == (1, 1), "counted as before"


async def test_a_member_of_a_class_the_service_does_not_serve_is_not_dropped_silently(
    library: Library,
) -> None:  # probe of RISK-11: today an item of no served class is a 500 (StoredDataInvalid)
    scene, kit = library.scene, library.scene.service.kit
    odd = str(kit.iris.mint_aggregate(scene.tenant_iri, "book", "books"))
    graph = Graph()
    graph.add((URIRef(odd), RDF.type, URIRef("https://example.org/unserved/Thing")))
    async with fake_session(
        scene.service.store,
        database=await kit.bucket_of(scene.tenant_iri),
        tenant_iri=scene.tenant_iri,
        principal=Principal(id="ada"),
        iris=kit.iris,
        guards=None,
    ) as session:
        await session.add_graph(odd, graph)
        own = str(kit.iris.mint_aggregate(scene.tenant_iri, "shelf", "shelves"))
        await cascade_put(session, shelf(own).model_copy(update={"has_part": [odd]}))
    library.iris.update({"odd": odd, "own": own})  # the HTTP write path refuses such a member
    response = await library.read("own")
    assert response.status_code == 500, "the item reaches rendered_class, as before"
    assert response.json()["type"].endswith("/internal-error"), "the problem of a stored datum"
