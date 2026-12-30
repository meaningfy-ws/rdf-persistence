"""The toolkit's migration from 3 to 4 on stored records (comment-activity-graph D-7, INV-2, INV-3, INV-5, INV-6)."""

import pytest
from hypothesis import given
from rdflib import RDF, Dataset, URIRef
from rdflib.namespace import PROV

from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.tenancy.services.migration_runner import migrate_database, migrate_dataset
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.dump_helpers import (
    LIBRARY_SCHEMA,
    RESTORER,
    TOOLKIT_SCHEMA,
    TOOLKIT_VERSION,
    dumped,
    iris_of,
    make_world,
    restored,
    stamps_held,
)
from tests.migration_helpers import STAMPS
from tests.toy import ADA, SETTINGS, TENANT
from tests.unit.activity_helpers import B1, PROVENANCE, opened
from tests.unit.activity_records import (
    C1,
    C2,
    C3,
    COMMENTS,
    JOINED,
    MOVE,
    NOTE,
    REMOVAL,
    REPLY,
    SERVICE,
    nested_node,
    small_records,
)
from tests.unit.migrations.comment_activity_fixture import (
    CLASSLESS,
    DEEP,
    EXTENDED,
    NAMING,
    NESTED,
    STORED,
    TOOLKIT,
    at_version_three,
    every_activity,
    expected_quads,
    put_dataset,
    quads_held,
    quads_of,
)

REQUIREMENT = (
    "rp-schema-migrations",
    "The toolkit's migration to version 4 moves stored comment activities",
)
pytestmark = pytest.mark.spec(*REQUIREMENT)

LINKS = (v.HAS_GENERATION, v.HAS_INVALIDATION)


@pytest.fixture(scope="module")
def after() -> Dataset:
    """The tenant of the fixture, migrated in memory."""
    data = at_version_three(STORED)
    migrate_dataset(data, TOOLKIT, STAMPS)
    return data


@pytest.fixture
async def store() -> FakeStore:
    """The tenant of the fixture at version 3, in a store."""
    made = FakeStore()
    await made.create_dataset(FAKE_DATABASE)
    await put_dataset(made, FAKE_DATABASE, at_version_three(STORED))
    return made


def part_of(iri: str, entity: str) -> URIRef:
    """The one part of a stored record that is about ``entity``."""
    nodes = {o for _, p, o in STORED[iri] if p in LINKS}
    [node] = [s for s, p, o in STORED[iri] if s in nodes and (p, str(o)) == (v.ENTITY, entity)]
    return node


def types_in(graph, iri: str) -> set:
    return set(graph.objects(URIRef(iri), RDF.type))


# -- every record is divided as a new one ------------------------------------------------------------


def test_in_memory_each_stored_record_is_divided_as_a_new_one(after):  # INV-2
    assert quads_of(after) == expected_quads(STORED), "the two graphs, and all else as it was"


async def test_in_a_store_each_stored_record_is_divided_as_a_new_one(store):  # INV-2
    await migrate_database(store, FAKE_DATABASE, TOOLKIT, STAMPS)
    assert await quads_held(store, FAKE_DATABASE) == expected_quads(STORED), "as in memory"


@pytest.mark.slow
@given(small_records())
def test_any_stored_records_are_divided_as_new_ones(records):  # INV-2
    data = at_version_three(records)
    migrate_dataset(data, TOOLKIT, STAMPS)
    assert quads_of(data) == expected_quads(records), "the halves of the placement rule"


# -- the scenarios, stated without the rule ----------------------------------------------------------


@pytest.mark.spec(*REQUIREMENT, "a comment-only record")
def test_a_comment_only_record_moves_with_its_mark_and_delegation(after):
    kept, apart, subject = after.graph(PROVENANCE), after.graph(COMMENTS), URIRef(REPLY)
    on_behalf = (URIRef(SERVICE), PROV.actedOnBehalfOf, URIRef(ADA))

    assert {t for t in STORED[REPLY] if t not in apart} == {on_behalf}, "the record is apart"
    assert on_behalf in kept, "the statement that names no activity and no comment stays"
    assert not [*kept.triples((subject, None, None)), *kept.triples((None, None, subject))], (
        "nothing in the provenance graph is about the activity"
    )
    marks = [p for p in v.RELAY_PLUMBING if (subject, p, None) in apart]
    assert len(marks) == 1, "its relay mark came with it"


