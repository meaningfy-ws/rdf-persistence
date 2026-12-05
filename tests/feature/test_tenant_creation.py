"""Steps of ``tenant_creation.feature``: who may create a tenant, through the toy service's HTTP routes (rp-access)."""

import asyncio
from collections.abc import Awaitable
from contextlib import AsyncExitStack
from typing import Annotated

import httpx
import pytest
from fastapi import Header
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import GrantSet
from tests.toy import SETTINGS
from tests.toy_service import ADA, TENANT_BODY, ToyService, assert_problem, principal_of

pytestmark = pytest.mark.spec(
    "rp-access",
    "Creating a tenant is closed until the consumer names who may",
    "a caller with a creator role",
)
SPEC_SCENARIOS = {
    "nobody creates a tenant by default": pytest.mark.spec(
        "rp-access",
        "Creating a tenant is closed until the consumer names who may",
        "nobody creates a tenant by default",
    ),
    "a caller without a creator role": pytest.mark.spec(
        "rp-access",
        "Creating a tenant is closed until the consumer names who may",
        "a caller without a creator role",
    ),
    "creation opened on purpose": pytest.mark.spec(
        "rp-access",
        "Creating a tenant is closed until the consumer names who may",
        "creation opened on purpose",
    ),
    "a restore route uses the same rule": pytest.mark.spec(
        "rp-access",
        "Creating a tenant is closed until the consumer names who may",
        "a restore route uses the same rule",
    ),
}

scenarios("tenant_creation.feature")

RESTORE_ROUTE = "/restore-library"


class Run:
    """One toy service, started on the fakes, and what the scenario did to it."""

    def __init__(self) -> None:
        self.runner = asyncio.Runner()
        self.stack = AsyncExitStack()
        self.toy = ToyService()
        self.http: httpx.AsyncClient
        self.answer: httpx.Response
        self.restores: list[str] = []
        self.before: tuple[list[str], list[str]] = ([], [])

    def go[T](self, work: Awaitable[T]) -> T:
        return self.runner.run(work)  # type: ignore[arg-type]

    async def start(self) -> None:
        await self.stack.enter_async_context(self.toy.app.router.lifespan_context(self.toy.app))
        self.http = await self.stack.enter_async_context(self.toy.client())
        self.before = await self.made()

    async def made(self) -> tuple[list[str], list[str]]:
        """The databases and the buckets that exist."""
        return await self.toy.store.list_datasets(), await self.toy.files.list_buckets("")

    def close(self) -> None:
        self.go(self.stack.aclose())
        self.runner.close()


@pytest.fixture
def run():
    current = Run()
    yield current
    current.close()


def _setting(run: Run, roles: list[str] | None) -> None:
    run.toy.settings.tenant_creator_roles = roles
    run.go(run.start())


@given("a service whose settings leave tenant_creator_roles empty")
def _default(run: Run) -> None:
    _setting(run, None)
    assert SETTINGS.tenant_creator_roles == ["*"], "the toy opens it; this scenario closes it"


@given(parsers.parse('a service whose tenant_creator_roles is "{role}"'))
def _listed(run: Run, role: str) -> None:
    _setting(run, [role])


@given("a consumer route that checks the caller with the kit before restoring")
def _restore_route(run: Run) -> None:
    kit = run.toy.kit

    async def restore(authorization: Annotated[str | None, Header()] = None) -> dict:
        caller = await kit.gate.caller(authorization)
        kit.require_tenant_creator(caller)
        run.restores.append(caller.principal)  # stands for restore_tenant
        return {}

    run.toy.app.add_api_route(RESTORE_ROUTE, restore, methods=["POST"])


def _roles(run: Run, roles: str) -> dict[str, str]:
    return run.toy.bearer(ADA, *[r for r in roles.split(",") if r])


@when(parsers.parse('a verified caller with the global roles "{roles}" creates a library'))
def _creates(run: Run, roles: str) -> None:
    run.answer = run.go(run.http.post("/libraries", json=TENANT_BODY, headers=_roles(run, roles)))


@when("a verified caller with no global role creates a library")
def _creates_without_role(run: Run) -> None:
    _creates(run, "")


@when(parsers.parse('a verified caller with the global roles "{roles}" calls that route'))
def _calls_route(run: Run, roles: str) -> None:
    run.answer = run.go(run.http.post(RESTORE_ROUTE, headers=_roles(run, roles)))


@then("the answer is 403 with no detail")
def _forbidden(run: Run) -> None:
    problem = assert_problem(run.answer, 403, "forbidden")
    assert problem.detail is None, f"a refusal says nothing more: {problem.detail}"


@then("no database, bucket or access record was made")
def _nothing(run: Run) -> None:
    assert run.go(run.made()) == run.before, "the stores hold what they held before"


@then("the library is created")
def _created(run: Run) -> None:
    assert run.answer.status_code == 201, run.answer.text


@then("the caller holds the creator role in it")
def _creator_role(run: Run) -> None:
    grants = run.go(
        run.http.get(f"{run.answer.headers['location']}/grants", headers=run.toy.bearer(ADA))
    )
    held = GrantSet.model_validate(grants.json()).grants or []
    assert [(g.assignee, g.role) for g in held] == [(principal_of(ADA), SETTINGS.creator_role)], (
        "the creator, and only it, holds the creator role"
    )


@then("the restore was not called")
def _not_restored(run: Run) -> None:
    assert run.restores == [], "the check refused before the restore"
