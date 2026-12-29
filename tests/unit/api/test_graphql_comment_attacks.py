"""Attacks on ``rpComment`` (graphql-rest-coverage 3.3): what it stores, refuses and answers, beside REST's comment."""

import re
from typing import Any

import httpx
import pytest
from rdflib import RDF, XSD, BNode, Graph, Literal, URIRef
from rdflib.compare import isomorphic

from rdf_persistence.core.domain.exceptions import StoreUnavailable
from rdf_persistence.schema.services import vocabulary as v
from tests.scene import Scene, ban_reading, commenting_rules, grant_role
from tests.toy_service import ADA, DUNE_BODY, RITA, body_of, nesting_shelf, principal_of
from tests.unit.api.graphql_around_lists import by_rest, list_query
from tests.unit.api.graphql_attacks import REFUSED, second_tenant, stored_text
from tests.unit.api.graphql_writes import library, made, post, problems, same_problem
from tests.unit.api.transition_scene import assign

pytestmark = pytest.mark.spec("rp-graphql-surface", "GraphQL writes comments and assignments")
AS_REST = pytest.mark.spec(
    "rp-graphql-surface",
    "GraphQL writes comments and assignments",
    "a comment is the HTTP API's comment",
)
COMMENT = "rpComment(id: $id, input: $input)"
MUTATION = f"mutation($id: ID!, $input: RpCommentRequest!) {{ {COMMENT} {{ id }} }}"
HELLO = {"body_value": "see p. 3"}
DESCRIBED = "http://purl.org/dc/terms/description"
_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


async def over_http(scene: Scene, sent: Any, on: str = "", who: str = ADA) -> httpx.Response:
    """REST's comment by the target's IRI: the one route that takes any IRI, as ``rpComment`` does."""
    url, target = f"{scene.tenant}/rp-comments", {"target": on or scene.book_iri}
    return await scene.http.post(url, params=target, json=sent, headers=scene.headers(who))


async def over_graphql(scene: Scene, sent: Any, on: str = "", who: str = ADA) -> dict[str, Any]:
    headers = scene.headers(who)
    return await post(scene, MUTATION, headers=headers, id=on or scene.book_iri, input=sent)


async def refused_by_both(scene: Scene, sent: Any, on: str = "", who: str = ADA) -> str:
    """Both refuse ``sent`` with one problem and store nothing; the slug of the problem."""
    before = await stored_text(scene)
    answer, refused = (
        await over_graphql(scene, sent, on, who),
        await over_http(scene, sent, on, who),
    )
    assert answer["data"] == {"rpComment": None}, f"refused on the field: {sent} {on}"
    same_problem(answer, refused)
    assert await stored_text(scene) == before, f"nothing is stored: {sent} {on}"
    return problems(answer)[0][1]


async def texts(scene: Scene) -> list[str]:
    """The texts of the comments on the scene's book, as REST lists them to ada."""
    return [c["body_value"] for c in (await by_rest(scene, "comments")).json()["comments"]]


# -- 1, 2: the target ------------------------------------------------------------------------------


@REFUSED
async def test_a_target_is_refused_as_over_rest() -> None:
    async with library() as scene:
        other = await second_tenant(scene, "zed")
        part = (await scene.http.get(scene.book, headers=scene.headers(ADA))).json()["chapters"][0]
        own = (await over_graphql(scene, HELLO))["data"]["rpComment"]["id"]
        absent = f"{scene.book_iri.rsplit('/', 1)[0]}/00000000-0000-4000-8000-000000000001"
        targets = [other["book"], other["tenant"], absent, own, part["id"], scene.tenant_iri]
        targets += ["no iri", f"{scene.book_iri}/graph", f" {scene.book_iri}", "x> } ; DROP ALL"]
        found = [await refused_by_both(scene, HELLO, on) for on in targets]
        assert set(found) == {"not-found"}, "no answer tells another tenant's from none"
        for on in (scene.book_iri, absent):
            assert await refused_by_both(scene, HELLO, on, RITA) == "forbidden", on
        await ban_reading(scene, scene.book_iri)
        await refused_by_both(scene, HELLO)


# -- 3: the comment replied to ---------------------------------------------------------------------


