"""The consumer's tenant end to end over the fakes (iri-policy PD-3a, PD-10, PD-12a).

Access record ``{base}{deployment}/library/{tenant_id}``; meta and registry graphs under templates of
their own. Nothing is read or written at the default ``{tenant}/access|meta|registry``.
"""

import re
from uuid import uuid4

import pytest
from rdflib import URIRef

from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.caller_access import load_caller_access
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.iris.domain.layout import system_database_name
from rdf_persistence.iris.services.generated.rp_iris_services import (
    IdKind,
    IdSpec,
    IriPolicy,
    ServiceSettings,
)
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.tenancy.services.tenancy import Tenancy
from rdf_persistence.testkit import FakeFileStore, FakeStore
from tests.fixtures.library.domain.generated.library import Library
from tests.fixtures.library.domain.generated.library_access import LibraryAccess
from tests.toy import ADA, BOB, ROLES, caller, library_slots, toy_mapper, toy_rules

pytestmark = pytest.mark.spec("rp-iri-policy", "Each kind of IRI follows its configured template")

BASE = "https://example.org/"
CREATOR = Principal(id=ADA)
ACCESS = "{base}{deployment}/library/{tenant_id}"
META = "{base}{deployment}/meta/{tenant_id}"
REGISTRY = "{base}{deployment}/registry/{tenant_id}"
SETTINGS = ServiceSettings(
    base=BASE,
    prefix="lib",
    tenant_segment="projects",
    creator_role="librarian",
    roles_claim="roles",
    deployment="k3f9a2x",
    iri_policy=IriPolicy(
        tenant_template="{base}library/{tenant_id}",
        access_template=ACCESS,
        meta_template=META,
        registry_template=REGISTRY,
        tenant_id=IdSpec(kind=IdKind.RANDOM, length=7),
    ),
)
SYSTEM = system_database_name(SETTINGS.prefix)
ASK = "ASK { GRAPH $g { ?s ?p ?o } }"


async def holds(store: FakeStore, database: str, graph: URIRef) -> bool:
    return bool((await store.query(database, fill(ASK, g=term(graph)))).askAnswer)


async def tenancy_of(store: FakeStore, iris: Iris) -> Tenancy:
    made = Tenancy(
        store,
        FakeFileStore(),
        SETTINGS,
        mapper=toy_mapper(),
        root_class=Library,
        access_class=LibraryAccess,
        rules=toy_rules(),
        iris=iris,
    )
    await made.ensure_system_database()
    return made


@pytest.mark.spec(
    "rp-iri-policy", "Each kind of IRI follows its configured template", "the consumer's tenant"
)
async def test_the_consumers_tenant_is_created_read_listed_and_deleted_by_the_policy():
    store, iris = FakeStore(), Iris(SETTINGS)
    tenancy = await tenancy_of(store, iris)
    rules = AccessPolicy.from_rules(AccessRules(load_role_definitions(ROLES), iris))

    summary = await tenancy.create("Ghent", library_slots(), CREATOR)

    assert re.fullmatch(rf"{BASE}library/[a-z0-9]{{7}}", summary.id), "the tenant IRI"
    tenant_id = summary.id.rsplit("/", 1)[-1]
    record, version = await tenancy.records.get(summary.id)
    assert record.id == f"{BASE}k3f9a2x/library/{tenant_id}", "the access record"
    assert record.database_name == f"lib-t-{tenant_id}", (
        "the tenant database is named by the policy"
    )
    page = await tenancy.records.visible_tenants(caller(), rules, limit=10, offset=0)
    assert [item.id for item in page.items] == [summary.id], "listed through tenant_of_access"
    assert await tenancy.records.tenants() == [summary], "the created tenant is listed"

    await tenancy.delete(summary.id, version)
    assert await tenancy.records.tenants() == [], "the deleted tenant is no longer listed"
    assert not await holds(store, SYSTEM, URIRef(f"{record.id}/graph")), "the record is gone"


async def test_a_callers_access_is_found_at_the_policys_access_iri():
    store, iris = FakeStore(), Iris(SETTINGS)
    tenancy = await tenancy_of(store, iris)
    summary = await tenancy.create("Ghent", library_slots(), CREATOR)

    found = await load_caller_access(store, SYSTEM, summary.id, ADA, iris=iris)

    assert found.state == TenantState.ACTIVE, (
        "the access record is found active at the policy's IRI"
    )
    assert [grant.assignee for grant in found.grants or []] == [ADA], (
        "the found access record names the grant of the creator"
    )
    assert (await load_caller_access(store, SYSTEM, summary.id, BOB, iris=iris)).grants is None, (
        "another caller finds no grants"
    )


async def test_the_root_and_the_registry_sit_in_the_graphs_the_policy_names():
    store, iris = FakeStore(), Iris(SETTINGS)
    tenancy = await tenancy_of(store, iris)
    summary = await tenancy.create("Ghent", library_slots(), CREATOR)
    database = iris.resource_name(summary.id)

    async with tenancy.tenant_session(summary.id, CREATOR) as session:
        graph, _, _ = await session.get_graph(summary.id)
    assert graph, "the root reads back"
    assert await holds(store, database, iris.meta(summary.id)), (
        "the root sits in the meta graph the policy names"
    )
    assert not await holds(store, database, URIRef(f"{summary.id}/meta")), (
        "the root is not in the default meta graph"
    )

    async with tenancy.tenant_session(summary.id, CREATOR) as session:
        await session.add_graph(str(iris.aggregate(summary.id, "", "books", str(uuid4()))), [])
    assert await holds(store, database, iris.registry(summary.id)), "the entry is in the registry"
    assert not await holds(store, database, URIRef(f"{summary.id}/registry")), (
        "the registry is not in the default registry graph"
    )
