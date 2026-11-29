"""``POST …/rp-transactions`` writes several aggregates in one transaction (spec: rp-service-api, PD-11, PD-13).

The fixture is design.md's *Batch* worked example: shelf ``a`` naming the book ``b1`` and the empty shelf
``b``. ``ada`` is the tenant's librarian; ``bob`` reads the tenant and may modify what a test grants him;
``omar`` is the outsider. "Nothing written" is read back from the store, graphs compared as graphs.
"""

from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass

import httpx
import pytest

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    InUseProblem,
    WriteBatch,
    WriteBatchResult,
    WriteOperation,
)
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings
from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.generated.rp_persistence_services import WriteMethod
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from tests.events_follow import reshape_grants
from tests.scene import PROBLEMS, Scene
from tests.toy_service import (
    DUNE_BODY,
    ToyService,
    assert_problem,
    body_of,
    nesting_shelf,
    principal_of,
)
from tests.unit.api.cascade_shelves import (
    AUTHOR_BODY,
    SHELF_BODY,
    Shelves,
    authors_by_service_schema,
    same,
    served,
)

INDEX = "operation-index"
POST, PUT, DELETE = WriteMethod.POST, WriteMethod.PUT, WriteMethod.DELETE


def op(
    method: WriteMethod,
    rp_path: str,
    *,
    iri: str | None = None,
    if_match: str | None = None,
    body: dict | None = None,
    id: str | None = None,
) -> WriteOperation:
    """One operation; ``iri`` names the aggregate by the id its path takes (``id`` overrides it)."""
    return WriteOperation(
        method=method,
        rp_path=rp_path,
        id=id if id is not None else (iri.rsplit("/", 1)[1] if iri else None),
        if_match=if_match,
        body=body,
    )


def shelf_body(*members: str) -> dict:
    return {**SHELF_BODY, "has_part": list(members)}


@dataclass
class Library:
    """The shelves of the worked example: ``a`` holds ``b1``, ``b`` holds none; their versions as read."""

    shelves: Shelves
    b1: str
    a: str
    b: str
    a_version: str
    b_version: str

    @property
    def scene(self) -> Scene:
        return self.shelves.scene

    async def send(
        self,
        *operations: WriteOperation,
        who: str = "ada",
        content: str | None = None,
        content_type: str = "application/json",
    ) -> httpx.Response:
        text = content or WriteBatch(operations=list(operations)).model_dump_json(exclude_none=True)
        return await self.scene.http.post(
            f"{self.scene.tenant}/rp-transactions",
            content=text,
            headers=self.scene.headers(who, **{"Content-Type": content_type}),
        )

    def move(self, a_version: str | None = None) -> list[WriteOperation]:
        """``b`` takes ``b1``, then ``a`` lets it go."""
        return [
            op(PUT, "shelves", iri=self.b, if_match=self.b_version, body=shelf_body(self.b1)),
            op(PUT, "shelves", iri=self.a, if_match=a_version or self.a_version, body=shelf_body()),
        ]

    async def holds(self, iri: str) -> list[str]:
        got = await self.scene.http.get(self.shelves.url(iri), headers=self.scene.headers("ada"))
        return sorted(got.json().get("has_part") or [])

    async def stored(self) -> dict:
        return await self.shelves.stored(self.a, self.b, self.b1)

    async def allow_bob(self, *modifiable: str) -> None:
        """Bob reads the tenant, and may modify each of ``modifiable``."""

        def edit(held: GrantSet) -> GrantSet:
            reader = Grant(
                assignee=principal_of("bob"), target=self.scene.tenant_iri, role="reader"
            )
            modify = [
                Grant(assignee=principal_of("bob"), target=str(graph_iri(i)), action=Action.MODIFY)
                for i in modifiable
            ]
            return GrantSet(grants=[*held.grants, reader, *modify])

        await reshape_grants(self.scene, edit)


async def library_of(shelves: Shelves) -> Library:
    b1 = await shelves.book()
    a, b = await shelves.shelf(b1), await shelves.shelf()
    return Library(shelves, b1, a, b, await shelves.version(a), await shelves.version(b))


@pytest.fixture
async def library(scene: Scene) -> Library:
    return await library_of(Shelves(scene))


def refused(answer: httpx.Response, status: int, slug: str, index: str | None) -> None:
    assert_problem(answer, status, slug)
    assert answer.headers.get(INDEX) == index, f"the Operation-Index header: {answer.headers}"


# --- the scenarios of the requirement -----------------------------------------------------------
async def test_a_book_moves_between_two_shelves(library: Library) -> None:
    answer = await library.send(*library.move())

    assert answer.status_code == 200, answer.text
    results = WriteBatchResult.model_validate(answer.json()).results
    assert [r.status for r in results] == [200, 200], "one result per operation, in order"
    assert [(r.iri, r.rp_path) for r in results] == [(library.b, "shelves"), (library.a, "shelves")]
    assert [r.id for r in results] == [library.b.rsplit("/", 1)[1], library.a.rsplit("/", 1)[1]]
    assert [f'"{r.version}"' for r in results] == [
        await library.shelves.version(library.b),
        await library.shelves.version(library.a),
    ], "each result carries the version now stored"
    assert answer.headers.get(INDEX) is None, "a success carries no index"
    assert await library.holds(library.b) == [library.b1], "b names b1"
    assert await library.holds(library.a) == [], "a names none"


