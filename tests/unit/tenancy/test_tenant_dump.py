"""Dump and restore of a tenant over the fakes (tenant-dump-restore PD-3, PD-5, PD-6, PD-7; TC-10 to TC-27).

The world is the sweep test's tenant ``T`` (Ghent) with a book ``B``, a graph ``g`` loaded for ``B``, a graph
``r`` loaded for the root, and a scan ``S`` with one blob. Every test names its TC id.
"""

import copy
import gzip
import io
import logging
import random
import tarfile
import threading
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID

import anyio.to_thread
import pytest
from rdflib import Dataset, URIRef
from rdflib.namespace import SKOS

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import GrantSet
from rdf_persistence.access.domain.generated.rp_tenancy import TenantState
from rdf_persistence.core.domain.exceptions import (
    Conflict,
    InvalidBody,
    NotFound,
    PersistenceError,
    StoreNotWired,
    StoreUnavailable,
)
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.domain.layout import comment_activities
from rdf_persistence.iris.services.generated.rp_iris_services import (
    IdKind,
    IdSpec,
    IriPolicy,
    ServiceSettings,
)
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.migrations.services.generated.rp_migrations_services import MigrationStep
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.session_scope import utc_now
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.served_structure import iri_types
from rdf_persistence.tenancy.services import tenant_archive as tenant_archive_module
from rdf_persistence.tenancy.services import tenant_restore as tenant_restore_module
from rdf_persistence.tenancy.services.application_database import ApplicationDatabase
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import TenantDump
from rdf_persistence.tenancy.services.sweep import sweep
from rdf_persistence.tenancy.services.tenancy import Tenancy
from rdf_persistence.tenancy.services.tenant_dump import dump, restore
from rdf_persistence.testkit import FakeStore, assert_isomorphic
from tests.dump_helpers import (
    BASE_STAMPS,
    BLOB_BYTES,
    CITY,
    END,
    GRAPHS,
    LIBRARY_SCHEMA,
    MANIFEST,
    MAX_BYTES,
    OLD_CITY,
    OWNER,
    RESTORER,
    RUNNING,
    STAMPS,
    STAMPS_GRAPH,
    TOOLKIT_SCHEMA,
    TOOLKIT_VERSION,
    TOY_CHAINS,
    VIEW,
    dumped,
    edited,
    iris_of,
    make_world,
    manifest_of,
    moved,
    pack,
    populated,
    read_book,
    refused,
    restored,
    stamp_line,
    stamps_held,
    state_of,
    token_of,
    unpack,
    with_stamps,
)
from tests.fixtures.library.domain.generated.books import Book
from tests.fixtures.library.domain.generated.library import Library
from tests.fixtures.library.domain.generated.library_access import LibraryAccess
from tests.logs import attributes, records_of
from tests.migration_helpers import chain_of, migration
from tests.tenancy_world import BOOK_TYPE, FLAT
from tests.toy import ADA, BOB, SETTINGS, ShelveBooks, dune, role, template, toy_mapper, toy_rules

pytestmark = pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust")

FLAT_SETTINGS = ServiceSettings(
    base="https://example.org/",
    prefix="lib",
    tenant_segment="projects",
    creator_role="librarian",
    roles_claim="roles",
    deployment="k3f9a2x",
    iri_policy=IriPolicy(
        tenant_template="{base}library/{tenant_id}",
        aggregate_template=FLAT,
        part_template=FLAT,
        loaded_graph_template=FLAT,
        tenant_id=IdSpec(kind=IdKind.RANDOM, length=7),
        object_id=IdSpec(kind=IdKind.RANDOM, length=12),
    ),
)


async def _no_blobs() -> AsyncIterator[tuple[str, bytes]]:
    """An empty async iterable of blobs, what ``Tenancy.restore`` reads."""
    for _ in ():
        yield "", b""


@pytest.fixture
async def world() -> SimpleNamespace:
    return await populated(await make_world(iris_of(SETTINGS), SETTINGS))


# -- schema-migrations TC-34, TC-35: the stamps travel with a dump -------------------------------


@pytest.mark.spec(
    "rp-schema-migrations", "A dump carries the version of its data and a restore migrates it"
)
async def test_tc34_a_stamped_tenant_dumps_and_restores_at_the_same_version(chains):
    world = await populated(await make_world(iris_of(SETTINGS), SETTINGS, stamps=STAMPS))
    assert await stamps_held(world, world.tenant) == dict(STAMPS), "create stamped the tenant"
    summary = await restored(world, await dumped(world, view=RUNNING), view=RUNNING, chains=chains)
    assert await stamps_held(world, summary.id) == dict(STAMPS), (
        "the restored tenant holds the stamps"
    )


@pytest.mark.spec(
    "rp-schema-migrations", "Each database records the schema version its data follows"
)
async def test_tc35_a_tenant_set_aside_can_still_be_dumped(world):
    world.tenancy.set_aside([world.tenant])
    assert await dumped(world), "the dump is made"


@pytest.mark.spec(
    "rp-tenancy",
    "A tenant's dump, restore and move carry its comment activity graph",
    "a dump and a restore",
)
async def test_a_dump_holds_the_comment_activity_graph(world):
    graph = comment_activities(world.iris.provenance(world.tenant))
    statement = f"<urn:uuid:a> <{v.ENTITY}> <{world.book}>"
    await world.store.update(world.database, f"INSERT DATA {{ GRAPH <{graph}> {{ {statement} }} }}")
    held = dict(unpack(await dumped(world)))[GRAPHS].decode()
    assert f"{statement} <{graph}> ." in held, "the statement is dumped in its graph"


# -- schema-migrations PD-24.1: a restore takes exactly the stamps the service runs --------------------


@pytest.mark.spec(
    "rp-schema-migrations", "A dump carries the version of its data and a restore migrates it"
)
async def test_a_dump_with_the_stamps_the_service_runs_is_restored_with_exactly_them(
    stamped, chains
):
    data = with_stamps(
        await dumped(stamped, view=RUNNING),
        stamp_line(TOOLKIT_SCHEMA, TOOLKIT_VERSION),
        stamp_line(LIBRARY_SCHEMA, "2"),
    )
    summary = await restored(stamped, data, view=RUNNING, chains=chains)
    assert await stamps_held(stamped, summary.id) == dict(STAMPS), "the restored tenant holds them"


@pytest.mark.spec(
    "rp-schema-migrations",
    "A dump carries the version of its data and a restore migrates it",
    "a dump whose manifest disagrees with its stamp",
    confidence="medium",
)
@pytest.mark.parametrize(
    ("statements", "named"),
    [
        ([("TOOLKIT", TOOLKIT_VERSION)], [LIBRARY_SCHEMA, "missing"]),
        ([("TOOLKIT", TOOLKIT_VERSION), ("LIBRARY", "1")], ["'1'", "'2'"]),
        ([("TOOLKIT", TOOLKIT_VERSION), ("LIBRARY", "2"), ("LIBRARY", "3")], ["'3'", "'2'"]),
        (
            [("TOOLKIT", TOOLKIT_VERSION), ("LIBRARY", "2"), ("urn:schema:other", "1")],
            ["urn:schema:other"],
        ),
        (
            [("TOOLKIT", TOOLKIT_VERSION), ("LIBRARY", "2"), ("LIBRARY", "x", "urn:p")],
            ["urn:p", "not a stamp"],
        ),
    ],
    ids=[
        "a stamp missing",
        "another version",
        "a doubled stamp",
        "a foreign schema",
        "not a stamp",
    ],
)
async def test_a_dump_whose_stamps_graph_differs_is_refused_before_anything_is_created(
    stamped, chains, statements, named
):
    ids = {"TOOLKIT": TOOLKIT_SCHEMA, "LIBRARY": LIBRARY_SCHEMA}
    lines = [stamp_line(ids.get(schema, schema), *rest) for schema, *rest in statements]
    data = with_stamps(await dumped(stamped, view=RUNNING), *lines)
    reason = await refused(stamped, data, view=RUNNING, chains=chains)
    for text in named:
        assert text in reason, f"the reason names {text}"


def stamp_graph_with(tenancy_data: bytes, library_stamp: str) -> Dataset:
    """The quads of a dump of the toy tenant, its library stamp replaced by the N-Quads text ``library_stamp``."""
    data = with_stamps(tenancy_data, stamp_line(TOOLKIT_SCHEMA, TOOLKIT_VERSION), library_stamp)
    parsed = Dataset()
    parsed.parse(data=dict(unpack(data))[GRAPHS], format="nquads")
    return parsed


@pytest.mark.parametrize(
    "literal",
    [
        '"1"@en',
        '"1"^^<http://www.w3.org/2001/XMLSchema#string>',
        '"1"^^<http://www.w3.org/2001/XMLSchema#integer>',
    ],
    ids=["a language tag", "xsd:string", "another datatype"],
)
async def test_tenancy_restore_refuses_a_stamp_that_is_not_a_plain_literal(world, literal):
    """PD-25.1: the runner's guard is a plain literal, so a tagged or typed stamp could never match it again."""
    line = f"<{LIBRARY_SCHEMA}> <{v.DATA_SCHEMA_VERSION}> {literal} <{STAMPS_GRAPH}> .\n"
    parsed = stamp_graph_with(await dumped(world), line)
    before = await state_of(world)
    with pytest.raises(InvalidBody, match="not a stamp"):
        await world.tenancy.restore(
            parsed, world.iris.tenant_id_of(world.tenant), _no_blobs(), RESTORER
        )
    assert await state_of(world) == before, "checked before any create"


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust", confidence="medium")
async def test_a_tenancy_that_configures_no_stamp_refuses_a_dump_that_has_one(world):
    plain = Tenancy(
        world.store, world.files, SETTINGS, mapper=toy_mapper(), root_class=Library,
        access_class=LibraryAccess, rules=toy_rules(), iris=world.iris,
    )  # fmt: skip
    parsed = stamp_graph_with(await dumped(world), stamp_line(LIBRARY_SCHEMA, "1"))
    with pytest.raises(InvalidBody, match=LIBRARY_SCHEMA):
        await plain.restore(parsed, world.iris.tenant_id_of(world.tenant), _no_blobs(), RESTORER)


