"""``placed``: which statements of a record go to the comment activity graph (D-2, INV-2)."""

from collections import Counter
from datetime import UTC, datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st
from rdflib import RDF, BNode, Literal, URIRef

from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.persistence.services.stored_triples import skolemised
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Activity,
    Generation,
    Invalidation,
)
from rdf_persistence.provenance.services.provenance import activity_triples
from rdf_persistence.provenance.services.record_placement import placed
from rdf_persistence.schema.services import vocabulary as v

REQUIREMENT = (
    "The record of a commit is kept across the provenance graph and the comment activity graph"
)
pytestmark = pytest.mark.spec("rp-messages", REQUIREMENT)

ACT = "urn:uuid:5c0f5f4a-8d0a-4c1e-9d55-0e5bb1b6c001"
ADA, SERVICE = "https://example.org/ada", "https://example.org/service"
BOOK = "https://example.org/book/1"
C1, C2 = URIRef("https://example.org/comment/1"), URIRef("https://example.org/comment/2")
BOOK_CLASS, ANNOTATION = "https://example.org/ns/library#Book", str(v.ANNOTATION)
NOTE = URIRef("https://example.org/ns/note")
T0 = datetime(2026, 11, 14, 10, tzinfo=UTC)
SUBJECT = URIRef(ACT)

type Part = tuple[str, str | None]  # (entity, class)


def record(
    generations: list[Part] = (),
    invalidations: list[Part] = (),
    *,
    types: tuple[URIRef, ...] = (),
    agent: str | None = None,
    own: tuple[tuple[URIRef, object], ...] = (),
) -> list[Triple]:
    """The triples of one record as a commit states them, with the served command's own slots."""

    def parts(kind, found):
        return [
            kind(activity=ACT, at_time=T0, entity=e, entity_class=c, entity_version="v")
            for e, c in found
        ] or None

    activity = Activity(
        id=ACT,
        started_at_time=T0,
        ended_at_time=T0,
        was_associated_with=[ADA, *([agent] if agent else [])],
        service_agent=agent,
        generations=parts(Generation, generations),
        invalidations=parts(Invalidation, invalidations),
    )
    stated = activity_triples(activity, [v.ACTIVITY, *types], principal=ADA)
    return stated + [(SUBJECT, p, o) for p, o in own]


def part_of(triples: list[Triple], entity: object) -> set:
    return {s for s, p, o in triples if p == v.ENTITY and str(o) == str(entity)}


@pytest.mark.spec("rp-messages", REQUIREMENT, "a comment-only record")
def test_a_comment_only_record_is_placed_whole_apart():  # worked example 1
    triples = record(
        [(str(C2), ANNOTATION)],
        types=(v.POST_REPLY,),
        agent=SERVICE,
        own=((v.USED, URIRef(BOOK)), (v.REPLIES_TO, C1)),
    )

    found = placed(triples)

    assert found.kept == [], "nothing stays in the provenance graph"
    assert found.apart == triples, "the delegation statements go with the record"
    assert found.home_is_apart, "the comment activity graph is its home"


@pytest.mark.spec("rp-messages", REQUIREMENT, "a mixed record")
def test_a_mixed_record_keeps_the_activity_and_the_book_parts():  # worked example 2
    triples = record(
        [(BOOK, BOOK_CLASS), (str(C1), ANNOTATION)],
        [(BOOK, BOOK_CLASS)],
        types=(v.TRANSITION,),
        own=((v.TRANSITION_COMMENT, C1),),
    )
    [node] = part_of(triples, C1)

    found = placed(triples)

    expected = [t for t in triples if node in (t[0], t[2]) or t[2] == C1]
    assert found.apart == expected, "the comment's part, its link and the statement naming it"
    assert found.kept == [t for t in triples if t not in expected], "all else stays"
    assert not found.home_is_apart, "the provenance graph is its home"


@pytest.mark.spec("rp-messages", REQUIREMENT, "a record with no comment")
def test_a_record_with_no_comment_part_stays_whole():  # worked example 3
    triples = record([(BOOK, BOOK_CLASS)], [(BOOK, BOOK_CLASS)], agent=SERVICE)

    found = placed(triples)

    assert (found.kept, found.apart, found.home_is_apart) == (triples, [], False)


