"""Discussion: comments on an aggregate, who sees them, and what a delete takes with them (PD-12 to PD-15).

A comment is an aggregate root of its own, written by the toolkit (``rp_writes: toolkit``): it targets
the aggregate it is about, and a reply also names the comment it answers. ``Discussion`` holds one
``Session`` and the caller it acts for; ``Collaboration`` hands ``comment`` and ``thread`` over to it.
``visible`` is the one rule of who sees a comment, which ``Collaboration.referrers`` uses too.
"""

import math
from collections import defaultdict
from collections.abc import Iterable, Sequence
from collections.abc import Set as AbstractSet
from datetime import UTC, datetime

from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel
from rdflib import RDF, Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.domain.generated.rp_discussion import (
    Comment,
    Motivation,
    PostComment,
    PostReply,
)
from rdf_persistence.core.domain.exceptions import (
    InvalidBody,
    InvalidIri,
    NotFound,
    StoredDataInvalid,
    UnknownRole,
)
from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import ReferrerRow
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.referrers import DependentRecords
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.provenance.services.provenance import new_activity_id
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema_structure import (
    annotation_text,
    iri_type_of,
    is_toolkit_written,
)

COMMENT = "Comment"


def dependent_records(view: SchemaView) -> DependentRecords:
    """The ``(class, link)`` pair a remove drops with the aggregate it points at: a comment's target.

    None for a schema that does not import the discussion module.
    """
    return ((v.ANNOTATION, v.HAS_TARGET),) if view.get_class(COMMENT) else ()


def mint_iri(cls: ClassDefinition, iris: Iris, tenant: str) -> str:
    """A fresh aggregate IRI in ``tenant`` for the toolkit-written class ``cls``, from its ``rp_path`` and type.

    Raises:
        LookupError: ``cls`` has no ``rp_path``.
    """
    path = annotation_text(cls, RpAnnotation.RP_PATH)
    if path is None:
        raise LookupError(f"the class {cls.name} has no rp_path")
    return str(iris.mint_aggregate(tenant, iri_type_of(cls), path))


def decode_typed[M: BaseModel](
    mapper: Mapper, model: type[M], type_iri: URIRef, iri: str, graph: Graph
) -> M | None:
    """The ``model`` at the root ``iri`` of ``graph``, or None when the root is not typed ``type_iri``
    or the class refuses the triples (a foreign aggregate that borrows the type)."""
    if (URIRef(iri), RDF.type, type_iri) not in graph:
        return None
    try:
        return mapper.from_graph(model, iri, graph, graph_iri(iri))
    except (ValueError, StoredDataInvalid):  # pydantic's refusal of the triples, or the mapper's
        return None


def visible(comments: Iterable[Comment], roles: AbstractSet[str]) -> list[Comment]:
    """The comments of one thread that someone holding ``roles`` sees, oldest first, ties by IRI.

    A comment is seen when it has no audience or its audience meets ``roles``, and, for a reply,
    when its parent is seen: a reply under a hidden parent is hidden (PD-14).
    """
    by_iri = {c.id: c for c in comments}
    seen: dict[str, bool] = {}
    for start in by_iri.values():
        climbed, above = _climb(start, by_iri, seen)
        for comment in reversed(climbed):  # judged from the top down, so no recursion
            audience = comment.comment_audience
            above = seen[comment.id] = above and (not audience or bool(roles & set(audience)))
    return sorted((c for c in by_iri.values() if seen[c.id]), key=_oldest_first)


