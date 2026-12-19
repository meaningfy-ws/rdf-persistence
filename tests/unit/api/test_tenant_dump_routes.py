"""The router dumps a tenant and restores one (split-the-api-kit D-7, D-10, DEC-15; TC-5.3a to TC-5.3f)."""

from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from tempfile import SpooledTemporaryFile
from typing import Any

import pytest

from rdf_persistence.api.entrypoints import tenant_dump_routes
from rdf_persistence.core.domain.exceptions import StoreUnavailable
from rdf_persistence.core.domain.media import GZIP
from tests.scene import Scene, ada_and_mia_are_members
from tests.toy_service import ToyService, assert_problem

REQUIREMENT = "The router dumps and restores a tenant"
pytestmark = pytest.mark.spec("rp-service-api", REQUIREMENT)

RESTORE = "/libraries/restore"
BLOB = b"the content of a stored file"


@asynccontextmanager
async def served(
    *, restorers: tuple[str, ...] | None = ("restorer",), max_restore_bytes: int | None = None
) -> AsyncIterator[Scene]:
    """A tenant with a book and a stored file, over the toy service whose restorer roles are ``restorers``."""
    service = ToyService(max_restore_bytes=max_restore_bytes)
    service.kit.settings.tenant_restorer_roles = None if restorers is None else list(restorers)
    async with service.app.router.lifespan_context(service.app), service.client() as http:
        scene = await Scene.set_up(service, http)
        await service.kit.files.put(await service.kit.bucket_of(scene.tenant_iri), "k1", BLOB)
        yield scene


@pytest.fixture
async def scene() -> AsyncIterator[Scene]:
    async with served() as scene:
        yield scene


async def dump_of(scene: Scene):
    return await scene.http.get(f"{scene.tenant}/dump", headers=scene.headers("ada", "restorer"))


def unread(seen: list[bytes]) -> AsyncGenerator[bytes]:
    """A request body that records each chunk the server takes from it."""

    async def chunks() -> AsyncGenerator[bytes]:
        seen.append(b"read")
        yield b"x"

    return chunks()


@pytest.mark.spec(
    "rp-service-api", REQUIREMENT, "an administrator moves a tenant's content into a new tenant"
)
async def test_tc_5_3a_an_administrator_dumps_a_tenant_and_restores_it_as_a_new_one(
    scene: Scene,
) -> None:
    dump = await dump_of(scene)
    assert dump.status_code == 200, dump.text
    assert dump.headers["content-type"] == GZIP, "a gzip archive"
    assert dump.headers["content-disposition"] == (
        f'attachment; filename="{scene.tenant.rsplit("/", 1)[1]}.tar.gz"'
    ), "named for the tenant"
    restored = await scene.http.post(
        RESTORE, content=dump.content, headers=scene.headers("ada", "restorer")
    )
    assert restored.status_code == 201, restored.text
    new = restored.headers["location"]
    assert new != scene.tenant, "a new tenant"
    books = await scene.http.get(f"{new}/books", headers=scene.headers("ada"))
    assert len(books.json()["items"]) == 1, "the same aggregates"
    kit = scene.service.kit
    bucket = await kit.bucket_of(restored.json()["id"])
    assert await kit.files.get(bucket, "k1") == BLOB, "the same file content"


@pytest.mark.spec("rp-service-api", REQUIREMENT, "a modifier may not dump")
async def test_tc_5_3b_a_caller_who_may_only_modify_may_not_dump(scene: Scene) -> None:
    await ada_and_mia_are_members(scene)
    answer = await scene.http.get(f"{scene.tenant}/dump", headers=scene.headers("mia"))
    assert_problem(answer, 403, "forbidden")


@pytest.mark.spec(
    "rp-service-api", REQUIREMENT, "a caller without the restorer role may not restore"
)
@pytest.mark.spec("rp-service-api", REQUIREMENT, "restore is closed by default")
@pytest.mark.parametrize(
    "restorers",
    [
        pytest.param(("restorer",), id="the-caller-holds-no-restorer-role"),
        pytest.param(None, id="the-setting-is-absent"),
    ],
)
async def test_tc_5_3c_a_caller_outside_the_restorer_roles_is_refused_before_the_body_is_read(
    restorers: tuple[str, ...] | None,
) -> None:
    async with served(restorers=restorers) as scene:
        before, seen = await scene.service.store.list_datasets(), []
        answer = await scene.http.post(RESTORE, content=unread(seen), headers=scene.headers("ada"))
        assert_problem(answer, 403, "forbidden")
        assert seen == [], "the body was not read"
        assert await scene.service.store.list_datasets() == before, "no tenant was created"


@pytest.mark.parametrize(
    ("body", "limit", "status", "slug"),
    [
        pytest.param(b"x" * 1000, 100, 413, "payload-too-large", id="over-max-restore-bytes"),
        pytest.param(b"not a dump", None, 422, "invalid-body", id="not-a-dump"),
    ],
)
async def test_tc_5_3d_a_body_too_large_or_not_a_dump_leaves_no_tenant(
    body: bytes, limit: int | None, status: int, slug: str
) -> None:
    async with served(max_restore_bytes=limit) as scene:
        before = await scene.service.store.list_datasets()
        answer = await scene.http.post(
            RESTORE, content=body, headers=scene.headers("ada", "restorer")
        )
        assert_problem(answer, status, slug)
        assert await scene.service.store.list_datasets() == before, "no tenant is left"


async def test_tc_5_3d_a_restore_body_is_held_in_the_spool_and_rolls_to_disk(
    scene: Scene, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A regression to ``await request.body()`` or a plain ``BytesIO`` hands ``restore_tenant`` no rolled spool."""
    monkeypatch.setattr(tenant_dump_routes, "SPOOL_BYTES", 1024)  # X1
    kit, seen = scene.service.kit, []
    real = kit.restore_tenant

    async def spy(buffer: Any, *args: Any, **kwargs: Any) -> Any:
        seen.append((type(buffer), buffer._max_size, buffer._rolled))
        return await real(buffer, *args, **kwargs)

    monkeypatch.setattr(kit, "restore_tenant", spy)  # X2
    await scene.http.post(RESTORE, content=b"x" * 4096, headers=scene.headers("ada", "restorer"))
    assert seen == [(SpooledTemporaryFile, 1024, True)], (
        "the body went through a spool of the bound that rolled to disk"
    )


async def test_tc_5_3e_a_store_that_is_not_wired_is_refused_before_the_body_is_read(
    scene: Scene,
) -> None:
    seen: list[bytes] = []
    answer = await scene.http.post(
        f"{RESTORE}?store=nowhere", content=unread(seen), headers=scene.headers("ada", "restorer")
    )
    problem = assert_problem(answer, 422, "invalid-body")
    assert "nowhere" not in (problem.detail or ""), "the store is not named"
    assert seen == [], "the body was not read"


async def test_tc_5_3f_a_tenant_being_deleted_is_not_dumped(scene: Scene) -> None:
    """The gate answers first: a tenant being deleted is not visible (404); ``dump_tenant``'s 409 is the race behind it."""
    scene.service.files.on("delete_bucket", StoreUnavailable("the object store is down"))
    _, version = await scene.service.kit.tenancy.records.get(scene.tenant_iri)
    with pytest.raises(StoreUnavailable):
        await scene.service.kit.tenancy.delete(scene.tenant_iri, version)
    assert_problem(await dump_of(scene), 404, "not-found")
