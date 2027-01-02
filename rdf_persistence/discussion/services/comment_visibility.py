"""Who sees a comment: the one rule of a thread's visibility, which ``Collaboration.referrers`` uses too (PD-14)."""

from collections import defaultdict
from collections.abc import Awaitable, Callable, Iterable, Iterator, Mapping, Sequence
from collections.abc import Set as AbstractSet
from functools import lru_cache

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, Graph, URIRef

from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from rdf_persistence.discussion.domain.generated.rp_discussion import (
    Comment,
    PostComment,
)
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import ReferrerRow
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.named_comments import comments_named
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.typed_decoding import decode_typed
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.activity_reads import moment_of
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.comment_classes import comment_class_iris

LIMITS = (v.predicate("comment_audience"), v.REPLIES_TO)  # what may hide a comment from a caller
NOT_JUDGED = set(Activity.model_fields)  # the slots every activity has, which ``as_told`` keeps
MOVE_COMMENT = "transition_comment"  # by name: a move's class is of a theme above this one
Decode = Callable[[str, Graph], Comment | None]  # the comment at an IRI, None for what is not one
Thread = Callable[[str], Awaitable[list[Comment]]]  # the comments on an aggregate a caller sees
MayBeComment = Callable[[str | None], bool]  # by the class IRI named for a record, None for none


@lru_cache(maxsize=8)  # asked for every event of every follower
def comment_test(view: SchemaView) -> MayBeComment:
    """Whether a record may be a comment, by the one class IRI an event or a row names for it.

    One that names no class, or one the schema does not know, may be: its other types are not told,
    so only the stored record can say. None is for a schema without comments (``comment_class_iris``).
    """
    classes = comment_class_iris(view)
    return lambda named: bool(classes) and named in classes


def decoder_of_any(strict: Decode, may_be: MayBeComment, mapper: Mapper) -> Decode:
    """What knows a comment whatever class its root names: ``strict`` for a web annotation, else the
    class, or the want of one, allows it and the root's statements make it a ``Comment``."""

    def decode(iri: str, graph: Graph) -> Comment | None:
        types: set[str | None] = {str(t) for t in graph.objects(URIRef(iri), RDF.type)} or {None}
        if str(v.ANNOTATION) in types:
            return strict(iri, graph)
        if not any(map(may_be, types)):
            return None
        typed = graph + Graph().add((URIRef(iri), RDF.type, v.ANNOTATION))
        return decode_typed(mapper, Comment, v.ANNOTATION, iri, typed)

    return decode


def comments_of(activity: Activity, may_be: MayBeComment) -> set[str]:
    """What ``activity`` changed that ``may_be`` a comment by its class, and the comment a move posted."""
    parts = [*(activity.generations or ()), *(activity.invalidations or ())]
    changed = {part.entity for part in parts if may_be(part.entity_class)}
    posted = getattr(activity, MOVE_COMMENT, None)
    return changed | {posted} if posted else changed


def named_by(
    activity: Activity, may_be: MayBeComment, is_aggregate: Callable[[str], bool]
) -> set[str]:
    """The aggregates ``activity`` names in a slot of its class, ``used_resource`` and ``replies_to``
    included, whose class it does not tell; none for a schema without comments."""
    if not may_be(None):
        return set()
    parts = [*(activity.generations or ()), *(activity.invalidations or ())]
    known = {part.entity for part in parts} | comments_of(activity, may_be)
    said = _texts(activity.model_dump(mode="json", exclude=NOT_JUDGED, exclude_none=True))
    return {text for text in said if text not in known and is_aggregate(text)}


