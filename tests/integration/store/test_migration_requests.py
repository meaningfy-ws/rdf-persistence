"""The migration request against a real Fuseki (schema-migrations 3.3): TC-40 to TC-42, RISK-4.

The runner sends one update request of several operations per migration and database and relies on the
store applying it atomically, and on the stamp guard to make a second sender's request a no-op. The unit
tests prove this on the fake; these prove it on Fuseki. A tenant's data is written straight into a fresh
dataset: a book graph per aggregate (with an owned part under a skolem IRI), a loaded graph, the registry.
"""

import asyncio
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, XSD

from rdf_persistence.access.domain.generated.rp_tenancy import TenantAccess
from rdf_persistence.access.services.caller_access import access_mapper
from rdf_persistence.core.domain.exceptions import PersistenceError
from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.iris.domain.layout import graph_iri, skolem_iri
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.migrations.services.generated.rp_migrations_services import (
    GrantRoles,
    Migration,
    MigrationStep,
    RoleRename,
)
from rdf_persistence.migrations.services.migration_stamps import stamp_if_none, stamps
from rdf_persistence.migrations.services.migrations import Chain, migration_request, with_classes
from rdf_persistence.migrations.services.migrations import chain_of as chain_of_schema
from rdf_persistence.persistence.adapters.fuseki import FusekiStore
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.comment_classes import CommentClasses
from rdf_persistence.schema.services.vocabulary import TOOLKIT_MIGRATIONS, metamodel
from rdf_persistence.tenancy.services.migration_runner import migrate_database
from tests.dump_helpers import TOOLKIT_VERSION
from tests.migration_helpers import (
    BOOK_GRAPH,
    ISBN,
    LIB,
    MID_ISBN,
    OLD_ISBN,
    OTHER_RECORD,
    OTHER_TENANT,
    RECORD,
    RP,
    STAMPS,
    Held,
    chain_of,
    migration,
    put_stamp,
    rename,
    the_record,
)
from tests.toy import ADA, BOB, SETTINGS
from tests.toy import TENANT as ACCESS_TENANT
from tests.unit.activity_helpers import ADA_PRINCIPAL, BOOK, PROVENANCE
from tests.unit.migrations.comment_activity_fixture import REGISTRY as RECORDED_REGISTRY
from tests.unit.migrations.comment_activity_fixture import (
    REMARK,
    REMARKS,
    STORED,
    TOOLKIT,
    WITH_REMARK,
    at_version_four,
    at_version_three,
    every_activity,
    expected_quads,
    put_dataset,
    quads_held,
    shipped,
)

pytestmark = pytest.mark.spec(
    "rp-schema-migrations", "Migrations run once, in order, and leave a tenant usable"
)
TO_FIVE = (
    "rp-schema-migrations",
    "The toolkit's migration to version 5 places stored comment activities by every class of a comment",
)
TO_FOUR = (
    "rp-schema-migrations",
    "The toolkit's migration to version 4 moves stored comment activities",
)

TENANT = "https://example.org/tenant/t1"
BOOKS = tuple(URIRef(f"{TENANT}/books/{n}") for n in (1, 2))
LOADED = URIRef(f"{TENANT}/loaded/1")
REGISTRY = DEFAULT_IRIS.registry(TENANT)
COUNTER = URIRef("https://example.org/ns/library#counter")
MODIFIED = Literal("2026-01-01T00:00:00Z", datatype=XSD.dateTime)
SAME_TOKEN = Literal("one-token-for-all")
ALL = "SELECT ?g ?s ?p ?o WHERE { GRAPH ?g { ?s ?p ?o } }"
TOKENS = "SELECT ?g ?t WHERE { GRAPH ?g { ?g $p_version ?t } }"
REPETITIONS = 5
SOMEWHERE = URIRef("http://example.org/g")
MISSING = "<http://example.org/missing>"

