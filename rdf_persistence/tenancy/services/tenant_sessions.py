"""The sessions a tenancy opens on its databases, and the root writes it makes through them (split-the-themes D-3)."""

from collections.abc import Callable, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass

from pydantic import BaseModel
from rdflib import URIRef

from rdf_persistence.core.domain.generated.rp_core import (
    AggregateKey,
    DependenceLink,
    Principal,
)
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.guard_port import WriteGuard
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.referrers import DependentRecords, RemovalRefusal
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.session_scope import Clock, OnCommit, utc_now
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork


@dataclass(frozen=True)
class TenantSessionOptions:
    """What every session of a tenancy is given besides the schema's invariants (``SessionInvariants``).

    ``clock`` reads the time; ``listings`` default the listings of a session; ``guards`` check each write;
    ``on_commit`` is awaited with each commit's activity (tenant and application databases, never the
    system's); ``limits`` are the toolkit's central limits.
    """

    clock: Clock = utc_now
    listings: Listings | None = None
    guards: WriteGuard | None = None
    on_commit: OnCommit | None = None
    limits: LimitSettings | None = None


class TenantSessions:
    """Opens sessions with the options every session of a tenancy shares, and writes roots through them."""

    def __init__(
        self,
        *,
        mapper: Mapper,
        iris: Iris,
        clock: Clock,
        keys: Sequence[AggregateKey],
        system: str,
        listings: Listings | None,
        guards: WriteGuard | None,
        dependent_records: DependentRecords,
        on_commit: OnCommit | None,
        removals: RemovalRefusal | None,
        dependence: Sequence[DependenceLink],
        limits: LimitSettings | None,
        comment_classes: frozenset[URIRef],
    ) -> None:
        """``system`` is the name of the system database, whose sessions record no activity and take no ``on_commit``."""
        self._mapper = mapper
        self._iris = iris
        self._clock = clock
        self._keys = keys
        self._system = system
        self._listings = listings
        self._guards = guards
        self._dependent_records = dependent_records
        self._on_commit = on_commit
        self._removals = removals
        self._dependence = tuple(dependence)
        self._limits = limits
        self._comment_classes = comment_classes

    def open(
        self,
        database: str,
        tenant: str,
        principal: Principal,
        refused_types: frozenset[URIRef] = frozenset(),
        *,
        store: Store,
        listings: Listings | None = None,
        allowed_types: frozenset[URIRef] | None = None,
        may_read: Callable[[str], bool] | None = None,
        guard: ScopeGuard | None = None,
    ) -> AbstractAsyncContextManager[Session]:
        """A session on ``database`` of ``store``; ``listings`` default to the tenant ones, the type sets are PD-6's."""
        return open_session(
            store,
            database=database,
            tenant_iri=tenant,
            principal=principal,
            clock=self._clock,
            iris=self._iris,
            listings=self._listings if listings is None else listings,
            keys=self._keys,
            guards=self._guards,
            dependent_records=self._dependent_records,
            refused_types=refused_types,
            allowed_types=allowed_types,
            record_activities=database != self._system,  # no tenancy activities (message-bus PD-9)
            on_commit=None if database == self._system else self._on_commit,
            removals=self._removals,
            may_read=may_read,
            dependence=self._dependence,
            limits=self._limits,
            guard=guard,
            comment_classes=self._comment_classes,
        )

    async def add_root(
        self, database: str, tenant: str, principal: Principal, obj: BaseModel, *, store: Store
    ) -> None:
        """Store ``obj`` as a new root in ``database`` of ``store``."""
        async with self.open(database, tenant, principal, store=store) as session:
            work = UnitOfWork(session, self._mapper)
            work.add(obj)
            await work.commit()

    async def replace_root(
        self,
        database: str,
        tenant: str,
        principal: Principal,
        obj: BaseModel,
        if_version: str,
        *,
        store: Store,
    ) -> str:
        """Store ``obj`` over the root already there in ``database`` of ``store``, if it still has ``if_version``; answers the new version."""
        async with self.open(database, tenant, principal, store=store) as session:
            return await session.replace_graph(
                str(getattr(obj, "id")),  # noqa: B009 -- a root always has an id
                self._mapper.to_triples(obj),
                if_version,
            )
