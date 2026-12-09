"""The transaction: aggregate writes collected in a ``Ledger``, sent as one request (PD-2 to PD-6)."""

import uuid
from collections.abc import Iterable, Sequence
from types import MappingProxyType
from typing import TYPE_CHECKING

from rdflib import URIRef

from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import traced
from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.core.domain.generated.rp_annotations import Tracked
from rdf_persistence.core.domain.generated.rp_core import DependenceLink
from rdf_persistence.core.domain.sparql import SparqlTerm, Triple
from rdf_persistence.persistence.services.commit_state import refuse_foreign
from rdf_persistence.persistence.services.commit_types import types_as_left
from rdf_persistence.persistence.services.generated.rp_persistence_services import Condition
from rdf_persistence.persistence.services.guard_port import GuardContext
from rdf_persistence.persistence.services.referrers import Readable
from rdf_persistence.persistence.services.session_parts import SessionParts
from rdf_persistence.persistence.services.stored_triples import payload_triples
from rdf_persistence.persistence.services.unique_keys import claims_of
from rdf_persistence.persistence.services.write_request import (
    NEVER_STORED,
    absent,
    add_parts,
    at_version,
    registry_entries,
    remove_parts,
    replace_parts,
)
from rdf_persistence.provenance.services.provenance import Change, Served, class_in

if TYPE_CHECKING:
    from rdf_persistence.persistence.services.session import Session


