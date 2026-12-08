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

from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel
from rdflib import RDF, Graph, Literal, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action, RelationCondition
from rdf_persistence.access.domain.relations import relations_for
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.domain.generated.rp_discussion import (
    Anchor,
    Comment,
    Motivation,
    PostComment,
    PostReply,
    TextPositionSelector,
    TextQuoteSelector,
)
from rdf_persistence.collaboration.services.toolkit_writes import (
    mint_iri,
    trusted,
    trusted_transaction,
)
from rdf_persistence.core.domain.exceptions import (
    Forbidden,
    InvalidBody,
    InvalidIri,
    NotFound,
    StoredDataInvalid,
    UnknownRole,
)
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.iris.domain.layout import graph_iri, is_skolem_of
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import ReferrerRow
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.referrers import DependentRecords
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.transaction import Transaction
from rdf_persistence.provenance.services.provenance import new_activity_id
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema_structure import is_toolkit_written

COMMENT = "Comment"


def dependent_records(view: SchemaView) -> DependentRecords:
    """The ``(class, link)`` pair a remove drops with the aggregate it points at: a comment's target.

    None for a schema that does not import the discussion module.
    """
    return ((v.ANNOTATION, v.HAS_TARGET),) if view.get_class(COMMENT) else ()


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


def _collected_in(transaction: Transaction | None, iri: str) -> tuple[Triple, ...] | None:
    """The triples ``transaction`` collected for ``iri``, none without one or when it collected none.

    Raises:
        NotFound: The transaction removes ``iri``: a comment would outlive its target.
    """
    if transaction is None:
        return None
    if transaction.removes(iri):
        raise NotFound(f"{iri} is removed in this transaction; it takes no comment")
    return transaction.collected_triples(iri)


