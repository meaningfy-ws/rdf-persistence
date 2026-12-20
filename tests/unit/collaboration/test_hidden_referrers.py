"""any_hidden_referrer: whether a hidden aggregate refers to the guarded root (write-rule-hidden-matches
D-1 to D-4, DEC-1 to DEC-5; T1, T2, T3, T3b, T7)."""

import inspect
from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest
from pydantic import BaseModel

from rdf_persistence import BadQuery, generated_models
from rdf_persistence.collaboration.services.aggregate_validators import (
    AggregateValidators,
    DeleteValidators,
)
from rdf_persistence.collaboration.services.rule_runs import (
    run_aggregate_validators,
    run_delete_validators,
)
from rdf_persistence.collaboration.services.rule_types import AggregateReader
from rdf_persistence.collaboration.services.write_transformers import WriteTransformers
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from tests.fixtures.library.domain.generated.books import (
    Book,
    Chapter,
    Magazine,
    SpecialIssue,
)
from tests.toy import MODULES, TENANT, TOY_SCHEMA, dune, shelf_iri, toy_mapper
from tests.unit.collaboration.reading_helpers import (
    FOLDER,
    WHO,
    context,
    counting_queries,
    finding_session,
    isbn_book_iri,
)

pytestmark = pytest.mark.spec(
    "rp-service-api", "A consumer rule learns that a hidden aggregate refers to the root it guards"
)

S1, S2, S4 = shelf_iri(1), shelf_iri(2), shelf_iri(4)
B1, B2, B3 = (isbn_book_iri(n) for n in (1, 2, 3))  # b1, b2 on s1; b3 on s2
ISSUE = f"{TENANT}/magazines/{UUID(int=1)}"  # a SpecialIssue, derived from Magazine, description s1


def decode(name: str, iri: str, graph: Any, tracked: Any) -> BaseModel:
    return toy_mapper().from_graph(generated_models(*MODULES).named(name), iri, graph, tracked)


async def seed(session: Session) -> None:
    models: list[Book | SpecialIssue] = [
        dune(B1, chapters=0, shelf=S1),
        dune(B2, chapters=0, shelf=S1),
        dune(B3, chapters=0, shelf=S2),
        SpecialIssue(id=ISSUE, label="Winter", description=S1),
    ]
    for model in models:
        await session.add_graph(model.id, toy_mapper().to_triples(model))


def reader_for(
    session: Session,
    root: str | None,
    collected: dict[str, str] | None = None,
    removed: frozenset[str] = frozenset(),
) -> AggregateReader:
    """The real reader of the validators' registry, bound to ``root``; ``collected`` maps a book IRI
    to the shelf of its collected replacement."""
    held = {
        iri: toy_mapper().to_triples(dune(iri, chapters=0, shelf=shelf))
        for iri, shelf in (collected or {}).items()
    }
    return AggregateValidators(load_schema(TOY_SCHEMA), {}, FOLDER).reader(
        session, context(held, removed), decode, root=root
    )


@pytest.mark.spec(
    "rp-service-api",
    "A consumer rule learns that a hidden aggregate refers to the root it guards",
    "a hidden aggregate refers to the root",
)
@pytest.mark.spec(
    "rp-service-api",
    "A consumer rule learns that a hidden aggregate refers to the root it guards",
    "only readable referrers",
)
@pytest.mark.spec(
    "rp-service-api",
    "A consumer rule learns that a hidden aggregate refers to the root it guards",
    "a hidden referrer by another slot or of another class",
)
@pytest.mark.spec(
    "rp-service-api",
    "A consumer rule learns that a hidden aggregate refers to the root it guards",
    "a hidden referrer of a derived class",
)
@pytest.mark.spec(
    "rp-service-api",
    "A consumer rule learns that a hidden aggregate refers to the root it guards",
    "a referrer changed earlier in the same unit of work",
)
@pytest.mark.spec(
    "rp-service-api",
    "A consumer rule learns that a hidden aggregate refers to the root it guards",
    "the hidden referrer was removed in the same transaction",
)
@pytest.mark.parametrize(
    ("case", "cls", "slot", "root", "hidden", "removed", "collected", "expected"),
    [
        ("a hidden book refers", Book, "shelf", S1, {B2}, set(), {}, True),
        ("only a readable book refers", Book, "shelf", S1, {B3}, set(), {}, False),
        ("another slot", Book, "sequel_of", S1, {B2, B3}, set(), {}, False),
        # RISK-2: a hidden Magazine with the slot's value does not refer through Book's slot
        ("another class", Book, "description", S1, {ISSUE}, set(), {}, False),
        ("the hidden book was removed earlier", Book, "shelf", S1, {B2}, {B2}, {}, False),
        ("a hidden book re-pointed away earlier", Book, "shelf", S1, {B2}, set(), {B2: S2}, True),
        ("a hidden derived class refers", Magazine, "description", S1, {ISSUE}, set(), {}, True),
        # RISK-7, pinned: a readable referrer changed earlier is not a hidden one
        ("a readable book moved onto the root", Book, "shelf", S4, set(), set(), {B1: S4}, False),
        ("a readable book renamed while on it", Book, "shelf", S1, set(), set(), {B1: S1}, False),
    ],
)
async def test_the_call_answers_whether_a_hidden_aggregate_refers_to_the_root(  # T1
    case: str,
    cls: type[BaseModel],
    slot: str,
    root: str,
    hidden: set[str],
    removed: set[str],
    collected: dict[str, str],
    expected: bool,
):
    async with finding_session(FakeStore(), may_read=lambda iri: iri not in hidden) as session:
        await seed(session)
        reader = reader_for(session, root, collected, frozenset(removed))
        assert await reader.any_hidden_referrer(cls, slot) is expected, case


