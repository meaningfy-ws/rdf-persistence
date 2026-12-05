"""``Session.tenant``: the IRI a session reads and writes, read-only (member-reads-for-jobs DEC-5, D-2, T3)."""

from collections.abc import AsyncIterator

import pytest

from tests.scene import Scene
from tests.toy_service import ToyService, principal_of

pytestmark = pytest.mark.spec("rp-service-api", "A collaboration and a session name their tenant")


@pytest.fixture
async def service() -> AsyncIterator[ToyService]:
    toy = ToyService()
    async with toy.app.router.lifespan_context(toy.app):
        yield toy


@pytest.mark.spec(
    "rp-service-api", "A collaboration and a session name their tenant", "the tenant of a session"
)
async def test_a_tenant_session_names_its_tenant_and_an_application_session_the_application(
    service: ToyService,
) -> None:
    async with service.client() as client:
        scene = await Scene.set_up(service, client)
        kit = service.kit
        async with kit.session(scene.tenant_iri, principal_of("ada")) as session:
            assert session.tenant == scene.tenant_iri, "a tenant session names its tenant"
        async with kit.application_session(principal_of("ada")) as session:
            assert session.tenant == str(kit.iris.application), "the application, for its session"


async def test_the_tenant_of_a_session_cannot_be_set(service: ToyService) -> None:
    async with service.client() as client:
        scene = await Scene.set_up(service, client)
        async with service.kit.session(scene.tenant_iri, principal_of("ada")) as session:
            with pytest.raises(AttributeError):
                session.tenant = "https://example.org/other"  # type: ignore[misc]
            assert session.tenant == scene.tenant_iri, "the tenant is unchanged"
