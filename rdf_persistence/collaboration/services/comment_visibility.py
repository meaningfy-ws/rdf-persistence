"""Who sees a comment: the one rule of a thread's visibility, which ``Collaboration.referrers`` uses too (PD-14)."""

import math
from collections.abc import Iterable
from collections.abc import Set as AbstractSet
from datetime import UTC, datetime

from rdf_persistence.collaboration.domain.generated.rp_discussion import Comment


def visible(comments: Iterable[Comment], roles: AbstractSet[str]) -> list[Comment]:
    """The comments of one thread that someone holding ``roles`` sees, oldest first, ties by IRI.

    A comment is seen when it has no audience or its audience meets ``roles``, and, for a reply,
    when its parent is seen: a reply under a hidden parent is hidden (PD-14).
    """
    by_iri = {c.id: c for c in comments}
    seen: dict[str, bool] = {}
    for start in by_iri.values():
        climbed, above = climb(start, by_iri, seen)
        for comment in reversed(climbed):  # judged from the top down, so no recursion
            audience = comment.comment_audience
            above = seen[comment.id] = above and (not audience or bool(roles & set(audience)))
    return sorted((c for c in by_iri.values() if seen[c.id]), key=oldest_first)


def climb(
    start: Comment, by_iri: dict[str, Comment], seen: dict[str, bool]
) -> tuple[list[Comment], bool]:
    """The comments from ``start`` up the replies that are not judged yet, and whether what lies above them is seen.

    What lies above is seen when it is a judged comment that is, or a comment that answers nothing;
    a parent that is missing or a cycle in stored data hides the chain.
    """
    climbed: list[Comment] = []
    on_path: set[str] = set()
    node = start
    while True:
        if node.id in seen:
            return climbed, seen[node.id]
        if node.id in on_path:
            return climbed, False
        climbed.append(node)
        on_path.add(node.id)
        if node.replies_to is None:
            return climbed, True
        if (parent := by_iri.get(node.replies_to)) is None:
            return climbed, False
        node = parent


def moment_of(when: datetime | None) -> float:
    """A time as a number to sort by: one without a zone is read as UTC, none comes first."""
    return when.replace(tzinfo=when.tzinfo or UTC).timestamp() if when else -math.inf


def oldest_first(comment: Comment) -> tuple[float, str]:
    """The sort key of a thread: the time, then the IRI."""
    return moment_of(comment.created), comment.id
