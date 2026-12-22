"""``ServiceKit.require_principal``: trusted code reads for a principal without a request (member-reads-for-jobs D-1)."""

import pytest

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Grant, Prohibition
from rdf_persistence.api import Authorised
from rdf_persistence.core.domain.exceptions import (
    Forbidden,
    NotFound,
    SparqlError,
    StoreUnavailable,
)
from tests.scene import Scene
from tests.toy_service import ADA, RITA, principal_of

pytestmark = pytest.mark.spec("rp-service-api", "Trusted code acts as a principal without a token")


async def test_a_principal_with_a_grant_gets_its_access_to_the_tenant(scene: Scene) -> None:
    kit = scene.service.kit
    answer = await kit.require_principal(
        scene.tenant_iri, principal_of(RITA), Action.READ, agent=None
    )
    assert isinstance(answer, Authorised), "the model the routes use"
    assert answer.principal == principal_of(RITA), "the principal that was named"
    assert answer.global_roles == [], "no global role counts"
    assert answer.checked_target == scene.tenant_iri, "a tenant check is made on the tenant"
    assert answer.caller_access.tenant == scene.tenant_iri, "the access to the tenant"
    stored = GrantSet.model_validate(
        (await scene.http.get(f"{scene.tenant}/grants", headers=scene.headers(ADA))).json()
    )
    held = [grant for grant in stored.grants or [] if grant.assignee == principal_of(RITA)]
    assert [grant.role for grant in held] == ["reader"], (
        "the stored grant is the one the check read"
    )
    assert [grant.role for grant in answer.caller_access.grants] == ["reader"], (
        "the grants it holds"
    )


@pytest.mark.filterwarnings("ignore:.*authorise_related:DeprecationWarning")
async def test_the_answer_works_with_authorise_and_collaboration(scene: Scene) -> None:
    kit = scene.service.kit
    answer = await kit.require_principal(
        scene.tenant_iri, principal_of(RITA), Action.READ, agent=None
    )
    again = kit.authorise(answer, scene.book_iri, Action.READ)
    assert again.principal == principal_of(RITA), "authorise keeps the principal"
    assert again.checked_target == scene.book_iri, "and names the aggregate"
    async with kit.collaboration(answer) as opened:
        assert opened is not None, "a collaboration opens on the answer"


@pytest.mark.parametrize(
    ("who", "tenant", "expected"),
    [
        pytest.param("omar", None, NotFound, id="no-grant"),
        pytest.param(RITA, "application", NotFound, id="application-iri"),
        pytest.param(RITA, "<not an iri", SparqlError, id="tenant-is-no-iri"),
        pytest.param("<not an iri", None, SparqlError, id="principal-is-no-iri"),
    ],
)
async def test_a_principal_or_tenant_that_cannot_be_read_is_refused(
    scene: Scene, who: str, tenant: str | None, expected: type[Exception]
) -> None:
    kit = scene.service.kit
    named = tenant_of(scene, tenant)
    principal = who if who.startswith("<") else principal_of(who)
    with pytest.raises(expected):
        await kit.require_principal(named, principal, Action.READ, agent=None)


@pytest.mark.spec(
    "rp-service-api", "Trusted code acts as a principal without a token", "no global role"
)
async def test_a_system_role_of_a_token_does_not_count_for_a_principal_named_by_trusted_code(
    scene: Scene,
) -> None:
    kit = scene.service.kit
    token = scene.headers("omar", "admin")["Authorization"]
    tenant_id = scene.tenant_iri.rsplit("/", 1)[-1]
    through_token = await kit.require(token, tenant_id, Action.READ)
    assert through_token.global_roles == ["admin"], "the token reads the tenant by its system role"
    with pytest.raises(NotFound):
        await kit.require_principal(scene.tenant_iri, principal_of("omar"), Action.READ, agent=None)


def tenant_of(scene: Scene, which: str | None) -> str:
    if which == "application":
        return str(scene.service.kit.iris.application)
    return which or scene.tenant_iri


@pytest.mark.spec(
    "rp-service-api",
    "Trusted code acts as a principal without a token",
    "a principal who lost the tenant",
)
async def test_a_grant_removed_between_two_calls_is_refused_at_the_second(scene: Scene) -> None:
    kit = scene.service.kit
    rita = principal_of(RITA)
    await kit.require_principal(scene.tenant_iri, rita, Action.READ, agent=None)
    ada = Grant(assignee=principal_of(ADA), target=scene.tenant_iri, role="librarian")
    await scene.set_grants(GrantSet(grants=[ada]))
    with pytest.raises(NotFound):
        await kit.require_principal(scene.tenant_iri, rita, Action.READ, agent=None)


async def test_a_tenant_being_deleted_is_refused(scene: Scene) -> None:
    scene.service.store.on("drop_dataset", StoreUnavailable("down"))
    stuck = await scene.http.delete(
        scene.tenant, headers=scene.headers(ADA, **{"If-Match": scene.access_etag})
    )
    assert stuck.status_code == 503, stuck.text
    with pytest.raises(NotFound):
        await scene.service.kit.require_principal(
            scene.tenant_iri, principal_of(ADA), Action.READ, agent=None
        )


@pytest.mark.spec(
    "rp-service-api", "Trusted code acts as a principal without a token", "a prohibited action"
)
async def test_a_prohibition_of_the_action_on_the_tenant_is_forbidden(scene: Scene) -> None:
    ada = principal_of(ADA)
    grant = Grant(assignee=ada, target=scene.tenant_iri, role="librarian")
    ban = Prohibition(assignee=ada, target=scene.tenant_iri, action=Action.MODIFY)
    await scene.set_grants(GrantSet(grants=[grant], prohibitions=[ban]))
    kit = scene.service.kit
    with pytest.raises(Forbidden):
        await kit.require_principal(scene.tenant_iri, ada, Action.MODIFY, agent=None)
    allowed = await kit.require_principal(scene.tenant_iri, ada, Action.READ, agent=None)
    assert allowed.principal == ada, "the prohibition is of one action only"
