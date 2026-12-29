"""Attacks on the root fields that read what hangs on an aggregate (graphql-rest-coverage 2.14; INV-1, INV-2, INV-7).

Each asks for what the caller may not see, or for more than the budget, and compares with the HTTP
API. ``test_graphql_around_attacks`` holds the attacks on ``rpTransitions`` alone.
"""

from typing import Any

import pytest

from rdf_persistence import GrantSet
from tests.events_follow import reshape_grants
from tests.feature.protected_slots_steps import policy_with
from tests.scene import Scene, ban_reading, grant_role
from tests.toy_service import ADA, DUNE_BODY, RITA, body_of, nesting_shelf, principal_of
from tests.unit.api.graphql_around_lists import (
    LISTS,
    MEMBERS,
    by_rest,
    commented,
    list_query,
    shelf_for,
)
from tests.unit.api.graphql_attacks import second_tenant
from tests.unit.api.graphql_writes import library, made, post, problems, same_problem

HANGS = "GraphQL reads what hangs on an aggregate"
ANOTHER_ROLE = pytest.mark.spec("rp-graphql-surface", HANGS, "a comment for another role")
WITHOUT_RIGHT = pytest.mark.spec("rp-graphql-surface", HANGS, "a caller without the right")
SAME_LISTS = pytest.mark.spec("rp-graphql-surface", HANGS, "the same lists as the HTTP API")
TEN_LISTS = pytest.mark.spec("rp-graphql-surface", HANGS, "ten lists in one request")
CLOSED_TEXT = "Cite this"  # of the comment ``commented`` addresses to librarians
NOBODY = "00000000-0000-4000-8000-000000000001"


# -- a comment the caller may not see ---------------------------------------------------------------


@ANOTHER_ROLE
async def test_a_comment_for_another_role_shows_in_no_referrer_but_the_count() -> None:
    query = (
        "query($id: ID!) { rpReferrers(id: $id, with_label: true) { total hidden_count"
        " referrers { referrer referrer_class referrer_label aggregate { id } } } }"
    )
    async with commented() as scene:
        for who, listed in ((ADA, 2), (RITA, 1)):  # the open comment is anchored in the book
            page = (await by_rest(scene, "referrers", who=who, **{"with": "label"})).json()
            assert (page["total"], page["hidden_count"]) == (listed, 2 - listed), "the premise"
            answer = await post(scene, query, headers=scene.headers(who), id=scene.book_iri)
            said = answer["data"]["rpReferrers"]
            assert said["total"] == page["total"], f"the total of {who} is REST's"
            assert said["hidden_count"] == page["hidden_count"], f"the hidden count of {who}"
            assert len(said["referrers"]) == listed, f"{who} is listed what is counted"
            assert CLOSED_TEXT not in str(answer), f"and {who} never gets the text"


@ANOTHER_ROLE
async def test_a_comment_for_another_role_shows_in_no_history() -> None:
    keys = "{ items { id kind changed { id class_name aggregate { id } } } }"
    async with commented() as scene:
        scene.service.kit.toolkit.graphql.max_depth = 5
        shown = (await by_rest(scene, "comments")).json()["comments"]
        (closed,) = [c["id"] for c in shown if c["body_value"] == CLOSED_TEXT]
        page = (await by_rest(scene, "history", who=RITA)).json()
        answer = await post(
            scene, list_query("rpHistory", keys), headers=scene.headers(RITA), id=scene.book_iri
        )
        items = answer["data"]["rpHistory"]["items"]
        assert [item["id"] for item in items] == [item["id"] for item in page["items"]], "REST's"
        assert items, "the premise: the book has a history"
        assert CLOSED_TEXT not in str(answer), "not the text"
        assert closed not in str(answer), "nor the comment's IRI"


