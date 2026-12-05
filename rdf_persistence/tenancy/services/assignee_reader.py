"""The reader of a root's assignees that the caller's guard asks (enforcement-in-the-core D-5, task 2.3).

The guard decides whether a principal assigned to a root may write it; to know that it reads the
root's assignees. The read is checked like any other: the guard asks only after a refusal on a root
the caller can see, and a refusal of the read counts as not assigned.
"""

from collections.abc import Awaitable, Callable

from rdf_persistence.persistence.services.session import Session

Assignees = Callable[[str], Awaitable[frozenset[str]]]


def assignees_of(session: Session) -> Assignees:
    """The reader of ``session``: the principals assigned to a root, from one query of its graph.

    Pass it to ``CallerGuard(..., assignees=...)``.
    """
    return session.assignees
