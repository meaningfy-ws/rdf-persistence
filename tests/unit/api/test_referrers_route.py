"""The router serves an aggregate's referrers (spec: rp-service-api, PD-6, PD-8).

The fixture is the worked example of design.md: author ``a1``; books ``b1``, ``b2`` and ``b3`` whose
``written_by`` names ``a1``. ``ada`` reads everything; ``rita`` (the reader) stands for Bob and is
prohibited from reading what a test says. The route's OpenAPI contract is task 1.5's.
"""

from dataclasses import dataclass, field
from pathlib import Path

import httpx
import pytest
from rdflib import URIRef

from rdf_persistence.access.domain.generated.rp_access import Action, Prohibition
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import ReferrerPage
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import Referrer
from rdf_persistence.schema.services import vocabulary as v
from tests.scene import Scene, everyone_has_a_role
from tests.toy import graph_of
from tests.toy_service import DUNE_BODY, ToyService, assert_problem, principal_of
from tests.unit.api.collection_members_library import (  # noqa: F401  (fixture)
    service_written_schema,
)
from tests.unit.collaboration.collaboration_data import annotation

WRITTEN_BY = "https://example.org/ns/library#writtenBy"
GHOST = "https://example.org/ns/library#Ghost"


@dataclass
class Authored:
    """The author ``a1`` and its books in a scene: ``iris`` by name."""

    scene: Scene
    iris: dict[str, str] = field(default_factory=dict)

    def url(self, name: str, kind: str = "authors") -> str:
        return f"{self.scene.tenant}/{kind}/{self.iris[name].rsplit('/', 1)[1]}/referrers"

    async def read(
        self, name: str = "a1", query: str = "", who: str = "ada", kind: str = "authors"
    ) -> httpx.Response:
        return await self.scene.http.get(
            f"{self.url(name, kind)}?{query}", headers=self.scene.headers(who)
        )

    async def page(self, query: str = "", who: str = "ada") -> ReferrerPage:
        response = await self.read(query=query, who=who)
        assert response.status_code == 200, response.text
        return ReferrerPage.model_validate(response.json())

    async def hide(self, name: str) -> None:
        """Make rita a reader of the tenant who is prohibited from reading ``name``."""
        prohibition = Prohibition(
            assignee=principal_of("rita"), target=graph_of(self.iris[name]), action=Action.READ
        )
        await everyone_has_a_role(self.scene, prohibition)

    def named(self, page: ReferrerPage) -> list[str]:
        by_iri = {iri: name for name, iri in self.iris.items()}
        return [by_iri.get(item.referrer, item.referrer) for item in page.referrers]


@pytest.fixture
async def authored(scene: Scene) -> Authored:
    made = Authored(scene)
    headers = scene.headers("ada")
    author = await scene.http.post(
        f"{scene.tenant}/authors",
        json={"label": "Herbert", "description": "An author."},
        headers=headers,
    )
    assert author.status_code == 201, author.text
    made.iris["a1"] = author.json()["id"]
    for name in ("b1", "b2", "b3"):
        body = {**DUNE_BODY, "label": name, "written_by": made.iris["a1"]}
        book = await scene.http.post(f"{scene.tenant}/books", json=body, headers=headers)
        assert book.status_code == 201, book.text
        made.iris[name] = book.json()["id"]
    return made


def ordered(authored: Authored, *names: str) -> list[str]:
    """``names`` in the order of their IRIs, the order a page lists them in (the IRIs are random)."""
    return sorted(names, key=lambda name: authored.iris[name])


async def test_a_readable_referrer_says_where_to_read_it(authored: Authored) -> None:
    page = await authored.page()
    assert authored.named(page) == ordered(authored, "b1", "b2", "b3"), "the three books, by IRI"
    for item in page.referrers:
        book_id = item.referrer.rsplit("/", 1)[1]
        assert (item.referrer_class, item.referrer_slot) == ("Book", "written_by"), "class, slot"
        assert (item.referrer_rp_path, item.referrer_id) == ("books", book_id), "where it is served"
    assert (page.total, page.hidden_count, page.limit, page.offset) == (3, 0, 50, 0), "counts"


