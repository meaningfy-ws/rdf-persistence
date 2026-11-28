"""The router serves a collection's members (spec: rp-service-api, PD-3, PD-6).

The route is the real one (task 1.4); only ``members-dropping`` is this file's own wiring. The fixture
is the worked example of design.md: nesting shelves ``root`` holds ``b1`` and ``mid``, ``mid`` holds
``b2``, ``b3`` and ``leaf``, ``leaf`` holds ``b4`` and ``b5``; ``b6`` was named in ``root`` and deleted.
``ada`` reads everything; ``rita`` (the reader) stands for Bob and is prohibited from reading what a test
says.
"""

import copy
import shutil
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import APIRouter, Depends, Request, Response

from rdf_persistence.access.domain.generated.rp_access import Action, Prohibition
from rdf_persistence.access.services.generated.rp_access_services import VerifiedCaller
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import Authorised, MemberPage
from rdf_persistence.api.entrypoints.router import DocumentApi
from rdf_persistence.core.domain.exceptions import NotFound
from tests.scene import Scene, everyone_has_a_role
from tests.toy import TOY_SCHEMA, graph_of
from tests.toy_service import DUNE_BODY, ToyService, assert_problem, principal_of

SHELF = {"label": "Shelf", "description": "A shelf.", "member_class": "Book", "nests": True}
MEMBERS = "members"
DROPPING = "members-dropping"


@dataclass
class Library:
    scene: Scene
    iris: dict[str, str]

    def url(self, name: str, query: str = "", suffix: str = MEMBERS) -> str:
        shelf = self.iris[name]
        return f"{self.scene.tenant}/shelves/{shelf.rsplit('/', 1)[1]}/{suffix}?{query}"

    async def read(
        self, name: str, query: str = "", who: str = "ada", suffix: str = MEMBERS, **headers: str
    ) -> httpx.Response:
        return await self.scene.http.get(
            self.url(name, query, suffix), headers={**self.scene.headers(who), **headers}
        )

    async def page(self, name: str, query: str = "", who: str = "ada") -> MemberPage:
        response = await self.read(name, query, who)
        assert response.status_code == 200, response.text
        return MemberPage.model_validate(response.json())

    async def hide(self, *names: str) -> None:
        """Make rita a reader of the tenant who is prohibited from reading each of ``names``."""
        await everyone_has_a_role(
            self.scene,
            *(
                Prohibition(
                    assignee=principal_of("rita"),
                    target=graph_of(self.iris[name]),
                    action=Action.READ,
                )
                for name in names
            ),
        )

    def ordered(self, *names: str) -> list[str]:
        """``names`` in the order of their IRIs, the order a page lists them in (the IRIs are random)."""
        return sorted(names, key=lambda name: self.iris[name])

    def named(self, page: MemberPage) -> list[str]:
        by_iri = {iri: name for name, iri in self.iris.items()}
        return [by_iri[item["id"]] for item in page.items]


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


class DroppingSession:
    """The session of the kit, but ``b2`` is gone when its graph is read (deleted since the heads)."""

    def __init__(self, real, dropped: str) -> None:
        self._real, self._dropped = real, dropped

    async def get_graph(self, iri: str):
        if iri == self._dropped:
            raise NotFound(f"no graph {iri}")
        return await self._real.get_graph(iri)

    def __getattr__(self, name: str):
        return getattr(self._real, name)


@pytest.fixture
async def library(scene: Scene, service: ToyService) -> Library:
    http, headers = scene.http, scene.headers("ada")

    async def post(path: str, body: dict) -> str:
        made = await http.post(f"{scene.tenant}/{path}", json=body, headers=headers)
        assert made.status_code == 201, made.text
        return made.json()["id"]

    iris: dict[str, str] = {}
    for name in ("b1", "b2", "b3", "b4", "b5", "b6"):
        iris[name] = await post("books", {**DUNE_BODY, "label": name})
    iris["leaf"] = await post("shelves", {**SHELF, "has_part": [iris["b4"], iris["b5"]]})
    iris["mid"] = await post(
        "shelves", {**SHELF, "has_part": [iris["b2"], iris["b3"], iris["leaf"]]}
    )
    iris["root"] = await post(
        "shelves", {**SHELF, "has_part": [iris["b1"], iris["b6"], iris["mid"]]}
    )
    gone = iris["b6"].rsplit("/", 1)[1]
    book = await http.get(f"{scene.tenant}/books/{gone}", headers=headers)
    deleted = await http.delete(
        f"{scene.tenant}/books/{gone}", headers={**headers, "If-Match": book.headers["etag"]}
    )
    assert deleted.status_code == 204, deleted.text

    dropping = copy.copy(service.kit)  # X3: a member deleted between the heads and its graph

    @asynccontextmanager
    async def session(tenant: str, principal: str) -> AsyncIterator[DroppingSession]:
        async with service.kit.session(tenant, principal) as real:
            yield DroppingSession(real, iris["b2"])

    dropping.session = session  # type: ignore[method-assign]
    add_members_route(service, dropping, DROPPING)
    return Library(scene, iris)


