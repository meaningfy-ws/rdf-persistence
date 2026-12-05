"""Adversarial probes of the keyset cursor walk over the fake store (catalogue-port D-10 to D-12, RISK-4).

The oracle is plain Python: the sort key of a root is the smallest of its values (the text of an
IRI or a language string), no value sorts first ascending and last descending, and the root's IRI
breaks ties. Every walk goes through the cursor text (``next_cursor`` then ``position_after``), so
the key's N-Triples round trip is part of what is attacked.
"""

import asyncio
import base64
import json
from collections.abc import Callable
from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st
from rdflib import RDF, XSD, Literal, URIRef
from rdflib.term import Node

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.cursor import decode, next_cursor, position_after
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    KeysetPosition,
    ListPlan,
    ListProjection,
)
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import fake_session
from tests.toy import BOOK_CLASS, TENANT, TOY_SCHEMA, book_iri

pytestmark = pytest.mark.spec(
    "rp-catalogue", "A cursor walks a listing without repeating or skipping"
)

KEY = URIRef("urn:attack:key")
TEXTS = ["a", "b", 'q"uote', "new\nline", "back\\slash", "é", "😀", "10", "9", "", "b "]
DATES = [date(2020, 1, 1), date(2020, 1, 2), date(2021, 6, 30), date(1999, 12, 31)]


def _string(draw: Callable) -> Node:
    return Literal(draw(st.one_of(st.sampled_from(TEXTS), st.text(max_size=3))))


def _integer(draw: Callable) -> Node:
    return Literal(draw(st.integers(-12, 12)))


def _date(draw: Callable) -> Node:
    return Literal(draw(st.sampled_from(DATES)).isoformat(), datatype=XSD.date)


def _reference(draw: Callable) -> Node:
    return URIRef(f"http://example.org/r/{draw(st.integers(0, 6))}")


def _language_string(draw: Callable) -> Node:
    return Literal(draw(st.sampled_from(["a", "b", "é"])), lang=draw(st.sampled_from(["en", "fr"])))


# kind -> how a value is drawn, and the Python value the sort key is made of
KINDS = {
    "string": _string,
    "integer": _integer,
    "date": _date,
    "reference": _reference,
    "language-string": _language_string,
}


def comparable(value: Node) -> object:
    """What a value sorts by: an IRI or a language string by its text, a number by its value."""
    if isinstance(value, Literal) and value.datatype == XSD.integer:
        return int(value)
    return str(value)


@st.composite
def shelves(draw: st.DrawFn, kind: str, size: int = 8, *, unbound: bool) -> dict[int, list[Node]]:
    """Up to ``size`` books, each with one to three values of the sort slot (none too if ``unbound``)."""
    ids = draw(st.lists(st.integers(1, 20), unique=True, max_size=size))
    return {
        n: [KINDS[kind](draw) for _ in range(draw(st.integers(0 if unbound else 1, 3)))]
        for n in ids
    }


def key_of(values: list[Node]) -> object | None:
    return min((comparable(v) for v in values), default=None)


def ordered(shelf: dict[int, list[Node]], descending: bool) -> list[int]:
    """The total order of D-10: key (none first ascending, last descending), then the root's text."""
    by_root = sorted(shelf, key=lambda n: book_iri(n))
    bound = [n for n in by_root if shelf[n]]
    bound.sort(
        key=lambda n: key_of(shelf[n]), reverse=descending
    )  # stable: equal keys keep root order
    unbound = [n for n in by_root if not shelf[n]]
    return bound + unbound if descending else unbound + bound


def number_of(root: object) -> int:
    return next(n for n in range(1, 400) if book_iri(n) == str(root))


def plan_of(*, limit: int, descending: bool = False, sort: bool = True, **more: object) -> ListPlan:
    return ListPlan(
        target=str(BOOK_CLASS),
        targets=[str(BOOK_CLASS)],
        sort_by=str(KEY) if sort else None,
        descending=descending,
        limit=limit,
        offset=0,
        projection=ListProjection.SUMMARY,
        summary_predicates=[str(KEY)],
        **more,
    )


