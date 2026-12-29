"""The collaboration writes over GraphQL: a comment is stored and answered as REST's (graphql-rest-coverage D-13)."""

from typing import Any, cast

import pytest

from rdf_persistence.api import ServiceKit
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.api.entrypoints.route_checks import NOTHING_DECLINED, Declined
from rdf_persistence.iris.services.generated.rp_iris_services import IriPolicy
from tests.parity_runner import bare
from tests.scene import Scene
from tests.toy_service import ADA, RITA, ToyService
from tests.unit.api.graphql_around_lists import by_rest, list_query
from tests.unit.api.graphql_kit import named_kit
from tests.unit.api.graphql_writes import library, post, problems, same_problem, settings
from tests.unit.api.test_graphql_around import every_key
from tests.unit.api.test_surface_collaboration import UnreadStore

WRITES = "GraphQL writes comments and assignments"
pytestmark = pytest.mark.spec("rp-graphql-surface", WRITES)
AS_REST = pytest.mark.spec("rp-graphql-surface", WRITES, "a comment is the HTTP API's comment")
APPLIED = pytest.mark.spec(
    "rp-graphql-surface",
    "An applied mutation is answered as applied",
    "an applied mutation whose answer fails",
)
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
    # the tenants live below a prefix of the model's context, so a document's own id is compact
    below_a_prefix = IriPolicy(tenant_template="https://w3id.org/linkml/{tenant_id}")
    async with library(toy_args={"iri_policy": below_a_prefix}) as scene:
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