async def test_a_stale_version_refuses_all(library: Library) -> None:
    changed = await library.scene.http.put(
        library.shelves.url(library.a),
        json=shelf_body(),
        headers=library.scene.headers("ada", **{"If-Match": library.a_version}),
    )
    assert changed.status_code == 200, changed.text
    before = await library.stored()

    answer = await library.send(*library.move())  # a's old version, as the second operation

    refused(answer, 409, "conflict", "1")
    same(before, await library.stored(), "the refused batch")


async def test_a_forbidden_operation_refuses_all(library: Library) -> None:
    await library.allow_bob(library.b)
    before = await library.stored()

    answer = await library.send(*library.move(), who="bob")

    refused(answer, 403, "forbidden", "1")
    same(before, await library.stored(), "the refused batch")


async def test_an_invalid_body_names_its_operation(library: Library) -> None:
    untitled = {k: v for k, v in DUNE_BODY.items() if k != "label"}

    answer = await library.send(
        op(POST, "books", body=DUNE_BODY),
        op(POST, "books", body=DUNE_BODY),
        op(POST, "books", body=untitled),
    )

    refused(answer, 422, "invalid-body", "2")
    listing = await library.scene.http.get(
        f"{library.scene.tenant}/books", headers=library.scene.headers("ada")
    )
    assert listing.json()["total"] == 2, "no book was created: the scene's and b1"


async def test_a_cycle_across_two_operations_is_refused(scene: Scene) -> None:
    shelves = Shelves(scene)
    x = await shelves.made("shelves", body_of(nesting_shelf()))
    y = await shelves.made("shelves", body_of(nesting_shelf()))
    library = Library(shelves, "", x, y, await shelves.version(x), await shelves.version(y))
    before = await shelves.stored(x, y)

    answer = await library.send(
        op(
            PUT,
            "shelves",
            iri=x,
            if_match=library.a_version,
            body=body_of(nesting_shelf(has_part=[y])),
        ),
        op(
            PUT,
            "shelves",
            iri=y,
            if_match=library.b_version,
            body=body_of(nesting_shelf(has_part=[x])),
        ),
    )

    refused(answer, 422, "invalid-body", "1")
    same(before, await shelves.stored(x, y), "the refused batch")


async def test_an_aggregate_written_twice_is_refused_at_its_second_operation(
    library: Library,
) -> None:
    before = await library.stored()
    again = op(PUT, "shelves", iri=library.a, if_match=library.a_version, body=shelf_body())

    answer = await library.send(again, again)

    refused(answer, 422, "invalid-body", "1")
    same(before, await library.stored(), "the refused batch")


@pytest.fixture
async def holder(scene: Scene) -> tuple[Library, str, str]:
    """A shelf ``h`` naming the author ``a1``, which nothing else refers to; ``Author`` refuses deletion."""
    shelves = Shelves(scene)
    a1 = await shelves.made("authors", AUTHOR_BODY)
    h = await shelves.shelf(a1, member_class="Author")
    library = Library(shelves, a1, h, h, await shelves.version(h), "")
    return library, h, a1


async def test_unlink_and_delete_in_one_batch_is_in_use(holder: tuple[Library, str, str]) -> None:
    library, h, a1 = holder
    before = await library.shelves.stored(h, a1)
    author_version = await library.shelves.version(a1, "authors")

    answer = await library.send(
        op(PUT, "shelves", iri=h, if_match=library.a_version, body=shelf_body()),
        op(DELETE, "authors", iri=a1, if_match=author_version),
    )

    assert answer.status_code == 409, answer.text
    problem = InUseProblem.model_validate(answer.json())
    assert problem.type == f"{PROBLEMS}in-use", f"the problem type: {problem.type}"
    assert [r.referrer for r in problem.referrers or []] == [h], "the shelf holding it is named"
    assert answer.headers.get(INDEX) == "1", "the delete is the operation that is in use"
    same(before, await library.shelves.stored(h, a1), "the refused batch")


async def test_unlink_then_delete_succeeds(holder: tuple[Library, str, str]) -> None:
    library, h, a1 = holder

    unlinked = await library.send(
        op(PUT, "shelves", iri=h, if_match=library.a_version, body=shelf_body())
    )
    deleted = await library.send(
        op(DELETE, "authors", iri=a1, if_match=await library.shelves.version(a1, "authors"))
    )

    assert unlinked.status_code == 200, unlinked.text
    assert deleted.status_code == 200, deleted.text
    [result] = WriteBatchResult.model_validate(deleted.json()).results
    assert (result.status, result.version) == (204, None), "a delete has no version"
    assert list(await library.shelves.stored(h, a1)) == [h], "only the author is gone"


