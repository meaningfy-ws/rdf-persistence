"""What a write guard sees of a transaction and what a transaction asks of a write guard (PD-6, PD-12).

``GuardContext`` and ``WriteGuard`` are the port between the session's transaction and the guards
that check a change before it is collected; they sit below the session so a guard imports them
without importing the session (split-the-session D-1, D-7).
"""

from collections.abc import Awaitable, Callable, Mapping, MutableMapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from pydantic import BaseModel
from rdflib import Literal, URIRef

from rdf_persistence.core.domain.generated.rp_annotations import Tracked
from rdf_persistence.core.domain.sparql import Triple

if TYPE_CHECKING:
    from rdf_persistence.persistence.services.session import Session

Node = (
    URIRef | Literal
)  # a statement of an absence guard names an IRI or a literal, never a blank node


def _unwired_absence_guard(class_iri: str, statements: Sequence[tuple[URIRef, Node]]) -> None:
    """The absence guard of a context built by hand: it fails closed (PD-12, DEC-4 of guard-hardening).

    Raises:
        RuntimeError: Always; only a transaction can check an absence at commit.
    """
    raise RuntimeError(
        "this GuardContext was built outside a transaction and checks no absence guard; "
        "use the context the transaction hands the guard, or pass `rely_on_absent=` in a test"
    )


@dataclass(frozen=True)
class CommitView:
    """What the commit writes and removes, once every change of the transaction is collected (#1034)."""

    collected: Mapping[str, tuple[Triple, ...]]  # root IRI -> triples of each add and replace
    removed: frozenset[str]  # root IRIs the commit removes


CommitCheck = Callable[[CommitView], Awaitable[None]]  # raises to refuse the commit


@dataclass(frozen=True)
class GuardContext:
    """What a write guard may use of the transaction collecting the change.

    ``collected`` holds the triples of the adds and replaces collected before this change, by root
    IRI (a remove adds nothing). ``rely_on(iri, version)`` makes the commit fail, naming ``iri``, if
    the graph of ``iri`` no longer has ``version`` when the request starts. ``removed`` holds the roots
    the transaction has collected as removals so far. ``read_cache`` holds the models a reader has
    handed over in this transaction, by root IRI; the transaction drops an entry when it collects a
    change of that root. ``rely_on_absent(class IRI, statements)`` makes the commit fail, naming no
    root, if when the request starts a graph the transaction does not write holds a root of that
    class stating every ``(predicate, object)`` of ``statements``. A context built outside a
    transaction checks no absence guard: its ``rely_on_absent`` raises ``RuntimeError`` rather than
    pass silently; use the context the transaction hands the guard. ``defer(check)`` has the commit
    run ``check`` on the whole transaction before it is sent, for a guard whose answer depends on
    changes collected after its own (#1034); a context built by hand has none (``None``), and a guard
    then decides at once.
    """

    collected: Mapping[str, tuple[Triple, ...]]  # root IRI -> triples collected before this change
    rely_on: Callable[[str, str], None]  # (root IRI, version read) -> None
    removed: frozenset[str] = frozenset()  # root IRIs removed earlier in the transaction
    read_cache: MutableMapping[str, BaseModel] = field(
        default_factory=dict
    )  # root IRI -> model read
    # (class IRI, statements) -> None; last, with a default that raises: a context built by hand
    # checks no absence guard and says so (it never passes silently)
    rely_on_absent: Callable[[str, Sequence[tuple[URIRef, Node]]], None] = _unwired_absence_guard
    defer: Callable[[CommitCheck], None] | None = None
    # ``require_present(iri)``: the commit fails, naming ``iri``, if that aggregate is gone when it is
    # applied (PD-15); a context built by hand guards nothing, and a guard then relies on the read alone (#932)
    require_present: Callable[[str], None] = lambda iri: None


class WriteGuard(Protocol):
    """What a transaction asks before it collects an add or a replace (PD-6): the triples to write.

    ``stored`` is ``None`` for an add, the stored tracking for a replace. ``allowed_state`` is the one
    state the transaction allows this root to take (PD-19), or ``None``; ``allowed_assignees`` is the
    exact set of assignees it allows this root to hold (workflow-assignees D-2), or ``None``. ``context`` is what the
    transaction offers the guard. It raises to refuse.
    """

    async def prepare(
        self,
        session: "Session",
        iri: str,
        triples: list[Triple],
        stored: Tracked | None,
        allowed_state: str | None,
        *,
        allowed_assignees: frozenset[str] | None = None,
        context: GuardContext,
    ) -> list[Triple]: ...

    async def prepare_remove(
        self, session: "Session", iri: str, if_version: str, *, context: GuardContext
    ) -> None:
        """Called before a transaction collects the removal of the root ``iri`` (aggregate-guards D-5).

        It raises to refuse, and collects nothing. ``if_version`` is the version the caller read: a
        refusal for a stale one is the version conflict, not the guard's.
        """
        ...
