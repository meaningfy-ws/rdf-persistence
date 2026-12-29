"""Attacks on the assignments over GraphQL, and on what a comment for some shows the rest (graphql-rest-coverage 3.7)."""

from typing import Any

import pytest

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import AccountSummary
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    RelationCondition,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.api.entrypoints.graphql_schema import build_schema
from rdf_persistence.core.domain.exceptions import IdentityUnavailable
from rdf_persistence.testkit import FakeIdentity
from tests.scene import Scene, ban_reading, grant_role, use_roles
from tests.toy import ROLES
from tests.toy_service import ADA, DUNE_BODY, RITA, principal_of
from tests.unit.api.graphql_around_lists import by_rest, every_key, list_query
from tests.unit.api.graphql_attacks import HOSTILE, REFUSED, second_tenant, stored_text
from tests.unit.api.graphql_writes import library, made, post, problems, same_problem, version_of
from tests.unit.api.transition_scene import assign, move

WRITES = "GraphQL writes comments and assignments"
HANGS = "GraphQL reads what hangs on an aggregate"
pytestmark = pytest.mark.spec("rp-graphql-surface", WRITES)
FOR_ANOTHER_ROLE = pytest.mark.spec("rp-graphql-surface", HANGS, "a comment for another role")
AROUND = ("Transitions", "Assignments", "History", "Referrers", "Collections", "Comments")
COMMENT = (
    "mutation($id: ID!, $input: RpCommentRequest!) { rpComment(id: $id, input: $input) { id } }"
)
ASSIGN = (
    "mutation($id: ID!, $version: String!, $to: [ID!]!)"
    " { rpAssign(id: $id, version: $version, assigned_to: $to) { id version } }"
)
SECRET = "between us"


async def comment(scene: Scene, body: str, **sent: Any) -> str:
    """ada's comment on the scene's book over GraphQL; its IRI."""
    answer = await post(scene, COMMENT, id=scene.book_iri, input={"body_value": body, **sent})
    return answer["data"]["rpComment"]["id"]


async def reassign(scene: Scene, *to: str, who: str = ADA, version: str = "") -> dict[str, Any]:
    """``rpAssign`` of the scene's book to the principals ``to``, at ``version`` or the one it has."""
    held = version or await version_of(scene, "books", scene.book_iri)
    return await post(
        scene, ASSIGN, headers=scene.headers(who), id=scene.book_iri, version=held, to=list(to)
    )


def url_of(scene: Scene, iri: str) -> str:
    return f"{scene.tenant}/books/{iri.rsplit('/', 1)[1]}"


async def assigned(scene: Scene, who: str = ADA) -> list[Any]:
    """The principals each recorded change of the scene's book added, oldest first."""
    page = (await by_rest(scene, "assignments", who=who)).json()
    return [record.get("assigned_principals") for record in page["assignments"]]


# -- a comment for some ------------------------------------------------------------------------------


@FOR_ANOTHER_ROLE
async def test_no_list_shows_a_comment_to_a_caller_outside_its_audience() -> None:
    async with library() as scene:
        cited = await made(scene, "books", {**DUNE_BODY, "label": "Cited"})
        for_some = {"comment_audience": ["librarian"], "comment_references": [cited]}
        hidden = await comment(scene, SECRET, **for_some)
        fields = build_schema(scene.service.kit).query_type.fields
        seen = {ADA: "", RITA: ""}
        for name in AROUND:
            query = list_query(f"rp{name}", every_key(fields[f"rp{name}"].type))
            for iri in (scene.book_iri, cited):
                for who in seen:
                    answer = await post(scene, query, headers=scene.headers(who), id=iri)
                    assert "errors" not in answer, f"the premise: {who} reads {name}: {answer}"
                    seen[who] += str(answer)
                    page = await scene.http.get(
                        f"{url_of(scene, iri)}/{name.lower()}", headers=scene.headers(who)
                    )
                    for key in ("total", "hidden_count"):
                        said = answer["data"][f"rp{name}"].get(key)
                        assert said == page.json().get(key), f"REST's {key} of {name} for {who}"
            answer = await post(scene, query, headers=scene.headers(RITA), id=hidden)
            assert answer["data"] == {f"rp{name}": None}, f"the comment has no list {name}"
        assert [text in seen[ADA] for text in (SECRET, hidden)] == [True, True], "the premise"
        assert [text in seen[RITA] for text in (SECRET, hidden)] == [False, False], "not named"


