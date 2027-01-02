"""Adversarial tests of the migration from 3 to 4: its steps against ``placed`` (comment-activity-graph D-2, D-7).

The two are one rule written twice. The records here are ones the builder's generator does not make:
literals that spell an IRI, a part with two entities, two classes or none of its statements, a record
with no part, blank part nodes, and a nested value or an activity that several records name.
"""

import asyncio

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from rdflib import BNode, Dataset, Graph, Literal, URIRef
from rdflib.namespace import PROV

from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.iris.domain.layout import comment_activities
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.tenancy.services.migration_runner import (
    migrate_database,
    migrate_dataset,
    migrate_shared,
    migrate_tenants,
)
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.dump_helpers import (
    GRAPHS,
    LIBRARY_SCHEMA,
    TOOLKIT_SCHEMA,
    TOY_CHAINS,
    dumped,
    edited,
    iris_of,
    make_world,
    refused,
    restored,
)
from tests.migration_helpers import RP, STAMPS, stamp
from tests.toy import SETTINGS, TENANT
from tests.unit.activity_helpers import B1, PROVENANCE, opened
from tests.unit.activity_records import (
    ADD,
    C1,
    C2,
    COMMENTS,
    ENTITIES,
    NOTE,
    RECORDS,
    REPLY,
    SERVICE,
    Record,
    comment_slots_name_comments,
    nested_node,
    record,
    small_records,
)
from tests.unit.migrations.comment_activity_fixture import (
    REGISTRY,
    STORED,
    TOOLKIT,
    at_version_three,
    divided,
    every_activity,
    put_dataset,
    put_records,
    quads_held,
)

REQUIREMENT = (
    "rp-schema-migrations",
    "The toolkit's migration to version 4 moves stored comment activities",
)
pytestmark = pytest.mark.spec(*REQUIREMENT)

LINKS = (v.HAS_GENERATION, v.HAS_INVALIDATION)
SHARED = nested_node("shared")  # a nested value that more than one record may name
LOADED = URIRef(f"{TENANT}/content/1")


def in_two_graphs(data: Dataset) -> tuple[set[Triple], set[Triple]]:
    """The statements of the two graphs, term by term: a literal is not the IRI it spells."""
    return set(data.graph(PROVENANCE)), set(data.graph(COMMENTS))


def migrated(records: dict[str, Record], *more: tuple[URIRef, Triple]) -> Dataset:
    data = at_version_three(records)
    for graph, triple in more:
        data.graph(graph).add(triple)
    migrate_dataset(data, TOOLKIT, STAMPS, registry=REGISTRY)
    return data


@st.composite
def odd_records(draw) -> dict[str, Record]:
    """The builder's ``small_records``, each with a few of the oddities the module names."""
    found = draw(small_records())
    for iri in list(found):
        subject = URIRef(iri)
        if draw(st.integers(0, 5)) == 0:  # a record with no part
            own = ((v.USED, C1), (NOTE, B1))
            types = draw(st.sampled_from([(v.POST_COMMENT,), (v.TRANSITION,)]))
            found[iri] = record(iri, 1, types=types, own=own, agent=SERVICE)
        triples = found[iri]
        parts = sorted({o for _, p, o in triples if p in LINKS})
        slots = st.tuples(
            st.just(subject),
            st.sampled_from([NOTE, v.USED, v.REPLIES_TO, v.TRANSITION_COMMENT]),
            st.sampled_from(
                [
                    Literal(C1),  # spells a comment, and is none
                    Literal(str(SHARED)),
                    Literal("a", lang="en"),
                    *(URIRef(other) for other in found),
                    SHARED,
                ]
            ),
        )
        triples += draw(st.sets(slots, max_size=2))
        if any(o == SHARED for _, _, o in triples):
            triples += [
                (SHARED, NOTE, URIRef(C2)),
                (SHARED, v.REPLIES_TO, Literal("x")),
                (SHARED, NOTE, Literal("y")),
            ]
        if parts:
            part = draw(st.sampled_from(parts))
            entity = URIRef(draw(st.sampled_from(ENTITIES)))
            odd = draw(st.sampled_from(["none", "two entities", "two classes", "empty", "blank"]))
            stated = any(s == part and p == v.ENTITY_CLASS for s, p, _ in triples)
            # Not on a part with no class: 3 to 4 may move it for one entity and hide the other.
            if odd == "two entities" and stated:
                triples.append((part, v.ENTITY, entity))
            elif odd == "two classes":
                triples.append((part, v.ENTITY_CLASS, v.ANNOTATION))
            elif odd == "empty":
                triples = [t for t in triples if t[0] != part]
            elif odd == "blank":
                node = BNode()
                triples = [tuple(node if t == part else t for t in one) for one in triples]
        found[iri] = triples
    return found


