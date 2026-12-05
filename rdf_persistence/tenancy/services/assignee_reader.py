"""The reader of a root's assignees that the caller's guard asks (enforcement-in-the-core D-5, task 2.3).

The guard decides whether a principal assigned to a root may write it; to know that it reads the
root's assignees, which is the toolkit's own read, not the caller's: it runs in a trusted block.
"""

from collections.abc import Awaitable, Callable
from contextlib import nullcontext

from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services import vocabulary as v

Assignees = Callable[[str], Awaitable[frozenset[str]]]


def assignees_of(session: Session) -> Assignees:
    """The reader of ``session``: the principals assigned to a root, from one query of its graph.

    It reads through the session's own store without asking the session's guard, so it is a
    system read; pass it to ``CallerGuard(..., assignees=...)``.
    """

    async def read(root: str) -> frozenset[str]:
        guard = session.guard
        with nullcontext() if guard is None else guard.trusted("assignees"):
            values = await session.root_values(root, [v.WORKFLOW_ASSIGNEES])
        return frozenset(str(o) for o in values[v.WORKFLOW_ASSIGNEES])

    return read
