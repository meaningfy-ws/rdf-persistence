"""Attacks on ``rpLookup`` and ``rpSearch``: hostile arguments, hidden data and budgets (graphql-rest-coverage D-11, D-14).

``graphql_parity.feature`` holds the callers and the pages of both fields; here is what no row can say.
"""

from typing import Any

import pytest

from tests.feature.protected_slots_steps import policy_with
from tests.scene import Scene
from tests.toy_service import ADA, DUNE_BODY, RITA
from tests.unit.api.graphql_attacks import HOSTILE, second_tenant, stored_text
from tests.unit.api.graphql_writes import library, made, post, problems, same_problem, version_of

ACROSS = "GraphQL looks up and searches across classes"
SAME_HITS = pytest.mark.spec("rp-graphql-surface", ACROSS, "the same hits as the HTTP API")
AS_AGGREGATE = pytest.mark.spec("rp-graphql-surface", ACROSS, "a hit read as its aggregate")
REFUSED = pytest.mark.spec("rp-graphql-surface", ACROSS, "a text the HTTP API refuses")

PATHS = {"rpLookup": "rp-lookup", "rpSearch": "rp-search"}
KINDS = {"text": "String!", "types": "[String!]", "limit": "Int", "lang": "String", "offset": "Int"}
HIT = "iri type rp_path id label"
LABELLED = "{ items { iri aggregate { id ... on Book { label } } } }"
# beside HOSTILE: signs of a string, a comment, an IRI and a regular expression
SIGNS = [
    '"',
    "\\",
    "'''",
    '"""',
    "}",
    "#",
    "# Dune",
    ">",
    "\r\n",
    "Dune\x00",
    ".*",
    "^D",
    "D[u]ne",
    "$text",
]
WHOLE_GRAPH = "GRAPH ?g { ?s ?p ?o }"


def query_of(field: str, asked: dict[str, Any], keys: str = "") -> str:
    """``field`` with each argument of ``asked`` as a variable, and every key of REST's page by default."""
    declared = ", ".join(f"${name}: {KINDS[name]}" for name in asked)
    given = ", ".join(f"{name}: ${name}" for name in asked)
    more = "next_offset " if field == "rpSearch" else ""
    return f"query({declared}) {{ {field}({given}) {keys or f'{{ {more}items {{ {HIT} }} }}'} }}"


async def as_rest(
    scene: Scene, field: str, who: str = ADA, **asked: Any
) -> list[dict[str, Any]] | None:
    """The hits of ``field`` once they are seen to be REST's; None where both refuse with one problem."""
    headers = scene.headers(who)
    params = {"type" if name == "types" else name: value for name, value in asked.items()}
    url = f"{scene.tenant}/{PATHS[field]}"
    rest = await scene.http.get(url, params=params, headers=headers)
    answer = await post(scene, query_of(field, asked), headers=headers, **asked)
    if rest.status_code != 200:
        assert rest.status_code == 400, f"{asked!r}: a refusal, not a fault: {rest.text}"
        assert answer["data"] == {field: None}, f"{asked!r}: refused as REST refuses it"
        same_problem(answer, rest)
        return None
    page = rest.json()
    page["items"] = [{"label": None, **item} for item in page["items"]]
    expected = {"next_offset": None, **page} if field == "rpSearch" else page
    assert answer == {"data": {field: expected}}, f"{asked!r}: REST's page"
    return page["items"]


@SAME_HITS
@pytest.mark.parametrize("field", PATHS)
async def test_a_hostile_text_finds_what_rest_finds(field: str) -> None:
    async with library() as scene:
        assert await as_rest(scene, field, text="Dune"), "the premise: a plain text finds the book"
        for text in (*HOSTILE, *SIGNS):
            assert not await as_rest(scene, field, text=text), (
                f"{text!r} is a text, and in no title"
            )
            if field == "rpSearch":
                assert await as_rest(scene, field, text="Dune", lang=text or '"') is None, (
                    f"{text!r} is no language"
                )
        for text in (r"\ud800", r"\u{D800}"):
            answer = await post(scene, f'{{ {field}(text: "{text}") {{ items {{ iri }} }} }}')
            assert "data" not in answer or answer["data"] is None, f"{text} is no text: {answer}"


