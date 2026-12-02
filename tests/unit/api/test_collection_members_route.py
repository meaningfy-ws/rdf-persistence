"""The router serves a collection's members (spec: rp-service-api, PD-3, PD-6).

The route is the real one (task 1.4); only ``members-dropping`` is this file's own wiring. The fixture
is the worked example of design.md: nesting shelves ``root`` holds ``b1`` and ``mid``, ``mid`` holds
``b2``, ``b3`` and ``leaf``, ``leaf`` holds ``b4`` and ``b5``; ``b6`` was named in ``root`` and deleted.
``ada`` reads everything; ``rita`` (the reader) stands for Bob and is prohibited from reading what a test
says.
"""

import copy
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest
from fastapi import APIRouter, Depends, Request, Response

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    Grant,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.services.access import load_role_definitions
from rdf_persistence.access.services.generated.rp_access_services import VerifiedCaller
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import Authorised, MemberPage
from rdf_persistence.api.entrypoints.router import DocumentApi
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.testkit import fake_session
from tests.fixtures.library.domain.generated.books import BookCollection
from tests.scene import Scene, ada_and_mia_are_members, use_roles
from tests.toy import ROLES, dune
from tests.toy_service import (
    DUNE_BODY,
    ToyService,
    assert_problem,
    body_of,
    dune_book,
    nesting_shelf,
    principal_of,
)
from tests.unit.api.collection_members_library import (  # noqa: F401  (fixture)
    MEMBERS,
    Library,
    build_library,
    service_written_schema,
)
from tests.unit.collaboration.collaboration_data import cascade_put

DROPPING = "members-dropping"


def add_members_route(service: ToyService, kit, suffix: str) -> None:
    """``GET …/shelves/{id}/<suffix>`` over a kit whose session drops a member (the real route is on ``members``)."""
    api = DocumentApi(kit, kit.documents.aggregates["shelves"])
    as_caller = Depends(kit.gate.caller)
    may_read = Depends(kit.gate.aggregate("shelves", Action.READ))

    async def members(
        request: Request,
        caller: VerifiedCaller = as_caller,
        checked: Authorised = may_read,
    ) -> Response:
        return await api.members(request, caller, checked)

    router = APIRouter()
    router.add_api_route(
        f"/{kit.settings.tenant_segment}/{{t}}/shelves/{{aggregate_id}}/{suffix}",
        members,
        methods=["GET"],
    )
    service.app.include_router(router)


class DroppingCatalogue:
    """The session's Catalogue, but ``dropped`` is gone from its answer (deleted since the heads were read)."""

    def __init__(self, real, dropped: str) -> None:
        self._real, self._dropped = real, dropped

    async def page(self, plan):
        page = await self._real.page(plan)
        page.items[:] = [(root, graph) for root, graph in page.items if str(root) != self._dropped]
        return page

    def __getattr__(self, name: str):
        return getattr(self._real, name)


class DroppingSession:
    """The session of the kit, but ``b2`` is gone when the page's graphs are read (deleted since the heads)."""

    def __init__(self, real, dropped: str) -> None:
        self._real, self._dropped = real, dropped

    @property
    def catalogue(self) -> DroppingCatalogue:
        return DroppingCatalogue(self._real.catalogue, self._dropped)

    def __getattr__(self, name: str):
        return getattr(self._real, name)


@pytest.fixture
async def library(scene: Scene, service: ToyService) -> Library:
    made = await build_library(scene)
    iris = made.iris
    dropping = copy.copy(service.kit)  # X3: a member deleted between the heads and its graph

    @asynccontextmanager
    async def session(tenant: str, principal: str) -> AsyncIterator[DroppingSession]:
        async with service.kit.session(tenant, principal) as real:
            yield DroppingSession(real, iris["b2"])

    dropping.session = session  # type: ignore[method-assign]
    add_members_route(service, dropping, DROPPING)
    return made


