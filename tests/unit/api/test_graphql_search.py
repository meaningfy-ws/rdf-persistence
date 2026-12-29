"""``rpLookup`` and ``rpSearch``: REST's hits and bounds, and a hit as its aggregate (graphql-rest-coverage D-11, D-14)."""

from typing import Any

import httpx
import pytest

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from tests.scene import Scene, ban_reading
from tests.toy import graph_of
from tests.toy_service import ADA, DUNE_BODY, OMAR, RITA, principal_of
from tests.unit.api.graphql_writes import library, made, post, problems, same_problem

ACROSS = "GraphQL looks up and searches across classes"
SAME_HITS = pytest.mark.spec("rp-graphql-surface", ACROSS, "the same hits as the HTTP API")
AS_AGGREGATE = pytest.mark.spec("rp-graphql-surface", ACROSS, "a hit read as its aggregate")
REFUSED = pytest.mark.spec("rp-graphql-surface", ACROSS, "a text the HTTP API refuses")

# each field, with the last part of REST's path for it
LOOKUP = ("rpLookup", "rp-lookup")
SEARCH = ("rpSearch", "rp-search")
BOTH = pytest.mark.parametrize(("field", "path"), [LOOKUP, SEARCH], ids=["lookup", "search"])

HIT = "iri type rp_path id label"
TYPED = "{ items { iri aggregate { id ... on Book { label } } } }"
NINE_WORDS = "a b c d e f g h i"


def query_of(field: str, keys: str = "") -> str:
    """The query of ``field`` with each argument it takes as a variable; every key of REST's page by default."""
    kinds = {"text": "String!", "types": "[String!]", "limit": "Int"}
    page = f"{{ items {{ {HIT} }} }}"
    if field == "rpSearch":
        kinds |= {"lang": "String", "offset": "Int"}
        page = f"{{ next_offset items {{ {HIT} }} }}"
    declared = ", ".join(f"${name}: {kind}" for name, kind in kinds.items())
    given = ", ".join(f"{name}: ${name}" for name in kinds)
    return f"query({declared}) {{ {field}({given}) {keys or page} }}"


async def by_rest(scene: Scene, path: str, who: str = ADA, **asked: Any) -> httpx.Response:
    """REST's answer to the arguments of a field: its ``types`` are REST's repeated ``type``."""
    params = {"type" if name == "types" else name: value for name, value in asked.items()}
    return await scene.http.get(f"{scene.tenant}/{path}", params=params, headers=scene.headers(who))


async def rest_page(scene: Scene, path: str, **asked: Any) -> dict[str, Any]:
    """REST's page as GraphQL says it: a key REST leaves out is null."""
    answer = await by_rest(scene, path, **asked)
    assert answer.status_code == 200, answer.text
    page = answer.json()
    page["items"] = [{"label": None, **item} for item in page["items"]]
    return {"next_offset": None, **page} if path == SEARCH[1] else page


async def deserts(scene: Scene) -> dict[str, str]:
    """Two books, a pamphlet and two terms, one English and one French, that hold "desert"; the IRI of each by its name."""

    async def term(lang: str) -> str:
        labels = [{"@value": f"Desert {lang}", "@language": lang}]
        body = {"label": "t", "description": "d", "term_labels": labels}
        return await made(scene, "terms", body)

    return {
        "song": await made(scene, "books", {**DUNE_BODY, "label": "Desert Song"}),
        "exact": await made(scene, "books", {**DUNE_BODY, "label": "Desert"}),
        "guide": await made(
            scene, "pamphlets", {"label": "Guide", "description": "A desert guide."}
        ),
        "en": await term("en"),
        "fr": await term("fr"),
    }


async def many(scene: Scene) -> None:
    """One pamphlet more than a page holds by default, all of one word."""
    for at in range(21):
        await made(scene, "pamphlets", {"label": f"Leaflet {at}", "description": "d"})


