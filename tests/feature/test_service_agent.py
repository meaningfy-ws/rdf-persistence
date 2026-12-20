"""Steps of ``service_agent.feature``: a service agent acts with at most its user's rights (rp-access).

One toy service and one event loop per scenario. The agent's token is signed by the testkit's signer
with an ``act`` claim; the REST surface sends it as a bearer, the session surface hands the kit the
verified caller (principal and agent) that the token stands for.
"""

import asyncio
from collections.abc import Iterator

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    AgentCeiling,
    PolicyDocument,
)
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.core.domain.exceptions import Forbidden
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from tests.fixtures.library.domain.generated.books import Book
from tests.scene import Scene
from tests.toy import ROLES
from tests.toy_service import DUNE_BODY, ToyService, principal_of

SPEC_SCENARIOS = {
    "an agent within its ceiling and its user's rights": pytest.mark.spec(
        "rp-access", "A service agent acts with at most its user's rights"
    ),
    "an agent limited to reading": pytest.mark.spec(
        "rp-access",
        "A service agent acts with at most its user's rights",
        "an agent limited to reading",
    ),
    "an agent the policy does not name": pytest.mark.spec(
        "rp-access",
        "A service agent acts with at most its user's rights",
        "an agent the policy does not name",
    ),
    "never more than the user": pytest.mark.spec(
        "rp-access",
        "A service agent acts with at most its user's rights",
        "never more than the user",
    ),
}

scenarios("service_agent.feature")

NAME = r'"(?P<{}>[^"]+)"'
SURFACE = r"(?P<surface>REST|a session)"
WHO = r"(?P<who>Ada|Rita)"
ACTS = {"reads": "read", "replaces": "replace"}


class World:
    """One service, its library, and what the scenario's agent did."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.service = ToyService()
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http = self.service.client()
        self.loop.run_until_complete(self.lifespan.__aenter__())
        self.scene = self.loop.run_until_complete(Scene.set_up(self.service, self.http))
        self.kit = self.service.kit
        self.answers: dict[
            str, int | None
        ] = {}  # act -> REST status, None for a session that went through

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def close(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))
        self.loop.close()

    @property
    def tenant_id(self) -> str:
        return self.scene.tenant_iri.rsplit("/", 1)[-1]

    def header(self, user: str, agent: str) -> dict[str, str]:
        token = self.service.signer.issue(sub=user.lower(), extra={"act": {"sub": agent}})
        return {"Authorization": f"Bearer {token}"}

    def caller(self, user: str, agent: str) -> VerifiedCaller:
        return VerifiedCaller(
            principal=principal_of(user.lower()), global_roles=None, agent=principal_of(agent)
        )

    async def read_rest(self, user: str, agent: str) -> httpx.Response:
        return await self.http.get(self.scene.book, headers=self.header(user, agent))

    async def replace_rest(self, user: str, agent: str) -> httpx.Response:
        headers = {**self.header(user, agent), "If-Match": self.scene.book_etag}
        return await self.http.put(self.scene.book, json=DUNE_BODY, headers=headers)

    async def read_session(self, user: str, agent: str) -> None:
        async with self.kit.caller_session(self.caller(user, agent), self.tenant_id) as session:
            await session.get_graph(self.scene.book_iri)

    async def replace_session(self, user: str, agent: str) -> None:
        async with self.kit.caller_session(
            self.caller(user, agent), self.tenant_id, Action.MODIFY
        ) as session:
            unit = UnitOfWork(session, self.kit.mapper)
            book = await unit.get(Book, self.scene.book_iri)
            unit.add(book.model_copy(update={"label": "Replaced"}))
            await unit.commit()

    async def act(self, name: str, surface: str, user: str, agent: str) -> None:
        """Do ``name`` (``read`` or ``replace``) on the book; keep the REST status or ``None``, 403 for a ``Forbidden``."""
        if surface == "REST":
            sent = await (self.read_rest if name == "read" else self.replace_rest)(user, agent)
            self.answers[name] = sent.status_code
            return
        try:
            await (self.read_session if name == "read" else self.replace_session)(user, agent)
        except Forbidden:
            self.answers[name] = 403
        else:
            self.answers[name] = 200


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


# --- given ---------------------------------------------------------------------------------------


@given(parsers.re(rf"a library with the book {NAME.format('name')}, made by Ada$"))
def _library(world: World, name: str) -> None:
    """The background: the scene already holds the book, and Rita is its reader."""


@given(
    parsers.re(
        rf"the policy lists the agent {NAME.format('agent')} with the actions {NAME.format('actions')}$"
    )
)
def _policy(world: World, agent: str, actions: str) -> None:
    document = PolicyDocument(
        roles=load_role_definitions(ROLES),
        agents=[
            AgentCeiling(
                agent=principal_of(agent), actions=[Action(a.strip()) for a in actions.split(",")]
            )
        ],
    )
    world.kit.policy = AccessPolicy.from_document(document).with_iris(world.kit.iris)


# --- when ----------------------------------------------------------------------------------------


@when(
    parsers.re(
        rf"the agent {NAME.format('agent')}, acting for {WHO}, "
        rf"(?P<name>reads|replaces) the book {NAME.format('book')} through {SURFACE}$"
    )
)
def _acts(world: World, agent: str, who: str, name: str, book: str, surface: str) -> None:
    assert book == "b1", "the scene holds one book"
    world.run(world.act(ACTS[name], surface, who, agent))


# --- then ----------------------------------------------------------------------------------------


@then("the read succeeds")
def _read_ok(world: World) -> None:
    assert world.answers["read"] == 200, "the agent read the book"


@then("the replace succeeds")
def _replace_ok(world: World) -> None:
    assert world.answers["replace"] == 200, "the agent replaced the book"


@then("the replace is refused as forbidden")
def _replace_refused(world: World) -> None:
    assert world.answers["replace"] == 403, "the replace was Forbidden"


@then("the read is refused as forbidden")
def _read_refused(world: World) -> None:
    assert world.answers["read"] == 403, "the read was Forbidden"
