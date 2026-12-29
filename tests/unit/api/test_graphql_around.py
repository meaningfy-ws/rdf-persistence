"""The toolkit's own root fields of ``Query``: one resolver, one budget (graphql-rest-coverage D-8)."""

from pathlib import Path
from typing import Any

import httpx
import pytest
from graphql import (
    ExecutionResult,
    GraphQLArgument,
    GraphQLID,
    GraphQLInt,
    GraphQLNonNull,
    GraphQLObjectType,
    get_named_type,
)

from rdf_persistence import GrantSet
from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    AccountSummary,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    Grant,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.services.identity import NoIdentity
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.api import ServiceKit
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import GraphqlRequest, ThreadPage
from rdf_persistence.api.entrypoints.graphql_around import Row, page_field
from rdf_persistence.api.entrypoints.graphql_calls import Operation, execute
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.api.entrypoints.route_checks import NOTHING_DECLINED, Declined
from rdf_persistence.core.domain.exceptions import QueryRefused
from rdf_persistence.discussion.domain.generated.rp_discussion import Motivation
from rdf_persistence.iris.services.generated.rp_iris_services import IriPolicy
from rdf_persistence.testkit import FakeIdentity, fake_session
from tests.feature.protected_slots_steps import policy_with
from tests.fixtures.library.domain.generated.library import ReviewComment, Severity
from tests.parity_runner import bare
from tests.scene import Scene, ban_reading, use_roles
from tests.toy import ROLES, graph_of, poetry
from tests.toy import shelf as stored_shelf
from tests.toy_mcp import policy_of
from tests.toy_service import (
    ADA,
    DUNE_BODY,
    RITA,
    ToyService,
    body_of,
    nesting_shelf,
    principal_of,
)
from tests.unit.api.collections_schema import schema_without_collection_classes
from tests.unit.api.graphql_around_lists import (
    ASSIGNMENTS,
    COLLECTIONS,
    LISTS,
    MEMBERS,
    MOVES,
    REFERRERS,
    by_rest,
    commented,
    list_query,
    moved_twice,
    shelf_for,
)
from tests.unit.api.graphql_kit import named_kit
from tests.unit.api.graphql_writes import library, made, post, problems, same_problem
from tests.unit.api.transition_scene import (
    BOOK_TAG,
    REVIEW_FOR_REVIEWERS,
    assign,
    library_with,
    written,
)
from tests.unit.collaboration.collaboration_data import cascade_put

HANGS = "GraphQL reads what hangs on an aggregate"
ASSIGNS = "GraphQL writes comments and assignments"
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


@pytest.mark.spec("rp-graphql-surface", HANGS)
async def test_a_toolkit_field_that_takes_no_id_makes_its_shared_call() -> None:
    async def read(
        _kit: ServiceKit, _caller: VerifiedCaller, _tenant: str, args: dict[str, Any]
    ) -> ThreadPage:
        return ThreadPage(comments=[], total=0, limit=args["limit"], offset=0)

    limited = {"limit": GraphQLArgument(GraphQLInt)}
    table: dict[str, Row] = {
        "rpNotes": lambda _kit, _types, rest: page_field(rest, ThreadPage, read, limited)
    }
    async with library() as scene:
        kit = scene.service.kit
        request = GraphqlRequest(query="{ rpNotes(limit: 5) { limit } }")
        schema = build_schema(kit, table=table)
        result = await execute(kit, schema, ADA_CALLER, tenant_of(scene), request)
    assert isinstance(result, ExecutionResult)
    assert result.data == {"rpNotes": {"limit": 5}}, result.errors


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


# the lists whose items lead to an aggregate, and the key that holds an item's IRI
ITEMS = pytest.mark.parametrize(
    ("field", "path", "iri"),
    [(*REFERRERS, "referrer"), (*COLLECTIONS, "collection")],
    ids=["referrers", "collections"],
)


def every_key(kind: Any) -> str:
    """The selection of every key of ``kind``, at every level, but for ``aggregate``, which REST has not."""
    named = get_named_type(kind)
    if not isinstance(named, GraphQLObjectType):
        return ""
    keys = (f"{k} {every_key(f.type)}" for k, f in named.fields.items() if k != "aggregate")
    return f"{{ {' '.join(keys)} }}"