@SAME_HITS
async def test_a_text_in_a_closed_slot_leaves_no_trace() -> None:
    async with library(toy_args={"rules": policy_with("label")}) as scene:
        book = {**DUNE_BODY, "label": "Zanzibar", "description": "Quiet."}
        iri = await made(scene, "books", book)
        shown = await made(scene, "pamphlets", {"label": "Zanzibar map", "description": "d"})
        for field in PATHS:
            for asked in ({}, {"types": ["books", "pamphlets"]}, {"limit": 1}):
                hits = await as_rest(scene, field, RITA, text="zanzibar", **asked)
                assert [hit["iri"] for hit in hits or []] == [shown], f"{field} with {asked}"
            assert await as_rest(scene, field, RITA, text="zanzibar", types=["books"]) == []
            hits = await as_rest(scene, field, text="zanzibar")
            assert [hit["iri"] for hit in hits or []] == [iri, shown], "the premise: ada finds both"
        (hit,) = await as_rest(scene, "rpSearch", RITA, text="quiet") or []
        assert (hit["iri"], hit["label"]) == (iri, None), "found by an open slot, with no label"
        asked = {"text": "quiet"}
        query = query_of("rpSearch", asked, LABELLED)
        answer = await post(scene, query, headers=scene.headers(RITA), **asked)
        (item,) = answer["data"]["rpSearch"]["items"]
        assert item == {"iri": iri, "aggregate": {"id": iri, "label": None}}, "nor in the aggregate"


@SAME_HITS
async def test_what_another_tenant_holds_is_no_hit() -> None:
    async with library() as scene:
        theirs = await second_tenant(scene, ADA)
        for field in PATHS:
            for text in ("Theirs", theirs["book"], theirs["book"].rsplit("/", 1)[1]):
                assert await as_rest(scene, field, text=text) == [], f"{field} of {text}"


@AS_AGGREGATE
async def test_a_hit_of_a_subclass_reads_as_the_subclass() -> None:
    async with library() as scene:
        body = {"type": "SpecialIssue", "label": "Moss", "description": "d", "theme": "Ferns"}
        iri = await made(scene, "magazines", body)
        asked = {"text": "moss", "types": ["magazines"]}
        typed = "{ items { aggregate { __typename id ... on SpecialIssue { theme } } } }"
        for field in PATHS:
            hits = await as_rest(scene, field, **asked)
            assert [(hit["iri"], hit["type"]) for hit in hits or []] == [(iri, "SpecialIssue")]
            answer = await post(scene, query_of(field, asked, typed), **asked)
            read = {"__typename": "SpecialIssue", "id": iri, "theme": "Ferns"}
            assert answer == {"data": {field: {"items": [{"aggregate": read}]}}}, field


