"""A listing filters by the collections that hold its aggregates (listing-queries D-3; TC-11, TC-12).

The route is the real one. The shelf is the spec's: ``X`` names book ``a``, holds ``b`` by its rule
(genre poetry) and names the sub-shelf ``Y``, which names ``c``. The scene's own book, ``Dune``, is
in no collection, so it is in every ``not_held_by`` page.
"""

import json
from pathlib import Path
from urllib.parse import urlencode

import httpx
import pytest
from rdflib import Literal, URIRef

from rdf_persistence import Page
from rdf_persistence.api.entrypoints import document_api
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import NDJSON
from rdf_persistence.persistence.services.generated.rp_persistence_services import ListPlan
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import fake_session
from tests.fixtures.library.domain.generated.books import Genre
from tests.scene import Scene
from tests.toy import graph_of, poetry, shelf, toy_mapper
from tests.toy_service import ToyService, assert_problem, body_of, dune_book, nesting_shelf
from tests.unit.api.collection_members_library import Library
from tests.unit.api.collections_schema import schema_without_collection_classes
from tests.unit.collaboration.collaboration_data import cascade_put

REQUIREMENT = "A listing filters by the collections that hold its aggregates"
SCENE_BOOK = "Dune"
BAD_QUERY = "bad-query"
JOINED = "A collection filter is joined inside the listing query"


def spec(scenario: str | None = None):
    return pytest.mark.spec(
        "rp-service-api", REQUIREMENT, *([scenario] if scenario else []), confidence="medium"
    )


class Held:
    """The scene with books ``a`` (fiction), ``b`` (poetry), ``c``, and the shelves ``X`` and ``Y``."""

    def __init__(self, library: Library) -> None:
        self.library, self.scene = library, library.scene
        self.iris = library.iris

    async def add_book(self, name: str, genre: Genre = Genre.FICTION) -> None:
        book = dune_book(name).model_copy(update={"genre": genre})
        self.iris[name] = await self.library.make("books", body_of(book))

    async def add_shelf(self, name: str, *members: str, rule: bool = False) -> None:
        body = nesting_shelf(name, [self.iris[m] for m in members])
        if rule:
            body = body.model_copy(update={"membership_rule": poetry()})
        self.iris[name] = await self.library.make("shelves", body_of(body))

    async def add_to(self, shelf_name: str, member: str) -> None:
        """Put ``member`` in the shelf's ``has_part``, as ada."""
        url = f"{self.scene.tenant}/shelves/{self.iris[shelf_name].rsplit('/', 1)[1]}"
        headers = self.scene.headers("ada")
        current = await self.scene.http.get(url, headers=headers)
        body = current.json()
        body["has_part"] = [*body.get("has_part", []), self.iris[member]]
        put = await self.scene.http.put(
            url, json=body, headers={**headers, "If-Match": current.headers["etag"]}
        )
        assert put.status_code == 200, put.text

    async def get(
        self, *query: tuple[str, str], who: str = "ada", **headers: str
    ) -> httpx.Response:
        """``GET books`` with the query pairs, ``held_by`` and the like given as a shelf's name or an IRI."""
        pairs = [(k, self.iris.get(v, v)) for k, v in query]
        url = f"{self.scene.tenant}/books?{urlencode(pairs)}"
        return await self.scene.http.get(url, headers={**self.scene.headers(who), **headers})

    async def labels(self, *query: tuple[str, str], who: str = "ada") -> tuple[list[str], int]:
        answer = await self.get(*query, who=who)
        assert answer.status_code == 200, answer.text
        page = Page.model_validate(answer.json())
        return [item["label"] for item in page.items], page.total


@pytest.fixture
async def held(scene: Scene) -> Held:
    library = Held(Library(scene, {}))
    for name, genre in (("a", Genre.FICTION), ("b", Genre.POETRY), ("c", Genre.FICTION)):
        await library.add_book(name, genre)
    await library.add_shelf("Y", "c")
    await library.add_shelf("X", "a", "Y", rule=True)
    return library


@spec("not in a collection")
async def test_not_held_by_keeps_the_books_the_shelf_does_not_hold(held: Held) -> None:
    labels, total = await held.labels(("not_held_by", "X"), ("sort", "label"))
    assert (labels, total) == ([SCENE_BOOK, "c"], 2), "the books X neither names nor holds by rule"