async def same_pages(scene: Scene, field: str, path: str, kind: str) -> None:
    """Both pages of one item of ``field`` are REST's, key by key."""
    page = build_schema(scene.service.kit).get_type(kind)
    for paging in ({"limit": 1}, {"limit": 1, "offset": 1}):
        answer = await post(scene, list_query(field, every_key(page)), id=scene.book_iri, **paging)
        assert "errors" not in answer, answer
        expected = (await by_rest(scene, path, **paging)).json()
        assert len(expected[path]) == 1, "the page holds an item to compare"
        assert bare(answer["data"][field]) == expected, f"the page of {paging}"


@pytest.mark.spec("rp-graphql-surface", HANGS, "the same lists as the HTTP API")
async def test_the_moves_of_a_book_are_rest_s_page_key_by_key() -> None:
    async with library() as scene:
        await moved_twice(scene)
        await same_pages(scene, *MOVES, "RpTransitionPage")


@pytest.mark.spec("rp-graphql-surface", HANGS, "the same lists as the HTTP API")
async def test_the_assignments_of_a_book_are_rest_s_page_key_by_key(tmp_path: Path) -> None:
    workflow = written(tmp_path, "review.yaml", REVIEW_FOR_REVIEWERS + "assignable: true\n")
    async with library(toy_args={"workflows": [workflow]}) as scene:
        first = await assign(scene, ADA, [principal_of("rita")], scene.book_etag)
        second = await assign(scene, ADA, [], first.headers["etag"])
        assert second.status_code == 200, second.text
        await same_pages(scene, *ASSIGNMENTS, "RpAssignmentPage")


ACTIVITY = (
    "{ items { id kind who at started_at service_agent"
    " changed { id class_name version at ended_version } } limit offset next_offset }"
)


def activity_of(item: dict[str, Any], kind: str) -> dict[str, Any]:
    """REST's history ``item``, an activity on one book that is a ``kind``, as ``RpActivity`` has it."""
    (made_part,) = item["generations"]
    ended = item.get("invalidations", [{}])[0].get("entity_version")
    change = {
        "id": made_part["entity"],
        "class_name": "Book",
        "version": made_part["entity_version"],
        "at": made_part["at_time"],
        "ended_version": ended,
    }
    return {
        "id": item["id"],
        "kind": kind,
        "who": item["was_associated_with"],
        "at": item["ended_at_time"],
        "started_at": item["started_at_time"],
        "service_agent": item.get("service_agent"),
        "changed": [change],
    }


async def replaced_by_an_agent(scene: Scene) -> None:
    """An agent of ada replaces the scene's book."""
    now = await scene.http.get(scene.book, headers=scene.headers(ADA))
    token = scene.service.signer.issue(sub=ADA, extra={"act": {"sub": "bot"}})
    headers = {"Authorization": f"Bearer {token}", "If-Match": now.headers["etag"]}
    answer = await scene.http.put(scene.book, json=now.json(), headers=headers)
    assert answer.status_code == 200, answer.text


@pytest.mark.spec("rp-graphql-surface", HANGS, "the same lists as the HTTP API")
async def test_the_history_of_a_book_is_rest_s_activities_in_its_order() -> None:
    rules = policy_of({principal_of("bot"): [Action.READ, Action.MODIFY]})
    async with library(toy_args={"rules": rules}) as scene:
        await moved_twice(scene)
        await replaced_by_an_agent(scene)
        kinds = ["Add", "Transition", "Transition", "Replace"]
        for paging in ({"limit": 3}, {"limit": 3, "offset": 3}):
            page = (await by_rest(scene, "history", **paging)).json()
            offset = page["offset"]
            assert len(page["items"]) == len(kinds[offset : offset + 3]), "the premise: its items"
            items = [activity_of(i, k) for i, k in zip(page["items"], kinds[offset:], strict=False)]
            expected = {**page, "items": items, "next_offset": page.get("next_offset")}
            answer = await post(
                scene, list_query("rpHistory", ACTIVITY), id=scene.book_iri, **paging
            )
            assert answer == {"data": {"rpHistory": expected}}, f"the page of {paging}"
        assert items[0]["service_agent"], "the premise: the replace names its agent"


