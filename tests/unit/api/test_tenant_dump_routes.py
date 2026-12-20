"""The router dumps a tenant and restores one (split-the-api-kit D-7, D-10, DEC-15; TC-5.3a to TC-5.3f)."""

import contextlib
import threading
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from tempfile import SpooledTemporaryFile
from types import SimpleNamespace
from typing import Any

import pytest
from starlette.requests import ClientDisconnect

from rdf_persistence.api.entrypoints import responses, tenant_dump_routes
from rdf_persistence.api.entrypoints.responses import content_disposition
from rdf_persistence.core.domain.exceptions import Conflict, InvalidBody, StoreUnavailable
from rdf_persistence.core.domain.media import GZIP
from rdf_persistence.testkit import FakeStore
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
@pytest.mark.spec(
    "rp-service-api",
    "The dump names its file as a download does",
    "the dump's header is built by the shared helper",
)
async def test_tc_5_3a_an_administrator_dumps_a_tenant_and_restores_it_as_a_new_one(
    scene: Scene,
) -> None:
    dump = await dump_of(scene)
    assert dump.status_code == 200, dump.text
    assert dump.headers["content-type"] == GZIP, "a gzip archive"
    assert dump.headers["content-disposition"] == content_disposition(
        f"{scene.tenant.rsplit('/', 1)[1]}.tar.gz"
    ), "named for the tenant, as a file download names its file"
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
    monkeypatch.setattr(responses, "SPOOL_BYTES", 1024)  # X1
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


@pytest.mark.spec("rp-service-api", "The dump names its file as a download does")
def test_tc_3_5a_the_helper_names_a_file_as_rfc_6266_and_8187_give_it() -> None:
    assert content_disposition("é t.tar.gz") == (
        "attachment; filename=\"_ t.tar.gz\"; filename*=UTF-8''%C3%A9%20t.tar.gz"
    ), "an ASCII fallback and the UTF-8 name"
    assert content_disposition(None) == "attachment", "no name: no parameters"


# --- the buffers of a dump and a restore (file-routes-per-class D-11) ---

RELEASED = "The dump and restore routes release their buffers"


class SpySpool(SpooledTemporaryFile):
    """A spool that records the thread of each write."""

    def __init__(self, threads: list[int]) -> None:
        super().__init__(max_size=1024)
        self.threads = threads

    def write(self, data: Any) -> int:
        self.threads.append(threading.get_ident())
        return super().write(data)


def spy_on_spool(monkeypatch: pytest.MonkeyPatch) -> tuple[list[SpySpool], list[int]]:
    made: list[SpySpool] = []
    threads: list[int] = []

    def spool() -> SpySpool:
        made.append(SpySpool(threads))
        return made[-1]

    monkeypatch.setattr(tenant_dump_routes, "spool", spool)  # X2
    return made, threads


async def hung_up(response: Any) -> None:
    """Run ``response`` as ASGI for a client that disconnects before the first chunk."""

    async def receive() -> dict[str, str]:
        return {"type": "http.disconnect"}

    async def send(message: dict[str, Any]) -> None:
        raise OSError("the client is gone")

    with contextlib.suppress(OSError, ClientDisconnect):
        await response({"type": "http", "asgi": {"spec_version": "2.4"}}, receive, send)


@pytest.mark.spec("rp-service-api", RELEASED, "a dump nobody reads")
async def test_tc_3_4b_a_dump_dropped_before_its_first_chunk_closes_its_buffer(
    scene: Scene, monkeypatch: pytest.MonkeyPatch
) -> None:
    made, _ = spy_on_spool(monkeypatch)
    api = tenant_dump_routes.TenantDumpApi(scene.service.kit)
    response = await api.dump("t", SimpleNamespace(tenant=scene.tenant_iri))  # type: ignore[arg-type]
    assert not made[0].closed, "the buffer is open while the response is pending"
    await hung_up(response)
    assert made[0].closed, "the dropped response closed its buffer"


@pytest.mark.spec("rp-service-api", RELEASED, "a restore body copied off the event loop")
async def test_tc_3_4c_a_restore_writes_each_chunk_off_the_event_loop(
    scene: Scene, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, threads = spy_on_spool(monkeypatch)

    async def body() -> AsyncIterator[bytes]:
        for _ in range(3):
            yield b"x" * 10

    await scene.http.post(RESTORE, content=body(), headers=scene.headers("ada", "restorer"))
    assert len(threads) >= 3, "each of the three chunks was written (and the end of the body)"
    assert threading.get_ident() not in threads, "none on the event loop's thread"


@pytest.mark.spec("rp-service-api", RELEASED, "a restore names its store")
@pytest.mark.parametrize(("query", "expected"), [("", None), ("?store=second", "second")])
async def test_tc_3_4d_a_restore_passes_the_store_it_was_given_or_the_default(
    monkeypatch: pytest.MonkeyPatch, query: str, expected: str | None
) -> None:
    service = ToyService(stores={"second": FakeStore()})
    service.kit.settings.tenant_restorer_roles = ["restorer"]
    seen: list[str | None] = []

    async def spy(buffer: Any, creator: str, *, store: str | None) -> Any:
        seen.append(store)
        raise InvalidBody("not a dump")

    monkeypatch.setattr(service.kit, "restore_tenant", spy)
    async with service.app.router.lifespan_context(service.app), service.client() as http:
        await http.post(
            f"{RESTORE}{query}", content=b"x", headers=service.bearer("ada", "restorer")
        )
    assert seen == [expected], "the store reached the kit as a keyword"


@pytest.mark.spec("rp-service-api", RELEASED, "a dump overtaken by the tenant's deletion")
async def test_tc_3_4e_a_dump_overtaken_by_a_tenant_deletion_is_a_conflict_and_closes_its_buffer(
    scene: Scene, monkeypatch: pytest.MonkeyPatch
) -> None:
    made, _ = spy_on_spool(monkeypatch)
    scene.service.files.on("delete_bucket", StoreUnavailable("the object store is down"))
    _, version = await scene.service.kit.tenancy.records.get(scene.tenant_iri)
    with pytest.raises(StoreUnavailable):
        await scene.service.kit.tenancy.delete(scene.tenant_iri, version)
    api = tenant_dump_routes.TenantDumpApi(scene.service.kit)
    with pytest.raises(Conflict):  # the route's problem handler answers it 409
        await api.dump("t", SimpleNamespace(tenant=scene.tenant_iri))  # type: ignore[arg-type]
    assert made[0].closed, "the refused dump closed its buffer"