@REFUSED
async def test_a_reply_to_what_its_caller_does_not_see_is_refused_as_over_rest() -> None:
    async with library(toy_args={"rules": commenting_rules()}) as scene:
        await grant_role(scene, "pat", "reviewer")
        second = await made(scene, "books", DUNE_BODY)
        elsewhere = (await over_graphql(scene, HELLO, second))["data"]["rpComment"]["id"]
        hidden = {**HELLO, "comment_audience": ["librarian"]}
        secret = (await over_graphql(scene, hidden))["data"]["rpComment"]["id"]
        for parent in (secret, elsewhere, f"{secret}0", scene.book_iri, "no iri", ""):
            slug = await refused_by_both(scene, {**HELLO, "replies_to": parent}, who="pat")
            assert slug == "not-found", f"a hidden comment is as an absent one: {parent}"
        answer = await over_graphql(scene, {**HELLO, "replies_to": secret})
        assert answer["data"]["rpComment"], "one who sees it replies"


# -- 4, 5: what the client may not set -------------------------------------------------------------


@REFUSED
async def test_a_value_no_comment_takes_is_refused_as_over_rest() -> None:
    async with library() as scene:
        deep: Any = "major"
        for _ in range(100):
            deep = [deep]
        for own in (
            *({key: "urn:x"} for key in ("id", "creator", "created", "has_target", "@id", "@type")),
            *({"severity": value} for value in ("bogus", ["major"], {"a": 1}, 1.5, True, deep)),
            *([], "", 0, False, ["severity"], {"severity": "major", "nope": 1}),
        ):
            assert await refused_by_both(scene, {**HELLO, "fields": own}) == "invalid-body", own
        for wrong in ({"comment_audience": ["nope"]}, {"comment_audience": ["admin"]}):
            assert await refused_by_both(scene, {**HELLO, **wrong}) == "invalid-body", wrong


async def test_what_the_input_types_refuse_rest_refuses_too() -> None:
    async with library() as scene:
        before = await stored_text(scene)
        for wrong in (
            {"creator": "urn:x"},
            {"created": "2020-01-01T00:00:00Z"},
            {"id": "urn:x"},
            {"type": "Comment"},
            {"severity": "major"},
            {"body_value": 5},
            {"body_value": None},
            {"comment_audience": [None]},
            {"anchor": {}},
        ):
            answer = await over_graphql(scene, {**HELLO, **wrong})
            assert "data" not in answer, f"the document is refused before it runs: {wrong}"
            assert (await over_http(scene, {**HELLO, **wrong})).status_code == 422, wrong
        assert await stored_text(scene) == before, "nothing is stored"


# Counterexample: ``_comment`` validates a dict and REST validates JSON text, so pydantic's words differ.
@REFUSED
async def test_a_selector_that_is_no_object_is_rest_s_problem() -> None:
    async with library() as scene:
        anchor = {"has_source": scene.book_iri, "anchored_property": DESCRIBED}
        await refused_by_both(scene, {**HELLO, "anchor": {**anchor, "has_selector": "a third"}})


# -- 6: the size -----------------------------------------------------------------------------------


async def test_a_text_is_taken_to_rest_s_limits_and_no_further() -> None:
    async with library(toy_args={"max_body_bytes": 40_000}) as scene:
        for blank in ("", " \n\t"):
            assert await refused_by_both(scene, {"body_value": blank}) == "invalid-body"
        long, odd = "é" * 15_000, 'x" . <urn:evil> <urn:p> "o\n\x00\x1f\u2028\ufffe'
        for text in (long, odd):  # the long one is over ``max_query_bytes``, which bounds no write
            assert (await over_graphql(scene, {"body_value": text}))["data"]["rpComment"], text[:9]
        over = {"body_value": "x" * 40_000}
        url, asked = f"{scene.tenant}/rp-graphql", {"id": scene.book_iri, "input": over}
        refused = await scene.http.post(
            url, json={"query": MUTATION, "variables": asked}, headers=scene.headers(ADA)
        )
        assert refused.status_code == (await over_http(scene, over)).status_code == 413
        assert sorted(await texts(scene)) == sorted([long, odd]), "as sent, and no other"


# Counterexample: a cut answer keeps ``body_value``, once for each name it is asked by, with no bound.
@pytest.mark.spec("rp-graphql-surface", "GraphQL bounds the size of an answer")
async def test_a_cut_answer_does_not_repeat_the_text_past_the_limit() -> None:
    async with library(max_result_bytes=1000) as scene:
        names = " ".join(f"a{n}: body_value" for n in range(150))
        query = MUTATION.replace("{ id }", f"{{ {names} }}")
        sent = {
            "query": query,
            "variables": {"id": scene.book_iri, "input": {"body_value": "x" * 5000}},
        }
        answer = await scene.http.post(
            f"{scene.tenant}/rp-graphql", json=sent, headers=scene.headers(ADA)
        )
        assert "applied" in answer.json()["errors"][0]["extensions"], "the premise: it is cut"
        most = 1000 + len(answer.request.content)
        assert len(answer.content) <= most, "no more than the limit and what was sent"