CHANGED = "{ items { changed { aggregate { id ... on Book { label } } } } }"


@pytest.mark.spec("rp-graphql-surface", HANGS, "the same lists as the HTTP API")
async def test_a_change_leads_to_the_book_when_the_depth_allows_it() -> None:
    async with library(max_depth=5, max_aggregates=2) as scene:
        await moved_twice(scene)
        answer = await post(scene, list_query("rpHistory", CHANGED), id=scene.book_iri)
        change = {"changed": [{"aggregate": {"id": scene.book_iri, "label": "Dune"}}]}
        assert answer == {"data": {"rpHistory": {"items": [change] * 3}}}, "the book as it is now"


@pytest.mark.spec("rp-graphql-surface", "GraphQL bounds what a request costs", "a limit")
async def test_the_book_of_a_change_counts_and_is_too_deep_by_default() -> None:
    async with library(max_depth=5, max_aggregates=1) as scene:
        answer = await post(scene, list_query("rpHistory", CHANGED), id=scene.book_iri)
        items = [{"changed": [{"aggregate": None}]}]
        assert answer["data"] == {"rpHistory": {"items": items}}, "the list was the one read"
        book = ["rpHistory", "items", 0, "changed", 0, "aggregate"]
        assert problems(answer) == [(book, "bad-query")], "the book is past the budget"
    async with library() as scene:
        answer = await post(scene, list_query("rpHistory", CHANGED), id=scene.book_iri)
        said = [e["message"] for e in answer["errors"]]
        assert (answer.get("data"), said) == (None, ["the query nests deeper than 4"]), "refused"


async def shelved(scene: Scene) -> dict[str, str]:
    """Two shelves name the scene's book; the label of each by its IRI."""
    shelves = {
        label: body_of(nesting_shelf(label, [scene.book_iri])) for label in ("Deserts", "Epics")
    }
    return {await made(scene, "shelves", body): label for label, body in shelves.items()}


@pytest.mark.spec("rp-graphql-surface", HANGS, "the same lists as the HTTP API")
async def test_the_referrers_of_a_book_are_rest_s_page_key_by_key() -> None:
    async with library() as scene:
        await shelved(scene)
        await same_pages(scene, *REFERRERS, "RpReferrerPage")


@pytest.mark.spec("rp-graphql-surface", HANGS, "the same lists as the HTTP API")
async def test_the_shelves_that_hold_a_book_by_name_and_by_rule_are_rest_s_page() -> None:
    async with library() as scene:
        by_name = await made(scene, "shelves", body_of(nesting_shelf("Epics", [scene.book_iri])))
        rule = {"membership_rule": body_of(poetry("label", "Dune"))}
        by_rule = await made(scene, "shelves", {**body_of(nesting_shelf("Dunes")), **rule})
        await same_pages(scene, *COLLECTIONS, "RpCollectionPage")
        query = list_query("rpCollections", "{ collections { collection by_rule } }")
        items = (await post(scene, query, id=scene.book_iri))["data"]["rpCollections"]
        held = {item["collection"]: item["by_rule"] for item in items["collections"]}
        assert held == {by_name: False, by_rule: True}, "each says how it holds the book"


@pytest.mark.spec("rp-graphql-surface", HANGS, "the same lists as the HTTP API")
@pytest.mark.parametrize(
    ("asked", "sent"),
    [("with_label: true", {"with": "label"}), ("with_label: false", {}), ("", {})],
    ids=["asked", "declined", "not-asked"],
)
async def test_a_referrer_has_its_label_when_it_is_asked_for(
    asked: str, sent: dict[str, str]
) -> None:
    async with library() as scene:
        labels = await shelved(scene)
        query = f"query($id: ID!) {{ rpReferrers(id: $id {asked}) {{ referrers {{ referrer_label }} }} }}"
        items = (await post(scene, query, id=scene.book_iri))["data"]["rpReferrers"]["referrers"]
        page = (await by_rest(scene, "referrers", **sent)).json()["referrers"]
        assert items == [{"referrer_label": r.get("referrer_label")} for r in page], "as REST"
        shown = {item["referrer_label"] for item in items}
        assert shown == (set(labels.values()) if sent else {None}), "a label only when asked"


