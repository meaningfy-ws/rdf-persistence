"""Steps of ``referrer_labels.feature``: the referrers of an aggregate named by their labels (rp-service-api).

The shape of ``test_aggregate_referrers.py``: one toy service on the fakes, one event loop for the whole
scenario, Ada the librarian, Bob the toy scene's reader (``rita``). A book's label is its name. The ids are
drawn in increasing order, so a page lists the books in the order they were made in.
"""

import asyncio
import itertools
import re
from collections.abc import Iterator
from uuid import UUID

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Grant, Prohibition
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import Referrer, ReferrerPage
from rdf_persistence.iris.services.generated.rp_iris_services import IdKind, IdSpec
from rdf_persistence.iris.services.iri_policy import draw_id
from tests.scene import Scene, everyone_has_a_role
from tests.toy import graph_of
from tests.toy_service import DUNE_BODY, ToyService, assert_problem, principal_of

pytestmark = pytest.mark.spec(
    "rp-service-api", "The router serves an aggregate's referrers", "a bad option"
)
SPEC_SCENARIOS = {
    "Each referrer comes with its label": pytest.mark.spec(
        "rp-service-api",
        "The router serves an aggregate's referrers",
        "referrers named by their labels",
    ),
    "Without the option nothing changes": pytest.mark.spec(
        "rp-service-api", "The router serves an aggregate's referrers", "labels without the option"
    ),
    "A comment that names the author has no label": pytest.mark.spec(
        "rp-service-api", "The router serves an aggregate's referrers", "a referrer with no label"
    ),
    "A referrer the reader may not read is counted, never named": pytest.mark.spec(
        "rp-service-api",
        "The router serves an aggregate's referrers",
        "a hidden referrer is never labelled",
    ),
    "Only the page is labelled, and every page keeps its counts": pytest.mark.spec(
        "rp-service-api", "The router serves an aggregate's referrers", "pages keep their counts"
    ),
}

scenarios("referrer_labels.feature")

ADA, BOB = "ada", "rita"  # Bob is the scene's reader
NAME = r'"(?P<{}>[^"]+)"'


class World:
    """One service, its library and what the scenario has seen of it so far."""

    def __init__(self) -> None:
        counter = itertools.count(1)

        def id_source(spec: IdSpec) -> str:
            if spec.kind == IdKind.UUID4:
                return str(UUID(int=next(counter)))
            return draw_id(spec)

        self.loop = asyncio.new_event_loop()
        self.service = ToyService(id_source=id_source)
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http = self.service.client()
        self.loop.run_until_complete(self.lifespan.__aenter__())
        self.scene = self.loop.run_until_complete(Scene.set_up(self.service, self.http))
        self.iris: dict[str, str] = {}  # the name of an author, a book or a comment -> its IRI
        self.answer: httpx.Response | None = None
        self.queries: tuple[int, int] | None = (
            None  # store queries of the plain read, of the labelled one
        )

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def close(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))
        self.loop.close()

    async def make(self, path: str, name: str, body: dict) -> None:
        made = await self.http.post(
            f"{self.scene.tenant}/{path}", json=body, headers=self.scene.headers(ADA)
        )
        assert made.status_code == 201, made.text
        self.iris[name] = made.json()["id"]

    async def read(self, who: str, name: str, query: str = "") -> httpx.Response:
        ident = self.iris[name].rsplit("/", 1)[1]
        return await self.http.get(
            f"{self.scene.tenant}/authors/{ident}/referrers?{query}",
            headers=self.scene.headers(who),
        )

    async def read_counted(self, who: str, name: str, paging: str) -> httpx.Response:
        """Read the page without the labels, then with them; keep the store queries each cost."""
        store = self.service.store

        async def cost(query: str) -> tuple[httpx.Response, int]:
            before = len(store.sent("query"))  # type: ignore[attr-defined]
            answer = await self.read(who, name, query)
            return answer, len(store.sent("query")) - before  # type: ignore[attr-defined]

        _, plain = await cost(paging)
        answer, labelled = await cost("&".join(q for q in (paging, "with=label") if q))
        self.queries = (plain, labelled)
        return answer

    def page(self) -> ReferrerPage:
        assert self.answer is not None, "the referrers were read"
        assert self.answer.status_code == 200, self.answer.text
        return ReferrerPage.model_validate(self.answer.json())

    def listed(self) -> dict[str, Referrer]:
        by_iri = {iri: name for name, iri in self.iris.items()}
        return {by_iri[item.referrer]: item for item in self.page().referrers}


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