SEED = (
    "INSERT DATA { "
    "GRAPH $stamps { $lib $p_stamp $one } "
    "GRAPH $g1 { $b1 $old 'A3' . $b1 $modified $when . $part $old 'P' . $g1 $p_version $token } "
    "GRAPH $g2 { $b2 $old 'B4' . $b2 $modified $when . $g2 $p_version $token } "
    "GRAPH $loaded { $x $old 'Z' } "
    "GRAPH $registry { $loaded $p_kind $loaded_kind . $loaded $old 'R' } }"
)
INSERT_ONE = "INSERT DATA { GRAPH $graph { $s $p $o } }"
COUNT_UP = MigrationStep(
    title="count the applications",
    where_pattern=f"?s <{COUNTER}> ?n . BIND (?n + 1 AS ?m)",
    delete_pattern=f"?s <{COUNTER}> ?n .",
    insert_pattern=f"?s <{COUNTER}> ?m .",
)


@pytest.fixture
async def database(store: FusekiStore) -> AsyncIterator[str]:
    name = f"t-{uuid.uuid4().hex}"
    await store.create_dataset(name)
    yield name
    await store.drop_dataset(name)


async def seed(store: FusekiStore, database: str, counter: bool = False) -> SimpleNamespace:
    """Two book graphs with one token, a part in the first, a loaded graph and its registry entry; stamp 1."""
    g1, g2 = graph_iri(str(BOOKS[0])), graph_iri(str(BOOKS[1]))
    part = skolem_iri(str(g1))
    text = fill(
        SEED,
        stamps=term(STAMPS), lib=term(URIRef(LIB)), p_stamp=term(v.DATA_SCHEMA_VERSION),
        one=term(Literal("1")), g1=term(g1), g2=term(g2), b1=term(BOOKS[0]), b2=term(BOOKS[1]),
        old=term(OLD_ISBN), modified=term(DCTERMS.modified), when=term(MODIFIED), part=term(part),
        p_version=term(v.VERSION), token=term(SAME_TOKEN), loaded=term(LOADED), x=term(URIRef("urn:x")),
        registry=term(REGISTRY), p_kind=term(v.REGISTRY_KIND),
        loaded_kind=term(v.REGISTRY_KIND_IRIS[RegistryKind.LOADED_GRAPH]),
    )  # fmt: skip
    await store.update(database, text)
    if counter:
        await store.update(database, add_one(g1, BOOKS[0], Literal(0)))
    return SimpleNamespace(g1=g1, g2=g2, part=part)


def add_one(graph: URIRef, subject: URIRef, obj: Literal) -> str:
    return fill(INSERT_ONE, graph=term(graph), s=term(subject), p=term(COUNTER), o=term(obj))


async def quads(store: FusekiStore, database: str) -> frozenset[tuple]:
    return frozenset(tuple(map(str, row)) for row in await store.query(database, ALL))


async def in_graph(store: FusekiStore, database: str, graph: URIRef) -> frozenset[tuple]:
    return frozenset(row for row in await quads(store, database) if row[0] == str(graph))


async def tokens(store: FusekiStore, database: str) -> dict[str, str]:
    rows = await store.query(database, fill(TOKENS, p_version=term(v.VERSION)))
    return {str(row.g): str(row.t) for row in rows}  # type: ignore[union-attr]


async def values(
    store: FusekiStore, database: str, subject: URIRef, predicate: URIRef
) -> list[str]:
    found = await quads(store, database)
    return sorted(row[3] for row in found if row[1] == str(subject) and row[2] == str(predicate))


def one_step_chain(folder: Path) -> Chain:
    step = migration(LIB, "1", "2", rename(OLD_ISBN, ISBN))
    return chain_of(folder / "one", LIB, step, current="2")


def counting_chain(folder: Path) -> Chain:
    """``[1, 2, 3]``: each migration adds one to a counter and renames, so a migration applied twice shows."""
    steps = (
        migration(LIB, "1", "2", COUNT_UP, rename(OLD_ISBN, MID_ISBN)),
        migration(LIB, "2", "3", COUNT_UP, rename(MID_ISBN, ISBN)),
    )
    return chain_of(folder / "count", LIB, *steps, current="3")