def _graph_of(triples: Iterable[Triple]) -> Graph:
    """The triples a transaction collected for an aggregate, as a graph to read."""
    graph = Graph()
    for triple in triples:
        graph.add(triple)
    return graph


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
        anchor: Anchor | None = None,
        transaction: Transaction | None = None,
    ) -> str:
        """Post a comment on the aggregate ``iri``; returns the comment's IRI.

        ``audience`` names the roles that may see it (none: everyone who may read ``iri``);
        ``references`` are aggregates of the tenant it points to; ``reply_to`` is a comment of the
        thread of ``iri`` that this caller sees. The aggregate itself is not written, so its
        version does not change. The author and the time are the session's. The request's activity
        is the post: ``command`` (a ``PostReply`` for a reply; none: a new one), with its target
        and, for a reply, its parent overwritten by ``iri`` and ``reply_to``. ``anchor`` points the
        comment at part of ``iri``: a source that is ``iri`` or an IRI subject of its graph as this
        caller reads it, the property whose text it selects and a selector; the quote and the
        positions are not compared with the text, now or later.

        ``transaction`` joins the comment to the caller's own commit (D-14): an open transaction of
        this session (``Session.transaction``, or the one ``UnitOfWork.commit(also=)`` hands over).
        The checks are the same and the target is stored or written in that transaction, read from
        what it collected; the comment is collected there and stored with the caller's writes, both
        or neither, under the transaction's own command (``command`` is refused with it). The commit
        is the caller's, so its guard judges the comment as a root the caller creates, which is
        ``MODIFY`` on the tenant (``guard.py`` ``_ACTIONS``): a caller needs ``ANNOTATE`` on the
        target and ``MODIFY`` on the tenant, else the commit is ``Forbidden`` and nothing is stored (stricter than a comment of its own, never looser).

        Raises:
            ValueError: ``transaction`` is of another session or has ended, or ``command`` is given
                with it; a programming error.
            LookupError: The schema does not import the module rp_discussion.
            InvalidIri: ``iri`` is the tenant, or a comment (an annotation the application wrote is none); or a reference is not an aggregate of the tenant.
            NotFound: The caller can see nothing of ``iri``, ``iri`` has no graph (neither stored
                nor collected in ``transaction``), ``transaction`` removes ``iri``, or ``reply_to``
                is not in the thread as this caller sees it.
            Forbidden: The caller may see ``iri`` but not annotate it.
            InvalidBody: ``text`` is blank, or ``command`` is a ``PostReply`` without ``reply_to``
                or a post that is no reply with one; or ``anchor`` is on a reply, has a source that
                is neither ``iri`` nor an IRI subject of its graph (a blank node or its skolem IRI
                is none), a selector without an anchored property, an anchored property that holds
                no text on its source, a position selector that starts after its end, or a blank
                quote.
            UnknownRole: An audience role is not defined by the roles file at tenant or
                aggregate level (a role defined at system level only is refused too).
            Conflict: ``iri`` was removed meanwhile; nothing was stored (``iris`` names it).
            DatabaseGone: The tenant database does not exist.
        """
        self._require_module()
        self._require_joinable(transaction, command)
        if iri == self._access.tenant:
            raise InvalidIri("a comment is on an aggregate, not on the tenant")
        self._policy.decide(
            self._caller,
            self._access,
            iri,
            Action.ANNOTATE,
            relations=await self._relations(iri),
        )
        collected = _collected_in(transaction, iri)
        await self._require_commentable(iri, collected)
        self._require_valid(text, audience, references)
        if reply_to is not None and reply_to not in {c.id for c in await self.thread(iri)}:
            raise NotFound(f"no comment {reply_to} in the thread of {iri}")
        if anchor is not None:
            await self._require_anchor(iri, anchor, reply_to, collected)
        model = self._model(iri, text, audience, references, reply_to, anchor)
        if transaction is not None:
            return await self._join(transaction, model, collected is not None)
        return await self._store(model, command)

    async def _relations(self, iri: str) -> frozenset[RelationCondition]:
        """The relations the caller has to ``iri``: read only when a grant of the caller names a relation role (D-9)."""
        try:
            if not self._policy.holds_relation_role(self._caller, self._access, iri):
                return frozenset()
            return relations_for(self._caller.principal, await self._session.assignees(iri))
        except (NotFound, Forbidden):  # an aggregate the caller may not see: not assigned
            return frozenset()

    def _require_joinable(
        self, transaction: Transaction | None, command: PostComment | None
    ) -> None:
        """A transaction given is open and of this session, and takes no ``command`` of its own."""
        if transaction is None:
            return
        transaction._require_open_of(self._session)
        if command is not None:
            raise ValueError("a comment in a transaction is served by the transaction's command")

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

    async def _require_commentable(self, iri: str, collected: Sequence[Triple] | None) -> None:
        """The aggregate exists and is not a comment or another toolkit-written aggregate (a transition
        record): an annotation the application wrote takes one. ``collected`` are the triples the
        caller's transaction holds for it, read instead of the store (D-14)."""
        if collected is not None:
            graph = _graph_of(collected)
        else:
            graph, _, _ = await self._session.stored_graph(iri)
        if self._decode(iri, graph) is not None or self._toolkit_written(iri, graph):
            raise InvalidIri(f"{iri} is written by the toolkit; it takes no comment")

    async def _require_anchor(
        self,
        iri: str,
        anchor: Anchor,
        reply_to: str | None,
        collected: Sequence[Triple] | None = None,
    ) -> None:
        """The anchor is one the toolkit takes (D-2): refusals in the order of the design, each naming its field.

        Without a transaction the graph read is the caller's view, so the answer never tells whether
        a slot the caller may not read holds text. With one (``collected``), it reads the triples the
        caller collected, not the caller's view. The quote and the positions are not compared with that text (DEC-3).
        """
        if reply_to is not None:
            raise InvalidBody("a reply is anchored by the comment it answers")
        if collected is not None:  # written in the caller's transaction: what it holds is the graph
            graph = _graph_of(collected)
        else:
            graph, _, _ = await self._session.get_graph(iri)
        source = URIRef(anchor.has_source)
        self._require_source(iri, source, graph)
        selector, prop = anchor.has_selector, anchor.anchored_property
        if selector is not None and prop is None:
            raise InvalidBody("a selector needs the anchored property")
        if prop is not None and not any(
            isinstance(o, Literal) for o in graph.objects(source, URIRef(prop))
        ):
            raise InvalidBody(f"{prop} holds no text on {source}")
        self._require_selector(selector)

    @staticmethod
    def _require_source(iri: str, source: URIRef, graph: Graph) -> None:
        """The source is ``iri`` or an IRI subject of its graph, never a blank node, its skolem IRI
        or the graph's own IRI (the tracking statements are about it)."""
        known = str(source) == iri or (
            source != graph_iri(iri)
            and any(True for _ in graph.triples((source, None, None)))
            and not is_skolem_of(graph_iri(iri), source)
        )
        if not known:
            raise InvalidBody(f"anchor source {source} is not {iri} or one of its parts")

    @staticmethod
    def _require_selector(selector: TextPositionSelector | TextQuoteSelector | None) -> None:
        """A position selector does not start after its end, and a quote is not blank."""
        if (
            isinstance(selector, TextPositionSelector)
            and selector.start_position > selector.end_position
        ):
            raise InvalidBody("the position selector has its start after end")
        if isinstance(selector, TextQuoteSelector) and not selector.exact_text.strip():
            raise InvalidBody("the quoted text is blank")

    def _toolkit_written(self, iri: str, graph: Graph) -> bool:
        """True when the root is typed with a toolkit-written class other than the web annotation."""
        return any(str(t) in self._written for t in graph.objects(URIRef(iri), RDF.type))

    def _require_valid(self, text: str, audience: Sequence[str], references: Sequence[str]) -> None:
        if not text.strip():
            raise InvalidBody("a comment needs text")
        if undefined := [r for r in audience if not self._policy.grantable(r)]:
            raise UnknownRole(f"no tenant or aggregate role is defined as {undefined}")
        if foreign := self._session.not_aggregates(references):
            raise InvalidIri(f"not aggregates of the tenant: {foreign}")

    def _model(
        self,
        iri: str,
        text: str,
        audience: Sequence[str],
        references: Sequence[str],
        reply_to: str | None,
        anchor: Anchor | None,
    ) -> Comment:
        """The comment to store, with a fresh IRI."""
        return Comment(
            id=mint_iri(self._view.get_class(COMMENT), self._iris, self._access.tenant),
            has_target=iri,
            body_value=text,
            motivated_by=Motivation.COMMENTING if reply_to is None else Motivation.REPLYING,
            comment_audience=list(audience) or None,
            comment_references=list(references) or None,
            replies_to=reply_to,
            anchor=anchor,
        )

    async def _join(self, transaction: Transaction, model: Comment, written_here: bool) -> str:
        """Collect ``model`` in the caller's ``transaction``, in the verb's trusted block (D-14).

        The target is guarded as still present at the commit unless the transaction writes it.
        """
        with trusted(self._session, "comment"):
            if not written_here:
                transaction._require_present(model.has_target)
            await transaction.add_graph(model.id, self._mapper.to_triples(model))
        return model.id

    async def _store(self, model: Comment, command: PostComment | None) -> str:
        iri, reply_to = model.has_target, model.replies_to
        if command is not None and isinstance(command, PostReply) != (reply_to is not None):
            raise InvalidBody("a reply command goes with a reply_to, and a comment command without")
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
        served = self._mapper.served(post)
        async with trusted_transaction(self._session, "comment", served=served) as transaction:
            transaction._require_present(iri)
            await transaction.add_graph(model.id, self._mapper.to_triples(model))
        return model.id

    def _decode(self, iri: str, graph: Graph) -> Comment | None:
        """The comment at ``iri``, or None for a root that is not one: not typed as a web annotation,
        or another's annotation that the comment class refuses (no text, no motivation; PD-29)."""
        return decode_typed(self._mapper, Comment, v.ANNOTATION, iri, graph)
