"""The router serves the collections that hold an aggregate (spec: rp-service-api; collections-of-route).

Task 1.1 adds the page models; task 1.3 the route. The fixture is the worked example of design.md:
the poetry book ``b3``; shelf ``s1`` names it, shelf ``s2`` selects it by rule, shelf ``s3`` names it
and its rule selects it too, shelf ``s9`` collects shelves (a rule over a member class that is not
``Book``). ``ada`` reads everything; ``rita`` (the reader) stands for Bob and is prohibited from reading
what a test says.
"""

import shutil
from dataclasses import dataclass, field
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from rdf_persistence import open_session
from rdf_persistence.access.domain.generated.rp_access import Action, Prohibition
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    CollectionPage,
    CollectionRef,
)
from rdf_persistence.api.entrypoints.router import collection_items
from rdf_persistence.collaboration.domain.generated.rp_collections import (
    MembershipRule,
    SlotEquality,
)
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import MemberList
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.persistence.services.generated.rp_persistence_services import AggregateHead
from tests.scene import Scene, everyone_has_a_role
from tests.toy import TOY_SCHEMA, graph_of, poetry
from tests.toy_service import (
    ToyService,
    assert_problem,
    body_of,
    dune_book,
    nesting_shelf,
    principal_of,
)
from tests.unit.api.collection_members_library import (  # noqa: F401  (fixture)
    service_written_schema,
)
from tests.unit.collaboration.collaboration_data import a_shelf, cascade_put

SHELF = "https://example.org/data/shelf/s1"


@pytest.mark.parametrize(
    ("page", "refused"),
    [
        ({"collections": [], "total": 0, "limit": 50, "offset": 0}, "hidden_count"),
        (
            {
                "collections": [{"collection": SHELF, "collection_class": "Shelf"}],
                "total": 1,
                "limit": 50,
                "offset": 0,
                "hidden_count": 0,
            },
            "by_rule",
        ),
    ],
)
def test_a_collection_page_refuses_a_missing_required_field(page, refused):
    with pytest.raises(ValidationError) as raised:
        CollectionPage.model_validate(page)
    assert refused in str(raised.value), f"the refusal names {refused}"


def test_a_collection_ref_dumps_without_its_address_when_it_has_none():
    ref = CollectionRef(collection=SHELF, collection_class="Shelf", by_rule=True)
    dumped = ref.model_dump(exclude_none=True)
    assert dumped == {"collection": SHELF, "collection_class": "Shelf", "by_rule": True}, (
        "a collection not served has no rp_path and no id"
    )


# --- the route ---------------------------------------------------------------------------------


@dataclass
class Holdings:
    """The poetry book ``b3`` and the shelves of a scene: ``iris`` by name."""

    scene: Scene
    iris: dict[str, str] = field(default_factory=dict)

    def url(self, name: str, kind: str = "books") -> str:
        return f"{self.scene.tenant}/{kind}/{self.iris[name].rsplit('/', 1)[1]}/collections"

    async def read(
        self, name: str = "b3", query: str = "", who: str = "ada", kind: str = "books"
    ) -> httpx.Response:
        return await self.scene.http.get(
            f"{self.url(name, kind)}?{query}", headers=self.scene.headers(who)
        )

    async def page(self, query: str = "", who: str = "ada") -> CollectionPage:
        response = await self.read(query=query, who=who)
        assert response.status_code == 200, response.text
        return CollectionPage.model_validate(response.json())

    async def make(self, path: str, name: str, body: dict) -> None:
        made = await self.scene.http.post(
            f"{self.scene.tenant}/{path}", json=body, headers=self.scene.headers("ada")
        )
        assert made.status_code == 201, made.text
        self.iris[name] = str(made.json()["id"])

    async def shelve(self, name: str, *, names: bool = False, rule=None, of: str = "Book") -> None:
        shelf = body_of(
            nesting_shelf(name, [self.iris["b3"]] if names else None, member_class=of, nests=False)
        )
        ruled = {} if rule is None else {"membership_rule": body_of(rule)}
        await self.make("shelves", name, {**shelf, **ruled})

    async def hide(self, name: str) -> None:
        """Make rita a reader of the tenant who is prohibited from reading ``name``."""
        prohibition = Prohibition(
            assignee=principal_of("rita"), target=graph_of(self.iris[name]), action=Action.READ
        )
        await everyone_has_a_role(self.scene, prohibition)

    def ordered(self, *names: str) -> list[str]:
        """``names`` in the order of their IRIs, the order a page lists them in (the IRIs are random)."""
        return sorted(names, key=lambda name: self.iris[name])

    def named(self, page: CollectionPage) -> list[str]:
        by_iri = {iri: name for name, iri in self.iris.items()}
        return [by_iri.get(item.collection, item.collection) for item in page.collections]