# -- TC-40: the store applies the request atomically (RISK-4) ---------------------------------------

FIRST = add_one(SOMEWHERE, BOOKS[0], Literal("one"))
SECOND = fill(
    INSERT_ONE,
    graph=term(STAMPS),
    s=term(URIRef(LIB)),
    p=term(v.DATA_SCHEMA_VERSION),
    o=term(Literal("2")),
)
# Both parse; Fuseki answers 500 only when it runs them (a graph that does not exist, an unreachable URL).
FAILS_WHEN_RUN = [
    "LOAD <http://127.0.0.1:1/unreachable.ttl> INTO GRAPH <http://example.org/g>",
    f"ADD GRAPH {MISSING} TO GRAPH <http://example.org/g>",
]


@pytest.mark.parametrize("last", FAILS_WHEN_RUN)
async def test_a_request_whose_last_operation_fails_when_run_changes_nothing(store, database, last):
    with pytest.raises(PersistenceError):
        await store.update(database, ";\n".join([FIRST, SECOND, last]))
    assert await quads(store, database) == frozenset(), (
        "neither the data of the first operation nor the stamp of the second is there"
    )


@pytest.mark.spec(
    "rp-schema-migrations",
    "Migrations run once, in order, and leave a tenant usable",
    confidence="medium",
)
async def test_the_first_two_operations_alone_do_change_the_data(store, database):
    await store.update(database, ";\n".join([FIRST, SECOND]))
    assert len(await quads(store, database)) == 2, "the control: the data and the stamp are written"


# -- TC-41: TC-24, TC-26 and TC-27 on Fuseki ---------------------------------------------------------


@pytest.fixture
async def migrated(store, database, tmp_path) -> SimpleNamespace:
    """A seeded database, before and after the runner moved it from 1 to 2."""
    made = await seed(store, database)
    made.before = await quads(store, database)
    made.tokens_before = await tokens(store, database)
    await migrate_database(store, database, [(LIB, one_step_chain(tmp_path))], STAMPS)
    return made


@pytest.mark.spec(
    "rp-schema-migrations",
    "Migrations run once, in order, and leave a tenant usable",
    "a renamed slot",
)
async def test_the_value_moves_to_the_new_predicate(store, database, migrated):
    assert await values(store, database, BOOKS[0], ISBN) == ["A3"], "the new predicate holds it"
    assert await values(store, database, BOOKS[0], OLD_ISBN) == [], "the old one holds nothing"


@pytest.mark.spec(
    "rp-schema-migrations",
    "Migrations run once, in order, and leave a tenant usable",
    "a renamed slot",
)
async def test_the_stamp_moves_to_the_new_version(store, database, migrated):
    assert await stamps(store, database, STAMPS) == {LIB: "2"}, "the stamp is 2"


async def test_the_token_of_each_graph_is_renewed_and_differs_from_the_other(
    store, database, migrated
):
    after = await tokens(store, database)
    assert set(after) == {str(migrated.g1), str(migrated.g2)}, "both book graphs keep a token"
    assert str(SAME_TOKEN) not in after.values(), "the token is renewed in each graph"
    assert after[str(migrated.g1)] != after[str(migrated.g2)], "STRUUID() gives one per row"


async def test_the_modified_date_stays(store, database, migrated):
    assert await values(store, database, BOOKS[0], DCTERMS.modified) == [str(MODIFIED)], (
        "a migration is not an edit"
    )


@pytest.mark.spec(
    "rp-schema-migrations",
    "Migrations run once, in order, and leave a tenant usable",
    "what a migration leaves alone",
)
async def test_the_loaded_graph_and_the_registry_graph_are_untouched(store, database, migrated):
    for graph in (LOADED, REGISTRY):
        before = frozenset(row for row in migrated.before if row[0] == str(graph))
        assert await in_graph(store, database, graph) == before, f"{graph} is as it was"


