"""The request of a commit: what is sent, how it is confirmed, recorded and published (split-the-session D-1).

``CommitRequest`` turns what a transaction collected into one update request, sends it, asks
whether it took effect and, when it did, records the commit's activity and hands it to the
session's hook (PD-2 to PD-10). A refused confirmation goes to ``CommitRefusals``. It takes the
scope, the rules, the ledger, the cascade and the refusals, and the session only to hand it to the
hook, so ``transaction`` imports this module and the import of ``session`` is for type checking alone.
"""

import logging
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING

from rdflib import Graph, URIRef

from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra, traced
from rdf_persistence.core.domain.exceptions import CommitUnconfirmed, StoreUnavailable
from rdf_persistence.core.domain.sparql import (
    SparqlTerm,
    Triple,
    fill,
    fragment,
    join,
    term,
)
from rdf_persistence.persistence.services.cascade import Cascade
from rdf_persistence.persistence.services.commit_refusals import CommitRefusals
from rdf_persistence.persistence.services.commit_state import Ledger
from rdf_persistence.persistence.services.decoding import traceable
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ChangeKind,
    CommitChange,
)
from rdf_persistence.persistence.services.referrers import dependent_records_query, referrer_guards
from rdf_persistence.persistence.services.session_scope import (
    CommitRules,
    SessionScope,
    cascaded_graph,
)
from rdf_persistence.persistence.services.stored_triples import skolemised
from rdf_persistence.persistence.services.unique_keys import guard, key_conflict, same_value
from rdf_persistence.persistence.services.write_request import (
    CONFIRM,
    ID_FREE,
    ID_TAKEN,
    MARKED,
    RECORD,
    RECORDED,
    graph_block,
    request_text,
)
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.provenance import activity_triples, completed
from rdf_persistence.provenance.services.record_placement import placed
from rdf_persistence.schema.services import vocabulary as v

if TYPE_CHECKING:
    from rdf_persistence.persistence.services.session import Session

UNCONFIRMED = (
    "the change was sent, but the store did not confirm it: "
    "it may be stored; read before sending it again"
)