def at_most(examples: int) -> settings:
    """The profile's examples, or ``examples`` if that is less: a wide run stays near a minute."""
    return settings(max_examples=min(settings().max_examples, examples))


@pytest.mark.slow
@at_most(150)
@given(odd_records().filter(comment_slots_name_comments))
def test_odd_records_are_divided_as_placed_divides_them(records):  # INV-2, INV-5, INV-6
    """Probe of D-47: exact terms, each mark in its home graph, and steps that leave nothing to do."""
    data = migrated(records)
    once = in_two_graphs(data)
    assert once == divided(records), "the halves of the placement rule"

    data.graph(STAMPS).set(stamp(RP, "3"))  # without the guard of the stamp
    migrate_dataset(data, TOOLKIT, STAMPS, registry=REGISTRY)
    assert in_two_graphs(data) == once, "the steps find nothing in what they left"


async def _read(records: dict[str, Record], *, migrate: bool) -> list:
    store = FakeStore()
    await store.create_dataset(FAKE_DATABASE)
    await put_dataset(store, FAKE_DATABASE, at_version_three(records))
    if migrate:
        await migrate_database(store, FAKE_DATABASE, TOOLKIT, STAMPS, registry=REGISTRY)
    async with opened(store) as session:
        return await every_activity(session)


@pytest.mark.slow
@at_most(60)  # two stores and ten reads each
@given(small_records())
def test_any_stored_records_read_as_before_the_migration(records):  # INV-3
    before = asyncio.run(_read(records, migrate=False))
    assert asyncio.run(_read(records, migrate=True)) == before, "the same activities"


def test_the_records_of_a_policy_of_its_own_are_divided_alike():
    """The provenance graph on another host, its name with no word of the default layout."""
    name = "https://records.example/t-1/log"

    def spelt(term):
        renamed = str(term).replace(PROVENANCE, name)
        return URIRef(renamed) if isinstance(term, URIRef) else term

    data = Dataset()
    for *triple, graph in at_version_three(STORED).quads():
        data.graph(spelt(graph)).add(tuple(map(spelt, triple)))
    migrate_dataset(data, TOOLKIT, STAMPS, registry=REGISTRY)

    halves = (set(data.graph(URIRef(name))), set(data.graph(URIRef(f"{name}/comments"))))
    wanted = tuple({tuple(map(spelt, t)) for t in half} for half in divided(STORED))
    assert halves == wanted, "the sibling is found from the graph's own name"


@pytest.mark.parametrize("graph", [LOADED, PROVENANCE], ids=["a loaded file", "the graph itself"])
def test_only_a_registry_says_that_a_graph_is_listed(graph):
    """Found CAG3-T1: ``rp:kind`` of the provenance graph, stated where the registry is not."""
    listing = (PROVENANCE, v.REGISTRY_KIND, Literal("x"))
    data = migrated({REPLY: RECORDS[REPLY]}, (graph, listing))
    kept, apart = divided({REPLY: RECORDS[REPLY]})
    if graph == PROVENANCE:
        kept.add(listing)
    assert in_two_graphs(data) == (kept, apart), "the record is divided whatever that graph states"


@pytest.mark.parametrize("way", ["tenant", "application", "restore"])
async def test_the_library_names_the_registry_of_each_database_it_migrates(way):
    """D-54: without it, what the loaded file states makes every step pass over the records."""
    at_three = ((TOOLKIT_SCHEMA, "3"), (LIBRARY_SCHEMA, "1"))
    world = await make_world(iris_of(SETTINGS), SETTINGS, at_three)
    owner, database = world.tenant, world.database
    if way == "application":
        await world.tenancy.ensure_application_database()
        owner, database = world.tenancy.application, world.tenancy.application_database
    await put_records(world.store, database, owner)
    loaded = Graph()
    loaded.add((world.iris.provenance(owner), v.REGISTRY_KIND, Literal("x")))
    await world.store.put_graph(database, world.iris.mint_loaded_graph(owner, owner), loaded)

    if way == "tenant":
        assert not await migrate_tenants(world.tenancy, world.store, TOY_CHAINS), "none set aside"
    elif way == "application":
        await migrate_shared(world.tenancy, world.store, TOY_CHAINS)
    else:
        data = await dumped(world)
        world = await make_world(iris_of(SETTINGS), SETTINGS)
        owner = (await restored(world, data)).id
        database = (await world.tenancy.records.get(owner))[0].database_name

    found = await quads_held(world.store, database)
    homes = {q[0] for q in found if q[2:] == (str(v.ENTITY_CLASS), str(v.ANNOTATION))}
    apart = str(comment_activities(world.iris.provenance(owner)))
    assert homes == {apart}, "every comment part is in the comment activity graph"


