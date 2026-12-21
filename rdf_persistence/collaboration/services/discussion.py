"""Discussion: comments on an aggregate, who sees them, and what a delete takes with them (PD-12 to PD-15).

A comment is an aggregate root of its own, written by the toolkit (``rp_writes: toolkit``): it targets
the aggregate it is about, and a reply also names the comment it answers. ``Discussion`` holds one
``Session`` and the caller it acts for; ``Collaboration`` hands ``comment`` and ``thread`` over to it.
``comment_visibility.visible`` is the one rule of who sees a comment, which ``Collaboration.referrers`` uses too.
"""

from collections import defaultdict
from collections.abc import Mapping, Sequence

from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel
from rdflib import RDF, Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action, RelationCondition
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.relations import relations_to
from rdf_persistence.collaboration.domain.generated.rp_discussion import (
    Anchor,
    Comment,
    Motivation,
    PostComment,
    PostReply,
)
from rdf_persistence.collaboration.services.comment_checks import CommentChecks, collected_in
from rdf_persistence.collaboration.services.comment_fields import comment_class, with_fields
from rdf_persistence.collaboration.services.comment_visibility import visible
from rdf_persistence.collaboration.services.toolkit_writes import (
    mint_iri,
    trusted,
    trusted_transaction,
)
from rdf_persistence.core.domain.exceptions import (
    InvalidBody,
    InvalidIri,
    NotFound,
    StoredDataInvalid,
)
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import ReferrerRow
from rdf_persistence.persistence.services.generated_models import GeneratedModels
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.referrers import DependentRecords
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.transaction import Transaction
from rdf_persistence.provenance.services.activity_ids import new_activity
from rdf_persistence.schema.services import vocabulary as v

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
        models: GeneratedModels,
        caller: VerifiedCaller,
        access: CallerAccess,
    ) -> None:
        self._session = session
        self._comment = comment_class(view, models) if view.get_class(COMMENT) else Comment
        self._view = view
        self._policy = policy
        self._iris = iris
        self._mapper = mapper
        self._caller = caller
        self._access = access
        self._checks = CommentChecks(session, view=view, policy=policy, decode=self._decode)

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
        fields: Mapping[str, object] | None = None,
        transaction: Transaction | None = None,
    ) -> str:
        """Post a comment on the aggregate ``iri``; returns the comment's IRI.

        ``fields``: values of the slots the schema's extension of ``Comment`` adds (``with_fields``).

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
                quote; or ``fields`` is given and the schema declares no extension, holds a key that
                is not a slot of the extension, or holds a value it refuses.
            UnknownRole: An audience role is not defined by the roles file at tenant or
                aggregate level (a role defined at system level only is refused too).
            Conflict: ``iri`` was removed meanwhile; nothing was stored (``iris`` names it).
            DatabaseGone: The tenant database does not exist.
        """
        self._require_module()
        self._checks.require_joinable(transaction, command)
        if iri == self._access.tenant:
            raise InvalidIri("a comment is on an aggregate, not on the tenant")
        self._policy.decide(
            self._caller,
            self._access,
            iri,
            Action.ANNOTATE,
            relations=await self._relations(iri),
        )
        collected = collected_in(transaction, iri)
        await self._checks.require_commentable(iri, collected)
        self._checks.require_valid(text, audience, references)
        if reply_to is not None and reply_to not in {c.id for c in await self.thread(iri)}:
            raise NotFound(f"no comment {reply_to} in the thread of {iri}")
        if anchor is not None:
            await self._checks.require_anchor(iri, anchor, reply_to, collected)
        model = self._model(iri, text, audience, references, reply_to, anchor, fields)
        if transaction is not None:
            return await self._join(transaction, model, collected is not None)
        return await self._store(model, command)

    async def _relations(self, iri: str) -> frozenset[RelationCondition]:
        """The relations the caller has to ``iri``: read only when a grant of the caller names a relation role (D-9)."""
        return await relations_to(
            self._policy, self._caller, self._access, iri, self._session.assignees
        )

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

    def _model(
        self,
        iri: str,
        text: str,
        audience: Sequence[str],
        references: Sequence[str],
        reply_to: str | None,
        anchor: Anchor | None,
        fields: Mapping[str, object] | None,
    ) -> Comment:
        """The comment to store, with a fresh IRI, as the schema's extension of ``Comment`` if it has one."""
        return with_fields(
            self._comment,
            fields,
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
                new_activity(PostReply, used_resource=iri, replies_to=reply_to)
                if reply_to is not None
                else new_activity(PostComment, used_resource=iri)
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
        return decode_typed(self._mapper, self._comment, v.ANNOTATION, iri, graph)
