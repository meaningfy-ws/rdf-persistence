"""The toolkit's own root fields of ``Query``: one resolver, one budget (graphql-rest-coverage D-8)."""

from pathlib import Path
from typing import Any

import httpx
import pytest
from graphql import (
    ExecutionResult,
    GraphQLArgument,
    GraphQLID,
    GraphQLNonNull,
    GraphQLObjectType,
    get_named_type,
)

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api import ServiceKit
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import GraphqlRequest, ThreadPage
from rdf_persistence.api.entrypoints.graphql_around import Row, page_field
from rdf_persistence.api.entrypoints.graphql_calls import Operation, execute
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.core.domain.exceptions import QueryRefused
from rdf_persistence.discussion.domain.generated.rp_discussion import Motivation
from tests.fixtures.library.domain.generated.library import ReviewComment, Severity
from tests.parity_runner import bare
from tests.scene import Scene, ban_reading
from tests.toy_service import ADA, ToyService, body_of, nesting_shelf, principal_of
from tests.unit.api.graphql_kit import named_kit
from tests.unit.api.graphql_writes import library, made, post, problems, same_problem
from tests.unit.api.transition_scene import BOOK_TAG, library_with, move

HANGS = "GraphQL reads what hangs on an aggregate"
ADA_CALLER = VerifiedCaller(principal=principal_of(ADA), agent=None, global_roles=None)


class SharedCall:
    """A fake shared read: it notes who asks for what, and answers a page of one extended comment."""

    def __init__(self) -> None:
        self.asked: list[tuple[VerifiedCaller, str, dict[str, Any]]] = []

    async def __call__(
        self, _kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
    ) -> ThreadPage:
        self.asked.append((caller, tenant, args))
        comment = ReviewComment(
            id="https://example.org/comments/1",
            has_target=args["id"],
            body_value="Cite this",
            motivated_by=Motivation.COMMENTING,
            severity=Severity.MAJOR,
        )
        return ThreadPage(comments=[comment], total=1, limit=50, offset=0)


def notes(call: SharedCall) -> dict[str, Row]:
    """A field table of one field, ``rpNotes``, over ``call``."""
    by_id = {"id": GraphQLArgument(GraphQLNonNull(GraphQLID))}
    return {"rpNotes": lambda _kit, _types, rest: page_field(rest, ThreadPage, call, by_id)}


def tenant_of(scene: Scene) -> str:
    return scene.tenant_iri.rsplit("/", 1)[-1]


async def ask(
    scene: Scene, call: SharedCall, query: str, variables: Any = None
) -> ExecutionResult | Operation:
    kit = scene.service.kit
    request = GraphqlRequest(query=query, variables=variables)
    schema = build_schema(kit, table=notes(call))
    return await execute(kit, schema, ADA_CALLER, tenant_of(scene), request)


@pytest.mark.spec("rp-graphql-surface", HANGS, "ten lists in one request")
async def test_a_toolkit_field_answers_its_shared_call_and_counts_one() -> None:
    call = SharedCall()
    async with library(max_aggregates=1) as scene:
        result = await ask(
            scene,
            call,
            '{ a: rpNotes(id: "x") { total comments { body_value fields } }'
            ' b: rpNotes(id: "y") { total } }',
        )
        tenant = tenant_of(scene)
    assert isinstance(result, ExecutionResult)
    page = {"total": 1, "comments": [{"body_value": "Cite this", "fields": {"severity": "major"}}]}
    assert result.data == {"a": page, "b": None}, "the page as REST dumps it, then the refusal"
    (error,) = result.errors or []
    assert error.path == ["b"], "the refusal is on the field past the budget"
    assert isinstance(error.original_error, QueryRefused), "and is the budget's"
    assert call.asked == [(ADA_CALLER, tenant, {"id": "x"})], "the refused call is not made"


@pytest.mark.spec("rp-graphql-surface", "GraphQL bounds what a request costs", "a limit")
@pytest.mark.parametrize(
    ("query", "variables", "made"),
    [
        ('{ NOTES bookPage(where: {label: {contains: ["a", "b"]}}) { total } }', None, 0),
        (
            "query($w: BookWhere) { NOTES bookPage(where: $w) { total } }",
            {"w": {"label": {"contains": ["a", "b"]}}},
            0,
        ),
        ('{ NOTES bookPage(where: {label: {contains: ["a"]}}) { total } }', None, 1),
    ],
    ids=["inline", "a-variable", "at-the-limit"],
)
async def test_contains_texts_beside_a_toolkit_field_are_counted_without_its_call(
    query: str, variables: Any, made: int
) -> None:
    call = SharedCall()
    async with library() as scene:
        scene.service.kit.toolkit.limits.max_contains = 1
        asked = query.replace("NOTES", 'rpNotes(id: "x") { total }')
        result = await ask(scene, call, asked, variables)
    assert isinstance(result, ExecutionResult)
    said = [] if made else ["the query carries more than 1 contains texts"]
    assert [e.message for e in result.errors or []] == said, "the texts of the page are counted"
    assert len(call.asked) == made, "only the real run makes the call"


