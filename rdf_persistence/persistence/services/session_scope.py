"""What one session is built from, and the reads and writes every part of it shares (split-the-session D-2).

``SessionScope`` holds the store, the tenant, the principal and the clock of one session, and is the
only code of the session that calls the ``Store`` or builds the catalogue. ``CommitRules`` holds the
rules a commit follows. Both are frozen dataclasses of behaviour objects (a ``Store``, callables,
guards), not LinkML models: P-0007 covers data.
"""

from collections.abc import Awaitable, Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Self, cast

from opentelemetry.trace import Span
from opentelemetry.util.types import Attributes
from rdflib import Graph, URIRef
from rdflib.query import Result, ResultRow

from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import log_extra, tracer
from rdf_persistence.core.domain.exceptions import InvalidIri
from rdf_persistence.core.domain.generated.rp_core import (
    AggregateKey,
    DependenceLink,
    Principal,
)
from rdf_persistence.core.domain.sparql import SparqlTerm, fill
from rdf_persistence.iris.domain.layout import comment_activities, graph_iri
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.catalogue import Catalogue
from rdf_persistence.persistence.services.guard_port import WriteGuard
from rdf_persistence.persistence.services.referrers import DependentRecords, RemovalRefusal
from rdf_persistence.persistence.services.scope_guard import GuardedCatalogue, ScopeGuard
from rdf_persistence.persistence.services.sparql_catalogue import SparqlCatalogue
from rdf_persistence.persistence.services.store import Store, result_rows
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity

if TYPE_CHECKING:
    from rdf_persistence.persistence.services.session import Session

Clock = Callable[[], datetime]
# What a session hands every commit's completed activity to, after the commit (PD-10).
OnCommit = Callable[[Activity, "Session"], Awaitable[None]]


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class SessionInvariants:
    """What a session enforces that the schema decides: the keys across aggregates, the removal refusal,
    the records a remove drops and the links of dependence. A field's empty value is what ``open_session``
    defaults it to."""

    keys: Sequence[AggregateKey] = ()
    removals: RemovalRefusal | None = None
    dependent_records: DependentRecords = ()
    dependence: Sequence[DependenceLink] = ()


@contextmanager
def session_span(database: str, guard: ScopeGuard | None) -> Iterator[Span]:
    """The span a session lives in; ``rp.access.reach`` names its reach, ``caller`` or ``system`` (no guard).

    It only groups: a failure leaves it unmarked, for the span of the work that failed (a commit, a
    relay's database) carries it. Like the write spans it names the database and no tenant id
    (``reference/telemetry.adoc``).
    """
    context = LogContext(step="session", db_namespace=database)
    attributes = cast(Attributes, log_extra(context))
    with tracer.start_as_current_span(
        "rp.session", attributes=attributes, record_exception=False, set_status_on_exception=False
    ) as span:
        span.set_attribute("rp.access.reach", "system" if guard is None else "caller")
        yield span


