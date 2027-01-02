"""What one transaction has collected, and the bookkeeping over it (split-the-session D-1).

A ``Ledger`` holds the changes, guards and operations of one transaction and the claims and
reliances its write guards make (its require and allow methods are ``LedgerGuards``'s, in
``ledger_guards``); ``refuse_foreign`` checks a root's classes against the
session's type sets. It is behaviour over collected state, not a LinkML model: P-0007 covers data.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType

from icontract import require
from pydantic import BaseModel
from rdflib import RDF, URIRef

from rdf_persistence.core.domain.exceptions import Conflict, InvalidIri
from rdf_persistence.core.domain.generated.rp_core import CommitMarker
from rdf_persistence.core.domain.sparql import SparqlTerm, Triple
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import ReferrerRow
from rdf_persistence.persistence.services.guard_port import (
    CommitCheck,
    CommitView,
    GuardContext,
    Node,
)
from rdf_persistence.persistence.services.ledger_guards import LedgerGuards
from rdf_persistence.persistence.services.referrers import referrer_links
from rdf_persistence.persistence.services.session_scope import (
    CommitRules,
    SessionScope,
    cascaded_graph,
)
from rdf_persistence.persistence.services.stored_triples import new_marker
from rdf_persistence.persistence.services.unique_keys import KeyClaim
from rdf_persistence.persistence.services.write_request import absent, at_version, changed_text
from rdf_persistence.provenance.services.activity_ids import new_activity_id
from rdf_persistence.provenance.services.provenance import Change, Served


def refuse_foreign(rules: CommitRules, iri: str, triples: Iterable[Triple]) -> list[Triple]:
    """``triples`` as a list, once the root's classes pass the session's type sets (PD-6)."""
    kept = list(triples)
    types = {t[2] for t in kept if t[0] == URIRef(iri) and t[1] == RDF.type}
    if rules.allowed_types is None:
        if types & rules.refused_types:
            raise InvalidIri(
                f"{iri!r} is an application aggregate and does not belong in a tenant database"
            )
    elif not types & rules.allowed_types or types & rules.refused_types:
        raise InvalidIri(f"{iri!r} is not an application aggregate")  # D-6 c: no other root class
    return kept


def _guards_the_version_read(
    self: "Ledger", graph: URIRef, read_at: str | None, parts: tuple[SparqlTerm, str]
) -> bool:
    """Whether the change's guard is the one of what was read: no graph, or that version (INV-1)."""
    if read_at is None:
        return parts[0] == absent(graph, len(self.roots))
    return parts[0] == at_version(graph, read_at)


