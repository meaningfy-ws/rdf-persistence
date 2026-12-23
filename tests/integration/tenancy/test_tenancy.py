"""Tenancy against a real Fuseki and the parametrised file store: create then delete, a grant is ODRL."""

import pytest
from rdflib import RDF, Literal, URIRef
from rdflib.namespace import Namespace

from rdf_persistence.core.domain.exceptions import Conflict, NotFound
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.services.iris import (
    DEFAULT_IRIS,
    Iris,
)
from rdf_persistence.persistence.services.session_open import open_session
from tests.integration.tenancy.file_stores import FAKE_FILES_ONLY
from tests.toy import ADA, library_slots

pytestmark = pytest.mark.spec("rp-metamodel", "Access is modelled with an ODRL subset")

ODRL = Namespace("http://www.w3.org/ns/odrl/2/")
RP = Namespace("https://meaningfy.ws/ns/rdf-persistence#")
CREATOR = Principal(id=ADA)


async def access_graph(store, settings, tenant: str):
    async with open_session(
        store, database=f"{settings.prefix}-system", tenant_iri=tenant, principal=CREATOR
    ) as session:
        graph, _, _ = await session.get_graph(str(DEFAULT_IRIS.access(tenant)))
    return graph


@pytest.mark.spec("rp-tenancy", "Each tenant has its own database", "create then delete")
async def test_create_then_delete_leaves_no_database_no_bucket_and_no_record(
    tenancy, store, files, settings
):
    summary = await tenancy.create("Ghent", library_slots(), CREATOR)
    name = Iris(settings).resource_name(summary.id)
    assert name in await store.list_datasets(), "the database exists after create"
    assert await files.list_buckets(name) == [name], "the bucket exists after create"
    assert [t.id for t in await tenancy.records.tenants()] == [summary.id], (
        "the record exists after create"
    )
    _, version = await tenancy.records.get(summary.id)
    await tenancy.delete(summary.id, version)
    assert name not in await store.list_datasets(), "database"
    assert await files.list_buckets(name) == [], "bucket"
    assert await tenancy.records.tenants() == [], "access record"
    with pytest.raises(NotFound):
        await tenancy.records.get(summary.id)


@pytest.mark.spec("rp-tenancy", "Each tenant has its own database", confidence="medium")
async def test_a_label_the_record_refuses_creates_no_database_and_no_bucket(
    tenancy, store, files, settings
):
    with pytest.raises(ValueError, match="label"):
        await tenancy.create("x" * 201, library_slots(), CREATOR)
    prefix = f"{settings.prefix}-t-"
    assert [n for n in await store.list_datasets() if n.startswith(prefix)] == [], "databases"
    assert await files.list_buckets(prefix) == [], "buckets"


@pytest.mark.spec("rp-tenancy", "The start-up sweep finishes interrupted work", confidence="medium")
async def test_finish_deletion_leaves_an_active_tenant_whole(tenancy, store, files, settings):
    summary = await tenancy.create("Ghent", library_slots(), CREATOR)
    name = Iris(settings).resource_name(summary.id)
    with pytest.raises(Conflict):
        await tenancy.finish_deletion(summary.id)
    assert name in await store.list_datasets(), "database"
    assert await files.list_buckets(name) == [name], "bucket"


@pytest.mark.spec("rp-metamodel", "Access is modelled with an ODRL subset", "a grant is ODRL")
@FAKE_FILES_ONLY
async def test_a_grant_is_an_odrl_permission_of_the_creator_on_the_tenant(tenancy, store, settings):
    summary = await tenancy.create("Ghent", library_slots(), CREATOR)
    graph = await access_graph(store, settings, summary.id)
    permissions = list(graph.subjects(RDF.type, ODRL.Permission))
    assert len(permissions) == 1, "one permission, the creator's"
    assert set(graph.predicate_objects(permissions[0])) == {
        (RDF.type, ODRL.Permission),
        (ODRL.assignee, URIRef(ADA)),
        (ODRL.target, URIRef(summary.id)),
        (RP.role, Literal("librarian")),
    }, "an odrl:Permission with the principal, the tenant and the role"


@FAKE_FILES_ONLY
async def test_the_access_record_owns_the_grant(tenancy, store, settings):
    summary = await tenancy.create("Ghent", library_slots(), CREATOR)
    graph = await access_graph(store, settings, summary.id)
    permission = next(graph.subjects(RDF.type, ODRL.Permission))
    assert (URIRef(DEFAULT_IRIS.access(summary.id)), RP.grant, permission) in graph, (
        "the access record holds the grant"
    )


ASK_CITY = "ASK { GRAPH ?g { ?s <http://schema.org/addressLocality> '%s' } }"


@pytest.mark.spec("rp-tenancy", "Each tenant has its own database")
@FAKE_FILES_ONLY
async def test_a_tenant_database_holds_only_its_own_root_object(tenancy, store, settings):
    ghent = await tenancy.create("Ghent", library_slots("Ghent"), CREATOR)
    await tenancy.create("Bruges", library_slots("Bruges"), CREATOR)
    name = Iris(settings).resource_name(ghent.id)
    held = [
        bool((await store.query(name, ASK_CITY % city)).askAnswer) for city in ("Ghent", "Bruges")
    ]
    assert held == [True, False], "Ghent's database has Ghent and not Bruges"