@pytest.fixture
async def held(scene: Scene) -> Holdings:
    made = Holdings(scene)
    await made.make("books", "b3", {**body_of(dune_book("b3")), "genre": "poetry"})
    await made.shelve("s1", names=True)
    await made.shelve("s2", rule=poetry())
    await made.shelve("s3", names=True, rule=poetry())
    await made.shelve("s9", rule=poetry("label", "Shelf"), of="Shelf")
    return made


async def test_the_collections_of_a_book_by_name_and_by_rule(held: Holdings) -> None:
    page = await held.page()
    assert held.named(page) == held.ordered("s1", "s2", "s3"), "the three shelves, by IRI"
    expected = {"s1": False, "s2": True, "s3": False}  # s3 names and selects: named
    for name, item in zip(held.named(page), page.collections, strict=True):
        shelf_id = item.collection.rsplit("/", 1)[1]
        assert item.by_rule is expected[name], f"{name}: by_rule"
        assert item.collection_class == "Shelf", f"{name}: class"
        address = (item.collection_rp_path, item.collection_id)
        assert address == ("shelves", shelf_id), f"{name}: address"
    assert (page.total, page.hidden_count, page.limit, page.offset) == (3, 0, 50, 0), "counts"


@pytest.mark.parametrize(
    ("who", "query", "window", "total", "hidden"),
    [
        pytest.param("ada", "limit=1&offset=1", slice(1, 2), 3, 0, id="a-page-of-ada"),
        pytest.param("rita", "", slice(0, 50), 2, 1, id="a-hidden-holder"),
        pytest.param("rita", "limit=1&offset=1", slice(1, 2), 2, 1, id="a-page-after-the-hiding"),
    ],
)
async def test_pages_and_hidden_holders_keep_their_counts(
    held: Holdings, who: str, query: str, window: slice, total: int, hidden: int
) -> None:
    if who == "rita":
        await held.hide("s2")
    response = await held.read(query=query, who=who)
    assert response.status_code == 200, response.text
    page = CollectionPage.model_validate(response.json())
    readable = held.ordered(*(("s1", "s3") if who == "rita" else ("s1", "s2", "s3")))
    assert held.named(page) == readable[window], "the page of what is readable, by IRI"
    assert (page.total, page.hidden_count) == (total, hidden), "the counts are the whole answer's"
    if who == "rita":
        assert held.iris["s2"] not in response.text, "the hidden shelf's IRI is nowhere"


@pytest.mark.parametrize("query", ["sort=label", "by_rule=true", "limit=0"])
async def test_refused_queries(held: Holdings, query: str) -> None:
    assert_problem(await held.read(query=query), 400, "bad-query")


@pytest.mark.parametrize("target", ["nope", "s1"])
async def test_no_aggregate_of_the_route_s_class_is_not_found(held: Holdings, target: str) -> None:
    held.iris.setdefault("nope", "https://example.org/nope")
    assert_problem(await held.read(target), 404, "not-found")


async def test_a_caller_who_sees_nothing_learns_nothing_of_existence(held: Holdings) -> None:
    response = await held.read(who="omar")
    assert_problem(response, 404, "not-found")
    assert held.iris["s1"] not in response.text, "no collection is named"


async def test_the_read_right_on_the_aggregate(held: Holdings) -> None:
    await held.hide("b3")
    assert_problem(await held.read(who="rita"), 403, "forbidden")


async def test_a_bad_rule_collection_stored_past_the_guard_is_an_internal_error(
    held: Holdings,
) -> None:
    kit = held.scene.service.kit
    bad = MembershipRule(rule_equalities=[SlotEquality(equals_slot="colour", equals_value="red")])
    iri = str(kit.iris.mint_aggregate(held.scene.tenant_iri, "shelf", "shelves"))
    async with open_session(
        held.scene.service.store,
        database=await kit.bucket_of(held.scene.tenant_iri),
        tenant_iri=held.scene.tenant_iri,
        principal=Principal(id="ada"),
        iris=kit.iris,
        guards=None,
    ) as session:  # no write guard: past the collection guard, as a schema change leaves it
        await cascade_put(session, a_shelf(iri, membership_rule=bad))
    assert_problem(await held.read(), 500, "internal-error")