@pytest.mark.spec("rp-graphql-surface", HANGS)
def test_the_referrers_are_asked_by_no_class_and_no_slot() -> None:
    query = build_schema(ToyService().kit).query_type
    assert query is not None
    taken = set(query.fields["rpReferrers"].args)
    assert taken == {"id", "with_label", "limit", "offset"}, "what REST's route takes"


@pytest.mark.spec("rp-graphql-surface", HANGS, "ten lists in one request")
@ITEMS
async def test_an_item_leads_to_its_aggregate_and_each_read_counts(
    field: str, path: str, iri: str
) -> None:
    keys = (
        f"{{ total hidden_count {path} {{ {iri} aggregate {{ id ... on Shelf {{ label }} }} }} }}"
    )
    async with library(max_aggregates=3) as scene:
        labels = await shelved(scene)
        page = (await by_rest(scene, path, limit=2)).json()
        listed = [item[iri] for item in page[path]]
        assert len(listed) == 2, "the premise: two items"
        items: list[dict[str, Any]] = [
            {iri: i, "aggregate": {"id": i, "label": labels[i]}} for i in listed
        ]
        expected = {"total": page["total"], "hidden_count": page["hidden_count"], path: items}
        query = list_query(field, keys)
        answer = await post(scene, query, id=scene.book_iri, limit=2)
        assert answer == {"data": {field: expected}}, "REST's items in REST's order, each read"
        scene.service.kit.toolkit.graphql.max_aggregates = 2
        answer = await post(scene, query, id=scene.book_iri, limit=2)
        items[1]["aggregate"] = None
        assert answer["data"] == {field: expected}, "one for the list and one for the first item"
        assert problems(answer) == [([field, path, 1, "aggregate"], "bad-query")], "the budget's"


@pytest.mark.spec("rp-graphql-surface", HANGS, "the same lists as the HTTP API")
@ITEMS
async def test_an_item_the_caller_may_not_read_is_counted_and_not_listed(
    field: str, path: str, iri: str
) -> None:
    async with library() as scene:
        hidden, *_ = await shelved(scene)
        before = (await by_rest(scene, path)).json()["total"]
        await ban_reading(scene, hidden)
        query = list_query(field, f"{{ total hidden_count {path} {{ {iri} }} }}")
        page = (await post(scene, query, id=scene.book_iri))["data"][field]
        assert (page["total"], page["hidden_count"]) == (before - 1, 1), "counted as hidden"
        assert hidden not in [item[iri] for item in page[path]], "and not listed"


@pytest.mark.spec("rp-graphql-surface", HANGS, "the same lists as the HTTP API")
async def test_a_referrer_of_no_served_class_has_no_aggregate_and_costs_nothing() -> None:
    async with library(max_aggregates=1) as scene:
        shelf = await made(scene, "shelves", body_of(nesting_shelf("Poetry")))
        cited = {"body_value": "See Dune", "comment_references": [scene.book_iri]}
        comment = await made(scene, f"shelves/{shelf.rsplit('/', 1)[1]}/comments", cited)
        query = list_query("rpReferrers", "{ referrers { referrer aggregate { id } } }")
        answer = await post(scene, query, id=scene.book_iri)
        item = {"referrer": comment, "aggregate": None}
        assert answer == {"data": {"rpReferrers": {"referrers": [item]}}}, "null, and no refusal"


TYPED_MEMBERS = (
    "query($id: ID!, $deep: Boolean, $limit: Int, $offset: Int)"
    " { rpMembers(id: $id, deep: $deep, limit: $limit, offset: $offset)"
    " { total limit offset hidden_count items"
    " { type: __typename id ... on Book { label } ... on Magazine { description } } } }"
)