@spec("held, sorted")
async def test_held_by_keeps_the_named_and_the_ruled_books_in_the_order_asked(held: Held) -> None:
    labels, total = await held.labels(("held_by", "X"), ("sort", "-label"))
    assert (labels, total) == (["b", "a"], 2), "b by the rule and a by name, newest label first"


@spec("with sub-collections")
async def test_deep_reads_the_sub_collections_too(held: Held) -> None:
    deep, _ = await held.labels(("not_held_by", "X"), ("deep", "true"))
    shallow, _ = await held.labels(("not_held_by", "X"), ("deep", "false"), ("sort", "label"))
    assert deep == [SCENE_BOOK], "with deep, c (named by Y) is held"
    assert shallow == [SCENE_BOOK, "c"], "without it, c is not"


@spec("a hidden member")
async def test_a_member_the_caller_may_not_read_is_absent_under_both_filters(held: Held) -> None:
    await held.add_book("h")
    await held.add_shelf("Z", "a", "h")
    await held.library.hide("h")  # rita may read Z, not h (RISK-5)
    held_labels, held_total = await held.labels(("held_by", "Z"), who="rita")
    rest, _ = await held.labels(("not_held_by", "Z"), who="rita")
    assert (held_labels, held_total) == (["a"], 1), (
        "held_by: a only, counted without the hidden one"
    )
    assert "h" not in rest, "not_held_by: the hidden member is no more there"
    assert "a" not in rest, "and the visible member is out"


@spec("a cursor across a change of membership")
async def test_a_cursor_stays_valid_when_a_book_joins_the_shelf(held: Held) -> None:
    query = (("fields", ""), ("not_held_by", "X"), ("limit", "1"))
    first = Page.model_validate((await held.get(*query)).json())
    assert first.next_cursor, "the not-held books are more than one"
    await held.add_to("X", "c")
    second = await held.get(*query, ("cursor", first.next_cursor))
    assert second.status_code == 200, second.text


@spec("not a collection")
async def test_a_book_is_no_collection(held: Held) -> None:
    assert_problem(await held.get(("held_by", "a")), 400, BAD_QUERY)


@spec("an unknown collection")
@pytest.mark.parametrize("name", ["names-nothing", "of-another-tenant"])
async def test_a_collection_the_caller_can_see_nothing_of_is_not_found(
    held: Held, name: str
) -> None:
    nothing = {
        "names-nothing": str(
            held.scene.service.kit.iris.mint_aggregate(held.scene.tenant_iri, "shelf", "shelves")
        ),
        "of-another-tenant": "https://example.org/elsewhere/shelves/x",
    }[name]
    assert_problem(await held.get(("held_by", nothing)), 404, "not-found")


@spec()
async def test_a_collection_the_caller_may_see_and_not_read_is_forbidden(held: Held) -> None:
    await held.library.hide("X")
    assert_problem(await held.get(("held_by", "X"), who="rita"), 403, "forbidden")


@spec()
async def test_an_empty_membership_holds_nothing(held: Held) -> None:
    await held.add_shelf("E")
    assert await held.labels(("held_by", "E")) == ([], 0), "an empty page, total 0"


@spec()
async def test_a_stored_rule_the_schema_no_longer_accepts_is_a_server_error(held: Held) -> None:
    scene = held.scene
    kit = scene.service.kit
    bad = str(kit.iris.mint_aggregate(scene.tenant_iri, "shelf", "shelves"))
    async with fake_session(
        scene.service.store,
        database=await kit.bucket_of(scene.tenant_iri),
        tenant_iri=scene.tenant_iri,
        principal=Principal(id="ada"),
        iris=kit.iris,
        guards=None,
    ) as session:  # the write path would refuse this rule
        await cascade_put(
            session, shelf(bad).model_copy(update={"membership_rule": poetry("colour", "red")})
        )
    # StoredDataInvalid is a 500 whose problem is the generic one, as on the members route
    assert_problem(await held.get(("held_by", bad)), 500, "internal-error")


@spec()
async def test_the_summary_and_the_stream_answer_the_resolved_plan(held: Held) -> None:
    summary, _ = await held.labels(("fields", ""), ("held_by", "X"), ("sort", "label"))
    streamed = await held.get(("held_by", "X"), Accept=NDJSON)
    lines = [line for line in streamed.text.splitlines() if line]
    assert summary == ["a", "b"], "the summary page"
    assert streamed.status_code == 200, streamed.text
    assert sorted(json.loads(line)["label"] for line in lines) == ["a", "b"], "the stream"


