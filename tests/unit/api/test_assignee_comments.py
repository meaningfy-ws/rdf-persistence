"""A role held only as an assignee decides every route's action, not only the move (react-layer DD-12 B)."""

from collections.abc import AsyncIterator

import pytest

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    Prohibition,
    RelationCondition,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import WriteBatch, WriteOperation
from rdf_persistence.persistence.services.generated.rp_persistence_services import WriteMethod
from tests.scene import Scene, grant_role, use_roles
from tests.toy import ROLES, graph_of
from tests.toy_service import DUNE_BODY, principal_of
from tests.unit.api.transition_scene import assign, served

pytestmark = pytest.mark.spec("rp-access", "A role may hold only for the aggregate's assignees")


@pytest.fixture
async def assigned() -> AsyncIterator[Scene]:
    """The toy: pat and quin are readers holding the assignee-bound ``reviewer``; only pat is assigned to the book."""
    async with served() as scene:
        for who in ("pat", "quin"):
            await grant_role(scene, who, "reader")
            await grant_role(scene, who, "reviewer")
        put = await scene.http.put(
            f"{scene.book}/assignees",
            json={"assigned_to": [principal_of("pat")]},
            headers=scene.headers("ada", **{"If-Match": scene.book_etag}),
        )
        assert put.status_code == 200, put.text
        yield scene


async def comment(scene: Scene, who: str):
    return await scene.http.post(
        f"{scene.book}/comments", json={"body_value": "noted"}, headers=scene.headers(who)
    )


async def reported(scene: Scene, who: str) -> str:
    read = await scene.http.get(scene.book, headers=scene.headers(who))
    assert read.status_code == 200, read.text
    return read.headers["Allowed-Actions"]


@pytest.mark.parametrize(
    ("who", "status", "reports"),
    [
        pytest.param("pat", 201, True, id="the-assignee-comments"),
        pytest.param("quin", 403, False, id="a-reviewer-not-assigned-is-refused"),
    ],
)
async def test_comment_follows_the_relation_role_the_read_reports(
    assigned: Scene, who: str, status: int, reports: bool
) -> None:
    answer = await comment(assigned, who)
    assert answer.status_code == status, answer.text
    assert ("annotate" in await reported(assigned, who)) is reports, (
        "the read reports annotate exactly when the comment is allowed"
    )


async def test_the_librarian_may_comment_as_before(assigned: Scene) -> None:
    assert (await comment(assigned, "ada")).status_code == 201, "a role without a relation"


@pytest.fixture
async def custodial(assigned: Scene) -> Scene:
    """``assigned``, under a ``custodian`` role (modify, delete, assignee only) that pat and quin hold too."""
    custodian = RoleDefinition(
        role="custodian",
        level=RoleLevel.TENANT,
        actions=[Action.MODIFY, Action.DELETE],
        relation=RelationCondition.ASSIGNEE,
    )
    use_roles(assigned, [*load_role_definitions(ROLES), custodian])
    for who in ("pat", "quin"):
        await grant_role(assigned, who, "custodian")
    return assigned


async def book_version(scene: Scene) -> str:
    return (await scene.http.get(scene.book, headers=scene.headers("ada"))).headers["etag"]


async def put_route(scene: Scene, who: str):
    headers = scene.headers(who, **{"If-Match": await book_version(scene)})
    return await scene.http.put(scene.book, json=DUNE_BODY, headers=headers)


async def delete_route(scene: Scene, who: str):
    headers = scene.headers(who, **{"If-Match": await book_version(scene)})
    return await scene.http.delete(scene.book, headers=headers)


async def in_transaction(scene: Scene, who: str, method: WriteMethod):
    book_id = scene.book.rsplit("/", 1)[1]
    operation = WriteOperation(
        method=method,
        rp_path="books",
        id=book_id,
        if_match=await book_version(scene),
        body=None if method == WriteMethod.DELETE else DUNE_BODY,
    )
    return await scene.http.post(
        f"{scene.tenant}/rp-transactions",
        content=WriteBatch(operations=[operation]).model_dump_json(exclude_none=True),
        headers=scene.headers(who, **{"Content-Type": "application/json"}),
    )


SITES = [
    pytest.param(put_route, id="put-route"),
    pytest.param(delete_route, id="delete-route"),
    pytest.param(lambda s, w: in_transaction(s, w, WriteMethod.PUT), id="transaction-put"),
    pytest.param(lambda s, w: in_transaction(s, w, WriteMethod.DELETE), id="transaction-delete"),
]


ASSIGNS = pytest.mark.spec(
    "rp-workflow",
    "Whoever may modify an aggregate sets its assignees; a mover takes it for itself",
    "an assignee whose role lets it modify assigns someone else",
)


@ASSIGNS
async def test_an_assignee_who_may_modify_assigns_and_unassigns_others(custodial: Scene) -> None:
    pat, quin = principal_of("pat"), principal_of("quin")
    early = await assign(custodial, "quin", [quin, pat], await book_version(custodial))
    assert early.status_code == 403, "quin holds the role and is not assigned: it may not modify"
    for principals in ([pat, quin], [pat]):  # quin added, then removed
        done = await assign(custodial, "pat", principals, await book_version(custodial))
        assert done.status_code == 200, done.text
        assert sorted(done.json()["assigned_to"]) == principals
    handed = await assign(custodial, "pat", [quin], await book_version(custodial))
    assert handed.status_code == 200, "pat hands the work over"
    after = await assign(custodial, "pat", [pat, quin], await book_version(custodial))
    assert after.status_code == 403, "pat is no longer an assignee, so it may not modify"


@ASSIGNS
async def test_an_assignee_barred_from_modifying_assigns_nobody(custodial: Scene) -> None:
    held = GrantSet.model_validate(
        (
            await custodial.http.get(f"{custodial.tenant}/grants", headers=custodial.headers("ada"))
        ).json()
    )
    ban = Prohibition(
        assignee=principal_of("pat"), target=graph_of(custodial.book_iri), action=Action.MODIFY
    )
    custodial.access_etag = await custodial.set_grants(
        GrantSet(grants=held.grants, prohibitions=[ban])
    )
    both = [principal_of("pat"), principal_of("quin")]
    refused = await assign(custodial, "pat", both, await book_version(custodial))
    assert refused.status_code == 403, refused.text


@pytest.mark.parametrize(
    ("who", "allowed"),
    [pytest.param("pat", True, id="the-assignee"), pytest.param("quin", False, id="not-assigned")],
)
@pytest.mark.parametrize("act", SITES)
async def test_a_write_follows_the_relation_role_at_every_check(
    custodial: Scene, act, who: str, allowed: bool
) -> None:
    answer = await act(custodial, who)
    assert (answer.status_code < 300) is allowed, answer.text
    assert allowed or answer.status_code == 403, "a holder who is not assigned is Forbidden"
