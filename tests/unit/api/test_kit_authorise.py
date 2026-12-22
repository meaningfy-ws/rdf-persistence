"""``ServiceKit.authorise``: a consumer's route authorises a further aggregate by IRI, from the access it already holds (kit-api-gaps DEC-2, DEC-3, PD-3)."""

import pytest

from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api import Authorised
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from tests.scene import Scene, ban_reading, grant_role, use_roles
from tests.toy_service import ADA, DUNE_BODY, RITA, TENANT_BODY, principal_of

pytestmark = [
    pytest.mark.spec("rp-service-api", "A consumer authorises a further aggregate by IRI"),
    # ``authorise`` is deprecated for ``authorise_related`` (#1010); these tests keep covering it while it exists.
    pytest.mark.filterwarnings("ignore:.*authorise_related:DeprecationWarning"),
]


def authorization(scene: Scene, who: str, *roles: str) -> str:
    return scene.headers(who, *roles)["Authorization"]


def tenant_id(scene: Scene) -> str:
    return scene.tenant_iri.rsplit("/", 1)[-1]


async def on_tenant(scene: Scene, who: str = ADA, *roles: str) -> Authorised:
    return await scene.service.kit.require(
        authorization(scene, who, *roles), tenant_id(scene), Action.READ
    )


async def on_book(scene: Scene, who: str = ADA, *roles: str) -> Authorised:
    book_id = scene.book_iri.rsplit("/", 1)[-1]
    return await scene.service.kit.require_aggregate(
        authorization(scene, who, *roles), tenant_id(scene), "books", book_id, Action.READ
    )


async def another_book(scene: Scene) -> str:
    made = await scene.http.post(
        f"{scene.tenant}/books", json=DUNE_BODY, headers=scene.headers(ADA)
    )
    assert made.status_code == 201, made.text
    return made.json()["id"]


async def book_of_another_tenant(scene: Scene) -> str:
    made = await scene.http.post("/libraries", json=TENANT_BODY, headers=scene.headers(ADA))
    assert made.status_code == 201, made.text
    book = await scene.http.post(
        f"{made.headers['location']}/books", json=DUNE_BODY, headers=scene.headers(ADA)
    )
    assert book.status_code == 201, book.text
    return book.json()["id"]


async def test_a_tenant_authorised_gets_the_other_aggregate_as_the_target(scene) -> None:
    other = await another_book(scene)
    checked = await on_tenant(scene)
    answer = scene.service.kit.authorise(checked, other, Action.READ)
    assert isinstance(answer, Authorised), "the model the routes use"
    assert answer.checked_target == other, "the target is the IRI authorised"
    assert answer.caller_access == checked.caller_access, "the access is the one held, not reloaded"


@pytest.mark.spec(
    "rp-service-api",
    "A consumer authorises a further aggregate by IRI",
    "authorise a member of a batch",
)
async def test_an_aggregate_authorised_gets_the_other_aggregate_as_the_target(scene) -> None:
    other = await another_book(scene)
    checked = await on_book(scene)
    assert checked.checked_target == scene.book_iri, "the starting point is the first book"
    answer = scene.service.kit.authorise(checked, other, Action.READ)
    assert answer.checked_target == other, "a batch member is authorised from a batch member"


async def test_authorise_is_deprecated_for_authorise_related(scene) -> None:
    checked = await on_tenant(scene)
    with pytest.warns(DeprecationWarning, match="authorise_related") as caught:
        scene.service.kit.authorise(checked, scene.book_iri, Action.READ)
    assert caught[0].filename == __file__, "the warning points at the caller"


async def test_the_tenant_itself_can_be_authorised(scene) -> None:
    checked = await on_book(scene)
    answer = scene.service.kit.authorise(checked, scene.tenant_iri, Action.READ)
    assert answer.checked_target == scene.tenant_iri, "the tenant is a target too"


async def test_the_answer_keeps_the_principal_and_the_global_roles(scene) -> None:
    other = await another_book(scene)
    checked = await on_tenant(scene, RITA, "admin")
    answer = scene.service.kit.authorise(checked, other, Action.READ)
    assert answer.principal == principal_of(RITA), "the same caller"
    assert answer.global_roles == ["admin"], "the token's global roles are not dropped"


async def test_authorise_reads_no_store(scene) -> None:
    other = await another_book(scene)
    checked = await on_tenant(scene)
    store = scene.service.store
    asked = (len(store.sent("query")), len(store.sent("update")))
    scene.service.kit.authorise(checked, other, Action.READ)
    assert (len(store.sent("query")), len(store.sent("update"))) == asked, "no store call"


