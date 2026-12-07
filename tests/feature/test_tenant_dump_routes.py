"""Steps of ``tenant_dump_routes.feature``: a tenant dumped and restored over REST (rp-service-api)."""

import asyncio
from collections.abc import Awaitable
from contextlib import AsyncExitStack

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from tests.scene import Scene, ada_and_mia_are_members
from tests.toy_service import ADA, ToyService, assert_problem

REQUIREMENT = "The router dumps and restores a tenant"
pytestmark = pytest.mark.spec(
    "rp-service-api", REQUIREMENT, "an administrator moves a tenant's content into a new tenant"
)
SPEC_SCENARIOS = {
    "a caller without the restorer role may not restore": pytest.mark.spec(
        "rp-service-api", REQUIREMENT, "a caller without the restorer role may not restore"
    ),
    "restore is closed by default": pytest.mark.spec(
        "rp-service-api", REQUIREMENT, "restore is closed by default"
    ),
    "a modifier may not dump": pytest.mark.spec(
        "rp-service-api", REQUIREMENT, "a modifier may not dump"
    ),
}

scenarios("tenant_dump_routes.feature")

RESTORE = "/libraries/restore"
BLOB = b"the content of a stored file"


class Run:
    """One toy service, started on the fakes, and the answers its scenario saw."""

    def __init__(self) -> None:
        self.runner = asyncio.Runner()
        self.stack = AsyncExitStack()
        self.toy = ToyService()
        self.scene: Scene
        self.answers: list[httpx.Response] = []
        self.databases: list[str] = []

    def go[T](self, work: Awaitable[T]) -> T:
        return self.runner.run(work)  # type: ignore[arg-type]

    async def start(self) -> None:
        await self.stack.enter_async_context(self.toy.app.router.lifespan_context(self.toy.app))
        http = await self.stack.enter_async_context(self.toy.client())
        self.scene = await Scene.set_up(self.toy, http)
        bucket = await self.toy.kit.bucket_of(self.scene.tenant_iri)
        await self.toy.kit.files.put(bucket, "k1", BLOB)
        self.databases = await self.toy.store.list_datasets()

    def close(self) -> None:
        self.go(self.stack.aclose())
        self.runner.close()


@pytest.fixture
def run():
    current = Run()
    yield current
    current.close()


@given("a tenant t1 with a book and a stored file")
def _tenant(run: Run) -> None:
    run.go(run.start())


@given(parsers.parse('the settings name the restorer role "{role}"'))
def _restorer(run: Run, role: str) -> None:
    run.toy.kit.settings.tenant_restorer_roles = [role]


@given("the settings name no restorer role")
def _no_restorer(run: Run) -> None:
    run.toy.kit.settings.tenant_restorer_roles = None


@given("mia may modify t1 but not administer it")
def _mia(run: Run) -> None:
    run.go(ada_and_mia_are_members(run.scene))


async def _dump_and_restore(run: Run, roles: list[str]) -> None:
    scene = run.scene
    dump = await scene.http.get(f"{scene.tenant}/dump", headers=scene.headers(ADA))
    restored = await scene.http.post(
        RESTORE, content=dump.content, headers=scene.headers(ADA, *roles)
    )
    run.answers = [dump, restored]


@when(
    parsers.parse(
        'ada, who holds the global role "{role}", gets t1\'s dump and posts it to restore'
    )
)
def _moves(run: Run, role: str) -> None:
    run.go(_dump_and_restore(run, [role]))


@when(parsers.parse('ada, who holds no global role "{role}", posts t1\'s dump to restore'))
def _without_role(run: Run, role: str) -> None:
    run.go(_dump_and_restore(run, []))
    run.answers = run.answers[1:]


@when(parsers.parse('ada, who holds the global role "{role}", posts t1\'s dump to restore'))
def _with_role(run: Run, role: str) -> None:
    run.go(_dump_and_restore(run, [role]))
    run.answers = run.answers[1:]


@when("mia gets t1's dump")
def _mia_dumps(run: Run) -> None:
    scene = run.scene
    run.answers = [run.go(scene.http.get(f"{scene.tenant}/dump", headers=scene.headers("mia")))]


@then("the answers are 200 and 201")
def _both(run: Run) -> None:
    assert [a.status_code for a in run.answers] == [200, 201], [a.text for a in run.answers]


@then("the new tenant holds t1's book and file content under a new IRI")
def _copy(run: Run) -> None:
    async def read() -> tuple[str, list, bytes]:
        scene, kit = run.scene, run.toy.kit
        restored = run.answers[1]
        books = await scene.http.get(
            f"{restored.headers['location']}/books", headers=scene.headers(ADA)
        )
        bucket = await kit.bucket_of(restored.json()["id"])
        return restored.json()["id"], books.json()["items"], await kit.files.get(bucket, "k1")

    iri, books, content = run.go(read())
    assert iri != run.scene.tenant_iri, "a new IRI"
    assert len(books) == 1, "the book"
    assert content == BLOB, "the file content"


@then(parsers.parse("the answer is {status:d}"))
def _status(run: Run, status: int) -> None:
    assert_problem(run.answers[-1], status, "forbidden")


@then("no tenant is created")
def _none(run: Run) -> None:
    assert run.go(run.toy.store.list_datasets()) == run.databases, "no database was made"
