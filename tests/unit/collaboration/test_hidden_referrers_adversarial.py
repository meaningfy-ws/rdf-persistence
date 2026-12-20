"""Adversarial probes of ``any_hidden_referrer`` (write-rule-hidden-matches D-7; DEC-1 to DEC-6, D-3, D-4,
RISK-1 to RISK-7 accepted): failing open, refusals that differ from ``find``'s, side effects, leaks."""

from typing import Any

import pytest
from pydantic import BaseModel

from rdf_persistence import generated_models
from rdf_persistence.collaboration.services.aggregate_validators import AggregateValidators
from rdf_persistence.collaboration.services.rule_types import AggregateReader
from rdf_persistence.persistence.services.guard_port import GuardContext
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from tests.fixtures.library.domain.generated.books import Book
from tests.toy import MODULES, TOY_SCHEMA, dune, shelf_iri, toy_mapper
from tests.unit.collaboration.reading_helpers import (
    FOLDER,
    context,
    counting_queries,
    finding_session,
    isbn_book_iri,
)

pytestmark = pytest.mark.spec(
    "rp-service-api",
    "A consumer rule learns that a hidden aggregate refers to the root it guards",
    confidence="medium",
)

S1 = shelf_iri(1)
B1, B2 = (isbn_book_iri(n) for n in (1, 2))
OTHER_TENANT = "https://example.org/libraries/0ther0000"


def decode(name: str, iri: str, graph: Any, tracked: Any) -> BaseModel:
    return toy_mapper().from_graph(generated_models(*MODULES).named(name), iri, graph, tracked)


def reader(session: Session, root: str, ctx: GuardContext | None = None) -> AggregateReader:
    return AggregateValidators(load_schema(TOY_SCHEMA), {}, FOLDER).reader(
        session, ctx or context(), decode, root=root
    )


async def add_book(session: Session, iri: str, shelf: str = S1) -> None:
    book = dune(iri, chapters=0, shelf=shelf)
    await session.add_graph(iri, toy_mapper().to_triples(book))


async def test_a_hidden_book_of_another_tenant_does_not_count():  # tenant boundary
    store = FakeStore()
    async with finding_session(store, tenant=OTHER_TENANT, may_read=lambda iri: False) as other:
        await add_book(other, isbn_book_iri(5, OTHER_TENANT))
    async with finding_session(store, may_read=lambda iri: False) as session:
        assert await reader(session, S1).any_hidden_referrer(Book, "shelf") is False, (
            "the other tenant's book is no referrer of this tenant's root"
        )


async def test_the_call_changes_nothing_and_asks_the_store_once():  # DEC-6: read-only, idempotent
    relied: list[Any] = []
    ctx = GuardContext(collected={}, rely_on=lambda *args: relied.append(args), removed=frozenset())
    store = FakeStore()
    async with finding_session(store, may_read=lambda iri: iri != B2) as session:
        await add_book(session, B1)
        await add_book(session, B2)
        seen = counting_queries(store)
        guarded = reader(session, S1, ctx)
        first = await guarded.any_hidden_referrer(Book, "shelf")
        second = await guarded.any_hidden_referrer(Book, "shelf")
        assert (first, second) == (True, True), "the same answer twice"
        assert relied == [], "no aggregate is relied on"
        assert ctx.read_cache == {}, "no aggregate is cached"
        assert len(seen) == 2, "one query per call"
