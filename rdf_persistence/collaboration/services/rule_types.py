"""The types of a consumer's write rules, named by every part of them (aggregate-validators PD-1 to PD-3).

``AggregateReader`` is what a rule may ask; the callables are the rules; a selection pairs the model
class to decode a root as with the rules that apply to it.
"""

from collections.abc import Awaitable, Callable, Mapping
from typing import Any, Protocol

from pydantic import BaseModel
from rdflib import Graph, URIRef

from rdf_persistence.core.domain.generated.rp_core import Principal


class AggregateReader(Protocol):
    """What a rule may ask about the aggregates a root names: their classes, and the aggregate itself."""

    async def classes_of(self, iri: str) -> frozenset[str]:
        """The class names of the aggregate at ``iri``; empty when there is none, or the writer may not read it."""
        ...

    async def aggregate(self, iri: str) -> BaseModel | None:
        """The aggregate at ``iri`` as its model, a copy the rule may change; None when there is none, the
        writer may not read it, or this transaction removed it earlier.

        The write then depends on the version read: if the aggregate changes before the commit, the
        commit fails with a ``Conflict`` naming it. A removal collected after the read is not seen.
        """
        ...

    async def find(self, cls: type[BaseModel], **equals: object) -> list[str]:
        """The IRIs of the aggregates of ``cls`` whose slots equal ``equals``, in IRI order: only those
        the writer may read in the write's tenant, and none that this transaction removed or changed earlier.

        A root changed earlier in the transaction is left out because its stored values are stale; one
        it kept at the value is missed, and the commit's unique key then refuses it. A ``None`` value is
        refused: ``Session.find`` would read it as "no value" and match every aggregate without one.
        With no keyword, ``find`` is refused too: a rule never reads a whole class.

        Raises:
            ValueError: There is no keyword, or a list is empty; nothing is queried. Also, as
                ``Session.find``, which this wraps, a ``cls`` that is no aggregate root with a path.
            TypeError: A value is ``None``, alone or inside a list; the message names the slot.
                Nothing is queried.
            BadQuery: A keyword is a slot path (it holds a dot), or a value is not of its slot's type
                (strictly: no coercion); nothing is queried.
            RuntimeError: As ``Session.find``.
        """
        ...

    async def file_content(self, iri: str) -> bytes | None:
        """The bytes of the file the aggregate at ``iri`` keeps; None when there is no aggregate the
        writer may read, this transaction removed it, or it keeps no file.

        The write then depends on the aggregate's version: if it changes before the commit, the commit
        fails with a ``Conflict`` naming it.

        Raises:
            PayloadTooLarge: The stored size is over the limit of the file's class; naming ``iri``, unread.
            NotFound: The blob is missing.
            RuntimeError: The reader was built without a file store.
        """
        ...

    async def any_hidden_referrer(self, cls: type[BaseModel], slot: str) -> bool:
        """Whether an aggregate of ``cls`` (or a class derived from it) holds the root this reader
        guards in ``slot``, and the writer may not read it; never which one, never a count.

        The same query as ``find(cls, **{slot: root})``, which leaves such an aggregate out. The root is
        bound when the reader is built (``reader(..., root=)``), so a rule cannot ask about another
        value. An aggregate this transaction removed does not count; one it changed earlier counts as
        stored. A writer who may read everything gets ``False``.

        Raises:
            RuntimeError: The reader was built with no root; or as ``Session.find``.
            ValueError, TypeError, BadQuery: As ``find``, for the checks made before any query.
        """
        ...


# (model class name, root IRI, the root's graph, the graph IRI of its tracking or None) -> its model;
# raises ValueError when the graph does not decode
Decode = Callable[[str, str, Graph, URIRef | None], BaseModel]


# old (None on create), new, who, reader; returns None, or an awaitable of None
AggregateValidator = Callable[
    [BaseModel | None, BaseModel, Principal, AggregateReader], Awaitable[None] | None
]

# The model class name to decode a root as, and the rules that apply to it, most general class first.
Selection = tuple[str, tuple[AggregateValidator, ...]]

# old, who, reader; returns None, or an awaitable of None
DeleteValidator = Callable[[BaseModel, Principal, AggregateReader], Awaitable[None] | None]

# The model class name to decode a root as, and the delete rules that apply to it, most general first.
DeleteSelection = tuple[str, tuple[DeleteValidator, ...]]

# old (None on create), a copy of the plain JSON body, who, reader; returns None, or a mapping of
# JSON slot names to JSON values (or an awaitable of either)
WriteTransformer = Callable[
    [BaseModel | None, dict[str, Any], Principal, AggregateReader],
    Mapping[str, Any] | None | Awaitable[Mapping[str, Any] | None],
]