def _texts(value: object) -> Iterator[str]:
    """Every whole text in ``value``, at any depth."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping | list):
        for inner in value.values() if isinstance(value, Mapping) else value:
            yield from _texts(inner)


async def comments_told(
    session: Session,
    activities: Iterable[Activity],
    may_be: MayBeComment,
    is_aggregate: Callable[[str], bool],
) -> set[str]:
    """What may be a comment that ``activities`` tell of (``comments_of``) or name (``named_by``)."""
    told, named = set[str](), set[str]()
    for activity in activities:
        told |= comments_of(activity, may_be)
        named |= named_by(activity, may_be, is_aggregate)
    return told | await comments_named(session._scope, named - told, may_be)


def move_as_told[A: Activity](move: A, hidden: AbstractSet[str]) -> A:
    """``move`` without its comment when that is one of ``hidden``, as a move made with none."""
    if getattr(move, MOVE_COMMENT, None) not in hidden:
        return move
    return move.replaced(**{MOVE_COMMENT: None})


def as_told(activity: Activity, hidden: AbstractSet[str]) -> Activity:
    """``activity`` as a caller is told of it from whom the comments ``hidden`` are hidden.

    A move is told without its hidden comment (``move_as_told``). Any other command that posted a
    hidden comment, or names one in a slot, is told as a plain ``Activity`` with no slot but its own.
    The generations and invalidations are the caller's to narrow.
    """
    activity = move_as_told(activity, hidden)
    posted = {"generations"} if isinstance(activity, PostComment) else set()
    said = activity.model_dump_json(exclude=NOT_JUDGED - posted)
    if not any(comment in said for comment in hidden):
        return activity
    return Activity(**{slot: getattr(activity, slot) for slot in Activity.model_fields})


async def in_threads(
    comments: Iterable[Comment], *, thread: Thread, may_read: Callable[[str], bool]
) -> dict[str, bool]:
    """Whether a caller sees each comment on the aggregate it is on.

    ``thread`` gives the comments of any class on an aggregate that the caller sees; it is asked only
    for an aggregate the caller ``may_read``.
    """
    on: defaultdict[str, set[str]] = defaultdict(set)
    for comment in comments:
        on[comment.has_target].add(comment.id)
    judged: dict[str, bool] = {}
    for target, found in on.items():
        shown = {c.id for c in await thread(target)} if may_read(target) else set()
        judged |= {c: c in shown for c in found}
    return judged


async def stored_comments(
    session: Session, iris: Iterable[str], decode: Decode
) -> tuple[list[Comment], set[str]]:
    """The comments among ``iris``, and those of ``iris`` that no thread shows (``told_apart``).

    No thread shows one that is no longer stored: nothing says any more who might see it. This is the
    one place that says so, for the event stream and an aggregate's history alike.
    """
    found: dict[str, Graph] = {}
    unread: set[str] = set()
    for iri in iris:
        try:
            found[iri], _, _ = await session.stored_graph(iri)
        except (NotFound, Forbidden):  # gone, or the caller is prohibited to read it
            unread.add(iri)
    comments, in_no_thread = told_apart(found, decode)
    return comments, in_no_thread | unread


async def referring(
    session: Session, iri: str, rows: Sequence[ReferrerRow], may_be: MayBeComment
) -> dict[str, Graph]:
    """The stored referrers of ``iri`` in ``rows`` that ``may_be`` a comment by a class they name: one
    read per link."""
    named = {row.referrer for row in rows if may_be(row.referrer_class)}
    found: dict[str, Graph] = {}
    for link in sorted({row.predicate for row in rows if row.referrer in named}):
        found |= await session.graphs_with(URIRef(link), URIRef(iri))
    return {root: found[root] for root in named & found.keys()}


def told_apart(found: Mapping[str, Graph], decode: Decode) -> tuple[list[Comment], set[str]]:
    """The comments among the stored records ``found``, and the records that are none and still name an
    audience or a parent, which no thread shows. Any other record is the application's own, in neither."""
    decoded = {iri: decode(iri, graph) for iri, graph in found.items()}
    limited = {
        iri
        for iri, graph in found.items()
        if decoded[iri] is None and any((URIRef(iri), limit, None) in graph for limit in LIMITS)
    }
    return [c for c in decoded.values() if c is not None], limited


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
