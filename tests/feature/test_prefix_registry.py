"""Steps of ``prefix_registry.feature``: a tenant's prefix declarations (tenant-prefix-registry, stage 1).

One toy service on the fakes, one event loop for the whole scenario. ``mia`` is the librarian who made the
tenant (the scene's ``ada``), ``rob`` its reader (the scene's ``rita``). Every read and write goes through
``collaboration.prefixes`` as a job does: ``kit.require_principal``, then ``kit.collaboration``. The
scenarios of a version, of a reader's list and of a schema without the registry go through the routes.
"""

import asyncio
import shutil
from collections.abc import Awaitable, Iterator
from contextlib import AbstractAsyncContextManager, AsyncExitStack
from pathlib import Path
from typing import Any

import httpx
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence import InvalidPrefixDeclaration, PrefixTaken
from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    TenantState,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import (
    PrefixEntry,
    PrefixList,
)
from rdf_persistence.collaboration.services.prefixes import (
    MODULE_MISSING,
    PrefixDeclarations,
    PrefixRegistry,
)
from rdf_persistence.core.domain.exceptions import Forbidden
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.served_structure import aggregate_keys
from rdf_persistence.testkit import declare_prefixes, fake_session
from tests.scene import Scene
from tests.toy import TOY_SCHEMA, caller, direct, toy_mapper, toy_rules
from tests.toy_service import ADA, RITA, TENANT_BODY, ToyService, principal_of

pytestmark = pytest.mark.spec(
    "rp-prefix-registry",
    "A collaboration reads the tenant's prefix mapping",
    "a job reads the mapping",
)
SPEC_SCENARIOS = {
    "A declaration is read back in its tenant only": pytest.mark.spec(
        "rp-prefix-registry",
        "A tenant holds prefix declarations",
        "a declaration stays in its tenant",
    ),
    "A declaration of the wrong form is refused, naming its field": pytest.mark.spec(
        "rp-prefix-registry", "A declaration is checked on write", "a prefix of the wrong form"
    ),
    "Aliases are kept and a held prefix is refused": pytest.mark.spec(
        "rp-prefix-registry",
        "A declaration is checked on write",
        "a prefix the tenant already holds",
    ),
    "A change needs the declaration's current version": pytest.mark.spec(
        "rp-service-api",
        "The router serves a tenant's prefix declarations",
        "replace and delete need the current version",
    ),
    "A reader reads and cannot write": pytest.mark.spec(
        "rp-prefix-registry",
        "Readers read the declarations and modifiers write them",
        "a reader without modify",
    ),
    "A test sets prefixes without a store": pytest.mark.spec(
        "rp-prefix-registry",
        "Tests set a tenant's prefixes without a store",
        "prefixes set on the in-memory store",
    ),
    "Without the registry in the schema there is nothing to reach": pytest.mark.spec(
        "rp-prefix-registry",
        "A collaboration reads the tenant's prefix mapping",
        "the module is not imported",
    ),
}

scenarios("prefix_registry.feature")

REMOVALS = {"refused as needing a version": 428, "refused as out of date": 409, "done": 204}
REGISTRY_MODULE = "  - rdf_persistence/model/rp_prefixes\n"
MEMBERS = {"mia": ADA, "rob": RITA}
NAMESPACES = {"epo": "http://data.europa.eu/a4g/ontology#", "dct": "http://purl.org/dc/terms/"}
QUOTED = r'"(?P<{}>[^"]*)"'