@spec()
async def test_a_schema_without_collections_refuses_held_by(tmp_path: Path) -> None:
    toy = ToyService(schema=schema_without_collection_classes(tmp_path, imports=False))
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        answer = await http.get(
            f"{scene.tenant}/books?{urlencode({'held_by': scene.book_iri})}",
            headers=scene.headers("ada"),
        )
    assert_problem(answer, 400, BAD_QUERY)


@pytest.mark.spec("rp-service-api", JOINED, "a plain shelf is joined")
async def test_a_plain_shelf_is_listed_with_no_member_named_in_a_query(held: Held) -> None:
    await held.add_shelf("P", "a", "b")
    store = held.scene.service.store
    before = len(store.sent("query"))
    held_labels = await held.labels(("fields", ""), ("held_by", "P"), ("sort", "label"))
    rest = await held.labels(("fields", ""), ("not_held_by", "P"), ("sort", "label"))
    queries = store.sent("query")[before:]
    assert held_labels == (["a", "b"], 2), "the books P names"
    assert rest == ([SCENE_BOOK, "c"], 2), "the others"
    assert queries, "the store was asked"
    members = [held.iris[n] for n in ("a", "b", "c")]
    assert not [m for m in members if any(m in q for q in queries)], "no query names a book"


def recorded_plans(monkeypatch: pytest.MonkeyPatch) -> list[ListPlan]:
    """The plans ``held_plan`` answers the route with, as they come."""
    plans, resolve = [], document_api.held_plan

    async def recorded(*args):
        plans.append(await resolve(*args))
        return plans[-1]

    monkeypatch.setattr(document_api, "held_plan", recorded)  # X2
    return plans


def forms(plan: ListPlan) -> list[tuple[bool, bool]]:
    """(joined, listed) of ``held_by`` and of ``not_held_by``."""
    return [
        (plan.held_join is not None, plan.held_iris is not None),
        (plan.excluded_join is not None, plan.excluded_iris is not None),
    ]


JOIN, MEMBER_LIST = (True, False), (False, True)


@pytest.mark.spec("rp-service-api", JOINED, "the join answers as the member list")
@pytest.mark.parametrize("deep", ["false", "true"])
@pytest.mark.parametrize(("held_by", "not_held_by"), [("Y", "X"), ("X", "Y")])
async def test_each_filter_of_a_plan_takes_one_form(
    held: Held, monkeypatch: pytest.MonkeyPatch, held_by: str, not_held_by: str, deep: str
) -> None:
    plans = recorded_plans(monkeypatch)
    await held.labels(("held_by", held_by), ("not_held_by", not_held_by), ("deep", deep))
    (plan,) = plans
    assert forms(plan) == [JOIN, JOIN], "plain, ruled or deep: never the member list"


@pytest.mark.spec("rp-service-api", JOINED, "the join answers as the member list")
async def test_a_shelf_with_a_plain_literal_is_listed_by_its_member_list(
    held: Held, monkeypatch: pytest.MonkeyPatch
) -> None:
    scene, kit = held.scene, held.scene.service.kit
    iri = str(kit.iris.mint_aggregate(scene.tenant_iri, "shelf", "shelves"))
    model = shelf(iri).model_copy(update={"has_part": [held.iris["a"]]})
    triples = [*toy_mapper().to_triples(model), (URIRef(iri), v.HAS_PART, Literal("loose"))]
    async with fake_session(
        scene.service.store,
        database=await kit.bucket_of(scene.tenant_iri),
        tenant_iri=scene.tenant_iri,
        principal=Principal(id="ada"),
        iris=kit.iris,
        guards=None,
    ) as session:  # the write path would not store this value
        await session.add_graph(iri, triples)
    plans = recorded_plans(monkeypatch)
    labels, total = await held.labels(("held_by", iri), ("not_held_by", iri))
    (plan,) = plans
    assert forms(plan) == [MEMBER_LIST, MEMBER_LIST], "no join reads a plain literal (OQ-5)"
    assert (labels, total) == ([], 0), "held and not held at once: nothing"


