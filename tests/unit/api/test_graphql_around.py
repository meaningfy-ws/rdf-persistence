"""The toolkit's own root fields of ``Query``: one resolver, one budget (graphql-rest-coverage D-8)."""

from typing import Any

import pytest
from graphql import ExecutionResult, GraphQLArgument, GraphQLID, GraphQLNonNull

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api import ServiceKit
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import GraphqlRequest, ThreadPage
from rdf_persistence.api.entrypoints.graphql_around import Row, page_field
from rdf_persistence.api.entrypoints.graphql_calls import Operation, execute
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.core.domain.exceptions import QueryRefused
from rdf_persistence.discussion.domain.generated.rp_discussion import Motivation
from tests.fixtures.library.domain.generated.library import ReviewComment, Severity
from tests.scene import Scene
from tests.toy_service import ADA, principal_of
from tests.unit.api.graphql_kit import named_kit
from tests.unit.api.graphql_writes import library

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
