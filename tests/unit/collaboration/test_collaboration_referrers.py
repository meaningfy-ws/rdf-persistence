"""Collaboration.referrers: who points at a resource, as the caller may read them (PD-3, #78)."""

import pytest
from rdflib import URIRef

from rdf_persistence import Action
from rdf_persistence.collaboration.services import referrer_reads
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import (
    Referrer,
    ReferrerList,
)
from rdf_persistence.core.domain.exceptions import BadQuery, Forbidden, InvalidIri
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import fake_session
from tests.fixtures.library.domain.generated.books import Book
from tests.toy import (
    ADA,
    BOB,
    TENANT,
    TOY_SCHEMA,
    ban,
    book_iri,
    caller,
    dune,
    graph_of,
    held,
    role,
    shelf_iri,
    toy_mapper,
)

pytestmark = pytest.mark.spec(
    "rp-reverse-references", "A session lists the referrers of a resource"
)

B1, B2, B3, B4 = (book_iri(n) for n in (1, 2, 3, 4))
S1, S2, S9 = shelf_iri(1), shelf_iri(2), shelf_iri(9)


async def put(session, model) -> None:
    await session.add_graph(model.id, toy_mapper().to_triples(model))


async def put_book(session, iri: str, **slots: str) -> Book:
    book = dune(iri, chapters=1, **slots)
    await put(session, book)
    return book


def as_ada(collaboration, session=None):
    return collaboration(caller(principal=ADA), held(role("librarian")), session)


def as_bob(collaboration, hidden: str = B2):
    access = held(role("reader", who=BOB), bans=[ban(Action.READ, graph_of(hidden), BOB)])
    return collaboration(caller(principal=BOB), access)


def refs(found: ReferrerList) -> list[tuple[str, str, str]]:
    return [(r.referrer, r.referrer_class, r.referrer_slot) for r in found.referrers or []]


@pytest.mark.spec(
    "rp-reverse-references",
    "A session lists the referrers of a resource",
    "two books on the same shelf",
)
async def test_a_resource_lists_the_aggregates_that_point_at_it_by_slot(toy_session, collaboration):
    await put_book(toy_session, B1, shelf=S1)
    await put_book(toy_session, B2, shelf=S1)
    await put_book(toy_session, B3, shelf=S2)
    found = await as_ada(collaboration).referrers(S1)
    assert isinstance(found, ReferrerList), "a generated model, not a dict"
    assert all(isinstance(r, Referrer) for r in found.referrers), "each item a generated model"
    assert refs(found) == [(B1, "Book", "shelf"), (B2, "Book", "shelf")], "b3 is on s2"
    assert found.hidden_count == 0, "ada may read both"


@pytest.mark.spec(
    "rp-reverse-references",
    "Referrers the caller may not read are counted, not listed",
    "a hidden referrer",
)
async def test_a_referrer_the_caller_may_not_read_is_counted_and_not_named(
    toy_session, collaboration
):
    await put_book(toy_session, B1, shelf=S1)
    await put_book(toy_session, B2, shelf=S1)
    found = await as_bob(collaboration).referrers(S1)
    assert refs(found) == [(B1, "Book", "shelf")], "bob may read only b1"
    assert found.hidden_count == 1, "b2 is counted"
    assert B2 not in found.model_dump_json(), "and never named"


@pytest.mark.spec(
    "rp-discussion",
    "A declared extension of the comment adds the consumer's slots",
    "a severity on a comment",
)
async def test_a_referrer_that_is_an_extended_comment_is_named_as_the_extension(
    toy_session, collaboration
):  # TC-3.4-7
    await put_book(toy_session, B1)
    await put_book(toy_session, B2)
    ada = as_ada(collaboration)
    comment = await ada.comment(B1, "x", references=[B2], fields={"severity": "major"})
    found = await ada.referrers(B2)
    assert [(r.referrer, r.referrer_class) for r in found.referrers] == [
        (comment, "ReviewComment")
    ], "one row, named by the extension"