def _climb(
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


def _oldest_first(comment: Comment) -> tuple[float, str]:
    """The sort key of a thread: the time, then the IRI."""
    return moment_of(comment.created), comment.id


class Discussion:
    """What a caller may ask of the comments of a tenant."""

    def __init__(
        self,
        session: Session,
        *,
        view: SchemaView,
        policy: AccessPolicy,
        iris: Iris,
        mapper: Mapper,
        caller: VerifiedCaller,
        access: CallerAccess,
    ) -> None:
        self._session = session
        self._view = view
        self._policy = policy
        self._iris = iris
        self._mapper = mapper
        self._caller = caller
        self._access = access
        # the classes the toolkit writes, other than the web annotation an application may write too
        self._written = {
            view.get_uri(c, expand=True)
            for c in view.all_classes().values()
            if is_toolkit_written(c)
        } - {str(v.ANNOTATION)}

    async def comment(
        self,
        iri: str,
        text: str,
        *,
        audience: Sequence[str] = (),
        references: Sequence[str] = (),
        reply_to: str | None = None,
        command: PostComment | None = None,
    ) -> str:
        """Post a comment on the aggregate ``iri``; returns the comment's IRI.

        ``audience`` names the roles that may see it (none: everyone who may read ``iri``);
        ``references`` are aggregates of the tenant it points to; ``reply_to`` is a comment of the
        thread of ``iri`` that this caller sees. The aggregate itself is not written, so its
        version does not change. The author and the time are the session's. The request's activity
        is the post: ``command`` (a ``PostReply`` for a reply; none: a new one), with its target
        and, for a reply, its parent overwritten by ``iri`` and ``reply_to``.

        Raises:
            LookupError: The schema does not import the module rp_discussion.
            InvalidIri: ``iri`` is the tenant, or a comment (an annotation the application wrote is none); or a reference is not an aggregate of the tenant.
            NotFound: The caller can see nothing of ``iri``, ``iri`` has no graph, or ``reply_to``
                is not in the thread as this caller sees it.
            Forbidden: The caller may see ``iri`` but not annotate it.
            InvalidBody: ``text`` is blank, or ``command`` is a ``PostReply`` without ``reply_to``
                or a post that is no reply with one.
            UnknownRole: An audience role is not defined by the roles file.
            Conflict: ``iri`` was removed meanwhile; nothing was stored (``iris`` names it).
            DatabaseGone: The tenant database does not exist.
        """
        self._require_module()
        if iri == self._access.tenant:
            raise InvalidIri("a comment is on an aggregate, not on the tenant")
        self._policy.decide(self._caller, self._access, iri, Action.ANNOTATE)
        await self._require_commentable(iri)
        self._require_valid(text, audience, references)
        if reply_to is not None and reply_to not in {c.id for c in await self.thread(iri)}:
            raise NotFound(f"no comment {reply_to} in the thread of {iri}")
        return await self._store(iri, text, audience, references, reply_to, command)

    async def thread(self, iri: str) -> list[Comment]:
        """The comments on the aggregate ``iri`` that the caller sees, oldest first, ties by IRI.

        A comment is seen when it has no audience or its audience meets the caller's roles on
        ``iri``, and, for a reply, when its parent is seen. The list is flat; a reply names its parent.

        Raises:
            LookupError: The schema does not import the module rp_discussion.
            NotFound: The caller can see nothing of ``iri``.
            Forbidden: The caller may see ``iri`` but not read it.
            DatabaseGone: The tenant database does not exist.
        """
        self._require_module()
        self._policy.decide(self._caller, self._access, iri, Action.READ)
        found = await self._session.graphs_with(v.HAS_TARGET, URIRef(iri))
        decoded = (self._decode(root, graph) for root, graph in found.items())
        comments = [c for c in decoded if c is not None]
        return visible(comments, self._policy.roles(self._caller, self._access, iri))

    async def judged(self, iri: str, rows: Sequence[ReferrerRow]) -> dict[str, bool]:
        """Of the referrers of ``iri`` in ``rows`` that are comments, whether this caller sees each
        (PD-3 step 4, PD-30 item 2).

        Every referrer typed ``oa:Annotation`` is read, by whatever link it refers; one that decodes
        as a comment is seen when the caller may read the aggregate it is on and it is in that
        aggregate's thread as the caller sees it. One that does not decode is not in the answer,
        and one removed since ``rows`` were read is not either.
        """
        if self._view.get_class(COMMENT) is None:
            return {}
        links = sorted({row.predicate for row in rows if row.referrer_class == str(v.ANNOTATION)})
        on: defaultdict[str, set[str]] = defaultdict(set)
        for link in links:  # one read per link: the comments that refer to ``iri`` by it
            for comment in await self._referring(iri, link):
                on[comment.has_target].add(comment.id)
        judged: dict[str, bool] = {}
        for target, comments in on.items():
            readable = self._policy.may(self._caller, self._access, target, Action.READ)
            thread = {c.id for c in await self.thread(target)} if readable else set()
            judged |= {c: c in thread for c in comments}
        return judged

    async def _referring(self, iri: str, link: str) -> list[Comment]:
        """The comments whose root refers to ``iri`` by the predicate ``link``."""
        found = await self._session.graphs_with(URIRef(link), URIRef(iri))
        decoded = (self._decode(root, graph) for root, graph in found.items())
        return [c for c in decoded if c is not None]

    def _require_module(self) -> None:
        if self._view.get_class(COMMENT) is None:
            raise LookupError("the schema does not import the module rp_discussion")

    async def _require_commentable(self, iri: str) -> None:
        """The aggregate exists and is not a comment or another toolkit-written aggregate (a transition
        record): an annotation the application wrote takes one."""
        graph, _, _ = await self._session.get_graph(iri)
        if self._decode(iri, graph) is not None or self._toolkit_written(iri, graph):
            raise InvalidIri(f"{iri} is written by the toolkit; it takes no comment")

    def _toolkit_written(self, iri: str, graph: Graph) -> bool:
        """True when the root is typed with a toolkit-written class other than the web annotation."""
        return any(str(t) in self._written for t in graph.objects(URIRef(iri), RDF.type))

    def _require_valid(self, text: str, audience: Sequence[str], references: Sequence[str]) -> None:
        if not text.strip():
            raise InvalidBody("a comment needs text")
        if undefined := [r for r in audience if not self._policy.rules.defines(r)]:
            raise UnknownRole(f"no role is defined as {undefined}")
        if foreign := self._session.not_aggregates(references):
            raise InvalidIri(f"not aggregates of the tenant: {foreign}")

    async def _store(
        self,
        iri: str,
        text: str,
        audience: Sequence[str],
        references: Sequence[str],
        reply_to: str | None,
        command: PostComment | None,
    ) -> str:
        if command is not None and isinstance(command, PostReply) != (reply_to is not None):
            raise InvalidBody("a reply command goes with a reply_to, and a comment command without")
        minted = mint_iri(self._view.get_class(COMMENT), self._iris, self._access.tenant)
        if command is None:
            post = (
                PostReply(id=new_activity_id(), used_resource=iri, replies_to=reply_to)
                if reply_to is not None
                else PostComment(id=new_activity_id(), used_resource=iri)
            )
        else:
            post = command.replaced(
                used_resource=iri, **({"replies_to": reply_to} if reply_to else {})
            )
        model = Comment(
            id=minted,
            has_target=iri,
            body_value=text,
            motivated_by=Motivation.COMMENTING if reply_to is None else Motivation.REPLYING,
            comment_audience=list(audience) or None,
            comment_references=list(references) or None,
            replies_to=reply_to,
        )
        async with self._session.transaction(served=self._mapper.served(post)) as transaction:
            transaction._require_present(iri)
            await transaction.add_graph(minted, self._mapper.to_triples(model))
        return minted

    def _decode(self, iri: str, graph: Graph) -> Comment | None:
        """The comment at ``iri``, or None for a root that is not one: not typed as a web annotation,
        or another's annotation that the comment class refuses (no text, no motivation; PD-29)."""
        return decode_typed(self._mapper, Comment, v.ANNOTATION, iri, graph)
