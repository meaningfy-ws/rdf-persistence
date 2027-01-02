"""The access-aware reads and writes over a session: who refers to a resource (PD-1, PD-3).

A ``Collaboration`` holds one ``Session`` and its caller; the schema's names and the access filter,
which the session lacks, live here. Reference collections are handed to ``ReferenceCollections``.
"""

from collections.abc import Mapping, Sequence

from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.services.aggregate_activities import (
    activity_decoder,
    aggregate_history,
    moves_as_told,
)
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import (
    History,
    ReferrerList,
)
from rdf_persistence.collaboration.services.referrer_reads import ReferrerReads
from rdf_persistence.core.domain.exceptions import InvalidBody, NotFound
from rdf_persistence.discussion.domain.generated.rp_discussion import (
    Anchor,
    Comment,
    PostComment,
)
from rdf_persistence.discussion.services.discussion import Discussion
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import ReferrerRow
from rdf_persistence.persistence.services.generated.rp_persistence_services import MemberJoin
from rdf_persistence.persistence.services.list_request import PAGE
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.mapper import GeneratedModels, Mapper
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.transaction import Transaction
from rdf_persistence.prefixes.services.prefixes import PrefixDeclarations, PrefixRegistry
from rdf_persistence.reference_collections.services.generated.rp_reference_collections_services import (
    MemberList,
)
from rdf_persistence.reference_collections.services.reference_collections import (
    ReferenceCollections,
)
from rdf_persistence.workflow.domain.generated.rp_workflow import Assignment, Transition
from rdf_persistence.workflow.services.assignments import AccessOf, Assignments
from rdf_persistence.workflow.services.transitions import Transitions
from rdf_persistence.workflow.services.workflows import Workflows


