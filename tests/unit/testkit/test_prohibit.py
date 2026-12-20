"""``testkit.prohibit`` forbids a principal an action on a tenant or an aggregate through ``kit.set_grants`` (DEC-6, D-3)."""

from collections.abc import AsyncIterator

import pytest

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Grant, Prohibition
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.testkit import prohibit
from tests.scene import Scene
from tests.toy_service import ADA, RITA, ToyService, principal_of, store_scan

pytestmark = pytest.mark.spec("rp-testkit", "A test prohibits one aggregate for one principal")

OUTSIDE = "https://example.org/tenant/t2/job/j9"


@pytest.fixture
async def service() -> AsyncIterator[ToyService]:
    toy = ToyService()
    async with toy.app.router.lifespan_context(toy.app):
        yield toy


@pytest.fixture
async def scene(service: ToyService) -> AsyncIterator[Scene]:
    async with service.client() as http:
        yield await Scene.set_up(service, http)


async def record_of(scene: Scene) -> tuple[GrantSet, str]:
    record, version = await scene.service.kit.tenancy.records.get(scene.tenant_iri)
    return GrantSet(grants=record.grants, prohibitions=record.prohibitions), version


@pytest.mark.parametrize("on_tenant", [False, True], ids=["aggregate-graph", "tenant"])
async def test_the_target_is_the_aggregate_graph_or_the_tenant(
    scene: Scene, on_tenant: bool
) -> None:
    target = scene.tenant_iri if on_tenant else scene.book_iri
    scope = scene.tenant_iri if on_tenant else str(graph_iri(scene.book_iri))
    rita = principal_of(RITA)

    answer = await prohibit(scene.service.kit, scene.tenant_iri, rita, target)

    record, version = await record_of(scene)
    assert record.prohibitions == [Prohibition(assignee=rita, target=scope, action=Action.READ)], (
        "the one prohibition names the aggregate's graph, or the tenant"
    )
    assert answer == version, "the version answered is the record's new version"


@pytest.mark.spec("rp-testkit", "A test prohibits one aggregate for one principal", "grants kept")
async def test_the_grants_are_kept_when_another_aggregate_is_prohibited(scene: Scene) -> None:
    kit = scene.service.kit
    ada, rita, mia = principal_of(ADA), principal_of(RITA), principal_of("mia")
    grants = [
        Grant(assignee=ada, target=scene.tenant_iri, role="librarian"),
        Grant(assignee=rita, target=scene.tenant_iri, role="reader"),
        Grant(assignee=mia, target=scene.tenant_iri, role="reader"),
    ]
    held = Prohibition(assignee=mia, target=str(graph_iri(scene.book_iri)), action=Action.READ)
    await scene.set_grants(GrantSet(grants=grants, prohibitions=[held]))
    scan = await store_scan(kit, scene.tenant_iri, ada)

    await prohibit(kit, scene.tenant_iri, rita, scan.id)

    record, _ = await record_of(scene)
    added = Prohibition(assignee=rita, target=str(graph_iri(scan.id)), action=Action.READ)
    kept = sorted(record.grants or [], key=lambda grant: grant.assignee)
    assert kept == sorted(grants, key=lambda grant: grant.assignee), "the three grants are kept"
    assert sorted(record.prohibitions or [], key=lambda ban: ban.assignee) == sorted(
        [held, added], key=lambda ban: ban.assignee
    ), "both prohibitions are held"


@pytest.mark.spec(
    "rp-testkit", "A test prohibits one aggregate for one principal", "a target outside the tenant"
)
async def test_a_target_outside_the_tenant_is_refused_and_the_record_is_unchanged(
    scene: Scene,
) -> None:
    before = await record_of(scene)

    with pytest.raises(ValueError, match="t2/job/j9"):
        await prohibit(scene.service.kit, scene.tenant_iri, principal_of(RITA), OUTSIDE)

    assert await record_of(scene) == before, "same version and same content"


async def test_prohibiting_twice_writes_once_and_answers_the_record_version(scene: Scene) -> None:
    kit, rita = scene.service.kit, principal_of(RITA)
    first = await prohibit(kit, scene.tenant_iri, rita, scene.tenant_iri)

    second = await prohibit(kit, scene.tenant_iri, rita, scene.tenant_iri)

    record, version = await record_of(scene)
    assert len(record.prohibitions or []) == 1, "an equal prohibition is not written again"
    assert second == first == version, "the record's version is answered, unchanged"