@pytest.mark.spec(
    "rp-messages", REQUIREMENT, "a comment command in a transaction that replaces a book"
)
def test_a_comment_command_with_a_replaced_book_leaves_no_comment_statement():  # worked example 4
    triples = record(
        [(BOOK, BOOK_CLASS), (str(C2), ANNOTATION)],
        [(BOOK, BOOK_CLASS)],
        types=(v.POST_COMMENT, v.POST_REPLY),
        own=((v.USED, URIRef(BOOK)), (v.REPLIES_TO, C1)),
    )

    found = placed(triples)

    left = {t for _, p, o in found.kept for t in (p, o)}
    assert not left & {v.POST_COMMENT, v.POST_REPLY, v.REPLIES_TO}, "no comment statement stays"
    assert (SUBJECT, v.USED, URIRef(BOOK)) in found.kept, "the command's other slot stays"
    assert (SUBJECT, RDF.type, v.ACTIVITY) in found.kept, "the record stays an activity there"


@pytest.mark.parametrize(
    ("other", "goes"),
    [([(BOOK, BOOK_CLASS)], False), ([], True)],
    ids=["mixed", "comment-only"],
)
def test_a_nested_value_goes_only_with_a_comment_only_record(other, goes):
    node = BNode()
    nested = [(SUBJECT, NOTE, node), (node, NOTE, Literal("x"))]
    triples = record([*other, (str(C1), ANNOTATION)]) + nested

    apart = placed(triples).apart

    assert [t in apart for t in nested] == [goes, goes], "the nested value follows its record"


@pytest.mark.spec("rp-messages", REQUIREMENT, "the class in the part decides")
@pytest.mark.parametrize(
    ("cls", "apart"),
    [(None, False), (ANNOTATION, True)],
    ids=["no-class", "an-application-aggregate-typed-annotation"],
)
def test_the_class_in_the_part_decides(cls, apart):
    triples = record([(BOOK, BOOK_CLASS), ("https://example.org/own/1", cls)])
    [node] = part_of(triples, "https://example.org/own/1")

    found = placed(triples)

    assert any(s == node for s, _, _ in found.apart) is apart, "placed by the class in the part"
    assert any(s == node for s, _, _ in found.kept) is not apart, "and in one graph only"


@st.composite
def records(draw) -> list[Triple]:
    """A record of any mix of comment, other and classless parts, under links of both kinds."""
    classes = st.lists(st.sampled_from([ANNOTATION, BOOK_CLASS, None]), max_size=3)
    made, ended = draw(classes), draw(classes)
    parts = [(f"https://example.org/e/{n}", c) for n, c in enumerate(made + ended)]
    comments = [URIRef(e) for e, c in parts if c == ANNOTATION] or [C1]
    named = st.sampled_from([*comments, C2])
    own = draw(
        st.lists(st.tuples(st.sampled_from([v.REPLIES_TO, v.TRANSITION_COMMENT, NOTE]), named))
    )
    types = draw(st.lists(st.sampled_from([v.POST_COMMENT, v.POST_REPLY, v.TRANSITION])))
    triples = record(
        parts[: len(made)],
        parts[len(made) :],
        types=tuple(types),
        agent=draw(st.sampled_from([None, SERVICE])),
        own=tuple(own),
    )
    if draw(st.booleans()):
        triples = skolemised(URIRef("https://example.org/provenance"), triples)
    return triples


@given(records())
def test_the_two_halves_partition_the_record(triples):  # INV-2
    links = (v.HAS_GENERATION, v.HAS_INVALIDATION)
    parts = {o for _, p, o in triples if p in links}
    comment_parts = {
        s for s, p, o in triples if s in parts and (p, o) == (v.ENTITY_CLASS, v.ANNOTATION)
    }
    comments = {o for s, p, o in triples if s in comment_parts and p == v.ENTITY}

    found = placed(triples)

    assert not set(found.kept) & set(found.apart), "no statement is in both graphs"
    assert Counter(found.kept + found.apart) == Counter(triples), "together they are the record"
    if not comment_parts:
        assert found.apart == [], "a record with no comment part stays whole"
    elif comment_parts == parts:
        assert (found.kept, found.home_is_apart) == ([], True), "a comment-only record goes whole"
    else:
        assert not found.home_is_apart, "a mixed record is at home in the provenance graph"
        for s, p, o in found.kept:
            assert s not in comment_parts, "no statement of a comment part stays"
            assert o not in comment_parts | comments, "nothing stays that points at a comment"
            assert p not in (v.REPLIES_TO, v.TRANSITION_COMMENT), "no comment predicate stays"
            assert (p, o) not in ((RDF.type, v.POST_COMMENT), (RDF.type, v.POST_REPLY)), (
                "no comment command type stays"
            )