B2_ABOUT, B3_SEQUEL = (B2, "Book", "about"), (B3, "Book", "sequel_of")


@pytest.mark.spec(
    "rp-reverse-references", "A session lists the referrers of a resource", "narrowed by slot"
)
@pytest.mark.parametrize(
    ("narrow", "expected"),
    [
        ({"slot": "sequel_of"}, [B3_SEQUEL]),
        ({"slot": "about"}, [B2_ABOUT]),
        ({"slot": "shelf"}, []),
        ({"class_name": "Book"}, [B2_ABOUT, B3_SEQUEL]),
        ({"class_name": "Shelf"}, []),
        ({"class_name": "Book", "slot": "sequel_of"}, [B3_SEQUEL]),
    ],
    ids=[
        "slot kept",
        "slot of a part kept",
        "slot nobody uses",
        "class kept",
        "class nobody has",
        "class and slot",
    ],
)
async def test_a_class_and_a_slot_keep_only_the_referrers_that_match(
    toy_session, collaboration, narrow, expected
):
    await put_book(toy_session, B1)
    await put_book(toy_session, B3, sequel_of=B1)
    b2 = dune(B2, chapters=1)
    b2.chapters[0].notes[0].about = B1
    await put(toy_session, b2)
    found = await as_ada(collaboration).referrers(B1, **narrow)
    assert refs(found) == expected, "the rows of that class and slot, sorted"
    assert found.hidden_count == 0, "ada may read all"


@pytest.mark.spec(
    "rp-reverse-references",
    "Referrers the caller may not read are counted, not listed",
    "narrowing does not change the hidden count",
)
@pytest.mark.parametrize(
    "narrow", [{}, {"slot": "sequel_of"}, {"class_name": "Shelf"}], ids=["none", "slot", "class"]
)
async def test_narrowing_never_changes_the_hidden_count(toy_session, collaboration, narrow):
    await put_book(toy_session, B1, shelf=S1)
    await put_book(toy_session, B2, shelf=S1)
    found = await as_bob(collaboration).referrers(S1, **narrow)
    assert found.hidden_count == 1, "b2 is hidden, whatever the call asks for"
    assert B2 not in found.model_dump_json(), "and never named"


async def test_without_narrowing_a_part_that_refers_names_its_aggregate(toy_session, collaboration):
    await put_book(toy_session, B1)
    await put_book(toy_session, B3, sequel_of=B1)
    b2 = dune(B2, chapters=1)
    b2.chapters[0].notes[0].about = B1
    await put(toy_session, b2)
    found = await as_ada(collaboration).referrers(B1)
    assert refs(found) == [(B2, "Book", "about"), (B3, "Book", "sequel_of")], "sorted by referrer"


@pytest.mark.spec(
    "rp-reverse-references", "Referrers the caller may not read are counted, not listed"
)
async def test_a_referrer_that_refers_by_two_slots_is_listed_twice_and_hidden_once(
    toy_session, collaboration
):
    await put_book(toy_session, B1)
    b4 = dune(B4, chapters=1, sequel_of=B1)
    b4.chapters[0].notes[0].about = B1
    await put(toy_session, b4)
    mine = await as_ada(collaboration).referrers(B1)
    assert refs(mine) == [(B4, "Book", "about"), (B4, "Book", "sequel_of")], "one item per slot"
    theirs = await as_bob(collaboration, hidden=B4).referrers(B1)
    assert refs(theirs) == [], "b4 is hidden"
    assert theirs.hidden_count == 1, "counted once, whatever its slots"


@pytest.mark.spec(
    "rp-reverse-references", "A session lists the referrers of a resource", "an unused resource"
)
async def test_an_unused_resource_gives_an_empty_result(toy_session, collaboration):
    await put_book(toy_session, B1, shelf=S1)
    found = await as_ada(collaboration).referrers(S9)
    assert refs(found) == [], "nothing refers to s9"
    assert found.hidden_count == 0, "and nothing is hidden"