async def test_a_comment_in_another_tenant_is_read_through_no_field() -> None:
    async with library() as scene:
        other = await second_tenant(scene, "zed")
        url = f"/libraries/{other['tenant'].rsplit('/', 1)[1]}"
        body = {"body_value": SECRET, "comment_references": [other["book"]]}
        sent = await scene.http.post(
            f"{url}/rp-comments",
            params={"target": other["book"]},
            json=body,
            headers=scene.headers("zed"),
        )
        assert sent.status_code == 201, f"the premise: zed comments, {sent.text}"
        for name in AROUND:
            for iri in (other["book"], sent.json()["id"]):
                answer = await post(scene, list_query(f"rp{name}", "{ limit }"), id=iri)
                assert answer["data"] == {f"rp{name}": None}, f"{name} of {iri}"
                assert problems(answer) == [([f"rp{name}"], "not-found")], "as one that is not"


@FOR_ANOTHER_ROLE
async def test_a_comment_for_the_assignees_role_is_seen_while_assigned_and_on_that_book_only() -> (
    None
):
    async with library() as scene:
        for who in ("pat", "quin"):  # reviewers, a role that holds for assignees only
            for role in ("reader", "reviewer"):
                await grant_role(scene, who, role)
        cited = await made(scene, "books", {**DUNE_BODY, "label": "Cited"})
        etag = f'"{await version_of(scene, "books", cited)}"'
        elsewhere = await assign(scene, ADA, [principal_of("quin")], etag, url_of(scene, cited))
        assert elsewhere.status_code == 200, elsewhere.text
        audience = {"comment_audience": ["reviewer"], "comment_references": [cited]}
        hidden = await comment(scene, SECRET, **audience)

        async def shown(who: str) -> bool:
            """Whether ``who`` sees the comment: alike in the thread, among the referrers, and over REST."""
            headers = scene.headers(who)
            thread = await post(
                scene,
                list_query("rpComments", "{ comments { id } }"),
                headers=headers,
                id=scene.book_iri,
            )
            query = list_query("rpReferrers", "{ referrers { referrer } hidden_count }")
            cites = (await post(scene, query, headers=headers, id=cited))["data"]["rpReferrers"]
            rest = (await by_rest(scene, "comments", who=who)).json()["comments"]
            page = await scene.http.get(f"{url_of(scene, cited)}/referrers", headers=headers)
            listed = [c["id"] for c in thread["data"]["rpComments"]["comments"]]
            assert listed == [c["id"] for c in rest], f"REST's thread for {who}"
            named = [r["referrer"] for r in cites["referrers"]]
            assert named == listed, f"{who} sees it in both or in neither"
            assert cites["hidden_count"] == page.json()["hidden_count"] == 1 - len(named), who
            return listed == [hidden]

        async def dropped() -> dict[str, Any]:
            query = "mutation($id: ID!) { rpDrop(id: $id) { id } }"
            return await post(scene, query, headers=scene.headers("pat"), id=scene.book_iri)

        pat = principal_of("pat")
        for step, act, sees in (
            ("before", None, False),
            ("assigned", lambda: reassign(scene, pat), True),
            ("dropped", dropped, False),
            ("assigned again", lambda: reassign(scene, pat, principal_of(RITA)), True),
            ("left out", lambda: reassign(scene, principal_of(RITA)), False),
        ):
            if act is not None:
                assert "errors" not in await act(), f"the premise: {step}"
            assert await shown("pat") is sees, step
            assert await shown("quin") is False, f"the assignee of the other book, {step}"


# -- who is assigned, and at which version -----------------------------------------------------------


