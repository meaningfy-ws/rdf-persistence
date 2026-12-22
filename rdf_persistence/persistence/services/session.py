"""The session: guarded, tracked commits of whole graphs to one tenant database (PD-5, PD-7, PD-8).

The graph level (PD-7a) works on an aggregate's root IRI and its triples. An aggregate lives in
the one graph ``graph_iri(root)``; the tenant's root object lives in the tenant's meta graph, which
has no registry entry, while the graphs loaded for the root are registered like any aggregate's.
Every commit writes a fresh version token and is confirmed by an ``ASK`` for it. Several commits
can be made in one ``Transaction`` (``Session.transaction()``): one update request, all or nothing,
and ``request_text`` builds that request from the guards and operations of its changes (PD-2, PD-5).
A session opened with ``keys`` (unique keys across aggregates, see ``services.unique_keys``) adds one
guard per key a change claims, so the check and the write are one request; a clash is a ``KeyConflict``.
"""

import logging
from collections.abc import AsyncIterator, Callable, Iterable, Sequence
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from pydantic import BaseModel
from rdflib import BNode, Graph, Literal, URIRef

from rdf_persistence.core.domain.exceptions import NotFound
from rdf_persistence.core.domain.generated.rp_core import (
    AggregateKey,
    DependenceLink,
    KeyDuplicate,
    Principal,
)
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.files.domain.generated.rp_files import RdfFormat
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.catalogue import Catalogue
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import ReferrerRow
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    AggregateHead,
    ChangeKind,
    CommitChange,
    Condition,
    ListPlan,
)
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.guard_port import WriteGuard
from rdf_persistence.persistence.services.head_reads import head_graph
from rdf_persistence.persistence.services.key_reads import KeyReads
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.outbox import Outbox
from rdf_persistence.persistence.services.referrers import (
    DependentRecords,
    Readable,
    RemovalRefusal,
)
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.persistence.services.session_parts import SessionParts
from rdf_persistence.persistence.services.session_scope import (
    Clock,
    CommitRules,
    OnCommit,
    SessionScope,
    session_span,
    utc_now,
)
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.persistence.services.transaction import Transaction
from rdf_persistence.provenance.services.provenance import Served

log = logging.getLogger(__name__)


