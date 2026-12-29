"""The collaboration writes over GraphQL: a comment is stored and answered as REST's (graphql-rest-coverage D-13)."""

from pathlib import Path
from typing import Any, cast

import pytest

from rdf_persistence.api import ServiceKit
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.api.entrypoints.route_checks import NOTHING_DECLINED, Declined
from rdf_persistence.core.domain.exceptions import NotFound
from rdf_persistence.iris.services.generated.rp_iris_services import IriPolicy
from tests.parity_runner import bare
from tests.scene import Scene, ban_reading
from tests.toy import REVIEW_WORKFLOW
from tests.toy_service import ADA, RITA, ToyService, principal_of
from tests.unit.api.graphql_around_lists import by_rest, list_query
from tests.unit.api.graphql_kit import named_kit
from tests.unit.api.graphql_writes import (
    library,
    made,
    post,
    problems,
    rest,
    same_problem,
    settings,
    version_of,
)
from tests.unit.api.test_graphql_applied import applied_of
from tests.unit.api.test_graphql_around import every_key
from tests.unit.api.test_surface_collaboration import UnreadStore, assignees_by_rest
from tests.unit.api.transition_scene import (
    ISSUE,
    ISSUE_WORKFLOW,
    MAGAZINE_TAG,
    REVIEW_FOR_REVIEWERS,
    library_with,
    unread_after_write,
    written,
)

WRITES = "GraphQL writes comments and assignments"
pytestmark = pytest.mark.spec("rp-graphql-surface", WRITES)
AS_REST = pytest.mark.spec("rp-graphql-surface", WRITES, "a comment is the HTTP API's comment")
APPLIED = pytest.mark.spec(
    "rp-graphql-surface",
    "An applied mutation is answered as applied",
    "an applied mutation whose answer fails",
)
TAKEN = pytest.mark.spec("rp-graphql-surface", WRITES, "take and drop")
# the tenants live below a prefix of the model's context, so a document's own id is compact
BELOW_A_PREFIX = IriPolicy(tenant_template="https://w3id.org/linkml/{tenant_id}")
HELLO = {"body_value": "see p. 3"}
# the keys of a comment that differ between two posts of one body
OWN = {"id", "created", "modified"}


def anchored(book: str, selector: dict[str, Any]) -> dict[str, Any]:
    """A comment on the description of ``book``."""
    described = "http://purl.org/dc/terms/description"
    anchor = {"has_source": book, "anchored_property": described, "has_selector": selector}
    return {**HELLO, "anchor": anchor}


async def comment(
    scene: Scene, sent: dict[str, Any], keys: str = "{ id }", *, who: str = ADA, on: str = ""
) -> dict[str, Any]:
    """``rpComment`` on the scene's book, or on the aggregate ``on``."""
    query = (
        "mutation($id: ID!, $input: RpCommentRequest!)"
        f" {{ rpComment(id: $id, input: $input) {keys} }}"
    )
    return await post(scene, query, headers=scene.headers(who), id=on or scene.book_iri, input=sent)


async def thread(scene: Scene) -> list[dict[str, Any]]:
    """The comments of the scene's book, as REST lists them to ada."""
    return (await by_rest(scene, "comments")).json()["comments"]


@AS_REST
@pytest.mark.parametrize("case", ["for a role", "a reply", "an extension's slot", "an anchor"])
async def test_a_comment_is_stored_and_answered_as_rest_s(case: str) -> None:
    async with library() as scene:
        first = (await comment(scene, HELLO))["data"]["rpComment"]["id"]
        quote = {"type": "TextQuoteSelector", "exact_text": "a third"}
        sent = {
            "for a role": {**HELLO, "comment_audience": ["librarian"]},
            "a reply": {**HELLO, "replies_to": first},
            "an extension's slot": {**HELLO, "fields": {"severity": "major"}},
            "an anchor": anchored(scene.book_iri, quote),
        }[case]
        made = await scene.http.post(
            f"{scene.book}/comments", json=sent, headers=scene.headers(ADA)
        )
        assert made.status_code == 201, f"the premise: REST takes it, {made.text}"
        keys = every_key(build_schema(scene.service.kit).get_type("RpComment"))
        answer = await comment(scene, sent, keys)
        assert "errors" not in answer, answer
        found = answer["data"]["rpComment"]
        own = found.pop("fields") or {}
        assert own == sent.get("fields", {}), "the extension's slots, and no other, under fields"
        listed = {item["id"]: item for item in await thread(scene)}
        by_http, by_graphql = listed[made.json()["id"]], listed[found["id"]]
        assert bare({**found, **own}) == bare(by_graphql), "the answer is what REST lists"
        stored = [{k: v for k, v in c.items() if k not in OWN} for c in (by_http, by_graphql)]
        assert stored[0] == stored[1], "and it is stored as REST stores it"


