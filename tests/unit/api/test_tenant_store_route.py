"""``POST /{tenant_segment}`` may name a wired store; one that is not wired is refused before anything is made."""

import pytest

from rdf_persistence.testkit import FakeStore
from tests.toy_service import TENANT_BODY, ToyService

pytestmark = pytest.mark.spec("rp-service-api", "A tenant created over HTTP may name a wired store")

SECOND = "second"


@pytest.fixture
async def world():
    """A service wiring ``default`` (``d``) and ``second`` (``s``), started, with a client."""
    d, s = FakeStore(), FakeStore()
    service = ToyService(store=d, stores={SECOND: s})
    async with service.app.router.lifespan_context(service.app), service.client() as http:
        yield d, s, service, http


async def _create(world, **body):
    _, _, service, http = world
    return await http.post(
        "/libraries", json={**TENANT_BODY, **body}, headers=service.bearer("ada")
    )


async def _tenant_databases(store: FakeStore, service: ToyService) -> list[str]:
    return [n for n in await store.list_datasets() if n.startswith(f"{service.settings.prefix}-t-")]


@pytest.mark.spec(
    "rp-service-api",
    "A tenant created over HTTP may name a wired store",
    "a tenant on a second store",
)
async def test_tc_5_1a_a_tenant_naming_a_wired_store_has_its_database_there(world) -> None:
    d, s, service, _ = world
    before = await _tenant_databases(d, service)
    response = await _create(world, store=SECOND)
    assert response.status_code == 201, response.text
    assert len(await _tenant_databases(s, service)) == 1, "the database is on second"
    assert await _tenant_databases(d, service) == before, "and none was added to default"


@pytest.mark.spec(
    "rp-service-api", "A tenant created over HTTP may name a wired store", "an unknown store"
)
async def test_tc_5_1b_a_store_that_is_not_wired_is_refused_and_nothing_is_made(world) -> None:
    d, s, service, _ = world
    before = (await _tenant_databases(d, service), await _tenant_databases(s, service))
    response = await _create(world, store="nowhere")
    assert response.status_code == 422, response.text
    assert "not a wired store" in response.text, "the reason"
    assert SECOND not in response.text, "the body does not name second"
    assert "default" not in response.text, "the body does not name default"
    after = (await _tenant_databases(d, service), await _tenant_databases(s, service))
    assert after == before, "no database was created"


@pytest.mark.spec(
    "rp-service-api",
    "A tenant created over HTTP may name a wired store",
    "a tenant on a second store",
)
async def test_tc_5_1c_a_tenant_naming_no_store_is_on_default(world) -> None:
    d, s, service, _ = world
    response = await _create(world)
    assert response.status_code == 201, response.text
    assert len(await _tenant_databases(d, service)) == 1, "the database is on default"
    assert await _tenant_databases(s, service) == [], "and not on second"