class Transaction:
    """Aggregate writes of one session, collected and sent as one update request (PD-2 to PD-6).

    The filled SPARQL fragments of the changes made so far are private; no public method takes
    SPARQL, so later pieces (key guards, outbox inserts) are added from inside ``services`` only
    (PD-6).
    """

    def __init__(
        self,
        parts: SessionParts,
        session: "Session",
        served: Served | None = None,
        readable: Readable | None = None,
    ) -> None:
        rules = parts.rules
        if served is not None and not (rules.record_activities or rules.on_commit):
            raise ValueError(
                "a served command needs a session that records activities or has a hook"
            )
        self._parts, self._readable = parts, readable
        self._scope, self._rules, self._reads = parts.scope, rules, parts.reads
        self._loaded = parts.loaded
        self._session = session  # passed on to the write guards and the commit request; reads heads
        self._ledger = parts.ledger(served)  # reads the clock
        self._cascade = parts.cascade()

    def _end(self) -> None:
        """Refuse every later change: the block is over, so a change would be dropped."""
        self._ledger.end()

    @property
    def _guards(self) -> list[SparqlTerm]:
        """The guards collected so far (read-only: the ledger owns the list)."""
        return self._ledger.guards

    def _rely_on(self, iri: str, version: str) -> None:
        """Make the commit fail, naming ``iri``, if its graph no longer has ``version`` (PD-5)."""
        self._ledger.rely_on(iri, version)

    def _context(self) -> GuardContext:
        """What the write guards may use while this transaction collects a change (PD-5)."""
        ledger = self._ledger
        return GuardContext(
            collected=MappingProxyType(ledger.collected),
            rely_on=self._rely_on,
            removed=ledger.removed,
            read_cache=ledger.read_cache,
            rely_on_absent=ledger.rely_on_absent,
            defer=ledger.defer,
            require_present=ledger.require_present,
        )

    async def add_graph(
        self, iri: str, triples: Iterable[Triple], loaded_graphs: Sequence[URIRef] = ()
    ) -> str:
        """Collect a new aggregate and its ``loaded_graphs``; returns its first version.

        Raises what ``Session.add_graph`` raises before the request, and ``ValueError`` if the
        aggregate has a change in this transaction already.
        """
        session, ledger = self._session, self._ledger
        triples = refuse_foreign(self._rules, iri, triples)
        graph = ledger.claim(iri)
        await self._loaded.check(iri, loaded_graphs)
        if self._rules.guards is not None:
            triples = await self._rules.guards.prepare(
                session,
                iri,
                triples,
                None,
                ledger.allowed.get(str(iri)),
                allowed_assignees=ledger.allowed_assignees.get(str(iri)),
                context=self._context(),
            )
        self._cascade.note_part(iri, triples)
        key_claims = claims_of(self._rules.keys, iri, triples)
        version = str(uuid.uuid4())
        tracking = Tracked(created=self._scope.clock(), creator=self._scope.principal.id)
        parts = add_parts(
            graph,
            self._scope.registry,
            ledger.marker_iri,
            len(ledger.roots),
            payload_triples(graph, version, tracking, triples),
            registry_entries(self._scope.tenant, iri, graph, loaded_graphs),
        )
        change: Change = ((str(iri), class_in(iri, triples), version), None)
        confirm = at_version(graph, version)
        ledger.collect_write(iri, graph, None, version, parts, confirm, change, triples, key_claims)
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
        triples = refuse_foreign(self._rules, iri, triples)
        graph = ledger.claim(iri)
        await self._loaded.check(iri, loaded_graphs or [])
        found, stored, was = await self._reads.stored(graph, iri)
        if found != if_version:
            # the precondition comes first (#708, RFC 9110 §13.2.2): no guard reads a stale copy,
            # and a guard on a version no store holds makes the commit fail whatever happens to
            # the graph meanwhile, its diagnosis naming this root with every other stale one
            if_version = NEVER_STORED
        elif self._rules.guards is not None:
            triples = await self._rules.guards.prepare(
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
        key_claims = claims_of(self._rules.keys, iri, triples)
        if loaded_graphs is None:
            loaded_graphs = await self._loaded.registered(iri)
        tracking = Tracked(
            created=stored.created,
            creator=stored.creator,
            modified=self._scope.clock(),
            contributor=sorted({*(stored.contributor or []), self._scope.principal.id}),
        )
        version = str(uuid.uuid4())
        parts = replace_parts(
            graph,
            self._scope.registry,
            URIRef(iri),
            ledger.marker_iri,
            if_version,
            payload_triples(graph, version, tracking, triples),
            registry_entries(self._scope.tenant, iri, graph, loaded_graphs),
        )
        change: Change = ((str(iri), class_in(iri, triples), version), (str(iri), was, if_version))
        confirm = at_version(graph, version)
        ledger.collect_write(
            iri, graph, if_version, version, parts, confirm, change, triples, key_claims
        )
        return version

    async def _keep_pointer(self, iri: str, link: DependenceLink) -> None:
        """Refuse a replace whose pointer differs from the stored one (PD-4): to another whole,
        and for an optional pointer also from none to one or one to none (#909).

        Raises:
            Conflict: Naming the part; the message names the slot.
        """
        slot, whole = URIRef(link.pointer), self._cascade.whole_of(iri)
        stored = (await self._reads.stored_root_values(iri, [slot]))[
            slot
        ]  # whatever the caller reads
        wanted = set() if whole is None else {URIRef(whole)}
        if (stored or link.pointer_optional) and stored != wanted:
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
        _, _, was = await self._reads.stored(graph, iri)
        await self._collect_removal(iri, graph, if_version, was)

    async def _remove_read(self, iri: str, version: str, class_iri: str | None) -> None:
        """Collect the removal of a part the cascade found, with the version and class discovery
        read instead of a ``_stored`` read per part (PD-6, A-15); otherwise ``remove``."""
        await self._collect_removal(iri, self._ledger.claim(iri, cascaded=True), version, class_iri)

    async def _collect_removal(
        self, iri: str, graph: URIRef, if_version: str, was: str | None
    ) -> None:
        """The body of ``remove`` once the aggregate's graph is claimed and its class known."""
        session, ledger = self._session, self._ledger
        if self._rules.guards is not None:
            await self._rules.guards.prepare_remove(
                session, iri, if_version, context=self._context()
            )
        parts = remove_parts(
            graph,
            self._scope.registry,
            URIRef(iri),
            ledger.marker_iri,
            if_version,
            self._rules.dependent_records,
        )
        change: Change = (None, (str(iri), was, if_version))
        ledger.collect(
            iri, graph, if_version, None, parts, absent(graph, len(ledger.roots)), change
        )

    def collected_triples(self, iri: str) -> tuple[Triple, ...] | None:
        """The triples this transaction collected for the root ``iri`` by an add or a replace, or
        None when it collected none (a root it removes, or does not touch, has none).

        Read-only: it lets a verb check a target that the caller writes in the same commit.
        """
        return self._ledger.collected.get(str(iri))

    def removes(self, iri: str) -> bool:
        """Whether this transaction collected the removal of the root ``iri`` (read-only)."""
        return str(iri) in self._ledger.removed

    def is_stale(self, iri: str) -> bool:
        """Whether this transaction collected a change of ``iri`` read at a version it no longer has:
        the commit refuses it with a ``Conflict``, which a check of the same change leaves to it (#708)."""
        return self._ledger.read_at.get(self._ledger.scope.graph(iri)) == NEVER_STORED

    async def types_as_left(self, iris: Sequence[str]) -> dict[str, frozenset[str]]:
        """``iri -> classes`` of each of ``iris`` as this transaction would leave it (#932).

        A root this transaction adds or replaces has the classes it writes, one it removes is absent,
        the rest are read in one batched read as the session reads heads (a caller's guard hides
        what it may not read); an IRI no aggregate holds is absent. Read-only, for a verb that
        checks a target the caller may write in the same commit. A root it reads from the store is
        one the commit relies on: the commit is refused, naming it, if it is gone by then.
        """
        ledger = self._ledger
        return await types_as_left(
            iris, ledger.collected, ledger.removed, self._session.heads, ledger.require_present
        )

    def _require_open_of(self, session: "Session") -> None:
        """Refuse a transaction that is not of ``session`` or has ended: a caller's mistake.

        Raises:
            ValueError: The transaction belongs to another session, or has ended.
        """
        if self._session is not session:
            raise ValueError("the transaction is of another session")
        if self._ledger.ended:
            raise ValueError("the transaction has ended; a comment now would be dropped")

    def _require_present(self, iri: str) -> None:
        """Guard the commit on ``iri`` still having a version when applied (PD-15); see the ledger."""
        self._ledger.require_present(iri)

    def _allow_state(self, iri: str, state_iri: str) -> None:
        """Let this transaction set the state of ``iri`` to ``state_iri`` (PD-15, PD-19)."""
        self._ledger.allow_state(iri, state_iri)

    def _allow_assignees(self, iri: str, principals: Iterable[str]) -> None:
        """Let this transaction leave exactly ``principals`` as the assignees of ``iri``."""
        self._ledger.allow_assignees(iri, principals)

    def _require_match(self, iri: str, class_iri: str, conditions: Sequence[Condition]) -> None:
        """Guard the commit on ``iri`` being of ``class_iri`` and holding every condition (PD-15)."""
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
        context = LogContext(step="commit", db_namespace=self._scope.database)
        with traced("rp.session.commit", context):
            request = self._parts.request(
                self._ledger, self._cascade, self._session, self._readable, self._remove_read
            )
            await request.send()