@pytest.mark.spec(
    "rp-schema-migrations", "A dump carries the version of its data and a restore migrates it"
)
async def test_a_tenant_with_no_stamp_dumps_with_no_version_and_that_dump_is_refused_on_restore():
    """PD-25.7: an unstamped database follows the first version (PD-10), but a dump does not guess it (PD-15)."""
    unstamped = await populated(await make_world(iris_of(SETTINGS), SETTINGS, stamps=()))
    data = await dumped(unstamped)
    assert manifest_of(data).schema_version is None, "no stamp, no version: not the running one"
    reason = await refused(unstamped, data)
    assert "None" in reason, "the reason names the missing version"
    assert "'1'" in reason, "and the versions the chain has"


@pytest.mark.spec(
    "rp-schema-migrations",
    "A dump carries the version of its data and a restore migrates it",
    "a dump whose manifest disagrees with its stamp",
)
async def test_a_manifest_version_that_is_not_the_dumps_own_stamp_is_refused_naming_both(
    stamped, chains
):
    def older(payload: bytes) -> bytes:
        found = TenantDump.model_validate_json(payload)
        return found.model_copy(update={"schema_version": "1"}).model_dump_json().encode()

    data = edited(await dumped(stamped, view=RUNNING), MANIFEST, older)
    reason = await refused(stamped, data, view=RUNNING, chains=chains)
    assert "'1'" in reason, "the manifest's version is named"
    assert "'2'" in reason, "the stamp's version is named"


# -- schema-migrations TC-50 to TC-53: a dump carries its version, a restore migrates an older one ------


@pytest.mark.spec(
    "rp-schema-migrations", "A dump carries the version of its data and a restore migrates it"
)
async def test_tc50_a_dump_carries_the_version_its_data_follows(aged):
    manifest = manifest_of(await dumped(aged, view=RUNNING))
    assert manifest.schema_version == "1", "the tenant's stamp, not the version the service runs"


@pytest.mark.spec(
    "rp-schema-migrations",
    "A dump carries the version of its data and a restore migrates it",
    "restoring an older dump",
)
async def test_tc51_an_older_dump_is_migrated_and_restored_at_the_running_version(aged, chains):
    data = await dumped(aged, view=RUNNING)
    summary = await restored(aged, data, tenancy=aged.running, view=RUNNING, chains=chains)
    assert await stamps_held(aged, summary.id) == dict(STAMPS), "the new tenant is at version 2"
    book = await read_book(aged, summary.id, moved(aged, aged.book, summary.id))
    assert book.description == "A planet.", "the book's description is in its current shape"
    async with aged.tenancy.tenant_session(summary.id, RESTORER) as opened:
        root = await UnitOfWork(opened, toy_mapper()).get(Library, summary.id)
    assert root.city == "Ghent", "the root is vetted and stored in its current shape"
    assert summary.label == "Ghent", "the tenant's label is the root's"


@pytest.mark.spec(
    "rp-schema-migrations", "A dump carries the version of its data and a restore migrates it"
)
async def test_tc51_the_restored_graphs_get_new_version_tokens(aged, chains):
    data = await dumped(aged, view=RUNNING)
    summary = await restored(aged, data, tenancy=aged.running, view=RUNNING, chains=chains)
    new_book = moved(aged, aged.book, summary.id)
    before = await token_of(aged, aged.tenant, aged.book, OWNER)
    assert await token_of(aged, summary.id, new_book, RESTORER) != before, (
        "a migration with steps renews every token"
    )


@pytest.mark.spec(
    "rp-schema-migrations",
    "A dump carries the version of its data and a restore migrates it",
    confidence="medium",
)
async def test_a_dump_at_the_running_version_restores_exactly_as_before(stamped, chains):
    data = await dumped(stamped, view=RUNNING)
    assert manifest_of(data).schema_version == "2", "the tenant is at the running version"
    summary = await restored(stamped, data, view=RUNNING, chains=chains)
    new_book = moved(stamped, stamped.book, summary.id)
    before = await token_of(stamped, stamped.tenant, stamped.book, OWNER)
    assert await token_of(stamped, summary.id, new_book, RESTORER) == before, (
        "no update was applied: the token is the dumped one"
    )


@pytest.mark.spec(
    "rp-schema-migrations",
    "A dump carries the version of its data and a restore migrates it",
    "a dump from an unknown version",
)
@pytest.mark.parametrize(
    ("version", "named"),
    [(None, "None"), ("9", "'9'")],
    ids=["no version", "a version the chain does not have"],
)
async def test_tc52_a_manifest_with_no_version_or_an_unknown_one_is_refused(
    aged, chains, version, named
):
    def change(payload: bytes) -> bytes:
        found = TenantDump.model_validate_json(payload)
        return found.model_copy(update={"schema_version": version}).model_dump_json().encode()

    data = edited(await dumped(aged, view=RUNNING), MANIFEST, change)
    reason = await refused(aged, data, tenancy=aged.running, view=RUNNING, chains=chains)
    assert named in reason, "the reason names the version the dump carries"
    assert "'1', '2'" in reason, "the reason names the chain's versions"


async def test_tc52_a_manifest_of_another_schema_is_refused(aged, chains):
    other = copy.deepcopy(RUNNING)
    other.schema.id = "https://example.org/other-schema"
    data = await dumped(aged, view=other)
    reason = await refused(aged, data, tenancy=aged.running, view=RUNNING, chains=chains)
    assert "https://example.org/other-schema" in reason, "the reason names the dump's schema"


@pytest.mark.parametrize(
    ("statements", "named"),
    [
        ([], ["missing"]),
        ([(TOOLKIT_SCHEMA, "9"), (LIBRARY_SCHEMA, "1")], [TOOLKIT_SCHEMA, "'9'"]),
    ],
    ids=["no stamps graph", "a toolkit stamp the chain does not know"],
)
async def test_tc52_a_dump_whose_stamps_are_not_versions_of_the_chains_is_refused(
    aged, chains, statements, named
):
    lines = [stamp_line(schema, version) for schema, version in statements]
    data = with_stamps(await dumped(aged, view=RUNNING), *lines)
    reason = await refused(aged, data, tenancy=aged.running, view=RUNNING, chains=chains)
    for text in named:
        assert text in reason, f"the reason names {text}"


@pytest.mark.spec(
    "rp-schema-migrations", "A dump carries the version of its data and a restore migrates it"
)
async def test_tc53_a_migration_that_fails_on_the_dump_is_refused_and_creates_nothing(
    aged, tmp_path
):
    failing = MigrationStep(
        title="a pattern rdflib cannot run",
        where_pattern=f'?s <{OLD_CITY}> ?o . FILTER(REGEX(?o, "["))',
        delete_pattern=f"?s <{OLD_CITY}> ?o .",
        insert_pattern=f"?s <{CITY}> ?o .",
    )
    bad = [
        (TOOLKIT_SCHEMA, chain_of(tmp_path / "rp", TOOLKIT_SCHEMA, current=TOOLKIT_VERSION)),
        (
            LIBRARY_SCHEMA,
            chain_of(
                tmp_path / "lib",
                LIBRARY_SCHEMA,
                migration(LIBRARY_SCHEMA, "1", "2", failing),
                current="2",
            ),
        ),
    ]
    data = await dumped(aged, view=RUNNING)
    reason = await refused(aged, data, tenancy=aged.running, view=RUNNING, chains=bad)
    assert f"1__2 of {LIBRARY_SCHEMA}" in reason, "the reason names the migration"


# -- TC-10, TC-13: a restored tenant answers like the original -----------------------------------


async def assert_answers_like_the_original(world: SimpleNamespace, summary) -> None:
    new = summary.id
    assert new != world.tenant, "a new tenant"
    assert summary.label == "Ghent", "the original's label"
    original = await read_book(world, world.tenant, world.book, Principal(id=ADA))
    restored_book = await read_book(world, new, moved(world, world.book, new))
    assert restored_book.id == moved(world, world.book, new), (
        "an IRI that carries the new tenant id"
    )
    assert restored_book.model_dump(exclude={"id", "chapters"}) == original.model_dump(
        exclude={"id", "chapters"}
    ), "the same slot values"
    assert [c.number for c in restored_book.chapters] == [c.number for c in original.chapters], (
        "the same parts"
    )
    book_new = moved(world, world.book, new)
    async with world.tenancy.tenant_session(new, RESTORER) as opened, world.session() as old:
        for owner, load in ((world.book, world.g), (world.tenant, world.r)):
            owner_new = moved(world, owner, new)
            assert await opened.loaded_graphs(owner_new) == [
                URIRef(moved(world, str(load), new))
            ], "the same load, under the new id"
            copied = await opened.loaded_graph(owner_new, moved(world, str(load), new))
            assert_isomorphic(copied, await old.loaded_graph(owner, str(load)))
    assert book_new == restored_book.id, "the book is where the rewrite put it"
    record, _ = await world.tenancy.records.get(new)
    assert await world.files.get(record.database_name, "k1") == BLOB_BYTES, "the blob byte for byte"