@pytest.fixture
async def small(scene_of_small: Scene) -> Library:
    return await library_of(Shelves(scene_of_small))


async def test_more_operations_than_max_roots_are_refused_whole(small: Library) -> None:
    answer = await small.send(*(op(POST, "books", body=DUNE_BODY) for _ in range(3)))

    refused(answer, 413, "payload-too-large", None)
    listing = await small.scene.http.get(
        f"{small.scene.tenant}/books", headers=small.scene.headers("ada")
    )
    assert listing.json()["total"] == 2, "no book was created: the scene's and b1"


# --- the batch rows of the error matrix not covered by a scenario ------------------------------
BAD_SHAPE = (422, "invalid-body")
ROWS: list[tuple[str, str, Callable[[Library], list[WriteOperation]], int, str, str | None]] = [
    # id, who, operations, status, slug, Operation-Index
    ("outsider-reads-nothing", "omar", lambda f: f.move(), 404, "not-found", None),
    (
        "unknown-path",
        "ada",
        lambda f: [op(POST, "books", body=DUNE_BODY), op(POST, "nope", body={})],
        *BAD_SHAPE,
        "1",
    ),
    (
        "post-with-an-id",
        "ada",
        lambda f: [op(POST, "books", id="x", body=DUNE_BODY)],
        *BAD_SHAPE,
        "0",
    ),
    (
        "put-without-an-id",
        "ada",
        lambda f: [op(PUT, "shelves", if_match="*", body=shelf_body())],
        *BAD_SHAPE,
        "0",
    ),
    (
        "delete-with-a-body",
        "ada",
        lambda f: [op(DELETE, "shelves", iri=f.a, if_match="*", body={})],
        *BAD_SHAPE,
        "0",
    ),
    (
        "id-not-minted",
        "ada",
        lambda f: [op(PUT, "shelves", id="nope", if_match="*", body=shelf_body())],
        404,
        "not-found",
        "0",
    ),
    (
        "another-class",
        "ada",
        lambda f: [op(PUT, "shelves", iri=f.b1, if_match="*", body=shelf_body())],
        404,
        "not-found",
        "0",
    ),
    (
        "no-if-match",
        "ada",
        lambda f: [
            op(POST, "books", body=DUNE_BODY),
            op(PUT, "shelves", iri=f.a, body=shelf_body()),
        ],
        428,
        "precondition-required",
        "1",
    ),
]


@pytest.mark.parametrize(
    ("who", "build", "status", "slug", "index"),
    [pytest.param(*row[1:], id=row[0]) for row in ROWS],
)
async def test_a_refusal_is_the_problem_of_its_operation(
    library: Library,
    who: str,
    build: Callable[[Library], list[WriteOperation]],
    status: int,
    slug: str,
    index: str | None,
) -> None:
    before = await library.stored()

    answer = await library.send(*build(library), who=who)

    refused(answer, status, slug, index)
    same(before, await library.stored(), "the refused batch")


@pytest.mark.parametrize(
    ("content", "content_type", "status", "slug"),
    [
        pytest.param('{"operations": []}', "application/json", 422, "invalid-body", id="empty"),
        pytest.param("{}", "text/plain", 415, "unsupported-media-type", id="not-json"),
    ],
)
async def test_a_body_that_is_no_batch_is_refused_without_an_index(
    library: Library, content: str, content_type: str, status: int, slug: str
) -> None:
    answer = await library.send(content=content, content_type=content_type)

    refused(answer, status, slug, None)


async def test_a_class_the_service_writes_is_refused_with_its_index(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    async with served(authors_by_service_schema(tmp_path_factory)) as shelves:
        library = await library_of(shelves)
        before = await library.stored()

        answer = await library.send(
            op(POST, "books", body=DUNE_BODY), op(POST, "authors", body=AUTHOR_BODY)
        )

        refused(answer, 422, "invalid-body", "1")
        same(before, await library.stored(), "the refused batch")


@pytest.mark.parametrize(
    ("names_a_write", "index"),
    [pytest.param(True, "1", id="names-a-planned-iri"), pytest.param(False, None, id="names-none")],
)
async def test_a_commit_refusal_carries_the_index_only_when_it_names_a_write(
    library: Library, service: ToyService, names_a_write: bool, index: str | None
) -> None:
    before = await library.stored()
    named = library.a if names_a_write else library.scene.tenant_iri
    service.store.on("update", Conflict("lost", iris=(named,)))

    answer = await library.send(*library.move())

    refused(answer, 409, "conflict", index)
    same(before, await library.stored(), "the refused batch")


# --- fixtures of this file ----------------------------------------------------------------------
@pytest.fixture
async def scene_of_small() -> AsyncIterator[Scene]:
    toolkit = ToolkitSettings(limits=LimitSettings(max_roots=2))
    toy = ToyService(toolkit=toolkit)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield await Scene.set_up(toy, http)