class CommitRequest:
    """The one update request of a transaction, sent and confirmed.

    ``scope`` and ``rules`` are the session's, ``refusals`` diagnoses a failed confirmation,
    ``session`` is what the ``on_commit`` hook receives, ``log`` the face's logger (DD-9) and
    ``remove_read`` collects the removal of a part the cascade found.
    """

    def __init__(  # noqa: PLR0913 -- the transaction's seven collaborators (D-1)
        self,
        scope: SessionScope,
        rules: CommitRules,
        ledger: Ledger,
        cascade: Cascade,
        refusals: CommitRefusals,
        session: "Session",
        log: logging.Logger,
        remove_read: Callable[[str, str, str | None], Awaitable[None]],
    ) -> None:
        self._scope = scope
        self._rules = rules
        self._ledger = ledger
        self._cascade = cascade
        self._refusals = refusals
        self._session = session
        self._log = log
        self._remove_read = remove_read

    async def send(self) -> None:
        """The body of ``commit``, inside its span."""
        with traced(
            "rp.session.cascade", LogContext(step="cascade", db_namespace=self._scope.database)
        ):  # a span of the discovery; no part's IRI in it (PD-10, PD-15)
            await self._cascade.expand(
                set(self._ledger.removed),  # ``expand`` takes a set; the copy is the snapshot
                lambda part: cascaded_graph(self._scope, part) in self._ledger.roots,
                self._remove_read,
            )
            self._cascade.refuse_parts_of_removed(self._ledger.removed)
        await self._ledger.run_deferred()  # with every removal collected, the cascade's included
        self._ledger.extend_guards(
            await self._cascade.check_wholes(
                self._ledger.removed,
                self._ledger.collected,
                len(self._ledger.guards),
            )
        )
        if clash := same_value(self._ledger.key_claims):
            raise key_conflict(clash, within_commit=True)
        await self._refusals.refuse_links_to_removed()
        self._refusals.refuse_dependent_records_of_removed()
        self._cascade.note_unlated(self._ledger.removed)
        excluded = self._ledger.excluded()
        key_guards = [guard(c, self._scope.registry, excluded) for c in self._ledger.key_claims]
        referrer_guarded = referrer_guards(
            self._ledger.removed_graphs(),
            self._ledger.refusing,
            self._scope.registry,
            self._rules.dependent_records,
        )
        guards = [
            *self._ledger.guards,
            *key_guards,
            *referrer_guarded,
            *self._cascade.late_part_guards(self._ledger.removed_graphs()),
            *self._ledger.absence_guards(),
        ]
        operations = list(self._ledger.operations)
        done = self._completed()
        confirm = list(self._ledger.confirm)
        if done is not None and self._rules.record_activities:
            operations.append(self._record(*done))
            id_term = term(URIRef(done[0].id))
            provenance = term(self._scope.provenance)
            confirm.append(
                fragment(
                    RECORDED,
                    provenance=provenance,
                    id=id_term,
                    activity_class=term(v.ACTIVITY),
                )
            )
            if self._ledger.served is not None:
                guards.append(fragment(ID_FREE, provenance=provenance, id=id_term))
        if (checking := self._scope.checking) is not None:
            await checking.require_commit(
                await self._changes()
            )  # a refusal spends no served command
        self._spend_served()
        await self._scope.update(
            request_text(self._scope.registry, self._ledger.marker, guards, operations)
        )
        activity = None if done is None else done[0]
        if await self._settled(confirm, activity) and activity is not None:
            await self._publish(activity)

    async def _changes(self) -> list[CommitChange]:
        """One change per root of the ledger, in its order, then one ``CASCADED`` per dependent record
        the removal drops with its roots, for the session's guard (D-4, DD-31)."""
        removed = self._ledger.removed_graphs()
        changes = [self._change(graph, root, removed) for graph, root in self._ledger.roots.items()]
        pairs = self._rules.dependent_records
        if not removed or not pairs:
            return changes
        text = dependent_records_query(sorted(removed.values()), self._scope.registry, pairs)
        named = set(self._ledger.roots.values())
        records = sorted({str(row.record) for row in await self._scope.rows(text)} - named)
        return [*changes, *(CommitChange(root=r, kind=ChangeKind.CASCADED) for r in records)]

    def _change(self, graph: URIRef, root: str, removed: dict[URIRef, str]) -> CommitChange:
        """The change of ``root``; a created or replaced one carries the triples it writes (D-6)."""
        kind = self._kind(graph, removed)
        if kind not in (ChangeKind.CREATED, ChangeKind.REPLACED):
            return CommitChange(root=root, kind=kind)
        triples = Graph()
        for triple in self._ledger.collected.get(root, ()):
            triples.add(triple)
        return CommitChange(root=root, kind=kind, triples=triples)

    def _kind(self, graph: URIRef, removed: dict[URIRef, str]) -> ChangeKind:
        """What the commit does to the root of ``graph``; a part the cascade added is ``CASCADED`` (DD-31)."""
        if graph in removed:
            root = removed[graph]
            if self._cascade.cascaded_whole(root) is not None and not self._cascade.is_swept(root):
                return ChangeKind.CASCADED
            return ChangeKind.REMOVED
        return ChangeKind.CREATED if self._ledger.read_at[graph] is None else ChangeKind.REPLACED

    def _spend_served(self) -> None:
        """One command, one commit: the served command is spent as the request is sent (PD-8)."""
        if self._ledger.served is not None:
            self._ledger.served.claim()

    async def _settled(self, confirm: list[SparqlTerm], activity: Activity | None) -> bool:
        """``_confirmed``, read once more after a store fault; a second one leaves the commit
        unconfirmed (confirm-stored-write D-1)."""
        try:
            return await self._confirmed(confirm, activity)
        except StoreUnavailable:
            pass  # a fault at one moment: a reading only reads, so the second one answers
        try:
            return await self._confirmed(confirm, activity)
        except StoreUnavailable as fault:
            context = LogContext(step="commit-unconfirmed", activity_id=activity and activity.id)
            self._log.warning("a commit was not confirmed", extra=log_extra(context))
            raise CommitUnconfirmed(UNCONFIRMED) from fault

    async def _confirmed(self, confirm: list[SparqlTerm], activity: Activity | None) -> bool:
        """Whether the commit took effect and its ``activity`` is to be published; else it is
        diagnosed (PD-4)."""
        if await self._scope.ask(CONFIRM, patterns=join(confirm)):
            return True
        # Only the activity is missing: a guard failed over removes only, nothing written (D-5 a).
        if len(confirm) > len(self._ledger.confirm) and await self._scope.ask(
            CONFIRM, patterns=join(self._ledger.confirm)
        ):
            return False
        await (
            self._refusals.diagnose()
        )  # raises unless the commit applied and a later writer overtook it
        return await self._overtaken_is_stored(activity)

    async def _overtaken_is_stored(self, activity: Activity | None) -> bool:
        """An overtaken commit is published exactly when its activity is stored (D-6 a)."""
        if activity is None:
            return False
        if self._rules.record_activities:
            return await self._scope.ask(
                ID_TAKEN, provenance=term(self._scope.provenance), id=term(URIRef(activity.id))
            )
        self._log.warning(
            "an activity was applied but overtaken; not handed to on_commit",
            extra=log_extra(LogContext(step="commit-overtaken", activity_id=activity.id)),
        )
        return False

    def _completed(self) -> tuple[Activity, list[URIRef]] | None:
        """The activity of this commit, built when it is recorded or a hook takes it (PD-7, PD-10)."""
        if not (self._rules.record_activities or self._rules.on_commit):
            return None
        return completed(
            self._ledger.changes,
            served=self._ledger.served,
            principal=self._scope.principal,
            started=self._ledger.marker.started_at,
            ended=self._scope.clock(),
            activity_id=self._ledger.placed_activity(),
            agent=self._scope.guard.agent if self._scope.guard else None,
        )

    def _own_triples(self) -> list[Triple]:
        """The served command's own statements, about the placed IRI instead of the command's id."""
        served = self._ledger.served
        if served is None:
            return []
        provisional, placed = URIRef(served.activity.id), URIRef(self._ledger.placed_activity())
        return [
            (placed if s == provisional else s, p, placed if o == provisional else o)
            for s, p, o in served.triples
        ]

    def _record(self, activity: Activity, types: list[URIRef]) -> str:
        """The marked operation that stores ``activity`` in its two graphs, skolemised under provenance (PD-6)."""
        own = self._own_triples()
        marked = fragment(
            MARKED,
            registry=term(self._scope.registry),
            marker=term(self._ledger.marker_iri),
            commit_marker=term(v.COMMIT_MARKER),
        )
        stated = activity_triples(activity, types, principal=self._scope.principal.id)
        provenance, comments = self._scope.provenance, self._scope.comment_activities
        halves = placed(skolemised(provenance, [*stated, *own]))
        return fill(
            RECORD,
            kept_block=graph_block(provenance, halves.kept),
            apart_block=graph_block(comments, halves.apart),
            home=term(comments if halves.home_is_apart else provenance),
            id=term(URIRef(activity.id)),
            pending_since=term(v.PENDING_SINCE),
            marked=marked,
        )

    async def _publish(self, activity: Activity) -> None:
        """Hand the completed ``activity`` to the session's hook; its failure never undoes the commit (PD-10)."""
        hook = self._rules.on_commit
        if hook is None:
            return
        try:
            await hook(activity, self._session)
        except Exception as error:  # noqa: BLE001 -- logged below; ruff cannot see ``self._log`` is a logger
            context = LogContext(
                step="commit-hook-failed", activity_id=activity.id, error_type=error_type(error)
            )
            self._log.error("on_commit failed", exc_info=traceable(error), extra=log_extra(context))
