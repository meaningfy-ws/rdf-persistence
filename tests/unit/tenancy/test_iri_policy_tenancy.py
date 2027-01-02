"""The consumer's tenant end to end over the fakes (iri-policy PD-3a, PD-10, PD-12a).

Access record ``{base}{deployment}/library/{tenant_id}``; meta and registry graphs under templates of
their own. Nothing is read or written at the default ``{tenant}/access|meta|registry``.
"""

import re
from uuid import uuid4

import pytest
from linkml_runtime.linkml_model.meta import Annotation
from rdflib import Literal, URIRef

from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.caller_access import load_caller_access
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.core.domain.exceptions import InvalidIri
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
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.tenancy.services.tenancy import Tenancy
from rdf_persistence.testkit import FakeFileStore, FakeStore
from tests.fixtures.library.domain.generated.library import Library
from tests.fixtures.library.domain.generated.library_access import LibraryAccess
from tests.toy import (
    ADA,
    BOB,
    MODULES,
    ROLES,
    TOY_SCHEMA,
    caller,
    generated_models,
    library_slots,
    toy_mapper,
    toy_rules,
)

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


def built_with_a_book_path(
    rp_path: str, policy: IriPolicy | None, *, supplied: bool, iri_type: str | None = None
) -> Tenancy:
    """A ``Tenancy`` built directly, over the toy schema with the books served at ``rp_path``."""
    settings = SETTINGS.model_copy(update={"iri_policy": policy})
    view = load_schema(TOY_SCHEMA)
    view.get_class("Book").annotations["rp_path"].value = rp_path
    if iri_type:
        view.get_class("Book").annotations["rp_iri_type"] = Annotation("rp_iri_type", iri_type)
    view.set_modified()
    return Tenancy(
        FakeStore(),
        FakeFileStore(),
        settings,
        mapper=Mapper(view, generated_models(*MODULES)),
        root_class=Library,
        access_class=LibraryAccess,
        rules=toy_rules(),
        iris=Iris(settings) if supplied else None,
    )


@pytest.mark.spec("rp-iri-policy", "The comment activity graph is named from the provenance graph")
@pytest.mark.parametrize("supplied", [False, True], ids=["own-iris", "supplied-iris"])
@pytest.mark.parametrize("iri_type", [None, "comments"], ids=["own-type", "type-is-the-word"])
def test_a_tenancy_refuses_a_root_whose_iri_is_the_comment_activity_graph(supplied, iri_type):
    short = IriPolicy(object_id=IdSpec(kind=IdKind.RANDOM, length=8))
    with pytest.raises(InvalidIri, match="comment activity graph"):
        built_with_a_book_path("provenance", short, supplied=supplied, iri_type=iri_type)


@pytest.mark.spec("rp-iri-policy", "The comment activity graph is named from the provenance graph")
def test_a_tenancy_is_built_when_no_id_reads_as_the_suffix_word():
    assert built_with_a_book_path("provenance", None, supplied=False), "the default ids"


@pytest.mark.spec(
    "rp-iri-policy",
    "The activity template is checked",
    "a tenancy built without the service kit",
)
@pytest.mark.parametrize("supplied", [False, True], ids=["own-iris", "supplied-iris"])
def test_a_tenancy_refuses_a_root_minted_inside_the_activity_template(supplied):
    policy = IriPolicy(activity_template="{tenant}/activity/{id}")
    with pytest.raises(InvalidIri, match=r"IRIs of 'book' fall inside the activity_template"):
        built_with_a_book_path("activity", policy, supplied=supplied)


@pytest.mark.spec("rp-iri-policy", "The activity template is checked")
@pytest.mark.parametrize(
    ("rp_path", "policy"),
    [
        pytest.param(
            "books", IriPolicy(activity_template="{tenant}/activity/{id}"), id="another-segment"
        ),
        pytest.param(
            "activity",
            IriPolicy(
                activity_template="{tenant}/activity/{id}",
                object_id=IdSpec(kind=IdKind.RANDOM, length=13),
            ),
            id="random-ids-never-read-as-a-uuid",
        ),
        pytest.param("activity", None, id="default-template"),
    ],
)
def test_a_tenancy_is_built_when_no_root_reads_as_an_activity(rp_path, policy):
    assert built_with_a_book_path(rp_path, policy, supplied=False), "a valid policy still starts"


@pytest.mark.spec(
    "rp-iri-policy",
    "The activity template is checked",
    "a tenancy whose tenants can store the root",
)
@pytest.mark.parametrize("supplied", [False, True], ids=["own-iris", "supplied-iris"])
@pytest.mark.parametrize(
    ("rp_path", "template"),
    [
        pytest.param("books", "{tenant}/{id}", id="flat-under-the-tenant"),
        pytest.param("books", "{base}{tenant_id}/activity/{id}", id="written-with-the-tenant-id"),
        # the application's books would be its activities; a tenant's are under projects/, apart
        pytest.param("activity", "{base}{tenant_id}/activity/{id}", id="application-only"),
    ],
)
async def test_a_tenancy_whose_tenants_can_store_the_root_starts(rp_path, template, supplied):
    policy = IriPolicy(activity_template=template)
    tenancy = built_with_a_book_path(rp_path, policy, supplied=supplied)
    await tenancy.ensure_system_database()
    tenant = (await tenancy.create("Ghent", library_slots(), CREATOR)).id
    iris = Iris(SETTINGS.model_copy(update={"iri_policy": policy}))
    book = str(iris.mint_aggregate(tenant, "book", rp_path))
    title = (URIRef(book), URIRef("https://schema.org/name"), Literal("Dune"))

    async with tenancy.tenant_session(tenant, CREATOR) as session:
        await session.add_graph(book, [title])
    async with tenancy.tenant_session(tenant, CREATOR) as session:
        graph, _, _ = await session.get_graph(book)
    assert title in graph, "the committed book reads back"


@pytest.mark.spec("rp-iri-policy", "The activity template is checked")
async def test_a_root_that_collides_only_for_tenants_is_refused_at_use():
    policy = IriPolicy(
        tenant_template="{base}t/{tenant_id}", activity_template="{base}t/{tenant_id}/activity/{id}"
    )
    tenancy = built_with_a_book_path("activity", policy, supplied=False)
    await tenancy.ensure_system_database()
    tenant = (await tenancy.create("Ghent", library_slots(), CREATOR)).id
    iris = Iris(SETTINGS.model_copy(update={"iri_policy": policy}))
    book = str(iris.mint_aggregate(tenant, "book", "activity"))

    async with tenancy.tenant_session(tenant, CREATOR) as session:
        with pytest.raises(InvalidIri, match="is not an aggregate IRI of the tenant"):
            await session.add_graph(book, [])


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
