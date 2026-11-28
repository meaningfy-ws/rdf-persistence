"""Attacks on ``DocumentApi.members`` (task 1.3): the visibility boundary, DEC-3 and DEC-6, the route class,
collections of collections, the query parser, ``Accept`` and the JSON-LD page.

The route is wired on ``shelves`` by the helpers of ``test_collection_members_route``; the fixture is its
worked example (``root`` holds ``b1`` and ``mid``; ``mid`` holds ``b2``, ``b3``, ``leaf``; ``leaf`` holds
``b4``, ``b5``; ``b6`` was named in ``root`` and deleted). ``rita`` stands for the reader who is prohibited.
"""

from dataclasses import dataclass

import httpx
import pytest

from rdf_persistence.access.domain.generated.rp_access import Action, Prohibition
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import MemberPage
from rdf_persistence.core.domain.media import JSON, JSON_LD
from tests.scene import Scene, everyone_has_a_role
from tests.toy import graph_of
from tests.toy_service import DUNE_BODY, ToyService, assert_problem, principal_of

SHELF = {"label": "Shelf", "description": "A shelf.", "member_class": "Book", "nests": True}
MEMBERS = "members"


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
        """``names`` in the order of their IRIs, the order a page lists them in."""
        return sorted(names, key=lambda name: self.iris[name])

    def named(self, page: MemberPage) -> list[str]:
        by_iri = {iri: name for name, iri in self.iris.items()}
        return [by_iri[item["id"]] for item in page.items]


@pytest.fixture
async def library(scene: Scene, service: ToyService) -> Library:
    http, headers = scene.http, scene.headers("ada")

    async def make(path: str, body: dict) -> str:
        made = await http.post(f"{scene.tenant}/{path}", json=body, headers=headers)
        assert made.status_code == 201, made.text
        return made.json()["id"]

    iris: dict[str, str] = {}
    for name in ("b1", "b2", "b3", "b4", "b5", "b6"):
        iris[name] = await make("books", {**DUNE_BODY, "label": name})
    iris["leaf"] = await make("shelves", {**SHELF, "has_part": [iris["b4"], iris["b5"]]})
    iris["mid"] = await make(
        "shelves", {**SHELF, "has_part": [iris["b2"], iris["b3"], iris["leaf"]]}
    )
    iris["root"] = await make(
        "shelves", {**SHELF, "has_part": [iris["b1"], iris["b6"], iris["mid"]]}
    )
    gone = iris["b6"].rsplit("/", 1)[1]
    book = await http.get(f"{scene.tenant}/books/{gone}", headers=headers)
    deleted = await http.delete(
        f"{scene.tenant}/books/{gone}", headers={**headers, "If-Match": book.headers["etag"]}
    )
    assert deleted.status_code == 204, deleted.text
    return Library(scene, iris)


COLLECTION_OF_SHELVES = {"label": "All", "description": "All.", "member_class": "Shelf"}
SHELVES_OF_BOOKS = {"label": "S", "description": "S.", "member_class": "Book"}


async def post(library: Library, path: str, body: dict) -> str:
    made = await library.scene.http.post(
        f"{library.scene.tenant}/{path}", json=body, headers=library.scene.headers("ada")
    )
    assert made.status_code == 201, made.text
    return made.json()["id"]


async def walk(library: Library, query: str, who: str, limit: int, accept: str) -> list:
    """Every page of the collection ``root`` at ``limit``, as responses."""
    answers, offset = [], 0
    while True:
        response = await library.read(
            "root", f"{query}&limit={limit}&offset={offset}", who=who, Accept=accept
        )
        assert response.status_code == 200, response.text
        answers.append(response)
        offset += limit
        if offset >= 20:  # the tree holds fewer than 20 members
            return answers


# the visibility boundary, DEC-3


@pytest.mark.parametrize("accept", [JSON, JSON_LD])
@pytest.mark.parametrize("limit", [1, 2, 3, 50])
@pytest.mark.parametrize("hidden", ["b3", "leaf"])
async def test_a_hidden_member_is_on_no_page_and_the_counts_never_move(
    library: Library, hidden: str, limit: int, accept: str
) -> None:
    await library.hide(hidden)
    answers = await walk(library, "deep=true", "rita", limit, accept)
    pages = [MemberPage.model_validate(a.json()) if accept == JSON else None for a in answers]
    assert all(library.iris[hidden] not in a.text for a in answers), "its IRI is in no answer"
    if accept == JSON:
        listed = [name for page in pages for name in library.named(page)]
        assert hidden not in listed, "it is on no page"
        assert len(listed) == len(set(listed)), "no member twice across pages"
        counts = {(page.total, page.hidden_count) for page in pages}
        assert len(counts) == 1, f"total and hidden_count are one pair on every page: {counts}"
        assert next(iter(counts))[1] == 1, "the hidden one is counted"


async def test_a_member_hidden_and_deleted_stays_in_hidden_count(library: Library) -> None:
    await library.hide("b6")
    page = await library.page("root", who="rita")
    assert (page.total, page.hidden_count) == (2, 1), "DEC-6 exception: counted, not listed"
    assert library.iris["b6"] not in page.model_dump_json(), "its IRI is not in the answer"


async def test_a_deleted_member_the_caller_may_read_is_not_hidden(library: Library) -> None:
    page = await library.page("root", who="rita")
    assert (page.total, page.hidden_count) == (2, 0), "not listed, not in total, not hidden"


# the route class


async def test_an_id_that_holds_nothing_is_not_found(library: Library) -> None:
    response = await library.scene.http.get(
        f"{library.scene.tenant}/shelves/no-such-shelf/{MEMBERS}",
        headers=library.scene.headers("ada"),
    )
    assert_problem(response, 404, "not-found")


