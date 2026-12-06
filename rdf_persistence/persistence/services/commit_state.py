"""What one transaction has collected, and the bookkeeping over it (split-the-session D-1).

A ``Ledger`` holds the changes, guards and operations of one transaction and the claims, reliances
and allowances its write guards make; ``refuse_foreign`` checks a root's classes against the
session's type sets. It is behaviour over collected state, not a LinkML model: P-0007 covers data.
"""

import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from pydantic import BaseModel
from rdflib import RDF, URIRef

from rdf_persistence.core.domain.exceptions import Conflict, InvalidIri
from rdf_persistence.core.domain.generated.rp_core import CommitMarker, RegistryKind
from rdf_persistence.core.domain.sparql import (
    SparqlTerm,
    Triple,
    count,
    fragment,
    fragment_terms,
    match_patterns,
    term,
    term_list,
)
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import ReferrerRow
from rdf_persistence.persistence.services.generated.rp_persistence_services import Condition
from rdf_persistence.persistence.services.guard_port import Node
from rdf_persistence.persistence.services.listing import condition_patterns
from rdf_persistence.persistence.services.referrers import referrer_links
from rdf_persistence.persistence.services.session_scope import (
    CommitRules,
    SessionScope,
    cascaded_graph,
)
from rdf_persistence.persistence.services.stored_triples import new_marker
from rdf_persistence.persistence.services.unique_keys import KeyClaim
from rdf_persistence.persistence.services.write_request import (
    MATCH_GUARD,
    NO_HOLDER,
    PRESENT,
    at_version,
    changed_text,
)
from rdf_persistence.provenance.services.provenance import Change, Served
from rdf_persistence.schema.services import vocabulary as v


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


@dataclass
class Ledger:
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

    def collect(  # noqa: PLR0913 - one change: its root, versions, parts, confirmation and event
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
        self.changes.append(change)
        self.roots[graph] = str(iri)  # Conflict.iris holds str, whatever the caller passed (PD-7)
        self.read_at[graph] = read_at
        if wrote is not None:
            self.wrote[graph] = wrote
        self.guards.append(parts[0])
        self.operations.append(parts[1])
        self.confirm.append(confirm)
        self.read_cache.pop(str(iri), None)  # a reader's model of the root is stale now

    def collect_write(  # noqa: PLR0913 - ``collect``'s change, and the triples and claims it writes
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

    def require_open(self) -> None:
        if self.ended:
            raise RuntimeError("the transaction has ended; a change now would be dropped")

    def rely_on_absent(self, class_iri: str, statements: Sequence[tuple[URIRef, Node]]) -> None:
        """Make the commit fail, naming no root, if a graph this transaction does not write holds a
        root of ``class_iri`` stating every ``(predicate, object)`` of ``statements`` (PD-12)."""
        self.require_open()
        self.absences.append((class_iri, tuple(statements)))

    def absence_guards(self) -> list[SparqlTerm]:
        """One guard per ``rely_on_absent``, each with its own index in its variables, none of
        them matching a graph of ``roots`` (adds, replaces and removes)."""
        written = term_list(sorted(self.roots))
        return [
            fragment_terms(
                NO_HOLDER,
                v.registry_terms(self.scope.registry),
                n=count(n),
                cls=term(URIRef(class_iri)),
                statements=match_patterns(f"holder{n}", statements),
                aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
                written=written,
            )
            for n, (class_iri, statements) in enumerate(self.absences)
        ]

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

    def require_present(self, iri: str) -> None:
        """Guard the commit on the aggregate ``iri`` still having a version when the request is
        applied; a commit refused for it names ``iri`` (PD-15). It collects no change.

        Do not use it on a graph the same transaction removes: the guards are checked when the
        request starts, before any of its operations, so the guard holds and tells nothing."""
        self.require_open()
        graph = self.scope.graph(iri)
        number = count(len(self.guards))
        self.guards.append(
            fragment(PRESENT, graph=term(graph), p_version=term(v.VERSION), n=number)
        )
        self.required[graph] = str(iri)

    def allow_state(self, iri: str, state_iri: str) -> None:
        """Let this transaction set the state of the aggregate ``iri`` to ``state_iri``: the one
        thing a plain write may not do, which only a transition does (PD-15, PD-19). It collects
        no change."""
        self.require_open()
        self.allowed[str(iri)] = str(state_iri)

    def allow_assignees(self, iri: str, principals: Iterable[str]) -> None:
        """Let this transaction leave exactly the set ``principals`` as the assignees of the
        aggregate ``iri`` (empty included): the one thing a plain write may not do, which only an
        assignment or a clearing transition does (workflow-assignees D-2). It collects no change."""
        self.require_open()
        self.allowed_assignees[str(iri)] = frozenset(str(p) for p in principals)

    def require_match(self, iri: str, class_iri: str, conditions: Sequence[Condition]) -> None:
        """Guard the commit on ``iri`` being of exactly ``class_iri`` and holding every condition
        when the request is applied (the test of ``Session.matches``). It collects no change and
        names no one if it fails (PD-15)."""
        self.require_open()
        number = count(len(self.guards))
        patterns = condition_patterns(f"root{number}", conditions)
        self.guards.append(
            fragment(
                MATCH_GUARD,
                graph=term(self.scope.graph(iri)),
                type=term(URIRef(class_iri)),
                patterns=patterns,
                iri=term(URIRef(iri)),
                n=number,
            )
        )

    def placed_activity(self) -> str:
        """The IRI this commit's activity has under the IRI policy: computed on first use, kept for
        the transaction, one UUID (activity-iri-policy PD-5). A served command gives its UUID, else
        a fresh one."""
        if self.activity_iri is None:
            found = (
                self.scope.iris.activity_uuid(self.served.activity.id)
                if self.served is not None
                else str(uuid.uuid4())
            )
            self.activity_iri = str(self.scope.iris.activity(self.scope.tenant, found))
        return self.activity_iri

    def excluded(self) -> list[URIRef]:
        """The roots the transaction replaces or removes: their stored state is going away (PD-6)."""
        return [
            URIRef(root) for graph, root in self.roots.items() if self.read_at[graph] is not None
        ]