async def mixed_shelf(scene: Scene) -> tuple[str, str]:
    """A shelf of the scene's book, another, a magazine and a shelf of a third; its IRI and the other book's."""
    kit = scene.service.kit
    other = await made(scene, "books", {**DUNE_BODY, "label": "Emma"})
    magazine = await made(scene, "magazines", {"label": "Winter", "description": "Snow."})
    third = await made(scene, "books", {**DUNE_BODY, "label": "Ubik"})
    inner = await made(scene, "shelves", body_of(nesting_shelf("In", [third])))
    iri = str(kit.iris.mint_aggregate(scene.tenant_iri, "shelf", "shelves"))
    held = [scene.book_iri, other, magazine, inner]
    # stored directly: the write path holds a shelf to one member class
    async with fake_session(
        scene.service.store,
        database=await kit.bucket_of(scene.tenant_iri),
        tenant_iri=scene.tenant_iri,
        iris=kit.iris,
    ) as session:
        mixed = stored_shelf(iri, nests=True).model_copy(update={"has_part": held})
        await cascade_put(session, mixed)
    return iri, other


@pytest.mark.spec("rp-graphql-surface", HANGS, "the members of a shelf, typed")
@pytest.mark.parametrize(
    ("asked", "sent", "kinds"),
    [
        ({}, {}, ["Book", "Magazine", "Shelf"]),
        ({"deep": False}, {"deep": "false"}, ["Book", "Magazine", "Shelf"]),
        ({"deep": True}, {"deep": "true"}, ["Book", "Book", "Magazine"]),
        ({"limit": 1, "offset": 1}, {"limit": 1, "offset": 1}, None),
    ],
    ids=["named", "not-deep", "deep", "a-page"],
)
async def test_the_members_of_a_shelf_are_rest_s_each_of_its_own_type(
    asked: dict[str, Any], sent: dict[str, Any], kinds: list[str] | None
) -> None:
    async with library() as scene:
        shelf, hidden = await mixed_shelf(scene)
        await ban_reading(scene, hidden)
        page = (await by_rest(scene, "members", shelf, **sent)).json()
        assert page["hidden_count"] == 1, "the premise: a member ada may not read"
        if kinds:
            assert sorted(item["type"] for item in page["items"]) == kinds, "the premise: its kinds"
        own = {"Book": ("label",), "Magazine": ("description",), "Shelf": ()}
        items = [
            {key: item[key] for key in ("type", "id", *own[item["type"]])} for item in page["items"]
        ]
        answer = await post(scene, TYPED_MEMBERS, id=shelf, **asked)
        assert answer == {"data": {"rpMembers": {**page, "items": items}}}, "in REST's order"


@pytest.mark.spec("rp-graphql-surface", HANGS, "the members of a shelf, typed")
async def test_a_protected_slot_of_a_member_is_hidden_as_on_rest() -> None:
    async with library(toy_args={"rules": policy_with("published")}) as scene:
        dated = await made(scene, "books", {**DUNE_BODY, "published": "2020-01-01"})
        shelf = await made(scene, "shelves", body_of(nesting_shelf("Dated", [dated])))
        query = list_query("rpMembers", "{ items { id ... on Book { published } } }")
        for who, shown in ((ADA, "2020-01-01"), (RITA, None)):  # rita is no cataloguer
            (item,) = (await by_rest(scene, "members", shelf, who)).json()["items"]
            assert item.get("published") == shown, f"the premise: what REST shows {who}"
            answer = await post(scene, query, headers=scene.headers(who), id=shelf)
            items = [{"id": dated, "published": shown}]
            assert answer == {"data": {"rpMembers": {"items": items}}}, f"the member for {who}"


@pytest.mark.spec("rp-graphql-surface", HANGS, "ten lists in one request")
async def test_a_member_past_the_budget_is_refused_and_not_read() -> None:
    async with library(max_aggregates=3) as scene:
        books = [
            await made(scene, "books", {**DUNE_BODY, "label": label}) for label in ("a", "b", "c")
        ]
        held = [scene.book_iri, *books]
        shelf = await made(scene, "shelves", body_of(nesting_shelf("Four", held)))
        store = scene.service.store
        before = len(store.sent("query"))
        answer = await post(scene, list_query("rpMembers", "{ total items { id } }"), id=shelf)
        listed = sorted(held)
        items = [{"id": listed[0]}, {"id": listed[1]}, None, None]
        assert answer["data"] == {"rpMembers": {"total": 4, "items": items}}, "one for the list"
        refused = [(["rpMembers", "items", at], "bad-query") for at in (2, 3)]
        assert problems(answer) == refused, "the budget's refusal on each of the rest"
        whole = [q for q in store.sent("query")[before:] if "GRAPH ?g { ?s ?p ?o }" in q]
        assert len(whole) == 1, "one read of whole graphs, after the budget was asked"
        assert [iri in whole[0] for iri in listed] == [True, True, False, False], "of the two"