@pytest.mark.parametrize(
    "headers",
    [
        pytest.param({"Accept": JSON}, id="no-token"),
        pytest.param({"Authorization": "Bearer garbage"}, id="bad-token"),
    ],
)
async def test_no_or_bad_token_is_refused(library: Library, headers: dict[str, str]) -> None:
    response = await library.scene.http.get(library.url("root"), headers=headers)
    assert_problem(response, 401, "invalid-token")


# collections of collections


async def collection_of_shelves(library: Library) -> None:
    s1 = await post(
        library, "shelves", SHELVES_OF_BOOKS | {"label": "S1", "has_part": [library.iris["b1"]]}
    )
    s2 = await post(
        library, "shelves", SHELVES_OF_BOOKS | {"label": "S2", "has_part": [library.iris["b2"]]}
    )
    allshelves = await post(library, "shelves", COLLECTION_OF_SHELVES | {"has_part": [s1, s2]})
    library.iris.update({"s1": s1, "s2": s2, "all": allshelves})


async def test_each_item_renders_in_its_own_class(library: Library) -> None:
    await collection_of_shelves(library)
    page = await library.page("all", "deep=true")
    by_name = dict(zip(library.named(page), (i["type"] for i in page.items), strict=True))
    assert by_name == {"s1": "Shelf", "s2": "Shelf", "b1": "Book", "b2": "Book"}, "own classes"
    assert page.total == 4, "shelves and books are all members"


async def test_a_deep_read_counts_an_unreadable_sub_collection_once_and_does_not_enter_it(
    library: Library,
) -> None:
    await collection_of_shelves(library)
    await library.hide("s1")
    response = await library.read("all", "deep=true", who="rita")
    assert response.status_code == 200, response.text
    page = MemberPage.model_validate(response.json())
    assert library.named(page) == library.ordered("s2", "b2"), "s1 and its book are not listed"
    assert page.hidden_count == 1, "s1 is counted once"
    assert library.iris["s1"] not in response.text, "its IRI is nowhere"


# the query parser


@pytest.mark.parametrize(
    "query",
    [
        pytest.param("deep=", id="deep-empty"),
        pytest.param("deep=True", id="deep-capital"),
        pytest.param("deep=1", id="deep-one"),
        pytest.param("deep=true&deep=true", id="deep-twice-alike"),
        pytest.param("limit=abc", id="limit-letters"),
        pytest.param("limit=1.5", id="limit-fraction"),
        pytest.param("limit=-1", id="limit-negative"),
        pytest.param("limit=201", id="limit-over-the-page"),
        pytest.param("limit=", id="limit-empty"),
        pytest.param("offset=abc", id="offset-letters"),
        pytest.param("offset=-1", id="offset-negative"),
        pytest.param("offset=99999999999999999999", id="offset-huge"),
        pytest.param("limit=1&limit=2", id="limit-twice"),
        pytest.param("offset=1&offset=2", id="offset-twice"),
        pytest.param("sort=label&sort=id", id="sort-twice"),
        pytest.param("label~=x", id="contains-filter"),
    ],
)
async def test_the_query_edges_are_refused(library: Library, query: str) -> None:
    assert_problem(await library.read("root", query), 400, "bad-query")


@pytest.mark.parametrize(
    "query",
    [
        pytest.param("deep=false", id="deep-false"),
        pytest.param("limit=200", id="limit-at-the-page"),
        pytest.param("limit=1", id="limit-one"),
        pytest.param("offset=0", id="offset-zero"),
        pytest.param("unknown", id="bare-name"),
    ],
)
async def test_the_query_edges_that_are_taken(library: Library, query: str) -> None:
    response = await library.read("root", query)
    assert response.status_code in (200, 400), response.text
    if query != "unknown":
        assert response.status_code == 200, response.text


async def test_an_offset_at_the_bound_is_an_empty_page_with_the_total(library: Library) -> None:
    page = await library.page("root", "offset=10000")
    assert (page.items, page.total) == ([], 2), "empty, same total"


# Accept


@pytest.mark.parametrize(
    ("accept", "status", "media"),
    [
        pytest.param("*/*", 200, JSON, id="any"),
        pytest.param("application/json", 200, JSON, id="json"),
        pytest.param("application/ld+json", 200, JSON_LD, id="json-ld"),
        pytest.param("application/*", 200, JSON, id="application-any"),
        pytest.param("application/json;q=0", 406, None, id="json-refused"),
        pytest.param("application/json;q=0, application/ld+json", 200, JSON_LD, id="json-ld-only"),
        pytest.param("text/turtle", 406, None, id="turtle"),
        pytest.param("text/turtle, */*;q=0.1", 200, JSON, id="turtle-then-any"),
        pytest.param("", 200, JSON, id="empty"),
        pytest.param("garbage", 406, None, id="garbage"),
    ],
)
async def test_accept_edges(library: Library, accept: str, status: int, media: str | None) -> None:
    response = await library.read("root", Accept=accept)
    assert response.status_code == status, response.text
    if media:
        assert response.headers["content-type"].split(";")[0] == media, "the media type"
    else:
        assert_problem(response, 406, "not-acceptable")


async def test_the_json_ld_page(library: Library) -> None:
    response = await library.read("root", Accept=JSON_LD)
    body = response.json()
    assert response.headers["vary"].lower() == "accept", "Vary: Accept"
    assert (body["total"], body["hidden_count"]) == (2, 0), "the counts"
    assert len(body["items"]) == 2, "the items"
    assert all("@context" in item or "@id" in item or "id" in item for item in body["items"]), (
        "each item is a document"
    )
