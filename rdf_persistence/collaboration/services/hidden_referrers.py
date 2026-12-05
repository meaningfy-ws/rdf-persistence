"""Whether a hidden aggregate refers to the guarded root (write-rule-hidden-matches D-3, D-4).

The same query as a rule's ``find`` (``Session.find`` ignores access), asked with the root as the value;
it answers whether a match was hidden from the writer, never which.
"""

from pydantic import BaseModel

from rdf_persistence.collaboration.services.find_checks import (
    find_items,
    refuse_values_not_of_the_slot,
)
from rdf_persistence.persistence.services.guard_port import GuardContext
from rdf_persistence.persistence.services.session import Session


async def any_hidden_referrer(
    session: Session, context: GuardContext, root: str | None, cls: type[BaseModel], slot: str
) -> bool:
    """Whether an aggregate of ``cls`` (or a class derived from it) holds ``root`` in ``slot`` and the
    writer may not read it; an aggregate this transaction removed does not count.

    Raises:
        RuntimeError: The reader guards no root; or as ``Session.find``.
        ValueError, TypeError, BadQuery: As the reader's ``find``, before any query.
    """
    if root is None:
        raise RuntimeError("this reader guards no root")
    equals = {slot: root}
    refuse_values_not_of_the_slot(cls, find_items(cls, equals))
    found = await session.find(cls, **equals)
    return any(_is_hidden(session, context, iri) for iri in found)


def _is_hidden(session: Session, context: GuardContext, iri: str) -> bool:
    """An aggregate IRI of the tenant that the writer may not read and this transaction did not remove."""
    if iri in context.removed or session.not_aggregates([iri]):
        return False
    may_read = session.may_read
    return may_read is not None and not may_read(iri)
