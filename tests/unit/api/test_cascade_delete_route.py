"""``DELETE …/{rp_path}/{id}?cascade=members`` deletes a collection with its members (spec: rp-service-api, PD-7).

The fixture is design.md's *Cascade* worked example: a shelf ``s`` naming the books ``b1`` and ``b2``;
a shelf ``s2`` naming the author ``a1``, while ``b9`` (outside ``s2``) is written by ``a1``. ``ada`` is the
tenant's librarian; ``bob`` holds the right to delete what a test grants him and nothing else. "Nothing
deleted" is read back from the store, graphs compared as graphs.
"""

from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest

from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.document_api import DocumentApi
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import InUseProblem
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings
from rdf_persistence.core.domain.exceptions import BadQuery, Forbidden
from rdf_persistence.iris.services.generated.rp_iris_services import IriPolicy
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from tests.scene import Scene
from tests.toy_service import ToyService, assert_problem
from tests.unit.api.cascade_shelves import (
    AUTHOR_BODY,
    Shelves,
    authors_by_service_schema,
    books_that_refuse_schema,
    same,
    served,
    stored_author,
)
from tests.unit.collaboration.collaboration_data import HEADS

pytestmark = pytest.mark.spec(
    "rp-service-api", "A collection is deleted with its members on request", confidence="medium"
)


@pytest.fixture
async def shelves(scene: Scene) -> Shelves:
    return Shelves(scene)


# --- the scenarios of the requirement -----------------------------------------------------------
@pytest.mark.spec(
    "rp-service-api",
    "A collection is deleted with its members on request",
    "a shelf goes with its books",
)
async def test_a_shelf_goes_with_its_books(shelves: Shelves) -> None:
    b1, b2 = await shelves.book(), await shelves.book()
    s = await shelves.shelf(b1, b2)

    answer = await shelves.cascade(s)

    assert answer.status_code == 204, answer.text
    assert await shelves.stored(s, b1, b2) == {}, "the shelf and both books are gone"


def in_use_naming(answer: httpx.Response, referrer: str) -> None:
    body = assert_problem(answer, 409, "in-use", model=InUseProblem)
    assert isinstance(body, InUseProblem), "the body is an in-use problem"
    assert [r.referrer for r in body.referrers or []] == [referrer], "the outside book is named"


@pytest.mark.spec(
    "rp-service-api",
    "A collection is deleted with its members on request",
    "a member in use refuses the whole cascade",
)
async def test_a_member_in_use_refuses_the_whole_cascade(shelves: Shelves) -> None:
    a1 = await shelves.made("authors", AUTHOR_BODY)
    s2 = await shelves.shelf(a1, member_class="Author")
    b9 = await shelves.book(written_by=a1)
    before = await shelves.stored(s2, a1, b9)

    answer = await shelves.cascade(s2)

    in_use_naming(answer, b9)
    same(before, await shelves.stored(s2, a1, b9), "the refused cascade")


@pytest.mark.spec("rp-service-api", "A collection is deleted with its members on request")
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