def triples_of(n: int, values: list[Node]) -> list[tuple]:
    root = URIRef(book_iri(n))
    return [(root, RDF.type, BOOK_CLASS), *[(root, KEY, v) for v in values]]


async def stock(session: Session, shelf: dict[int, list[Node]]) -> dict[int, str]:
    return {n: await session.add_graph(book_iri(n), triples_of(n, v)) for n, v in shelf.items()}


async def walk(session: Session, plan: ListPlan, *, start=None) -> list:
    """Every page of ``plan``, each asked by the cursor text the page before gave."""
    pages, after = [], start
    while True:
        page = await session.catalogue.page(plan.replaced(after=after))
        pages.append(page)
        if page.next_after is None:
            return pages
        after = position_after(next_cursor(plan, page.next_after), plan)


def on_fake(work: Callable) -> None:
    """Run ``work(session)`` on a fresh fake session; a Hypothesis example is a sync call."""

    async def run() -> None:
        async with fake_session(
            tenant_iri=TENANT, listings=Listings(load_schema(TOY_SCHEMA))
        ) as session:
            await work(session)

    asyncio.run(run())


def check_walk(kind: str, data: st.DataObject, *, unbound: bool) -> None:
    shelf = data.draw(shelves(kind, unbound=unbound))
    limit, descending = data.draw(st.integers(1, 4)), data.draw(st.booleans())
    expected = ordered(shelf, descending)

    async def work(session: Session) -> None:
        await stock(session, shelf)
        pages = await walk(session, plan_of(limit=limit, descending=descending))
        walked = [number_of(r) for page in pages for r, _ in page.items]
        assert walked == expected, f"{kind} desc={descending} limit={limit}: the total order, once"
        assert [len(p.items) for p in pages[:-1]] == [limit] * (len(pages) - 1), "full pages first"
        assert len(pages) == max(1, -(-len(expected) // limit)), "no empty page after a full one"
        assert [p.next_after is None for p in pages] == [False] * (len(pages) - 1) + [True], (
            "only the last page carries no position"
        )
        assert {p.total for p in pages} == {len(expected)}, "each page counts the whole listing"
        assert [p.offset for p in pages] == [i * limit for i in range(len(pages))], (
            "each offset is the matches before the page"
        )

    on_fake(work)


@pytest.mark.parametrize("kind", KINDS)
@given(data=st.data())
def test_a_cursor_walk_neither_repeats_nor_skips_under_every_order(kind, data) -> None:
    """Probe of D-10, D-12, RISK-4: any key kind, direction, equal keys, page boundaries, limit 1 upward."""
    check_walk(kind, data, unbound=False)


@pytest.mark.parametrize("kind", KINDS)
@given(data=st.data())
def test_a_cursor_walk_puts_unbound_keys_first_ascending_and_last_descending(kind, data) -> None:
    """Probe of D-10: aggregates with no value for the sort slot, pages inside their run.

    found unbound key read as an engine error text: on the fake store (rdflib) ``MIN(IF(isIRI(?value) ...))``
    of an unbound ``?value`` is a bound literal holding an error message, so the aggregate sorts by
    that text among the keyed ones and its cursor carries the text as ``after_key``.
    """
    check_walk(kind, data, unbound=True)


@pytest.mark.parametrize("kind", KINDS)
@given(data=st.data())
def test_a_walk_under_writes_meets_what_is_present_throughout_once(kind, data) -> None:
    """Probe of D-10, RISK-4: creates and deletes after the first page; the rest is exactly what follows."""
    shelf = data.draw(shelves(kind, unbound=False))
    limit, descending = data.draw(st.integers(1, 3)), data.draw(st.booleans())
    created = data.draw(shelves(kind, 4, unbound=False))
    created = {n + 20: v for n, v in created.items()}  # new roots, after every old one in IRI order
    deleted = set(data.draw(st.lists(st.sampled_from(sorted(shelf) or [0]), max_size=3)))
    deleted.discard(0)

    async def work(session: Session) -> None:
        versions = await stock(session, shelf)
        plan = plan_of(limit=limit, descending=descending)
        first = await session.catalogue.page(plan)
        if first.next_after is None:
            return  # one page: no cursor to resume
        marker = number_of(first.next_after.after_root)
        await stock(session, created)
        for n in deleted:
            await session.remove(book_iri(n), versions[n])
        final = {n: v for n, v in {**shelf, **created}.items() if n not in deleted}
        order = ordered({**final, marker: shelf[marker]}, descending)  # the marker, even if deleted
        after_marker = order[order.index(marker) + 1 :]
        position = position_after(next_cursor(plan, first.next_after), plan)
        rest = await walk(session, plan, start=position)
        walked = [number_of(r) for page in rest for r, _ in page.items]
        assert walked == after_marker, "past the position: new ones in, deleted ones out, no repeat"
        assert {p.total for p in rest} == {len(final)}, "the total follows the writes"
        before = len(order[: order.index(marker) + 1]) - (1 if marker in deleted else 0)
        assert rest[0].offset == before, "the offset counts the matches up to the position"

    on_fake(work)


async def test_hidden_aggregates_are_never_walked_counted_or_taken_for_a_position(
    toy_session,
) -> None:
    """Probe of DEC-8, D-10: hidden ones sit inside an equal-key run; a cursor may even name one."""
    shelf = {n: [Literal("same")] for n in range(1, 7)} | {7: [Literal("zz")], 8: [Literal("zz")]}
    await stock(toy_session, shelf)
    hidden = [str(graph_iri(book_iri(n))) for n in (2, 3, 8)]
    visible = [1, 4, 5, 6, 7]
    for descending, expected in ((False, [1, 4, 5, 6, 7]), (True, [7, 1, 4, 5, 6])):
        plan = plan_of(limit=2, descending=descending, hidden_graphs=hidden)
        pages = await walk(toy_session, plan)
        assert [number_of(r) for p in pages for r, _ in p.items] == expected, (
            f"desc={descending}: the visible ones, in order"
        )
        assert {p.total for p in pages} == {len(visible)}, "hidden ones are not counted"
        assert [p.offset for p in pages] == [0, 2, 4], "nor in the offset"
        named = KeysetPosition(after_key='"same"', after_root=book_iri(3))  # a hidden root
        rest = await walk(toy_session, plan, start=named)
        assert all(number_of(r) in visible for p in rest for r, _ in p.items), "none walked"
        assert {p.total for p in rest} == {len(visible)}, "a position at a hidden root counts none"


@pytest.mark.parametrize(
    "position",
    [
        {"after_key": '"5"^^<http://www.w3.org/2001/XMLSchema#integer>', "after_root": book_iri(2)},
        {"after_key": '"x"@en', "after_root": book_iri(2)},
        {"after_key": '"1"^^<urn:no:such:type>', "after_root": book_iri(2)},
        {"after_key": '"a"', "after_root": 'http://x/"\n} DROP ALL {'},
        {"after_key_absent": True, "after_key": '"a"', "after_root": book_iri(2)},
    ],
    ids=[
        "integer-on-a-string-slot",
        "tagged",
        "unknown-datatype",
        "odd-root",
        "key-and-absent",
    ],
)
@pytest.mark.parametrize("descending", [False, True], ids=["ascending", "descending"])
async def test_a_forged_position_only_narrows_what_the_listing_holds(
    toy_session, position, descending
) -> None:
    """Probe of D-11 (forged key of another datatype): no error, nothing outside the listing, none hidden."""
    shelf = {
        1: [Literal("a")],
        2: [Literal("b")],
        3: [Literal("b")],
        4: [Literal("d")],
        5: [Literal("c")],
    }
    await stock(toy_session, shelf)
    hidden = [str(graph_iri(book_iri(3)))]
    plan = plan_of(limit=10, descending=descending, hidden_graphs=hidden)
    page = await toy_session.catalogue.page(plan.replaced(after=KeysetPosition(**position)))
    listed = {1, 2, 4, 5}
    assert {number_of(r) for r, _ in page.items} <= listed, "never a hidden or foreign aggregate"
    assert page.total == len(listed), "the count is the listing's, not the position's"
    full = await toy_session.catalogue.page(plan)
    assert len(page.items) <= len(full.items), "a forged position narrows, never widens"


@pytest.mark.parametrize(
    "position",
    [
        KeysetPosition(after_key='"zzz"', after_root=book_iri(2)),
        KeysetPosition(after_key_absent=True, after_root=book_iri(2)),
    ],
    ids=["a-key", "no-key"],
)
async def test_a_key_in_a_cursor_of_a_listing_sorted_by_iri_is_ignored(
    toy_session, position
) -> None:
    """Probe of D-11: a forged key on an IRI-ordered listing cannot change where it resumes."""
    await stock(toy_session, {n: [Literal("k")] for n in range(1, 5)})
    plan = plan_of(limit=10, sort=False)
    page = await toy_session.catalogue.page(plan.replaced(after=position))
    assert [number_of(r) for r, _ in page.items] == [3, 4], "after book 2 by IRI, whatever the key"
    assert page.offset == 2, "two matches up to the position"


def junk(payload: object) -> str:
    return base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")


ROOT = book_iri(1)
STAMP = {"version": 1, "fingerprint": "f" * 16}


@pytest.mark.spec("rp-service-api", "A listing pages by cursor")
@pytest.mark.parametrize(
    "text",
    [
        base64.urlsafe_b64encode(("[" * 200_000).encode()).decode(),
        base64.urlsafe_b64encode(b"\xff\xfe\x00").decode(),
        "",
        junk({**STAMP, "position": {"after_root": ROOT, "after_key": ""}}),
        junk(
            {**STAMP, "position": {"after_root": ROOT, "after_key": '"a" .\n<urn:x> <urn:y> "b"'}}
        ),
        junk({**STAMP, "position": {"after_root": ROOT, "after_key": "_:blank"}}),
        junk({**STAMP, "position": {"after_root": ROOT, "after_key": '"a", "b"'}}),
        junk({**STAMP, "position": {"after_root": ROOT, "after_key": '"1"^^<a b>'}}),
        junk({**STAMP, "position": {"after_root": ROOT, "after_key": '"a"^^<urn:x:}>'}}),
        junk({**STAMP, "position": {"after_root": ROOT, "after_key": '"a"^^<urn:x:\\u0020b>'}}),
        junk({**STAMP, "position": {"after_root": ROOT + ">", "after_key": '"a"'}}),
        junk({**STAMP, "position": {"after_root": "urn:"}}),
        junk({**STAMP, "position": {"after_root": ROOT}, "other": 1}),
        junk({**STAMP, "position": {"after_root": ROOT}} | {"version": "one"}),
        junk([{**STAMP}]),
        junk(None),
    ],
    ids=[
        "deeply-nested-json",
        "not-utf8",
        "empty",
        "empty-key",
        "key-with-a-second-triple",
        "key-a-blank-node",
        "key-two-terms",
        "key-datatype-not-an-iri",
        "key-datatype-a-brace",
        "key-datatype-an-escaped-space",
        "root-with-a-bracket",
        "root-with-no-body",
        "unknown-member",
        "version-a-word",
        "a-list-of-cursors",
        "null",
    ],
)
def test_a_tampered_cursor_is_a_bad_query_never_another_error(text) -> None:
    """Probe of the error matrix row 'cursor not base64url JSON, unknown version, bad term'.

    found deeply nested JSON escaped as RecursionError (T3-2) and a datatype IRI rdflib parses but a
    query refuses escaped as SparqlError (S3-1), each a 500 before its fix.
    """
    with pytest.raises(BadQuery):
        decode(text)