def names_in(text: str) -> list[str]:
    return re.findall(r'"([^"]+)"', text)


# --- given ---------------------------------------------------------------------------------------


@given(parsers.re(rf"Ada has a library with the author {NAME.format('name')}$"))
def _author(world: World, name: str) -> None:
    body = {"label": "Herbert", "description": "An author."}
    world.run(world.make("authors", name, body))


@given(parsers.re(rf"the books? (?P<books>.+) (?:is|are) written by {NAME.format('author')}$"))
def _books(world: World, books: str, author: str) -> None:
    for name in names_in(books):
        body = {**DUNE_BODY, "label": name, "written_by": world.iris[author]}
        world.run(world.make("books", name, body))


@given(
    parsers.re(
        rf"Ada posts a comment on {NAME.format('book')} that references {NAME.format('author')}$"
    )
)
def _comment(world: World, book: str, author: str) -> None:
    # the toy service has no comment route; the kit's collaboration is what a route would call
    kit = world.service.kit
    tenant_id = world.scene.tenant.rsplit("/", 1)[1]

    async def post() -> None:
        scene = world.scene
        held = await world.http.get(f"{scene.tenant}/grants", headers=scene.headers(ADA))
        annotate = Grant(
            assignee=principal_of(ADA), target=scene.tenant_iri, action=Action.ANNOTATE
        )
        grants = GrantSet.model_validate(held.json())
        scene.access_etag = await scene.set_grants(
            GrantSet(grants=[*(grants.grants or []), annotate])
        )
        authorised = await kit.require(
            world.scene.headers(ADA)["Authorization"], tenant_id, Action.READ
        )
        async with kit.collaboration(authorised) as collaboration:
            world.iris["comment"] = await collaboration.comment(
                world.iris[book], "see the author", references=[world.iris[author]]
            )

    world.run(post())


@given(parsers.re(rf"Bob may read the library but not the book {NAME.format('name')}$"))
def _bob_not_the_book(world: World, name: str) -> None:
    ban = Prohibition(
        assignee=principal_of(BOB), target=graph_of(world.iris[name]), action=Action.READ
    )
    world.run(everyone_has_a_role(world.scene, ban))


# --- when ----------------------------------------------------------------------------------------


@when(parsers.re(rf"(?P<who>Ada|Bob) reads the referrers of {NAME.format('name')}$"))
def _reads(world: World, who: str, name: str) -> None:
    world.answer = world.run(world.read(ADA if who == "Ada" else BOB, name))


@when(
    parsers.re(rf"(?P<who>Ada|Bob) reads the referrers of {NAME.format('name')} with their labels$")
)
def _reads_labelled(world: World, who: str, name: str) -> None:
    world.answer = world.run(world.read_counted(ADA if who == "Ada" else BOB, name, ""))


@when(
    parsers.re(
        rf"(?P<who>Ada|Bob) reads the referrers of {NAME.format('name')} with their labels, "
        r"a page of (?P<limit>\d+) from (?P<offset>\d+)$"
    )
)
def _reads_a_page(world: World, who: str, name: str, limit: str, offset: str) -> None:
    paging = f"limit={limit}&offset={offset}"
    world.answer = world.run(world.read_counted(ADA if who == "Ada" else BOB, name, paging))


@when(
    parsers.re(
        rf"(?P<who>Ada|Bob) reads the referrers of {NAME.format('name')} with the query {NAME.format('query')}$"
    )
)
def _reads_with_query(world: World, who: str, name: str, query: str) -> None:
    world.answer = world.run(world.read(ADA if who == "Ada" else BOB, name, query))


