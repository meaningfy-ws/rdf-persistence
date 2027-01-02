"""``open_session``: a ``Session`` on one tenant database, inside its span (oversized-modules D-4)."""

from collections.abc import AsyncIterator, Callable, Iterable, Sequence
from contextlib import asynccontextmanager

from rdflib import URIRef

from rdf_persistence.core.domain.generated.rp_core import (
    AggregateKey,
    DependenceLink,
    Principal,
)
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris
from rdf_persistence.persistence.services.catalogue import Catalogue
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.guard_port import WriteGuard
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.referrers import DependentRecords, RemovalRefusal
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_scope import (
    Clock,
    OnCommit,
    session_span,
    utc_now,
)
from rdf_persistence.persistence.services.store import Store


@asynccontextmanager
async def open_session(
    store: Store,
    *,
    database: str,
    tenant_iri: str,
    principal: Principal,
    clock: Clock = utc_now,
    iris: Iris = DEFAULT_IRIS,
    listings: Listings | None = None,
    keys: Sequence[AggregateKey] = (),
    guards: WriteGuard | None = None,
    dependent_records: DependentRecords = (),
    refused_types: frozenset[URIRef] = frozenset(),
    allowed_types: frozenset[URIRef] | None = None,
    record_activities: bool = True,
    on_commit: OnCommit | None = None,
    removals: RemovalRefusal | None = None,
    may_read: Callable[[str], bool] | None = None,
    dependence: Sequence[DependenceLink] = (),
    limits: LimitSettings | None = None,
    guard: ScopeGuard | None = None,
    catalogue: Catalogue | None = None,
    comment_classes: Iterable[URIRef] = (),
) -> AsyncIterator[Session]:
    """Open a session on the tenant database ``database`` for ``principal``; ``iris`` is the IRI policy
    (default: the default policy); ``listings`` lets the session ``find`` aggregates.

    ``keys`` are the keys across aggregates the commits enforce (``schema_structure.aggregate_keys``
    of the schema). With none, no key is enforced: a consumer opening sessions itself passes them.
    ``guards`` vet each add and replace (none: nothing is checked). ``dependent_records`` are the
    ``(class IRI, predicate)`` pairs whose records a remove drops with the aggregate they point at
    (none: a remove drops only the aggregate). A root typed with one of ``refused_types``, or with
    none of ``allowed_types`` when that is set, is refused (app-level-data PD-6).
    ``record_activities`` stores one activity per commit in the provenance graph, what it says about
    the toolkit's own comments in the comment activity graph; ``on_commit`` is
    awaited with the completed activity and the session after each commit, and its failure is logged
    (message-bus PD-9, PD-10). A hook that commits on the session it was given is called again for
    that commit. ``removals`` names the classes whose roots a removal refuses while another aggregate
    refers to them and builds the ``InUse`` (none: no removal is refused for it, as for ``keys``).
    ``may_read`` tells whether the principal may read an aggregate IRI; the session keeps it, exposes
    it as ``Session.may_read`` and, without a ``guard``, checks nothing with it (aggregate-validators
    PD-4); with a ``guard`` the guard's is the predicate, and ``may_read`` given too is refused.
    ``dependence`` are the links of dependence (``schema_structure.dependence_links``) and ``limits`` the central
    limits, whose ``max_roots`` bounds the roots of one commit (default: a fresh ``LimitSettings``). ``guard`` is
    the caller's check; none: system reach, every read and write allowed. ``catalogue`` is the reads of many
    aggregates; none: a ``SparqlCatalogue`` over the store. ``comment_classes`` are the class IRIs below the
    toolkit's ``Comment``: the activity of an aggregate of one is kept with the comment activities, as that of
    an ``oa:Annotation`` always is. The sessions of ``Tenancy`` and ``open_schema_session`` take them from the
    schema; an application with comment classes of its own that opens a session here passes them.
    """
    with session_span(database, guard):
        yield Session(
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
            refused_types=refused_types,
            allowed_types=allowed_types,
            record_activities=record_activities,
            on_commit=on_commit,
            removals=removals,
            may_read=may_read,
            dependence=dependence,
            limits=limits,
            guard=guard,
            catalogue=catalogue,
            comment_classes=comment_classes,
        )
