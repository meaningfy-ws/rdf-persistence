"""``POST …/rp-transactions`` writes several aggregates in one transaction (spec: rp-service-api, PD-11, PD-13).

The fixture is design.md's *Batch* worked example: shelf ``a`` naming the book ``b1`` and the empty shelf
``b``. ``ada`` is the tenant's librarian; ``bob`` reads the tenant and may modify what a test grants him;
``omar`` is the outsider. "Nothing written" is read back from the store, graphs compared as graphs.
"""

import json
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass

import httpx
import pytest
from rdflib import Graph, URIRef
from rdflib.compare import isomorphic

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from rdf_persistence.api.entrypoints import transaction_routes
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    InUseProblem,
    WriteBatch,
    WriteBatchResult,
    WriteOperation,
)
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings
from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.core.domain.media import JSON_LD
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.generated.rp_persistence_services import WriteMethod
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.schema.services.schema_roots import stored_file_class
from tests.events_follow import reshape_grants
from tests.fixtures.library.services.generated.library_problems import HeldKeyProblem
from tests.scene import Scene
from tests.toy_service import (
    A_UUID,
    DUNE_BODY,
    HELD,
    SCAN_BODY,
    ToyService,
    assert_problem,
    body_of,
    fixed_refusal,
    nesting_shelf,
    principal_of,
)
from tests.unit.activity_helpers import activities
from tests.unit.api.cascade_shelves import (
    AUTHOR_BODY,
    SHELF_BODY,
    Shelves,
    authors_by_service_schema,
    same,
    served,
)
from tests.unit.api.write_transformer_scene import ISBN, label_from_author, scene_with

pytestmark = pytest.mark.spec("rp-service-api", "Several aggregates are written in one transaction")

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


def book(**slots: str) -> WriteOperation:
    return op(POST, "books", body={**DUNE_BODY, **slots})


async def send(
    scene: Scene,
    *operations: WriteOperation,
    who: str = "ada",
    content: str | None = None,
    content_type: str = "application/json",
) -> httpx.Response:
    text = content or WriteBatch(operations=list(operations)).model_dump_json(exclude_none=True)
    return await scene.http.post(
        f"{scene.tenant}/rp-transactions",
        content=text,
        headers=scene.headers(who, **{"Content-Type": content_type}),
    )


async def books(scene: Scene) -> int:
    listing = await scene.http.get(f"{scene.tenant}/books", headers=scene.headers("ada"))
    return int(listing.json()["total"])


async def recorded(scene: Scene) -> int:
    """The activities of the tenant's provenance graph."""
    found = await activities(
        scene.service.store,
        DEFAULT_IRIS.provenance(scene.tenant_iri),
        scene.service.kit.iris.resource_name(scene.tenant_iri),
    )
    return len(found)


@asynccontextmanager
async def serving(**changes) -> AsyncIterator[Scene]:
    toy = ToyService(**changes)
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        yield await Scene.set_up(toy, http)


