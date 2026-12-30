"""The most ``contains`` texts of a GraphQL query and the size of an answer (graphql-request-limits)."""

from typing import Any

import httpx
import pytest

from rdf_persistence.core.domain.exceptions import StoreUnavailable
from tests.scene import Scene, problem_of
from tests.toy_service import ADA, DUNE_BODY, RITA
from tests.unit.api.graphql_writes import (
    FailingStore,
    library,
    made,
    post,
    problems,
    rest,
    version_of,
)

COSTS = "GraphQL bounds what a request costs"
SIZE = "GraphQL bounds the size of an answer"
CUT = pytest.mark.spec(
    "rp-graphql-surface",
    "A refused mutation in too large an answer keeps its problem without the detail",
    "refused comments with too large an answer",
)
MAX = 1000
LONG = "x" * 2 * MAX
LONG_BOOK = {**DUNE_BODY, "label": LONG, "chapters": [{"number": 1}]}  # as the input type has it


async def asked(scene: Scene, query: str, variables: Any = None, **headers: str) -> httpx.Response:
    return await scene.http.post(
        f"{scene.tenant}/rp-graphql",
        json={"query": query, "variables": variables},
        headers=scene.headers(ADA, **headers),
    )


def stored_of(answer: dict[str, Any], field: str) -> dict[str, str]:
    """What the error at ``field`` says is applied; it carries no problem, as nothing is refused."""
    (error,) = [e for e in answer["errors"] if e["path"] == [field]]
    assert set(error["extensions"]) == {"applied"}, error
    return error["extensions"]["applied"]


# The ``contains`` texts of a query

TWO = '{label: {contains: ["a", "b"]}}'
PASSING = {
    "one-list": ('{ bookPage(where: {label: {contains: ["a", "b", "c", "d"]}}) { total } }', None),
    "aliases": (
        f"{{ a: bookPage(where: {TWO}) {{ total }} b: bookPage(where: {TWO}) {{ total }} }}",
        None,
    ),
    "nested-conditions": (
        '{ bookPage(where: {label: {contains: ["a", "b"]},'
        ' written_by: {where: {label: {contains: ["c", "d"]}}}}) { total } }',
        None,
    ),
    "fragment": (
        "{ ...F } fragment F on Query"
        f" {{ a: bookPage(where: {TWO}) {{ total }} b: authorPage(where: {TWO}) {{ total }} }}",
        None,
    ),
    "one-variable-twice": (
        "query($w: BookWhere) { a: bookPage(where: $w) { total } b: bookPage(where: $w) { total } }",
        {"w": {"label": {"contains": ["a", "b"]}}},
    ),
    "a-variable-default": (
        f"query($w: BookWhere = {TWO})"
        " { a: bookPage(where: $w) { total } b: bookPage(where: $w) { total } }",
        None,
    ),
    "beside-a-refused-page": (
        "{ no: bookPage(where: {label: {contains: []}}) { total }"
        f" a: bookPage(where: {TWO}) {{ total }} b: bookPage(where: {TWO}) {{ total }} }}",
        None,
    ),
}


@pytest.mark.spec("rp-graphql-surface", COSTS, "a limit")
@pytest.mark.parametrize(("query", "variables"), PASSING.values(), ids=PASSING)
async def test_a_query_over_the_most_contains_texts_is_refused_and_nothing_is_read(
    query: str, variables: Any
) -> None:
    async with library() as scene:
        scene.service.kit.toolkit.limits.max_contains = 3
        store: Any = scene.service.store
        await asked(scene, "{ __typename }")
        before = len(store.sent("query"))
        await asked(scene, "{ __typename }")
        entry = len(store.sent("query")) - before
        answer = (await asked(scene, query, variables)).json()
        assert "data" not in answer, answer
        (error,) = answer["errors"]
        assert error["message"] == "the query carries more than 3 contains texts"
        assert len(store.sent("query")) - before == 2 * entry, "only what the entry reads"


@pytest.mark.spec("rp-graphql-surface", COSTS)
@pytest.mark.parametrize(
    "query",
    [
        '{ bookPage(where: {label: {contains: ["u", "n", "e"]}}) { total } }',
        '{ bookPage(where: {label: {in: ["Dune", "b", "c", "d"]}}) { total } }',
        f"{{ bookPage(where: {TWO}) @include(if: false) {{ total }} a: bookPage(where: {TWO})"
        " { items { id } } }",
    ],
    ids=["at-the-limit", "in-is-not-contains", "a-page-left-out"],
)
async def test_a_query_within_the_most_contains_texts_is_answered(query: str) -> None:
    async with library() as scene:
        scene.service.kit.toolkit.limits.max_contains = 3
        answer = (await asked(scene, query)).json()
        assert "errors" not in answer, answer
        assert answer["data"], answer


