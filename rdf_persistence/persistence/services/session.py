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
import uuid
from collections.abc import (
    AsyncIterator,
    Callable,
    Iterable,
    Sequence,
)
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from types import MappingProxyType

from pydantic import BaseModel
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.query import ResultRow

from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import traced
from rdf_persistence.core.domain.exceptions import (
    Conflict,
)
from rdf_persistence.core.domain.generated.rp_annotations import Tracked
from rdf_persistence.core.domain.generated.rp_core import (
    AggregateKey,
    DependenceLink,
    KeyDuplicate,
    Principal,
    RegistryEntry,
)
from rdf_persistence.core.domain.sparql import (
    SparqlTerm,
    Triple,
)
from rdf_persistence.files.domain.generated.rp_files import RdfFormat
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris
from rdf_persistence.persistence.services.aggregate_reads import AggregateReads, Stored
from rdf_persistence.persistence.services.cascade import Cascade
from rdf_persistence.persistence.services.catalogue import Catalogue
from rdf_persistence.persistence.services.commit_refusals import CommitRefusals
from rdf_persistence.persistence.services.commit_request import CommitRequest
from rdf_persistence.persistence.services.commit_state import Ledger, refuse_foreign
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import ReferrerRow
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    AggregateHead,
    Condition,
    ListPlan,
)
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.guard_port import GuardContext, WriteGuard
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.loaded_graphs import LoadedGraphs
from rdf_persistence.persistence.services.outbox import Outbox
from rdf_persistence.persistence.services.referrers import (
    DependentRecords,
    Readable,
    RemovalRefusal,
)
from rdf_persistence.persistence.services.session_scope import (
    Clock,
    CommitRules,
    OnCommit,
    SessionScope,
    utc_now,
)
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.persistence.services.stored_triples import (
    new_marker,
    payload_triples,
)
from rdf_persistence.persistence.services.unique_keys import (
    claims_of,
)
from rdf_persistence.persistence.services.write_request import (
    _NEVER_STORED,
    _absent,
    add_parts,
    registry_entries,
    remove_parts,
    replace_parts,
)
from rdf_persistence.provenance.services.provenance import (
    Change,
    Served,
    class_in,
)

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
        catalogue: Catalogue | None = None,
    ) -> None:
        """``dependence`` are the schema's links of dependence and ``limits`` the central limits, whose
        ``max_roots`` bounds the roots of one commit, cascades included (dependent-aggregates PD-2,
        PD-6, D-9); both are kept here. Without ``limits`` a fresh ``LimitSettings`` gives the
        default, so a cascade is always bounded (A-8). ``catalogue`` is the reads of many
        aggregates; none: a ``SparqlCatalogue`` over the session's store."""
        self._scope = SessionScope.of(
            store,
            database=database,
            tenant_iri=tenant_iri,
            principal=principal,
            clock=clock,
            iris=iris,
            may_read=may_read,  # kept for the reader; the session checks nothing with it (PD-4)
            catalogue=catalogue,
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
        self._reads = AggregateReads(self._scope, self._rules, listings)
        self._outbox = Outbox(self._scope)
        self._loaded = LoadedGraphs(self._scope, self._reads)

    @property
    def catalogue(self) -> Catalogue:
        """The port every read of many aggregates goes through: ``page`` and ``find`` here, the members route and the checked read."""
        return self._scope.catalogue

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
    def may_read(self) -> Callable[[str], bool] | None:
        """Whether the principal may read an aggregate IRI, as the caller gave it; ``None`` if none was given."""
        return self._scope.may_read

    def now(self) -> datetime:
        """The time by this session's clock, the one its writes are stamped with."""
        return self._scope.clock()

    def _entries(
        self, iri: str, graph: URIRef, loaded_graphs: Sequence[URIRef]
    ) -> list[RegistryEntry]:
        return registry_entries(self._scope.tenant, iri, graph, loaded_graphs)

    async def get_graph(self, iri: str) -> Stored:
        """``(graph, graph_iri, version)`` of the aggregate: its stored triples with the bookkeeping,
        the IRI of the named graph that holds them, and its version token.

        The graph IRI is where the tracking statements are made (PD-7); hand it to
        ``Mapper.from_graph``.

        Raises:
            NotFound: The aggregate has no graph.
            DatabaseGone: The tenant database does not exist.
        """
        return await self._reads.get_graph(iri)

    async def page(self, plan: ListPlan) -> Graph:
        """The triples of the aggregates of one page of a listing, and the size of the whole listing.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        return await self._reads.page(plan)

    async def referrer_rows(self, iri: str) -> list[ReferrerRow]:
        """What the tenant's aggregate graphs say that refers to ``iri``, one row per referrer, type and link.

        A link whose predicate and referrer class equal a ``dependent_records`` pair of this session (the
        pairs a remove drops with its target) is left out. No access is checked, and nothing is
        narrowed: the caller decides what to show.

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

        An IRI with no stored aggregate has no head; no IRIs send no query. No access is checked.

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
        return await self._loaded.load_graph(iri, data, rdf_format=rdf_format)

    async def loaded_graph(self, iri: str, graph_iri: str) -> Graph:
        """The triples of ``graph_iri``, a graph loaded for the aggregate ``iri``.

        The session checks no access; the caller gates the read like ``get_graph`` (PD-7).

        Raises:
            InvalidIri: ``iri`` is not an aggregate IRI the policy mints for the tenant.
            NotFound: ``graph_iri`` is not a graph loaded for the aggregate.
            DatabaseGone: The tenant database does not exist.
        """
        return await self._loaded.loaded_graph(iri, graph_iri)

    async def loaded_graphs(self, iri: str) -> list[URIRef]:
        """The IRIs of the graphs loaded for the aggregate ``iri``, sorted by IRI (not load order).

        The session checks no access; the caller gates the read like ``get_graph`` (PD-7).

        Raises:
            InvalidIri: ``iri`` is not an aggregate IRI the policy mints for the tenant.
            NotFound: The aggregate has no graph.
            DatabaseGone: The tenant database does not exist.
        """
        return await self._loaded.loaded_graphs(iri)

    async def named_file_keys(self, keys: Iterable[str]) -> set[str]:
        """The members of ``keys`` that some graph of the tenant database still names in ``rp:fileKey``."""
        return await self._reads.named_file_keys(keys)

    async def key_duplicates(self) -> list[KeyDuplicate]:
        """The key values two aggregates of the tenant or more hold now, for the keys of the session.

        Read-only (PD-11): an operator runs it after declaring a key and before deploying it. Ordered
        by key name, then values, then roots; a session without keys reports nothing and asks nothing.

        The session checks no access: every aggregate counts, whatever the principal may see; it is
        an operator's tool.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        return await self._reads.key_duplicates()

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
        transaction = Transaction(self, served, readable)
        try:
            yield transaction
            await transaction.commit()
        finally:
            transaction._end()


class Transaction:
    """Aggregate writes of one session, collected and sent as one update request (PD-2 to PD-6).

    The filled SPARQL fragments of the changes made so far are private; no public method takes
    SPARQL, so later pieces (key guards, outbox inserts) are added from inside ``services`` only
    (PD-6).

    Two limits of the diagnosis after a failed confirmation (PD-4), documented and not changed:

    * A transaction of removes only whose commit applied, and whose removed root another writer
      added again before the confirming ``ASK``, raises a ``Conflict`` though the commit applied
      (a false conflict, as for an overwritten write).
    * An add whose graph holds triples but no version triple raises a ``Conflict`` with empty
      ``iris`` and the message "lost a race with another writer", since the diagnosis finds no version to blame.
    """

    def __init__(
        self, session: Session, served: Served | None = None, readable: Readable | None = None
    ) -> None:
        if served is not None and not (
            session._rules.record_activities or session._rules.on_commit
        ):
            raise ValueError(
                "a served command needs a session that records activities or has a hook"
            )
        self._readable = readable
        self._session = session
        # the classes whose roots the session refuses to remove while referenced; none for a
        # session without ``removals`` (G-3)
        removals = session._rules.removals
        refusing = frozenset() if removals is None else frozenset(removals.refusing)
        self._ledger = Ledger(
            session._scope,
            session._rules,
            served=served,
            refusing=refusing,
            marker=new_marker(session._scope.clock()),
        )
        self._cascade = Cascade(
            session._rules.dependence,
            session._rules.max_roots,
            session._scope.registry,
            session._scope.may_read,
            graph_of=session._scope.graph,
            query=self._rows,
            asked=session._scope.asked,
        )

    async def _rows(self, text: str) -> list[ResultRow]:
        """The rows of the ``SELECT`` ``text``, for the cascade."""
        return await self._session._scope.rows(text)

    def _end(self) -> None:
        """Refuse every later change: the block is over, so a change would be dropped."""
        self._ledger.ended = True

    @property
    def _guards(self) -> list[SparqlTerm]:
        """The guards collected so far (read-only: the ledger owns the list)."""
        return self._ledger.guards

    def _rely_on(self, iri: str, version: str) -> None:
        """Make the commit fail, naming ``iri``, if its graph no longer has ``version`` (PD-5).

        A second call for the same graph and version changes nothing.

        Raises:
            RuntimeError: The block has ended.
            Conflict: The graph is relied on already at another version: it changed between two
                reads of this transaction, so the commit would fail anyway.
        """
        self._ledger.rely_on(iri, version)

    def _context(self) -> GuardContext:
        """What the write guards may use while this transaction collects a change (PD-5)."""
        ledger = self._ledger
        return GuardContext(
            collected=MappingProxyType(ledger.collected),
            rely_on=self._rely_on,
            removed=frozenset(ledger.removed),
            read_cache=ledger.read_cache,
            rely_on_absent=ledger.rely_on_absent,
        )

    async def add_graph(
        self, iri: str, triples: Iterable[Triple], loaded_graphs: Sequence[URIRef] = ()
    ) -> str:
        """Collect a new aggregate and its ``loaded_graphs``; returns its first version.

        Raises what ``Session.add_graph`` raises before the request, and ``ValueError`` if the
        aggregate has a change in this transaction already.
        """
        session, ledger = self._session, self._ledger
        triples = refuse_foreign(session._rules, iri, triples)
        graph = ledger.claim(iri)
        await session._loaded.check(iri, loaded_graphs)
        if session._rules.guards is not None:
            triples = await session._rules.guards.prepare(
                session,
                iri,
                triples,
                None,
                ledger.allowed.get(str(iri)),
                allowed_assignees=ledger.allowed_assignees.get(str(iri)),
                context=self._context(),
            )
        self._cascade.note_part(iri, triples)
        key_claims = claims_of(session._rules.keys, iri, triples)
        version = str(uuid.uuid4())
        tracking = Tracked(created=session._scope.clock(), creator=session._scope.principal.id)
        parts = add_parts(
            graph,
            session._scope.registry,
            ledger.marker_iri,
            len(ledger.roots),
            payload_triples(graph, version, tracking, triples),
            session._entries(iri, graph, loaded_graphs),
        )
        change: Change = ((str(iri), class_in(iri, triples), version), None)
        ledger.collect(iri, graph, None, version, parts, ledger.holds(graph, version), change)
        ledger.collected[str(iri)] = tuple(triples)
        ledger.read_cache.pop(str(iri), None)
        ledger.key_claims += key_claims
        ledger.note_links(iri, triples)
        return version

    async def replace_graph(
        self,
        iri: str,
        triples: Iterable[Triple],
        if_version: str,
        loaded_graphs: Sequence[URIRef] | None = None,
    ) -> str:
        """Collect the replacement of the aggregate if it still has ``if_version``; returns the new
        version. ``loaded_graphs`` is as in ``Session.replace_graph``."""
        session, ledger = self._session, self._ledger
        triples = refuse_foreign(session._rules, iri, triples)
        graph = ledger.claim(iri)
        await session._loaded.check(iri, loaded_graphs or [])
        found, stored, was = await session._reads.stored(graph, iri)
        if found != if_version:
            # the precondition comes first (#708, RFC 9110 §13.2.2): no guard reads a stale copy,
            # and a guard on a version no store holds makes the commit fail whatever happens to
            # the graph meanwhile, its diagnosis naming this root with every other stale one
            if_version = _NEVER_STORED
        elif session._rules.guards is not None:
            triples = await session._rules.guards.prepare(
                session,
                iri,
                triples,
                stored,
                ledger.allowed.get(str(iri)),
                allowed_assignees=ledger.allowed_assignees.get(str(iri)),
                context=self._context(),
            )
        if (link := self._cascade.note_part(iri, triples)) is not None:
            await self._keep_pointer(iri, link)
        key_claims = claims_of(session._rules.keys, iri, triples)
        if loaded_graphs is None:
            loaded_graphs = await session._loaded.registered(iri)
        tracking = Tracked(
            created=stored.created,
            creator=stored.creator,
            modified=session._scope.clock(),
            contributor=sorted({*(stored.contributor or []), session._scope.principal.id}),
        )
        version = str(uuid.uuid4())
        parts = replace_parts(
            graph,
            session._scope.registry,
            URIRef(iri),
            ledger.marker_iri,
            if_version,
            payload_triples(graph, version, tracking, triples),
            session._entries(iri, graph, loaded_graphs),
        )
        change: Change = (
            (str(iri), class_in(iri, triples), version),
            (str(iri), was, if_version),
        )
        ledger.collect(iri, graph, if_version, version, parts, ledger.holds(graph, version), change)
        ledger.collected[str(iri)] = tuple(triples)
        ledger.read_cache.pop(str(iri), None)
        ledger.key_claims += key_claims
        ledger.note_links(iri, triples)
        return version

    async def _keep_pointer(self, iri: str, link: DependenceLink) -> None:
        """Refuse a replace whose pointer differs from the stored one (PD-4).

        Raises:
            Conflict: Naming the part; the message names the slot.
        """
        slot, whole = URIRef(link.pointer), self._cascade.whole_of(iri)
        stored = (await self._session._reads.root_values(iri, [slot]))[slot]
        if stored and stored != {URIRef(whole)}:
            raise Conflict(
                f"{slot} of {iri} cannot change: a part keeps its whole", iris=(str(iri),)
            )

    async def remove(self, iri: str, if_version: str) -> None:
        """Collect the removal of the aggregate, its loaded graphs and entries, if it still has
        ``if_version``.

        The session's write guards may refuse it first (``WriteGuard.prepare_remove``).

        Raises:
            NotFound: The aggregate has no graph.
        """
        graph = self._ledger.claim(iri)
        _, _, was = await self._session._reads.stored(graph, iri)
        await self._collect_removal(iri, graph, if_version, was)

    async def _remove_read(self, iri: str, version: str, class_iri: str | None) -> None:
        """Collect the removal of a part the cascade found, with the version and class discovery
        read instead of a ``_stored`` read per part (PD-6, A-15); otherwise ``remove``."""
        await self._collect_removal(iri, self._ledger.claim(iri), version, class_iri)

    async def _collect_removal(
        self, iri: str, graph: URIRef, if_version: str, was: str | None
    ) -> None:
        """The body of ``remove`` once the aggregate's graph is claimed and its class known."""
        session, ledger = self._session, self._ledger
        if session._rules.guards is not None:
            await session._rules.guards.prepare_remove(
                session, iri, if_version, context=self._context()
            )
        parts = remove_parts(
            graph,
            session._scope.registry,
            URIRef(iri),
            ledger.marker_iri,
            if_version,
            session._rules.dependent_records,
        )
        change: Change = (None, (str(iri), was, if_version))
        ledger.collect(
            iri, graph, if_version, None, parts, _absent(graph, len(ledger.roots)), change
        )
        ledger.removed.add(str(iri))
        ledger.read_cache.pop(str(iri), None)

    def _require_present(self, iri: str) -> None:
        """Guard the commit on the aggregate ``iri`` still having a version when the request is
        applied; a commit refused for it names ``iri`` (PD-15). It collects no change.

        Do not use it on a graph the same transaction removes: the guards are checked when the
        request starts, before any of its operations, so the guard holds and tells nothing."""
        self._ledger.require_present(iri)

    def _allow_state(self, iri: str, state_iri: str) -> None:
        """Let this transaction set the state of the aggregate ``iri`` to ``state_iri``: the one
        thing a plain write may not do, which only a transition does (PD-15, PD-19). It collects
        no change."""
        self._ledger.allow_state(iri, state_iri)

    def _allow_assignees(self, iri: str, principals: Iterable[str]) -> None:
        """Let this transaction leave exactly the set ``principals`` as the assignees of the
        aggregate ``iri`` (empty included): the one thing a plain write may not do, which only an
        assignment or a clearing transition does (workflow-assignees D-2). It collects no change."""
        self._ledger.allow_assignees(iri, principals)

    def _require_match(self, iri: str, class_iri: str, conditions: Sequence[Condition]) -> None:
        """Guard the commit on ``iri`` being of exactly ``class_iri`` and holding every condition
        when the request is applied (the test of ``Session.matches``). It collects no change and
        names no one if it fails (PD-15)."""
        self._ledger.require_match(iri, class_iri, conditions)

    async def commit(self) -> None:
        """Send and confirm the request (atomic-commit PD-2, PD-3); nothing is sent if no change.

        Raises:
            KeyConflict: Two changes claim one value of a key (nothing is sent), or another
                aggregate holds a value a change claims; nothing changed. The second kind is a
                diagnosis read after the refusal (PD-15).
            Conflict: A guard failed; nothing changed, and ``iris`` names the roots found conflicting.
                Or a change adds a dependent record of a root the same commit removes; nothing is
                sent, and ``iris`` names both (#226).
        """
        if not self._ledger.roots:
            return
        session = self._session
        context = LogContext(step="commit", db_namespace=session._scope.database)
        with traced("rp.session.commit", context):
            refusals = CommitRefusals(
                session._scope,
                session._rules,
                self._ledger,
                self._cascade,
                session._reads,
                self._readable,
            )
            request = CommitRequest(
                session._scope,
                session._rules,
                self._ledger,
                self._cascade,
                refusals,
                session,
                log,
                self._remove_read,
            )
            await request.send()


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
    it as ``Session.may_read`` and checks nothing with it (aggregate-validators PD-4).
    ``dependence`` are the links of dependence (``schema_structure.dependence_links``) and
    ``limits`` the central limits, whose ``max_roots`` bounds the roots of one commit (default: a
    fresh ``LimitSettings``). ``catalogue`` is the reads of many aggregates; none: a
    ``SparqlCatalogue`` over the session's store.
    """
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
        catalogue=catalogue,
    )