@ANOTHER_ROLE
async def test_the_comment_of_a_role_goes_with_the_role() -> None:
    async def seen(scene: Scene) -> tuple[list[str], int]:
        query = list_query("rpComments", "{ total comments { body_value } }")
        answer = await post(scene, query, headers=scene.headers("kim"), id=scene.book_iri)
        page = answer["data"]["rpComments"]
        rest = (await by_rest(scene, "comments", who="kim")).json()
        texts = [comment["body_value"] for comment in page["comments"]]
        assert texts == [comment["body_value"] for comment in rest["comments"]], "as over REST"
        assert page["total"] == rest["total"], "counted as over REST"
        return texts, page["total"]

    def without_librarian(held: GrantSet) -> GrantSet:
        kim = principal_of("kim")
        kept = [g for g in held.grants or [] if (g.assignee, g.role) != (kim, "librarian")]
        return GrantSet(grants=kept, prohibitions=held.prohibitions)

    async with commented() as scene:
        await grant_role(scene, "kim", "reader")
        await grant_role(scene, "kim", "librarian")
        assert await seen(scene) == (["Which third?", CLOSED_TEXT], 2), "with the role"
        await reshape_grants(scene, without_librarian)
        assert await seen(scene) == (["Which third?"], 1), "the next request, without it"


# -- ids of what the caller may not reach -----------------------------------------------------------


@WITHOUT_RIGHT
@LISTS
async def test_a_hidden_or_foreign_id_is_not_told_from_a_missing_one(field: str, path: str) -> None:
    async with commented() as scene:
        shown = (await by_rest(scene, "comments")).json()["comments"]
        (closed,) = [c["id"] for c in shown if c["body_value"] == CLOSED_TEXT]
        other = await second_tenant(scene, ADA)  # hers too: only the address is wrong
        theirs = other["book"]
        if path == MEMBERS[1]:
            url = f"{scene.tenant.rsplit('/', 1)[0]}/{other['tenant'].rsplit('/', 1)[1]}/shelves"
            shelf = await scene.http.post(
                url, json=body_of(nesting_shelf()), headers=scene.headers(ADA)
            )
            assert shelf.status_code == 201, shelf.text
            theirs = shelf.json()["id"]
        for who, iri in ((RITA, closed), (ADA, theirs)):
            said = []
            for asked in (iri, f"{iri.rsplit('/', 1)[0]}/{NOBODY}"):
                answer = await post(
                    scene, list_query(field, "{ limit }"), headers=scene.headers(who), id=asked
                )
                assert answer["data"] == {field: None}, f"{who} gets no {path} of {asked}"
                assert problems(answer) == [([field], "not-found")], f"{who} asks {asked}"
                said.append(str(answer).replace(asked, "<id>"))
            assert said[0] == said[1], f"what {iri} is, is not told"


# -- the aggregate an item leads to -----------------------------------------------------------------


@SAME_LISTS
async def test_a_protected_slot_is_hidden_through_every_field_that_leads_to_a_book() -> None:
    book = "aggregate { id ... on Book { label published } }"
    queries = {
        "rpReferrers": (f"{{ referrers {{ {book} }} }}", "of the book it follows"),
        "rpHistory": (f"{{ items {{ changed {{ {book} }} }} }}", "of its own"),
    }
    async with library(max_depth=5, toy_args={"rules": policy_with("published")}) as scene:
        sequel = {"label": "Sequel", "published": "2020-01-01", "sequel_of": scene.book_iri}
        dated = await made(scene, "books", {**DUNE_BODY, **sequel})
        for field, (keys, what) in queries.items():
            asked = dated if field == "rpHistory" else scene.book_iri
            for who, shown in ((ADA, "2020-01-01"), (RITA, None)):  # rita is no cataloguer
                answer = await post(
                    scene, list_query(field, keys), headers=scene.headers(who), id=asked
                )
                found = str({"id": dated, "label": "Sequel", "published": shown})
                assert "errors" not in answer, answer
                assert found in str(answer), f"{field} leads {who} to the date {what}: {shown}"


