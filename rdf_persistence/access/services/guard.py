"""The caller's guard: ``ScopeGuard`` for one caller in one tenant, or in the application (enforcement-in-the-core D-5).

The guard answers from the policy and the caller's access record, both already loaded: it makes no
store call. The one read it may ask for is the root's assignees, through the injected ``assignees``,
and only for a caller whose grant holds by a relation (D-9). A commit that replaces a root with
protected slots also reads its stored graph, through the injected ``stored`` (fine-grained-access D-6).
"""

from collections.abc import Awaitable, Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar

from rdflib import RDF, Graph, URIRef
from rdflib.term import Node

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action, RelationCondition
from rdf_persistence.access.domain.relations import relations_for
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.body_completion import completed_body
from rdf_persistence.access.services.commit_slots import CommitSlots, StoredReader
from rdf_persistence.access.services.hidden_statements import without_hidden
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import traced
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ChangeKind,
    CommitChange,
)

type AssigneesReader = Callable[[str], Awaitable[frozenset[str]]]
_WRITES = (ChangeKind.CREATED, ChangeKind.REPLACED)

_TRUSTED: ContextVar[frozenset[int]] = ContextVar("rp_access_trusted", default=frozenset())
_ACTIONS = {
    ChangeKind.CREATED: Action.MODIFY,
    ChangeKind.REPLACED: Action.MODIFY,
    ChangeKind.REMOVED: Action.DELETE,
    ChangeKind.CASCADED: Action.DELETE,
}