class Collaboration:
    """What a caller may ask of a tenant beyond one aggregate at a time."""

    def __init__(
        self,
        session: Session,
        *,
        view: SchemaView,
        policy: AccessPolicy,
        iris: Iris,
        mapper: Mapper,
        models: GeneratedModels,
        listings: Listings,
        caller: VerifiedCaller,
        access: CallerAccess,
        workflows: Workflows | None = None,
        access_of: AccessOf | None = None,
    ) -> None:
        self._session = session
        self._view = view
        self._policy = policy
        self._iris = iris
        self._mapper = mapper
        self._models = models
        self._caller = caller
        self._access = access
        self._collections = ReferenceCollections(
            session,
            view=view,
            policy=policy,
            iris=iris,
            mapper=mapper,
            models=models,
            listings=listings,
            caller=caller,
            access=access,
        )
        self._discussion = Discussion(
            session,
            view=view,
            policy=policy,
            iris=iris,
            mapper=mapper,
            models=models,
            caller=caller,
            access=access,
        )
        self._referrer_reads = ReferrerReads(
            session,
            view=view,
            policy=policy,
            iris=iris,
            caller=caller,
            access=access,
            discussion=self._discussion,
        )
        self._transitions = Transitions(
            session,
            view=view,
            policy=policy,
            iris=iris,
            mapper=mapper,
            caller=caller,
            access=access,
            workflows=workflows,
        )
        self._assignments = Assignments(
            session,
            view=view,
            policy=policy,
            mapper=mapper,
            caller=caller,
            access=access,
            workflows=workflows,
            access_of=access_of,
        )

    @property
    def session(self) -> Session:
        """The session written through, for the message bus; it checks no access (full reach)."""
        return self._session

    @property
    def tenant(self) -> str:
        """The IRI of the tenant this collaboration was opened for."""
        return self._access.tenant

    @property
    def prefixes(self) -> PrefixRegistry:
        """The tenant's prefix declarations behind the caller's access; ``LookupError`` if the schema lacks ``rp_prefixes``."""
        core = PrefixDeclarations(
            self._session, view=self._view, iris=self._iris, mapper=self._mapper
        )
        return PrefixRegistry(core, policy=self._policy, caller=self._caller, access=self._access)

    async def referrers(
        self, iri: str, *, class_name: str | None = None, slot: str | None = None
    ) -> ReferrerList:
        """The aggregates of the tenant that refer to ``iri`` and that the caller may read, one item per
        referrer and slot, sorted by IRI and slot; ``hidden_count`` is the number of other referring
        aggregates, each counted once and never named.

        The ``Raises`` are those of ``ReferrerReads.referrers``.
        """
        return await self._referrer_reads.referrers(iri, class_name=class_name, slot=slot)

    async def referrer_page(
        self,
        iri: str,
        *,
        class_name: str | None = None,
        slot: str | None = None,
        offset: int,
        limit: int,
    ) -> tuple[ReferrerList, int]:
        """One page of ``referrers`` and the number of items of the whole answer (``ReferrerReads.referrer_page``)."""
        return await self._referrer_reads.referrer_page(
            iri, class_name=class_name, slot=slot, offset=offset, limit=limit
        )

    async def readable_referrers(self, iri: str, rows: Sequence[ReferrerRow]) -> set[str]:
        """Of the referrers of ``iri`` in ``rows``, the IRIs the caller may read (PD-9, DEC-3)."""
        return await self._referrer_reads.readable_referrers(iri, rows)

    async def members(self, collection: str, *, deep: bool = False) -> MemberList:
        """The members of the collection that the caller may read, sorted; ``hidden_count`` is the
        number of other members, each counted once and never named. ``by_rule_iris`` names, among
        the listed ones, those the collection holds by its rule only and does not name, sorted; it
        is absent when there are none.

        The members are those the collection names and those that meet its rule. ``deep`` also reads
        the members that are collections the caller may read, each collection once, so a cycle ends.
        The ``Raises`` are those of ``ReferenceCollections.members``.
        """
        return await self._collections.members(collection, deep=deep)

    async def member_source(
        self, collection: str, *, deep: bool = False
    ) -> MemberJoin | MemberList:
        """What a listing filters by the collection reads its members from: the join that reads them
        in the query, or else what ``members`` answers. The ``Raises`` are those of ``members``.
        """
        return await self._collections.member_source(collection, deep=deep)

    async def collections_of(self, iri: str) -> MemberList:
        """The collections that hold ``iri``, by name or by rule, that the caller may read, sorted
        in ``member_iris``; ``hidden_count`` is the number of other collections that hold it.
        ``by_rule_iris`` names, among the listed ones, those that hold it by their rule only and do
        not name it, sorted; it is absent when there are none.

        The ``Raises`` are those of ``ReferenceCollections.collections_of``.
        """
        return await self._collections.collections_of(iri)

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
        """Post a comment on the aggregate ``iri`` and return its IRI.

        The ``Raises`` are those of ``Discussion.comment``.
        """
        return await self._discussion.comment(
            iri,
            text,
            audience=audience,
            references=references,
            reply_to=reply_to,
            command=command,
            anchor=anchor,
            fields=fields,
            transaction=transaction,
        )

    async def thread(self, iri: str) -> list[Comment]:
        """The comments on ``iri`` that the caller sees, oldest first, a reply naming its parent.

        The ``Raises`` are those of ``Discussion.thread``.
        """
        return await self._discussion.thread(iri)

    async def history(self, iri: str, *, limit: int = 50, offset: int = 0) -> History:
        """One page of the activities that generated or invalidated a version of the aggregate ``iri``,
        oldest first, ties by IRI, each in its most specific class and holding only ``iri``'s parts.

        ``history_next_offset`` is set when the page was filled, even if an activity the schema's
        class refuses was left out of it (logged at ``WARNING``).

        Raises:
            InvalidBody: ``limit`` is not between 1 and 200, or ``offset`` is negative.
            NotFound: The caller can see nothing of ``iri``, ``iri`` has no graph, or it is a comment
                that no thread shows the caller.
            Forbidden: The caller may see ``iri`` but not read it.
            DatabaseGone: The tenant database does not exist.
        """
        if not 1 <= limit <= PAGE or offset < 0:
            raise InvalidBody(f"limit is between 1 and {PAGE} and offset is not negative")
        self._policy.decide(self._caller, self._access, iri, Action.READ)
        if not (heads := await self._session.heads([iri])):
            raise NotFound(f"no graph for {iri}")
        await self._discussion._require_shown_head(heads[0])
        graphs, selected = await self._session.outbox.history(iri, limit=limit, offset=offset)
        decode = activity_decoder(self._view, self._models, self._mapper)
        return History(
            history_activities=await aggregate_history(graphs, iri, decode, self._discussion),
            history_next_offset=offset + limit if selected == limit else None,
        )

    async def transition(
        self,
        iri: str,
        to: str,
        *,
        if_version: str,
        comment: str | None = None,
        command: Transition | None = None,
    ) -> str:
        """Move the aggregate ``iri`` to the state named ``to`` and return its new version.

        The state and the comment, if any, are stored in one request, whose activity is the move
        (``command``, if given, or a new ``Transition``). The ``Raises`` are those of
        ``Transitions.transition``.
        """
        return await self._transitions.transition(
            iri, to, if_version=if_version, comment=comment, command=command
        )

    async def transitions(self, iri: str) -> list[Transition]:
        """The moves of ``iri``, oldest first, each naming its comment when the thread shows it.

        The ``Raises`` are those of ``Transitions.transitions``; ``NotFound`` too when ``iri`` is a
        comment that no thread shows the caller."""
        moves = await self._transitions.transitions(iri)
        for head in await self._session.heads([iri]):
            await self._discussion._require_shown_head(head)
        return await moves_as_told(moves, self._discussion)

    async def assign(
        self,
        iri: str,
        principals: Sequence[str],
        *,
        if_version: str,
        command: Assignment | None = None,
    ) -> str:
        """Make ``principals`` the assignees of the aggregate ``iri`` and return its new version.

        The set is stored in one request, whose activity is the change (``command``, if given, or a
        new ``Assignment``). The ``Raises`` are those of ``Assignments.assign``.
        """
        return await self._assignments.assign(
            iri, list(principals), if_version=if_version, command=command
        )

    async def take(self, iri: str) -> str:
        """Add the caller to the assignees of ``iri``, with no version to give; returns the new version.

        The ``Raises`` are those of ``Assignments.change_self``.
        """
        return await self._assignments.change_self(iri, take=True)

    async def drop(self, iri: str) -> str:
        """Remove the caller from the assignees of ``iri``, with no version to give; returns the new version.

        The ``Raises`` are those of ``Assignments.change_self``.
        """
        return await self._assignments.change_self(iri, take=False)

    async def assignments(self, iri: str) -> list[Assignment]:
        """The changes of the assignees of ``iri``, oldest first.

        The ``Raises`` are those of ``Assignments.assignments``.
        """
        return await self._assignments.assignments(iri)

    async def roles_held(self, iri: str) -> frozenset[str]:
        """The names of the roles the caller holds on ``iri``: the roles that decide who sees a
        comment (its audience) and who may make a move.

        The schema needs no discussion module.

        Raises:
            NotFound: The caller can see nothing of ``iri``.
            Forbidden: The caller may see ``iri`` but not read it.
        """
        return await self._transitions.roles_held(iri)

    async def delete_cascade(self, collection: str, if_version: str) -> None:
        """Delete the collection and each of its members, in one request, all or nothing.

        The ``Raises`` are those of ``ReferenceCollections.delete_cascade``, which include ``InUse``.
        """
        await self._collections.delete_cascade(
            collection, if_version, readable=self.readable_referrers
        )