@REFUSED
async def test_a_principal_who_cannot_be_assigned_is_refused_as_over_rest() -> None:
    async with library() as scene:
        await second_tenant(scene, "zed")
        for role in ("reader", "reviewer"):
            await grant_role(scene, "pat", role)
        before = await stored_text(scene)
        zed, nobody, rita = (principal_of(who) for who in ("zed", "nobody", RITA))
        told = {}
        for who, to, slug in (
            (ADA, [zed], "invalid-body"),  # of another tenant
            (ADA, [nobody], "invalid-body"),
            (ADA, [rita, zed], "invalid-body"),  # one who may, beside one who may not
            *((ADA, [text], "invalid-body") for text in (*HOSTILE, "rita")),
            (RITA, [rita], "forbidden"),
            ("pat", [principal_of("pat")], "forbidden"),  # a reviewer once assigned, not before
            (RITA, [], ""),  # the set it has: nothing to refuse
        ):
            answer = await reassign(scene, *to, who=who)
            by_http = await assign(scene, who, to, scene.book_etag)
            if slug:
                assert answer["data"] == {"rpAssign": None}, f"refused: {to} by {who}"
                same_problem(answer, by_http)
                assert problems(answer) == [(["rpAssign"], slug)], f"{to} by {who}"
                told[to[0]] = answer["errors"][0]["extensions"]["problem"].get("detail", "")
            else:
                assert ("errors" in answer, by_http.status_code) == (False, 200), to
            assert await stored_text(scene) == before, f"nothing is stored: {to} by {who}"
        assert told[zed].replace(zed, nobody) == told[nobody], "zed is not told from no one"


async def test_an_assignee_who_may_modify_assigns_others_as_over_rest() -> None:
    async with library() as scene:
        custodian = RoleDefinition(
            role="custodian",
            level=RoleLevel.TENANT,
            actions=[Action.MODIFY],
            relation=RelationCondition.ASSIGNEE,
        )
        use_roles(scene, [*load_role_definitions(ROLES), custodian])
        for who in ("pat", "quin"):
            for role in ("reader", "custodian"):
                await grant_role(scene, who, role)
        pat, quin = principal_of("pat"), principal_of("quin")
        early = await reassign(scene, quin, pat, who="quin")
        assert problems(early) == [(["rpAssign"], "forbidden")], "the role, but not assigned"
        assert "errors" not in await reassign(scene, pat), "the premise: pat is assigned"
        for principals in ([pat, quin], [pat]):  # quin added, then removed
            assert "errors" not in await reassign(scene, *principals, who="pat"), principals
        assert await assigned(scene) == [[pat], [quin], None]


async def test_a_set_is_stored_once_and_an_empty_one_clears_it() -> None:
    async with library() as scene:
        rita = principal_of(RITA)
        records: list[Any] = []
        for to, record in (([rita, rita], [[rita]]), ([rita], []), ([], [None]), ([], [])):
            before = await version_of(scene, "books", scene.book_iri)
            answer = await reassign(scene, *to)
            now = await version_of(scene, "books", scene.book_iri)
            assert answer["data"]["rpAssign"]["version"] == now, f"the version it has, {to}"
            assert (now != before) is bool(record), f"a set as it was leaves the version: {to}"
            records += record
            assert await assigned(scene) == records, f"and no record: {to}"


@pytest.mark.spec("rp-graphql-surface", WRITES, "an assignment on an old version")
async def test_a_version_the_book_has_not_is_rest_s_conflict() -> None:
    async with library() as scene:
        first, rita = scene.book_etag.strip('"'), principal_of(RITA)
        one = "rpAssign(id: $id, version: $version, assigned_to: %s) { id }"
        twice = (
            "mutation($id: ID!, $version: String!, $to: [ID!]!)"
            f" {{ a: {one % '$to'} b: {one % '[]'} }}"
        )
        answer = await post(scene, twice, id=scene.book_iri, version=first, to=[rita])
        assert answer["data"] == {"a": {"id": scene.book_iri}, "b": None}, "the first alone"
        assert problems(answer) == [(["b"], "conflict")], "the version went with the first"
        before = await stored_text(scene)
        future = "ffffffff-ffff-4fff-bfff-ffffffffffff"
        for version in (first, "0", "-1", future, f"urn:uuid:{future}", "*"):
            for to in ([rita], ["no iri"], []):  # the set it has, a wrong one, and another
                answer = await reassign(scene, *to, version=version)
                assert problems(answer) == [(["rpAssign"], "conflict")], f"{version} {to}"
                if version != "*":  # any version, to HTTP
                    same_problem(answer, await assign(scene, ADA, to, f'"{version}"'))
        assert await stored_text(scene) == before, "nothing is stored"


