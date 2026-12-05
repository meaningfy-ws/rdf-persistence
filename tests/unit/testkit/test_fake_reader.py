"""The fake aggregate reader: what a rule sees, what it records and what it refuses (consumer-write-rules PD-13, TC-12)."""

from typing import Any
from uuid import UUID

import pytest
from pydantic import BaseModel

from rdf_persistence import BadQuery, Contains, InvalidBody
from rdf_persistence.testkit import FakeAggregateReader
from tests.fixtures.library.domain.generated.books import Book, Chapter, Magazine, SpecialIssue
from tests.toy import TENANT, book_iri, dune, shelf_iri

pytestmark = pytest.mark.spec(
    "rp-testkit", "A rule is unit-tested with the testkit's reader", confidence="medium"
)

ISBN = "978-0"


def two_books(**kwargs: Any) -> FakeAggregateReader:
    """Two books holding the same isbn; the second is unreadable."""
    seeded = [dune(book_iri(1), chapters=0, isbn=ISBN), dune(book_iri(2), chapters=0, isbn=ISBN)]
    return FakeAggregateReader(seeded, roots=[Book], unreadable=[book_iri(2)], **kwargs)


async def no_held_isbn(old: Any, new: Any, who: Any, reader: Any) -> None:
    """A rule as a consumer writes it: refuse a key another aggregate holds."""
    holders = [iri for iri in await reader.find(Book, isbn=new.isbn) if iri != new.id]
    if holders:
        raise InvalidBody(f"isbn {new.isbn} is held by {holders[0]}")


@pytest.mark.spec(
    "rp-testkit", "A rule is unit-tested with the testkit's reader", "a rule under unit test"
)
async def test_a_rule_over_a_fake_with_two_books_one_unreadable_sees_one():  # TC-12
    reader = two_books()
    with pytest.raises(InvalidBody, match=book_iri(1)):
        await no_held_isbn(None, dune(book_iri(3), isbn=ISBN), None, reader)
    assert await reader.find(Book, isbn=ISBN) == [book_iri(1)], "the unreadable book is not found"
    assert await reader.classes_of(book_iri(2)) == frozenset(), "nor its classes"
    assert await reader.aggregate(book_iri(2)) is None, "nor itself"


@pytest.mark.spec(
    "rp-testkit",
    "A rule is unit-tested with the testkit's reader",
    "a rule under unit test",
    confidence="medium",
)
async def test_calls_lists_the_calls_in_order_refused_ones_included():  # TC-12
    reader = two_books()
    await reader.classes_of(book_iri(1))
    await reader.aggregate(book_iri(1))
    await reader.find(Book, isbn=ISBN)
    with pytest.raises(TypeError):
        await reader.find(Book, isbn=None)
    assert reader.calls == [
        ("classes_of", (book_iri(1),), {}),
        ("aggregate", (book_iri(1),), {}),
        ("find", (Book,), {"isbn": ISBN}),
        ("find", (Book,), {"isbn": None}),
    ]


async def test_the_aggregate_is_a_copy_the_rule_may_change():
    reader = two_books()
    first = await reader.aggregate(book_iri(1))
    assert isinstance(first, Book)
    first.label = "changed"
    second = await reader.aggregate(book_iri(1))
    assert isinstance(second, Book), "still a book"
    assert second.label == "Dune", "the seeded model is untouched"


async def test_classes_of_a_readable_aggregate_is_its_own_class():
    assert await two_books().classes_of(book_iri(1)) == frozenset({"Book"})


@pytest.mark.parametrize(
    ("case", "cls", "equals", "error", "match"),
    [
        (
            "a class that is not among the roots",
            Chapter,
            {"number": 1},
            ValueError,
            "not an aggregate root",
        ),
        ("no keyword", Book, {}, ValueError, "needs a slot"),
        ("a None value", Book, {"isbn": None}, TypeError, "isbn"),
        ("a name that is no field", Book, {"nope": "x"}, BadQuery, "nope"),
        ("a value of the wrong type", Book, {"published": "yesterday"}, BadQuery, "published"),
        ("a Contains", Book, {"label": Contains(text="dun")}, NotImplementedError, "label"),
        ("a dotted keyword", Book, {"written_by.label": "x"}, BadQuery, "written_by.label"),
        ("an empty list", Book, {"authors": []}, ValueError, "empty list"),
    ],
)
async def test_find_refuses(
    case: str,
    cls: type[BaseModel],
    equals: dict[str, object],
    error: type[Exception],
    match: str,
):
    with pytest.raises(error, match=match):
        await two_books().find(cls, **equals)


@pytest.mark.spec(
    "rp-testkit",
    "The testkit's reader answers whether a hidden aggregate refers to the root",
    "a rule under unit test refuses for a hidden referrer",
)
async def test_any_hidden_referrer_is_true_for_an_unreadable_holder_and_is_recorded():  # T5
    holder = dune(book_iri(2), chapters=0, shelf=shelf_iri(1))
    reader = FakeAggregateReader(
        [holder], roots=[Book], unreadable=[book_iri(2)], root=shelf_iri(1)
    )
    assert await reader.any_hidden_referrer(Book, "shelf") is True, "the hidden holder counts"
    assert reader.calls == [("any_hidden_referrer", (Book, "shelf"), {})], "the call is recorded"


@pytest.mark.spec(
    "rp-testkit",
    "The testkit's reader answers whether a hidden aggregate refers to the root",
    "the fake is not bound to a root",
)
async def test_any_hidden_referrer_on_a_reader_with_no_root_raises():  # T5
    with pytest.raises(RuntimeError, match="this reader guards no root"):
        await two_books().any_hidden_referrer(Book, "shelf")


@pytest.mark.spec(
    "rp-testkit",
    "The testkit's reader answers whether a hidden aggregate refers to the root",
    "the fake finds a derived class",
)
async def test_find_and_any_hidden_referrer_match_a_derived_class():  # T5
    readable = SpecialIssue(id=f"{TENANT}/magazines/{UUID(int=1)}", label="Wired")
    hidden = SpecialIssue(id=f"{TENANT}/magazines/{UUID(int=2)}", label="x", description="r")
    reader = FakeAggregateReader(
        [readable, hidden], roots=[Magazine], unreadable=[hidden.id], root="r"
    )
    assert await reader.find(Magazine, label="Wired") == [readable.id], "the derived is found"
    assert await reader.any_hidden_referrer(Magazine, "description") is True, "and counts"


async def test_the_limit_of_the_fake_is_named_in_the_refusal():
    with pytest.raises(NotImplementedError, match="label"):
        await two_books().find(Book, label=Contains(text="x"))


@pytest.mark.parametrize(
    ("authors", "equals", "found"),
    [
        (["Herbert", "Asimov"], {"authors": "Asimov"}, True),
        (["Herbert", "Asimov"], {"authors": ["Asimov", "Herbert"]}, True),
        (["Herbert"], {"authors": ["Asimov", "Herbert"]}, False),
        (["Herbert"], {"authors": "Asimov"}, False),
    ],
)
async def test_a_value_on_a_multivalued_slot_is_one_of_them_and_a_list_is_all_of_them(
    authors: list[str], equals: dict[str, object], found: bool
):
    book = dune(book_iri(1), chapters=0).model_copy(update={"authors": authors})
    reader = FakeAggregateReader([book], roots=[Book])
    assert (await reader.find(Book, **equals) == [book_iri(1)]) is found, str(equals)