@pytest.mark.parametrize(
    ("who", "query", "window", "total", "hidden"),
    [
        pytest.param("ada", "limit=2&offset=2", slice(2, 4), 3, 0, id="a-page-of-ada"),
        pytest.param("rita", "", slice(0, 50), 2, 1, id="a-hidden-referrer"),
        pytest.param("rita", "limit=1&offset=1", slice(1, 2), 2, 1, id="a-page-after-the-hiding"),
    ],
)
async def test_pages_and_hidden_referrers_keep_their_counts(
    authored: Authored, who: str, query: str, window: slice, total: int, hidden: int
) -> None:
    if who == "rita":
        await authored.hide("b2")
    response = await authored.read(query=query, who=who)
    assert response.status_code == 200, response.text
    page = ReferrerPage.model_validate(response.json())
    readable = ordered(authored, *(("b1", "b3") if who == "rita" else ("b1", "b2", "b3")))
    assert authored.named(page) == readable[window], "the page of what is readable, by IRI"
    assert (page.total, page.hidden_count) == (total, hidden), "the counts are the whole answer's"
    if who == "rita":
        assert authored.iris["b2"] not in response.text, "the hidden book's IRI is nowhere"


async def test_a_comment_on_the_author_is_neither_listed_nor_counted(authored: Authored) -> None:
    kit = authored.scene.service.kit
    comment = str(kit.iris.mint_aggregate(authored.scene.tenant_iri, "rp-comment", "rp-comments"))
    async with kit.session(authored.scene.tenant_iri, "ada") as session:
        await session.add_graph(
            comment, annotation(comment, (v.HAS_TARGET, URIRef(authored.iris["a1"])))
        )
    page = await authored.page()
    assert (len(page.referrers), page.total, page.hidden_count) == (3, 3, 0), "the books only"


async def test_a_referrer_of_an_unserved_class_has_no_address(authored: Authored) -> None:
    kit = authored.scene.service.kit
    ghost = str(kit.iris.mint_aggregate(authored.scene.tenant_iri, "ghost", "ghosts"))
    async with kit.session(authored.scene.tenant_iri, "ada") as session:
        await session.add_graph(
            ghost,
            annotation(
                ghost, (URIRef(WRITTEN_BY), URIRef(authored.iris["a1"])), types=(URIRef(GHOST),)
            ),
        )
    page = await authored.page()
    unplaced = [item for item in page.referrers if item.referrer == ghost]
    assert len(unplaced) == 1, "listed once"
    assert (unplaced[0].referrer_rp_path, unplaced[0].referrer_id) == (None, None), "no address"
    assert page.total == 4, "counted with the books"


@pytest.mark.parametrize("target", ["nope", "b1"])
async def test_no_aggregate_of_the_route_s_class_is_not_found(
    authored: Authored, target: str
) -> None:
    authored.iris.setdefault("nope", "https://example.org/nope")
    response = await authored.read(target)
    assert_problem(response, 404, "not-found")


@pytest.mark.parametrize("target", ["a1", "missing"])
async def test_a_caller_who_sees_nothing_learns_nothing_of_existence(
    authored: Authored, target: str
) -> None:
    """probe of the matrix row 'Referrers: caller sees nothing of the aggregate' (404 against 403)."""
    authored.iris["missing"] = (
        authored.iris["a1"].rsplit("/", 1)[0] + "/00000000-0000-0000-0000-000000000000"
    )
    response = await authored.read(target, who="omar")
    problem = assert_problem(response, 404, "not-found")
    assert authored.iris["b1"] not in response.text, "no referrer is named"
    assert "total" not in response.json(), f"no counts in the refusal: {problem.type}"


@pytest.mark.parametrize(
    "query",
    [
        pytest.param("slot=written_by", id="a-filter"),
        pytest.param("absent=label", id="absent"),
        pytest.param("sort=label", id="sort"),
        pytest.param("limit=0", id="limit-out-of-range"),
        pytest.param("with=class", id="with-another-value"),
        pytest.param("with=label&with=label", id="with-twice"),
        pytest.param("with=", id="with-empty"),
    ],
)
async def test_refused_queries(authored: Authored, query: str) -> None:
    assert_problem(await authored.read(query=query), 400, "bad-query")


async def comment_on(authored: Authored, name: str) -> str:
    """Store a comment whose references name ``name``; it is a referrer with no label."""
    kit = authored.scene.service.kit
    comment = str(kit.iris.mint_aggregate(authored.scene.tenant_iri, "rp-comment", "rp-comments"))
    async with kit.session(authored.scene.tenant_iri, "ada") as session:
        await session.add_graph(
            comment, annotation(comment, (v.COMMENT_REFERENCES, URIRef(authored.iris[name])))
        )
    authored.iris["c1"] = comment
    return comment


def labels_of(authored: Authored, page: ReferrerPage) -> dict[str, str | None]:
    """The ``referrer_label`` of each listed item, by the item's name."""
    by_iri = {iri: name for name, iri in authored.iris.items()}
    return {by_iri[item.referrer]: item.referrer_label for item in page.referrers}