@asynccontextmanager
async def drawing() -> AsyncIterator[tuple[Scene, list[str]]]:
    """A scene whose id source answers from a queue, then at random."""
    queue: list[str] = []

    def source(_spec: object) -> str:
        return queue.pop(0) if queue else str(uuid.uuid4())

    async with serving(id_source=source) as scene:
        yield scene, queue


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
        return await send(
            self.scene, *operations, who=who, content=content, content_type=content_type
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
@pytest.mark.spec(
    "rp-service-api",
    "Several aggregates are written in one transaction",
    "a book moves between two shelves",
)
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


@pytest.mark.spec(
    "rp-service-api",
    "Several aggregates are written in one transaction",
    "one stale version refuses all",
)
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


@pytest.mark.spec(
    "rp-service-api",
    "Several aggregates are written in one transaction",
    "one forbidden operation refuses all",
)
async def test_a_forbidden_operation_refuses_all(library: Library) -> None:
    await library.allow_bob(library.b)
    before = await library.stored()

    answer = await library.send(*library.move(), who="bob")

    refused(answer, 403, "forbidden", "1")
    same(before, await library.stored(), "the refused batch")


@pytest.mark.spec(
    "rp-service-api",
    "The kit's in-process write is the transaction route's write",
    "a replace of an aggregate the caller cannot see",
)
async def test_tc_3_6a_a_replace_outside_the_callers_grants_is_not_found(
    library: Library,
) -> None:
    before = await library.stored()

    answer = await library.send(
        op(PUT, "books", id=str(uuid.uuid4()), if_match="*", body=DUNE_BODY)  # no graph there
    )

    refused(answer, 404, "not-found", "0")
    same(before, await library.stored(), "the refused batch")


@pytest.mark.spec(
    "rp-service-api",
    "Several aggregates are written in one transaction",
    "an invalid body in one operation",
)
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


@pytest.mark.spec(
    "rp-service-api",
    "Several aggregates are written in one transaction",
    "a cycle made across two operations",
)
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


@pytest.mark.spec(
    "rp-service-api", "Several aggregates are written in one transaction", "one aggregate twice"
)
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


@pytest.mark.spec(
    "rp-service-api",
    "Several aggregates are written in one transaction",
    "unlink and delete in one batch",
)
async def test_unlink_and_delete_in_one_batch_is_in_use(holder: tuple[Library, str, str]) -> None:
    library, h, a1 = holder
    before = await library.shelves.stored(h, a1)
    author_version = await library.shelves.version(a1, "authors")

    answer = await library.send(
        op(PUT, "shelves", iri=h, if_match=library.a_version, body=shelf_body()),
        op(DELETE, "authors", iri=a1, if_match=author_version),
    )

    problem = assert_problem(answer, 409, "in-use", model=InUseProblem)
    assert isinstance(problem, InUseProblem), "the body is an in-use problem"
    assert [r.referrer for r in problem.referrers or []] == [h], "the shelf holding it is named"
    assert answer.headers.get(INDEX) == "1", "the delete is the operation that is in use"
    same(before, await library.shelves.stored(h, a1), "the refused batch")


@pytest.mark.spec(
    "rp-service-api", "Several aggregates are written in one transaction", "unlink, then delete"
)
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


@pytest.mark.spec(
    "rp-service-api", "Several aggregates are written in one transaction", "too many operations"
)
async def test_more_operations_than_max_roots_are_refused_whole(small: Library) -> None:
    answer = await small.send(*(op(POST, "books", body=DUNE_BODY) for _ in range(3)))

    refused(answer, 413, "payload-too-large", None)
    listing = await small.scene.http.get(
        f"{small.scene.tenant}/books", headers=small.scene.headers("ada")
    )
    assert listing.json()["total"] == 2, "no book was created: the scene's and b1"


# --- the stored-file class is looked up once, not once per operation (D-5, task 2.2) -------------
@pytest.mark.spec("rp-service-api", "A generic write reads the aggregate once", "a batch of writes")
async def test_the_stored_file_class_is_looked_up_at_install_not_per_batch_or_operation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[object] = []

    def counting(view):
        calls.append(view)
        return stored_file_class(view)

    monkeypatch.setattr(transaction_routes, "stored_file_class", counting)  # X2
    async with serving() as scene:
        installed = len(calls)

        first = await send(scene, book(), book(), book())
        second = await send(scene, book(), book(), book())

        assert (first.status_code, second.status_code) == (200, 200), (
            f"the batches: {first.text} {second.text}"
        )
        assert installed == 1, f"lookups when the route was installed: {installed}"
        assert len(calls) == installed, f"lookups across two batches of 3: {len(calls) - installed}"


async def test_a_batch_naming_the_stored_file_class_is_refused_with_its_index(
    library: Library,
) -> None:
    answer = await library.send(book(), op(POST, "scans", body=SCAN_BODY))

    refused(answer, 422, "invalid-body", "1")
    assert "not written through the generic routes" in answer.text, f"the reason: {answer.text}"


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


async def test_a_put_with_no_id_and_no_body_is_refused_for_its_id(library: Library) -> None:
    answer = await library.send(op(PUT, "books"))

    problem = assert_problem(answer, 422, "invalid-body")
    assert problem.detail == "a POST names no id, a PUT and a DELETE name one", "the id rule first"
    assert answer.headers.get(INDEX) == "0", f"the Operation-Index header: {answer.headers}"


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


# --- probes of the batch the scenarios leave open (PD-11 to PD-13, RISK-1, RISK-4) ---------------
@pytest.mark.spec(
    "rp-messages", "Every commit records one activity with its PROV events", confidence="medium"
)
async def test_a_batch_is_one_activity_for_all_its_writes(scene: Scene) -> None:
    """Probe of PD-12 step 2, the provenance graph: one commit, one activity naming every write."""
    shelves = Shelves(scene)
    shelf = await shelves.shelf()
    version = await shelves.version(shelf)
    before = await recorded(scene)

    answer = await send(
        scene, book(), op(PUT, "shelves", iri=shelf, if_match=version, body=SHELF_BODY)
    )

    assert answer.status_code == 200, answer.text
    assert await recorded(scene) == before + 1, "one activity for the two writes"


@pytest.mark.spec(
    "rp-service-api", "A consumer rule refuses a write with its own problem", confidence="medium"
)
async def test_a_rule_refusal_at_the_second_operation_writes_nothing_and_names_it() -> None:
    """Probe of PD-13, RISK-1: a consumer rule refuses in the commit pass; the first create is collected, not stored."""
    async with serving(
        aggregate_validators={"Book": [fixed_refusal]}, refusal_problems=(HeldKeyProblem,)
    ) as scene:
        stored, activity = await books(scene), await recorded(scene)

        answer = await send(scene, book(isbn="free"), book(isbn="held"))

        assert answer.status_code == 409, answer.text
        assert answer.json()["type"] == HELD, "the rule's own problem, as it built it"
        assert answer.headers.get(INDEX) == "1", f"the refused operation: {answer.headers}"
        assert await books(scene) == stored, "the first create was not stored"
        assert await recorded(scene) == activity, "and no activity was recorded"


@pytest.mark.spec(
    "rp-reference-collections",
    "A reference collection holds typed references it does not own",
    "a collection written before the books it names in one commit",
)
async def test_a_create_naming_the_iri_a_later_create_gets_counts_it_as_written_by_the_commit() -> (
    None
):
    """Probe of the matrix row "a body names the IRI another operation creates" (#1034)."""
    async with drawing() as (scene, queue):
        drawn = str(uuid.uuid4())
        queue.append(drawn)
        future = str(scene.service.kit.iris.mint_aggregate(scene.tenant_iri, "book", "books"))
        shelf = {**SHELF_BODY, "has_part": [future]}
        alone = await scene.http.post(
            f"{scene.tenant}/shelves", json=shelf, headers=scene.headers("ada")
        )
        assert alone.status_code == 422, "the single route refuses a link to what is not stored"
        queue.extend([str(uuid.uuid4()), drawn])

        answer = await send(scene, op(POST, "shelves", body=shelf), book())

        assert answer.status_code == 200, answer.text
        assert await books(scene) == 2, "the book of the batch was created with its shelf"


@pytest.mark.spec("rp-service-api", "A key clash is a problem of its own type")
async def test_two_creates_with_the_same_key_are_a_key_conflict_naming_an_operation() -> None:
    """Probe of the matrix row "a key clash between two operations"."""
    async with serving() as scene:
        before, activity = await books(scene), await recorded(scene)

        answer = await send(scene, book(isbn="k1"), book(isbn="k1"))

        assert_problem(answer, 409, "key-conflict")
        assert answer.headers.get(INDEX) == "0", f"the lowest operation listed: {answer.headers}"
        assert await books(scene) == before, "no book was created"
        assert await recorded(scene) == activity, "and no activity was recorded"


async def test_the_index_does_not_reach_the_next_request(scene: Scene) -> None:
    """Probe of PD-13: ``request.state`` is per request; a refused batch leaves no header on the next answers."""
    refusal = await send(scene, book(), op(PUT, "shelves", body={}))
    assert refusal.headers.get(INDEX) == "1", "the batch named its operation"

    missing = await scene.http.get(f"{scene.tenant}/books/nope", headers=scene.headers("ada"))
    untitled = await scene.http.post(
        f"{scene.tenant}/books", json={"nope": 1}, headers=scene.headers("ada")
    )
    done = await send(scene, book())

    assert (missing.status_code, untitled.status_code, done.status_code) == (404, 422, 200)
    assert [r.headers.get(INDEX) for r in (missing, untitled, done)] == [None] * 3, (
        "a request outside a refused batch carries no index"
    )


@pytest.mark.spec(
    "rp-service-api", "Several aggregates are written in one transaction", confidence="medium"
)
async def test_a_body_too_large_is_refused_without_an_index() -> None:
    """Probe of the matrix row "body too large": ``read_model`` refuses before any operation is read."""
    async with serving(max_body_bytes=2000) as scene:
        answer = await send(scene, *(book() for _ in range(20)))

        refused(answer, 413, "payload-too-large", None)


@pytest.mark.parametrize(
    "mismatch", ["book-as-shelf", "shelf-as-book"], ids=["book-as-shelf", "shelf-as-book"]
)
async def test_a_body_of_another_class_is_refused_with_its_index(
    scene: Scene, mismatch: str
) -> None:
    """Probe of the matrix row "body invalid for its class": the body fits another class's path."""
    wrong = (
        op(POST, "shelves", body=DUNE_BODY)
        if mismatch == "book-as-shelf"
        else op(POST, "books", body=SHELF_BODY)
    )
    before = await books(scene)

    answer = await send(scene, book(), wrong)

    refused(answer, 422, "invalid-body", "1")
    assert await books(scene) == before, "the first book was not created"


@pytest.mark.spec(
    "rp-service-api", "Several aggregates are written in one transaction", confidence="medium"
)
@pytest.mark.parametrize(
    ("rp_path", "status", "slug"),
    [
        pytest.param("", 422, "invalid-body", id="no-path"),
        pytest.param("libraries", 422, "invalid-body", id="the-tenants-own-path"),
        pytest.param("grants", 422, "invalid-body", id="the-grants-route"),
        pytest.param("books", 404, "not-found", id="the-tenant-id-as-a-book"),
    ],
)
async def test_the_tenant_root_cannot_be_named(
    scene: Scene, rp_path: str, status: int, slug: str
) -> None:
    """Probe of PD-11 step 3c: no ``rp_path`` and id reaches the tenant root; it stays as it was."""
    answer = await send(
        scene, op(PUT, rp_path, id=scene.tenant_iri.rsplit("/", 1)[1], if_match="*", body={})
    )

    refused(answer, status, slug, "0")
    root = await scene.http.get(scene.tenant, headers=scene.headers("ada"))
    assert root.headers["etag"] == scene.root_etag, "the tenant root is unchanged"


# --- a batch operation carries a JSON-LD body (PD-11, DEC-11) -----------------------------------
def ld_op(
    scene: Scene, method: WriteMethod, rp_path: str, body: dict, **kept: str
) -> WriteOperation:
    """A create or replace whose body is JSON-LD: ``body`` under the service's context."""
    return WriteOperation(
        method=method,
        rp_path=rp_path,
        id=kept.get("id"),
        if_match=kept.get("if_match"),
        body={"@context": scene.service.kit.documents.context, **body},
        content_type=JSON_LD,
    )


def shape_of(graph: Graph, iri: str) -> Graph:
    """``graph`` as it is up to the IRI minted for its aggregate, its head's record and the stamps of its write."""
    stamps = {"created", "modified", "contributor"}
    anchor = URIRef("urn:minted")
    shaped = Graph()
    for s, p, o in graph:
        if s == URIRef(f"{iri}/graph") or str(p).rsplit("/", 1)[-1].rsplit("#", 1)[-1] in stamps:
            continue
        shaped.add((anchor if s == URIRef(iri) else s, p, anchor if o == URIRef(iri) else o))
    return shaped


@pytest.mark.spec(
    "rp-service-api",
    "A batch operation carries a JSON-LD body",
    "JSON-LD and JSON operations in one batch",
)
async def test_json_ld_and_json_operations_share_a_batch(library: Library) -> None:
    scene, shelves = library.scene, library.shelves
    author = {"type": "Author", **AUTHOR_BODY}
    single = await scene.http.post(
        f"{scene.tenant}/authors",
        content=json.dumps({"@context": scene.service.kit.documents.context, **author}),
        headers=scene.headers("ada", **{"Content-Type": JSON_LD}),
    )
    assert single.status_code == 201, single.text

    answer = await library.send(
        ld_op(scene, POST, "authors", author),
        op(PUT, "shelves", iri=library.b, if_match=library.b_version, body=shelf_body()),
    )

    assert answer.status_code == 200, answer.text
    results = WriteBatchResult.model_validate(answer.json()).results
    assert len(results) == 2, "one result per operation"
    batched, alone = results[0].iri, single.json()["id"]
    stored = await shelves.stored(batched, alone)
    assert isomorphic(shape_of(stored[batched], batched), shape_of(stored[alone], alone)), (
        "the author is stored as its own route stores the same JSON-LD"
    )


@pytest.mark.spec(
    "rp-service-api", "A batch operation carries a JSON-LD body", "a JSON-LD replace in a batch"
)
async def test_a_json_ld_replace_keeps_the_part_it_names(scene: Scene) -> None:
    shelves = Shelves(scene)
    made = await shelves.made(
        "books", {**DUNE_BODY, "chapters": [{"type": "Chapter", "number": 1}]}
    )
    got = await scene.http.get(shelves.url(made, "books"), headers=scene.headers("ada"))
    part = got.json()["chapters"][0]["id"]
    body = {
        **DUNE_BODY,
        "type": "Book",
        "id": made,
        "chapters": [{"id": part, "type": "Chapter", "number": 1}],
    }

    answer = await send(
        scene,
        ld_op(scene, PUT, "books", body, id=made.rsplit("/", 1)[1], if_match=got.headers["etag"]),
    )

    assert answer.status_code == 200, answer.text
    again = await scene.http.get(shelves.url(made, "books"), headers=scene.headers("ada"))
    assert again.json()["chapters"][0]["id"] == part, "the chapter keeps its IRI"


@pytest.mark.spec(
    "rp-service-api",
    "A consumer derives slots on the generic writes",
    "a JSON-LD batch operation of a transformed class",
)
async def test_a_json_ld_operation_of_a_transformed_class_is_derived() -> None:
    async with scene_with([label_from_author]) as (scene, author):
        body = {"type": "Book", "description": "A planet.", "isbn": ISBN, "written_by": author}

        answer = await send(scene, ld_op(scene, POST, "books", body))

        assert answer.status_code == 200, answer.text
        iri = WriteBatchResult.model_validate(answer.json()).results[0].iri
        got = await scene.http.get(
            f"{scene.tenant}/books/{iri.rsplit('/', 1)[1]}", headers=scene.headers("ada")
        )
        assert got.json()["label"] == f"{ISBN} by Frank Herbert", "stored with the derived label"


@pytest.mark.spec(
    "rp-service-api",
    "A batch operation carries a JSON-LD body",
    "a malformed JSON-LD operation refuses the batch",
)
async def test_a_malformed_json_ld_operation_refuses_the_batch(scene: Scene) -> None:
    stray = {"id": f"{scene.tenant_iri}/books/{A_UUID}", "type": "Book", "label": "Other"}
    body = {"@context": scene.service.kit.documents.context, "@graph": [{**DUNE_BODY}, stray]}
    bad = WriteOperation(method=POST, rp_path="books", body=body, content_type=JSON_LD)

    answer = await send(scene, book(), bad)

    refused(answer, 422, "invalid-body", "1")
    assert await books(scene) == 1, "nothing was created beside the scene's own book"


@pytest.mark.spec("rp-service-api", "A batch operation carries a JSON-LD body")
async def test_a_delete_with_a_content_type_is_refused_with_its_index(library: Library) -> None:
    before = await library.stored()
    delete = op(DELETE, "shelves", iri=library.b, if_match=library.b_version)

    answer = await library.send(
        op(POST, "books", body=DUNE_BODY), delete.model_copy(update={"content_type": JSON_LD})
    )

    refused(answer, 422, "invalid-body", "1")
    same(before, await library.stored(), "the refused batch")


@pytest.mark.spec("rp-service-api", "A batch operation carries a JSON-LD body")
async def test_json_ld_without_a_context_is_refused_with_its_index(scene: Scene) -> None:
    bare = WriteOperation(method=POST, rp_path="books", body=DUNE_BODY, content_type=JSON_LD)

    answer = await send(scene, book(), bare)

    refused(answer, 422, "invalid-body", "1")
    assert await books(scene) == 1, "nothing was created beside the scene's own book"


@pytest.mark.spec(
    "rp-service-api", "A batch operation carries a JSON-LD body", "an unknown content type"
)
async def test_an_unknown_content_type_is_refused_without_an_index(scene: Scene) -> None:
    text = json.dumps(
        {
            "operations": [
                {
                    "method": "POST",
                    "rp_path": "books",
                    "body": DUNE_BODY,
                    "content_type": "text/turtle",
                }
            ]
        }
    )

    answer = await send(scene, content=text)

    refused(answer, 422, "invalid-body", None)
    assert await books(scene) == 1, "nothing was created beside the scene's own book"


# --- fixtures of this file ----------------------------------------------------------------------
@pytest.fixture
async def scene_of_small() -> AsyncIterator[Scene]:
    toolkit = ToolkitSettings(limits=LimitSettings(max_roots=2))
    async with serving(toolkit=toolkit) as scene:
        yield scene