async def test_the_queries_of_a_request_grow_by_one_for_each_ruled_collection_of_the_class(
    held: Holdings,
) -> None:  # T4: k ASKs for k ruled collections of Book, none for ruled collections of Shelf
    store = held.scene.service.store

    async def queries() -> int:
        sent_before = len(store.sent("query"))
        await held.page()
        return len(store.sent("query")) - sent_before

    before = await queries()
    assert before > 0, "the counter sees the page's own queries"
    await held.shelve("s4", rule=poetry())
    after_a_book_rule = await queries()
    await held.shelve("s5", rule=poetry("label", "Shelf"), of="Shelf")
    after_a_shelf_rule = await queries()
    assert after_a_book_rule == before + 1, "one more ASK for one more ruled collection of books"
    assert after_a_shelf_rule == after_a_book_rule, "a ruled collection of shelves adds no query"


# --- registration: which classes get the route ---------------------------------------------------


def test_a_service_written_class_has_the_route(service_written_schema: Path) -> None:  # noqa: F811
    paths = ToyService(schema=service_written_schema).app.openapi()["paths"]
    assert "/libraries/{t}/book-collections/{aggregate_id}/collections" in paths, "the route"


IMPORT = "  - rdf_persistence/model/rp_collections\n"


def schema_without_collection_classes(root: Path, *, imports: bool) -> Path:
    """The toy library with no class that mixes in ``ReferenceCollection``; ``imports`` keeps the module imported."""
    project = root / "library"
    ignored = shutil.ignore_patterns("generated", "web", "golden", "__pycache__", "pyproject.toml")
    shutil.copytree(TOY_SCHEMA.parent, project, ignore=ignored)
    books = (project / "books.yaml").read_text()
    assert IMPORT in books, "the fixture imports the collection module"
    books = books.replace(", ReferenceCollection]", "]")
    start, end = books.index("  BookCollection:\n"), books.index("  Display:\n")
    books = books[:start] + books[end:]
    (project / "books.yaml").write_text(books if imports else books.replace(IMPORT, ""))
    return project / "library.yaml"


@pytest.mark.parametrize("imports", [False, True], ids=["partial", "imports-collections"])
async def test_a_schema_without_a_collection_class_has_no_collections_route(
    imports: bool, tmp_path: Path
) -> None:
    toy = ToyService(schema=schema_without_collection_classes(tmp_path, imports=imports))
    paths = toy.app.openapi()["paths"]
    assert not [p for p in paths if p.endswith("/collections")], "no operation"
    async with toy.client() as http:
        answer = await http.get("/libraries/t/shelves/x/collections", headers=toy.bearer("ada"))
    assert answer.status_code == 404, "no route"


# --- collection_items ----------------------------------------------------------------------------


def head(iri: str, *types: str) -> AggregateHead:
    return AggregateHead(head_iri=iri, head_types=list(types), head_version="v1")


@pytest.fixture
def toy_kit():
    return ToyService().kit


def test_collection_items_name_the_heads_and_leave_out_the_rest(toy_kit) -> None:
    view, iris = toy_kit.view, toy_kit.iris
    shelf_type = view.get_uri("Shelf", expand=True)
    book_type = view.get_uri("Book", expand=True)
    tenant = "https://example.org/data/library/t1"
    named, ruled, no_head, a_book = (
        str(iris.mint_aggregate(tenant, "shelf", "shelves")) for _ in range(4)
    )
    foreign = "https://elsewhere.example/shelf/1"
    listed = MemberList(
        member_iris=[named, ruled, no_head, a_book, foreign], hidden_count=2, by_rule_iris=[ruled]
    )
    heads = [
        head(named, shelf_type),
        head(ruled, shelf_type),
        head(a_book, book_type),
        head(foreign, shelf_type),
    ]
    items = collection_items(view, iris, listed, heads)
    assert [i.collection for i in items] == [named, ruled, foreign], (
        "in head order; no item for an IRI with no head or a head with no collection class"
    )
    assert [i.by_rule for i in items] == [False, True, False], (
        "by_rule is membership of by_rule_iris"
    )
    assert (items[0].collection_class, items[0].collection_rp_path) == ("Shelf", "shelves"), (
        "served"
    )
    assert (items[2].collection_rp_path, items[2].collection_id) == (None, None), (
        "an address of neither when the collection is not served at one"
    )