# -- what the answer says ----------------------------------------------------------------------------


@pytest.mark.spec(
    "rp-graphql-surface",
    "An aggregate says what its caller may do",
    "after a write in the same request",
)
async def test_each_answer_of_one_request_says_what_rest_s_headers_say_after_the_same_steps() -> (
    None
):
    steps = ("drop", "move", "take", "take", "drop", "drop")
    by_http, versions = [], []
    async with library() as scene:
        await grant_role(scene, ADA, "reviewer")  # hers while she is assigned
        for step in steps:
            if step == "move":
                done = await move(scene, ADA, {"target_state": "in_review"}, scene.book_etag)
            else:
                verb = {"take": "POST", "drop": "DELETE"}[step]
                url = f"{scene.book}/assignees/self"
                done = await scene.http.request(verb, url, headers=scene.headers(ADA))
            assert done.status_code == 200, f"the premise: {step}, {done.text}"
            headers = (await scene.http.get(scene.book, headers=scene.headers(ADA))).headers
            by_http.append((headers["Allowed-Actions"], headers["Held-Roles"]))
            versions.append(headers["etag"])
    assert len(set(by_http)) == 2, f"the premise: the roles follow the assignment, {by_http}"
    async with library() as scene:
        await grant_role(scene, ADA, "reviewer")
        fields = {
            "drop": "rpDrop(id: $id)",
            "take": "rpTake(id: $id)",
            "move": 'moveBook(id: $id, version: $v, to: "in_review")',
        }
        keys = "{ version ... on Book { allowed_actions held_roles } }"
        asked = " ".join(f"s{n}: {fields[step]} {keys}" for n, step in enumerate(steps))
        version = scene.book_etag.strip('"')
        query = f"mutation($id: ID!, $v: String!) {{ {asked} }}"
        answer = await post(scene, query, id=scene.book_iri, v=version)
        assert "errors" not in answer, answer
        left = list(answer["data"].values())
        said = [(", ".join(f["allowed_actions"]), ",".join(f["held_roles"])) for f in left]
        assert said == by_http, "after each step"
        same = [a["version"] == b["version"] for a, b in zip(left, left[1:], strict=False)]
        assert same == [a == b for a, b in zip(versions, versions[1:], strict=False)], (
            "a take of what is taken, and a drop of what is not, leave the version"
        )
        assert len(await assigned(scene)) == 2, "one take and one drop are recorded"


async def test_the_names_are_unread_as_over_rest_when_the_provider_is_down() -> None:
    async with library() as scene:
        await comment(scene, "for all")
        ada = AccountSummary(account_id=ADA, user_name=ADA, active=True)
        keys = "{ total caller names_read %s { display_name } }"
        asked = {
            "rp-assignable": f"{{ rpAssignable {keys % 'principals'} }}",
            f"books/{scene.book_iri.rsplit('/', 1)[1]}/comments": (
                f'{{ rpComments(id: "{scene.book_iri}") {keys % "authors"} }}'
            ),
        }
        for down in (False, True):
            port = scene.service.kit.identity = FakeIdentity([ada], names={ADA: "Ada Lovelace"})

            def failing(port: FakeIdentity = port, down: bool = down) -> None:
                if down:  # a fault is for the next call only
                    port.on("display_names", IdentityUnavailable("http://idp.internal is down"))

            for path, query in asked.items():
                headers = scene.headers(RITA)
                failing()
                page = (await scene.http.get(f"{scene.tenant}/{path}", headers=headers)).json()
                failing()
                answer = await post(scene, query, headers=headers)
                assert "errors" not in answer, answer
                (found,) = answer["data"].values()
                said = {key: found[key] for key in ("total", "caller", "names_read")}
                assert said == {key: page[key] for key in said}, f"{path}, down: {down}"
                assert (said["caller"], said["names_read"]) == (principal_of(RITA), not down)
                assert ("Ada Lovelace" in str(answer)) is not down, "the premise: ada is named"