@pytest.mark.spec(
    "rp-schema-migrations",
    "Migrations run once, in order, and leave a tenant usable",
    "what a migration leaves alone",
)
async def test_an_owned_part_is_migrated_with_its_aggregate(store, database, migrated):
    assert await values(store, database, migrated.part, ISBN) == ["P"], "the part has the new one"
    assert await values(store, database, migrated.part, OLD_ISBN) == [], "and not the old one"


@pytest.mark.spec(
    "rp-schema-migrations",
    "Migrations run once, in order, and leave a tenant usable",
    "a second start",
)
async def test_a_second_run_changes_nothing(store, database, migrated, tmp_path):
    once = await quads(store, database)
    await migrate_database(store, database, [(LIB, one_step_chain(tmp_path))], STAMPS)
    assert await quads(store, database) == once, (
        "tokens, data and stamp are as the first run left them"
    )


@pytest.mark.spec(
    "rp-schema-migrations",
    "Migrations run once, in order, and leave a tenant usable",
    "a second start",
)
async def test_the_same_request_sent_again_changes_nothing(store, database, migrated, tmp_path):
    request = migration_request(one_step_chain(tmp_path)[1][0], STAMPS)
    once = await quads(store, database)
    await store.update(database, request)
    assert await quads(store, database) == once, "the stamp guard matches nothing the second time"


# -- TC-42: two instances at once --------------------------------------------------------------------


@pytest.mark.spec(
    "rp-schema-migrations",
    "Migrations run once, in order, and leave a tenant usable",
    "a second start",
)
@pytest.mark.parametrize("round_", range(REPETITIONS))
async def test_two_runners_at_once_migrate_a_database_exactly_once(
    store, database, tmp_path, round_
):
    made = await seed(store, database, counter=True)
    chain = counting_chain(tmp_path)
    await asyncio.gather(
        migrate_database(store, database, [(LIB, chain)], STAMPS),
        migrate_database(store, database, [(LIB, chain)], STAMPS),
    )
    assert await stamps(store, database, STAMPS) == {LIB: "3"}, "the stamp is 3"
    assert await values(store, database, BOOKS[0], COUNTER) == ["2"], (
        "two migrations, each applied once: a second application would count more"
    )
    assert await values(store, database, BOOKS[0], ISBN) == ["A3"], (
        "the value is under the last predicate"
    )
    assert await values(store, database, BOOKS[0], MID_ISBN) == [], "none is left on the middle one"
    assert await values(store, database, made.part, ISBN) == ["P"], "the owned part followed"


# -- collection-has-part IT-1: the toolkit's own 2 to 3 on Fuseki -----------------------------------------

SHELF = URIRef(f"{TENANT}/shelves/s1")
SHELF_BOOKS = tuple(URIRef(f"{TENANT}/books/b{n}") for n in (1, 2))
HAD_MEMBER = URIRef("http://www.w3.org/ns/prov#hadMember")
HAS_PART = URIRef("http://purl.org/dc/terms/hasPart")
MEMBER_CLASS = URIRef("https://meaningfy.ws/ns/rdf-persistence#memberClass")
SHELF_CLASS = URIRef("https://example.org/ns/library#Shelf")
SHELF_TOKEN = Literal("t1")
SHELF_SEED = (
    "INSERT DATA { "
    "GRAPH $stamps { $rp $p_stamp $two } "
    "GRAPH $shelf { $shelf a $shelf_class ; $member_class 'Book' ; "
    "$had_member $b1, $b2 ; $p_version $token } }"
)


@pytest.fixture
def toolkit_chain() -> tuple[str, Chain]:
    """The toolkit's own chain, as the service loads it."""
    return chain_of_schema(metamodel(), TOOLKIT_MIGRATIONS)