async def test_a_shelfs_own_members(library: Library) -> None:
    iris = library.iris
    iris["p1"] = await library.make("books", body_of(dune_book("p1")))
    iris["p2"] = await library.make("books", body_of(dune_book("p2")))
    iris["sub"] = await library.make("shelves", body_of(nesting_shelf("sub")))
    iris["own"] = await library.make(
        "shelves", body_of(nesting_shelf("own", [iris["p1"], iris["p2"], iris["sub"]]))
    )
    page = await library.page("own")
    assert library.named(page) == library.ordered("p1", "p2", "sub"), (
        "the two books and the sub-shelf, by IRI"
    )
    by_iri = {iri: name for name, iri in iris.items()}
    types = {by_iri[item["id"]]: item["type"] for item in page.items}
    assert types == {"p1": "Book", "p2": "Book", "sub": "Shelf"}, (
        "each item is a document of its own class"
    )
    assert (page.total, page.hidden_count) == (3, 0), "the counts"


async def test_a_deep_read_of_three_levels(library: Library) -> None:
    page = await library.page("root", "deep=true")
    assert library.named(page) == library.ordered("b1", "b2", "b3", "b4", "b5"), (
        "books of every level, no shelf"
    )
    assert page.total == 5, "the total"


@pytest.mark.parametrize(
    ("hidden", "listed", "label"),
    [
        pytest.param("b3", ["b1", "b2", "b4", "b5"], "b3", id="a-hidden-member"),
        pytest.param("leaf", ["b1", "b2", "b3"], "leaf", id="a-hidden-level"),
    ],
)
async def test_what_the_reader_may_not_read_is_counted_never_shown(
    library: Library, hidden: str, listed: list[str], label: str
) -> None:
    await library.hide(hidden)
    response = await library.read("root", "deep=true", who="rita")
    assert response.status_code == 200, response.text
    page = MemberPage.model_validate(response.json())
    assert library.named(page) == library.ordered(*listed), "only what the reader may read"
    assert page.hidden_count == 1, "the hidden one is counted"
    assert library.iris[label] not in response.text, "its IRI is nowhere in the answer"


async def test_paging_after_the_walk(library: Library) -> None:
    await library.hide("b3")
    first = await library.page("root", "deep=true&limit=2", who="rita")
    second = await library.page("root", "deep=true&limit=2&offset=2", who="rita")
    everyone = library.ordered("b1", "b2", "b4", "b5")
    assert library.named(first) == everyone[:2], "the first page"
    assert library.named(second) == everyone[2:], "the second page"
    assert [(p.total, p.hidden_count) for p in (first, second)] == [(4, 1)] * 2, (
        "the counts are those of the whole walk on every page"
    )


async def test_a_page_past_the_end_is_empty_with_the_same_total(library: Library) -> None:
    page = await library.page("root", "deep=true&offset=50")
    assert (page.items, page.total, page.offset) == ([], 5, 50), "no items, the same total"


async def test_a_collection_of_collections_in_a_cycle(library: Library, scene: Scene) -> None:
    headers = scene.headers("ada")
    a = await library.make(
        "shelves", body_of(nesting_shelf("A", member_class="Shelf", nests=False))
    )
    b = await library.make(
        "shelves", body_of(nesting_shelf("B", [a], member_class="Shelf", nests=False))
    )
    url = f"{scene.tenant}/shelves/{a.rsplit('/', 1)[1]}"
    put = await scene.http.put(
        url,
        json=body_of(nesting_shelf("A", [b], member_class="Shelf", nests=False)),
        headers={
            **headers,
            "If-Match": (await scene.http.get(url, headers=headers)).headers["etag"],
        },
    )
    assert put.status_code == 200, put.text
    library.iris.update({"A": a, "B": b})

    response = await library.read("A", "deep=true")

    assert response.status_code == 200, response.text
    assert sorted(library.named(MemberPage.model_validate(response.json()))) == ["A", "B"], (
        "each is listed once"
    )