@pytest.mark.spec(
    "rp-tenancy",
    "A tenant can be dumped and restored into a new tenant",
    "a restored tenant answers like the original",
)
async def test_tc10_a_restored_tenant_answers_like_the_original(world):
    summary = await restored(world, await dumped(world))
    await assert_answers_like_the_original(world, summary)


@pytest.mark.spec(
    "rp-tenancy", "A tenant can be dumped and restored into a new tenant", "a flat IRI policy"
)
async def test_tc13_a_restored_tenant_answers_like_the_original_under_the_flat_policy():
    flat = await populated(await make_world(iris_of(FLAT_SETTINGS), FLAT_SETTINGS))
    summary = await restored(flat, await dumped(flat))
    await assert_answers_like_the_original(flat, summary)


@pytest.mark.spec(
    "rp-tenancy", "A tenant can be dumped and restored into a new tenant", "a flat IRI policy"
)
async def test_tc13_the_flat_policy_accepts_the_restored_aggregate_and_loaded_graphs():
    flat = await populated(await make_world(iris_of(FLAT_SETTINGS), FLAT_SETTINGS))
    new = (await restored(flat, await dumped(flat))).id
    assert flat.iris.is_aggregate(new, moved(flat, flat.book, new)), "the book is an aggregate"
    for load in (flat.g, flat.r):
        assert flat.iris.is_loaded_graph(new, moved(flat, str(load), new)), (
            f"{load} is a loaded graph of the new tenant"
        )


@pytest.mark.spec(
    "rp-tenancy",
    "A tenant can be dumped and restored into a new tenant",
    "the restored tenant accepts writes",
)
async def test_tc11_the_restored_tenant_accepts_a_replace_and_the_original_is_unchanged(world):
    new = (await restored(world, await dumped(world))).id
    iri = moved(world, world.book, new)
    async with world.tenancy.tenant_session(new, RESTORER) as opened:
        work = UnitOfWork(opened, toy_mapper())
        book = await work.get(Book, iri)
        book.label = "Dune Messiah"
        work.add(book)
        await work.commit()
    assert (await read_book(world, new, iri)).label == "Dune Messiah", (
        "the restored tenant holds the replaced label"
    )
    assert (await read_book(world, world.tenant, world.book, Principal(id=ADA))).label == "Dune", (
        "the original tenant is unchanged"
    )


@pytest.mark.spec(
    "rp-tenancy",
    "A tenant can be dumped and restored into a new tenant",
    "only the restorer is granted",
)
async def test_tc12_only_the_restorer_is_granted_the_creator_role(world):
    _, version = await world.tenancy.records.get(world.tenant)
    grants = GrantSet(
        grants=[role("librarian", world.tenant, who) for who in (ADA, "urn:x:c", "urn:x:d")]
    )
    await world.tenancy.records.set_grants(world.tenant, grants, version, Principal(id=ADA))
    new = (await restored(world, await dumped(world))).id
    record, _ = await world.tenancy.records.get(new)
    assert [(g.assignee, g.role, g.target) for g in record.grants] == [(BOB, "librarian", new)], (
        "the restorer alone"
    )
    assert record.state == TenantState.ACTIVE, "active"
    assert not record.prohibitions, "no prohibition"


@pytest.mark.spec(
    "rp-tenancy",
    "A tenant can be dumped and restored into a new tenant",
    "literals are kept as they are",
)
async def test_tc14_a_literal_holding_the_source_tenants_iri_is_kept():
    world = await make_world(iris_of(SETTINGS), SETTINGS)
    await populated(world, title=world.tenant)
    new = (await restored(world, await dumped(world))).id
    book = await read_book(world, new, moved(world, world.book, new))
    assert book.label == world.tenant, "the literal is the source tenant's IRI, not the new one"


ACTIVITY_SETTINGS = SETTINGS.model_copy(
    update={"iri_policy": IriPolicy(activity_template="{tenant}/activity/{id}")}
)
SERVED_UUID = "5c0f5f4a-8d0a-4c1e-9d55-0e5bb1b6c003"
ACTIVITIES_OF = (
    "SELECT ?a ?part WHERE {{ GRAPH <{graph}> {{ ?a a <{activity}> . "
    "OPTIONAL {{ ?a ?link ?part . ?part <{part_activity}> ?a }} }} }}"
)


@pytest.mark.spec(
    "rp-iri-policy",
    "Activities follow the activity template",
    "a restored tenant keeps its activities",
)
async def test_a_restored_tenant_under_an_activity_template_owns_its_activities():
    world = await populated(await make_world(iris_of(ACTIVITY_SETTINGS), ACTIVITY_SETTINGS))
    served = toy_mapper().served(ShelveBooks(id=f"urn:uuid:{SERVED_UUID}", shelf_note="top"))
    second = str(world.iris.mint_aggregate(world.tenant, BOOK_TYPE, "books"))
    async with world.session() as opened, opened.transaction(served=served) as transaction:
        await transaction.add_graph(second, toy_mapper().to_triples(dune(second)))

    async def activity_iris(tenant: str) -> tuple[set[str], set[str]]:
        record, _ = await world.tenancy.records.get(tenant)
        text = ACTIVITIES_OF.format(
            graph=world.iris.provenance(tenant),
            activity=v.ACTIVITY,
            part_activity=v.PART_ACTIVITY,
        )
        rows = list(await world.store.query(record.database_name, text))  # type: ignore[arg-type]
        return {str(r.a) for r in rows}, {str(r.a) for r in rows if r.part is not None}

    before, _ = await activity_iris(world.tenant)
    assert len(before) >= 2, "a served command's activity and one without a command"
    assert f"{world.tenant}/activity/{SERVED_UUID}" in before, "the served one is placed"

    new = (await restored(world, await dumped(world))).id

    after, with_parts = await activity_iris(new)
    uuids = {a.rsplit("/", 1)[1] for a in before}
    assert after == {f"{new}/activity/{u}" for u in uuids}, (
        "each activity is the new tenant's, same UUID"
    )
    assert not [a for a in after if a.startswith(world.tenant)], "none stays under the old tenant"
    assert with_parts == after, "every generation names the moved activity"


# -- TC-15, TC-16: what a dump needs ----------------------------------------------------------------


@pytest.mark.spec("rp-tenancy", "Dumping a tenant needs it active", "a tenant being deleted")
async def test_tc15_a_tenant_being_deleted_is_a_conflict_and_writes_nothing(world):
    world.files.on("delete_bucket", StoreUnavailable("the object store is down"))
    _, version = await world.tenancy.records.get(world.tenant)
    with pytest.raises(StoreUnavailable):
        await world.tenancy.delete(world.tenant, version)
    out = io.BytesIO()
    with pytest.raises(Conflict):
        await dump(world.tenancy, world.store, world.files, world.iris, VIEW, world.tenant, out)
    assert out.getvalue() == b"", "nothing written"


@pytest.mark.spec("rp-tenancy", "Dumping a tenant needs it active")
async def test_tc15_an_unknown_tenant_is_not_found_and_writes_nothing(world):
    out = io.BytesIO()
    unknown = str(world.iris.mint_tenant())
    with pytest.raises(NotFound):
        await dump(world.tenancy, world.store, world.files, world.iris, VIEW, unknown, out)
    assert out.getvalue() == b"", "nothing written"


@pytest.mark.spec(
    "rp-tenancy", "A tenant can be dumped and restored into a new tenant", confidence="medium"
)
async def test_tc16_a_blob_gone_before_its_read_is_skipped_and_logged(world, caplog):
    await world.files.put(world.database, "k2", b"second")
    world.files.on("get", NotFound("deleted meanwhile"))  # the first read, of k1
    with caplog.at_level(logging.WARNING, logger="rdf_persistence.tenancy.services.tenant_dump"):
        data = await dumped(world)
    assert [n for n, _ in unpack(data)] == [MANIFEST, GRAPHS, "blobs/k2", END], (
        "k1 is not in the dump"
    )
    [gone] = records_of(caplog, "dump-blob-gone")
    assert [r for r in caplog.records if r is not gone] == [], "only the missing blob is logged"
    assert attributes(gone)["rp.resource"] == "k1", "the missing blob is logged and skipped"


@pytest.mark.spec("rp-tenancy", "A tenant can be dumped and restored into a new tenant")
async def test_a_dump_holds_the_manifest_the_graphs_the_blobs_and_the_end_marker_in_that_order(
    world,
):
    data = await dumped(world)
    assert [n for n, _ in unpack(data)] == [MANIFEST, GRAPHS, "blobs/k1", END], "the member order"
    assert dict(unpack(data))[END] == b"", "the end marker is empty"