@pytest.mark.spec(*REQUIREMENT, "a mixed record")
def test_a_mixed_record_keeps_the_move_and_the_parts_of_the_book(after):
    kept, apart, subject = after.graph(PROVENANCE), after.graph(COMMENTS), URIRef(MOVE)
    part = part_of(MOVE, C1)

    assert types_in(kept, MOVE) == {v.ACTIVITY, v.TRANSITION}, "the move stays"
    stay = [o for link in LINKS for o in kept.objects(subject, link)]
    assert [str(kept.value(n, v.ENTITY)) for n in stay] == [B1, B1], "with the two parts of B1"
    assert set(apart.triples((subject, None, None))) == {
        (subject, v.HAS_GENERATION, part),
        (subject, v.TRANSITION_COMMENT, URIRef(C1)),
    }, "the link and the statement naming the comment are apart"
    assert apart.value(part, v.ENTITY) == URIRef(C1), "with the part itself"


@pytest.mark.spec(*REQUIREMENT, "the comment statements of a mixed record")
def test_the_record_of_a_reply_that_replaced_a_book_leaves_its_command_apart(after):
    kept, apart, subject = after.graph(PROVENANCE), after.graph(COMMENTS), URIRef(JOINED)

    assert types_in(kept, JOINED) == {v.ACTIVITY}, "an activity in the provenance graph"
    assert set(apart.triples((subject, None, None))) == {
        (subject, RDF.type, v.POST_REPLY),
        (subject, v.REPLIES_TO, URIRef(C1)),
        (subject, v.USED, URIRef(B1)),
        (subject, v.HAS_GENERATION, part_of(JOINED, C3)),
    }, "its type, its two statements and the link to the comment's part are apart"
    assert len([o for link in LINKS for o in kept.objects(subject, link)]) == 2, "B1's parts stay"


@pytest.mark.spec(*REQUIREMENT, "nested values of a comment-only record")
def test_one_level_of_nested_values_moves_with_a_comment_only_record(after):
    kept, apart = after.graph(PROVENANCE), after.graph(COMMENTS)
    node = nested_node(NESTED[-36:])

    assert (URIRef(NESTED), NOTE, node) in apart, "the record names the nested value"
    assert set(apart.triples((node, None, None))) == {t for t in STORED[NESTED] if t[0] == node}, (
        "the first level is apart"
    )
    assert DEEP in kept, "the second level stays"
    assert DEEP not in apart, "in one graph only"


@pytest.mark.spec(*REQUIREMENT, "a statement naming a comment in another record")
def test_a_statement_naming_a_comment_moves_out_of_any_record(after):
    kept, apart, subject = after.graph(PROVENANCE), after.graph(COMMENTS), URIRef(NAMING)

    assert set(apart.triples((subject, None, None))) == {(subject, v.USED, URIRef(C1))}, (
        "that statement is apart"
    )
    assert (subject, NOTE, URIRef(B1)) in kept, "the record's other statements stay"


@pytest.mark.spec(*REQUIREMENT, "a comment recognised by the class in its part")
@pytest.mark.parametrize("iri", [REMOVAL, EXTENDED], ids=["a-removal", "an-application-class"])
def test_a_comment_is_recognised_by_the_class_in_its_part(after, iri):
    assert set(STORED[iri]) <= set(after.graph(COMMENTS)), "the record is apart whole"
    assert not types_in(after.graph(PROVENANCE), iri), "and is no activity where it was"


def test_a_part_with_no_class_stays(after):
    assert set(STORED[CLASSLESS]) <= set(after.graph(PROVENANCE)), "it is not a comment part"


def test_no_comment_part_is_left_in_the_provenance_graph(after):  # INV-6
    kept, apart = after.graph(PROVENANCE), after.graph(COMMENTS)
    parts = set(apart.subjects(v.ENTITY_CLASS, v.ANNOTATION))
    named = {*parts, URIRef(C1), URIRef(C2), URIRef(C3)}

    assert parts, "there are comment parts"
    assert not list(kept.subjects(v.ENTITY_CLASS, v.ANNOTATION)), "none in the provenance graph"
    assert not named & set(kept.objects()), "no link to one and no statement naming its comment"