async def test_a_deleted_member(library: Library, scene: Scene) -> None:
    iris = library.iris
    iris["d1"] = await library.make("books", body_of(dune_book("d1")))
    iris["d2"] = await library.make("books", body_of(dune_book("d2")))
    iris["kept"] = await library.make(
        "shelves", body_of(nesting_shelf("kept", [iris["d1"], iris["d2"]]))
    )
    headers = scene.headers("ada")
    gone = iris["d2"].rsplit("/", 1)[1]
    book = await scene.http.get(f"{scene.tenant}/books/{gone}", headers=headers)
    deleted = await scene.http.delete(
        f"{scene.tenant}/books/{gone}", headers={**headers, "If-Match": book.headers["etag"]}
    )
    assert deleted.status_code == 204, deleted.text
    page = await library.page("kept")
    assert library.named(page) == ["d1"], "the page holds the first book only"
    assert (page.total, page.hidden_count) == (1, 0), "the deleted one is not counted either"


async def test_a_member_deleted_between_the_heads_and_its_graph_is_skipped(
    library: Library,
) -> None:
    response = await library.read("root", "deep=true", suffix=DROPPING)
    assert response.status_code == 200, response.text
    page = MemberPage.model_validate(response.json())
    assert library.named(page) == library.ordered("b1", "b3", "b4", "b5"), "b2 is skipped"
    assert page.total == 5, "the total is the one the heads gave"
    assert library.iris["b2"] not in response.text, "b2 is nowhere in the answer"


async def queries_of(library: Library, query: str) -> int:
    """The queries one members request sends to the store."""
    store = library.scene.service.store
    before = len(store.sent("query"))
    await library.page("root", query)
    return len(store.sent("query")) - before


async def test_a_members_page_sends_as_many_queries_for_one_item_as_for_five(
    library: Library,
) -> None:  # one query for the page's graphs (#493)
    one = await queries_of(library, "deep=true&limit=1")
    five = await queries_of(library, "deep=true&limit=5")
    assert one > 0, "the counter sees the request's own queries"
    assert five == one, "the walk's queries do not depend on the limit: no read per item"


async def test_a_page_past_the_end_reads_no_graphs(library: Library) -> None:
    five = await queries_of(library, "deep=true&limit=5")
    past = await queries_of(library, "deep=true&offset=50")
    assert past == five - 2, "an empty slice sends neither the roots query nor the graphs query"


async def test_each_member_item_is_the_document_its_read_answers(library: Library) -> None:
    headers = library.scene.headers("ada")
    page = await library.page("root", "deep=true")
    assert len(page.items) == 5, "the five books"
    for item in page.items:
        read = await library.scene.http.get(
            f"{library.scene.tenant}/books/{item['id'].rsplit('/', 1)[1]}", headers=headers
        )
        assert item == read.json(), f"{item['id']} is the document its own read answers"


async def test_two_members_sharing_a_subject_each_keep_it(
    library: Library,
) -> None:  # RISK-11, Q-26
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
    ) as session:  # the Session takes triples the HTTP write path would refuse
        await cascade_put(session, shared)
        await cascade_put(session, twin)
    library.iris.update({"s1": first, "s2": second})
    library.iris["twins"] = await library.make(
        "shelves", body_of(nesting_shelf("twins", [first, second]))
    )
    page = await library.page("twins")
    chapter = str(shared.chapters[0].id)
    assert library.named(page) == library.ordered("s1", "s2"), "both books are listed"
    for item in page.items:
        assert [c["id"] for c in item["chapters"]] == [chapter], (
            f"{item['id']} holds the chapter both books state"
        )


async def test_a_reader_granted_only_the_collection_and_members_gets_its_page(
    library: Library,
) -> None:
    scene = library.scene
    scene.access_etag = await ada_and_mia_are_members(scene)
    use_roles(
        scene,
        [
            *load_role_definitions(ROLES),
            RoleDefinition(role="reader", level=RoleLevel.AGGREGATE, actions=[Action.READ]),
        ],
    )
    held = ["own", "p1"]
    library.iris["p1"] = await library.make("books", body_of(dune_book("p1")))
    library.iris["own"] = await library.make(
        "shelves", body_of(nesting_shelf("own", [library.iris["p1"]]))
    )
    await scene.set_grants(
        GrantSet(
            grants=[
                Grant(assignee=principal_of("ada"), target=scene.tenant_iri, role="librarian"),
                *(
                    Grant(
                        assignee=principal_of("nina"),
                        target=str(graph_iri(library.iris[name])),
                        role="reader",
                    )
                    for name in held
                ),
            ]
        )
    )
    response = await library.read("own", who="nina")
    assert response.status_code == 200, response.text
    page = MemberPage.model_validate(response.json())
    assert library.named(page) == ["p1"], "the member, though nina holds no tenant read"