def _part_of_add() -> URIRef:
    return next(o for _, p, o in RECORDS[ADD] if p == v.HAS_GENERATION)


@pytest.mark.parametrize("made", [(C2,), (B1,)], ids=["comment-only", "comment-command"])
def test_a_slot_naming_a_part_of_another_record_leaves_that_part_in_place(made):
    """Found CAG3-T2: a skolem IRI that a slot names need not be a nested value of the record."""
    own = ((NOTE, str(_part_of_add())),)
    records = {
        ADD: RECORDS[ADD],
        REPLY: record(REPLY, 6, made=made, types=(v.POST_REPLY,), own=own),
    }
    assert in_two_graphs(migrated(records)) == divided(records), "the part stays with its link"


@pytest.mark.parametrize("made", [(C2,), (B1,)], ids=["comment-only", "comment-command"])
def test_a_slot_naming_a_delegation_of_another_record_leaves_it_in_place(made):
    """D-49: a delegation is another record's too; it stays with the link from its agent."""
    served = record(ADD, 1, made=(B1,), agent=SERVICE)
    node = next(o for _, p, o in served if p == PROV.qualifiedDelegation)
    reply = record(REPLY, 6, made=made, types=(v.POST_REPLY,), own=((NOTE, str(node)),))
    records = {ADD: served, REPLY: reply}
    assert in_two_graphs(migrated(records)) == divided(records), "the delegation stays"


def test_a_nested_value_naming_a_comment_only_activity_stays_with_its_record():
    """Found CAG3-T2: not every node with ``prov:hadActivity`` is a delegation."""
    node = nested_node("influence")
    nested = [(URIRef(ADD), NOTE, node), (node, PROV.hadActivity, URIRef(REPLY))]
    records = {ADD: [*RECORDS[ADD], *nested], REPLY: RECORDS[REPLY]}
    assert in_two_graphs(migrated(records)) == divided(records), "the book's record stays whole"


# -- a dump whose graphs are not what they should be -------------------------------------------------


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust")
async def test_a_foreign_graph_that_the_steps_empty_is_still_refused():
    """The graphs are checked after the migration, which moves all this graph holds."""
    old = await make_world(
        iris_of(SETTINGS), SETTINGS, ((TOOLKIT_SCHEMA, "3"), (LIBRARY_SCHEMA, "1"))
    )
    lines = Dataset()
    for triple in record(REPLY, 6, made=(C2,), types=(v.POST_REPLY,)):
        lines.graph(URIRef("http://elsewhere.example/g")).add(triple)
    foreign = lines.serialize(format="nquads").encode()
    data = edited(await dumped(old), GRAPHS, lambda nq: nq + foreign)

    reason = await refused(await make_world(iris_of(SETTINGS), SETTINGS), data)

    assert "http://elsewhere.example/g/comments" in reason, "by the name the steps gave it"


@pytest.mark.spec("rp-tenancy", "A restore refuses a dump it cannot trust")
async def test_a_restore_goes_by_the_stamp_of_the_dump_and_not_by_its_layout():
    """D-51: the stamp says 4, so no step runs, and a record laid out as at version 3 is taken as it is.

    Such a dump is made by hand only.
    """
    world = await make_world(iris_of(SETTINGS), SETTINGS)
    lines = Dataset()
    for triple in record(REPLY, 6, made=(C2,), types=(v.POST_REPLY,)):
        lines.graph(world.iris.provenance(world.tenant)).add(triple)
    whole = lines.serialize(format="nquads").encode()
    data = edited(await dumped(world), GRAPHS, lambda nq: nq + whole)

    new = (await restored(world, data)).id

    database = (await world.tenancy.records.get(new))[0].database_name
    kept = world.iris.provenance(new)
    rows = await world.store.query(
        database,
        f"SELECT ?s WHERE {{ GRAPH <{kept}> {{ ?s <{v.ENTITY_CLASS}> <{v.ANNOTATION}> }} }}",
    )
    assert len(list(rows)) == 1, "the comment part is where the dump had it"