@SAME_HITS
@BOTH
@pytest.mark.parametrize(
    ("asked", "count"),
    [({}, 5), ({"types": ["books"]}, 2), ({"types": ["pamphlets", "terms"]}, 3), ({"limit": 2}, 2)],
    ids=["every-class", "one-class", "two-classes", "a-limit"],
)
async def test_the_hits_are_rest_s_in_rest_s_order(
    field: str, path: str, asked: dict[str, Any], count: int
) -> None:
    async with library() as scene:
        await deserts(scene)
        expected = await rest_page(scene, path, text="desert", **asked)
        assert len(expected["items"]) == count, "the premise: what the text finds"
        answer = await post(scene, query_of(field), text="desert", **asked)
        assert answer == {"data": {field: expected}}, "each key of each hit, in order"


@SAME_HITS
@pytest.mark.parametrize(
    ("field", "path", "nulls"),
    [
        (*LOOKUP, {"types": None, "limit": None}),
        (*SEARCH, {"types": None, "limit": None, "lang": None, "offset": None}),
    ],
    ids=["lookup", "search"],
)
async def test_an_argument_left_out_or_null_is_rest_s_default(
    field: str, path: str, nulls: dict[str, None]
) -> None:
    async with library() as scene:
        await many(scene)
        expected = await rest_page(scene, path, text="leaflet")
        assert len(expected["items"]) == 20, "the premise: the default page is not all"
        for given in ({}, nulls):
            answer = await post(scene, query_of(field), text="leaflet", **given)
            assert answer == {"data": {field: expected}}, f"the default page with {given}"


@SAME_HITS
async def test_a_search_in_a_language_is_rest_s() -> None:
    async with library() as scene:
        iris = await deserts(scene)
        expected = await rest_page(scene, SEARCH[1], text="desert", lang="en")
        found = {item["iri"] for item in expected["items"]}
        assert found == set(iris.values()) - {iris["fr"]}, "the premise: no hit in French"
        answer = await post(scene, query_of("rpSearch"), text="desert", lang="en")
        assert answer == {"data": {"rpSearch": expected}}, "the hits of the language"


@SAME_HITS
async def test_the_next_offset_of_a_search_reads_the_page_after_it() -> None:
    async with library() as scene:
        await deserts(scene)
        whole = (await rest_page(scene, SEARCH[1], text="desert"))["items"]
        listed: list[dict[str, Any]] = []
        offset, offsets = 0, []
        while offset is not None:
            asked = {"text": "desert", "limit": 2, "offset": offset}
            page = (await post(scene, query_of("rpSearch"), **asked))["data"]["rpSearch"]
            assert page == await rest_page(scene, SEARCH[1], **asked), f"REST's page at {offset}"
            listed += page["items"]
            offset = page["next_offset"]
            offsets.append(offset)
        assert offsets == [2, 4, None], "null on the last page"
        assert listed == whole, "the pages hold each hit once, in order"


@AS_AGGREGATE
@BOTH
async def test_a_hit_leads_to_its_aggregate_and_each_read_counts(field: str, path: str) -> None:
    async with library(max_aggregates=3) as scene:
        await deserts(scene)
        asked = {"text": "desert", "types": ["books"]}
        hits = (await rest_page(scene, path, **asked))["items"]
        items: list[dict[str, Any]] = [
            {"iri": hit["iri"], "aggregate": {"id": hit["iri"], "label": hit["label"]}}
            for hit in hits
        ]
        assert len(items) == 2, "the premise: two books"
        answer = await post(scene, query_of(field, TYPED), **asked)
        assert answer == {"data": {field: {"items": items}}}, "one for the page, one for each book"
        scene.service.kit.toolkit.graphql.max_aggregates = 2
        answer = await post(scene, query_of(field, TYPED), **asked)
        items[1]["aggregate"] = None
        assert answer["data"] == {field: {"items": items}}, "the hits stand"
        assert problems(answer) == [([field, "items", 1, "aggregate"], "bad-query")], "the budget's"


@AS_AGGREGATE
@BOTH
async def test_a_page_with_no_aggregate_selected_counts_one(field: str, path: str) -> None:
    async with library(max_aggregates=1) as scene:
        await deserts(scene)
        expected = await rest_page(scene, path, text="desert")
        answer = await post(scene, query_of(field), text="desert")
        assert answer == {"data": {field: expected}}, "the hits cost no read of their own"


