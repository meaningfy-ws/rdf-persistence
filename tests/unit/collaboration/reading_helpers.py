"""Helpers the reader tests share: a session that can find, a guard context, a query spy and the book IRIs."""

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from uuid import UUID

from rdf_persistence import Principal
from rdf_persistence.persistence.services.guard_port import GuardContext
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import ADA, TENANT, TOY_SCHEMA

FOLDER = TOY_SCHEMA.parent
WHO = Principal(id=ADA)


def context(
    collected: dict[str, list] | None = None, removed: frozenset[str] = frozenset()
) -> GuardContext:
    held = {iri: tuple(triples) for iri, triples in (collected or {}).items()}
    return GuardContext(collected=held, rely_on=lambda *_: None, removed=removed)


def counting_queries(store: FakeStore) -> list[str]:
    """Every query the store answers from now on."""
    seen: list[str] = []
    original = store.query

    async def spy(dataset: str, text: str):
        seen.append(text)
        return await original(dataset, text)

    store.query = spy  # type: ignore[method-assign]
    return seen


def isbn_book_iri(n: int, tenant: str = TENANT) -> str:
    return f"{tenant}/books/{UUID(int=n)}"


@asynccontextmanager
async def finding_session(
    store: FakeStore,
    *,
    tenant: str = TENANT,
    may_read: Callable[[str], bool] | None = None,
    listings: bool = True,
) -> AsyncIterator[Session]:
    """A session with listings, as the kit opens one, so that ``find`` works (``listings=False``: none)."""
    if FAKE_DATABASE not in await store.list_datasets():
        await store.create_dataset(FAKE_DATABASE)
    async with open_session(
        store,
        database=FAKE_DATABASE,
        tenant_iri=tenant,
        principal=WHO,
        listings=Listings(load_schema(TOY_SCHEMA)) if listings else None,
        may_read=may_read,
    ) as session:
        yield session