class CallerGuard:
    """Checks what one caller, and the agent acting for it, may read and commit."""

    def __init__(
        self,
        policy: AccessPolicy,
        caller: VerifiedCaller,
        access: CallerAccess | None,
        *,
        assignees: AssigneesReader | None = None,
        stored: StoredReader | None = None,
    ) -> None:
        """``access`` is the caller's record in the tenant; none makes an application guard.

        ``assignees`` answers who is assigned to an aggregate; none means no relation role is tried.
        ``stored`` reads the stored graph of a root, unfiltered, for the commit check on slots; none
        refuses a replace that must be compared with it (fail closed).
        """
        self._policy = policy
        self._caller = caller
        self._access = access
        self._assignees = assignees
        self._slots = None if access is None else CommitSlots(policy, caller, access, stored)

    @classmethod
    def application(cls, policy: AccessPolicy, caller: VerifiedCaller) -> "CallerGuard":
        """A guard for an application session: every check is the policy's on the application's data."""
        return cls(policy, caller, None)

    def require_read(self, iri: str) -> None:
        """Return if the caller may read ``iri``.

        Raises:
            NotFound: The aggregate is outside the caller's grants.
            Forbidden: A prohibition of ``read`` hides it, or the agent may not read.
        """
        self._decide(Action.READ, iri)

    def may_read(self, iri: str) -> bool:
        """Whether the caller may read ``iri``."""
        try:
            self._decide(Action.READ, iri)
        except (NotFound, Forbidden):
            return False
        return True

    async def held(self, iri: str) -> tuple[list[Action], set[str]]:
        """What the caller may do on ``iri`` and the roles it holds there, a relation role counting for an assignee only (D-9).

        The root's assignees are read only when a grant of the caller names a relation role. An
        application guard has no access record and holds no roles: it answers ``([], set())``.

        Raises:
            NotFound: ``iri`` is not the tenant or one of its aggregates.
        """
        if self._access is None:
            return [], set()
        relations = await self._relations(iri)
        return (
            self._policy.allowed_actions(self._caller, self._access, iri, relations=relations),
            self._policy.roles(self._caller, self._access, iri, relations=relations),
        )

    def hidden(self) -> frozenset[str]:
        """The graphs a Prohibition of ``read`` hides from the caller; none in the application."""
        if self._access is None:
            return frozenset()
        hidden = self._policy.visible_graphs(self._caller, self._access).hidden
        return frozenset(hidden or [])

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

    def require_listing(self) -> None:
        """Return if the caller may list the tenant's aggregates: it holds a read on the tenant.

        A caller whose grants are on single aggregates reads those by IRI, never as a listing. The
        application guard always allows: its data is the application's.

        Raises:
            Forbidden: The caller may not read the tenant; the refusal names nothing.
        """
        if self._access is None:
            return
        if not self._policy.visible_graphs(self._caller, self._access).tenant_readable:
            raise Forbidden(f"{Action.READ.value} is not permitted")

    async def require_commit(self, changes: Sequence[CommitChange]) -> None:
        """Return if the caller may make every one of ``changes``.

        Raises:
            Forbidden: The first change the caller may not make. It names the action, never an IRI:
                the root of a change can be a part the caller may not read (DD-22).
        """
        for change in changes:
            if (
                change.kind == ChangeKind.CASCADED
            ):  # ``==``: the model keeps the value, not the member
                self._require_not_prohibited(change.root)
                continue
            action = _ACTIONS[change.kind]
            target = self._tenant if change.kind == ChangeKind.CREATED else change.root
            try:
                self._decide(action, target)
            except NotFound as refusal:  # a relation role makes nothing visible (D-9)
                raise Forbidden(f"{action.value} is not permitted") from refusal
            except Forbidden as refusal:
                if (
                    change.kind == ChangeKind.CREATED
                    or RelationCondition.ASSIGNEE not in await self._relations(change.root)
                ):
                    raise Forbidden(f"{action.value} is not permitted") from refusal
                try:
                    self._decide(action, target, RelationCondition.ASSIGNEE)
                except (NotFound, Forbidden):
                    raise Forbidden(f"{action.value} is not permitted") from refusal
            await self._require_slots(change)

    async def _require_slots(self, change: CommitChange) -> None:
        """A created or replaced root may not write or change a slot frozen for the caller (D-6, DD-21)."""
        if self._slots is None or change.kind not in _WRITES or change.triples is None:
            return  # an application has no roles; a change without triples is not checked
        try:
            if not await self._slots.breaks(change, await self._relations(change.root)):
                return
        except NotFound:  # the root is outside the caller's grants: nothing it may write
            pass
        raise Forbidden(f"{Action.MODIFY.value} is not permitted")

    def _require_not_prohibited(self, part: str) -> None:
        """A cascaded part needs no grant of its own, but a Prohibition of ``delete`` on it refuses (DD-31).

        Only a Prohibition of ``delete`` itself counts: a ban of ``read`` veils the part, it does not
        stop the whole's delete from taking it along (``AccessPolicy.prohibits`` would count it).
        """
        if self._access is None:
            return
        scope = {self._access.tenant, str(graph_iri(part))}
        banned = AccessRules.prohibited_targets(
            self._caller, self._access, Action.DELETE, implied=False
        )
        if banned & scope:
            raise Forbidden(f"{Action.DELETE.value} is not permitted")

    @contextmanager
    def trusted(self, verb: str) -> Iterator[None]:
        """A block in which the toolkit acts for itself, named ``verb``; the mark is this task's alone."""
        marks = _TRUSTED.get()
        token = _TRUSTED.set(marks | {id(self)})
        try:
            with traced("rp.access.trusted", LogContext(step="access.trusted", access_verb=verb)):
                yield
        finally:
            _TRUSTED.reset(token)

    @property
    def is_trusted(self) -> bool:
        """Whether the current task is inside a ``trusted`` block of this guard."""
        return id(self) in _TRUSTED.get()

    @property
    def _tenant(self) -> str:
        return "" if self._access is None else self._access.tenant

    def _decide(self, action: Action, iri: str, relation: RelationCondition | None = None) -> None:
        if self._access is None:
            self._policy.decide_application(self._caller, action)
            return
        relations = frozenset() if relation is None else frozenset({relation})
        self._policy.decide(self._caller, self._access, iri, action, relations=relations)

    async def _relations(self, root: str) -> frozenset[RelationCondition]:
        """The relations the caller has to ``root``: the assignee one when it holds a relation role
        there and is assigned (D-9)."""
        if self._access is None or self._assignees is None:
            return frozenset()
        try:
            if not self._policy.holds_relation_role(self._caller, self._access, root):
                return frozenset()
        except NotFound:
            return frozenset()
        try:
            return relations_for(self._caller.principal, await self._assignees(root))
        except (NotFound, Forbidden):  # a root the reader may not see: not assigned
            return frozenset()