@pytest.mark.spec("rp-graphql-surface", HANGS, "the same lists as the HTTP API")
async def test_the_comments_of_a_book_are_rest_s_page_key_by_key() -> None:
    async with commented() as scene:
        query = list_query(
            "rpComments", every_key(build_schema(scene.service.kit).get_type("RpThreadPage"))
        )
        for offset, slots in enumerate((None, {"severity": "major"})):
            paging = {"limit": 1, "offset": offset}
            page = (await by_rest(scene, "comments", **paging)).json()
            assert page["authors"], "the premise: a named author"
            assert page["caller_roles"] == ["librarian"], "the premise: the role ada holds"
            assert "librarian" in page["audience_roles"], "the premise: the roles to address"
            (comment,) = page["comments"]
            own = {key: comment.pop(key) for key in ("severity",) if key in comment}
            assert (own or None) == slots, "the premise: the slot of the extension in REST's JSON"
            page["comments"] = [{**comment, "fields": slots}]
            answer = await post(scene, query, id=scene.book_iri, **paging)
            assert "errors" not in answer, answer
            assert bare(answer["data"]["rpComments"]) == bare(page), f"the page of {paging}"


@pytest.mark.spec("rp-graphql-surface", HANGS, "the same lists as the HTTP API")
async def test_the_comments_say_whether_the_names_were_read() -> None:
    async with commented() as scene:
        query = list_query("rpComments", "{ names_read authors { display_name } }")
        read = {"names_read": True, "authors": [{"display_name": "Ada Lovelace"}]}
        for identity, page in (
            (scene.service.kit.identity, read),
            (NoIdentity(), {"names_read": False, "authors": []}),
        ):
            scene.service.kit.identity = identity
            answer = await post(scene, query, id=scene.book_iri)
            assert answer == {"data": {"rpComments": page}}, f"with {type(identity).__name__}"


@pytest.mark.spec("rp-graphql-surface", HANGS, "a comment for another role")
@pytest.mark.parametrize(
    ("who", "seen"),
    [(RITA, ["Which third?"]), (ADA, ["Which third?", "Cite this"])],
    ids=["another-role", "its-role"],
)
async def test_a_comment_for_one_role_is_shown_and_counted_for_it_only(
    who: str, seen: list[str]
) -> None:
    async with commented() as scene:
        query = list_query("rpComments", "{ total comments { body_value } }")
        answer = await post(scene, query, headers=scene.headers(who), id=scene.book_iri)
        expected = {"total": len(seen), "comments": [{"body_value": text} for text in seen]}
        assert answer == {"data": {"rpComments": expected}}, f"what {who} sees, oldest first"
        rest_total = (await by_rest(scene, "comments", who=who)).json()["total"]
        assert rest_total == len(seen), "and REST counts the same"


@pytest.mark.spec("rp-graphql-surface", HANGS, "the same lists as the HTTP API")
@LISTS
async def test_the_id_a_book_answers_with_finds_its_list(field: str, path: str) -> None:
    # the tenants live below a prefix of the model's context, so a document's own id is compact
    below_a_prefix = IriPolicy(tenant_template="https://w3id.org/linkml/{tenant_id}")
    async with library(toy_args={"iri_policy": below_a_prefix}) as scene:
        shelf = await shelf_for(scene, path)
        kind = "shelf" if shelf else "book"
        query = f"query($id: ID!) {{ {kind}(id: $id) {{ id }} }}"
        found = await post(scene, query, id=shelf or scene.book_iri)
        compact = found["data"][kind]["id"]
        assert compact.startswith("linkml:"), f"the premise: a compact id, {compact}"
        answer = await post(scene, list_query(field, "{ limit }"), id=compact)
        assert answer == {"data": {field: {"limit": 50}}}, f"the {path} of the {kind}"