async def test_an_iri_the_policy_does_not_mint_is_refused(collaboration):
    with pytest.raises(InvalidIri):
        await as_ada(collaboration).referrers("https://elsewhere.org/x")


@pytest.mark.spec(
    "rp-reverse-references", "A session lists the referrers of a resource", confidence="medium"
)
@pytest.mark.parametrize(
    "narrow", [{"slot": "nope"}, {"class_name": "Nope"}], ids=["unknown slot", "unknown class"]
)
async def test_a_class_or_slot_the_schema_does_not_have_is_a_bad_query(collaboration, narrow):
    with pytest.raises(BadQuery, match="Nope|nope"):
        await as_ada(collaboration).referrers(S1, **narrow)


async def test_a_caller_prohibited_from_reading_the_resource_is_forbidden(
    toy_session, collaboration
):
    await put_book(toy_session, B1, shelf=S1)
    access = held(role("reader", who=BOB), bans=[ban(Action.READ, graph_of(S1), BOB)])
    with pytest.raises(Forbidden):
        await collaboration(caller(principal=BOB), access).referrers(S1)


@pytest.mark.spec(
    "rp-reverse-references", "A session lists the referrers of a resource", confidence="medium"
)
async def test_the_tracking_statements_of_a_graph_are_not_referrers(collaboration):
    async with fake_session(tenant_iri=TENANT, principal=Principal(id=S1)) as session:
        await put_book(session, B1)  # its graph names s1 as its creator
        found = await as_ada(collaboration, session).referrers(S1)
    assert refs(found) == [], "dcterms:creator is about the graph"
    assert found.hidden_count == 0, "and not a hidden referrer either"


@pytest.mark.spec(
    "rp-reverse-references", "A session lists the referrers of a resource", confidence="medium"
)
async def test_a_link_is_dropped_only_for_the_class_a_dependent_pair_names():
    view = load_schema(TOY_SCHEMA)
    book = URIRef(view.get_uri(view.get_class("Book"), expand=True))
    note = URIRef(view.get_uri(view.get_class("Note"), expand=True))
    shelf = URIRef(view.get_uri(view.get_slot("shelf"), expand=True))
    async with fake_session(tenant_iri=TENANT, dependent_records=[(book, shelf)]) as dropping:
        await put_book(dropping, B1, shelf=S1)
        assert await dropping.referrer_rows(S1) == [], "a book's shelf"
    async with fake_session(tenant_iri=TENANT, dependent_records=[(note, shelf)]) as other:
        await put_book(other, B1, shelf=S1)
        kept = await other.referrer_rows(S1)
    assert [r.referrer for r in kept] == [B1], "the same predicate on another class still counts"


@pytest.mark.spec("rp-service-api", "A referrers page builds only its own items", "a middle page")
@pytest.mark.parametrize(
    ("narrow", "total"),
    [({}, 6), ({"class_name": "Shelf"}, 0)],
    ids=["a middle page", "narrowed to nothing"],
)
async def test_a_referrers_page_is_a_slice_that_locates_only_its_own_items(
    toy_session, collaboration, monkeypatch, narrow, total
):
    for n in range(1, 8):
        await put_book(toy_session, book_iri(n), shelf=S1)
    bob = as_bob(collaboration)
    whole = await bob.referrers(S1, **narrow)
    located, real = [], referrer_reads.located

    def spy(view, iris, class_name, iri):
        located.append(iri)
        return real(view, iris, class_name, iri)

    monkeypatch.setattr(referrer_reads, "located", spy)  # X2
    page, counted = await bob.referrer_page(S1, offset=2, limit=2, **narrow)
    window = (whole.referrers or [])[2:4]
    assert (page.referrers or []) == window, "the third and fourth items of the whole answer"
    assert (counted, page.hidden_count) == (total, 1), "the whole answer's counts"
    assert located == [item.referrer for item in window], "only the page's items are located"
