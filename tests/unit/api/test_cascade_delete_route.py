"""``DELETE …/{rp_path}/{id}?cascade=members`` deletes a collection with its members (spec: rp-service-api, PD-7).

The fixture is design.md's *Cascade* worked example: a shelf ``s`` naming the books ``b1`` and ``b2``;
a shelf ``s2`` naming the author ``a1``, while ``b9`` (outside ``s2``) is written by ``a1``. ``ada`` is the
tenant's librarian; ``bob`` holds the right to delete what a test grants him and nothing else. "Nothing
deleted" is read back from the store, graphs compared as graphs.
"""

import shutil
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest
from rdflib import Graph
from rdflib.compare import isomorphic

from rdf_persistence import GrantSet, UnitOfWork
from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import InUseProblem
from rdf_persistence.api.entrypoints.router import DocumentApi
from rdf_persistence.iris.domain.layout import graph_iri
from tests.events_follow import reshape_grants
from tests.fixtures.library.domain.generated.books import Author
from tests.scene import PROBLEMS, Scene
from tests.toy import TOY_SCHEMA, toy_mapper
from tests.toy_service import DUNE_BODY, ToyService, assert_problem, principal_of

SHELF_BODY = {"label": "Shelf", "description": "A shelf.", "member_class": "Book"}
AUTHOR_BODY = {"label": "Herbert", "description": "An author."}
AUTHOR_TAG = "      rp_path: authors\n"
BOOK_TAG = "      rp_path: books\n"


class Shelves:
    """The scene's tenant, and what a test adds to it."""

    def __init__(self, scene: Scene) -> None:
        self.scene = scene
        self.http = scene.http

    async def made(self, collection: str, body: dict) -> str:
        response = await self.http.post(
            f"{self.scene.tenant}/{collection}", json=body, headers=self.scene.headers("ada")
        )
        assert response.status_code == 201, response.text
        return str(response.json()["id"])

    async def book(self, **slots: str) -> str:
        return await self.made("books", {**DUNE_BODY, **slots})

    async def shelf(self, *members: str, member_class: str = "Book") -> str:
        return await self.made(
            "shelves", {**SHELF_BODY, "member_class": member_class, "has_part": list(members)}
        )

    def url(self, iri: str, collection: str = "shelves") -> str:
        return f"{self.scene.tenant}/{collection}/{iri.rsplit('/', 1)[1]}"

    async def version(self, iri: str, collection: str = "shelves") -> str:
        got = await self.http.get(self.url(iri, collection), headers=self.scene.headers("ada"))
        return got.headers["etag"]

    async def cascade(
        self,
        iri: str,
        *,
        who: str = "ada",
        query: str = "cascade=members",
        collection: str = "shelves",
        if_match: str | None = "current",
    ) -> httpx.Response:
        headers = self.scene.headers(who)
        if if_match is not None:
            headers["If-Match"] = (
                await self.version(iri, collection) if if_match == "current" else if_match
            )
        return await self.http.delete(f"{self.url(iri, collection)}?{query}", headers=headers)

    async def stored(self, *iris: str) -> dict[str, Graph]:
        """The graph of each of ``iris`` that is stored."""
        found: dict[str, Graph] = {}
        kit = self.scene.service.kit
        async with kit.session(self.scene.tenant_iri, principal_of("ada")) as session:
            for head in await session.heads(list(iris)):
                found[head.head_iri] = (await session.get_graph(head.head_iri))[0]
        return found

    async def grant_delete(self, who: str, *iris: str) -> None:
        def edit(held: GrantSet) -> GrantSet:
            grants = [
                Grant(assignee=principal_of(who), target=str(graph_iri(i)), action=Action.DELETE)
                for i in iris
            ]
            return GrantSet(grants=[*held.grants, *grants])

        await reshape_grants(self.scene, edit)


def same(before: dict[str, Graph], after: dict[str, Graph], message: str) -> None:
    assert before.keys() == after.keys(), f"{message}: the same aggregates are stored"
    assert all(isomorphic(before[iri], after[iri]) for iri in before), f"{message}: unchanged"