class _Sink:
    """A dump's ``out``: records the thread of each write and how many writes overlap, and can fail or wait."""

    def __init__(self, *, fail_on: int | None = None, hold_first: bool = False) -> None:
        self.data = bytearray()
        self.threads: list[int] = []
        self.calls = 0
        self.running = 0
        self.most_running = 0
        self.fail_on = fail_on
        self.entered = threading.Event()
        self.release = threading.Event()
        self.hold_first = hold_first
        self.after_release = 0

    def write(self, chunk: bytes) -> int:
        self.calls += 1
        self.threads.append(threading.get_ident())
        self.running += 1
        self.most_running = max(self.most_running, self.running)
        try:
            if (
                self.fail_on == self.calls
            ):  # the tar keeps the refused bytes and writes them again at close
                raise OSError("the sink is full")
            self.data += chunk
            if self.hold_first and self.calls == 1:
                self.entered.set()
                assert self.release.wait(10), "the test releases the first write"
            elif self.hold_first and self.release.is_set():
                self.after_release += 1
            return len(chunk)
        finally:
            self.running -= 1


async def _dumped_to(world: SimpleNamespace, sink: _Sink) -> None:
    await dump(
        world.tenancy, world.store, world.files, world.iris, VIEW, world.tenant, sink, clock=utc_now
    )  # type: ignore[arg-type]


async def _with_big_blob(world: SimpleNamespace) -> None:
    """A blob that does not compress, so the tar's buffer fills and the sink is written before the end."""
    await world.files.put(world.database, "k2", random.Random(7).randbytes(60_000))


@pytest.mark.spec(
    "rp-tenancy",
    "Dump and restore keep the service answering",
    "the archive is written off the event loop",
)
async def test_tc14a_no_write_happens_on_the_event_loops_thread_and_the_archive_restores(world):
    await _with_big_blob(world)
    sink = _Sink()
    await _dumped_to(world, sink)
    assert len(sink.threads) > 1, "the blob made the sink be written more than once"
    assert threading.get_ident() not in sink.threads, "no write on the event loop's thread"
    assert [n for n, _ in unpack(bytes(sink.data))] == [
        MANIFEST,
        GRAPHS,
        "blobs/k1",
        "blobs/k2",
        END,
    ]
    assert (await restored(world, bytes(sink.data))).id, "the archive restores as today"


@pytest.mark.spec("rp-tenancy", "Dump and restore keep the service answering")
async def test_tc14b_a_dump_of_two_blobs_keeps_the_members_in_todays_order(world):
    await world.files.put(world.database, "k2", b"second")
    assert [n for n, _ in unpack(await dumped(world))] == [
        MANIFEST,
        GRAPHS,
        "blobs/k1",
        "blobs/k2",
        END,
    ], "manifest, graphs, the blobs, end"


@pytest.mark.spec(
    "rp-tenancy", "Dump and restore keep the service answering", "a dump cut by a failing sink"
)
async def test_tc14c_a_sink_that_fails_leaves_an_archive_without_its_end_and_no_log(world, caplog):
    await _with_big_blob(world)
    sink = _Sink(fail_on=3)
    with (
        caplog.at_level(logging.INFO, logger="rdf_persistence.tenancy.services.tenant_dump"),
        pytest.raises(OSError, match="the sink is full"),
    ):
        await _dumped_to(world, sink)
    assert records_of(caplog, "dump") == [], "no 'dumped' line"
    assert sink.calls > 3, "the archive was closed after the failure"
    with pytest.raises(InvalidBody, match=END):
        await restored(world, bytes(sink.data))


@pytest.mark.spec("rp-tenancy", "Dump and restore keep the service answering")
async def test_tc14d_a_cancelled_dump_waits_for_the_running_write_then_closes_the_archive(world):
    await _with_big_blob(world)
    sink = _Sink(hold_first=True)
    scopes: list[anyio.CancelScope] = []
    finished = threading.Event()

    async def run() -> None:
        with (
            anyio.CancelScope() as scope
        ):  # the request's scope, as a server's cancellation reaches it
            scopes.append(scope)
            try:
                await _dumped_to(world, sink)
            finally:
                finished.set()

    async with anyio.create_task_group() as group:
        group.start_soon(run)
        assert await anyio.to_thread.run_sync(sink.entered.wait, 10), "a write is in progress"
        scopes[0].cancel()
        for _ in range(3):
            await (
                anyio.lowlevel.checkpoint()
            )  # let the cancellation reach the dump; not a timed wait
        assert not finished.is_set(), "the dump waits for the running thread step"
        sink.release.set()
    assert scopes[0].cancelled_caught, "the dump was cancelled once the step returned"
    assert sink.most_running == 1, "the tar was never used by two threads at once"
    assert sink.after_release >= 1, "the archive was closed (shielded) after the step returned"


class _Source(io.BytesIO):
    """A restore's ``src``: records the thread of each read and can hold the first one."""

    def __init__(self, data: bytes, *, hold_first: bool = False) -> None:
        super().__init__(data)
        self.threads: list[int] = []
        self.hold_first = hold_first
        self.entered = threading.Event()
        self.release = threading.Event()

    def read(self, size: int | None = -1, /) -> bytes:
        self.threads.append(threading.get_ident())
        if self.hold_first and not self.entered.is_set():
            self.entered.set()
            assert self.release.wait(10), "the test releases the first read"
        return super().read(size)


async def _restored_from(world: SimpleNamespace, src: _Source):
    return await restore(
        world.tenancy,
        world.iris,
        VIEW,
        src,
        RESTORER,
        max_bytes=MAX_BYTES,
        chains=TOY_CHAINS,
    )


def _spy_tar_close(monkeypatch, log: list[bool], src: _Source | None = None) -> None:
    """Record each ``TarFile.close`` and whether ``src`` had been released by then."""
    real = tarfile.TarFile.close

    def closing(self) -> None:
        log.append(src.release.is_set() if src else True)
        real(self)

    monkeypatch.setattr(tarfile.TarFile, "close", closing)  # X2


@pytest.mark.spec(
    "rp-tenancy",
    "Dump and restore keep the service answering",
    "the archive is read off the event loop",
)
async def test_tc15a_no_read_of_the_archive_happens_on_the_event_loops_thread(world):
    src = _Source(await dumped(world))
    summary = await _restored_from(world, src)
    assert src.threads, "the archive was read"
    assert threading.get_ident() not in src.threads, "no read on the event loop's thread"
    book = await read_book(world, summary.id, moved(world, world.book, summary.id))
    assert book.label == "Dune", "the new tenant reads back as today"


@pytest.mark.spec(
    "rp-tenancy",
    "Dump and restore keep the service answering",
    "the archive is read off the event loop",
)
async def test_tc15b_the_move_and_the_serialisation_run_once_each_off_the_loop(world, monkeypatch):
    seen: dict[str, list[int]] = {"rewrite": [], "_nquads": []}
    for name in seen:
        real = getattr(tenant_restore_module, name)

        def spying(*args, _real=real, _name=name):
            seen[_name].append(threading.get_ident())
            return _real(*args)

        monkeypatch.setattr(tenant_restore_module, name, spying)  # X2
    await restored(world, await dumped(world))
    assert {name: len(threads) for name, threads in seen.items()} == {"rewrite": 1, "_nquads": 1}, (
        "each called once"
    )
    assert threading.get_ident() not in seen["rewrite"] + seen["_nquads"], "both off the loop"


@pytest.mark.spec("rp-tenancy", "Dump and restore keep the service answering")
async def test_tc15b2_the_scan_for_application_classes_runs_once_off_the_loop(world, monkeypatch):
    threads: list[int] = []
    real = ApplicationDatabase.refuse_objects

    def spying(self, data):
        threads.append(threading.get_ident())
        return real(self, data)

    monkeypatch.setattr(ApplicationDatabase, "refuse_objects", spying)  # X2
    await restored(world, await dumped(world))
    assert len(threads) == 1, "the scan ran once"
    assert threading.get_ident() not in threads, "the scan of the whole dataset is off the loop"


@pytest.mark.spec("rp-tenancy", "Dump and restore keep the service answering")
async def test_tc15c_the_blobs_are_put_on_the_loop_in_archive_order_one_held_at_a_time(
    world, monkeypatch
):
    await world.files.put(world.database, "k2", b"second")
    await world.files.put(world.database, "k3", b"third")
    reads: list[str] = []
    real_read = tenant_archive_module._read

    def reading(tar, member, *args, **kwargs):
        reads.append(member.name)
        return real_read(tar, member, *args, **kwargs)

    monkeypatch.setattr(tenant_archive_module, "_read", reading)  # X2
    puts: list[tuple[str, int, int]] = []
    real_put = world.files.put

    async def putting(bucket, key, data):
        puts.append((key, threading.get_ident(), len(reads)))
        await real_put(bucket, key, data)

    data = await dumped(world)  # the dump's own puts are not the restore's
    monkeypatch.setattr(world.files, "put", putting)  # X2
    await restored(world, data)
    assert [key for key, _, _ in puts] == ["k1", "k2", "k3"], "in archive order"
    assert {thread for _, thread, _ in puts} == {threading.get_ident()}, "all on the loop"
    assert [held for _, _, held in puts] == [3, 4, 5], (
        "manifest, graphs and one blob read before each put: no blob held ahead"
    )