# -- 7: several in one request ---------------------------------------------------------------------


@pytest.mark.spec(
    "rp-graphql-surface",
    "A refused mutation carries the HTTP API's problem",
    "one refused mutation beside one that succeeds",
)
async def test_comments_beside_other_writes_are_stored_in_order_each_alone() -> None:
    async with library() as scene:
        said = "rpComment(id: $id, input: {body_value: %s}) { body_value }"
        answer = await post(
            scene,
            "mutation($id: ID!, $v: String!) {"
            f" a: {said % '"one"'} b: {said % '" "'}"
            ' c: updateBook(id: $id, version: $v, set: {label: "Retitled"}) { label }'
            f" d: {said % '"two"'}"
            ' e: moveBook(id: $id, version: $v, to: "in_review") { id }'
            f" f: {said % '"three"'} }}",
            id=scene.book_iri,
            v=scene.book_etag.strip('"'),
        )
        assert answer["data"] == {
            "a": {"body_value": "one"},
            "b": None,
            "c": {"label": "Retitled"},  # a comment leaves the version the client read
            "d": {"body_value": "two"},
            "e": None,
            "f": {"body_value": "three"},
        }
        assert problems(answer) == [(["b"], "invalid-body"), (["e"], "conflict")]
        assert await texts(scene) == ["one", "two", "three"], "in the order of the document"


# -- 8: the store fails ----------------------------------------------------------------------------


async def test_a_store_that_takes_no_comment_is_named_in_no_answer() -> None:
    async with library() as scene:
        before = await stored_text(scene)
        for error, slug in (
            (StoreUnavailable("http://fuseki.internal:3030 refused"), "unavailable"),
            (RuntimeError("http://fuseki.internal:3030 refused"), "internal-error"),
        ):
            scene.service.store.fails_with = error
            answer = await over_graphql(scene, HELLO)
            scene.service.store.fails_with = None
            assert answer["data"] == {"rpComment": None}, "not applied"
            assert problems(answer) == [(["rpComment"], slug)], answer
            assert "fuseki" not in str(answer), "nothing of the store"
            assert await stored_text(scene) == before, "nothing is stored"


# -- 9: not run as a mutation ----------------------------------------------------------------------


async def test_a_comment_is_stored_only_by_a_mutation_that_selects_it() -> None:
    async with library() as scene:
        before = await stored_text(scene)
        field = f'rpComment(id: "{scene.book_iri}", input: {{body_value: "x"}})'
        for asked, runs in (
            (f"query {{ {field} {{ id }} }}", False),
            (f"subscription {{ {field} {{ id }} }}", False),
            (f"mutation {{ {field} @skip(if: true) {{ id }} }}", True),
            (f"mutation {{ ... @include(if: false) {{ {field} {{ id }} }} }}", True),
        ):
            answer = await post(scene, asked)
            assert (answer == {"data": {}}) is runs, f"{asked}: {answer}"
            assert await stored_text(scene) == before, f"nothing is stored: {asked}"
        both = f"query Q {{ __typename }} mutation M {{ {field} @include(if: true) {{ id }} }}"
        for name, stored in (("Q", []), ("M", ["x"])):
            await scene.http.post(
                f"{scene.tenant}/rp-graphql",
                json={"query": both, "operationName": name},
                headers=scene.headers(ADA),
            )
            assert await texts(scene) == stored, f"the operation named runs, once: {name}"


# -- 10: the right is lost -------------------------------------------------------------------------


async def test_a_right_lost_between_two_comments_refuses_the_second() -> None:
    async with library() as scene:
        store = scene.service.store

        async def ban() -> None:
            store.after_update = None
            await ban_reading(scene, scene.book_iri)

        store.after_update = ban  # as the first comment is stored
        two = MUTATION.replace(COMMENT, f"a: {COMMENT} {{ id }} b: {COMMENT}")
        async with scene.service.kit.relay.paused():
            answer = await post(scene, two, id=scene.book_iri, input=HELLO)
        assert answer["data"]["a"], "the first is stored, so it is not answered as refused"
        assert answer["data"]["b"] is None, "each field asks for the right anew"
        assert [path for path, _ in problems(answer)] == [["b"]], answer
        same_problem(answer, await over_http(scene, HELLO))
        stored = await stored_text(scene)
        assert stored.count(HELLO["body_value"]) == 1, "one comment"


# -- 11: a role held as an assignee only -----------------------------------------------------------