@pytest.fixture
async def shelves(scene: Scene) -> Shelves:
    return Shelves(scene)


# --- the scenarios of the requirement -----------------------------------------------------------
async def test_a_shelf_goes_with_its_books(shelves: Shelves) -> None:
    b1, b2 = await shelves.book(), await shelves.book()
    s = await shelves.shelf(b1, b2)

    answer = await shelves.cascade(s)

    assert answer.status_code == 204, answer.text
    assert await shelves.stored(s, b1, b2) == {}, "the shelf and both books are gone"


def in_use_naming(answer: httpx.Response, referrer: str) -> None:
    assert answer.status_code == 409, answer.text
    body = InUseProblem.model_validate(answer.json())
    assert body.type == f"{PROBLEMS}in-use", f"the problem type: {body.type}"
    assert [r.referrer for r in body.referrers or []] == [referrer], "the outside book is named"


async def test_a_member_in_use_refuses_the_whole_cascade(shelves: Shelves) -> None:
    a1 = await shelves.made("authors", AUTHOR_BODY)
    s2 = await shelves.shelf(a1, member_class="Author")
    b9 = await shelves.book(written_by=a1)
    before = await shelves.stored(s2, a1, b9)

    answer = await shelves.cascade(s2)

    in_use_naming(answer, b9)
    same(before, await shelves.stored(s2, a1, b9), "the refused cascade")


async def test_a_member_only_another_member_refers_to_goes_with_the_shelf(
    refusing: Shelves,
) -> None:
    b1 = await refusing.book()
    b2 = await refusing.book(sequel_of=b1)
    s = await refusing.shelf(b1, b2)

    answer = await refusing.cascade(s)

    assert answer.status_code == 204, answer.text
    assert await refusing.stored(s, b1, b2) == {}, (
        "the referrer is a member too: the shelf and both books go"
    )


async def test_a_member_the_caller_may_not_delete_refuses_the_cascade(shelves: Shelves) -> None:
    b1, b2 = await shelves.book(), await shelves.book()
    s = await shelves.shelf(b1, b2)
    await shelves.grant_delete("bob", s, b1)
    before = await shelves.stored(s, b1, b2)

    answer = await shelves.cascade(s, who="bob", if_match=await shelves.version(s))

    assert_problem(answer, 403, "forbidden")
    assert b2 not in answer.text, "the member is not named"
    same(before, await shelves.stored(s, b1, b2), "the refused cascade")


async def test_a_plain_delete_keeps_the_members(shelves: Shelves) -> None:
    b1 = await shelves.book()
    s = await shelves.shelf(b1)

    answer = await shelves.cascade(s, query="")

    assert answer.status_code == 204, answer.text
    assert list(await shelves.stored(s, b1)) == [b1], "only the shelf is gone"


# --- the 400 family, the preconditions ----------------------------------------------------------
@pytest.mark.parametrize(
    ("query", "collection", "if_match"),
    [
        pytest.param("cascade=all", "shelves", "current", id="unknown-value"),
        pytest.param("cascade=members&cascade=members", "shelves", "current", id="twice"),
        pytest.param("cascade=members", "books", "current", id="not-a-collection"),
        pytest.param("cascade=all", "shelves", None, id="refused-before-the-precondition"),
    ],
)
async def test_a_cascade_the_route_does_not_take_is_a_bad_query(
    shelves: Shelves, query: str, collection: str, if_match: str | None
) -> None:
    b1 = await shelves.book()
    s = await shelves.shelf(b1)
    target = b1 if collection == "books" else s
    before = await shelves.stored(s, b1)

    answer = await shelves.cascade(target, query=query, collection=collection, if_match=if_match)

    assert_problem(answer, 400, "bad-query")
    same(before, await shelves.stored(s, b1), "the refused request")