# --- then ----------------------------------------------------------------------------------------


@then(parsers.re(r'she gets the books (?P<books>"[^"]+" and "[^"]+"), each with its label$'))
def _gets_labelled(world: World, books: str) -> None:
    listed = world.listed()
    assert sorted(listed) == sorted(names_in(books)), "the page lists these books"
    assert {n: item.referrer_label for n, item in listed.items()} == {n: n for n in listed}, (
        "each book comes with its label"
    )


@then(parsers.re(r'she gets the books (?P<books>"[^"]+" and "[^"]+")$'))
def _gets(world: World, books: str) -> None:
    assert sorted(world.listed()) == sorted(names_in(books)), "the page lists these books"


@then("no referrer carries a label")
def _no_label(world: World) -> None:
    assert [i.referrer_label for i in world.page().referrers] == [None, None], "no label"
    assert "referrer_label" not in (world.answer.text if world.answer else ""), "not even a key"


@then("the store was asked one query more than for the same read without labels")
def _one_query_more(world: World) -> None:
    assert world.queries is not None, "the read was counted"
    plain, labelled = world.queries
    assert labelled == plain + 1, "the label read is the only query added"


@then("the comment is listed without a label")
def _comment_unlabelled(world: World) -> None:
    item = world.listed()["comment"]
    assert (item.referrer_class, item.referrer_label) == ("ReviewComment", None), (
        "a comment has no label, and reads as the toy's extension of Comment"
    )


@then("the books keep their labels")
def _books_labelled(world: World) -> None:
    books = {n: i.referrer_label for n, i in world.listed().items() if n != "comment"}
    assert books == {"Dune": "Dune", "Emma": "Emma"}, "each book has its label"


@then(parsers.re(rf"he gets the book {NAME.format('name')} with its label$"))
def _he_gets(world: World, name: str) -> None:
    assert {n: i.referrer_label for n, i in world.listed().items()} == {name: name}, (
        "the one readable book, with its label"
    )


PAGES = {  # what a page of the outline holds: the books, and the extra store queries the labels cost
    "the first two, with labels": (["Dune", "Emma"], 1),
    "the third, with its label": (["Solaris"], 1),
    "no book, and no label is read": ([], 0),
}


@then(
    parsers.re(
        r"she gets (?P<page>the first two, with labels|the third, with its label|no book, and no label is read)$"
    )
)
def _gets_page(world: World, page: str) -> None:
    books, extra = PAGES[page]
    listed = world.listed()
    assert list(listed) == books, "the page lists these books, by IRI"
    assert {n: i.referrer_label for n, i in listed.items()} == {n: n for n in books}, "their labels"
    assert world.queries is not None, "the read was counted"
    assert world.queries[1] == world.queries[0] + extra, (
        "the labels cost a query only for a page with books"
    )


@then(parsers.parse("the total is {total:d} and the hidden count is {hidden:d}"))
def _total_and_hidden(world: World, total: int, hidden: int) -> None:
    page = world.page()
    assert page.total == total, "the total counts the readable referrers"
    assert page.hidden_count == hidden, "the hidden count is the referrers the reader may not read"


@then(parsers.parse("the hidden count is {hidden:d}"))
def _hidden(world: World, hidden: int) -> None:
    assert world.page().hidden_count == hidden, "the hidden referrer is counted"


@then(parsers.re(rf"{NAME.format('name')} is nowhere in the answer$"))
def _nowhere(world: World, name: str) -> None:
    assert world.answer is not None, "the referrers were read"
    assert name not in world.answer.text, "its label is nowhere in the answer"
    assert world.iris[name] not in world.answer.text, "nor is its IRI"


@then("the answer is 400 bad-query")
def _bad_query(world: World) -> None:
    assert world.answer is not None, "the referrers were read"
    assert_problem(world.answer, 400, "bad-query")