@pytest.mark.spec(
    "rp-tenancy",
    "Dump and restore keep the service answering",
    "a restore cancelled while it reads",
)
async def test_tc15d_a_cancelled_restore_waits_for_the_head_then_closes_the_tar(world, monkeypatch):
    data = await dumped(world)
    before = await state_of(world)
    src = _Source(data, hold_first=True)
    closes: list[bool] = []
    _spy_tar_close(monkeypatch, closes, src)
    scopes: list[anyio.CancelScope] = []
    finished = threading.Event()

    async def run() -> None:
        with anyio.CancelScope() as scope:
            scopes.append(scope)
            try:
                await _restored_from(world, src)
            finally:
                finished.set()

    async with anyio.create_task_group() as group:
        group.start_soon(run)
        assert await anyio.to_thread.run_sync(src.entered.wait, 10), "the head is reading"
        scopes[0].cancel()
        for _ in range(3):
            await anyio.lowlevel.checkpoint()  # let the cancellation reach the restore
        assert not finished.is_set(), "the restore waits for the running thread step"
        src.release.set()
    assert scopes[0].cancelled_caught, "cancelled once the step returned"
    assert closes == [True], "the tar was closed once, after the step returned"
    assert await state_of(world) == before, "no database or bucket is left"


@pytest.mark.spec(
    "rp-tenancy",
    "Dump and restore keep the service answering",
    "a restore cancelled while it reads",
)
async def test_tc15g_a_restore_cancelled_in_a_blob_step_drops_its_database_and_bucket(
    world, monkeypatch
):
    await world.files.put(world.database, "k2", b"second")  # two blobs: one step after the first
    data = await dumped(world)
    before = await state_of(world)
    src = _Source(data)
    closes: list[bool] = []
    _spy_tar_close(monkeypatch, closes)
    real_put = world.files.put

    async def putting(bucket, key, payload):
        await anyio.lowlevel.checkpoint()  # a real put suspends: a pending cancellation lands here
        await real_put(bucket, key, payload)

    monkeypatch.setattr(world.files, "put", putting)  # X2
    real_blobs = tenant_archive_module._blobs

    def held_after_the_first_blob(*args):
        for index, item in enumerate(real_blobs(*args)):
            yield item
            if index == 0:  # the thread step that reads the second blob
                src.entered.set()
                assert src.release.wait(10), "the test releases the blob step"

    monkeypatch.setattr(tenant_archive_module, "_blobs", held_after_the_first_blob)  # X2
    scopes: list[anyio.CancelScope] = []

    async def run() -> None:
        with anyio.CancelScope() as scope:
            scopes.append(scope)
            await _restored_from(world, src)

    async with anyio.create_task_group() as group:
        group.start_soon(run)
        assert await anyio.to_thread.run_sync(src.entered.wait, 10), "a blob step is reading"
        scopes[0].cancel()
        for _ in range(3):
            await anyio.lowlevel.checkpoint()  # let the cancellation reach the restore
        src.release.set()
    assert scopes[0].cancelled_caught, "the cancellation propagated out of the restore"
    assert closes == [True], "the tar was closed once"
    assert await state_of(world) == before, "no database or bucket is left"


@pytest.mark.spec("rp-tenancy", "Dump and restore keep the service answering")
async def test_tc15e_tenancy_restore_refuses_blobs_that_are_not_an_async_iterable(world):
    parsed = Dataset()
    parsed.parse(data=await world.store.export_quads(world.database), format="nquads")
    before = await state_of(world)
    with pytest.raises(TypeError):
        await world.tenancy.restore(
            parsed, world.iris.tenant_id_of(world.tenant), [("k1", b"x")], RESTORER
        )
    assert await state_of(world) == before, "nothing is left"


@pytest.mark.spec("rp-tenancy", "Dump and restore keep the service answering")
async def test_tc15f_a_failing_put_closes_the_blob_generator_and_the_tar_and_leaves_nothing(
    world, monkeypatch
):
    await world.files.put(world.database, "k2", b"second")
    data = await dumped(world)
    before = await state_of(world)
    world.files.on("put", StoreUnavailable("the put failed"), after=1)
    order: list[str] = []
    real_close = tarfile.TarFile.close

    def closing(self) -> None:
        order.append("tar")
        real_close(self)

    monkeypatch.setattr(tarfile.TarFile, "close", closing)  # X2
    real_blobs = tenant_archive_module._blobs

    def watching(*args):
        try:
            yield from real_blobs(*args)
        finally:
            order.append("generator")

    monkeypatch.setattr(tenant_archive_module, "_blobs", watching)  # X2
    with pytest.raises(StoreUnavailable, match="the put failed"):
        await restored(world, data)
    assert order == ["generator", "tar"], "the blob generator is closed, then the tar"
    assert await state_of(world) == before, "no database or bucket is left"


@pytest.mark.spec("rp-tenancy", "A tenant can be dumped and restored into a new tenant")
async def test_a_dump_manifest_names_the_source_the_policy_and_the_schema(world):
    taken = datetime(2026, 11, 16, 9, 30, tzinfo=UTC)
    manifest = manifest_of(await dumped(world, clock=lambda: taken))
    assert manifest.format_version == 1, "format version"
    assert manifest.source_tenant == world.tenant, "source tenant"
    assert manifest.source_tenant_id == world.iris.tenant_id_of(world.tenant), "source tenant id"
    assert manifest.label == "Ghent", "the record's label"
    assert manifest.iri_policy == world.iris.effective_policy, "the effective policy"
    assert manifest.schema_id == VIEW.schema.id, "the schema id"
    assert manifest.created_at == taken, "the manifest carries the clock's reading"


@pytest.mark.spec("rp-tenancy", "Dumping a tenant needs it active")
async def test_a_dump_changes_nothing_in_the_tenant(world):
    before = (await world.store.export_quads(world.database), await state_of(world))
    blobs = await world.files.list_blobs(world.database)
    await dumped(world)
    assert await world.store.export_quads(world.database) == before[0], "the graphs"
    assert await state_of(world) == before[1], "the databases, buckets and tenants"
    assert await world.files.list_blobs(world.database) == blobs, "the blobs"


@pytest.mark.spec("rp-tenancy", confidence="medium")
async def test_a_dump_and_a_restore_each_log_one_line_without_content(world, caplog):
    with caplog.at_level(logging.INFO, logger="rdf_persistence.tenancy.services.tenant_dump"):
        data = await dumped(world)
        new = (await restored(world, data)).id
    lines = [*records_of(caplog, "dump"), *records_of(caplog, "restore")]
    assert [(attributes(r)["rp.step"], attributes(r)["rp.tenant.id"]) for r in lines] == [
        ("dump", world.tenant),
        ("restore", new),
    ], "one dump line for the source, one restore line for the new tenant"
    assert [r.getMessage() for r in lines] == ["dumped a tenant", "restored a tenant"], "constant"
    assert attributes(lines[0])["rp.blob.count"] == 1, "the dump line counts the blobs"
    assert attributes(lines[1])["rp.restore.source_tenant.id"] == world.tenant, (
        "the restore line names the source"
    )
    text = " ".join(r.getMessage() for r in lines)
    assert "Dune" not in text, "no graph or blob content in the log"
    assert "k1" not in text, "no graph or blob content in the log"


# -- TC-17 to TC-21: a restore refuses a dump it cannot trust ----------------------------------------


@pytest.mark.spec(
    "rp-tenancy", "A restore refuses a dump it cannot trust", "another schema version"
)
async def test_tc17_another_schema_version_is_refused_naming_both(world):
    def other_version(payload: bytes) -> bytes:
        found = TenantDump.model_validate_json(payload)
        return found.model_copy(update={"schema_version": "1.0.0"}).model_dump_json().encode()

    reason = await refused(world, edited(await dumped(world), MANIFEST, other_version))
    assert "1.0.0" in reason, "the dump's version"
    assert "'1'" in reason, "the version the service has"


async def test_tc17_another_schema_id_is_refused(world):
    other = copy.deepcopy(VIEW)
    other.schema.id = "https://example.org/other-schema"
    assert "https://example.org/other-schema" in await refused(
        world, await dumped(world), view=other
    ), "the reason names the service's schema id"


async def test_a_format_version_other_than_one_is_refused_naming_it(world):
    def bump(payload: bytes) -> bytes:
        return (
            TenantDump.model_validate_json(payload)
            .model_copy(update={"format_version": 2})
            .model_dump_json()
            .encode()
        )

    assert "2" in await refused(world, edited(await dumped(world), MANIFEST, bump)), (
        "the refusal names the format version"
    )


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust", confidence="medium")
@pytest.mark.parametrize(
    "text", [b'{"format_version": 1}', b"not json"], ids=["fields-missing", "not-json"]
)
async def test_a_manifest_that_is_not_a_tenant_dump_is_refused(world, text):
    reason = await refused(world, edited(await dumped(world), MANIFEST, lambda _: text))
    assert MANIFEST in reason, "the reason names the manifest"


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust", "another IRI policy")
async def test_tc18_another_iri_policy_is_refused_naming_the_field():
    settings = FLAT_SETTINGS.model_copy(
        update={
            "iri_policy": FLAT_SETTINGS.iri_policy.model_copy(
                update={"object_id": IdSpec(kind=IdKind.RANDOM, length=12)}
            )
        }
    )
    world = await populated(await make_world(iris_of(settings), settings))

    def thirteen(payload: bytes) -> bytes:
        manifest = TenantDump.model_validate_json(payload)
        manifest.iri_policy.object_id.length = 13
        return manifest.model_dump_json().encode()

    assert "object_id.length" in await refused(
        world, edited(await dumped(world), MANIFEST, thirteen)
    ), "the reason names the differing field"