async def test_a_shelfs_own_members(library: Library) -> None:
    page = await library.page("root")
    assert library.named(page) == library.ordered("b1", "mid"), "the book and the sub-shelf, by IRI"
    assert (page.total, page.hidden_count) == (2, 0), "the counts"
    assert (page.limit, page.offset) == (50, 0), "the default paging"
    types = [item["type"] for item in page.items]
    assert sorted(types) == ["Book", "Shelf"], "each item is a document of its own class"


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
    body = {"label": "A", "description": "A.", "member_class": "Shelf"}
    a = (await scene.http.post(f"{scene.tenant}/shelves", json=body, headers=headers)).json()
    b_body = {**body, "label": "B", "has_part": [a["id"]]}
    b = (await scene.http.post(f"{scene.tenant}/shelves", json=b_body, headers=headers)).json()
    url = f"{scene.tenant}/shelves/{a['id'].rsplit('/', 1)[1]}"
    put = await scene.http.put(
        url,
        json={**a, "has_part": [b["id"]]},
        headers={
            **headers,
            "If-Match": (await scene.http.get(url, headers=headers)).headers["etag"],
        },
    )
    assert put.status_code == 200, put.text
    library.iris.update({"A": a["id"], "B": b["id"]})

    response = await library.read("A", "deep=true")

    assert response.status_code == 200, response.text
    assert sorted(library.named(MemberPage.model_validate(response.json()))) == ["A", "B"], (
        "each is listed once"
    )


async def test_a_deleted_member(library: Library) -> None:
    page = await library.page("root")
    assert "b6" not in library.named(page), "the deleted book is not listed"
    assert (page.total, page.hidden_count) == (2, 0), "it is not counted either"


async def test_a_member_deleted_between_the_heads_and_its_graph_is_skipped(
    library: Library,
) -> None:
    response = await library.read("root", "deep=true", suffix=DROPPING)
    assert response.status_code == 200, response.text
    page = MemberPage.model_validate(response.json())
    assert library.named(page) == library.ordered("b1", "b3", "b4", "b5"), "b2 is skipped"
    assert page.total == 5, "the total is the one the heads gave"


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

BOOK_COLLECTION_TAG = "      rp_path: book-collections\n"


@pytest.fixture(scope="module")
def service_written_schema(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The toy library whose ``BookCollection`` is annotated ``rp_writes: service`` (the generated classes are the same)."""
    project = tmp_path_factory.mktemp("written") / "library"
    ignored = shutil.ignore_patterns("generated", "web", "golden", "__pycache__", "pyproject.toml")
    shutil.copytree(TOY_SCHEMA.parent, project, ignore=ignored)
    books = (project / "books.yaml").read_text()
    assert BOOK_COLLECTION_TAG in books, "the fixture still names the book collections' path"
    (project / "books.yaml").write_text(
        books.replace(BOOK_COLLECTION_TAG, f"{BOOK_COLLECTION_TAG}      rp_writes: service\n")
    )
    return project / "library.yaml"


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
        "/libraries/{t}/book-collections/{aggregate_id}/members",
    }, "the collection classes have it, the books and the rest do not"


async def test_a_book_collection_answers_its_members(scene: Scene) -> None:
    headers = scene.headers("ada")
    book = await scene.http.post(f"{scene.tenant}/books", json=DUNE_BODY, headers=headers)
    body = {
        "label": "Collection",
        "description": "A collection.",
        "member_class": "Book",
        "has_part": [book.json()["id"]],
    }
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
    service_written_schema: Path,
) -> None:
    paths = ToyService(schema=service_written_schema).app.openapi()["paths"]
    members = "/libraries/{t}/book-collections/{aggregate_id}/members"
    assert members in members_paths(paths), "a service-written collection has the route (DEC-4)"
    assert set(paths["/libraries/{t}/book-collections"]) == {"get"}, (
        "its generic writes are not served"
    )