@pytest.mark.spec("rp-graphql-surface", HANGS, "a caller without the right")
@LISTS
@pytest.mark.parametrize(
    ("banned", "limit", "slug"),
    [(True, 1, "forbidden"), (True, 0, "forbidden"), (False, 0, "bad-query")],
    ids=["unreadable", "unreadable-before-a-wrong-limit", "wrong-limit"],
)
async def test_a_refused_list_is_rest_s_problem(
    field: str, path: str, banned: bool, limit: int, slug: str
) -> None:
    async with library() as scene:
        shelf = await shelf_for(scene, path)
        iri = shelf or scene.book_iri
        if banned:
            await ban_reading(scene, iri)
        answer = await post(scene, list_query(field, "{ limit }"), id=iri, limit=limit)
        assert answer["data"] == {field: None}, "the field is null"
        assert problems(answer) == [([field], slug)], "the refusal is on the field"
        same_problem(answer, await by_rest(scene, path, shelf, limit=limit))


@pytest.mark.spec("rp-graphql-surface", HANGS, "an aggregate the HTTP API has no such list for")
@LISTS
async def test_what_rest_has_no_list_of_is_not_found(field: str, path: str) -> None:
    async with library() as scene:
        nothing = [await moved_twice(scene)]
        if (field, path) in (MOVES, ASSIGNMENTS):  # a shelf follows no workflow
            nothing.append(await made(scene, "shelves", body_of(nesting_shelf("Poetry"))))
        if (field, path) == MEMBERS:  # a book is no collection
            nothing.append(scene.book_iri)
        for iri in nothing:
            answer = await post(scene, list_query(field, "{ limit }"), id=iri)
            assert answer["data"] == {field: None}, f"no {path} of {iri}"
            assert problems(answer) == [([field], "not-found")], f"not found: {iri}"


@pytest.mark.spec("rp-graphql-surface", HANGS, "a family the consumer declined")
def test_a_list_field_is_there_when_rest_mounts_its_route(tmp_path: Path) -> None:
    unmoved = library_with(tmp_path, (BOOK_TAG, BOOK_TAG.replace("      workflow: review\n", "")))
    uncollected = schema_without_collection_classes(tmp_path / "uncollected", imports=True)
    unassigned = Declined(frozenset({"assignees"}), frozenset())
    uncommented = Declined(frozenset({"comments"}), frozenset())
    undiscussed = named_kit("classes: {Thing: {}}")  # no ``Comment``, workflow or collection
    of_moves, of_collections = {"rpTransitions", "rpAssignments"}, {"rpCollections", "rpMembers"}
    every = {*of_moves, "rpHistory", "rpReferrers", *of_collections, "rpComments"}
    for kit, without, has in (
        (ToyService().kit, NOTHING_DECLINED, every),  # its workflow is not assignable
        (ToyService(schema=unmoved).kit, NOTHING_DECLINED, every - of_moves),
        (ToyService(schema=uncollected).kit, NOTHING_DECLINED, every - of_collections),
        (ToyService().kit, unassigned, every - {"rpAssignments"}),
        (ToyService().kit, uncommented, every - {"rpComments"}),
        (undiscussed, NOTHING_DECLINED, {"rpHistory", "rpReferrers"}),
    ):
        query = build_schema(kit, declined=without).query_type
        assert query is not None
        assert every & set(query.fields) == has, f"the fields with {without} declined"


@pytest.mark.spec("rp-graphql-surface", HANGS)
@LISTS
async def test_rest_s_list_loads_the_caller_s_access_once(field: str, path: str) -> None:
    async with library() as scene:
        store, record = scene.service.store, str(scene.service.kit.iris.access(scene.tenant_iri))
        shelf = await shelf_for(scene, path)
        before = len(store.sent("query"))
        answer = await by_rest(scene, path, shelf)
        assert answer.status_code == 200, f"the page of {field} is answered"
        loads = [q for q in store.sent("query")[before:] if record in q]
        assert len(loads) == 1, "the shared read takes the access of the route's dependency"


