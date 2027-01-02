"""A tenant at version 3 whose activity records are whole in the provenance graph, and where version 4 keeps them.

Not collected as tests; the unit and the integration tests of the migration from 3 to 4 import from here
(comment-activity-graph task 3.6). The expected division is computed by ``placed``, the rule of a new
record, from the same statements the tenant holds.
"""

from datetime import UTC, datetime, timedelta
from pathlib import Path

from rdflib import Dataset, Graph, Literal, URIRef
from rdflib.namespace import PROV

from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.migrations.services.migrations import chain_of, with_classes
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.provenance.services.record_placement import placed
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.vocabulary import TOOLKIT_MIGRATIONS, metamodel
from rdf_persistence.tenancy.services.migration_runner import migrate_dataset
from tests.migration_helpers import ALL, RP, STAMPS, stamp
from tests.toy import TENANT
from tests.unit.activity_helpers import B1, BOOK, PROVENANCE
from tests.unit.activity_records import (
    ADD,
    C1,
    C2,
    C3,
    COMMENTS,
    NOTE,
    RECORDS,
    SERVICE,
    T0,
    Record,
    nested_node,
    record,
)

TOOLKIT = [chain_of(metamodel(), TOOLKIT_MIGRATIONS)]
REGISTRY = DEFAULT_IRIS.registry(TENANT)
EXAMPLES = Path(__file__).parents[3] / "docs/modules/ROOT/examples"
COPY = URIRef(f"{TENANT}/copies/1")  # a registered aggregate
B2, X1, X2 = (f"https://example.org/x/{n}" for n in range(3))
CHANGED, NESTED, SERVED, STORELESS, PARTLESS, EXTENDED, CLASSLESS, NAMING = (
    f"urn:uuid:a{n}c0f5f4-8d0a-4c1e-9d55-0e5bb1b6c001" for n in range(8)
)
DEEP = (nested_node("deep"), NOTE, Literal("two levels deep"))  # the migration does not reach it
_BOOK, _COMMENT = str(BOOK), str(v.ANNOTATION)
_OWN_COMMAND = URIRef("https://example.org/ns/PostReview")


def shipped(name: str, placeholder: str, value: str) -> str:
    """The shipped update ``name`` of the way back, with its one placeholder filled."""
    text = (EXAMPLES / name).read_text("utf-8")
    assert placeholder in text, f"{name} has the placeholder {placeholder}"
    return text.replace(placeholder, value)


def _nested(iri: str, *more: Triple, **fields) -> Record:
    """A record that also states a nested value of its own slot, and ``more``."""
    node = nested_node(iri[-36:])
    fields["own"] = (*fields.get("own", ()), (NOTE, str(node)))
    return [*record(iri, 8, **fields), (node, NOTE, Literal("a nested value")), *more]


STORED: dict[str, Record] = {
    **RECORDS,  # worked examples 1 to 4 and a removed comment
    CHANGED: record(  # worked example 5, and an entity that stops being a comment
        CHANGED,
        8,
        made=(B1, X1, X2),
        ended=(B1, X1, X2),
        classes={B1: _BOOK, X1: _COMMENT, X2: _BOOK},
        was={X1: _BOOK, X2: _COMMENT},
    ),
    NESTED: _nested(
        NESTED,
        (nested_node(NESTED[-36:]), NOTE, DEEP[0]),
        DEEP,
        made=(C3,),
        types=(v.POST_COMMENT,),
        agent=SERVICE,
    ),
    SERVED: _nested(
        SERVED,
        made=(B1, C2),
        ended=(B1,),
        types=(v.POST_REPLY,),
        own=((v.USED, B1), (v.REPLIES_TO, C1)),
        agent=SERVICE,
    ),
    STORELESS: _nested(
        STORELESS,
        made=(B1,),
        ended=(B1,),
        types=(v.POST_REPLY,),
        own=((v.USED, B1), (v.REPLIES_TO, C1)),
    ),
    PARTLESS: record(PARTLESS, 9, types=(v.POST_COMMENT,), own=((v.USED, B1),)),
    # the class of the extension has the IRI of the toolkit's comment
    EXTENDED: record(EXTENDED, 9, made=(C3,), types=(_OWN_COMMAND, v.POST_COMMENT)),
    CLASSLESS: record(CLASSLESS, 9, made=(B1, B2), classes={B1: _BOOK, B2: None}),
    NAMING: record(NAMING, 9, made=(B1,), types=(v.ADD,), own=((v.USED, C1), (NOTE, B1))),
}
RELAYED = tuple(STORED)[::2]  # the others are pending

# An application's own class below Comment, the chain of a service whose schema has it, the chain of
# version 4, and the records where every comment states that class.
REMARK = URIRef("https://example.org/ns/library#Remark")
WITH_REMARK = [with_classes(TOOLKIT[0], v.ANNOTATION, [REMARK])]
TO_VERSION_FOUR = [(TOOLKIT[0][0], tuple(part[:-1] for part in TOOLKIT[0][1]))]
REMARKS: dict[str, Record] = {
    iri: [(s, p, REMARK if (p, o) == (v.ENTITY_CLASS, v.ANNOTATION) else o) for s, p, o in triples]
    for iri, triples in STORED.items()
}

type Quads = frozenset[tuple]


def _mark(records: dict[str, Record], iri: str) -> Triple:
    at = Literal(T0 + timedelta(minutes=list(records).index(iri)))
    return URIRef(iri), v.RELAYED_AT if iri in RELAYED else v.PENDING_SINCE, at


