"""Steps of ``member_reads_for_jobs.feature``: a background job reads collections as the member it acts for (rp-service-api).

One toy service on the fakes, one event loop for the whole scenario. Ada is the librarian of the library; Pia is
the toy scene's reader (``rita``). A job opens its collaboration with ``kit.require_principal``; a test hides an
aggregate from Pia with ``testkit.prohibit``; Pia's grant is removed through ``kit.set_grants``.
"""

import asyncio
import re
from collections.abc import Awaitable, Iterator
from typing import Any

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from rdf_persistence.reference_collections.services.generated.rp_reference_collections_services import (
    MemberList,
)
from rdf_persistence.testkit import prohibit
from tests.scene import Scene
from tests.toy import poetry
from tests.toy_service import ToyService, body_of, dune_book, nesting_shelf, principal_of

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "Trusted code acts as a principal without a token",
    "a job lists the collections of an aggregate",
)
SPEC_SCENARIOS = {
    "A job reads the members of a shelf, named and by rule, as Pia": pytest.mark.spec(
        "rp-service-api",
        "Trusted code acts as a principal without a token",
        "a job reads the members of a collection as a member",
    ),
    "A job for a member who has left reads nothing": pytest.mark.spec(
        "rp-service-api",
        "Trusted code acts as a principal without a token",
        "a principal who lost the tenant",
    ),
    "One of two shelves is hidden from Pia": pytest.mark.spec(
        "rp-testkit",
        "A test prohibits one aggregate for one principal",
        "one of two collections hidden",
    ),
    "The members of the hidden shelf are refused": pytest.mark.spec(
        "rp-testkit",
        "A test prohibits one aggregate for one principal",
        "the members of the hidden collection",
    ),
}

scenarios("member_reads_for_jobs.feature")

ADA, PIA = "ada", "rita"  # Pia is the scene's reader


class World:
    """One service, its library and what the job has answered so far."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.service = ToyService()
        self.kit = self.service.kit
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http = self.service.client()
        self.loop.run_until_complete(self.lifespan.__aenter__())
        self.scene = self.loop.run_until_complete(Scene.set_up(self.service, self.http))
        self.iris: dict[str, str] = {}  # the name of a shelf or a book -> its IRI
        self.answer: MemberList | None = None
        self.refusal: Exception | None = None

    def run(self, coroutine: Awaitable[Any]) -> Any:
        return self.loop.run_until_complete(coroutine)

    def close(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))
        self.loop.close()

    @property
    def tenant(self) -> str:
        return self.scene.tenant_iri

    async def make(self, path: str, name: str, body: dict) -> None:
        made = await self.http.post(
            f"{self.scene.tenant}/{path}", json=body, headers=self.scene.headers(ADA)
        )
        assert made.status_code == 201, made.text
        self.iris[name] = made.json()["id"]

    async def job_read(self, read: str, name: str) -> None:
        """What a job does: check as Pia now, open a collaboration, ask ``read`` of ``name``; keep the answer or the refusal."""
        self.answer = self.refusal = None
        try:
            checked = await self.kit.require_principal(
                self.tenant, principal_of(PIA), Action.READ, agent=None
            )
            async with self.kit.collaboration(checked) as collaboration:
                self.answer = await getattr(collaboration, read)(self.iris[name])
        except (NotFound, Forbidden) as refused:
            self.refusal = refused

    async def remove_pia(self) -> None:
        record, version = await self.kit.tenancy.records.get(self.tenant)
        kept = [g for g in record.grants or [] if g.assignee != principal_of(PIA)]
        grants = GrantSet(grants=kept, prohibitions=record.prohibitions)
        await self.kit.set_grants(self.tenant, grants, version, self.kit.tenancy.toolkit)

    def listed(self) -> list[str]:
        assert self.answer is not None, f"the job was answered, not refused: {self.refusal!r}"
        by_iri = {iri: name for name, iri in self.iris.items()}
        return sorted(by_iri[iri] for iri in self.answer.member_iris or [])


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


def names_in(text: str) -> list[str]:
    return re.findall(r"\b[bs]\d\b", text)


@given("Ada's library holds the books b1, b2 and b3")
def _books(world: World) -> None:
    for name, genre in (("b1", "fiction"), ("b2", "poetry"), ("b3", "poetry")):
        body = {**body_of(dune_book(name)), "genre": genre}
        world.run(world.make("books", name, body))


@given("Pia may read the library")
def _pia_reads(world: World) -> None:
    checked = world.run(
        world.kit.require_principal(world.tenant, principal_of(PIA), Action.READ, agent=None)
    )
    assert checked.principal == principal_of(PIA), "the scene's reader may read the library"


@given("the shelf s1 names b1 and its rule selects b2 and b3")
def _shelf_by_name_and_rule(world: World) -> None:
    body = {
        **body_of(nesting_shelf("s1", [world.iris["b1"]], nests=False)),
        "membership_rule": body_of(poetry()),
    }
    world.run(world.make("shelves", "s1", body))


@given("the shelves s1 and s2 both name b2")
def _two_shelves(world: World) -> None:
    for name in ("s1", "s2"):
        body = body_of(nesting_shelf(name, [world.iris["b2"]], nests=False))
        world.run(world.make("shelves", name, body))


@given(parsers.parse("Pia may not read {first} or {second}"))
def _pia_not(world: World, first: str, second: str) -> None:
    for name in (first, second):
        world.run(prohibit(world.kit, world.tenant, principal_of(PIA), world.iris[name]))


@given(parsers.parse("a test prohibits Pia from reading {name}"))
def _test_prohibits(world: World, name: str) -> None:
    world.run(prohibit(world.kit, world.tenant, principal_of(PIA), world.iris[name]))


@given("a job was queued for Pia")
def _queued(world: World) -> None:
    """The job holds the tenant and Pia's principal, nothing else: its access is read when it runs."""


@given("Ada then removes Pia from the library")
def _removed(world: World) -> None:
    world.run(world.remove_pia())


@when(parsers.parse("a job acting as Pia reads the members of {name}"))
@when(parsers.parse("Pia's collaboration reads the members of {name}"))
def _reads_members(world: World, name: str) -> None:
    world.run(world.job_read("members", name))


@when(parsers.parse("a job acting as Pia reads the shelves of {name}"))
@when(parsers.parse("Pia's collaboration reads the shelves of {name}"))
def _reads_shelves(world: World, name: str) -> None:
    world.run(world.job_read("collections_of", name))


@when("the job asks to read the library as Pia")
def _asks(world: World) -> None:
    try:
        world.run(
            world.kit.require_principal(world.tenant, principal_of(PIA), Action.READ, agent=None)
        )
    except (NotFound, Forbidden) as refused:
        world.refusal = refused


@then(parsers.re(r"it gets (?P<names>[bs]\d(?: and [bs]\d)*)"))
def _gets(world: World, names: str) -> None:
    assert world.listed() == sorted(names_in(names)), "the job lists what Pia may read"


@then(parsers.parse("the hidden count is {hidden:d}"))
def _hidden(world: World, hidden: int) -> None:
    assert world.answer is not None, f"the job was answered: {world.refusal!r}"
    assert world.answer.hidden_count == hidden, "the named ones Pia may not read are counted"


@then("it is refused as not found")
def _not_found(world: World) -> None:
    assert isinstance(world.refusal, NotFound), "Pia sees nothing of the library any more"


@then("it is refused as forbidden")
def _forbidden(world: World) -> None:
    assert isinstance(world.refusal, Forbidden), "Pia may see the shelf but not read it"
