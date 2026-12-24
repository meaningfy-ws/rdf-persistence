"""The reader conformance kit: one set of cases, run against the fake and against the real reader (consumer-write-rules PD-14, TC-13)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from uuid import UUID

import pytest

from rdf_persistence import Principal, generated_models
from rdf_persistence.collaboration.services.aggregate_reader import Reader
from rdf_persistence.collaboration.services.aggregate_validators import AggregateValidators
from rdf_persistence.collaboration.services.file_reads import FileReads
from rdf_persistence.collaboration.services.rule_types import AggregateReader
from rdf_persistence.persistence.services.guard_port import GuardContext
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeAggregateReader, FakeFileStore, FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from rdf_persistence.testkit.reader_conformance import (
    CASES,
    ROOT_CASES,
    Bind,
    Case,
    RootCase,
    Seeded,
)
from tests.fixtures.library.domain.generated.books import (
    Book,
    Chapter,
    LendingItem,
    Magazine,
    SpecialIssue,
)
from tests.toy import ADA, MODULES, TENANT, TOY_SCHEMA, book_iri, dune, shelf_iri, toy_mapper

pytestmark = pytest.mark.spec(
    "rp-testkit", "A rule is unit-tested with the testkit's reader", confidence="medium"
)

UNREADABLE = book_iri(2)
MAGAZINE = f"{TENANT}/magazines/{UUID(int=1)}"
SPECIAL = f"{TENANT}/magazines/{UUID(int=2)}"
HIDDEN_SPECIAL = f"{TENANT}/magazines/{UUID(int=3)}"
PUBLISHED = date(2020, 1, 1)
AUTHORS = ("Herbert", "Asimov")

SEEDED = Seeded(
    root=Book,
    readable=book_iri(1),
    unreadable=UNREADABLE,
    absent=book_iri(9),
    other=Magazine,
    other_iri=MAGAZINE,
    abstract_parent=LendingItem,
    not_root=Chapter,
    not_root_slot="number",
    not_root_wrong_value="x",
    slot="published",
    value=PUBLISHED,
    wrong_value="yesterday",
    text_slot="isbn",
    not_text=5,
    iri_slot="shelf",
    iri_value=shelf_iri(1),
    multi_slot="authors",
    multi_values=AUTHORS,
    referred=shelf_iri(2),
    derived_iri=SPECIAL,
    hidden_derived_iri=HIDDEN_SPECIAL,
    other_slot="label",
    other_value="Wired",
    other_ref_slot="description",
)
UNREADABLE_ALL = [UNREADABLE, HIDDEN_SPECIAL]


def models() -> list[Book | Magazine | SpecialIssue]:
    readable = dune(book_iri(1), chapters=0).model_copy(
        update={"published": PUBLISHED, "shelf": shelf_iri(1), "authors": list(AUTHORS)}
    )
    unreadable = dune(UNREADABLE, chapters=0).model_copy(
        update={"published": PUBLISHED, "authors": ["Herbert"], "shelf": shelf_iri(2)}
    )
    return [
        readable,
        unreadable,
        Magazine(id=MAGAZINE, label="Wired"),
        SpecialIssue(id=SPECIAL, label="Wired"),
        SpecialIssue(id=HIDDEN_SPECIAL, label="Other", description=shelf_iri(2)),
    ]


@asynccontextmanager
async def fake_reader(root: str) -> AsyncIterator[AggregateReader]:
    yield FakeAggregateReader(
        models(), roots=[Book, Magazine], unreadable=UNREADABLE_ALL, root=root, files={}
    )


@asynccontextmanager
async def real_reader(root: str) -> AsyncIterator[AggregateReader]:
    """The real reader over a ``FakeStore`` session with listings, whose ``may_read`` refuses ``unreadable``."""
    store = FakeStore()
    await store.create_dataset(FAKE_DATABASE)
    view = load_schema(TOY_SCHEMA)
    async with open_session(
        store,
        database=FAKE_DATABASE,
        tenant_iri=TENANT,
        principal=Principal(id=ADA),
        listings=Listings(view),
        may_read=lambda iri: iri not in UNREADABLE_ALL,
    ) as session:
        for model in models():
            await session.add_graph(model.id, toy_mapper().to_triples(model))
        loaded = generated_models(*MODULES)
        files = FileReads(FakeFileStore(), lambda name: 1)
        reader = AggregateValidators(view, {}, Path(TOY_SCHEMA).parent, files=files).reader(
            session,
            GuardContext(collected={}, rely_on=lambda *_: None, removed=frozenset()),
            lambda name, iri, graph, tracked: toy_mapper().from_graph(
                loaded.named(name), iri, graph, tracked
            ),
            root=root,
        )
        assert isinstance(reader, Reader), "the suite runs on the real reader, not a stand-in"
        yield reader


READERS: dict[str, Bind] = {
    "fake": fake_reader,
    "real": real_reader,
}


@pytest.mark.spec(
    "rp-testkit",
    "A rule is unit-tested with the testkit's reader",
    "the fake and the real reader agree",
)
@pytest.mark.spec(
    "rp-testkit",
    "The testkit's reader answers whether a hidden aggregate refers to the root",
    "the fake finds a derived class",
)
@pytest.mark.parametrize("kind", READERS)
@pytest.mark.parametrize("case", CASES, ids=lambda case: case.__name__)
async def test_the_reader_keeps_the_contract(case: Case, kind: str):  # TC-13
    assert SEEDED.referred is not None
    async with READERS[kind](SEEDED.referred) as reader:
        await case(reader, SEEDED)


@pytest.mark.spec(
    "rp-testkit",
    "The testkit's reader answers whether a hidden aggregate refers to the root",
    "the fake and the real reader agree on hidden referrers",
)
@pytest.mark.parametrize("kind", READERS)
@pytest.mark.parametrize("case", ROOT_CASES, ids=lambda case: case.__name__)
async def test_the_reader_bound_to_a_root_keeps_the_contract(case: RootCase, kind: str):  # T6
    await case(READERS[kind], SEEDED)


def test_the_kit_lists_each_case_of_the_contract():
    assert len(CASES) == len({case.__name__ for case in CASES}) >= 14, "named and distinct"