def at_version_three(records: dict[str, Record]) -> Dataset:
    """The tenant's database: the ``records``, a registered aggregate that holds a copy of every
    statement about a part, the registry and the stamp."""
    data = Dataset()
    for iri, triples in records.items():
        for triple in (*triples, _mark(records, iri)):
            data.graph(PROVENANCE).add(triple)
            if triple[1] in (v.ENTITY, v.ENTITY_CLASS):
                data.graph(COPY).add(triple)
    data.graph(REGISTRY).add((COPY, v.REGISTRY_KIND, v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]))
    data.graph(STAMPS).add(stamp(RP, "3"))
    return data


def at_version_four(records: dict[str, Record]) -> Dataset:
    """The same database as the step from 3 to 4 leaves it."""
    data = at_version_three(records)
    migrate_dataset(data, TO_VERSION_FOUR, STAMPS, registry=REGISTRY)
    return data


def divided(records: dict[str, Record], *classes: URIRef) -> tuple[set[Triple], set[Triple]]:
    """What the two graphs hold of ``records`` once migrated: the halves of ``placed`` with the mark in
    the home graph, but for what D-7 names: a statement naming a comment of another record goes,
    ``prov:actedOnBehalfOf`` stays, and so does a value nested two levels deep. ``classes`` are the
    application's own comment classes."""
    stored, apart, comments = set(), set(), set()
    known = {v.ANNOTATION, *classes}
    for iri, triples in records.items():
        halves = placed(triples, frozenset(classes))
        stored |= {*triples, _mark(records, iri)}
        apart |= {*halves.apart, *([_mark(records, iri)] if halves.home_is_apart else [])}
        stating = {s for s, p, _ in triples if p == v.ENTITY_CLASS}
        classed = {s for s, p, o in triples if p == v.ENTITY_CLASS and o in known}
        comments |= {
            o for s, p, o in triples if p == v.ENTITY and (s in classed or s not in stating)
        }
    apart |= {t for t in stored if t[2] in comments and t[1] != v.ENTITY}
    apart -= {t for t in stored if t[1] == PROV.actedOnBehalfOf or t == DEEP}
    return stored - apart, apart


def comparable(graph: object, triple: tuple) -> tuple:
    """A statement as every store gives it back: a literal by its value, as a store may write a time anew."""
    s, p, o = triple
    return str(graph), str(s), str(p), o.toPython()


def quads_of(data: Dataset) -> Quads:
    return frozenset(comparable(g, (s, p, o)) for s, p, o, g in data.quads())


def expected_quads(records: dict[str, Record], *classes: URIRef) -> Quads:
    """The whole database once migrated: the two graphs, and all else but the stamp as it was."""
    before = at_version_three(records)
    kept, apart = divided(records, *classes)
    return frozenset(
        [
            *(q for q in quads_of(before) if q[0] in (str(COPY), str(REGISTRY))),
            comparable(STAMPS, stamp(RP, metamodel().schema.version)),
            *(comparable(PROVENANCE, t) for t in kept),
            *(comparable(COMMENTS, t) for t in apart),
        ]
    )


async def put_dataset(store: Store, database: str, data: Dataset) -> None:
    for graph in data.graphs():
        if len(graph):
            await store.put_graph(database, URIRef(str(graph.identifier)), graph)


async def put_records(store: Store, database: str, tenant: str) -> None:
    """Store the records of ``STORED`` as version 3 keeps them, whole in the provenance graph of ``tenant``."""
    held = Graph()
    for triple in at_version_three(STORED).graph(PROVENANCE):
        held.add(
            tuple(URIRef(t.replace(TENANT, tenant)) if isinstance(t, URIRef) else t for t in triple)
        )
    await store.put_graph(database, URIRef(PROVENANCE.replace(TENANT, tenant)), held)


async def quads_held(store: Store, database: str) -> Quads:
    rows = await store.query(database, ALL)
    return frozenset(comparable(g, (s, p, o)) for g, s, p, o in rows)


def renamed(quads: Quads, *names: tuple[str, str]) -> Quads:
    """``quads`` with each ``(old, new)`` name replaced in every term, in the order given."""

    def spelt(term: object) -> object:
        for old, new in names:
            term = term.replace(old, new) if isinstance(term, str) else term
        return term

    return frozenset(tuple(spelt(t) for t in quad) for quad in quads)


def in_the_two_graphs(quads: Quads) -> Quads:
    """The activity records among ``quads``, without the marks: a restore drops them."""
    marks = {str(p) for p in v.RELAY_PLUMBING}
    return frozenset(q for q in quads if "/provenance" in q[0] and q[2] not in marks)


async def every_activity(session: Session, book: str = B1) -> list:
    """The activities ``Outbox`` gives: the pending ones, those relayed after ``ADD`` and the
    history of ``book`` and of two comments."""

    def statements(graph: Graph) -> Quads:
        return frozenset(comparable("", t) for t in graph)

    outbox = session.outbox
    found: list = [[(i, statements(g)) for i, g in await outbox.pending_activities()]]
    now = datetime(2026, 11, 16, tzinfo=UTC)
    relayed = await outbox.relayed_since(ADD, timedelta(days=7), now) or []
    found.append([(i, statements(g)) for i, g in relayed])
    for entity in (book, C1, C3):
        history, selected = await outbox.history(entity, limit=20, offset=0)
        found.append(({i: statements(g) for i, g in history.items()}, selected))
    return found