@pytest.mark.parametrize(
    ("if_match", "status", "slug"),
    [
        pytest.param(None, 428, "precondition-required", id="no-if-match"),
        pytest.param('"stale"', 409, "conflict", id="stale-if-match"),
    ],
)
async def test_the_cascade_needs_the_current_version(
    shelves: Shelves, if_match: str | None, status: int, slug: str
) -> None:
    b1 = await shelves.book()
    s = await shelves.shelf(b1)
    before = await shelves.stored(s, b1)

    answer = await shelves.cascade(s, if_match=if_match)

    assert_problem(answer, status, slug)
    same(before, await shelves.stored(s, b1), "the refused cascade")


# --- a member the service writes (DEC-13) -------------------------------------------------------
def library_with(tmp_path_factory: pytest.TempPathFactory, tag: str, annotation: str) -> Path:
    """The toy library with ``annotation`` added under the line ``tag`` of ``books.yaml`` (the generated classes are the same)."""
    project = tmp_path_factory.mktemp("cascade") / "library"
    ignored = shutil.ignore_patterns("generated", "web", "golden", "__pycache__", "pyproject.toml")
    shutil.copytree(TOY_SCHEMA.parent, project, ignore=ignored)
    books = (project / "books.yaml").read_text()
    assert tag in books, "the fixture still names the class's path"
    (project / "books.yaml").write_text(books.replace(tag, f"{tag}{annotation}"))
    return project / "library.yaml"


@pytest.fixture(scope="module")
def authors_by_service(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """``Author`` is annotated ``rp_writes: service``."""
    return library_with(tmp_path_factory, AUTHOR_TAG, "      rp_writes: service\n")


@pytest.fixture(scope="module")
def books_that_refuse(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """``Book`` is annotated ``rp_on_referenced_delete: refuse``."""
    return library_with(tmp_path_factory, BOOK_TAG, "      rp_on_referenced_delete: refuse\n")


@asynccontextmanager
async def served(schema: Path) -> AsyncIterator[Shelves]:
    toy = ToyService(schema=schema)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield Shelves(await Scene.set_up(toy, http))


@pytest.fixture
async def written(authors_by_service: Path) -> AsyncIterator[Shelves]:
    async with served(authors_by_service) as shelves:
        yield shelves


@pytest.fixture
async def refusing(books_that_refuse: Path) -> AsyncIterator[Shelves]:
    async with served(books_that_refuse) as shelves:
        yield shelves


async def stored_author(shelves: Shelves) -> str:
    """An author, written the way the consumer writes it: through a session."""
    kit, tenant = shelves.scene.service.kit, shelves.scene.tenant_iri
    iri = str(kit.iris.mint_aggregate(tenant, "author", "authors"))
    async with kit.session(tenant, principal_of("ada")) as session:
        work = UnitOfWork(session, toy_mapper())
        work.add(Author.model_validate({**AUTHOR_BODY, "id": iri}))
        await work.commit()
    return iri


async def test_a_member_the_service_writes_refuses_the_cascade(written: Shelves) -> None:
    a1 = await stored_author(written)
    s = await written.shelf(a1, member_class="Author")
    before = await written.stored(s, a1)

    answer = await written.cascade(s)

    assert_problem(answer, 400, "bad-query")
    assert "Author" in answer.json()["detail"], "the problem names the class"
    same(before, await written.stored(s, a1), "the refused cascade")


async def test_members_the_clients_write_go_in_a_schema_that_has_a_service_class(
    written: Shelves,
) -> None:
    b1, b2 = await written.book(), await written.book()
    s = await written.shelf(b1, b2)

    answer = await written.cascade(s)

    assert answer.status_code == 204, answer.text
    assert await written.stored(s, b1, b2) == {}, "the shelf and its books are gone"


# --- the tenant root's DocumentApi keeps its routes ---------------------------------------------
async def test_the_tenant_root_api_built_without_cascades_still_serves(scene: Scene) -> None:
    kit = scene.service.kit
    assert DocumentApi(kit, kit.documents.tenant_root, cascades=False), "the default is no cascades"

    root = await scene.http.get(scene.tenant, headers=scene.headers("ada"))

    assert root.status_code == 200, root.text
