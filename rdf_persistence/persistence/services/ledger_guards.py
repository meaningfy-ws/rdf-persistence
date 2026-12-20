"""The guards and allowances a transaction's ledger keeps for the commit (split-the-session D-1).

``LedgerGuards`` is the part of the ``Ledger`` that says what the commit must find true (a graph
present, a root matching, no root of a class holding some statements) and what the caller may
change beyond a plain write (a state, the assignees). It is a mixin over the ledger's fields, which
it only names for the type checker; ``Ledger`` in ``commit_state`` supplies them.
"""

from collections.abc import Iterable, Sequence

from rdflib import URIRef

from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.sparql import (
    SparqlTerm,
    count,
    fragment,
    fragment_terms,
    term,
    term_list,
)
from rdf_persistence.core.domain.sparql_patterns import match_patterns
from rdf_persistence.persistence.services.generated.rp_persistence_services import Condition
from rdf_persistence.persistence.services.guard_port import Node
from rdf_persistence.persistence.services.listing import condition_patterns
from rdf_persistence.persistence.services.session_scope import SessionScope
from rdf_persistence.persistence.services.write_request import MATCH_GUARD, NO_HOLDER, PRESENT
from rdf_persistence.schema.services import template_terms
from rdf_persistence.schema.services import vocabulary as v


class LedgerGuards:
    """The require, allow and absence methods of a ``Ledger``; the fields are the ledger's."""

    scope: SessionScope
    guards: list[SparqlTerm]
    roots: dict[URIRef, str]
    required: dict[URIRef, str]
    absences: list[tuple[str, tuple[tuple[URIRef, Node], ...]]]
    allowed: dict[str, str]
    allowed_assignees: dict[str, frozenset[str]]
    ended: bool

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
                template_terms.registry_terms(self.scope.registry),
                n=count(n),
                cls=term(URIRef(class_iri)),
                statements=match_patterns(f"holder{n}", statements),
                aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
                written=written,
            )
            for n, (class_iri, statements) in enumerate(self.absences)
        ]

    def require_present(self, iri: str) -> None:
        """Guard the commit on the aggregate ``iri`` still having a version when the request is
        applied; a commit refused for it names ``iri`` (PD-15). It collects no change.

        Do not use it on a graph the same transaction removes: the guards are checked when the
        request starts, before any of its operations, so the guard holds and tells nothing."""
        self.require_open()
        graph = self.scope.graph(iri)
        if graph in self.required:  # once is enough: a name relied on twice adds no second guard
            return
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
