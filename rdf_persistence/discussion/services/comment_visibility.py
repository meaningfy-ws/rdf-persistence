"""Who sees a comment: the one rule of a thread's visibility, which ``Collaboration.referrers`` uses too (PD-14)."""

from collections import defaultdict
from collections.abc import Awaitable, Callable, Iterable
from collections.abc import Set as AbstractSet

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, Graph, URIRef

from rdf_persistence.core.domain.exceptions import NotFound
from rdf_persistence.discussion.domain.generated.rp_discussion import Comment
from rdf_persistence.persistence.services.generated_models import GeneratedModels
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.provenance.services.activity_reads import moment_of
from rdf_persistence.schema.services import vocabulary as v

LIMITS = (v.predicate("comment_audience"), v.REPLIES_TO)  # what may hide a comment from a caller
Decode = Callable[[str, Graph], Comment | None]  # the comment at an IRI, None for what is not one
Thread = Callable[[str], Awaitable[list[Comment]]]  # the comments on an aggregate a caller sees


def comment_iris(view: SchemaView, models: GeneratedModels) -> frozenset[str]:
    """The class IRIs of the toolkit's ``Comment`` and of each class below it, so an event about a comment
    is known by the class it names.

    None for a schema without the discussion module, or whose ``Comment`` is the application's own.
    """
    name = Comment.__name__
    if view.get_class(name) is None or not issubclass(models.named(name), Comment):
        return frozenset()
    return frozenset(view.get_uri(c, expand=True) for c in view.class_descendants(name))


async def in_threads(
    comments: Iterable[Comment], *, thread: Thread, may_read: Callable[[str], bool]
) -> dict[str, bool]:
    """Whether each comment is in the thread of the aggregate it is on, as a caller sees that thread.

    ``thread`` is the caller's ``Discussion.thread``, asked only for an aggregate it ``may_read``.
    """
    on: defaultdict[str, set[str]] = defaultdict(set)
    for comment in comments:
        on[comment.has_target].add(comment.id)
    judged: dict[str, bool] = {}
    for target, found in on.items():
        shown = {c.id for c in await thread(target)} if may_read(target) else set()
        judged |= {c: c in shown for c in found}
    return judged


async def unseen(
    session: Session,
    iris: Iterable[str],
    *,
    decode: Decode,
    thread: Thread,
    may_read: Callable[[str], bool],
) -> set[str]:
    """Of ``iris``, which an event names with a class of ``comment_iris``, those that no thread shows the
    caller, judged by ``in_threads``."""
    comments, in_no_thread = await stored_comments(session, iris, decode)
    judged = await in_threads(comments, thread=thread, may_read=may_read)
    return in_no_thread | {c for c, seen in judged.items() if not seen}


async def stored_comments(
    session: Session, iris: Iterable[str], decode: Decode
) -> tuple[list[Comment], set[str]]:
    """The comments among ``iris``, and those of ``iris`` that no thread shows.

    No thread shows one that is no longer stored: nothing says any more who might see it. A web
    annotation the application wrote is no comment and is in neither, unless it names an audience or
    a parent.
    """
    comments: list[Comment] = []
    in_no_thread: set[str] = set()
    for iri in iris:
        try:
            graph, _, _ = await session.stored_graph(iri)
        except NotFound:
            in_no_thread.add(iri)
            continue
        if (comment := decode(iri, graph)) is not None:
            comments.append(comment)
        elif not is_plain_annotation(URIRef(iri), graph):
            in_no_thread.add(iri)
    return comments, in_no_thread


def is_plain_annotation(root: URIRef, graph: Graph) -> bool:
    """Whether ``root`` is a web annotation that names neither an audience nor a parent."""
    limited = any((root, limit, None) in graph for limit in LIMITS)
    return (root, RDF.type, v.ANNOTATION) in graph and not limited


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


def oldest_first(comment: Comment) -> tuple[float, str]:
    """The sort key of a thread: the time, then the IRI."""
    return moment_of(comment.created), comment.id