# -- several in one request --------------------------------------------------------------------------


async def test_a_right_lost_after_a_take_refuses_the_rest_of_the_request() -> None:
    async with library() as scene:
        store = scene.service.store

        async def ban() -> None:
            store.after_update = None
            await ban_reading(scene, scene.book_iri)

        store.after_update = ban  # as the take is stored
        query = (
            "mutation($id: ID!, $v: String!) { a: rpTake(id: $id) { id }"
            " b: rpAssign(id: $id, version: $v, assigned_to: []) { id }"
            " c: rpDrop(id: $id) { id }"
            f' d: rpComment(id: $id, input: {{body_value: "{SECRET}"}}) {{ id }} }}'
        )
        async with scene.service.kit.relay.paused():
            answer = await post(scene, query, id=scene.book_iri, v=scene.book_etag.strip('"'))
        assert answer["data"] == {"a": {"id": scene.book_iri}, "b": None, "c": None, "d": None}
        assert problems(answer) == [([key], "forbidden") for key in "bcd"], "each asks anew"
        assert SECRET not in await stored_text(scene), "no comment"
        assert (await assigned(scene, RITA))[0] == [principal_of(ADA)], "the take is stored"


@pytest.mark.spec(
    "rp-graphql-surface",
    "An applied mutation is answered as applied",
    "an applied mutation whose answer fails",
)
@pytest.mark.parametrize(
    ("limits", "text", "cut", "refused"),
    [
        # three writes: the actions of the dropped book are the fourth read, the assignment the fifth
        pytest.param(
            {"max_aggregates": 3},
            "short",
            set(),
            [(["left", "allowed_actions"], "bad-query"), (["late"], "bad-query")],
            id="aggregates",
        ),
        pytest.param(
            {"max_result_bytes": 1000},
            "x" * 1000,
            {"said", "took", "left"},
            [(["late"], "conflict")],
            id="bytes",
        ),
    ],
)
async def test_past_a_limit_each_stored_one_is_answered_as_applied_and_no_refused_one(
    limits: dict[str, int], text: str, cut: set[str], refused: list[Any]
) -> None:
    async with library(**limits) as scene:
        query = (
            "mutation($id: ID!, $input: RpCommentRequest!, $to: [ID!]!) {"
            " said: rpComment(id: $id, input: $input) { id body_value }"
            " took: rpTake(id: $id) { id }"
            " left: rpDrop(id: $id) { id version ... on Book { allowed_actions } }"
            ' late: rpAssign(id: $id, version: "0", assigned_to: $to) { id } }'
        )
        sent = {"input": {"body_value": text}, "to": [principal_of(RITA)]}
        answer = await post(scene, query, id=scene.book_iri, **sent)
        named = [e["path"][0] for e in answer["errors"] if "applied" in e["extensions"]]
        assert set(named) == cut, "each that is cut says it is applied, and not the refused one"
        others = [e for e in answer["errors"] if e["path"][0] not in named]
        assert problems({"errors": others}) == refused, "the refusals"
        assert answer["data"]["late"] is None, "it is not stored"
        for key in ("took", "left"):
            assert answer["data"][key]["id"], f"stored, so not null: {key}"
        thread = (await by_rest(scene, "comments")).json()
        assert thread["total"] == 1, "the comment"
        stored = thread["comments"][0]["id"]
        if "said" in cut:  # a cut comment is null: its error alone names it
            assert answer["data"]["said"] is None, "nothing of the cut comment"
            (error,) = [e for e in answer["errors"] if e["path"][0] == "said"]
            assert error["extensions"] == {"applied": {"id": stored}}, "applied, with its id"
        else:
            assert answer["data"]["said"] == {"id": stored, "body_value": text}, "the comment"
        assert await assigned(scene) == [[principal_of(ADA)], None], "the take and the drop"
