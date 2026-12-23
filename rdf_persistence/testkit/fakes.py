"""In-memory fakes of the toolkit's ports, for unit tests that must not touch the network."""

from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager

from rdf_persistence.core.domain.generated.rp_core import AggregateKey, DependenceLink, Principal
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.guard_port import WriteGuard
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.referrers import DependentRecords, RemovalRefusal
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.session_scope import Clock, OnCommit, utc_now
from rdf_persistence.testkit.fake_store import FakeStore

FAKE_DATABASE = "fake"
FAKE_TENANT = "https://example.org/tenants/fake"
FAKE_PRINCIPAL = Principal(id="https://example.org/people/fake")


@asynccontextmanager
async def fake_session(
    store: FakeStore | None = None,
    *,
    tenant_iri: str = FAKE_TENANT,
    principal: Principal = FAKE_PRINCIPAL,
    clock: Clock = utc_now,
    iris: Iris = DEFAULT_IRIS,
    listings: Listings | None = None,
    keys: Sequence[AggregateKey] = (),
    guards: WriteGuard | None = None,
    dependent_records: DependentRecords = (),
    record_activities: bool = True,
    on_commit: OnCommit | None = None,
    removals: RemovalRefusal | None = None,
    dependence: Sequence[DependenceLink] = (),
    limits: LimitSettings | None = None,
    database: str = FAKE_DATABASE,
) -> AsyncIterator[Session]:
    """A real ``Session`` over a ``FakeStore``, for unit tests of domain services.

    Pass the same ``store`` to several sessions to share their data; the tenant database is created
    on the store if it is not there yet. ``iris`` is the IRI policy of the code under test (default: the
    default policy). ``keys`` are the keys across aggregates the session enforces (default: none).
    ``record_activities`` and ``on_commit`` are the session's (message-bus PD-9, PD-10).
    ``removals`` are the session's: the classes whose roots it refuses to remove while referenced.
    ``dependence`` and ``limits`` are the session's links of dependence and central limits.
    ``database`` is the store database the session reads and writes (default: the fake's own); pass a
    served tenant's (``await kit.bucket_of(tenant)``) to write into what a route reads.
    """
    store = store or FakeStore()
    if database not in await store.list_datasets():
        await store.create_dataset(database)
    async with open_session(
        store,
        database=database,
        tenant_iri=tenant_iri,
        principal=principal,
        clock=clock,
        iris=iris,
        listings=listings,
        keys=keys,
        guards=guards,
        dependent_records=dependent_records,
        record_activities=record_activities,
        on_commit=on_commit,
        removals=removals,
        dependence=dependence,
        limits=limits,
    ) as session:
        yield session