@AS_REST
async def test_a_comment_for_a_role_is_hidden_from_another() -> None:
    async with library() as scene:
        await comment(scene, {**HELLO, "comment_audience": ["librarian"]})
        query = list_query("rpComments", "{ comments { body_value } }")
        for who, seen in ((ADA, [HELLO]), (RITA, [])):
            answer = await post(scene, query, headers=scene.headers(who), id=scene.book_iri)
            assert answer == {"data": {"rpComments": {"comments": seen}}}, f"what {who} sees"


async def test_the_id_a_book_answers_with_takes_a_comment() -> None:
    async with library(toy_args={"iri_policy": BELOW_A_PREFIX}) as scene:
        found = await post(scene, "query($id: ID!) { book(id: $id) { id } }", id=scene.book_iri)
        compact = found["data"]["book"]["id"]
        assert compact.startswith("linkml:"), f"the premise: a compact id, {compact}"
        answer = await comment(scene, HELLO, "{ body_value }", on=compact)
        assert answer == {"data": {"rpComment": HELLO}}, "the comment is on the book"


@pytest.mark.parametrize(
    ("who", "selector", "slug"),
    [
        pytest.param(RITA, None, "forbidden", id="may-read-only"),
        pytest.param(ADA, {"exact_text": 7}, "invalid-body", id="wrong-selector"),
    ],
)
async def test_a_refused_comment_is_rest_s_problem_and_stores_nothing(
    who: str, selector: dict[str, Any] | None, slug: str
) -> None:
    async with library() as scene:
        sent = anchored(scene.book_iri, selector) if selector else HELLO
        answer = await comment(scene, sent, who=who)
        assert answer["data"] == {"rpComment": None}, "the field is null"
        assert problems(answer) == [(["rpComment"], slug)], "the refusal is on the field"
        url, headers = f"{scene.book}/comments", scene.headers(who)
        same_problem(answer, await scene.http.post(url, json=sent, headers=headers))
        assert await thread(scene) == [], "nothing is stored"


@APPLIED
async def test_a_stored_comment_whose_thread_is_unread_is_answered_as_sent() -> None:
    store = UnreadStore()
    toy = ToyService(store=store, toolkit=settings())
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        store.armed = True
        answer = await comment(scene, HELLO, "{ id body_value created }")
        store.armed = store.updated = False
        (stored,) = await thread(scene)
        expected = {"id": stored["id"], **HELLO, "created": None}
        assert answer == {"data": {"rpComment": expected}}, "no refusal: it would be sent twice"


@APPLIED
@pytest.mark.parametrize(
    "keys",
    [
        pytest.param("{ id body_value }", id="its-text"),
        pytest.param(f"{{ {' '.join(f'a{n}: id' for n in range(50))} }}", id="its-id-only"),
    ],
)
async def test_a_comment_cut_for_its_size_is_null_and_named_as_applied(keys: str) -> None:
    async with library(max_result_bytes=1000) as scene:
        answer = await comment(scene, {"body_value": "x" * 1000}, keys)
        (stored,) = await thread(scene)
        assert answer["data"] == {"rpComment": None}, "nothing of the comment"
        (error,) = answer["errors"]
        assert error["extensions"] == {"applied": {"id": stored["id"]}}, "applied, with its id"


@APPLIED
async def test_a_comment_cut_beside_others_is_told_from_a_refused_one() -> None:
    async with library(max_result_bytes=1000) as scene:
        said = "rpComment(id: $id, input: {body_value: %s}) { body_value }"
        query = (
            "mutation($id: ID!, $v: String!, $long: String!) {"
            f" a: {said % '$long'} b: {said % '" "'}"
            ' c: updateBook(id: $id, version: $v, set: {label: "New"}) { id label } }'
        )
        version = scene.book_etag.strip('"')
        answer = await post(scene, query, id=scene.book_iri, v=version, long="x" * 1000)
        book = {"id": scene.book_iri, "label": None}
        assert answer["data"] == {"a": None, "b": None, "c": book}, "the book keeps its object"
        applied = {e["path"][0]: "applied" in e["extensions"] for e in answer["errors"]}
        assert applied == {"a": True, "b": False, "c": True}, "only the refused one is not applied"


async def test_a_variable_left_out_of_an_open_value_is_as_null() -> None:
    async with library() as scene:
        query = (
            "mutation($id: ID!, $v: String) { rpComment(id: $id, input:"
            ' {body_value: "x", fields: {severity: $v}}) { fields } }'
        )
        answer = await post(scene, query, id=scene.book_iri)
        assert answer == {"data": {"rpComment": {"fields": None}}}, "no internal error"