async def test_with_label_gives_each_referrer_its_label(authored: Authored) -> None:
    """T3, worked example 1: Ada; a comment has none; without ``with`` no item has one."""
    await comment_on(authored, "a1")
    page = await authored.page("with=label")
    assert labels_of(authored, page) == {"b1": "b1", "b2": "b2", "b3": "b3", "c1": None}, (
        "each book with its label, the comment without"
    )
    assert page.total == 4, "total counts the whole listing"
    plain = await authored.page()
    assert {item.referrer_label for item in plain.referrers} == {None}, "no label without with"


async def test_with_label_never_shows_the_label_of_a_hidden_referrer(authored: Authored) -> None:
    """T3, worked example 1: Bob; the hidden book's label is nowhere in the answer."""
    body = {**DUNE_BODY, "label": "Emma", "written_by": authored.iris["a1"]}
    book = await authored.scene.http.post(
        f"{authored.scene.tenant}/books", json=body, headers=authored.scene.headers("ada")
    )
    assert book.status_code == 201, book.text
    authored.iris["emma"] = book.json()["id"]
    await authored.hide("emma")
    response = await authored.read(query="with=label", who="rita")
    assert response.status_code == 200, response.text
    page = ReferrerPage.model_validate(response.json())
    assert labels_of(authored, page) == {"b1": "b1", "b2": "b2", "b3": "b3"}, "the readable ones"
    assert page.hidden_count == 1, "one hidden"
    assert "Emma" not in response.text, "the hidden book's label is nowhere"


async def test_with_label_labels_only_the_page(authored: Authored) -> None:
    """T3: ``limit=1&offset=1&with=label`` labels that one item."""
    page = await authored.page("limit=1&offset=1&with=label")
    expected = ordered(authored, "b1", "b2", "b3")[1]
    assert labels_of(authored, page) == {expected: expected}, "the one item, with its label"
    assert page.total == 3, "total is the whole listing's"


@pytest.mark.parametrize(
    ("query", "extra"),
    [
        pytest.param("with=label", 1, id="a-page-of-books"),
        pytest.param("offset=10&with=label", 0, id="an-empty-page"),
    ],
)
async def test_with_label_costs_one_query_and_none_for_an_empty_page(
    authored: Authored, query: str, extra: int
) -> None:
    """T3: exactly one query more with ``with=label``; none for a page with nothing to label."""
    store = authored.scene.service.store

    async def queries_of(text: str) -> int:
        before = len(store.sent("query"))  # type: ignore[attr-defined]
        await authored.page(text)
        return len(store.sent("query")) - before  # type: ignore[attr-defined]

    plain = await queries_of(query.replace("with=label", ""))
    assert await queries_of(query) == plain + extra, "the label read is the only query added"


@pytest.mark.parametrize(
    ("label", "dumped"),
    [("Dune", {"referrer_label": "Dune"}), (None, {})],
    ids=["labelled", "unlabelled"],
)
def test_a_referrer_dumps_its_label_only_when_it_has_one(
    label: str | None, dumped: dict[str, str]
) -> None:
    """T1 (D-1): ``referrer_label`` is optional and absent from the dump unless set."""
    item = Referrer(
        referrer="https://example.org/b1",
        referrer_class="Book",
        referrer_slot="written_by",
        referrer_label=label,
    )
    labels = {k: v for k, v in item.model_dump(exclude_none=True).items() if k == "referrer_label"}
    assert labels == dumped, "the label is dumped when set, and only then"


async def test_the_read_right_on_the_aggregate(authored: Authored) -> None:
    await authored.hide("a1")
    assert_problem(await authored.read(who="rita"), 403, "forbidden")


# --- registration: which classes get the route ---------------------------------------------------


async def test_a_book_has_the_route_and_nothing_refers_to_it(authored: Authored) -> None:
    response = await authored.read("b1", kind="books")
    assert response.status_code == 200, response.text
    page = ReferrerPage.model_validate(response.json())
    assert (page.referrers, page.total, page.hidden_count) == ([], 0, 0), "an empty page"


def test_a_service_written_class_has_the_route_and_no_writes(service_written_schema: Path) -> None:  # noqa: F811
    paths = ToyService(schema=service_written_schema).app.openapi()["paths"]
    assert "/libraries/{t}/book-collections/{aggregate_id}/referrers" in paths, "the route"
    assert set(paths["/libraries/{t}/book-collections"]) == {"get"}, (
        "its generic writes are not served"
    )