@pytest.fixture
async def shelved(store, database) -> SimpleNamespace:
    """A tenant database at toolkit "2" holding a shelf stated with prov:hadMember."""
    text = fill(
        SHELF_SEED,
        stamps=term(STAMPS), rp=term(URIRef(RP)), p_stamp=term(v.DATA_SCHEMA_VERSION),
        two=term(Literal("2")), shelf=term(SHELF), shelf_class=term(SHELF_CLASS),
        member_class=term(MEMBER_CLASS), had_member=term(HAD_MEMBER),
        b1=term(SHELF_BOOKS[0]), b2=term(SHELF_BOOKS[1]), p_version=term(v.VERSION),
        token=term(SHELF_TOKEN),
    )  # fmt: skip
    await store.update(database, text)
    return SimpleNamespace(token_before=await tokens(store, database))


@pytest.mark.spec(
    "rp-reference-collections",
    "Collections state their members with dct:hasPart",
    "stored collections are migrated",
)
async def test_the_toolkits_two_to_three_restates_the_members_with_has_part(
    store, database, shelved, toolkit_chain
):
    await migrate_database(store, database, [toolkit_chain], STAMPS)
    assert await values(store, database, SHELF, HAS_PART) == sorted(map(str, SHELF_BOOKS)), (
        "both members are stated with dcterms:hasPart"
    )
    assert await values(store, database, SHELF, HAD_MEMBER) == [], "none with prov:hadMember"
    assert await stamps(store, database, STAMPS) == {RP: TOOLKIT_VERSION}, "the stamp is the last"
    after = await tokens(store, database)
    assert set(after) == {str(SHELF)}, "the shelf keeps a token"
    assert after != shelved.token_before, "the version token was renewed"


@pytest.mark.spec(
    "rp-reference-collections",
    "Collections state their members with dct:hasPart",
    "stored collections are migrated",
)
async def test_a_second_run_of_the_toolkits_chain_changes_nothing(
    store, database, shelved, toolkit_chain
):
    await migrate_database(store, database, [toolkit_chain], STAMPS)
    once = await quads(store, database)
    await migrate_database(store, database, [toolkit_chain], STAMPS)
    assert await quads(store, database) == once, "same triples, same token, same stamp"


# -- comment-activity-graph 3.6: the toolkit's own 3 to 4 on Fuseki and on Oxigraph ------------------------


@pytest.fixture(params=["fuseki", "oxigraph"])
def either_store(request: pytest.FixtureRequest) -> Store:
    """Each supported store in turn."""
    return request.getfixturevalue(f"{request.param}_store")


@pytest.fixture
async def recorded(either_store: Store) -> AsyncIterator[SimpleNamespace]:
    """The tenant of the unit fixture at version 3."""
    made = SimpleNamespace(store=either_store, database=f"t-{uuid.uuid4().hex}")
    await made.store.create_dataset(made.database)
    await put_dataset(made.store, made.database, at_version_three(STORED))
    yield made
    await made.store.drop_dataset(made.database)


async def to_four(recorded: SimpleNamespace, chain: tuple[str, Chain]) -> None:
    await migrate_database(
        recorded.store, recorded.database, [chain], STAMPS, registry=RECORDED_REGISTRY
    )


async def activities_read(recorded: SimpleNamespace) -> list:
    async with open_session(
        recorded.store,
        database=recorded.database,
        tenant_iri=ACCESS_TENANT,
        principal=ADA_PRINCIPAL,
    ) as session:
        return await every_activity(session)


@pytest.mark.spec(*TO_FOUR)
async def test_the_toolkits_three_to_four_divides_each_record_as_a_new_one(recorded, toolkit_chain):
    before = await activities_read(recorded)
    await to_four(recorded, toolkit_chain)

    held = await quads_held(recorded.store, recorded.database)
    assert held == expected_quads(STORED), "the two graphs, and all else as it was"  # INV-2, INV-6
    assert await activities_read(recorded) == before, "the same activities are read"  # INV-3