async def test_the_read_right_on_the_collection(library: Library) -> None:
    await library.hide("root")
    response = await library.read("root", who="rita")
    assert_problem(response, 403, "forbidden")


async def test_an_id_under_shelves_holding_a_book_is_not_found(library: Library) -> None:
    book = library.iris["b1"].rsplit("/", 1)[1]
    response = await library.scene.http.get(
        f"{library.scene.tenant}/shelves/{book}/{MEMBERS}", headers=library.scene.headers("ada")
    )
    assert_problem(response, 404, "not-found")


REFUSED_QUERIES = [
    pytest.param("deep=yes", id="deep-yes"),
    pytest.param("deep=true&deep=false", id="deep-twice"),
    pytest.param("limit=0", id="limit-zero"),
    pytest.param("label=Dune", id="filter"),
    pytest.param("absent=label", id="absent"),
    pytest.param("sort=label", id="sort"),
]


@pytest.mark.parametrize("query", REFUSED_QUERIES)
async def test_refused_queries(library: Library, query: str) -> None:
    response = await library.read("root", query)
    assert_problem(response, 400, "bad-query")


async def test_only_json_or_json_ld(library: Library) -> None:
    response = await library.read("root", Accept="text/turtle")
    assert_problem(response, 406, "not-acceptable")


# --- registration (PD-2): which classes get the route ---------------------------------------------


def members_paths(paths: dict[str, Any]) -> set[str]:
    return {
        path
        for path, operations in paths.items()
        if path.endswith("/members") and "get" in operations
    }


def test_the_route_is_registered_on_each_collection_class_and_on_no_other() -> None:
    paths = ToyService().app.openapi()["paths"]
    assert members_paths(paths) == {
        "/libraries/{t}/shelves/{aggregate_id}/members",
        "/libraries/{t}/study-shelves/{aggregate_id}/members",
        "/libraries/{t}/book-collections/{aggregate_id}/members",
    }, "the collection classes have it, the books and the rest do not"


async def test_a_book_collection_answers_its_members(scene: Scene) -> None:
    headers = scene.headers("ada")
    book = await scene.http.post(f"{scene.tenant}/books", json=DUNE_BODY, headers=headers)
    body = body_of(
        BookCollection.model_construct(
            label="Collection",
            description="A collection.",
            member_class="Book",
            has_part=[book.json()["id"]],
        )
    )
    made = await scene.http.post(f"{scene.tenant}/book-collections", json=body, headers=headers)
    assert made.status_code == 201, made.text
    path = f"{scene.tenant}/book-collections/{made.json()['id'].rsplit('/', 1)[1]}/members"
    response = await scene.http.get(path, headers=headers)
    assert response.status_code == 200, response.text
    assert MemberPage.model_validate(response.json()).total == 1, "the one book"


async def test_a_book_has_no_members_route(scene: Scene) -> None:
    headers = scene.headers("ada")
    book = await scene.http.post(f"{scene.tenant}/books", json=DUNE_BODY, headers=headers)
    path = f"{scene.tenant}/books/{book.json()['id'].rsplit('/', 1)[1]}/members"
    response = await scene.http.get(path, headers=headers)
    assert response.status_code == 404, "no route on a class that is no collection"


def test_a_collection_the_consumer_writes_has_the_route_and_no_writes(
    service_written_schema: Path,  # noqa: F811
) -> None:
    paths = ToyService(schema=service_written_schema).app.openapi()["paths"]
    members = "/libraries/{t}/book-collections/{aggregate_id}/members"
    assert members in members_paths(paths), "a service-written collection has the route (DEC-4)"
    assert set(paths["/libraries/{t}/book-collections"]) == {"get"}, (
        "its generic writes are not served"
    )