def undiscussed() -> ServiceKit:
    """A kit that writes, of a model without the class ``Comment``."""
    kit = cast(Any, named_kit("classes: {Thing: {}}"))
    kit.toolkit = settings()
    kit.documents.served_class = lambda _iris: kit.documents.aggregates["Thing"]
    return kit


@pytest.mark.spec("rp-graphql-surface", WRITES, "a deployment that does not write")
def test_the_comment_is_offered_where_rest_mounts_it_and_writes_are_on() -> None:
    uncommented = Declined(frozenset({"comments"}), frozenset())
    writing = ToyService(toolkit=settings()).kit
    for case, kit, without, offered in (
        ("writes on", writing, NOTHING_DECLINED, True),
        ("deletes only", ToyService(toolkit=settings(writes=False)).kit, NOTHING_DECLINED, False),
        ("no discussion", undiscussed(), NOTHING_DECLINED, False),
        ("declined", writing, uncommented, False),
    ):
        mutation = build_schema(kit, declined=without).mutation_type
        assert mutation is not None, f"the premise: another mutation is there, {case}"
        assert ("rpComment" in mutation.fields) is offered, case
    read_only = ToyService(toolkit=settings(writes=False, deletes=False)).kit
    assert build_schema(read_only).mutation_type is None, "both switches off: no Mutation"


# -- assign (3.4), take and drop (3.5) --

ASSIGN, TAKE, DROP = "rpAssign", "rpTake", "rpDrop"
VERBS = {ASSIGN: "PUT", TAKE: "POST", DROP: "DELETE"}  # REST's, of the same act
EACH = pytest.mark.parametrize("field", list(VERBS))
CHANGED = "{ __typename id version ... on Book { assigned_to } }"


async def change(
    scene: Scene, field: str, who: str = ADA, on: str = "", version: str = ""
) -> dict[str, Any]:
    """The scene's book, or the aggregate ``on``, assigned to rita, or taken or dropped by ``who``."""
    iri, headers = on or scene.book_iri, scene.headers(who)
    if field != ASSIGN:
        query = f"mutation($id: ID!) {{ {field}(id: $id) {CHANGED} }}"
        return await post(scene, query, headers=headers, id=iri)
    query = (
        "mutation($id: ID!, $version: String!, $to: [ID!]!)"
        f" {{ rpAssign(id: $id, version: $version, assigned_to: $to) {CHANGED} }}"
    )
    held, to = version or scene.book_etag.strip('"'), [principal_of(RITA)]
    return await post(scene, query, headers=headers, id=iri, version=held, to=to)


async def left_on_the_book(scene: Scene) -> tuple[list[str], list[dict[str, Any]]]:
    """The assignees of the scene's book, and what each record of their changes says."""
    book = (await rest(scene, "books", scene.book_iri)).json()
    records = (await by_rest(scene, "assignments")).json()["assignments"]
    said = ("assigned_principals", "released_principals", "was_associated_with")
    return book.get("assigned_to", []), [{key: r.get(key) for key in said} for r in records]


@pytest.mark.parametrize(
    ("fields", "assignees"),
    [
        pytest.param([ASSIGN], [principal_of(RITA)], id="assign"),
        pytest.param([TAKE], [principal_of(ADA)], id="take", marks=TAKEN),
        pytest.param([TAKE, DROP], [], id="take-then-drop", marks=TAKEN),
    ],
)
async def test_a_change_of_assignees_is_stored_and_answered_as_rest_s(
    fields: list[str], assignees: list[str]
) -> None:
    async with library() as scene:
        for field in fields:
            assert (await assignees_by_rest(scene, VERBS[field])).status_code == 200, "the premise"
        by_http = await left_on_the_book(scene)
    async with library(toy_args={"iri_policy": BELOW_A_PREFIX}) as scene:
        found = await post(scene, "query($id: ID!) { book(id: $id) { id } }", id=scene.book_iri)
        compact = found["data"]["book"]["id"]
        for field in fields:
            answer = await change(scene, field, on=compact)
        version = await version_of(scene, "books", scene.book_iri)
        assert version != scene.book_etag.strip('"'), "the version moved"
        book = {"__typename": "Book", "id": compact, "version": version}
        changed = answer["data"][fields[-1]]
        assert "errors" not in answer, answer
        assert {**changed, "assigned_to": changed["assigned_to"] or []} == {
            **book,
            "assigned_to": assignees,
        }, "the book as it then stands"
        assert await left_on_the_book(scene) == by_http, "the assignees and records REST leaves"