class Session:
    """Reads and commits whole graphs of one tenant database on behalf of one principal."""

    def __init__(
        self,
        store: Store,
        *,
        database: str,
        tenant_iri: str,
        principal: Principal,
        clock: Clock,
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
    ) -> None:
        """``dependence`` are the schema's links of dependence and ``limits`` the central limits, whose
        ``max_roots`` bounds the roots of one commit, cascades included (dependent-aggregates PD-2,
        PD-6, D-9); both are kept here. Without ``limits`` a fresh ``LimitSettings`` gives the
        default, so a cascade is always bounded (A-8). ``guard``, ``catalogue``: as ``open_session``."""
        self._scope = SessionScope.of(
            store,
            database=database,
            tenant_iri=tenant_iri,
            principal=principal,
            clock=clock,
            iris=iris,
            may_read=may_read,  # kept for the reader; the session checks nothing with it (PD-4)
            catalogue=catalogue,
            guard=guard,
        )
        self._rules = CommitRules(
            keys=tuple(keys),
            guards=guards,
            dependent_records=tuple(dependent_records),
            refused_types=refused_types,
            allowed_types=allowed_types,
            record_activities=record_activities,
            on_commit=on_commit,
            removals=removals,
            dependence=tuple(dependence),
            max_roots=(limits or LimitSettings()).max_roots,
        )
        self._parts = SessionParts.of(self._scope, self._rules, listings, log)  # its log: DD-9
        self._reads = self._parts.reads
        self._keys = KeyReads(self._scope, self._rules)
        self._outbox = Outbox(self._scope)

    @property
    def catalogue(self) -> Catalogue:
        """The port every read of many aggregates goes through: ``page`` and ``find`` here, the members route and the checked read."""
        return self._scope.catalogue

    @property
    def database(self) -> str:
        """The name of the tenant database this session works on, which also names the tenant's file bucket."""
        return self._scope.database

    @property
    def principal(self) -> Principal:
        """The principal this session writes for."""
        return self._scope.principal

    @property
    def tenant(self) -> str:
        """The IRI of the tenant this session reads and writes; for an application session, the application IRI."""
        return self._scope.tenant

    @property
    def dependence(self) -> tuple[DependenceLink, ...]:
        """The links of dependence of the schema this session was opened with (none: no part depends)."""
        return self._rules.dependence

    @property
    def max_roots(self) -> int:
        """The most roots one commit may hold, cascades included."""
        return self._rules.max_roots

    @property
    def guard(self) -> ScopeGuard | None:
        """The caller's check this session was opened with; none: system reach."""
        return self._scope.guard

    @property
    def may_read(self) -> Callable[[str], bool] | None:
        """Whether the principal may read an aggregate IRI: the guard's when the session has one, else
        the predicate the caller gave (``None`` if none). Only the guard is checked by the session."""
        return self._scope.may_read

    def now(self) -> datetime:
        """The time by this session's clock, the one its writes are stamped with."""
        return self._scope.clock()

    async def assignees(self, root: str) -> frozenset[str]:
        """The principals assigned to ``root``, in one query; the read is checked by the guard."""
        return await self._reads.assignees(root)

    async def get_graph(self, iri: str) -> Stored:
        """``(graph, graph_iri, version)`` of the aggregate: its stored triples with the bookkeeping,
        the IRI of the named graph that holds them, and its version token.

        The graph IRI is where the tracking statements are made (PD-7); hand it to
        ``Mapper.from_graph``.

        Outside a trusted block, a session with a guard returns the graph through ``guard.visible``:
        the protected slots the caller may not read, and the parts only they reach, are left out; the
        graph IRI and the version are the same for every caller.

        Raises:
            NotFound: The aggregate has no graph.
            DatabaseGone: The tenant database does not exist.
        """
        graph, graph_iri, version = await self._reads.get_graph(iri)
        guard = self._scope.checking
        return (graph if guard is None else guard.visible(iri, graph)), graph_iri, version

    async def head_graph(self, iri: str, *, sample: URIRef) -> Stored:
        """As ``get_graph``, where the graph holds at most one statement of the predicate ``sample``:
        a literal one if the store holds any.

        For a read that needs whether the caller sees a large slot, not its values.

        Raises:
            NotFound: The aggregate has no graph.
            DatabaseGone: The tenant database does not exist.
        """
        graph, graph_iri, version = await head_graph(self._scope, self._reads, iri, sample)
        guard = self._scope.checking
        return (graph if guard is None else guard.visible(iri, graph)), graph_iri, version

    async def stored_graph(self, iri: str) -> Stored:
        """As ``get_graph``, whatever the caller may not read left in.

        The toolkit's own read for its checks (a version, a state, a comment's target); the aggregate
        check is kept. Never the source of a surface's answer: that is ``get_graph`` (DD-2).

        Raises:
            NotFound: The aggregate has no graph.
            DatabaseGone: The tenant database does not exist.
        """
        return await self._reads.get_graph(iri)

    async def completed(self, iri: str, body: Graph, *, stored: Stored | None = None) -> Graph:
        """``body``, a replace of the aggregate ``iri``, with the stored statements the caller may not read kept (D-5).

        ``body`` itself comes back for a session without a guard, inside a trusted block, or under a
        policy with no slot rules. Else, in this order: the caller must read ``iri`` (an outsider gets
        ``NotFound`` before any slot is mentioned), the stored graph is read (none stored is a create;
        ``stored``, the caller's own read of it, spares the read, DD-12), the caller must be allowed
        that change, then the guard completes the body.

        Raises:
            NotFound: The caller may not see the aggregate.
            Forbidden: The caller may not make the change, or the body drops, re-mints or states a hidden slot.
            InvalidBody: The body names a part stored but outside the caller's view.
        """
        guard = self._scope.checking
        if guard is None or not guard.has_slot_rules:
            return body
        guard.require_read(iri)
        try:
            old: Graph | None = (stored if stored is not None else await self.stored_graph(iri))[0]
        except NotFound:
            old = None
        kind = ChangeKind.CREATED if old is None else ChangeKind.REPLACED
        await guard.require_commit([CommitChange(root=iri, kind=kind)])
        return guard.completed(iri, body, old)

    async def page(self, plan: ListPlan) -> Graph:
        """The triples of the aggregates of one page of a listing, and the size of the whole listing.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        return await self._reads.page(plan)

    async def referrer_rows(self, iri: str) -> list[ReferrerRow]:
        """What the tenant's aggregate graphs say that refers to ``iri``, one row per referrer, type and link.

        A link whose predicate and referrer class equal a ``dependent_records`` pair of this session (the
        pairs a remove drops with its target) is left out. No read access to the referrer is checked:
        the caller decides what to show. Outside a trusted block, a row whose link is a slot the caller
        may not read is left out (fine-grained-access D-4); the commit's own checks read every row.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        return await self._reads.referrer_rows(iri)

    async def root_values(
        self, iri: str, predicates: Sequence[URIRef]
    ) -> dict[URIRef, set[URIRef | Literal | BNode]]:
        """What the aggregate ``iri`` states of its root with each of ``predicates``, in one query.

        Every predicate is a key, with no values when the aggregate does not state it or is not stored.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        return await self._reads.root_values(iri, predicates)

    async def root_texts(self, iris: Sequence[str], predicate: URIRef) -> dict[str, str]:
        """The text each of ``iris`` states of its root with ``predicate``, in one query.

        The text is the lexically smallest of the root's literal values; a value that is not a
        literal is ignored, and an IRI with no literal is not a key. No IRIs send no query. No
        access is checked.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        return await self._reads.root_texts(iris, predicate)

    def not_aggregates(self, iris: Iterable[str]) -> list[str]:
        """The ``iris`` the policy does not mint for an aggregate of this tenant."""
        return self._reads.not_aggregates(iris)

    async def heads(self, iris: Sequence[str]) -> list[AggregateHead]:
        """The IRI, types and version of each of ``iris`` that is a registered aggregate, in IRI order.

        No IRIs send no query. An IRI with no stored aggregate, or that the read guard hides, has no head.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        return await self._reads.heads(iris)

    async def graphs_with(
        self, predicate: URIRef, obj: URIRef | Literal | None = None
    ) -> dict[str, Graph]:
        """The stored triples of each registered aggregate whose root has ``predicate`` (with
        ``obj`` as its object, when given), one ``Graph`` per root, keyed by the root's IRI.

        Triples about another subject inside an aggregate's graph stay in that aggregate's graph.
        No access is checked and no schema name is known: the caller decodes each graph.

        The graphs are whole as stored, unfiltered by slot rules (as ``stored_graph``): never a
        surface's source unless the caller filters each graph for the reader first.

        Internal to the toolkit's own services (D-15): a consumer's code reads by slot value with
        ``ServiceKit.aggregates_with``, which checks access.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        return await self._reads.graphs_with(predicate, obj)

    async def activities(
        self, type_iri: URIRef, predicate: URIRef, obj: URIRef, *, entity: URIRef | None = None
    ) -> dict[str, Graph]:
        """The activities of the provenance graph typed ``type_iri`` that have the statement
        ``(activity, predicate, obj)``, each with all its own statements and those of its
        generations and invalidations, one ``Graph`` per activity, keyed by its IRI. With
        ``entity``, only those with a generation of that entity.

        No access is checked and no schema name is known: the caller decodes each graph.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        return await self._outbox.activities(type_iri, predicate, obj, entity=entity)

    async def history(self, iri: str, *, limit: int, offset: int) -> tuple[dict[str, Graph], int]:
        """One page of the activities of the provenance graph that generated or invalidated a
        version of the aggregate ``iri``, oldest first by start time and then IRI as the page is
        selected: the graphs by activity IRI, unordered (the caller orders them), each with its own
        statements and those of its generations and invalidations (the relay plumbing left out), and
        the number of activities the page selected. No access is checked.

        Raises:
            SparqlError: ``iri`` could change the meaning of the query.
            DatabaseGone: The tenant database does not exist.
        """
        return await self._outbox.history(iri, limit=limit, offset=offset)

    async def pending_activities(self) -> list[tuple[str, Graph]]:
        """The activities of the provenance graph that wait to be relayed, each with its own
        statements and those of its parts (the relay plumbing left out), by ``pendingSince`` and
        then by IRI. No access is checked.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        return await self._outbox.pending_activities()

    async def relayed_since(
        self, iri: str, window: timedelta, now: datetime
    ) -> list[tuple[str, Graph]] | None:
        """The activities relayed no earlier than the activity ``iri`` and no earlier than ``now - window``,
        ``iri`` itself left out, each with its own statements and those of its parts (the relay plumbing
        left out), by ``relayedAt`` and then by IRI; ``None`` when ``iri`` is unknown, was never relayed
        (or its mark is no timestamp), or was relayed before the window. No access is checked.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        return await self._outbox.relayed_since(iri, window, now)

    async def mark_relayed(self, iri: str) -> None:
        """Replace the pending mark of the activity ``iri`` by ``rp:relayedAt`` at the store's
        clock; nothing happens if it is not pending, so a second call changes nothing.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        await self._outbox.mark_relayed(iri)

    async def mark_failed(self, iri: str) -> None:
        """As ``mark_relayed``, with ``rp:publicationFailed``: the activity is given up."""
        await self._outbox.mark_failed(iri)

    def activity_iri(self, command_id: str) -> str:
        """The IRI the commit serving the command ``command_id`` records as its activity under the
        IRI policy (activity-iri-policy PD-6): the activity template filled with the command's UUID.

        Args:
            command_id: A command's ``urn:uuid:`` id, or an activity IRI this tenant's policy minted.

        Raises:
            ValueError: ``command_id`` is neither, for example a foreign activity IRI or another
                tenant's.
        """
        return self._outbox.activity_iri(command_id)

    async def is_recorded(self, activity_iri: str) -> bool:
        """Whether the provenance graph holds a statement about ``activity_iri``: one cheap ``ASK``
        that also shows the tenant database is there and the store answers. No access is checked.

        Raises:
            DatabaseGone: The tenant database does not exist.
            StoreUnavailable: The store does not answer.
        """
        return await self._outbox.is_recorded(activity_iri)

    async def matches(self, iri: str, class_iri: str, conditions: Sequence[Condition]) -> bool:
        """Whether the aggregate ``iri`` is of exactly the class ``class_iri`` and holds every condition.

        The conditions are those of a ``ListPlan``, equality or contains, rendered as the listing
        renders them (``condition_patterns``), so this agrees with what ``find`` lists. No access
        is checked.

        Raises:
            InvalidIri: ``iri`` is not an aggregate IRI the policy mints for the tenant.
            DatabaseGone: The tenant database does not exist.
        """
        return await self._reads.matches(iri, class_iri, conditions)

    async def find(self, cls: type[BaseModel], **equals: object) -> list[str]:
        """The IRIs of the tenant's aggregates of ``cls`` whose slots equal ``equals``, in IRI order.

        A list or tuple value asks for all its items. A ``Contains`` value, alone or as an item,
        asks for a case-insensitive substring of a string slot instead of its value:
        ``find(Book, label=Contains(text="dune"))``. A ``None`` asks for the aggregates with no
        value for the slot (``find(Book, published=None)``); it stands alone, not in a list, and a
        slot with a default is never absent. A dotted keyword goes through up to ``MAX_HOPS``
        (``listing.py``) references to other aggregates, passed as ``**{"written_by.label": "Frank Herbert"}``: the last segment
        is a slot of the referenced class, and the value is an equality, a ``Contains`` or a
        list as for any slot (``None`` is refused: absence takes a slot of the class, not a path).
        Each dotted keyword is its own condition (DEC-4): two of them need not hold of the same
        referenced aggregate. Prohibitions are ignored (PD-6): a hidden
        duplicate is still a duplicate; check each IRI with ``require_aggregate`` before showing it.

        Not a snapshot: the pages are separate queries, so a concurrent write can slip past a
        uniqueness check made with it; declare a unique key across aggregates instead, which the
        commit enforces (``keys``, ``open_session``). With no filters it reads every aggregate of the class, so
        never pass caller input unfiltered.

        Raises:
            RuntimeError: The session was opened without listings.
            ValueError: ``cls`` is not an aggregate root with a path in the tenant databases, or a
                list value is empty.
            BadQuery: A name is not a slot a listing may filter on, a value whose text is not a
                value of its slot (each value is taken as its RDF text: ``5`` for a string slot is
                ``"5"``; a rule's reader checks the Python type strictly), or a ``Contains`` is on
                a slot that is not text or has an empty text.
            DatabaseGone: The tenant database does not exist.
        """
        return await self._reads.find(cls, **equals)

    async def find_graphs(
        self, cls: type[BaseModel], hidden: Iterable[str], /, **equals: object
    ) -> AsyncIterator[tuple[URIRef, Graph]]:
        """The aggregates of ``cls`` whose slots equal ``equals`` (as in ``find``), each as its root IRI
        and its whole graph, in IRI order, leaving out the ``hidden`` graphs.

        The graph of an aggregate holds every subject it stores, even one another aggregate stores
        too. Access is the caller's: the service kit checks it and passes the hidden graphs.

        Raises:
            RuntimeError, ValueError, BadQuery, DatabaseGone: As ``find``.
        """
        async for item in self._reads.find_graphs(cls, hidden, **equals):
            yield item

    async def add_graph(
        self,
        iri: str,
        triples: Iterable[Triple],
        loaded_graphs: Sequence[URIRef] = (),
        served: Served | None = None,
    ) -> str:
        """Store a new aggregate and register its ``loaded_graphs``; returns its first version.

        ``served`` is the command this commit carries out, recorded as its activity (see ``transaction``).

        Raises:
            InvalidIri: ``iri`` is not an aggregate IRI the policy mints for the tenant, or a loaded
                graph is not one it mints for ``iri`` or is owned by another aggregate; nothing is
                written.
            Conflict: The aggregate already has a graph.
            KeyConflict: Another aggregate of the tenant holds a value of a key the aggregate claims.
            InvalidBody: A key slot has two values or more; nothing is written.
        """
        async with self.transaction(served) as transaction:
            return await transaction.add_graph(iri, triples, loaded_graphs)

    async def replace_graph(
        self,
        iri: str,
        triples: Iterable[Triple],
        if_version: str,
        loaded_graphs: Sequence[URIRef] | None = None,
        served: Served | None = None,
    ) -> str:
        """Replace the aggregate if it still has ``if_version``; returns the new version token.

        ``loaded_graphs`` is the aggregate's loaded graphs afterwards: ``None`` keeps those already
        registered, a list replaces them (an empty one drops them all).

        Raises:
            InvalidIri: ``iri`` is not an aggregate IRI the policy mints for the tenant, or a loaded
                graph is not one it mints for ``iri`` or is owned by another aggregate; nothing is
                written.
            NotFound: The aggregate has no graph.
            Conflict: Its version is not ``if_version``; nothing changed. The write guards run only
                when it is, so a stale write never meets a guard's refusal (#708).
            Forbidden: The write guards refuse the state or the class of an aggregate under a workflow.
            KeyConflict: Another aggregate of the tenant holds a value of a key the aggregate claims.
            InvalidBody: A key slot has two values or more; nothing is written.
        """
        async with self.transaction(served) as transaction:
            return await transaction.replace_graph(iri, triples, if_version, loaded_graphs)

    async def load_graph(self, iri: str, data: bytes, *, rdf_format: RdfFormat) -> URIRef:
        """Parse ``data`` into a new named graph of the aggregate ``iri``; returns its IRI.

        The graph belongs to the aggregate once a commit passes the IRI as ``loaded_graphs``. A marker
        with the load time goes to the registry first, for the live-tenant sweep.

        Raises:
            InvalidIri: ``iri`` is not an aggregate IRI the policy mints for the tenant.
            InvalidGraph: The data does not parse as ``rdf_format``, or a JSON-LD file declares a
                graph of its own, holds a relative or invalid IRI, gives a ``@context`` that is not
                in the document, or is not an object or array (the message is the reason; the adopt
                how-to lists each); nothing is written.
            DatabaseGone: The tenant database does not exist.
        """
        return await self._parts.loaded.load_graph(iri, data, rdf_format=rdf_format)

    async def loaded_graph(self, iri: str, graph_iri: str) -> Graph:
        """The triples of ``graph_iri``, a graph loaded for the aggregate ``iri``.

        The session checks no access; the caller gates the read like ``get_graph`` (PD-7). The triples
        are as stored, not filtered by slot rules: a consumer route must not take a key (a file key, a
        name) from a slot the caller may not read.

        Raises:
            InvalidIri: ``iri`` is not an aggregate IRI the policy mints for the tenant.
            NotFound: ``graph_iri`` is not a graph loaded for the aggregate.
            DatabaseGone: The tenant database does not exist.
        """
        return await self._parts.loaded.loaded_graph(iri, graph_iri)

    async def loaded_graphs(self, iri: str) -> list[URIRef]:
        """The IRIs of the graphs loaded for the aggregate ``iri``, sorted by IRI (not load order).

        The session checks no access; the caller gates the read like ``get_graph`` (PD-7). The IRIs
        are as stored: a consumer route must not take a key from a slot the caller may not read.

        Raises:
            InvalidIri: ``iri`` is not an aggregate IRI the policy mints for the tenant.
            NotFound: The aggregate has no graph.
            DatabaseGone: The tenant database does not exist.
        """
        return await self._parts.loaded.loaded_graphs(iri)

    async def named_file_keys(self, keys: Iterable[str]) -> set[str]:
        """The members of ``keys`` that some graph of the tenant database still names in ``rp:fileKey``."""
        return await self._keys.named_file_keys(keys)

    async def key_duplicates(self) -> list[KeyDuplicate]:
        """The key values two aggregates of the tenant or more hold now, for the keys of the session.

        Read-only (PD-11): an operator runs it after declaring a key and before deploying it. Ordered
        by key name, then values, then roots; a session without keys reports nothing and asks nothing.

        The session checks no access: every aggregate counts, whatever the principal may see; it is
        an operator's tool.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        return await self._keys.key_duplicates()

    async def remove(
        self,
        iri: str,
        if_version: str,
        served: Served | None = None,
        *,
        readable: Readable | None = None,
    ) -> None:
        """Delete the aggregate's graph, loaded graphs and registry entries if it still has ``if_version``.

        ``readable`` is what ``transaction`` takes.

        Raises:
            NotFound: The aggregate has no graph.
            Conflict: Its version is not ``if_version``; nothing changed.
            InUse: (a ``Conflict``) The session has ``removals``, the aggregate is of a refusing class
                and another aggregate refers to it when the request is applied; nothing changed.
        """
        async with self.transaction(served, readable=readable) as transaction:
            await transaction.remove(iri, if_version)

    @asynccontextmanager
    async def transaction(
        self, served: Served | None = None, *, readable: Readable | None = None
    ) -> AsyncIterator["Transaction"]:
        """Collect aggregate writes and commit them as one update request, all or nothing (PD-5).

        ``add_graph``, ``replace_graph`` and ``remove`` on the yielded ``Transaction`` take the
        arguments of the session's own, check what those check and send nothing; leaving the block
        cleanly sends one request. An exception inside the block, or a block with no change, sends
        nothing. The request also stores the commit's activity (message-bus PD-6): the standard one,
        or ``served``, a command's ``Served`` (``Mapper.served``), which serves this one commit. A
        ``Served`` is trusted: its toolkit-filled slots other than the session's are stored as the
        caller set them.

        Raises:
            ValueError: ``served`` is given to a session that neither records activities nor has
                a hook, which would drop its statements.
            RuntimeError: (at the commit) ``served`` has served a commit already; nothing is sent.
                A ``Served`` is spent as the request is sent, so an empty block spends nothing.
            ValueError: (from a change) The aggregate already has a change in this transaction.
            RuntimeError: (from a change) The block has ended, so the change would be dropped.
            Conflict: A guard failed, so nothing changed; ``iris`` names the roots found conflicting.
            KeyConflict: (a ``Conflict``) A value of a key is claimed twice, or held by another
                aggregate; ``iris`` and ``keys`` name the roots and keys. The store's side of it is
                a diagnosis, like ``Conflict.iris``.
            InUse: (a ``Conflict``) The session has ``removals`` and the commit removes a root of a
                refusing class that another aggregate refers to, or that an add or replace of the
                same commit names; nothing changed. ``readable`` is the callable ``removals`` asks
                which referrers the caller may see (none: the session's full reach).
        """
        transaction = Transaction(self._parts, self, served, readable)
        try:
            yield transaction
            await transaction.commit()
        finally:
            transaction._end()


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
) -> AsyncIterator[Session]:
    """Open a session on the tenant database ``database`` for ``principal``; ``iris`` is the IRI policy
    (default: the default policy); ``listings`` lets the session ``find`` aggregates.

    ``keys`` are the keys across aggregates the commits enforce (``schema_structure.aggregate_keys``
    of the schema). With none, no key is enforced: a consumer opening sessions itself passes them.
    ``guards`` vet each add and replace (none: nothing is checked). ``dependent_records`` are the
    ``(class IRI, predicate)`` pairs whose records a remove drops with the aggregate they point at
    (none: a remove drops only the aggregate). A root typed with one of ``refused_types``, or with
    none of ``allowed_types`` when that is set, is refused (app-level-data PD-6).
    ``record_activities`` stores one activity per commit in the provenance graph; ``on_commit`` is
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
    aggregates; none: a ``SparqlCatalogue`` over the store.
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
        )