@pytest.mark.spec("rp-service-api", "A listing bounds its contains texts", "too many texts")
@pytest.mark.parametrize("accept", ["application/json", "application/x-ndjson"])
@pytest.mark.parametrize("extra", [{}, {"fields": "label"}], ids=["full", "summary"])
async def test_a_rest_listing_takes_the_same_most_contains_texts(
    extra: dict[str, str], accept: str
) -> None:
    async with library() as scene:
        scene.service.kit.toolkit.limits.max_contains = 3
        headers = scene.headers(ADA, Accept=accept)

        async def listed(*texts: str, slot: str = "label~") -> httpx.Response:
            query = [*extra.items(), *((slot, text) for text in texts)]
            query.append(("written_by.label~", "z"))
            return await scene.http.get(f"{scene.tenant}/books", params=query, headers=headers)

        assert (await listed("a", "b")).status_code == 200, "at the limit"
        assert (await listed("a", "b", "c", slot="label")).status_code == 200, "equality"
        refused = await listed("a", "b", "b")
        problem = problem_of(refused)
        assert (refused.status_code, problem.type.rsplit("/", 1)[1]) == (400, "bad-query")
        assert problem.detail == "a listing takes at most 3 contains texts"


# The size of an answer


@pytest.mark.spec("rp-graphql-surface", SIZE, "a query with too large an answer")
@pytest.mark.parametrize("accept", ["application/json", "text/event-stream"])
@pytest.mark.parametrize("label", [LONG, "é" * 40], ids=["one-long-text", "aliases"])
async def test_a_query_with_too_large_an_answer_is_a_bad_query(label: str, accept: str) -> None:
    async with library(max_result_bytes=MAX) as scene:
        book = await made(scene, "books", {**DUNE_BODY, "label": label})
        names = " ".join(f"a{n}: label" for n in range(20))
        answer = await asked(scene, f'{{ book(id: "{book}") {{ {names} }} }}', Accept=accept)
        problem = problem_of(answer)
        assert (answer.status_code, problem.type.rsplit("/", 1)[1]) == (400, "bad-query")
        assert problem.detail == f"the answer passed {MAX} bytes"


@pytest.mark.spec("rp-graphql-surface", SIZE)
async def test_the_size_of_an_answer_is_its_bytes() -> None:
    label = "é" * 100
    async with library() as scene:
        book = await made(scene, "books", {**DUNE_BODY, "label": label})
        query = f'{{ book(id: "{book}") {{ label }} }}'
        whole = await asked(scene, query)
        assert whole.headers["cache-control"] == "no-store"
        assert whole.json() == {"data": {"book": {"label": label}}}
        settings = scene.service.kit.toolkit.graphql
        settings.max_result_bytes = len(whole.content)
        assert (await asked(scene, query)).content == whole.content, "at the limit"
        settings.max_result_bytes -= 1
        assert (await asked(scene, query)).status_code == 400, "one byte over it"


@pytest.mark.spec("rp-graphql-surface", SIZE, "an applied mutation with too large an answer")
async def test_an_applied_mutation_with_too_large_an_answer_is_answered_as_applied() -> None:
    async with library(max_result_bytes=MAX) as scene:
        answer = await post(
            scene,
            "mutation($i: BookInput!) { createBook(input: $i)"
            " { kind: __typename iri: id v: version label chapters { number } } }",
            i=LONG_BOOK,
        )
        left = stored_of(answer, "createBook")
        assert answer["data"]["createBook"] == {
            "kind": "Book",
            "iri": left["id"],
            "v": left["version"],
            "label": None,
            "chapters": None,
        }
        assert left["version"] == await version_of(scene, "books", left["id"])
        assert (await rest(scene, "books", left["id"])).json()["label"] == LONG, "stored in full"
        page = await post(scene, "{ bookPage { total } }")
        assert page["data"]["bookPage"]["total"] == 2, "once"


@pytest.mark.spec("rp-graphql-surface", SIZE)
async def test_a_large_answer_tells_the_applied_mutations_from_the_refused_one() -> None:
    async with library(max_result_bytes=MAX) as scene:
        gone = await made(scene, "books", DUNE_BODY)
        version = await version_of(scene, "books", gone)
        answer = await post(
            scene,
            "mutation($i: BookInput!, $gone: ID!, $v: String!) {"
            " long: createBook(input: $i) { label }"
            ' no: deleteBook(id: $gone, version: "stale") { id }'
            " bye: deleteBook(id: $gone, version: $v) { id } }",
            i=LONG_BOOK,
            gone=gone,
            v=version,
        )
        assert answer["data"] == {"long": {"label": None}, "no": None, "bye": {"id": gone}}
        assert set(stored_of(answer, "long")) == {"id", "version"}, "though it asked for neither"
        assert stored_of(answer, "bye") == {"id": gone}
        refused = [e for e in answer["errors"] if "problem" in e["extensions"]]
        assert [path for path, _ in problems({"errors": refused})] == [["no"]]
        assert (await rest(scene, "books", gone)).status_code in (404, 410)


