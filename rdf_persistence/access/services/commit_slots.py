"""The comparison behind the commit check on protected slots (fine-grained-access D-6, DD-21).

It makes no read of its own: the stored graph of a replaced root comes through the injected reader, and
the comparison itself (``writes_frozen``, ``changes_frozen``) is pure over graphs.
"""

from collections.abc import Awaitable, Callable, Mapping

from rdflib import RDF, Graph, URIRef
from rdflib.term import Node

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import RelationCondition
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ChangeKind,
    CommitChange,
)

type Frozen = Mapping[str, frozenset[str]]
"""The predicates frozen for the caller, by class IRI."""
type StoredReader = Callable[[str], Awaitable[Graph]]
"""Reads the stored graph of a root, whatever the caller may read."""


class CommitSlots:
    """The commit check on protected slots for one caller in a tenant."""

    def __init__(
        self,
        policy: AccessPolicy,
        caller: VerifiedCaller,
        access: CallerAccess,
        stored: StoredReader | None,
    ) -> None:
        """``stored`` reads a root's stored graph; none means a replace cannot be compared."""
        self._policy, self._caller, self._access, self._stored = policy, caller, access, stored

    async def breaks(self, change: CommitChange, relations: frozenset[RelationCondition]) -> bool:
        """Whether ``change``, a created or replaced root with triples, writes or changes a frozen predicate.

        The predicates are those the policy freezes for the caller on the root (with ``relations``), by
        class with rules. Nothing is read unless the triples hold such a class and some predicate is
        frozen. A replace is compared with the stored graph; with no reader it breaks (fail closed).

        Raises:
            NotFound: The root is outside the caller's grants (as ``AccessPolicy.frozen_predicates``).
        """
        new, classes = change.triples, self._policy.classes_with_rules
        if new is None or not has_class_with_rules(new, classes):
            return False
        frozen = {
            cls: self._policy.frozen_predicates(
                self._caller, self._access, cls, target_iri=change.root, relations=relations
            )
            for cls in classes
        }
        if not any(frozen.values()):
            return False
        if change.kind == ChangeKind.CREATED:
            return writes_frozen(new, frozen)
        return self._stored is None or changes_frozen(await self._stored(change.root), new, frozen)


def has_class_with_rules(graph: Graph, classes: frozenset[str]) -> bool:
    """Whether a subject of ``graph`` is typed with one of ``classes``."""
    return any(str(cls) in classes for cls in graph.objects(None, RDF.type))


def writes_frozen(new: Graph, frozen: Frozen) -> bool:
    """Whether ``new``, the triples of a created aggregate, holds a frozen predicate of its subject's class."""
    return any(bool(_held(new, subject, frozen, types)) for subject, types in _typed(new).items())


def changes_frozen(stored: Graph, new: Graph, frozen: Frozen) -> bool:
    """Whether a frozen predicate differs between ``stored`` and ``new``.

    The comparison runs over the union of the subjects of both graphs: a subject on one side only counts
    as a change of every frozen predicate it holds. Subjects compare by IRI.
    """
    for subject, types in _typed(stored, new).items():
        for predicate in _frozen_of(types, frozen):
            slot = URIRef(predicate)
            if set(stored.objects(subject, slot)) != set(new.objects(subject, slot)):
                return True
    return False


def _typed(*graphs: Graph) -> dict[Node, set[str]]:
    """The class IRIs of every subject, over ``graphs``."""
    typed: dict[Node, set[str]] = {}
    for graph in graphs:
        for subject, cls in graph.subject_objects(RDF.type):
            typed.setdefault(subject, set()).add(str(cls))
    return typed


def _frozen_of(types: set[str], frozen: Frozen) -> frozenset[str]:
    return frozenset().union(*(frozen.get(t, frozenset()) for t in types))


def _held(graph: Graph, subject: Node, frozen: Frozen, types: set[str]) -> list[Node]:
    return [
        obj
        for predicate in _frozen_of(types, frozen)
        for obj in graph.objects(subject, URIRef(predicate))
    ]