@AS_AGGREGATE
async def test_a_hit_deleted_before_its_aggregate_is_read_is_not_found(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with library() as scene:
        version = await version_of(scene, "books", scene.book_iri)
        store, deleted = scene.service.store, []
        query = store.query

        async def deleting(dataset: str, sparql: str) -> Any:
            if WHOLE_GRAPH in sparql and not deleted:
                deleted.append(scene.book_iri)
                headers = scene.headers(ADA, **{"If-Match": f'"{version}"'})
                gone = await scene.http.delete(scene.book, headers=headers)
                assert gone.status_code == 204, gone.text
            return await query(dataset, sparql)

        monkeypatch.setattr(store, "query", deleting)
        answer = await post(scene, query_of("rpSearch", {"text": ""}, LABELLED), text="Dune")
        assert deleted, "the premise: deleted between the page and the read"
        items = [{"iri": scene.book_iri, "aggregate": None}]
        assert answer["data"] == {"rpSearch": {"items": items}}, "the hit stands"
        assert problems(answer) == [(["rpSearch", "items", 0, "aggregate"], "not-found")]


@AS_AGGREGATE
async def test_the_hits_of_ten_searches_share_one_budget() -> None:
    async with library(max_aggregates=31) as scene:
        for label in [f"word{n} {which}" for n in range(10) for which in "ab"]:
            await made(scene, "books", {**DUNE_BODY, "label": label})
        every = " ".join(f"word{n}" for n in range(10))
        shared = await made(scene, "books", {**DUNE_BODY, "label": every})
        searches = [f'f{n}: rpSearch(text: "word{n}") {LABELLED}' for n in range(10)]
        # ten pages, two books of each and one book of all: 31, though 30 hits are read
        for budget, count in ((31, 21), (20, 10)):
            scene.service.kit.toolkit.graphql.max_aggregates = budget
            before = len(scene.service.store.sent("query"))
            answer = await post(scene, f"{{ {' '.join(searches)} }}")
            hits = [hit for page in answer["data"].values() for hit in page["items"]]
            assert len(hits) == 30, "every hit stands"
            assert [hit["iri"] for hit in hits].count(shared) == 10, "the premise: one is shared"
            read = {hit["iri"] for hit in hits if hit["aggregate"]}
            assert len(read) == count, f"the aggregates read under a budget of {budget}"
            sent = scene.service.store.sent("query")[before:]
            assert sum(WHOLE_GRAPH in query for query in sent) <= count, "nor more from the store"
            refused = {slug for _, slug in problems(answer)}
            assert refused == (set() if count == 21 else {"bad-query"}), "the budget's refusal"


@REFUSED
async def test_a_search_under_many_aliases_meets_the_bounds_of_the_request() -> None:
    async with library() as scene:
        url, headers = f"{scene.tenant}/rp-graphql", scene.headers(ADA)

        async def asked(count: int) -> Any:
            fields = " ".join(
                f'f{n}: rpSearch(text: "Dune") {{ items {{ {HIT} }} }}' for n in range(count)
            )
            return await scene.http.post(url, json={"query": f"{{ {fields} }}"}, headers=headers)

        ten = await asked(10)
        assert len(ten.json()["data"]) == 10, "the premise: ten are answered"
        assert "more than 10 root fields" in (await asked(11)).text, "one more is refused"
        scene.service.kit.toolkit.graphql.max_result_bytes = len(ten.content) - 1
        large = await asked(10)
        assert large.status_code == 400, "an answer over the bytes is refused whole"
        assert scene.book_iri not in large.text, "and shows no hit"


@REFUSED
async def test_the_classes_asked_are_read_as_rest_reads_them() -> None:
    async with library() as scene:
        for field in PATHS:
            for types in (["BOOKS"], ["books", "BOOKS"], [""], ["books/"], ["SpecialIssue"]):
                assert await as_rest(scene, field, text="Dune", types=types) is None, f"{types}"
            for types in (["books", "books"], ["books"] * 1000):
                hits = await as_rest(scene, field, text="Dune", types=types)
                assert [hit["iri"] for hit in hits or []] == [scene.book_iri], "one hit, once"


@REFUSED
async def test_a_number_that_is_no_int_is_the_client_s_mistake() -> None:
    async with library() as scene:
        for field, name in (("rpLookup", "limit"), ("rpSearch", "limit"), ("rpSearch", "offset")):
            for value in (1.5, "1", True, 2**31, -(2**31) - 1, 10**400, [1]):
                asked = {"text": "Dune", name: value}
                answer = await post(scene, query_of(field, asked), **asked)
                assert answer.get("data") is None, f"{name} {value!r} is not run"
                (error,) = answer["errors"]
                assert "Int cannot represent" in error["message"], error
            for value in (2**31 - 1, -(2**31)):
                assert await as_rest(scene, field, text="Dune", **{name: value}) is None


@REFUSED
async def test_one_refused_search_leaves_the_one_beside_it() -> None:
    async with library() as scene:
        page = "{ items { iri } }"
        query = f'{{ bad: rpSearch(text: " ") {page} good: rpSearch(text: "Dune") {page} }}'
        answer = await post(scene, query)
        good = {"items": [{"iri": scene.book_iri}]}
        assert answer["data"] == {"bad": None, "good": good}, "only the refused one is null"
        assert problems(answer) == [(["bad"], "bad-query")]


@SAME_HITS
async def test_neither_field_is_in_a_mutation_or_a_subscription() -> None:
    async with library() as scene:
        given = {"id": scene.book_iri, "v": await version_of(scene, "books", scene.book_iri)}
        update = 'updateBook(id: $id, version: $v, set: {label: "Retitled"}) { id }'
        before = await stored_text(scene)
        for field in PATHS:
            asked = f'{field}(text: "Dune") {{ items {{ iri }} }}'
            for query, variables in (
                (f"mutation($id: ID!, $v: String!) {{ {update} {asked} }}", given),
                (f"subscription {{ {asked} }}", {}),
            ):
                answer = await post(scene, query, **variables)
                assert answer.get("data") is None, answer
                assert f"Cannot query field '{field}'" in answer["errors"][0]["message"], answer
        assert await stored_text(scene) == before, "the update beside it is not run"