@pytest.mark.spec("rp-graphql-surface", WRITES, "an assignment on an old version")
async def test_an_assignment_on_an_old_version_is_rest_s_conflict() -> None:
    async with library() as scene:
        assert (await change(scene, TAKE))["data"][TAKE], "the premise: the book moved on"
        before = await left_on_the_book(scene)
        answer = await change(scene, ASSIGN)
        assert answer["data"] == {ASSIGN: None}, "the field is null"
        assert problems(answer) == [([ASSIGN], "conflict")], "the refusal is on the field"
        same_problem(answer, await assignees_by_rest(scene, "PUT"))
        assert await left_on_the_book(scene) == before, "nothing is stored"


@pytest.mark.parametrize(
    ("field", "who", "slug"),
    [
        # a reader has no role on an edge that leaves the draft, so may not even take it
        pytest.param(ASSIGN, RITA, "forbidden", id="may-not-assign"),
        pytest.param(TAKE, RITA, "forbidden", id="may-not-take"),
        *(pytest.param(f, ADA, "forbidden", id=f"{f}-may-not-read") for f in VERBS),
    ],
)
async def test_a_refused_change_of_assignees_is_rest_s_problem_and_stores_nothing(
    field: str, who: str, slug: str
) -> None:
    async with library() as scene:
        if who == ADA:
            await ban_reading(scene, scene.book_iri)
        async with scene.service.kit.relay.paused():  # its marks are updates too
            before = len(scene.service.store.sent("update"))
            answer = await change(scene, field, who)
            assert len(scene.service.store.sent("update")) == before, "nothing is stored"
        assert answer["data"] == {field: None}, "the field is null"
        assert problems(answer) == [([field], slug)], "the refusal is on the field"
        same_problem(answer, await assignees_by_rest(scene, VERBS[field], who))


@EACH
async def test_an_aggregate_whose_workflow_is_not_assignable_is_not_found(
    field: str, tmp_path: Path
) -> None:
    schema = library_with(tmp_path, (MAGAZINE_TAG, f"{MAGAZINE_TAG}      workflow: issue\n"))
    issue = written(tmp_path, "issue.workflow.yaml", ISSUE_WORKFLOW)
    toy_args = {"schema": schema, "workflows": [REVIEW_WORKFLOW, issue]}
    async with library(toy_args=toy_args) as scene:
        iri = await made(scene, "magazines", ISSUE)
        version = await version_of(scene, "magazines", iri)
        async with scene.service.kit.relay.paused():
            before = len(scene.service.store.sent("update"))
            answer = await change(scene, field, on=iri, version=version)
            assert len(scene.service.store.sent("update")) == before, "nothing is stored"
        assert answer["data"] == {field: None}, "the field is null"
        assert problems(answer) == [([field], "not-found")], "REST has no such address"


@APPLIED
@EACH
async def test_a_stored_change_of_assignees_whose_read_fails_is_answered_as_applied(
    field: str,
) -> None:
    async with library() as scene:
        if field == DROP:
            assert (await change(scene, TAKE))["data"][TAKE], "the premise: ada has it to drop"
        before = await version_of(scene, "books", scene.book_iri)
        async with unread_after_write(scene, NotFound("secret")):
            answer = await change(scene, field)
        version = await version_of(scene, "books", scene.book_iri)
        assert version != before, "the change is stored"
        left = {"id": scene.book_iri, "version": version}
        assert answer["data"][field] == {"__typename": "Book", **left, "assigned_to": None}
        assert applied_of(answer, field) == left, "applied, at the version the change returned"


@pytest.mark.spec("rp-graphql-surface", WRITES, "a deployment that does not write")
@EACH
def test_the_changes_of_assignees_are_offered_where_rest_mounts_them_and_writes_are_on(
    field: str, tmp_path: Path
) -> None:
    unassigned = Declined(frozenset({"assignees"}), frozenset())
    writing = ToyService(toolkit=settings()).kit
    review = written(tmp_path, "review.workflow.yaml", REVIEW_FOR_REVIEWERS)
    fixed = ToyService(toolkit=settings(), workflows=[review]).kit
    for case, kit, without, offered in (
        ("writes on", writing, NOTHING_DECLINED, True),
        ("deletes only", ToyService(toolkit=settings(writes=False)).kit, NOTHING_DECLINED, False),
        ("no assignable workflow", fixed, NOTHING_DECLINED, False),
        ("declined", writing, unassigned, False),
    ):
        mutation = build_schema(kit, declined=without).mutation_type
        assert mutation is not None, f"the premise: another mutation is there, {case}"
        assert (field in mutation.fields) is offered, case