def test_each_record_has_one_mark_in_its_home_graph(after):  # INV-5
    found = {
        iri: [
            (home, (URIRef(iri), RDF.type, v.ACTIVITY) in after.graph(home))
            for home in (PROVENANCE, COMMENTS)
            for p in v.RELAY_PLUMBING
            for _ in after.graph(home).objects(URIRef(iri), p)
        ]
        for iri in STORED
    }
    assert all([is_home for _, is_home in marks] == [True] for marks in found.values()), found


# -- reads, a second run, a dump ---------------------------------------------------------------------


async def test_the_activities_read_are_those_read_before(store):  # INV-3
    async with opened(store) as session:
        before = await every_activity(session)
    await migrate_database(store, FAKE_DATABASE, TOOLKIT, STAMPS)
    async with opened(store) as session:
        assert await every_activity(session) == before, "the same activities"
    assert all(before[:2]), "some are pending and some relayed"


@pytest.mark.spec(*REQUIREMENT, "a second run")
async def test_a_second_run_changes_nothing(store):
    await migrate_database(store, FAKE_DATABASE, TOOLKIT, STAMPS)
    once = await quads_held(store, FAKE_DATABASE)

    assert await migrate_database(store, FAKE_DATABASE, TOOLKIT, STAMPS) == [], "none is pending"
    assert await quads_held(store, FAKE_DATABASE) == once, "nothing changes"


def renamed(quads, *names: tuple[str, str]) -> frozenset[tuple]:
    """``quads`` with each ``(old, new)`` name replaced in every term, in the order given."""

    def spelt(term: object) -> object:
        for old, new in names:
            term = term.replace(old, new) if isinstance(term, str) else term
        return term

    return frozenset(tuple(spelt(t) for t in quad) for quad in quads)


def in_the_two_graphs(quads) -> frozenset[tuple]:
    """The activity records among ``quads``, without the marks: a restore drops them."""
    marks = {str(p) for p in v.RELAY_PLUMBING}
    return frozenset(q for q in quads if "/provenance" in q[0] and q[2] not in marks)


async def activities_of(world, tenant: str) -> list:
    """The three histories of ``every_activity`` in a restored tenant, in the fixture's names."""
    database = (await world.tenancy.records.get(tenant))[0].database_name
    session = open_session(
        world.store, database=database, tenant_iri=tenant, principal=RESTORER, iris=world.iris
    )
    async with session as reader:
        histories = (await every_activity(reader, book=B1.replace(TENANT, tenant)))[2:]
    names = (tenant, TENANT)
    return [({i: renamed(g, names) for i, g in found.items()}, n) for found, n in histories]


@pytest.mark.spec(*REQUIREMENT, "a dump at version 3 is restored")
async def test_a_dump_at_version_three_is_restored_divided_and_moves_on_so(store):  # INV-2, INV-3
    iris = iris_of(SETTINGS)
    old = await make_world(iris, SETTINGS, ((TOOLKIT_SCHEMA, "3"), (LIBRARY_SCHEMA, "1")))
    data = at_version_three(STORED).graph(PROVENANCE)
    held = Dataset().graph(iris.provenance(old.tenant))
    for triple in data:
        held.add(
            tuple(
                URIRef(t.replace(TENANT, old.tenant)) if isinstance(t, URIRef) else t
                for t in triple
            )
        )
    await old.store.put_graph(old.database, held.identifier, held)
    async with opened(store) as session:
        before = (await every_activity(session))[2:]
    new = await make_world(iris, SETTINGS)

    first = (await restored(new, await dumped(old))).id
    second = (await restored(new, await dumped(new, first))).id

    assert (await stamps_held(new, first))[TOOLKIT_SCHEMA] == TOOLKIT_VERSION, "it is at version 4"
    for tenant in (first, second):  # restored from version 3, then moved at version 4
        database = (await new.tenancy.records.get(tenant))[0].database_name
        found = renamed(await quads_held(new.store, database), (tenant, TENANT))
        assert in_the_two_graphs(found) == in_the_two_graphs(expected_quads(STORED)), (
            "the records are divided as new ones are"
        )
        assert await activities_of(new, tenant) == before, "and read as before the migration"