@pytest.mark.spec(
    "rp-iri-policy", "The application space has its own IRI", "an older dump is restored"
)
async def test_tc50_a_dump_whose_manifest_lacks_the_application_template_restores_on_the_default_policy(
    world,
):
    def as_an_older_service_wrote_it(payload: bytes) -> bytes:
        manifest = TenantDump.model_validate_json(payload)
        return manifest.model_dump_json(exclude={"iri_policy": {"application_template"}}).encode()

    data = edited(await dumped(world), MANIFEST, as_an_older_service_wrote_it)
    assert "application_template" not in dict(unpack(data))[MANIFEST].decode(), "the old shape"
    summary = await restored(world, data)
    assert summary.id != world.tenant, "restored as a new tenant"


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust", confidence="medium")
async def test_a_dump_whose_manifest_lacks_the_provenance_template_restores_on_the_default_policy(
    world,
):
    def as_an_older_service_wrote_it(payload: bytes) -> bytes:
        manifest = TenantDump.model_validate_json(payload)
        return manifest.model_dump_json(exclude={"iri_policy": {"provenance_template"}}).encode()

    data = edited(await dumped(world), MANIFEST, as_an_older_service_wrote_it)
    assert "provenance_template" not in dict(unpack(data))[MANIFEST].decode(), "the old shape"
    summary = await restored(world, data)
    assert summary.id != world.tenant, "restored as a new tenant"


async def test_tc50_a_manifest_that_names_another_application_template_is_still_refused(world):
    def renamed(payload: bytes) -> bytes:
        manifest = TenantDump.model_validate_json(payload)
        manifest.iri_policy.application_template = "{base}application"
        return manifest.model_dump_json().encode()

    reason = await refused(world, edited(await dumped(world), MANIFEST, renamed))
    assert "application_template" in reason, "the reason names the differing field"


@pytest.mark.spec(
    "rp-tenancy", "The application keeps its own aggregates outside any tenant", confidence="medium"
)
async def test_tc49_a_triple_in_a_tenant_graph_that_names_an_application_aggregate_survives_a_restore(
    world,
):
    template = str(world.iris.mint_aggregate(str(world.iris.application), "template", "templates"))
    book = str(world.iris.mint_aggregate(world.tenant, BOOK_TYPE, "books"))
    cites = (URIRef(book), SKOS.related, URIRef(template))
    async with world.session() as opened:
        await opened.add_graph(book, [*toy_mapper().to_triples(dune(book)), cites])
    new = (await restored(world, await dumped(world))).id
    async with world.tenancy.tenant_session(new, RESTORER) as opened:
        graph, _, _ = await opened.get_graph(moved(world, book, new))
    assert list(graph.objects(URIRef(moved(world, book, new)), SKOS.related)) == [
        URIRef(template)
    ], "the restored book names the same application aggregate"


async def test_a_policy_that_glues_the_tenant_id_to_a_letter_is_refused_naming_the_template():
    glued = ServiceSettings(
        base=SETTINGS.base,
        prefix=SETTINGS.prefix,
        tenant_segment=SETTINGS.tenant_segment,
        creator_role=SETTINGS.creator_role,
        roles_claim=SETTINGS.roles_claim,
        iri_policy=IriPolicy(tenant_template="{base}libraries/t{tenant_id}"),
    )
    world = await populated(await make_world(iris_of(glued), glued))
    assert "tenant_template" in await refused(world, await dumped(world)), (
        "the refusal names the tenant template"
    )


@pytest.mark.spec(
    "rp-tenancy", "A restore refuses a dump it cannot trust", "a graph the policy does not mint"
)
async def test_tc19_a_quad_in_a_foreign_graph_is_refused_naming_it(world):
    foreign = b"<http://elsewhere.example/s> <http://elsewhere.example/p> <http://elsewhere.example/o> <http://elsewhere.example/g> .\n"
    reason = await refused(world, edited(await dumped(world), GRAPHS, lambda nq: nq + foreign))
    assert "http://elsewhere.example/g" in reason, "the reason names the foreign graph"


async def test_tc19_a_quad_in_the_default_graph_is_refused(world):
    default = b"<http://elsewhere.example/s> <http://elsewhere.example/p> <http://elsewhere.example/o> .\n"
    assert "default graph" in await refused(
        world, edited(await dumped(world), GRAPHS, lambda nq: nq + default)
    ), "the reason names the default graph"


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust", confidence="medium")
async def test_a_dump_without_a_root_is_refused(world):
    def without_root(nq: bytes) -> bytes:
        return b"".join(
            line
            for line in nq.splitlines(keepends=True)
            if f"<{world.tenant}> ".encode() not in line
        )

    assert "root" in await refused(world, edited(await dumped(world), GRAPHS, without_root)), (
        "the reason names the root"
    )


async def test_a_root_that_does_not_decode_is_refused(world):
    """The root is there but cannot be read as a tenant root: its required label is gone."""

    def unlabelled(nq: bytes) -> bytes:
        label = f"<{world.tenant}> <{SKOS.prefLabel}> ".encode()
        return b"".join(line for line in nq.splitlines(keepends=True) if not line.startswith(label))

    assert "root" in await refused(world, edited(await dumped(world), GRAPHS, unlabelled)), (
        "the reason names the root"
    )


async def test_tc20_a_root_validator_that_refuses_stops_the_restore():
    seen = []

    def refuse(old, new, who):
        seen.append((old, who))
        raise InvalidBody("no more libraries")

    world = await populated(await make_world(iris_of(SETTINGS), SETTINGS))
    strict = Tenancy(
        world.store,
        world.files,
        SETTINGS,
        mapper=toy_mapper(),
        root_class=Library,
        access_class=LibraryAccess,
        rules=toy_rules(),
        iris=world.iris,
        stamps=BASE_STAMPS,
        root_validators=[refuse],
    )
    assert "no more libraries" in await refused(world, await dumped(world), tenancy=strict), (
        "the refusal carries the validator's message"
    )
    assert seen == [(None, RESTORER)], "old is None and who is the restorer"