@pytest.mark.spec(*TO_FOUR, "a second run")
async def test_a_second_run_of_three_to_four_changes_nothing(recorded, toolkit_chain):
    await to_four(recorded, toolkit_chain)
    once = await quads_held(recorded.store, recorded.database)
    await to_four(recorded, toolkit_chain)
    assert await quads_held(recorded.store, recorded.database) == once, "nothing changes"


@pytest.mark.spec(*TO_FOUR, "the way back by update")
async def test_the_two_shipped_updates_give_back_version_three(recorded, toolkit_chain):  # D-53
    before = await quads_held(recorded.store, recorded.database)
    await to_four(recorded, toolkit_chain)
    assert await quads_held(recorded.store, recorded.database) != before, "it was at 4"

    merge = shipped("merge-comment-activities.ru", "{PROVENANCE_GRAPH}", str(PROVENANCE))
    await recorded.store.update(recorded.database, merge)
    for name in ("stamp-toolkit-4.ru", "stamp-toolkit-3.ru"):  # one version at a time
        await recorded.store.update(recorded.database, shipped(name, "{BASE}", SETTINGS.base))

    assert await quads_held(recorded.store, recorded.database) == before, "each statement is back"


@pytest.fixture
async def remarked(either_store: Store) -> AsyncIterator[SimpleNamespace]:
    """The tenant at version 4, its comments of an application's own class."""
    made = SimpleNamespace(store=either_store, database=f"t-{uuid.uuid4().hex}")
    await made.store.create_dataset(made.database)
    await put_dataset(made.store, made.database, at_version_four(REMARKS))
    yield made
    await made.store.drop_dataset(made.database)


def knowing_the_book_only() -> tuple[str, Chain]:
    """The toolkit's chain of a service whose schema knows the class of the book, not the remark's."""
    known = CommentClasses([v.ANNOTATION])
    known.others = frozenset({BOOK})
    return with_classes(TOOLKIT[0], v.ANNOTATION, known)


@pytest.mark.spec(*TO_FIVE, "a comment of a class with its own class IRI")
@pytest.mark.spec(*TO_FIVE, "a class the schema does not know")
@pytest.mark.spec(*TO_FIVE, "a second run of the step to version 5")
@pytest.mark.parametrize(
    "chain", [WITH_REMARK[0], knowing_the_book_only()], ids=["known", "not known"]
)
async def test_the_toolkits_four_to_five_divides_each_record_as_a_new_one(remarked, chain):
    before = await activities_read(remarked)
    for run in ("the first run", "a second run"):
        await to_four(remarked, chain)
        held = await quads_held(remarked.store, remarked.database)
        assert held == expected_quads(REMARKS, REMARK), f"{run}: the two graphs, all else as it was"
        assert await activities_read(remarked) == before, f"{run}: the same activities are read"


# -- grant-roles T2, T3b on Fuseki: a migration renames or drops the roles of the stored grants -------------


async def put_records(
    store: FusekiStore, database: str, *records: tuple[URIRef, str, Held]
) -> None:
    """A system-shaped database: stamp 1 and one access record graph per ``(iri, tenant, grants)``."""
    await put_stamp(store, database, LIB, "1")
    for iri, tenant, grants in records:
        await store.put_graph(database, graph_iri(str(iri)), the_record(iri, tenant, grants))


async def stored_record(store: FusekiStore, database: str, iri: URIRef = RECORD) -> Graph:
    """The graph of the access record as the store holds it (one result set, so its blank nodes agree)."""
    graph = graph_iri(str(iri))
    rows = await store.query(
        database, f"SELECT ?s ?p ?o WHERE {{ GRAPH <{graph}> {{ ?s ?p ?o }} }}"
    )
    stored = Graph(identifier=graph)
    for row in rows:
        stored.add((row.s, row.p, row.o))  # type: ignore[union-attr]
    return stored