@pytest.mark.spec(
    "rp-service-api",
    "A consumer authorises a further aggregate by IRI",
    "a prohibited member is refused",
)
async def test_a_prohibition_on_the_target_forbids_it(scene) -> None:
    other = await another_book(scene)
    await ban_reading(scene, other)
    checked = await on_tenant(scene)
    with pytest.raises(Forbidden):
        scene.service.kit.authorise(checked, other, Action.READ)
    assert scene.service.kit.authorise(checked, scene.book_iri, Action.READ), (
        "the other is not banned"
    )


async def test_a_caller_who_sees_but_may_not_take_the_action_is_forbidden(scene) -> None:
    checked = await on_tenant(scene, RITA)
    with pytest.raises(Forbidden):
        scene.service.kit.authorise(checked, scene.book_iri, Action.MODIFY)
    assert scene.service.kit.authorise(checked, scene.book_iri, Action.READ), "she may read it"


async def test_a_caller_who_sees_nothing_of_the_target_gets_a_not_found(scene) -> None:
    checked = await on_tenant(scene, RITA)
    use_roles(scene, [])  # her grant now resolves to no action
    with pytest.raises(NotFound):
        scene.service.kit.authorise(checked, scene.book_iri, Action.READ)


@pytest.mark.spec(
    "rp-service-api",
    "A consumer authorises a further aggregate by IRI",
    "an aggregate of another tenant",
)
async def test_an_aggregate_of_another_tenant_is_a_not_found(scene) -> None:
    foreign = await book_of_another_tenant(scene)
    checked = await on_tenant(scene)
    with pytest.raises(NotFound):
        scene.service.kit.authorise(checked, foreign, Action.READ)


async def test_an_iri_that_is_no_aggregate_of_the_tenant_is_a_not_found(scene) -> None:
    checked = await on_tenant(scene)
    for iri in (f"{scene.tenant_iri}/nope/nothing", "urn:elsewhere:thing"):
        with pytest.raises(NotFound):
            scene.service.kit.authorise(checked, iri, Action.READ)


@pytest.mark.spec(
    "rp-service-api",
    "A consumer authorises a further aggregate by IRI",
    "an application authorisation",
)
async def test_an_application_authorised_is_a_value_error_naming_its_origin(scene) -> None:
    kit = scene.service.kit
    checked = await kit.require_application(authorization(scene, ADA, "admin"), Action.READ)
    for iri in (scene.book_iri, scene.tenant_iri, str(kit.iris.application)):
        with pytest.raises(ValueError, match="require_application"):
            kit.authorise(checked, iri, Action.READ)


@pytest.fixture
async def assigned(scene: Scene) -> Scene:
    """The toy: pat and quin are readers holding the assignee-bound ``reviewer``; only pat is assigned to the book."""
    for who in ("pat", "quin"):
        await grant_role(scene, who, "reader")
        await grant_role(scene, who, "reviewer")
    put = await scene.http.put(
        f"{scene.book}/assignees",
        json={"assigned_to": [principal_of("pat")]},
        headers=scene.headers(ADA, **{"If-Match": scene.book_etag}),
    )
    assert put.status_code == 200, put.text
    return scene


async def authorised_to_annotate(scene: Scene, who: str, related: bool) -> Authorised:
    kit = scene.service.kit
    checked = await on_tenant(scene, who)
    if related:
        return await kit.authorise_related(checked, scene.book_iri, Action.ANNOTATE)
    return kit.authorise(checked, scene.book_iri, Action.ANNOTATE)


@pytest.mark.spec("rp-access", "A role may hold only for the aggregate's assignees")
@pytest.mark.parametrize(
    ("who", "related", "allowed"),
    [
        pytest.param("pat", True, True, id="variant-lets-the-assignee-through"),
        pytest.param("quin", True, False, id="variant-refuses-a-non-assignee"),
        pytest.param("pat", False, False, id="sync-does-not-count-the-assignee-role"),
    ],
)
async def test_a_relation_role_counts_for_the_assignee_in_the_variant_only(
    assigned: Scene, who: str, related: bool, allowed: bool
) -> None:
    if allowed:
        answer = await authorised_to_annotate(assigned, who, related)
        assert answer.checked_target == assigned.book_iri, "the target is the IRI authorised"
        return
    with pytest.raises(Forbidden):
        await authorised_to_annotate(assigned, who, related)