@dataclass(frozen=True)
class SessionScope:
    """The store, tenant, principal and clock one session reads and writes with.

    Build it with ``SessionScope.of``. ``may_read`` is the read predicate the caller gave, kept for
    the reader (without a ``guard`` the session checks nothing with it, PD-4; with one it is the guard's); ``registry``, ``provenance`` and
    ``comment_activities`` are the tenant's graphs, derived from ``iris``. ``guard`` is the caller's check below every surface
    (enforcement-in-the-core D-4); none: system reach, nothing is checked.
    """

    store: Store
    database: str
    tenant: str
    principal: Principal
    clock: Clock
    iris: Iris
    registry: URIRef
    provenance: URIRef
    comment_activities: URIRef
    may_read: Callable[[str], bool] | None
    catalogue: Catalogue
    guard: ScopeGuard | None = None

    @classmethod
    def of(
        cls,
        store: Store,
        *,
        database: str,
        tenant_iri: str,
        principal: Principal,
        clock: Clock,
        iris: Iris,
        may_read: Callable[[str], bool] | None,
        catalogue: Catalogue | None,
        guard: ScopeGuard | None = None,
    ) -> Self:
        """The scope of a session; without ``catalogue``, a ``SparqlCatalogue`` over ``store``.

        With a ``guard``, ``may_read`` is the guard's and the catalogue leaves the guard's hidden
        graphs out.

        Raises:
            ValueError: Both ``guard`` and ``may_read`` are given (one source of the read predicate).
        """
        if guard is not None and may_read is not None:
            raise ValueError("pass a guard or may_read, not both: the guard is the read predicate")
        registry = iris.registry(tenant_iri)
        reads = SparqlCatalogue(store, database, registry) if catalogue is None else catalogue
        provenance = iris.provenance(tenant_iri)
        return cls(
            store=store,
            database=database,
            tenant=str(tenant_iri),  # a URIRef never equals a str (PD-12)
            principal=principal,
            clock=clock,
            iris=iris,
            registry=registry,
            provenance=provenance,
            comment_activities=comment_activities(provenance),
            may_read=may_read if guard is None else guard.may_read,
            catalogue=reads if guard is None else GuardedCatalogue(reads, guard),
            guard=guard,
        )

    @property
    def checking(self) -> ScopeGuard | None:
        """The guard to ask, or none when there is no guard or the task is inside a trusted block."""
        guard = self.guard
        return None if guard is None or guard.is_trusted else guard

    def graph(self, iri: str) -> URIRef:
        """The graph of the aggregate ``iri``, or the meta graph for the tenant root."""
        if (guard := self.checking) is not None:
            guard.require_read(iri)
        if not self.iris.is_aggregate(self.tenant, iri):
            raise InvalidIri(f"{iri!r} is not an aggregate IRI of the tenant {self.tenant!r}")
        if str(iri) == self.tenant:
            return self.iris.meta(self.tenant)
        return graph_iri(iri)

    def visible(self, iri: str, graph: Graph) -> Graph:
        """What the caller may see of the stored ``graph`` of the aggregate ``iri``."""
        guard = self.checking
        return graph if guard is None else guard.visible(iri, graph)

    async def query(self, text: str) -> Result:
        """The answer of the SPARQL query ``text`` over the session's database."""
        return await self.store.query(self.database, text)

    async def rows(self, text: str) -> list[ResultRow]:
        """The result rows of the ``SELECT`` ``text``."""
        return result_rows(await self.query(text))

    async def ask(self, template: str, **terms: SparqlTerm) -> bool:
        """The answer of the ``ASK`` query ``template`` filled with ``terms``."""
        return await self.asked(fill(template, **terms))

    async def asked(self, text: str) -> bool:
        """The answer of the filled ``ASK`` query ``text``."""
        result = await self.query(text)
        return bool(result.askAnswer)

    async def update(self, text: str) -> None:
        """Run the SPARQL update ``text`` over the session's database."""
        await self.store.update(self.database, text)

    async def put_graph(self, graph: URIRef, data: Graph) -> None:
        """Replace the named graph ``graph`` with ``data``."""
        await self.store.put_graph(self.database, graph, data)


def cascaded_graph(scope: SessionScope, iri: str) -> URIRef:
    """The graph of a part a removal cascades to, claimed without the read check (DD-31).

    Persistence-internal: only the cascade and the commit that follows it use it. The commit's
    guard still judges the part (``ChangeKind.CASCADED``).
    """
    return replace(scope, guard=None).graph(iri)


@dataclass(frozen=True)
class CommitRules:
    """The rules a commit follows: the keys, guards and type sets, and what a commit records (D-2).

    ``dependence`` are the schema's links of dependence and ``max_roots`` bounds the roots of one
    commit, cascades included (dependent-aggregates PD-2, PD-6, D-9).
    """

    keys: tuple[AggregateKey, ...]
    guards: WriteGuard | None
    dependent_records: DependentRecords  # (class, link) pairs a remove also drops (PD-15)
    refused_types: frozenset[URIRef]
    allowed_types: frozenset[URIRef] | None
    record_activities: bool  # one activity per commit (message-bus PD-9)
    on_commit: OnCommit | None  # awaited with the completed activity after a commit (PD-10)
    removals: RemovalRefusal | None  # none: no removal is refused for being referenced (PD-7)
    dependence: tuple[DependenceLink, ...]
    max_roots: int
    comment_classes: frozenset[URIRef]  # beside oa:Annotation, whose activities are a comment's