@pytest.mark.parametrize(
    ("deep", "expected"),
    [
        pytest.param(
            "false",
            (["a", "b"], [SCENE_BOOK, "c"]),
            marks=pytest.mark.spec("rp-service-api", JOINED, "a ruled shelf is joined"),
            id="ruled",
        ),
        pytest.param(
            "true",
            (["a", "b", "c"], [SCENE_BOOK]),
            marks=pytest.mark.spec(
                "rp-service-api", JOINED, "a deep listing names only the collections it enters"
            ),
            id="deep",
        ),
    ],
)
async def test_a_ruled_or_deep_listing_names_no_member_in_a_query(
    held: Held, deep: str, expected: tuple[list[str], list[str]]
) -> None:
    store = held.scene.service.store
    before = len(store.sent("query"))
    query = (("fields", ""), ("sort", "label"), ("deep", deep))
    held_labels, _ = await held.labels(*query, ("held_by", "X"))
    rest, _ = await held.labels(*query, ("not_held_by", "X"))
    queries = store.sent("query")[before:]
    assert (held_labels, rest) == expected
    assert queries, "the store was asked"
    books = [held.iris[n] for n in ("a", "b", "c")]
    assert not [b for b in books if any(b in q for q in queries)], "no query names a book"


async def walk(held: Held, path: str, *query: tuple[str, str]) -> list[tuple[list[str], int, bool]]:
    """Each page of one item: its names, its ``total`` and whether a next page is offered."""
    pages, cursor = [], ()
    while True:
        pairs = [(k, held.iris.get(v, v)) for k, v in query]
        url = f"{held.scene.tenant}/{path}?{urlencode([*pairs, ('limit', '1'), *cursor])}"
        answer = await held.scene.http.get(url, headers=held.scene.headers("ada"))
        assert answer.status_code == 200, answer.text
        page = Page.model_validate(answer.json())
        found = [item["label"] for item in page.items]
        pages.append((found, page.total, page.next_cursor is not None))
        if not page.next_cursor:
            return pages
        assert len(pages) < 10, "the walk ends"
        cursor = (("cursor", page.next_cursor),)


def walked(*names: str) -> list[tuple[list[str], int, bool]]:
    """The pages of one item that list ``names`` in turn; one empty page for none."""
    if not names:
        return [([], 0, False)]
    return [([name], len(names), at < len(names) - 1) for at, name in enumerate(names)]


@pytest.mark.spec("rp-service-api", JOINED, "a deep listing names only the collections it enters")
async def test_a_deep_listing_pages_the_books_of_a_cycle_of_shelves(scene: Scene) -> None:
    held = Held(Library(scene, {}))
    for name in ("a", "b", "c"):
        await held.add_book(name)
    await held.add_shelf("X", "a")
    await held.add_shelf("Y", "b", "X")
    x, y = held.iris["X"], held.iris["Y"]
    bucket = await scene.service.kit.bucket_of(scene.tenant_iri)
    # the write path refuses a cycle, so only an import closes one
    await scene.service.store.import_quads(
        bucket, f"<{x}> <{v.HAS_PART}> <{y}> <{graph_of(x)}> .\n".encode()
    )
    url = f"{scene.tenant}/books/{scene.book_iri.rsplit('/', 1)[1]}"  # the scenario has three books
    dune = await scene.http.get(url, headers=scene.headers("ada"))
    gone = await scene.http.delete(
        url, headers={**scene.headers("ada"), "If-Match": dune.headers["etag"]}
    )
    assert gone.status_code == 204, gone.text
    query = (("fields", ""), ("sort", "label"), ("deep", "true"))
    assert await walk(held, "books", *query, ("held_by", "X")) == walked("a", "b")
    assert await walk(held, "books", *query, ("not_held_by", "X")) == walked("c")


@pytest.mark.spec("rp-service-api", JOINED, "a deep listing of collections")
async def test_a_deep_listing_of_shelves_leaves_the_structure_in(scene: Scene) -> None:
    held = Held(Library(scene, {}))
    await held.add_book("a")
    await held.add_shelf("Y")
    await held.add_shelf("X", "a", "Y")
    await held.add_shelf("Z")
    query = (("fields", ""), ("sort", "label"), ("deep", "true"))
    assert await walk(held, "shelves", *query, ("held_by", "X")) == walked()
    assert await walk(held, "shelves", *query, ("not_held_by", "X")) == walked("X", "Y", "Z")
    # the toy library has no collection of shelves that is no shelf, so the bookcase P is made
    # last, where the shelves' listing above cannot hold it
    bookcase = nesting_shelf("P", [held.iris["X"]], member_class="Shelf", nests=False)
    held.iris["P"] = await held.library.make("study-shelves", body_of(bookcase))
    assert await walk(held, "shelves", *query, ("held_by", "P")) == walked("X")