async def test_only_the_assignee_of_the_book_comments_and_reads_for_that_role() -> None:
    async with library() as scene:
        for who in ("pat", "quin"):
            for role in ("reader", "reviewer"):
                await grant_role(scene, who, role)
        second = await made(scene, "books", DUNE_BODY)
        url = f"{scene.tenant}/books/{second.rsplit('/', 1)[1]}"
        etag = (await scene.http.get(url, headers=scene.headers(ADA))).headers["etag"]
        for who, tag, on in (("pat", scene.book_etag, None), ("quin", etag, url)):
            done = await assign(scene, ADA, [principal_of(who)], tag, on)
            assert done.status_code == 200, done.text
        for_role = {"body_value": "for reviewers", "comment_audience": ["reviewer"]}
        first = (await over_graphql(scene, for_role, who="pat"))["data"]["rpComment"]["id"]
        reply = {**for_role, "replies_to": first}
        assert (await over_graphql(scene, reply, who="pat"))["data"]["rpComment"], "and replies"
        assert await refused_by_both(scene, HELLO, who="quin") == "forbidden", "not on this book"
        listed = list_query("rpComments", "{ total }")
        for who, total in (("pat", 2), ("quin", 0), (ADA, 0)):
            found = await post(scene, listed, headers=scene.headers(who), id=scene.book_iri)
            assert found == {"data": {"rpComments": {"total": total}}}, who


# -- 12: the graph and the activity ----------------------------------------------------------------


async def statements(scene: Scene) -> set[tuple[Any, ...]]:
    """Every statement of the tenant's database, but the relay's own marks."""
    dataset = scene.service.kit.tenancy.database_of(scene.tenant_iri)
    every = "SELECT ?g ?s ?p ?o WHERE { GRAPH ?g { ?s ?p ?o } }"
    rows = await scene.service.store.query(dataset, every)
    return {tuple(row) for row in rows if row[2] not in v.RELAY_PLUMBING}


def left(before: set[tuple[Any, ...]], after: set[tuple[Any, ...]]) -> tuple[Graph, list[Any]]:
    """What a write added, as a graph with its minted IRIs and version blank and its times masked, and the classes of its activities."""
    assert before <= after, "a comment removes nothing"
    known = set(_ID.findall(" ".join(str(term) for row in before for term in row)))
    graph = Graph()

    def said(term: Any) -> Any:
        if isinstance(term, Literal) and term.datatype == XSD.dateTime:
            return Literal("a time")
        if set(_ID.findall(str(term))) <= known:
            return term
        node = BNode(re.sub(r"\W", "_", str(term)))
        shape = _ID.sub(lambda m: m[0] if m[0] in known else "*", str(term))
        graph.add((node, URIRef("urn:shape"), Literal(shape)))
        return node

    for row in after - before:
        quad = BNode()
        for place, term in zip("gspo", row, strict=True):
            graph.add((quad, URIRef(f"urn:{place}"), said(term)))
    started = {row[1] for row in after - before if row[2] == v.ACTIVITY_STARTED}
    kinds = sorted(str(o) for _, s, p, o in after - before if s in started and p == RDF.type)
    return graph, kinds


@AS_REST
async def test_a_comment_leaves_the_graph_and_the_activity_rest_leaves() -> None:
    async with library() as scene:
        first = (await over_graphql(scene, HELLO))["data"]["rpComment"]["id"]
        shelf = await made(scene, "shelves", body_of(nesting_shelf()))
        anchor = {"has_source": scene.book_iri, "anchored_property": DESCRIBED}
        position = {"type": "TextPositionSelector", "start_position": 1, "end_position": 2}
        for sent, on in (
            ({"replies_to": first, "fields": {"severity": "major"}}, ""),
            ({"comment_audience": ["reader", "reader"], "comment_references": [shelf]}, ""),
            ({"comment_audience": [], "comment_references": [], "fields": {}}, ""),
            ({"anchor": {**anchor, "has_selector": position}}, ""),
            ({"fields": {"severity": None}}, shelf),
        ):
            body = {**HELLO, **sent}
            start = await statements(scene)
            assert (await over_http(scene, body, on)).status_code == 201, sent
            middle = await statements(scene)
            assert (await over_graphql(scene, body, on))["data"]["rpComment"], sent
            (by_http, done), (by_graphql, did) = (
                left(start, middle),
                left(middle, await statements(scene)),
            )
            assert done == did != [], f"the same kind of activity: {sent}"
            assert isomorphic(by_http, by_graphql), f"the same graph: {sent}"
