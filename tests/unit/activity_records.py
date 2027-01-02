"""Stored activity records built in code: the worked examples of comment-activity-graph and others.

The tests of ``Outbox`` over two graphs and of the migration to version 4 use them, from more than
one theme and tier, so they sit at the root of the unit tests.
"""

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta

from hypothesis import strategies as st
from rdflib import Literal, URIRef

from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.iris.domain.layout import comment_activities
from rdf_persistence.persistence.services.stored_triples import skolemised
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Activity,
    Generation,
    Invalidation,
)
from rdf_persistence.provenance.services.provenance import activity_triples
from rdf_persistence.schema.services import vocabulary as v
from tests.toy import ADA
from tests.unit.activity_helpers import B1, BOOK, PROVENANCE

COMMENTS = comment_activities(PROVENANCE)
SERVICE = "https://example.org/service"
C1, C2, C3 = (f"https://example.org/comment/{n}" for n in (1, 2, 3))
# The order of the IRIs is not the order of the starts.
REMOVAL, MOVE, ADD, REPLY, JOINED = (
    f"urn:uuid:{n}c0f5f4a-8d0a-4c1e-9d55-0e5bb1b6c001" for n in range(1, 6)
)
T0 = datetime(2026, 11, 14, 10, tzinfo=UTC)
NOTE = URIRef("https://example.org/ns/note")

type Record = list[Triple]


def record(
    iri: str,
    start: int | None,
    *,
    made: tuple[str, ...] = (),
    ended: tuple[str, ...] = (),
    types: tuple[URIRef, ...] = (),
    own: tuple[tuple[URIRef, str], ...] = (),
    agent: str | None = None,
    classes: Mapping[str, str | None] | None = None,
    was: Mapping[str, str | None] | None = None,
) -> Record:
    """The stored statements of one record; ``start`` in minutes, none for a record with no start.
    ``classes`` are those of the entities; without it ``B1`` is a book and any other a comment.
    ``was`` are the classes the ``ended`` parts name where they differ."""

    def parts(kind, entities, stated):
        return [
            kind(
                activity=iri,
                at_time=T0,
                entity=e,
                entity_class=stated[e] if stated else str(BOOK if e == B1 else v.ANNOTATION),
                entity_version="v",
            )
            for e in entities
        ] or None

    activity = Activity(
        id=iri,
        started_at_time=T0 + timedelta(minutes=start or 0),
        ended_at_time=T0,
        was_associated_with=[ADA, *([agent] if agent else [])],
        service_agent=agent,
        generations=parts(Generation, made, classes),
        invalidations=parts(Invalidation, ended, {**classes, **(was or {})} if classes else None),
    )
    stated = activity_triples(activity, [v.ACTIVITY, *types], principal=ADA)
    stated += [(URIRef(iri), p, URIRef(o)) for p, o in own]
    return [
        t for t in skolemised(PROVENANCE, stated) if start is not None or t[1] != v.ACTIVITY_STARTED
    ]


RECORDS = {
    ADD: record(ADD, 5, made=(B1,), types=(v.ADD,)),  # worked example 3
    MOVE: record(  # worked example 2; it starts when ADD does
        MOVE,
        5,
        made=(B1, C1),
        ended=(B1,),
        types=(v.TRANSITION,),
        own=((v.USED, B1), (v.TRANSITION_COMMENT, C1)),
    ),
    REPLY: record(  # worked example 1
        REPLY,
        6,
        made=(C2,),
        types=(v.POST_REPLY,),
        own=((v.USED, B1), (v.REPLIES_TO, C1)),
        agent=SERVICE,
    ),
    JOINED: record(  # worked example 4
        JOINED,
        None,
        made=(B1, C3),
        ended=(B1,),
        types=(v.POST_REPLY,),
        own=((v.USED, B1), (v.REPLIES_TO, C1)),
    ),
    REMOVAL: record(REMOVAL, 7, ended=(C1,), types=(v.REMOVE,)),
}

ENTITIES = (B1, "https://example.org/book/2", C1, C2)
CLASSES = st.sampled_from([str(v.ANNOTATION), str(BOOK), None])


def nested_node(name: str) -> URIRef:
    """The stored name of a nested value of a record."""
    return URIRef(f"{PROVENANCE}/.well-known/genid/{name}")


def comment_slots_name_comments(records: Mapping[str, Record]) -> bool:
    """Whether no comment slot names a nested value in a record with a part that is not of the class
    ``oa:Annotation``. No command has such a value: the slot names a comment. The step from 3 to 4
    takes such a record for a mixed one and parts the value from the slot, so the next cannot tell
    whose it is."""
    slots, links = (v.REPLIES_TO, v.TRANSITION_COMMENT), (v.HAS_GENERATION, v.HAS_INVALIDATION)
    for triples in records.values():
        known = {s for s, p, o in triples if (p, o) == (v.ENTITY_CLASS, v.ANNOTATION)}
        if any(p in slots and "/genid/" in o for _, p, o in triples) and any(
            p in links and o not in known for _, p, o in triples
        ):
            return False
    return True


@st.composite
def small_records(draw, *more: str) -> dict[str, Record]:
    """One to three records over the same few entities, whose class may differ from one record to
    the next and between the two parts of one record, with equal and missing starts, slots that
    name any entity and a nested value. ``more`` are classes beside those of ``CLASSES``."""
    any_class = CLASSES | st.sampled_from(more) if more else CLASSES
    found = {}
    for n, iri in enumerate((ADD, MOVE, REPLY)[: draw(st.integers(1, 3))]):
        node = nested_node(str(n))
        entities = st.sampled_from(ENTITIES)
        classes = draw(st.dictionaries(entities, any_class, min_size=1, max_size=3))
        kinds = {e: draw(st.sampled_from(["made", "ended", "both"])) for e in classes}
        named = st.tuples(
            st.sampled_from([v.USED, v.REPLIES_TO, v.TRANSITION_COMMENT, NOTE]),
            st.sampled_from([*ENTITIES, str(node)]),
        )
        own = tuple(draw(st.sets(named, max_size=3)))
        triples = record(
            iri,
            draw(st.sampled_from([None, 0, 1])),
            made=tuple(e for e in classes if kinds[e] != "ended"),
            ended=tuple(e for e in classes if kinds[e] != "made"),
            types=tuple(draw(st.sets(st.sampled_from([v.TRANSITION, v.POST_REPLY])))),
            own=own,
            agent=draw(st.sampled_from([None, SERVICE])),
            classes=classes,
            was={e: draw(any_class) for e in classes},
        )
        if any(o == str(node) for _, o in own):  # a nested value is one that the record names
            triples += [(node, NOTE, URIRef(C1)), (node, NOTE, Literal("x"))]
        found[iri] = triples
    return found