@dataclass
class Ledger(LedgerGuards):
    """The state one transaction collects, and the methods that keep and read it.

    ``scope`` and ``rules`` are the session's; ``served`` is the command the commit serves, if
    any; ``refusing`` the classes whose roots the session refuses to remove while referenced (none
    for a session without ``removals``, G-3); ``marker`` the transaction's commit marker.
    """

    scope: SessionScope
    rules: CommitRules
    served: Served | None
    refusing: frozenset[URIRef]
    marker: CommitMarker
    activity_iri: str | None = None  # placed on first use (activity-iri-policy PD-5)
    # (target, row) of each link an add or replace makes to another aggregate, kept only while
    # the session refuses some removals (PD-5)
    links: list[tuple[str, ReferrerRow]] = field(default_factory=list)
    changes: list[Change] = field(default_factory=list)  # what each change's event needs (PD-3)
    ended: bool = False  # set when the block ends, committed or raised
    guards: list[SparqlTerm] = field(default_factory=list)
    operations: list[str] = field(default_factory=list)
    confirm: list[SparqlTerm] = field(default_factory=list)  # holds once all took effect (PD-3)
    # per graph, in the order of the changes: its root, the version the caller read (None for an
    # add), and the token the commit writes (none for a remove); read for the diagnosis (PD-4)
    roots: dict[URIRef, str] = field(default_factory=dict)
    read_at: dict[URIRef, str | None] = field(default_factory=dict)
    wrote: dict[URIRef, str] = field(default_factory=dict)
    required: dict[URIRef, str] = field(default_factory=dict)  # root per require_present (PD-25)
    # graph -> (root, version) of each ``rely_on``; the graphs a guard read (nested-collections PD-5)
    relied: dict[URIRef, tuple[str, str]] = field(default_factory=dict)
    # root -> the triples collected for it by an add or a replace, offered to the write guards
    collected: dict[str, tuple[Triple, ...]] = field(default_factory=dict)
    read_cache: dict[str, BaseModel] = field(default_factory=dict)  # root -> a reader's model
    # (class IRI, statements) of each ``rely_on_absent``, rendered at commit (PD-12)
    absences: list[tuple[str, tuple[tuple[URIRef, Node], ...]]] = field(default_factory=list)
    key_claims: list[KeyClaim] = field(default_factory=list)  # what changes claim of keys (PD-6)
    deferred: list[CommitCheck] = field(default_factory=list)  # guards' checks of the whole commit
    allowed: dict[str, str] = field(default_factory=dict)  # root -> the one state to set (PD-19)
    # root -> the exact assignees this transaction may leave on it (workflow-assignees D-2)
    allowed_assignees: dict[str, frozenset[str]] = field(default_factory=dict)

    @classmethod
    def of(cls, scope: SessionScope, rules: CommitRules, served: Served | None) -> "Ledger":
        """The ledger of a new transaction on the session's ``scope`` and ``rules``."""
        # the classes whose roots the session refuses to remove while referenced (G-3)
        removals = rules.removals
        refusing = frozenset() if removals is None else frozenset(removals.refusing)
        return cls(scope, rules, served=served, refusing=refusing, marker=new_marker(scope.clock()))

    @require(
        _guards_the_version_read,
        "INV-1: a change carries the guard of the version read",
        enabled=True,
    )
    def collect(  # noqa: PLR0913 -- one change: its root, versions, parts, confirmation and event
        self,
        iri: str,
        graph: URIRef,
        read_at: str | None,
        wrote: str | None,
        parts: tuple[SparqlTerm, str],
        confirm: SparqlTerm,
        change: Change,
    ) -> None:
        """Keep one change: its root, the version read, the token it writes (None for a remove),
        its guard and operations, the pattern the commit confirms and what its event records."""
        self._keep(iri, graph, read_at, wrote, parts, confirm, change)

    def _keep(  # noqa: PLR0913 -- ``collect``'s body, undecorated so mutmut mutates it (DEC-15)
        self,
        iri: str,
        graph: URIRef,
        read_at: str | None,
        wrote: str | None,
        parts: tuple[SparqlTerm, str],
        confirm: SparqlTerm,
        change: Change,
    ) -> None:
        self.changes.append(change)
        self.roots[graph] = str(iri)  # Conflict.iris holds str, whatever the caller passed (PD-7)
        self.read_at[graph] = read_at
        if wrote is not None:
            self.wrote[graph] = wrote
        self.guards.append(parts[0])
        self.operations.append(parts[1])
        self.confirm.append(confirm)
        self.read_cache.pop(str(iri), None)  # a reader's model of the root is stale now

    def collect_write(  # noqa: PLR0913 -- ``collect``'s change, and the triples and claims it writes
        self,
        iri: str,
        graph: URIRef,
        read_at: str | None,
        wrote: str,
        parts: tuple[SparqlTerm, str],
        confirm: SparqlTerm,
        change: Change,
        triples: Iterable[Triple],
        key_claims: list[KeyClaim],
    ) -> None:
        """``collect`` an add or replace, then keep its triples, key claims and links."""
        self.collect(iri, graph, read_at, wrote, parts, confirm, change)
        self.collected[str(iri)] = kept = tuple(triples)
        self.key_claims += key_claims
        self.note_links(iri, kept)

    def end(self) -> None:
        """The block is over, committed or raised: every later change is refused."""
        self.ended = True

    def extend_guards(self, guards: Iterable[SparqlTerm]) -> None:
        """Keep more guards, the ones the cascade's checks return."""
        self.guards.extend(guards)

    def note_links(self, iri: str, triples: Sequence[Triple]) -> None:
        """Keep the links the new ``triples`` of the root ``iri`` make to other IRIs, as the rows
        ``referrer_rows`` would read, for the check against the removals of this commit (PD-5); the
        link of a ``dependent_records`` pair is no referrer here either, as in the store guard (PD-3)."""
        if self.refusing:
            self.links += referrer_links(iri, triples, self.rules.dependent_records)

    def removed_graphs(self) -> dict[URIRef, str]:
        """Graph -> root of each aggregate this transaction removes."""
        return {g: root for g, root in self.roots.items() if g not in self.wrote}

    @property
    def removed(self) -> frozenset[str]:
        """The roots this transaction removes, as of now: the readers' and the commit's one view."""
        return frozenset(self.removed_graphs().values())

    def defer(self, check: CommitCheck) -> None:
        """Have the commit run ``check`` on everything this transaction writes and removes (#1034).

        Raises:
            RuntimeError: The block has ended.
        """
        self.require_open()
        self.deferred.append(check)

    async def run_deferred(self) -> None:
        """Run each deferred check on the transaction as the commit leaves it; the first refusal raises."""
        view = CommitView(collected=MappingProxyType(self.collected), removed=self.removed)
        for check in self.deferred:
            await check(view)

    def guard_context(self) -> GuardContext:
        """What the write guards may use while this transaction collects a change (PD-5)."""
        return GuardContext(
            collected=MappingProxyType(self.collected),
            rely_on=self.rely_on,
            removed=self.removed,
            read_cache=self.read_cache,
            rely_on_absent=self.rely_on_absent,
            defer=self.defer,
            require_present=self.require_present,
        )

    def rely_on(self, iri: str, version: str) -> None:
        """Make the commit fail, naming ``iri``, if its graph no longer has ``version`` (PD-5).

        A second call for the same graph and version changes nothing.

        Raises:
            RuntimeError: The block has ended.
            Conflict: The graph is relied on already at another version: it changed between two
                reads of this transaction, so the commit would fail anyway.
        """
        self.require_open()
        graph = self.scope.graph(iri)
        if (relied := self.relied.get(graph)) is not None:
            if relied[1] != version:
                raise Conflict(changed_text(str(iri), version), iris=(str(iri),))
            return
        self.guards.append(at_version(graph, version))
        self.relied[graph] = (str(iri), version)

    def claim(self, iri: str, *, cascaded: bool = False) -> URIRef:
        """The graph of ``iri``; a second change on the same graph, whatever string type, is refused.

        A ``cascaded`` part is claimed without the read check (DD-31)."""
        self.require_open()
        graph = cascaded_graph(self.scope, iri) if cascaded else self.scope.graph(iri)
        if graph in self.roots:
            raise ValueError(f"{iri} already has a change in this transaction")
        return graph

    @property
    def marker_iri(self) -> URIRef:
        return URIRef(self.marker.id)

    def placed_activity(self) -> str:
        """The IRI this commit's activity has under the IRI policy: computed on first use, kept for
        the transaction, one UUID (activity-iri-policy PD-5). A served command gives its UUID, else
        a fresh one."""
        if self.activity_iri is None:
            found = (
                self.scope.iris.activity_uuid(self.served.activity.id)
                if self.served is not None
                else self.scope.iris.activity_uuid(new_activity_id())
            )
            self.activity_iri = str(self.scope.iris.activity(self.scope.tenant, found))
        return self.activity_iri

    def own_triples(self) -> list[Triple]:
        """The served command's own statements, about the placed IRI instead of the command's id."""
        if self.served is None:
            return []
        provisional, activity = URIRef(self.served.activity.id), URIRef(self.placed_activity())
        return [
            (activity if s == provisional else s, p, activity if o == provisional else o)
            for s, p, o in self.served.triples
        ]

    def named_outside(self) -> set[str]:
        """The aggregates the served command names, as an IRI or a whole text, with no change here."""
        said = {str(o) for *_, o in self.own_triples()} - set(self.roots.values())
        return {text for text in said if self.scope.iris.is_aggregate(self.scope.tenant, text)}

    def excluded(self) -> list[URIRef]:
        """The roots the transaction replaces or removes: their stored state is going away (PD-6)."""
        return [
            URIRef(root) for graph, root in self.roots.items() if self.read_at[graph] is not None
        ]