@pytest.mark.spec(
    "rp-graphql-surface", "The model can state a GraphQL name", "a clash stops the start-up"
)
def test_a_class_whose_root_field_is_a_toolkit_field_stops_the_start_up() -> None:
    with pytest.raises(ValueError) as refused:
        build_schema(named_kit("classes: {RpNotes: {}}"), table=notes(SharedCall()))
    said = ("the class RpNotes", "'rpNotes'", "a query field of the toolkit")
    assert all(text in str(refused.value) for text in said), refused.value


@pytest.mark.spec("rp-graphql-surface", HANGS)
def test_a_row_that_answers_no_field_adds_none() -> None:
    kit = named_kit("classes: {Thing: {}}")
    table: dict[str, Row] = {**notes(SharedCall()), "rpNone": lambda _kit, _types, _rest: None}
    query = build_schema(kit, table=table).query_type
    assert query is not None
    assert set(query.fields) == {"thing", "thingPage", "rpNotes"}, "what REST does not mount is out"


def moves_query(keys: str) -> str:
    return (
        "query($id: ID!, $limit: Int, $offset: Int)"
        f" {{ rpTransitions(id: $id, limit: $limit, offset: $offset) {keys} }}"
    )


def every_key(kind: Any) -> str:
    """The selection of every key of ``kind``, at every level."""
    named = get_named_type(kind)
    if not isinstance(named, GraphQLObjectType):
        return ""
    return f"{{ {' '.join(f'{k} {every_key(f.type)}' for k, f in named.fields.items())} }}"


async def moves_by_rest(scene: Scene, **paging: int) -> httpx.Response:
    url = f"{scene.book}/transitions"
    return await scene.http.get(url, params=paging, headers=scene.headers(ADA))


async def moved_twice(scene: Scene) -> str:
    """ada sends the scene's book to review and back with a comment, whose IRI this answers."""
    sent = await move(scene, ADA, {"target_state": "in_review"}, scene.book_etag)
    back = {"target_state": "draft", "comment": "chapter 3 is missing"}
    returned = await move(scene, ADA, back, sent.headers["etag"])
    assert returned.status_code == 200, returned.text
    return (await moves_by_rest(scene)).json()["transitions"][1]["transition_comment"]


@pytest.mark.spec("rp-graphql-surface", HANGS, "the same lists as the HTTP API")
async def test_the_moves_of_a_book_are_rest_s_page_key_by_key() -> None:
    async with library() as scene:
        await moved_twice(scene)
        page = build_schema(scene.service.kit).get_type("RpTransitionPage")
        for paging in ({"limit": 1}, {"limit": 1, "offset": 1}):
            answer = await post(scene, moves_query(every_key(page)), id=scene.book_iri, **paging)
            assert "errors" not in answer, answer
            expected = (await moves_by_rest(scene, **paging)).json()
            assert len(expected["transitions"]) == 1, "the page holds a move to compare"
            assert bare(answer["data"]["rpTransitions"]) == expected, f"the page of {paging}"


@pytest.mark.spec("rp-graphql-surface", HANGS, "a caller without the right")
@pytest.mark.parametrize(
    ("banned", "limit", "slug"),
    [(True, 1, "forbidden"), (True, 0, "forbidden"), (False, 0, "bad-query")],
    ids=["unreadable", "unreadable-before-a-wrong-limit", "wrong-limit"],
)
async def test_refused_moves_are_rest_s_problem(banned: bool, limit: int, slug: str) -> None:
    async with library() as scene:
        if banned:
            await ban_reading(scene, scene.book_iri)
        answer = await post(scene, moves_query("{ total }"), id=scene.book_iri, limit=limit)
        assert answer["data"] == {"rpTransitions": None}, "the field is null"
        assert problems(answer) == [(["rpTransitions"], slug)], "the refusal is on the field"
        same_problem(answer, await moves_by_rest(scene, limit=limit))


@pytest.mark.spec("rp-graphql-surface", HANGS, "an aggregate the HTTP API has no such list for")
async def test_what_rest_has_no_moves_of_is_not_found() -> None:
    async with library() as scene:
        shelf = await made(scene, "shelves", body_of(nesting_shelf("Poetry")))
        for iri in (shelf, await moved_twice(scene)):
            answer = await post(scene, moves_query("{ total }"), id=iri)
            assert answer["data"] == {"rpTransitions": None}, f"no moves of {iri}"
            assert problems(answer) == [(["rpTransitions"], "not-found")], f"not found: {iri}"


@pytest.mark.spec("rp-graphql-surface", HANGS)
def test_only_a_model_with_a_workflow_has_the_field_of_moves(tmp_path: Path) -> None:
    unmoved = library_with(tmp_path, (BOOK_TAG, BOOK_TAG.replace("      workflow: review\n", "")))
    for toy, has in ((ToyService(), True), (ToyService(schema=unmoved), False)):
        query = build_schema(toy.kit).query_type
        assert query is not None
        assert ("rpTransitions" in query.fields) is has, "there when REST mounts its route"


@pytest.mark.spec("rp-graphql-surface", HANGS)
async def test_rest_s_moves_load_the_caller_s_access_once() -> None:
    async with library() as scene:
        store, record = scene.service.store, str(scene.service.kit.iris.access(scene.tenant_iri))
        before = len(store.sent("query"))
        assert (await moves_by_rest(scene)).status_code == 200, "the page is answered"
        loads = [q for q in store.sent("query")[before:] if record in q]
        assert len(loads) == 1, "the shared read takes the access of the route's dependency"