def assignable_query(keys: str) -> str:
    return (
        "query($limit: Int, $offset: Int)"
        f" {{ rpAssignable(limit: $limit, offset: $offset) {keys} }}"
    )


async def assignable_by_rest(scene: Scene, who: str = ADA, **paging: int) -> httpx.Response:
    """REST's page of who can be assigned in the scene's tenant."""
    url = f"{scene.tenant}/rp-assignable"
    return await scene.http.get(url, params=paging, headers=scene.headers(who))


@pytest.mark.spec("rp-graphql-surface", ASSIGNS)
async def test_who_can_be_assigned_is_rest_s_page_key_by_key() -> None:
    async with library() as scene:
        ada = AccountSummary(account_id=ADA, user_name=ADA, active=True)
        scene.service.kit.identity = FakeIdentity([ada], names={ADA: "Ada Lovelace"})
        page = build_schema(scene.service.kit).get_type("RpAssignablePage")
        for offset, listed in enumerate((ADA, RITA)):
            paging = {"limit": 1, "offset": offset}
            expected = (await assignable_by_rest(scene, **paging)).json()
            principals = [item["principal"] for item in expected["principals"]]
            assert principals == [principal_of(listed)], "the premise: one principal on the page"
            assert expected["caller"] == principal_of(ADA), "the premise: REST names who asks"
            answer = await post(scene, assignable_query(every_key(page)), **paging)
            assert "errors" not in answer, answer
            assert bare(answer["data"]["rpAssignable"]) == expected, f"the page of {paging}"


async def rita_reads_one_book(scene: Scene) -> None:
    """rita holds a role on the scene's book, and none on the tenant."""
    one_book = RoleDefinition(role="book-reader", level=RoleLevel.AGGREGATE, actions=[Action.READ])
    use_roles(scene, [*load_role_definitions(ROLES), one_book])
    book = graph_of(scene.book_iri)
    ada = Grant(assignee=principal_of(ADA), target=scene.tenant_iri, role="librarian")
    rita = Grant(assignee=principal_of(RITA), target=book, role=one_book.role)
    await scene.set_grants(GrantSet(grants=[ada, rita]))
    answer = await scene.http.get(scene.book, headers=scene.headers(RITA))
    assert answer.status_code == 200, "the premise: rita reads the book"


@pytest.mark.spec("rp-graphql-surface", ASSIGNS, "who can be assigned")
@pytest.mark.parametrize(
    ("who", "limit", "slug"),
    [(RITA, 1, "not-found"), (RITA, 0, "not-found"), (ADA, 0, "bad-query")],
    ids=["one-book", "one-book-before-a-wrong-limit", "wrong-limit"],
)
async def test_who_can_be_assigned_is_refused_with_rest_s_problem(
    who: str, limit: int, slug: str
) -> None:
    async with library() as scene:
        await rita_reads_one_book(scene)
        query = assignable_query("{ total }")
        answer = await post(scene, query, headers=scene.headers(who), limit=limit)
        assert answer.get("data") == {"rpAssignable": None}, f"the field is null: {answer}"
        assert problems(answer) == [(["rpAssignable"], slug)], "the refusal is on the field"
        same_problem(answer, await assignable_by_rest(scene, who, limit=limit))


@pytest.mark.spec("rp-graphql-surface", ASSIGNS)
@pytest.mark.parametrize(
    ("assignable", "declined", "there"),
    [(True, (), True), (True, ("assignees",), False), (False, (), False)],
    ids=["assignable", "declined", "no-assignable-workflow"],
)
def test_who_can_be_assigned_is_asked_where_rest_mounts_its_route(
    tmp_path: Path, assignable: bool, declined: tuple[str, ...], there: bool
) -> None:
    unassigned = written(tmp_path, "review.yaml", REVIEW_FOR_REVIEWERS)
    toy = ToyService() if assignable else ToyService(workflows=[unassigned])
    query = build_schema(toy.kit, declined=Declined(frozenset(declined), frozenset())).query_type
    assert query is not None
    assert ("rpAssignable" in query.fields) == there, f"with {declined} declined"
