"""The schema-driven session: a session whose invariants come from the schema (safe-defaults DEC-4, DEC-5, D-2).

``open_session`` enforces nothing it is not given: with no ``keys`` or ``removals`` a commit checks neither.
``schema_invariants`` derives the four from the schema, and ``open_schema_session`` opens a session with
them, so a consumer opening sessions itself is safe by default and switches an invariant off by name.
"""

from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass, replace

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import URIRef

from rdf_persistence.collaboration.services.discussion import dependent_records
from rdf_persistence.collaboration.services.referenced_removals import ReferencedRemovals
from rdf_persistence.core.domain.generated.rp_core import AggregateKey, DependenceLink, Principal
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.guard_port import WriteGuard
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.referrers import DependentRecords, RemovalRefusal
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.persistence.services.session import Session, open_session
from rdf_persistence.persistence.services.session_scope import Clock, OnCommit, utc_now
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.schema.services.schema_structure import dependence_links
from rdf_persistence.schema.services.served_structure import aggregate_keys

INVARIANTS = ("keys", "removals", "dependent_records", "dependence")


@dataclass(frozen=True)
class SessionInvariants:
    """What a session enforces that the schema decides: the keys across aggregates, the removal refusal,
    the records a remove drops and the links of dependence. A field's empty value is what ``open_session``
    defaults it to."""

    keys: Sequence[AggregateKey] = ()
    removals: RemovalRefusal | None = None
    dependent_records: DependentRecords = ()
    dependence: Sequence[DependenceLink] = ()


def schema_invariants(
    view: SchemaView, limits: LimitSettings | None = None, *, without: frozenset[str] = frozenset()
) -> SessionInvariants:
    """The invariants of ``view``, less the fields named in ``without`` (each gives its empty value).

    ``limits`` are the central limits the removal refusal caps its named referrers by (default: a fresh
    ``LimitSettings``).

    Raises:
        ValueError: A name in ``without`` is not one of ``keys``, ``removals``, ``dependent_records``
            or ``dependence``.
    """
    unknown = sorted(without - set(INVARIANTS))
    if unknown:
        raise ValueError(
            f"unknown invariant {', '.join(unknown)}; the names are {', '.join(INVARIANTS)}"
        )
    derived = SessionInvariants(
        keys=aggregate_keys(view),
        removals=ReferencedRemovals(view, limits or LimitSettings()),
        dependent_records=dependent_records(view),
        dependence=dependence_links(view),
    )
    return replace(derived, **{name: getattr(SessionInvariants(), name) for name in without})


def open_schema_session(  # noqa: PLR0913 - open_session's own arguments, passed by name (D-2)
    store: Store,
    view: SchemaView,
    *,
    database: str,
    tenant_iri: str,
    principal: Principal,
    without: frozenset[str] = frozenset(),
    guards: WriteGuard | None = None,
    limits: LimitSettings | None = None,
    clock: Clock = utc_now,
    iris: Iris = DEFAULT_IRIS,
    listings: Listings | None = None,
    refused_types: frozenset[URIRef] = frozenset(),
    allowed_types: frozenset[URIRef] | None = None,
    record_activities: bool = True,
    on_commit: OnCommit | None = None,
    may_read: Callable[[str], bool] | None = None,
    guard: ScopeGuard | None = None,
) -> AbstractAsyncContextManager[Session]:
    """A session on ``database`` for ``principal`` that enforces ``view``'s invariants, but those named in ``without``.

    Every other argument is ``open_session``'s, with its default. Write guards are the caller's
    (``guards``), not derived. ``guard`` is the caller's check; none: system reach, every read and
    write allowed. The schema's invariants still apply under a guard.

    Raises:
        ValueError: A name in ``without`` is unknown (see ``schema_invariants``); no session is opened.
    """
    return _opened(
        store,
        schema_invariants(view, limits, without=without),
        database=database,
        tenant_iri=tenant_iri,
        principal=principal,
        guards=guards,
        limits=limits,
        clock=clock,
        iris=iris,
        listings=listings,
        refused_types=refused_types,
        allowed_types=allowed_types,
        record_activities=record_activities,
        on_commit=on_commit,
        may_read=may_read,
        guard=guard,
    )


@asynccontextmanager
async def _opened(  # noqa: PLR0913 - open_session's own arguments, passed by name (D-2)
    store: Store,
    invariants: SessionInvariants,
    *,
    database: str,
    tenant_iri: str,
    principal: Principal,
    guards: WriteGuard | None,
    limits: LimitSettings | None,
    clock: Clock,
    iris: Iris,
    listings: Listings | None,
    refused_types: frozenset[URIRef],
    allowed_types: frozenset[URIRef] | None,
    record_activities: bool,
    on_commit: OnCommit | None,
    may_read: Callable[[str], bool] | None,
    guard: ScopeGuard | None,
) -> AsyncIterator[Session]:
    async with open_session(
        store,
        database=database,
        tenant_iri=tenant_iri,
        principal=principal,
        clock=clock,
        iris=iris,
        listings=listings,
        keys=invariants.keys,
        guards=guards,
        dependent_records=invariants.dependent_records,
        refused_types=refused_types,
        allowed_types=allowed_types,
        record_activities=record_activities,
        on_commit=on_commit,
        removals=invariants.removals,
        may_read=may_read,
        dependence=invariants.dependence,
        limits=limits,
        guard=guard,
    ) as session:
        yield session