@pytest.mark.parametrize(
    "damage",
    [
        lambda data: pack(*reversed(unpack(data)[:2]), *unpack(data)[2:]),
        lambda data: pack((MANIFEST, b"", tarfile.SYMTYPE), *unpack(data)[1:]),
        lambda data: pack(unpack(data)[0], (GRAPHS, b"", tarfile.SYMTYPE), *unpack(data)[2:]),
        lambda data: pack(unpack(data)[0], ("other.nq", unpack(data)[1][1]), *unpack(data)[2:]),
        lambda data: b"this is not gzip",
        lambda data: b"",
        lambda data: data[: len(data) // 3],
    ],
    ids=[
        "manifest-not-first",
        "manifest-link",
        "graphs-link",
        "graphs-misnamed",
        "not-gzip",
        "empty",
        "truncated",
    ],
)
async def test_tc21_an_archive_that_is_not_a_dump_is_refused(world, damage):
    await refused(world, damage(await dumped(world)))


# -- TC-22, TC-23, TC-26, TC-27: a restore that fails leaves no tenant -----------------------------------


@pytest.mark.spec(
    "rp-tenancy", "A restore that fails leaves no tenant", "the store fails during the import"
)
async def test_tc22_a_failed_import_raises_and_leaves_no_database_bucket_or_record(world):
    data = await dumped(world)
    before = await state_of(world)
    world.store.on("import_quads", StoreUnavailable("the store failed"))
    with pytest.raises(StoreUnavailable, match="the store failed"):
        await restored(world, data)
    assert await state_of(world) == before, "no database, bucket or record is left"


@pytest.mark.spec("rp-tenancy", "A restore that fails leaves no tenant")
async def test_tc23_a_cleanup_that_fails_too_is_logged_and_the_sweep_finishes_it(world, caplog):
    data = await dumped(world)
    world.store.on("import_quads", StoreUnavailable("the import failed"))
    world.store.on("drop_dataset", StoreUnavailable("the drop failed"))
    with (
        caplog.at_level(logging.WARNING, logger="rdf_persistence.tenancy.services.tenancy"),
        pytest.raises(StoreUnavailable, match="the import failed"),
    ):
        await restored(world, data)
    cleanup = records_of(caplog, "restore-cleanup")
    assert len(cleanup) == 1, "one failed drop was logged"
    assert cleanup[0].getMessage() == "a failed step could not drop what it made; left to the sweep"
    leftover = attributes(cleanup[0])["rp.resource"]
    datasets = set(await world.store.list_datasets())
    assert leftover in datasets, "the logged database is still there"
    assert leftover != world.database, "and it is the new one, not the source"
    assert len(datasets) == 3, "system, source and the leftover database"
    assert await world.files.list_buckets("") == [world.database], "the bucket was still dropped"
    await sweep(world.tenancy, world.store, world.files, SETTINGS)
    assert set(await world.store.list_datasets()) == datasets - {leftover}, (
        "the sweep drops the database no record names"
    )


@pytest.mark.spec(
    "rp-tenancy",
    "A restore that fails leaves no tenant",
    "the new database vanishes before the access record",
)
async def test_tc26_a_database_dropped_before_the_record_fails_the_restore_cleanly(world):
    data = await dumped(world)
    before = await state_of(world)
    put = world.files.put

    async def put_then_sweep(bucket: str, key: str, payload: bytes) -> None:
        await put(bucket, key, payload)
        if (
            bucket != world.database
        ):  # the new bucket: a start-up sweep elsewhere drops the new database
            await world.store.drop_dataset(bucket)

    world.files.put = put_then_sweep  # type: ignore[method-assign]
    with pytest.raises(PersistenceError, match="vanished"):
        await restored(world, data)
    assert await state_of(world) == before, "no record, and the bucket is gone"


async def test_tc27_a_member_that_is_not_a_blob_fails_after_the_blobs_before_it_and_leaves_nothing(
    world,
):
    members = unpack(await dumped(world))[:2]
    before = await state_of(world)
    archive = pack(*members, ("blobs/a", b"first"), ("notes.txt", b"not a blob"))
    with pytest.raises(InvalidBody):
        await restored(world, archive)
    assert world.files.sent("put")[-1].endswith("/a"), "blobs/a was put before the refusal"
    assert await state_of(world) == before, "and then dropped with the rest"


async def test_tc27_a_blob_member_that_is_a_directory_fails_and_leaves_nothing(world):
    members = unpack(await dumped(world))[:2]
    before = await state_of(world)
    with pytest.raises(InvalidBody):
        await restored(
            world, pack(*members, ("blobs/a", b"first"), ("blobs/dir", b"", tarfile.DIRTYPE))
        )
    assert await state_of(world) == before, "nothing is left"


# -- TC-24, TC-25 -----------------------------------------------------------------------------------


@pytest.mark.spec("rp-tenancy", "A tenant can be dumped and restored into a new tenant")
async def test_tc24_a_tenant_with_its_root_only_dumps_and_restores():
    world = await make_world(iris_of(SETTINGS), SETTINGS)
    data = await dumped(world)
    assert [n for n, _ in unpack(data)] == [MANIFEST, GRAPHS, END], "no blob"
    new = (await restored(world, data)).id
    record, _ = await world.tenancy.records.get(new)
    assert record.label == "Ghent", "the label"
    assert await world.files.list_blobs(record.database_name) == [], "an empty bucket"


@pytest.mark.spec("rp-tenancy", "A tenant can be dumped and restored into a new tenant")
async def test_tc25_the_restored_tenant_takes_the_roots_label_not_the_manifests():
    world = await make_world(iris_of(SETTINGS), SETTINGS)
    async with world.tenancy.tenant_session(world.tenant, Principal(id=ADA)) as opened:
        work = UnitOfWork(opened, toy_mapper())
        root = await work.get(Library, world.tenant)
        root.label = "New"  # the rename was cut after the root and before the record
        work.add(root)
        await work.commit()
    data = await dumped(world)
    assert manifest_of(data).label == "Ghent", "the record still says Ghent"
    summary = await restored(world, data)
    record, _ = await world.tenancy.records.get(summary.id)
    async with world.tenancy.tenant_session(summary.id, RESTORER) as opened:
        root = await UnitOfWork(opened, toy_mapper()).get(Library, summary.id)
    assert summary.label == "New", "the summary takes the root's label"
    assert record.label == "New", "the access record takes the root's label"
    assert root.label == "New", "the root keeps its label"


# -- PD-13: the decompression budget, the end marker, the record write ------------------------------------


def charge_of(payload: bytes) -> int:
    """What a restore charges for one member (PD-14): its header block plus its size padded to a block."""
    return tarfile.BLOCKSIZE + -(-len(payload) // tarfile.BLOCKSIZE) * tarfile.BLOCKSIZE


def charged(data: bytes) -> int:
    """What a restore charges for the whole of ``data``."""
    return sum(charge_of(payload) for _, payload in unpack(data))


@pytest.mark.spec(
    "rp-tenancy", "A restore refuses a dump it cannot trust", "an archive past the restore budget"
)
async def test_a_budget_that_holds_every_member_and_its_block_restores_and_one_byte_less_refuses(
    world,
):
    data = await dumped(world)
    assert (await restored(world, data, max_bytes=charged(data))).id != world.tenant, "fits"
    assert "bytes" in await refused(world, data, max_bytes=charged(data) - 1), "one byte short"


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust", confidence="medium")
async def test_many_small_blobs_are_charged_with_their_padding(world):
    members = unpack(await dumped(world))[:2]
    data = pack(*members, *((f"blobs/b{i}", b"x") for i in range(50)))
    assert (await restored(world, data, max_bytes=charged(data))).id != world.tenant, "fits"
    assert "bytes" in await refused(world, data, max_bytes=charged(data) - 1), "one byte short"


@pytest.mark.spec(
    "rp-tenancy", "A restore refuses a dump it cannot trust", "an archive past the restore budget"
)
async def test_a_budget_the_graphs_overflow_is_refused_before_anything_is_created(world):
    data = await dumped(world)
    head = charge_of(unpack(data)[0][1])  # the manifest alone
    await refused(world, data, max_bytes=head)  # refused() asserts that nothing was created


@pytest.mark.spec(
    "rp-tenancy", "A restore refuses a dump it cannot trust", "an archive past the restore budget"
)
async def test_a_blob_that_overflows_the_budget_is_refused_and_leaves_nothing(world):
    members = unpack(await dumped(world))[:2]
    archive = pack(*members, ("blobs/big", b"\0" * 200_000))  # about 200 bytes once gzipped
    before = await state_of(world)
    budget = charged(pack(*members, ("blobs/small", b"x")))
    with pytest.raises(InvalidBody, match="bytes"):
        await restored(world, archive, max_bytes=budget)
    assert not [k for k in world.files.sent("put") if k.endswith("/big")], "the blob was never read"
    assert await state_of(world) == before, "database and bucket dropped, no record"


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust", confidence="medium")
async def test_a_manifest_larger_than_its_cap_is_refused_whatever_the_budget(world):
    def padded(payload: bytes) -> bytes:
        manifest = TenantDump.model_validate_json(payload)
        return manifest.model_copy(update={"label": "x" * 70_000}).model_dump_json().encode()

    reason = await refused(world, edited(await dumped(world), MANIFEST, padded))
    assert MANIFEST in reason, "the reason names the manifest and its cap"
    assert "64" in reason, "the reason names the manifest and its cap"


@pytest.mark.spec("rp-settings", "Deployment values are generated settings with today's defaults")
async def test_a_restore_takes_its_manifest_cap_from_its_limits_group(world):  # PD-7
    def padded(payload: bytes) -> bytes:
        manifest = TenantDump.model_validate_json(payload)
        return manifest.replaced(label="x" * 3_000).model_dump_json().encode()

    data = edited(await dumped(world), MANIFEST, padded)  # under the default cap of 64 KiB
    reason = await refused(world, data, limits=LimitSettings(max_manifest_bytes=2048))
    assert "2 KiB" in reason, "the reason names the cap the group gave"


async def test_the_gzip_stream_after_the_end_marker_is_bounded_by_the_budget(world):
    data = await dumped(world)
    members = unpack(data)
    tail = gzip.compress(  # the tar of the dump, then a long run of zero bytes under the same gzip
        gzip.decompress(pack(*members)) + b"\0" * 5_000_000
    )
    await refused(world, tail, max_bytes=charged(data) + 100_000)


def with_header_on_the_manifest(data: bytes, header: dict[str, str], fmt: int) -> bytes:
    """The archive ``data`` with ``header`` as the extended header of its first member (the manifest)."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz", format=fmt) as tar:
        for index, (name, payload) in enumerate(unpack(data)):
            info = tarfile.TarInfo(name)
            info.size = len(payload)
            if index == 0:
                info.pax_headers = header
            tar.addfile(info, io.BytesIO(payload))
    return buffer.getvalue()


async def test_a_pax_header_larger_than_the_budget_is_refused_and_creates_nothing(world):
    data = await dumped(
        world
    )  # about 2 MB of header, a few KB once gzipped; the budget is far smaller
    hostile = with_header_on_the_manifest(data, {"comment": "x" * 2_000_000}, tarfile.PAX_FORMAT)
    reason = await refused(world, hostile, max_bytes=charged(data) + 100_000)
    assert "bytes" in reason, "the reason says it is the size"


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust", confidence="medium")
async def test_a_header_inside_the_budget_does_not_stop_a_restore(world):
    data = await dumped(world)
    small = with_header_on_the_manifest(data, {"comment": "x" * 1_000}, tarfile.PAX_FORMAT)
    assert (await restored(world, small, max_bytes=charged(data) + 10_000)).id != world.tenant, (
        "the restore within the budget makes a new tenant"
    )


@pytest.mark.spec("rp-tenancy", "A tenant can be dumped and restored into a new tenant")
async def test_a_dump_of_a_tenant_with_no_blob_still_ends_with_an_empty_regular_end_member():
    world = await make_world(iris_of(SETTINGS), SETTINGS)
    out = io.BytesIO()
    await dump(world.tenancy, world.store, world.files, world.iris, VIEW, world.tenant, out)
    with tarfile.open(fileobj=io.BytesIO(out.getvalue()), mode="r:gz") as tar:
        last = tar.getmembers()[-1]
    assert (last.name, last.isfile(), last.size) == (END, True, 0), "an empty regular file end"


async def test_a_gnu_long_name_header_over_the_budget_is_refused_and_creates_nothing(world):
    data = await dumped(world)
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz", format=tarfile.GNU_FORMAT) as tar:
        for name, payload in unpack(data):
            info = tarfile.TarInfo("blobs/" + "n" * 2_000_000 if name == "blobs/k1" else name)
            info.size = len(payload)
            tar.addfile(info, io.BytesIO(payload))
    reason = await refused(world, buffer.getvalue(), max_bytes=charged(data) + 100_000)
    assert "bytes" in reason, "the reason says it is the size"


@pytest.mark.spec(
    "rp-tenancy",
    "A restore refuses a dump it cannot trust",
    "an archive cut short or with a member after the end",
)
@pytest.mark.parametrize(
    "damage",
    [
        lambda head: pack(*head, ("blobs/a", b"x"), end=False),
        lambda head: pack(*head, end=False),
        lambda head: pack(*head, (END, b"not empty")),
        lambda head: pack(*head, (END, b"", tarfile.SYMTYPE)),
        lambda head: pack(*head, (END, b""), ("blobs/after", b"x"), end=False),
        lambda head: pack(*head, (END, b""), (END, b""), end=False),
    ],
    ids=[
        "blobs-without-end",
        "no-blobs-without-end",
        "end-not-empty",
        "end-a-link",
        "blob-after-end",
        "two-ends",
    ],
)
async def test_an_archive_whose_blobs_are_not_followed_by_exactly_one_empty_end_is_refused(
    world, damage
):
    head = unpack(await dumped(world))[:2]
    before = await state_of(world)
    with pytest.raises(InvalidBody):
        await restored(world, damage(head))
    assert await state_of(world) == before, "database and bucket dropped, no record"


@pytest.mark.spec("rp-tenancy", "A restore that fails leaves no tenant")
async def test_a_failed_record_write_leaves_orphans_for_the_sweep_and_no_record(world):
    data = await dumped(world)
    before = await state_of(world)
    world.store.on("update", StoreUnavailable("the system database is down"), times=50)
    with pytest.raises(StoreUnavailable, match="system database"):
        await restored(world, data)
    databases, buckets, tenants = await state_of(world)
    assert tenants == before[2], "no access record"
    assert len(databases) == len(before[0]) + 1, "the new database is left to the sweep"
    assert len(buckets) == len(before[1]) + 1, "and so is the new bucket"
    await sweep(world.tenancy, world.store, world.files, SETTINGS)
    assert await state_of(world) == before, "the start-up sweep drops both"


async def test_tenancy_restore_vets_the_graphs_itself_and_creates_nothing_for_a_foreign_one(world):
    foreign = Dataset()
    foreign.graph(URIRef("http://elsewhere.example/g")).add(
        (URIRef("urn:x:s"), URIRef("urn:x:p"), URIRef("urn:x:o"))
    )
    before = await state_of(world)
    with pytest.raises(InvalidBody, match="http://elsewhere.example/g"):
        await world.tenancy.restore(
            foreign, world.iris.tenant_id_of(world.tenant), _no_blobs(), RESTORER
        )
    assert await state_of(world) == before, "checked before any create"


@pytest.mark.spec(
    "rp-tenancy",
    "The application keeps its own aggregates outside any tenant",
    "a dump that carries an application class",
)
async def test_a_dump_that_holds_an_application_class_is_refused_and_creates_nothing(world):
    """D-6 b: a ``Template`` put into the tenant's database directly must not be restored there."""
    template_iri = str(world.iris.mint_aggregate(world.tenant, "template", "templates"))
    async with world.session() as opened:  # no refused types: the way a stray graph gets there
        await opened.add_graph(template_iri, toy_mapper().to_triples(template(template_iri)))
    data = await dumped(world)
    before = await state_of(world)
    with pytest.raises(InvalidBody, match="the dump holds an object of the application class"):
        await restored(world, data)
    assert await state_of(world) == before, "no database, bucket or access record was created"


@pytest.mark.spec("rp-iri-policy", "The application space has its own IRI", confidence="medium")
async def test_a_manifest_that_names_the_application_as_its_source_tenant_is_refused(world):
    """The application is no tenant, so a dump cannot claim to come from it."""
    application = str(world.iris.application)

    def from_the_application(payload: bytes) -> bytes:
        manifest = TenantDump.model_validate_json(payload)
        manifest.source_tenant, manifest.source_tenant_id = application, "app"
        return manifest.model_dump_json().encode()

    reason = await refused(world, edited(await dumped(world), MANIFEST, from_the_application))
    assert application in reason, "the reason names the application IRI"


# -- tenant-stores PD-7: a restore on a store beside ``default`` ---------------------------------------

CLIENT_A = "client-a"


class VanishingStore(FakeStore):
    """A store whose database disappears once the quads are imported: a sweep elsewhere dropped it."""

    async def import_quads(self, dataset: str, data: bytes) -> None:
        await super().import_quads(dataset, data)
        await self.drop_dataset(dataset)


def beside(world: SimpleNamespace, other: FakeStore, iris: Iris | None = None) -> Tenancy:
    """A tenancy over the world's default store and files, with ``other`` wired as ``client-a``."""
    return Tenancy(
        world.store,
        world.files,
        SETTINGS,
        mapper=toy_mapper(),
        root_class=Library,
        access_class=LibraryAccess,
        rules=toy_rules(),
        iris=iris or world.iris,
        stamps=BASE_STAMPS,
        stores={CLIENT_A: other},
    )


@pytest.mark.spec(
    "rp-tenancy", "A tenant's database may live on another wired store", "a copy on another store"
)
async def test_tc19_a_dump_restored_on_another_store_makes_its_tenant_there(world):
    other = FakeStore()
    tenancy = beside(world, other)
    on_default = sorted(await world.store.list_datasets())

    summary = await restored(world, await dumped(world), tenancy=tenancy, store=CLIENT_A)

    record, _ = await tenancy.records.get(summary.id)
    assert summary.id != world.tenant, "a new IRI"
    assert record.store_name == CLIENT_A, "the restored tenant is made on the other store"
    assert await other.list_datasets() == [record.database_name], "the database is on client-a"
    assert sorted(await world.store.list_datasets()) == on_default, "default gained none"


@pytest.mark.spec("rp-tenancy", "A tenant's database may live on another wired store")
async def test_tc20_a_restore_that_fails_on_another_store_drops_the_database_there(world):
    other = FakeStore()
    other.on("import_quads", StoreUnavailable("down"))
    tenancy = beside(world, other)
    data = await dumped(world)
    before = await state_of(world)

    with pytest.raises(StoreUnavailable, match="down"):
        await restored(world, data, tenancy=tenancy, store=CLIENT_A)

    assert await other.list_datasets() == [], "dropped from client-a"
    assert await state_of(world) == before, "nothing on default, no bucket, no record"


@pytest.mark.spec("rp-tenancy", "A tenant's database may live on another wired store")
async def test_tc39_the_vanished_check_reads_the_store_of_the_restore(world):
    other = VanishingStore()
    tenancy = beside(world, other)
    data = await dumped(world)
    before = (len(world.store.sent("list_datasets")), len(other.sent("list_datasets")))

    with pytest.raises(PersistenceError, match="vanished"):
        await restored(world, data, tenancy=tenancy, store=CLIENT_A)

    after = (len(world.store.sent("list_datasets")), len(other.sent("list_datasets")))
    assert after == (before[0] + 1, before[1] + 2), (
        "default: the id draw; client-a: the draw and the check"
    )


@pytest.mark.spec(
    "rp-tenancy", "A tenant's database may live on another wired store", "a copy on another store"
)
async def test_tc19_the_restored_book_reads_back_through_a_session_on_the_new_tenant(world):
    tenancy = beside(world, FakeStore())
    summary = await restored(world, await dumped(world), tenancy=tenancy, store=CLIENT_A)

    async with tenancy.tenant_session(summary.id, RESTORER) as opened:
        book = await UnitOfWork(opened, toy_mapper()).get(
            Book, moved(world, world.book, summary.id)
        )

    assert book.label == "Dune", "the book is on the new tenant's store"


@pytest.mark.spec("rp-tenancy", "A tenant's database may live on another wired store")
async def test_a_restore_on_a_store_that_is_not_wired_is_refused_naming_it_and_makes_nothing(world):
    data = await dumped(world)
    before = await state_of(world)

    with pytest.raises(StoreNotWired, match="client-b"):
        await restored(world, data, store="client-b")

    assert await state_of(world) == before, "no database, bucket or record, on any store"


@pytest.mark.spec("rp-tenancy", "A restore that fails leaves no tenant", confidence="medium")
async def test_pd14_a_restore_that_conflicts_on_the_bucket_keeps_the_other_tenants_bucket_and_files(
    world,
):
    other = FakeStore()
    drawn = str(UUID(int=7))
    iris = Iris(SETTINGS, *iri_types(VIEW), id_source=lambda spec: drawn)
    tenancy = beside(
        world, other, iris
    )  # the tenant it draws is known: the winner's bucket is named
    name = iris.resource_name(str(iris.mint_tenant()))
    data = await dumped(world)
    await world.files.create_bucket(name)  # the winner's, made between this draw and its create
    await world.files.put(name, "scan.pdf", b"%PDF")

    with pytest.raises(Conflict):
        await restored(world, data, tenancy=tenancy, store=CLIENT_A)

    assert await other.list_datasets() == [], "the database it made is dropped from client-a"
    assert await world.files.get(name, "scan.pdf") == b"%PDF", "the winner's bucket and file stay"
    assert world.files.sent("delete_bucket") == [], "no bucket drop was sent"
