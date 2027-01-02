"""The comments of a tenant as one caller sees them: the reads that apply ``comment_visibility`` (PD-14)."""

import re
from collections.abc import Iterable, Sequence
from functools import partial

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action, RelationCondition
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.relations import relations_to
from rdf_persistence.core.domain.exceptions import NotFound
from rdf_persistence.discussion.domain.generated.rp_discussion import Comment
from rdf_persistence.discussion.services.comment_fields import comment_class
from rdf_persistence.discussion.services.comment_visibility import (
    Decode,
    comment_test,
    comments_told,
    decoder_of_any,
    in_threads,
    referring,
    stored_comments,
    told_apart,
    visible,
)
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import ReferrerRow
from rdf_persistence.persistence.services.generated.rp_persistence_services import AggregateHead
from rdf_persistence.persistence.services.generated_models import GeneratedModels
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.typed_decoding import decode_typed
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.schema.services import vocabulary as v

COMMENT = "Comment"


class SeenComments:
    """Which comments of a tenant the caller sees; ``Discussion`` adds the verbs."""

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
        self._may_be_comment = comment_test(view)
        self._policy = policy
        self._iris = iris
        self._mapper = mapper
        self._caller = caller
        self._access = access
        self._decode_any = decoder_of_any(self._decode, self._may_be_comment, mapper)

    async def judged(self, iri: str, rows: Sequence[ReferrerRow]) -> dict[str, bool]:
        """Of the referrers of ``iri`` in ``rows`` that are comments, whether this caller sees each
        (PD-3 step 4, PD-30 item 2).

        A comment of any class is seen when the caller may read the aggregate it is on and its audience
        and parents let them. What is no comment (``told_apart``) or is removed since is left out."""
        found = await referring(self._session, iri, rows, self._may_be_comment)
        comments, hidden = told_apart(found, self._decode_any)
        return dict.fromkeys(hidden, False) | await self._in_threads(comments)

    async def _relations(self, iri: str) -> frozenset[RelationCondition]:
        """The relations the caller has to ``iri``: read only when a grant of the caller names a relation role (D-9)."""
        return await relations_to(
            self._policy, self._caller, self._access, iri, self._session.assignees
        )

    async def _seen(self, iri: str, decode: Decode) -> list[Comment]:
        """The comments on ``iri``, as ``decode`` knows one, that the caller's roles there may see."""
        found = await self._session.graphs_with(v.HAS_TARGET, URIRef(iri))
        comments, _ = told_apart(found, decode)
        relations = await self._relations(iri)
        roles = self._policy.roles(self._caller, self._access, iri, relations=relations)
        return visible(comments, roles)

    async def _in_threads(self, comments: Iterable[Comment]) -> dict[str, bool]:
        thread = partial(self._seen, decode=self._decode_any)
        return await in_threads(comments, thread=thread, may_read=self._may_read)

    async def _hidden_from_caller(self, activities: Iterable[Activity]) -> set[str]:
        """The comments ``activities`` tell of or name (``comments_told``) that no thread shows this
        caller; no store query when they tell of none and name no other aggregate."""
        minted = partial(self._iris.is_aggregate, self._access.tenant)
        told = await comments_told(self._session, activities, self._may_be_comment, minted)
        comments, hidden = await stored_comments(self._session, told, self._decode_any)
        judged = await self._in_threads(comments)
        return hidden | {c for c, seen in judged.items() if not seen}

    async def _require_shown_head(self, head: AggregateHead) -> None:
        """``_require_shown`` for the stored ``head``, whose graph is read only when it may be a comment."""
        if any(map(self._may_be_comment, head.head_types)):
            graph, _, _ = await self._session.stored_graph(head.head_iri)
            await self._require_shown(head.head_iri, graph, f"no graph for {head.head_iri}")

    async def _require_shown(self, iri: str, graph: Graph, absent: str) -> None:
        """Nothing, or ``NotFound`` with the text ``absent`` when ``iri``, which holds ``graph``, is a
        comment that no thread shows this caller. One for all, no reply, on what is not the tenant's
        has no thread to follow: whoever may read it is answered."""
        comment = self._decode_any(iri, graph)
        if not comment or (await self._in_threads([comment]))[iri]:
            return
        if comment.comment_audience or comment.replies_to or self._of_tenant(comment.has_target):
            raise NotFound(absent)

    def _of_tenant(self, iri: str) -> bool:
        """Whether ``iri`` is an aggregate of the tenant, stored or not, or lies in or below one."""
        ends = (cut.start() for cut in re.finditer(r"[/?#]|$", iri))
        return any(self._iris.is_aggregate(self._access.tenant, iri[:end]) for end in ends)

    def _may_read(self, iri: str) -> bool:
        return self._policy.may(self._caller, self._access, iri, Action.READ)

    def _decode(self, iri: str, graph: Graph) -> Comment | None:
        """The comment at ``iri``, or None for a root that is not one: not typed as a web annotation,
        or another's annotation that the comment class refuses (no text, no motivation; PD-29)."""
        return decode_typed(self._mapper, self._comment, v.ANNOTATION, iri, graph)