class World:
    """One service with the tenant ``t1`` made, and what the last write answered."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.service = ToyService()
        self.kit = self.service.kit
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http = self.service.client()
        self.loop.run_until_complete(self.lifespan.__aenter__())
        scene = self.loop.run_until_complete(Scene.set_up(self.service, self.http))
        self.tenants = {"t1": scene.tenant_iri}
        self.scene = scene
        self.refusal: Exception | None = None
        self.mapping: dict[str, str] = {}
        self.memory: AbstractAsyncContextManager[Session] | None = None
        self.memory_session: Session | None = None
        self.answer: httpx.Response | None = None
        self.member = ""
        self.versions: list[str] = []
        self.stack = AsyncExitStack()
        self.bare: Scene | None = None

    def run(self, coroutine: Awaitable[Any]) -> Any:
        return self.loop.run_until_complete(coroutine)

    def close(self) -> None:
        if self.memory is not None:
            self.run(self.memory.__aexit__(None, None, None))
        self.run(self.stack.aclose())
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))
        self.loop.close()

    async def make_tenant(self, name: str) -> None:
        made = await self.http.post("/libraries", json=TENANT_BODY, headers=self.scene.headers(ADA))
        assert made.status_code == 201, made.text
        self.tenants[name] = made.json()["id"]

    async def serve_without_registry(self, tmp_path: Path) -> None:
        """A second tenant, served from a copy of the toy schema that does not import the registry."""
        project = tmp_path / "library"
        ignored = shutil.ignore_patterns(
            "generated", "web", "golden", "__pycache__", "pyproject.toml"
        )
        shutil.copytree(TOY_SCHEMA.parent, project, ignore=ignored)
        schema = (project / "library.yaml").read_text()
        assert REGISTRY_MODULE in schema, "the fixture imports the registry"
        (project / "library.yaml").write_text(schema.replace(REGISTRY_MODULE, ""))
        service = ToyService(schema=project / "library.yaml")
        await self.stack.enter_async_context(service.app.router.lifespan_context(service.app))
        http = await self.stack.enter_async_context(service.client())
        self.bare = await Scene.set_up(service, http)

    async def request(self, method: str, path: str, who: str, **options: Any) -> httpx.Response:
        """A call to the routes of ``t1`` as ``who``; ``If-Match`` goes in ``headers``."""
        extra = options.pop("headers", {})
        return await self.http.request(
            method,
            f"{self.scene.tenant}/rp-prefixes{path}",
            headers=self.scene.headers(MEMBERS[who], **extra),
            **options,
        )

    async def declare(self, who: str, tenant: str, prefix: str, namespace: str) -> None:
        """Declare as ``who``; keep the refusal of the form, of a held prefix or of a missing right."""
        self.refusal = None
        try:
            principal = await self.kit.require_principal(
                self.tenants[tenant], principal_of(MEMBERS[who]), Action.MODIFY, agent=None
            )
            async with self.kit.collaboration(principal) as collaboration:
                await collaboration.prefixes.declare(prefix, namespace)
        except (InvalidPrefixDeclaration, PrefixTaken, Forbidden) as refused:
            self.refusal = refused

    async def read(self, who: str, tenant: str) -> dict[str, str]:
        """The prefix mapping of ``tenant`` as ``who`` reads it (a member or a job acting for one)."""
        principal = await self.kit.require_principal(
            self.tenants[tenant], principal_of(MEMBERS[who]), Action.READ, agent=None
        )
        async with self.kit.collaboration(principal) as collaboration:
            return await collaboration.prefixes.mapping()


@pytest.fixture
def world() -> Iterator[World]:
    made = World()
    yield made
    made.close()


# -- the background


@given(parsers.re(r'a tenant "t1" whose schema includes the prefix registry'))
def _tenant_t1(world: World) -> None:
    assert world.run(world.read("mia", "t1")) == {}, "the tenant starts with no declarations"


@given(parsers.re(r'a member "mia" allowed to modify "t1"'))
def _mia(world: World) -> None:
    principal = world.run(
        world.kit.require_principal(
            world.tenants["t1"], principal_of(ADA), Action.MODIFY, agent=None
        )
    )
    assert principal.principal == principal_of(ADA), "mia may modify t1"


@given(parsers.re(r'a reader "rob" allowed only to read "t1"'))
def _rob(world: World) -> None:
    principal = world.run(
        world.kit.require_principal(
            world.tenants["t1"], principal_of(RITA), Action.READ, agent=None
        )
    )
    assert principal.principal == principal_of(RITA), "rob may read t1"


# -- given


@given(parsers.re(r'a tenant "(?P<tenant>t2)" with no declarations'))
def _tenant_t2(world: World, tenant: str) -> None:
    world.run(world.make_tenant(tenant))


@given(
    parsers.re(
        f"{QUOTED.format('tenant')} declares {QUOTED.format('prefix')} for {QUOTED.format('namespace')}$"
    )
)
def _tenant_declares(world: World, tenant: str, prefix: str, namespace: str) -> None:
    world.run(world.declare("mia", tenant, prefix, namespace))
    assert world.refusal is None, f"the given declaration is accepted: {world.refusal!r}"


@given("a tenant on the in-memory store")
def _in_memory_tenant(world: World) -> None:
    """The tenant of a test is a session over the fake store; the test brings its own."""
    view = load_schema(TOY_SCHEMA)
    world.memory = fake_session(keys=aggregate_keys(view), listings=Listings(view))
    world.memory_session = world.run(world.memory.__aenter__())


@given(
    parsers.re(
        f"{QUOTED.format('tenant')} declares {QUOTED.format('prefix')} for {QUOTED.format('namespace')} and it was replaced once since$"
    )
)
def _declared_and_replaced(world: World, tenant: str, prefix: str, namespace: str) -> None:
    body = {"prefix_name": prefix, "namespace_iri": namespace}
    made = world.run(world.request("POST", "", "mia", json=body))
    assert made.status_code == 201, made.text
    world.member = f"/{PrefixEntry.model_validate(made.json()).prefix_id}"
    moved = {**body, "namespace_iri": f"{namespace}v2/"}
    replaced = world.run(
        world.request(
            "PUT", world.member, "mia", json=moved, headers={"If-Match": made.headers["etag"]}
        )
    )
    assert replaced.status_code == 200, replaced.text
    world.versions = [made.headers["etag"], replaced.headers["etag"]]


@given("a tenant whose schema leaves out the prefix registry")
def _tenant_without_registry(world: World, tmp_path: Path) -> None:
    world.run(world.serve_without_registry(tmp_path))


# -- when


@when(
    parsers.re(
        f"{QUOTED.format('who')} declares {QUOTED.format('prefix')} for {QUOTED.format('namespace')} in {QUOTED.format('tenant')}$"
    )
)
def _declares(world: World, who: str, prefix: str, namespace: str, tenant: str) -> None:
    world.run(world.declare(who, tenant, prefix, namespace))


@when(
    parsers.re(
        f"a job acting for {QUOTED.format('who')} without a token reads the prefix mapping of {QUOTED.format('tenant')}$"
    )
)
def _job_reads(world: World, who: str, tenant: str) -> None:
    world.mapping = world.run(world.read(who, tenant))


@when(parsers.re(r'a test declares "epo" and "dct" for that tenant'))
def _test_declares(world: World) -> None:
    assert world.memory_session is not None, "the tenant is open"
    world.run(
        declare_prefixes(
            world.memory_session,
            NAMESPACES,
            view=load_schema(TOY_SCHEMA),
            iris=DEFAULT_IRIS,
            mapper=toy_mapper(),
        )
    )


@when(
    parsers.re(f"{QUOTED.format('who')} removes {QUOTED.format('prefix')} giving (?P<version>.+)$")
)
def _removes(world: World, who: str, prefix: str, version: str) -> None:
    held = {"no version": None, "the first version": 0, "the current version": 1}[version]
    headers = {} if held is None else {"If-Match": world.versions[held]}
    world.answer = world.run(world.request("DELETE", world.member, who, headers=headers))


@when(parsers.re(f"{QUOTED.format('who')} lists the declarations of {QUOTED.format('tenant')}$"))
def _lists(world: World, who: str, tenant: str) -> None:
    world.answer = world.run(world.request("GET", "", who))


@when("a reader lists its prefix declarations")
def _reader_lists_bare(world: World) -> None:
    bare = world.bare
    assert bare is not None, "the tenant without the registry is served"
    world.answer = world.run(
        bare.http.get(f"{bare.tenant}/rp-prefixes", headers=bare.headers(RITA))
    )


# -- then


@then(parsers.re(r"the removal is (?P<outcome>.+)$"))
def _removal(world: World, outcome: str) -> None:
    assert world.answer is not None, "the removal was asked"
    assert world.answer.status_code == REMOVALS[outcome], f"the removal is {outcome}"


@then(parsers.re(f"{QUOTED.format('who')} sees {QUOTED.format('prefix')}$"))
def _sees(world: World, who: str, prefix: str) -> None:
    assert world.answer is not None, "the list was asked"
    assert world.answer.status_code == 200, f"{who} lists"
    names = [e.prefix_name for e in PrefixList.model_validate(world.answer.json()).entries]
    assert prefix in names, f"{who} sees {prefix}"


@then("the declaration is refused as forbidden")
def _refused_forbidden(world: World) -> None:
    assert isinstance(world.refusal, Forbidden), "a reader's declaration is forbidden"


@then("the list is not found")
def _list_not_found(world: World) -> None:
    assert world.answer is not None, "the list was asked"
    assert world.answer.status_code == 404, "no module, no route"


@then("a service reading its prefix mapping is told the registry is not in the schema")
def _bare_service_told(world: World) -> None:
    bare = world.bare
    assert bare is not None, "the tenant without the registry is served"

    async def reads() -> None:
        kit = bare.service.kit
        principal = await kit.require_principal(
            bare.tenant_iri, principal_of(ADA), Action.READ, agent=None
        )
        async with kit.collaboration(principal) as collaboration:
            collaboration.prefixes  # noqa: B018

    with pytest.raises(LookupError) as told:
        world.run(reads())
    assert str(told.value) == MODULE_MISSING, "the message names the module"


@then(
    parsers.re(
        f"the prefix mapping of {QUOTED.format('tenant')} binds {QUOTED.format('prefix')} to {QUOTED.format('namespace')}$"
    )
)
def _binds(world: World, tenant: str, prefix: str, namespace: str) -> None:
    mapping = world.run(world.read("mia", tenant))
    assert mapping.get(prefix) == namespace, f"{tenant} binds {prefix} to its namespace"


@then(parsers.re(f"the prefix mapping of {QUOTED.format('tenant')} is empty$"))
def _empty(world: World, tenant: str) -> None:
    assert world.run(world.read("mia", tenant)) == {}, f"{tenant} holds none of t1's declarations"


@then(
    parsers.re(
        f"the declaration is refused for its form, naming the field {QUOTED.format('field')}$"
    )
)
def _refused_for_form(world: World, field: str) -> None:
    assert isinstance(world.refusal, InvalidPrefixDeclaration), "the form is refused"
    assert world.refusal.field == field, "the refusal names the field at fault"


@then(parsers.re(f"{QUOTED.format('tenant')} has no declarations$"))
def _none(world: World, tenant: str) -> None:
    assert world.run(world.read("mia", tenant)) == {}, "the refused declaration was not kept"


@then(
    parsers.re(
        f"{QUOTED.format('tenant')} lists both {QUOTED.format('first')} and {QUOTED.format('second')} for {QUOTED.format('namespace')}$"
    )
)
def _aliases(world: World, tenant: str, first: str, second: str, namespace: str) -> None:
    mapping = world.run(world.read("mia", tenant))
    assert (mapping.get(first), mapping.get(second)) == (namespace, namespace), (
        "both aliases are kept"
    )


@then(
    parsers.re(f"the declaration is refused as taken, naming the field {QUOTED.format('field')}$")
)
def _refused_taken(world: World, field: str) -> None:
    assert isinstance(world.refusal, PrefixTaken), "the held prefix is refused as taken"
    assert world.refusal.field == field, "the refusal names the field at fault"


@then(parsers.re(f"the mapping binds {QUOTED.format('prefix')} to {QUOTED.format('namespace')}$"))
def _job_mapping(world: World, prefix: str, namespace: str) -> None:
    assert world.mapping.get(prefix) == namespace, "the job gets what was declared"


@then(
    parsers.re(
        f"the prefix mapping of that tenant holds {QUOTED.format('first')} and {QUOTED.format('second')}$"
    )
)
def _holds(world: World, first: str, second: str) -> None:
    session = world.memory_session
    assert session is not None, "the tenant is open"
    core = PrefixDeclarations(
        session, view=load_schema(TOY_SCHEMA), iris=DEFAULT_IRIS, mapper=toy_mapper()
    )
    access = CallerAccess(
        tenant=session.tenant,
        state=TenantState.ACTIVE,
        grants=[direct(Action.READ, target=session.tenant)],
    )
    registry = PrefixRegistry(
        core, policy=AccessPolicy.from_rules(toy_rules()), caller=caller(), access=access
    )
    assert world.run(registry.mapping()) == {
        first: NAMESPACES[first],
        second: NAMESPACES[second],
    }, "the test's prefixes are the tenant's mapping"