@WITHOUT_RIGHT
async def test_a_change_of_two_books_leads_to_the_one_the_caller_may_read() -> None:
    keys = "{ items { changed { id aggregate { id ... on Book { label } } } } }"
    async with library(max_depth=5) as scene:
        kit, tenant = scene.service.kit, scene.tenant_iri
        both = {}
        async with (
            kit.session(tenant, principal_of(ADA)) as session,
            session.transaction() as change,
        ):
            for label in ("Open", "Closed"):
                iri = str(kit.iris.mint_aggregate(tenant, "book", "books"))
                body = {"id": iri, "label": label, "description": "One of two."}
                graph = kit.documents.expand(body, kit.view.get_class("Book"))
                await change.add_graph(iri, graph)
                both[label] = iri
        activity = {}
        for label, iri in both.items():
            url = f"{scene.tenant}/books/{iri.rsplit('/', 1)[1]}/history"
            answer = await scene.http.get(url, headers=scene.headers(ADA))
            (activity[label],) = answer.json()["items"]
        assert activity["Open"]["id"] == activity["Closed"]["id"], "the premise: one activity"
        await ban_reading(scene, both["Closed"])
        answer = await post(scene, list_query("rpHistory", keys), id=both["Open"])
        (item,) = answer["data"]["rpHistory"]["items"]
        named = [change["id"] for change in item["changed"]]
        assert named == [made["entity"] for made in activity["Open"]["generations"]], "as over REST"
        opened = {"id": both["Open"], "label": "Open"}
        assert [c["aggregate"] for c in item["changed"]] == [opened], "only the one she may read"
        assert both["Closed"] not in str(answer), "the other is not even named"


# -- the budget and the paging ----------------------------------------------------------------------


@TEN_LISTS
@pytest.mark.parametrize("mixed", [False, True], ids=["members-of-200", "of-each-kind"])
async def test_ten_lists_with_typed_items_read_no_more_than_the_budget(mixed: bool) -> None:
    async with library(max_depth=5) as scene:
        shelves = []
        for n in range(10):
            books = [
                await made(scene, "books", {"label": f"{n}{part}", "description": "Held."})
                for part in "ab"
            ]
            shelf = body_of(nesting_shelf(f"Shelf {n}", [scene.book_iri, *books]))
            shelves.append(await made(scene, "shelves", shelf))
        fields = [f'rpMembers(id: "{iri}", limit: 200) {{ items {{ id }} }}' for iri in shelves]
        if mixed:
            fields[7:] = [
                f'rpReferrers(id: "{scene.book_iri}") {{ referrers {{ aggregate {{ id }} }} }}',
                f'rpCollections(id: "{scene.book_iri}") {{ collections {{ aggregate {{ id }} }} }}',
                f'rpHistory(id: "{scene.book_iri}") {{ items {{ changed {{ aggregate {{ id }} }} }} }}',
            ]
        query = f"{{ {' '.join(f'f{n}: {field}' for n, field in enumerate(fields))} }}"
        known = await _iris_of(scene)

        counted: dict[int, int] = {}
        for budget in (100, 20):
            scene.service.kit.toolkit.graphql.max_aggregates = budget
            before = len(scene.service.store.sent("query"))
            answer = await post(scene, query)
            sent = scene.service.store.sent("query")[before:]
            whole = " ".join(q for q in sent if "GRAPH ?g { ?s ?p ?o }" in q)
            lists = sum(page is not None for page in answer["data"].values())
            counted[budget] = lists + sum(iri in whole for iri in known)
            refused = {slug for _, slug in problems(answer)}
            assert refused == ({"bad-query"} if budget == 20 else set()), f"within {budget}"
        assert counted[100] > 20, "the premise: the request wants more than twenty"
        assert counted[20] == 20, "the lists and the aggregates the store was asked for"


async def _iris_of(scene: Scene) -> list[str]:
    """The IRI of every book and shelf of the scene's tenant."""
    found = []
    for path in ("books", "shelves"):
        page = await scene.http.get(
            f"{scene.tenant}/{path}", params={"limit": 200}, headers=scene.headers(ADA)
        )
        found += [item["id"] for item in page.json()["items"]]
    return found


@SAME_LISTS
@LISTS
async def test_a_page_of_200_is_answered_and_one_more_is_rest_s_refusal(
    field: str, path: str
) -> None:
    async with library() as scene:
        shelf = await shelf_for(scene, path)
        iri: Any = shelf or scene.book_iri
        rest = await by_rest(scene, path, shelf, limit=200)
        answer = await post(scene, list_query(field, "{ limit }"), id=iri, limit=200)
        assert rest.json()["limit"] == 200, "the premise: REST takes it"
        assert answer == {"data": {field: {"limit": 200}}}, "the largest page"
        answer = await post(scene, list_query(field, "{ limit }"), id=iri, limit=201)
        assert problems(answer) == [([field], "bad-query")], "one more"
        same_problem(answer, await by_rest(scene, path, shelf, limit=201))
