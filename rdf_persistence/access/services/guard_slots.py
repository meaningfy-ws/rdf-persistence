"""The slot questions of ``CallerGuard``: what the caller may read of a protected slot and write on commit (DD-25).

A part of the guard's face with one reason to change, the slot rules: ``CallerGuard`` inherits it and
sets the attributes it declares, as ``AccessPolicy`` does with ``SlotQuestions``.
"""

from collections.abc import Iterable

from rdflib import RDF, Graph, URIRef
from rdflib.term import Node

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action, RelationCondition
from rdf_persistence.access.services.body_completion import completed_body
from rdf_persistence.access.services.commit_slots import CommitSlots, has_class_with_rules
from rdf_persistence.access.services.hidden_statements import without_hidden
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ChangeKind,
    CommitChange,
)

_WRITES = (ChangeKind.CREATED, ChangeKind.REPLACED)


class GuardSlots:
    """The questions about protected slots, for one caller in one tenant or in the application."""

    _policy: AccessPolicy
    _caller: VerifiedCaller
    _access: CallerAccess | None
    _slots: CommitSlots | None

    @property
    def is_trusted(self) -> bool:
        """Whether the current task is inside a ``trusted`` block; ``CallerGuard`` answers."""
        raise NotImplementedError

    async def _relations(self, root: str) -> frozenset[RelationCondition]:
        """The relations the caller has to ``root``; ``CallerGuard`` answers."""
        raise NotImplementedError

    def visible(self, root: str, graph: Graph) -> Graph:
        """``graph``, the stored triples of the aggregate ``root``, without what the caller may not read.

        The triples of a protected slot the caller holds no role for are dropped, and with them every
        subject that only they reached from ``root`` (an owned part). The tracking statements about the
        graph IRI stay, so the version is the same for every reader (DEC-12). With no slot rules, or in
        a trusted block, ``graph`` itself is returned. An application guard has no roles: it hides
        every protected slot.
        """
        return self._without_hidden([root], graph, root)

    @property
    def has_slot_rules(self) -> bool:
        """Whether the policy protects any slot, for every caller."""
        return self._policy.has_slot_rules

    def completed(self, root: str, body: Graph, stored: Graph | None) -> Graph:
        """``body``, a replace of ``root``, with the stored statements the caller may not read kept (D-5, ``body_completion``).

        ``stored`` is none for a create. ``body`` itself comes back with no slot rules, in a trusted
        block, or when nothing is kept; slots are judged on ``root``'s roles, as in ``visible``.

        Raises:
            InvalidBody: The body names a part outside the caller's view.
            Forbidden: The body drops, re-mints or states a hidden slot.
        """
        if not self._policy.has_slot_rules or self.is_trusted:
            return body
        held = set[tuple[Node, Node]]() if stored is None else self._hidden_statements(stored, root)
        return completed_body(root, body, stored, held, self._hidden_statements(body, root))

    def visible_in_listing(self, roots: Iterable[str], graph: Graph) -> Graph:
        """As ``visible`` for ``graph`` holding the aggregates ``roots`` of a listing, with the tenant's roles (D-3).

        A listing is not on one aggregate, so no aggregate's roles count. ``graph`` itself comes back
        when nothing is hidden, there are no slot rules or the task is trusted.
        """
        return self._without_hidden(list(roots), graph, None)

    def _without_hidden(self, roots: list[str], graph: Graph, target_iri: str | None) -> Graph:
        if not self._policy.has_slot_rules or self.is_trusted:
            return graph
        hidden = self._hidden_statements(graph, target_iri)
        if not hidden:
            return graph
        return without_hidden(graph, roots, hidden)

    def _hidden_statements(self, graph: Graph, target_iri: str | None) -> set[tuple[Node, Node]]:
        """The ``(subject, predicate)`` pairs of ``graph`` whose slot the caller may not read."""
        hidden_of: dict[str, frozenset[str]] = {}
        hidden = set[tuple[Node, Node]]()
        for subject, class_ref in graph.subject_objects(RDF.type):
            for predicate in hidden_of.setdefault(
                str(class_ref), self._hidden(str(class_ref), target_iri)
            ):
                hidden.add((subject, URIRef(predicate)))
        return hidden

    def refuses_predicate(self, class_iris: Iterable[str], predicate: str) -> bool:
        """Whether ``predicate`` is a protected slot the caller may not read in any of ``class_iris``.

        The roles counted are the tenant's, as for a listing: a filter or sort is not on one aggregate.
        """
        return self.refused_slot(predicate, class_iris) is not None

    def refused_slot(self, predicate: str, class_iris: Iterable[str] | None = None) -> str | None:
        """The name of the protected slot ``predicate`` that the caller may not read, or none.

        ``class_iris`` are the classes asked, or every class with a protected slot when none are given.
        The roles counted are the tenant's (``refuses_predicate``).
        """
        classes = self._policy.classes_with_rules if class_iris is None else class_iris
        for class_iri in classes:
            if predicate in self._hidden(class_iri):
                return self._policy.slot_name(class_iri, predicate)
        return None

    def protects(self, predicate: str) -> bool:
        """Whether ``predicate`` is protected in any class, for every caller and trusted or not."""
        return self._policy.protects(predicate)

    def _hidden(self, class_iri: str, target_iri: str | None = None) -> frozenset[str]:
        if self._access is None:
            return self._policy.protected_predicates(class_iri)
        return self._policy.hidden_predicates(
            self._caller, self._access, class_iri, target_iri=target_iri
        )

    async def _require_slots(self, change: CommitChange) -> None:
        """A created or replaced root may not write or change a slot frozen for the caller (D-6, DD-21)."""
        if self._slots is None or change.kind not in _WRITES or change.triples is None:
            return  # an application has no roles; a change without triples is not checked
        if not has_class_with_rules(change.triples, self._policy.classes_with_rules):
            return  # nothing protected is written: no assignee and no stored read (DD-28)
        try:
            if not await self._slots.breaks(change, await self._relations(change.root)):
                return
        except NotFound:  # the root is outside the caller's grants: nothing it may write
            pass
        raise Forbidden(f"{Action.MODIFY.value} is not permitted")
