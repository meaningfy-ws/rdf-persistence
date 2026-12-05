"""What a reader who may not read a member sees of ``DocumentApi.members``: the visibility boundary (DEC-3,
DEC-6), collections of collections and the token gate; the file keeps its name from task 1.3, the attack.

The fixture is the worked example of ``collection_members_library``; the route's own behaviour is in
``test_collection_members_route``, the query string's edges in ``test_member_query``, ``Accept`` in
``test_negotiation``.
"""

import pytest

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import MemberPage
from rdf_persistence.core.domain.media import JSON, JSON_LD
from tests.toy_service import assert_problem, body_of, nesting_shelf
from tests.unit.api.collection_members_library import Library, build_library

pytestmark = pytest.mark.spec("rp-identity", "Every request carries a valid token")

WALK_BOUND = (
    10  # offsets walked: the worked example holds five books and two shelves, fewer than this
)


@pytest.fixture
async def library(scene) -> Library:
    return await build_library(scene)


# the visibility boundary, DEC-3


@pytest.mark.spec(
    "rp-service-api",
    "The router serves a collection's members",
    "paging after the walk",
    confidence="medium",
    part=True,
)
@pytest.mark.parametrize("limit", [1, 3])
@pytest.mark.parametrize("hidden", ["b3", "leaf"])
async def test_a_hidden_member_is_on_no_page_and_the_counts_never_move(
    library: Library, hidden: str, limit: int
) -> None:
    await library.hide(hidden)
    answers = [
        await library.read("root", f"deep=true&limit={limit}&offset={offset}", who="rita")
        for offset in range(0, WALK_BOUND, limit)
    ]
    assert {a.status_code for a in answers} == {200}, "every page is served"
    pages = [MemberPage.model_validate(a.json()) for a in answers]
    listed = [name for page in pages for name in library.named(page)]
    assert library.iris[hidden] not in "".join(a.text for a in answers), "its IRI is in no answer"
    assert hidden not in listed, "it is on no page"
    assert len(listed) == len(set(listed)), "no member twice across pages"
    assert {(p.total, p.hidden_count) for p in pages} == {(pages[0].total, 1)}, (
        "total and hidden_count are one pair on every page, the hidden one counted"
    )


@pytest.mark.spec("rp-service-api", "The router serves a collection's members", "a hidden member")
async def test_the_json_ld_page_hides_the_hidden_member_too(library: Library) -> None:
    await library.hide("b3")
    response = await library.read("root", "deep=true", who="rita", Accept=JSON_LD)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].split(";")[0] == JSON_LD, "the media type"
    body = response.json()
    assert library.iris["b3"] not in response.text, "its IRI is nowhere in the answer"
    assert (body["total"], body["hidden_count"]) == (4, 1), "the counts of the whole walk"
    assert len(body["items"]) == 4, "the readable members, each a document"


@pytest.mark.spec("rp-service-api", "The router serves a collection's members", confidence="medium")
async def test_a_member_hidden_and_deleted_stays_in_hidden_count(library: Library) -> None:
    await library.hide("b6")
    page = await library.page("root", who="rita")
    assert (page.total, page.hidden_count) == (2, 1), "DEC-6 exception: counted, not listed"
    assert library.iris["b6"] not in page.model_dump_json(), "its IRI is not in the answer"


# the token gate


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
    """``all`` holds the shelves ``s1`` (holding ``b1``) and ``s2`` (holding ``b2``)."""
    iris = library.iris
    for name, book in (("s1", "b1"), ("s2", "b2")):
        iris[name] = await library.make(
            "shelves", body_of(nesting_shelf(name.upper(), [iris[book]], nests=False))
        )
    iris["all"] = await library.make(
        "shelves",
        body_of(nesting_shelf("All", [iris["s1"], iris["s2"]], member_class="Shelf", nests=False)),
    )


@pytest.mark.spec("rp-service-api", "The router serves a collection's members")
async def test_each_item_renders_in_its_own_class(library: Library) -> None:
    await collection_of_shelves(library)
    page = await library.page("all", "deep=true")
    by_name = dict(zip(library.named(page), (i["type"] for i in page.items), strict=True))
    assert by_name == {"s1": "Shelf", "s2": "Shelf", "b1": "Book", "b2": "Book"}, "own classes"
    assert page.total == 4, "shelves and books are all members"


@pytest.mark.spec("rp-service-api", "The router serves a collection's members", "a hidden level")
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