def without_token(graph: Graph) -> Graph:
    kept = Graph()
    for triple in graph:
        if triple[1] != v.VERSION:
            kept.add(triple)
    return kept


async def held_grants(store: FusekiStore, database: str, iri: URIRef = RECORD) -> Held:
    """The grants of the access record as the library decodes it: a duplicate grant key makes this raise."""
    graph = graph_iri(str(iri))
    stored = await stored_record(store, database, iri)
    record = access_mapper().from_graph(TenantAccess, str(iri), stored, graph)
    return {(g.assignee, g.target, g.role) for g in record.grants or []}


def grant_roles_chain(folder: Path, roles: GrantRoles) -> Chain:
    step = Migration(schema_id=LIB, from_version="1", to_version="2", grant_roles=roles)
    return chain_of(folder / "grants", LIB, step, current="2")


@pytest.mark.spec(
    "rp-schema-migrations",
    "A migration renames or drops a role in the stored grants",
    "two roles merged into one",
)
async def test_a_merge_leaves_one_grant_and_the_access_record_decodes(store, database, tmp_path):
    await put_records(
        store,
        database,
        (RECORD, ACCESS_TENANT, {(BOB, ACCESS_TENANT, "reader"), (BOB, ACCESS_TENANT, "viewer")}),
    )
    roles = GrantRoles(
        rename=[
            RoleRename(from_role="reader", to_role="member"),
            RoleRename(from_role="viewer", to_role="member"),
        ]
    )
    await migrate_database(
        store, database, [(LIB, grant_roles_chain(tmp_path, roles))], STAMPS, grants=True
    )
    assert await held_grants(store, database) == {(BOB, ACCESS_TENANT, "member")}, (
        "one member grant where an assignee held reader and viewer on one target, and it decodes"
    )
    assert await stamps(store, database, STAMPS) == {LIB: "2"}, "the stamp moved"


@pytest.mark.spec(
    "rp-schema-migrations",
    "A migration renames or drops a role in the stored grants",
    "a role dropped",
)
async def test_a_drop_deletes_the_grants_naming_the_role_with_their_parts(
    store, database, tmp_path
):
    kept: Held = {(ADA, ACCESS_TENANT, "librarian"), (BOB, BOOK_GRAPH, "reader")}
    guests: Held = {(BOB, ACCESS_TENANT, "guest"), (ADA, BOOK_GRAPH, "guest")}
    other: Held = {(BOB, OTHER_TENANT, "reader")}
    await put_records(
        store, database, (RECORD, ACCESS_TENANT, kept | guests), (OTHER_RECORD, OTHER_TENANT, other)
    )
    before = await stored_record(store, database)
    assert len(list(before.subjects(v.ROLE, Literal("guest")))) == 2, "two grant parts name guest"
    roles = GrantRoles(drop=["guest"])
    await migrate_database(
        store, database, [(LIB, grant_roles_chain(tmp_path, roles))], STAMPS, grants=True
    )
    assert await held_grants(store, database) == kept, "only the guest grants went"
    assert await held_grants(store, database, OTHER_RECORD) == other, "another record is untouched"
    after = await stored_record(store, database)
    assert isomorphic(
        without_token(after), without_token(the_record(RECORD, ACCESS_TENANT, kept))
    ), "the record is the one that never held the guest grants: their parts left no triple"


@pytest.mark.spec(
    "rp-schema-migrations", "Each database records the schema version its data follows"
)
async def test_two_conditional_first_stamps_at_once_leave_one_stamp(store, database):
    await asyncio.gather(
        stamp_if_none(store, database, STAMPS, LIB, "1"),
        stamp_if_none(store, database, STAMPS, LIB, "2"),
    )
    assert len(await stamps(store, database, STAMPS)) == 1, "one schema, one stamp"
    rows = await in_graph(store, database, STAMPS)
    assert len(rows) == 1, "one statement in the stamps graph, not two"
