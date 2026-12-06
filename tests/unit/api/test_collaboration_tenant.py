"""``Collaboration.tenant``: the tenant the collaboration was opened for, read-only (member-reads-for-jobs DEC-5, D-2, T2)."""

import pytest

from rdf_persistence.access.domain.generated.rp_access import Action
from tests.scene import Scene
from tests.toy_service import principal_of, store_scan

pytestmark = pytest.mark.spec("rp-service-api", "A collaboration and a session name their tenant")


def tenant_id(scene: Scene) -> str:
    return scene.tenant_iri.rsplit("/", 1)[-1]


async def checked_by_require(scene: Scene):
    return await scene.service.kit.require(
        scene.headers("ada")["Authorization"], tenant_id(scene), Action.MODIFY
    )


async def checked_by_require_aggregate(scene: Scene):
    scan = await store_scan(scene.service.kit, scene.tenant_iri, principal_of("ada"))
    return await scene.service.kit.require_aggregate(
        scene.headers("ada")["Authorization"],
        tenant_id(scene),
        "scans",
        scan.id.rsplit("/", 1)[-1],
        Action.READ,
    )


async def checked_by_require_principal(scene: Scene):
    return await scene.service.kit.require_principal(
        scene.tenant_iri, principal_of("ada"), Action.READ, agent=None
    )


@pytest.mark.spec(
    "rp-service-api",
    "A collaboration and a session name their tenant",
    "the tenant of a collaboration",
)
@pytest.mark.parametrize(
    "check", [checked_by_require, checked_by_require_aggregate, checked_by_require_principal]
)
async def test_a_collaboration_names_the_tenant_the_check_was_made_for(scene, check) -> None:
    checked = await check(scene)
    async with scene.service.kit.collaboration(checked) as collaboration:
        assert collaboration.tenant == checked.caller_access.tenant, "the tenant of the access"
        assert collaboration.tenant == scene.tenant_iri, "the tenant of the path"


async def test_the_tenant_of_a_collaboration_cannot_be_set(scene) -> None:
    checked = await checked_by_require(scene)
    async with scene.service.kit.collaboration(checked) as collaboration:
        with pytest.raises(AttributeError):
            collaboration.tenant = "https://example.org/other"  # type: ignore[misc]
        assert collaboration.tenant == scene.tenant_iri, "the tenant is unchanged"