@pytest.mark.spec(
    "rp-service-api",
    "A consumer rule learns that a hidden aggregate refers to the root it guards",
    "a slot that cannot hold the root",
)
@pytest.mark.parametrize(
    ("case", "cls", "slot", "error", "message"),
    [
        ("a slot that takes a date", Book, "published", BadQuery, "published of Book"),
        ("a dotted slot", Book, "chapters.label", BadQuery, "chapters.label is a slot path"),
        ("an unknown slot", Book, "nope", BadQuery, "Book has no slot 'nope'"),
        ("a class that is no root", Chapter, "label", ValueError, "Chapter is not an aggregate"),
    ],
)
async def test_the_call_refuses_what_find_refuses_before_any_query(  # T2
    case: str, cls: type[BaseModel], slot: str, error: type[Exception], message: str
):
    store = FakeStore()
    async with finding_session(store, may_read=lambda iri: False) as session:
        seen = counting_queries(store)
        with pytest.raises(error, match=message):
            await reader_for(session, S1).any_hidden_referrer(cls, slot)
        assert seen == [], f"{case}: refused before the store was asked"


@pytest.mark.spec(
    "rp-service-api",
    "A consumer rule learns that a hidden aggregate refers to the root it guards",
    "a write with no caller",
)
@pytest.mark.spec(
    "rp-service-api",
    "A consumer rule learns that a hidden aggregate refers to the root it guards",
    "no caller still refuses an unknown slot",
)
@pytest.mark.parametrize(("slot", "error"), [("shelf", None), ("nope", BadQuery)])
async def test_with_no_caller_the_answer_is_false_and_the_slot_is_still_checked(  # T2
    slot: str, error: type[Exception] | None
):
    async with finding_session(FakeStore(), may_read=None) as session:
        await seed(session)
        reader = reader_for(session, S1)
        if error is None:
            assert await reader.any_hidden_referrer(Book, slot) is False, "nothing is hidden"
        else:
            with pytest.raises(error):
                await reader.any_hidden_referrer(Book, slot)


async def test_a_reader_built_with_no_root_refuses_the_call():  # T3
    async with finding_session(FakeStore()) as session:
        with pytest.raises(RuntimeError, match="this reader guards no root"):
            await reader_for(session, None).any_hidden_referrer(Book, "shelf")


async def test_a_rule_on_a_reader_with_no_root_is_a_rule_bug_naming_the_rule():  # T3b
    async def my_write_rule(old: Any, new: Any, who: Any, reader: AggregateReader) -> None:
        await reader.any_hidden_referrer(Book, "shelf")

    async def my_delete_rule(old: Any, who: Any, reader: AggregateReader) -> None:
        await reader.any_hidden_referrer(Book, "shelf")

    async with finding_session(FakeStore()) as session:
        reader = reader_for(session, None)
        new = dune(B1, chapters=0)
        with pytest.raises(RuntimeError, match="my_write_rule") as written:
            await run_aggregate_validators([my_write_rule], None, new, WHO, reader)
        with pytest.raises(RuntimeError, match="my_delete_rule") as deleted:
            await run_delete_validators([my_delete_rule], new, WHO, reader)
    for caught in (written, deleted):
        assert "guards no root" in str(caught.value.__cause__), "chained to the reader's error"


@pytest.mark.spec(
    "rp-access",
    "A write rule learns of hidden aggregates only what refers to its own root",
    "the question is about the guarded root only",
)
def test_the_protocol_method_takes_no_root_and_no_value():  # T7
    parameters = list(inspect.signature(AggregateReader.any_hidden_referrer).parameters)
    assert parameters == ["self", "cls", "slot"], "the root is bound at construction (DEC-1)"


def _validators(session: Session, root: str) -> AggregateReader:
    return reader_for(session, root)


def _deletes(session: Session, root: str) -> AggregateReader:
    return DeleteValidators(load_schema(TOY_SCHEMA), {}, FOLDER).reader(
        session, context(), decode, root=root
    )


def _transformers(session: Session, root: str) -> AggregateReader:
    return WriteTransformers(
        load_schema(TOY_SCHEMA), {}, FOLDER, decode=decode, written=(), tenant_root="Library"
    ).reader(session, root=root)


@pytest.mark.spec(
    "rp-access",
    "A write rule learns of hidden aggregates only what refers to its own root",
    "the question is about the guarded root only",
)
@pytest.mark.parametrize("build", [_validators, _deletes, _transformers])
@pytest.mark.parametrize(("root", "expected"), [(S1, True), (S4, False)])
async def test_each_registrys_reader_answers_for_the_root_it_was_bound_to(  # T7
    build: Callable[[Session, str], AggregateReader], root: str, expected: bool
):
    async with finding_session(FakeStore(), may_read=lambda iri: iri != B2) as session:
        await seed(session)
        reader = build(session, root)
        assert await reader.any_hidden_referrer(Book, "shelf") is expected, f"root {root}"