@pytest.mark.spec("rp-graphql-surface", SIZE)
async def test_an_error_below_an_applied_mutation_goes_with_what_is_cut() -> None:
    async with library(max_result_bytes=MAX, max_aggregates=1) as scene:
        author = await made(scene, "authors", {"label": "Ann", "description": "Writes."})
        book = {**LONG_BOOK, "written_by": author}
        query = "mutation($i: BookInput!) { createBook(input: $i) { label written_by { label } } }"
        answer = await post(scene, query, i={**book, "label": "Short"})
        assert [e["path"] for e in answer["errors"]] == [["createBook", "written_by"]]
        answer = await post(scene, query, i=book)
        assert answer["data"] == {"createBook": {"label": None, "written_by": None}}
        assert [e["path"] for e in answer["errors"]] == [["createBook"]]


@pytest.mark.spec("rp-graphql-surface", SIZE)
async def test_a_mutation_that_never_ran_is_refused_when_its_errors_are_too_large() -> None:
    async with library(max_result_bytes=1) as scene:
        query = "mutation($i: BookInput!) { createBook(input: $i) { id } }"
        assert (await asked(scene, query, {"i": {"no": 1}})).status_code == 400


# A refused mutation in too large an answer

LEFT_OUT = f"its detail is left out, as the answer passed {MAX} bytes"


def refused_comment(scene: Scene, unknown: int) -> dict[str, Any]:
    """A comment whose anchor has ``unknown`` keys no selector has: the problem's detail names each."""
    selector = {"type": "TextQuoteSelector", "exact": "a"} | {f"sent{n}": 1 for n in range(unknown)}
    anchor = {
        "has_source": scene.book_iri,
        "anchored_property": "http://purl.org/dc/terms/description",
        "has_selector": selector,
    }
    return {"body_value": "a", "anchor": anchor}


@CUT
@pytest.mark.parametrize(
    ("who", "slug", "status"),
    [(ADA, "unavailable", 503), (RITA, "forbidden", 403)],
    ids=["may-comment", "may-not-comment"],
)
async def test_refusals_in_too_large_an_answer_keep_their_status_and_nothing_sent(
    who: str, slug: str, status: int
) -> None:
    async with library(max_result_bytes=MAX) as scene:
        store = scene.service.store
        assert isinstance(store, FailingStore)
        store.fails_with = StoreUnavailable("secret")
        query = (
            'mutation($id: ID!, $bad: RpCommentRequest!, $sent: ID = "x") {'
            " bad: rpComment(id: $id, input: $bad) { id }"
            ' other: rpComment(id: $id, input: {body_value: "a"}) { id }'
            ' none: rpComment(id: $sent, input: {body_value: "a"}) { id } }'
        )
        sent = {"id": scene.book_iri, "bad": refused_comment(scene, 100), "sent": None}
        answer = await scene.http.post(
            f"{scene.tenant}/rp-graphql",
            json={"query": query, "variables": sent},
            headers=scene.headers(who),
        )
        assert answer.status_code == 200, "a field with a 503 may be stored: no one bad query"
        assert len(answer.content) <= MAX, "within the limit"
        assert "sent" not in answer.text, "nothing the client sent"
        body = answer.json()
        assert body["data"] == {"bad": None, "other": None, "none": None}
        assert all(e["message"].endswith(LEFT_OUT) for e in body["errors"]), "each says so"
        found = {e["path"][0]: e["extensions"]["problem"] for e in body["errors"]}
        assert all(set(p) == {"type", "title", "status"} for p in found.values()), "fixed parts"
        kinds = {k: (p["type"].rsplit("/", 1)[1], p["status"]) for k, p in found.items()}
        expected = {"bad": ("invalid-body", 422), "other": (slug, status)}
        assert kinds == {**expected, "none": ("internal-error", 500)}, "each its own status"


@CUT
@pytest.mark.parametrize(("unknown", "cut"), [(1, False), (100, True)], ids=["small", "too-large"])
async def test_a_refusal_beside_an_applied_mutation_loses_its_detail_only_when_cut(
    unknown: int, cut: bool
) -> None:
    async with library(max_result_bytes=MAX) as scene:
        answer = await asked(
            scene,
            "mutation($id: ID!, $bad: RpCommentRequest!) {"
            ' made: createAuthor(input: {label: "Ann"}) { id label }'
            " bad: rpComment(id: $id, input: $bad) { id } }",
            {"id": scene.book_iri, "bad": refused_comment(scene, unknown)},
        )
        assert len(answer.content) <= MAX, "within the limit"
        body = answer.json()
        assert body["data"]["made"]["label"] == (None if cut else "Ann"), "applied, and cut or not"
        assert body["data"]["bad"] is None, "refused"
        (problem,) = [e["extensions"]["problem"] for e in body["errors"] if e["path"] == ["bad"]]
        assert problem["status"] == 422, "its status stays"
        assert ("sent0" in problem.get("detail", "")) is not cut, "the detail goes only with a cut"