@pytest.mark.spec(
    "rp-service-api",
    "A collection is deleted with its members on request",
    "a member the caller may not delete",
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


@pytest.mark.spec(
    "rp-service-api",
    "A collection is deleted with its members on request",
    "a plain delete keeps the members",
)
async def test_a_plain_delete_keeps_the_members(shelves: Shelves) -> None:
    b1 = await shelves.book()
    s = await shelves.shelf(b1)

    answer = await shelves.cascade(s, query="")

    assert answer.status_code == 204, answer.text
    assert list(await shelves.stored(s, b1)) == [b1], "only the shelf is gone"


# --- the 400 family, the preconditions ----------------------------------------------------------
@pytest.mark.spec(
    "rp-service-api", "A collection is deleted with its members on request", "an unknown cascade"
)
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


@pytest.mark.spec("rp-service-api", "A collection is deleted with its members on request")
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


async def test_a_member_shelf_goes_and_its_own_members_stay(shelves: Shelves) -> None:
    """probe of PD-7 (not deep): a member that is itself a collection."""
    b1 = await shelves.book()
    inner = await shelves.shelf(b1)
    outer = await shelves.shelf(inner, member_class="Shelf")

    answer = await shelves.cascade(outer)

    assert answer.status_code == 204, answer.text
    assert list(await shelves.stored(outer, inner, b1)) == [b1], "only the grandchild stays"


@pytest.mark.parametrize(
    ("who", "status", "slug"),
    [
        pytest.param("omar", 404, "not-found", id="sees-nothing"),
        pytest.param("rita", 403, "forbidden", id="may-see-not-delete"),
    ],
)
async def test_the_404_and_403_split_on_the_collection(
    shelves: Shelves, who: str, status: int, slug: str
) -> None:
    """probe of the matrix row 'Cascade: caller may not delete the collection'."""
    b1 = await shelves.book()
    s = await shelves.shelf(b1)
    before = await shelves.stored(s, b1)

    answer = await shelves.cascade(s, who=who)

    assert_problem(answer, status, slug)
    assert b1 not in answer.text, "no member is named"
    same(before, await shelves.stored(s, b1), "the refused cascade")


@pytest.fixture
async def small_commits() -> AsyncIterator[Shelves]:
    """A service whose commits hold at most three roots."""
    toy = ToyService(toolkit=ToolkitSettings(limits=LimitSettings(max_roots=3)))
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield Shelves(await Scene.set_up(toy, http))


@pytest.mark.parametrize(
    ("members", "status"),
    [
        pytest.param(2, 204, id="at-the-limit"),
        pytest.param(3, 413, id="one-over"),
    ],
)
async def test_more_roots_than_max_roots_delete_nothing(
    small_commits: Shelves, members: int, status: int
) -> None:
    """probe of the matrix row 'Cascade: more members than max_roots' (the shelf is a root too)."""
    books = [await small_commits.book() for _ in range(members)]
    s = await small_commits.shelf(*books)
    before = await small_commits.stored(s, *books)

    answer = await small_commits.cascade(s)

    assert answer.status_code == status, answer.text
    if status == 413:
        same(before, await small_commits.stored(s, *books), "the refused cascade")
    else:
        assert await small_commits.stored(s, *books) == {}, "all went"


@pytest.mark.parametrize(
    "iri_policy",
    [
        pytest.param(None, id="the-path-is-in-the-iri"),
        pytest.param(IriPolicy(aggregate_template="{tenant}/{id}"), id="the-iri-names-no-class"),
    ],
)
async def test_a_cascade_on_the_id_of_another_class_is_not_found_and_deletes_nothing(
    iri_policy: IriPolicy | None,
) -> None:
    """D-10: a book's id under ``shelves`` is not found, whether the IRI holds the path or not."""
    toy = ToyService(iri_policy=iri_policy)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        shelves = Shelves(await Scene.set_up(toy, http))
        b1 = await shelves.book()
        s = await shelves.shelf(b1)
        before = await shelves.stored(s, b1)

        answer = await shelves.cascade(b1, collection="shelves", if_match='"any"')

        assert_problem(answer, 404, "not-found")
        same(before, await shelves.stored(s, b1), "the refused cascade")


# --- a member the service writes (DEC-13) -------------------------------------------------------
@pytest.fixture(scope="module")
def authors_by_service(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return authors_by_service_schema(tmp_path_factory)


@pytest.fixture(scope="module")
def books_that_refuse(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return books_that_refuse_schema(tmp_path_factory)


@pytest.fixture
async def written(authors_by_service: Path) -> AsyncIterator[Shelves]:
    async with served(authors_by_service) as shelves:
        yield shelves


@pytest.fixture
async def refusing(books_that_refuse: Path) -> AsyncIterator[Shelves]:
    async with served(books_that_refuse) as shelves:
        yield shelves


@pytest.mark.spec(
    "rp-service-api",
    "A collection is deleted with its members on request",
    "a member the service writes",
)
async def test_a_member_the_service_writes_refuses_the_cascade(written: Shelves) -> None:
    a1 = await stored_author(written)
    s = await written.shelf(a1, member_class="Author")
    before = await written.stored(s, a1)

    answer = await written.cascade(s)

    assert_problem(answer, 400, "bad-query")
    assert "Author" in answer.json()["detail"], "the problem names the class"
    same(before, await written.stored(s, a1), "the refused cascade")


async def python_cascade(shelves: Shelves, shelf: str, who: str) -> None:
    """The cascade as a Python caller runs it: through ``kit.collaboration``, not the route."""
    kit, scene = shelves.scene.service.kit, shelves.scene
    checked = await kit.require_aggregate(
        scene.headers(who)["Authorization"],
        scene.tenant.rsplit("/", 1)[1],
        "shelves",
        shelf.rsplit("/", 1)[1],
        Action.DELETE,
    )
    async with kit.collaboration(checked) as collaboration:
        version = (await collaboration.session.get_graph(shelf))[2]
        await collaboration.delete_cascade(shelf, version)


@pytest.mark.spec(
    "rp-reference-collections",
    "Deleting a collection keeps its members unless a cascade is asked for",
    "a cascade over a member the service writes, called from code",
)
@pytest.mark.parametrize(
    ("who", "refusal"),
    [
        pytest.param("ada", BadQuery, id="service-written-member"),
        pytest.param("bob", Forbidden, id="member-the-caller-may-not-delete-comes-first"),
    ],
)
async def test_a_python_cascade_over_a_service_written_member_is_refused_by_the_cascade(
    written: Shelves, who: str, refusal: type[Exception]
) -> None:
    """T5, D-3: the refusal is the cascade's, whoever calls it."""
    a1 = await stored_author(written)
    s = await written.shelf(a1, member_class="Author")
    await written.grant_delete("bob", s)
    before = await written.stored(s, a1)

    with pytest.raises(refusal) as refused:
        await python_cascade(written, s, who)

    if refusal is BadQuery:
        assert "Author" in str(refused.value), "the refusal names the class"
    same(before, await written.stored(s, a1), "the refused cascade")


@pytest.mark.spec(
    "rp-service-api",
    "A collection is deleted with its members on request",
    "more members than a commit holds, all of them service-written",
)
async def test_an_oversized_cascade_of_service_written_members_is_413_and_reads_no_head(
    authors_by_service: Path,
) -> None:
    """T6, D-3: the room check comes before the service-written check, which needs the heads."""
    toolkit = ToolkitSettings(limits=LimitSettings(max_roots=3))
    async with served(authors_by_service, toolkit=toolkit) as shelves:
        authors = [await stored_author(shelves) for _ in range(4)]
        s = await shelves.shelf(*authors, member_class="Author")
        before = await shelves.stored(s, *authors)
        if_match = await shelves.version(s)
        store = shelves.scene.service.store

        def member_heads() -> (
            int
        ):  # the route reads the shelf's own head; a member's is the cascade's
            return len([q for q in store.sent("query") if HEADS in q and authors[0] in q])

        heads_before = member_heads()

        answer = await shelves.cascade(s, if_match=if_match)

        heads_after = member_heads()

        assert_problem(answer, 413, "payload-too-large")
        assert heads_after == heads_before, "the request read no member's head"
        same(before, await shelves.stored(s, *authors), "the refused cascade")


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