@SAME_HITS
@BOTH
async def test_a_book_the_caller_may_not_read_is_no_hit(field: str, path: str) -> None:
    async with library() as scene:
        iris = await deserts(scene)
        await ban_reading(scene, iris["exact"])
        asked = {"text": "desert", "types": ["books"]}
        for who, names in ((RITA, {"exact", "song"}), (ADA, {"song"})):
            answer = await post(scene, query_of(field, TYPED), headers=scene.headers(who), **asked)
            assert "errors" not in answer, answer
            items = answer["data"][field]["items"]
            shown = {iris[name] for name in names}
            assert {item["iri"] for item in items} == shown, f"the hits of {who}"
            assert {item["aggregate"]["id"] for item in items} == shown, f"typed for {who}"


@REFUSED
@BOTH
async def test_a_caller_who_reads_one_book_only_gets_rest_s_problem(field: str, path: str) -> None:
    async with library() as scene:
        ada = Grant(assignee=principal_of(ADA), target=scene.tenant_iri, role="librarian")
        book = graph_of(scene.book_iri)
        omar = Grant(assignee=principal_of(OMAR), target=book, action=Action.READ)
        await scene.set_grants(GrantSet(grants=[ada, omar]))
        read = await scene.http.get(scene.book, headers=scene.headers(OMAR))
        assert read.status_code == 200, "the premise: omar reads the book"
        answer = await post(scene, query_of(field, TYPED), headers=scene.headers(OMAR), text="Dune")
        assert answer["data"] == {field: None}, "the field is null"
        assert problems(answer) == [([field], "not-found")], "the refusal is on the field"
        same_problem(answer, await by_rest(scene, path, OMAR, text="Dune"))


@REFUSED
@pytest.mark.parametrize(
    ("field", "path", "asked"),
    [
        (*LOOKUP, {"text": ""}),
        (*LOOKUP, {"text": "a" * 201}),
        (*LOOKUP, {"limit": 0}),
        (*LOOKUP, {"limit": 201}),
        (*LOOKUP, {"types": ["books", "Book"]}),
        (*LOOKUP, {"types": []}),
        (*SEARCH, {"text": ""}),
        (*SEARCH, {"text": " "}),
        (*SEARCH, {"text": "a" * 201}),
        (*SEARCH, {"text": NINE_WORDS}),
        (*SEARCH, {"limit": 0}),
        (*SEARCH, {"limit": 201}),
        (*SEARCH, {"offset": -1}),
        (*SEARCH, {"offset": 981, "limit": 20}),
        (*SEARCH, {"lang": "en_GB"}),
        (*SEARCH, {"types": ["books", "Book"]}),
        (*SEARCH, {"types": []}),
    ],
)
async def test_what_rest_refuses_is_refused_with_its_problem(
    field: str, path: str, asked: dict[str, Any]
) -> None:
    asked = {"text": "Dune", **asked}
    async with library() as scene:
        answer = await post(scene, query_of(field), **asked)
        assert answer["data"] == {field: None}, "the field is null"
        assert problems(answer) == [([field], "bad-query")], "the refusal is on the field"
        status = answer["errors"][0]["extensions"]["problem"]["status"]
        assert status == 400, "with the status of a bad query"
        if asked.get("types") != []:  # which no query string can say
            same_problem(answer, await by_rest(scene, path, **asked))


@SAME_HITS
@pytest.mark.parametrize(
    ("field", "path", "asked"),
    [
        (*LOOKUP, {"text": " "}),
        (*LOOKUP, {"text": "a" * 200}),
        (*LOOKUP, {"limit": 1}),
        (*LOOKUP, {"limit": 200}),
        (*SEARCH, {"text": "a" * 200}),
        (*SEARCH, {"text": f"{NINE_WORDS[:-2]} A"}),
        (*SEARCH, {"limit": 1}),
        (*SEARCH, {"limit": 200}),
        (*SEARCH, {"offset": 980, "limit": 20}),
        (*SEARCH, {"lang": "en-GB"}),
    ],
)
async def test_a_value_at_the_edge_is_answered_as_rest_does(
    field: str, path: str, asked: dict[str, Any]
) -> None:
    asked = {"text": "Dune", **asked}
    async with library() as scene:
        expected = await rest_page(scene, path, **asked)
        answer = await post(scene, query_of(field), **asked)
        assert answer == {"data": {field: expected}}, "REST's page, and no refusal"
