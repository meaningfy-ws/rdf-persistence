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
OWN_CLASS = "https://example.org/ns/library#Remark"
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

    [node] = part_of(triples, C2)
    expected = [t for t in triples if node in (t[0], t[2]) or says_the_command(t)]
    assert found.apart == expected, "the reply's part, its link and what the command says"
    assert found.kept == [t for t in triples if t not in expected], "all else stays"
    assert not found.home_is_apart, "the provenance graph is its home"


def says_the_command(triple: Triple) -> bool:
    """Whether ``triple`` states a type of a comment command or one of the two slots of a reply."""
    _, p, o = triple
    return p in (v.USED, v.REPLIES_TO) or (p == RDF.type and o in (v.POST_COMMENT, v.POST_REPLY))


@pytest.mark.spec("rp-messages", REQUIREMENT, "an entity that becomes or stops being a comment")
def test_both_parts_of_an_entity_whose_class_changes_go_apart():  # worked example 5
    changed = "https://example.org/x/1"
    triples = record(
        [(BOOK, BOOK_CLASS), (changed, ANNOTATION)], [(BOOK, BOOK_CLASS), (changed, BOOK_CLASS)]
    )
    nodes = part_of(triples, changed)
    assert len(nodes) == 2, "a part of each class"

    found = placed(triples)

    expected = [t for t in triples if nodes & {t[0], t[2]}]
    assert found.apart == expected, "the two parts whole, with their links"
    assert found.kept == [t for t in triples if t not in expected], "the book's parts stay"
    assert not found.home_is_apart, "the provenance graph is its home"


@pytest.mark.spec(
    "rp-messages", REQUIREMENT, "a comment command whose transaction stores no comment"
)
def test_a_comment_command_with_no_comment_part_goes_apart():
    triples = record(
        [(BOOK, BOOK_CLASS)],
        [(BOOK, BOOK_CLASS)],
        types=(v.POST_REPLY,),
        agent=SERVICE,
        own=((v.USED, URIRef(BOOK)), (v.REPLIES_TO, C1)),
    )

    found = placed(triples)

    assert found.apart == [t for t in triples if says_the_command(t)], "what the command says"
    assert found.kept == [t for t in triples if not says_the_command(t)], (
        "the activity, the book's parts and the delegation statements stay"
    )
    assert not found.home_is_apart, "the provenance graph is its home"


@pytest.mark.spec(
    "rp-messages", REQUIREMENT, "a comment command in a transaction that replaces a book"
)
def test_what_an_application_adds_to_a_comment_command_goes_apart():
    inner, deeper = BNode(), BNode()
    own_type = URIRef("https://example.org/ns/PostReview")
    triples = record(
        [(BOOK, BOOK_CLASS)], types=(own_type, v.POST_COMMENT), own=((NOTE, inner),), agent=SERVICE
    )
    nested = [(inner, NOTE, deeper), (deeper, NOTE, Literal("x"))]

    found = placed(triples + nested)

    assert found.apart == [
        (SUBJECT, RDF.type, own_type),
        (SUBJECT, RDF.type, v.POST_COMMENT),
        (SUBJECT, NOTE, inner),
        *nested,
    ], "its type, its own slot and the nested values, at any depth"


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
    ("cls", "given", "apart"),
    [
        (None, (), True),
        (ANNOTATION, (), True),
        (OWN_CLASS, (OWN_CLASS,), True),
        (OWN_CLASS, (), False),
        (ANNOTATION, (OWN_CLASS,), True),
    ],
    ids=[
        "no-class",
        "an-application-aggregate-typed-annotation",
        "a-comment-class-of-the-application",
        "a-class-not-given",
        "an-annotation-beside-a-given-class",
    ],
)
def test_the_class_in_the_part_decides(cls, given, apart):
    triples = record([(BOOK, BOOK_CLASS), ("https://example.org/own/1", cls)])
    [node] = part_of(triples, "https://example.org/own/1")

    found = placed(triples, {URIRef(c) for c in given})

    assert any(s == node for s, _, _ in found.apart) is apart, "placed by the class in the part"
    assert any(s == node for s, _, _ in found.kept) is not apart, "and in one graph only"


@st.composite
def records(draw) -> list[Triple]:
    """A record of any mix of comment, other and classless parts, under links of both kinds, where
    two parts may have one entity, with slots of any command and a nested value."""
    entities = [f"https://example.org/e/{n}" for n in range(3)]
    parts = st.lists(
        st.tuples(st.sampled_from(entities), st.sampled_from([ANNOTATION, BOOK_CLASS, None])),
        max_size=3,
    )
    nested = BNode()
    slots = st.sampled_from([v.REPLIES_TO, v.TRANSITION_COMMENT, v.USED, NOTE])
    named = st.sampled_from([*map(URIRef, entities), C1, nested])
    types = draw(st.lists(st.sampled_from([v.POST_COMMENT, v.POST_REPLY, v.TRANSITION])))
    triples = record(
        draw(parts),
        draw(parts),
        types=tuple(types),
        agent=draw(st.sampled_from([None, SERVICE])),
        own=tuple(draw(st.lists(st.tuples(slots, named)))),
    )
    if any(o == nested for _, _, o in triples):
        triples.append((nested, NOTE, Literal("x")))
    if draw(st.booleans()):
        triples = skolemised(URIRef("https://example.org/provenance"), triples)
    return triples


@given(records())
def test_the_two_halves_partition_the_record(triples):  # INV-2
    links = (v.HAS_GENERATION, v.HAS_INVALIDATION)
    parts = {o for _, p, o in triples if p in links}
    others = {s for s, p, o in triples if p == v.ENTITY_CLASS and o != v.ANNOTATION}
    comments = {o for s, p, o in triples if p == v.ENTITY and s not in others}
    comment_parts = {s for s, p, o in triples if p == v.ENTITY and o in comments}

    found = placed(triples)

    assert not set(found.kept) & set(found.apart), "no statement is in both graphs"
    assert Counter(found.kept + found.apart) == Counter(triples), "together they are the record"
    for part in parts:
        halves = [any(part in (s, o) for s, _, o in half) for half in (found.kept, found.apart)]
        assert halves.count(True) == 1, "a part and its link are in one graph"
    if parts and comment_parts == parts:
        assert (found.kept, found.home_is_apart) == ([], True), "a comment-only record goes whole"
        return
    assert not found.home_is_apart, "any other record is at home in the provenance graph"
    assert (SUBJECT, RDF.type, v.ACTIVITY) in found.kept, "and is an activity there"
    for s, p, o in found.kept:
        assert s not in comment_parts, "no statement of a comment part stays"
        assert o not in comment_parts | comments, "nothing stays that points at a comment"
        assert p not in (v.REPLIES_TO, v.TRANSITION_COMMENT), "no comment predicate stays"
    if {v.POST_COMMENT, v.POST_REPLY} & {o for _, p, o in triples if p == RDF.type}:
        types = {o for s, p, o in found.kept if s == SUBJECT and p == RDF.type}
        assert types == {v.ACTIVITY}, "no other type of a comment command stays"
        assert not {v.USED, NOTE} & {p for _, p, _ in found.kept}, "nor a slot or a nested value"
        return
    for s, p, o in found.apart:
        assert (
            s in comment_parts
            or o in comment_parts | comments
            or p in (v.REPLIES_TO, v.TRANSITION_COMMENT)
        ), "of any other record only the comment statements go"
