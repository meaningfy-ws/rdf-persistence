"""Reference collections: what a caller may ask of one (PD-7, PD-8, PD-28).

``ReferenceCollections`` holds one ``Session`` and the caller it acts for: the members of a
collection, the collections that hold a resource, and the cascading delete. ``Collaboration`` hands
these three over to it. What a collection is lives in ``collection_shape``, the reads in
``collection_reads`` and the cascade in ``collection_cascade``.
"""

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Literal, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.domain.generated.rp_collections import ReferenceCollection
from rdf_persistence.collaboration.services.collection_cascade import CollectionCascade
from rdf_persistence.collaboration.services.collection_reads import CollectionReads
from rdf_persistence.collaboration.services.collection_rules import rule_filters, rule_plan
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import MemberList
from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ListPlan,
    MemberJoin,
    MemberSource,
)
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.mapper import GeneratedModels, Mapper
from rdf_persistence.persistence.services.referrers import Readable
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services import vocabulary as v


class ReferenceCollections:
    """What a caller may ask of the reference collections of a tenant."""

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
    ) -> None:
        self._session = session
        self._policy = policy
        self._caller = caller
        self._access = access
        self._listings = listings
        self._models = models
        self._reads = CollectionReads(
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
        self._cascade = CollectionCascade(
            self._reads,
            session=session,
            view=view,
            policy=policy,
            mapper=mapper,
            caller=caller,
            access=access,
        )

    async def members(self, collection: str, *, deep: bool = False) -> MemberList:
        """The members of the collection that the caller may read, sorted; ``hidden_count`` is the
        number of other members, each counted once and never named. ``by_rule_iris`` names, among
        the listed ones, those the collection holds by its rule only and does not name, sorted; it
        is absent when there are none.

        The members are those the collection names and those that meet its rule. ``deep`` also reads
        the members that are collections the caller may read, each collection once, so a cycle ends.

        Raises:
            LookupError: The schema does not import the collection module.
            NotFound: The caller can see nothing of ``collection``, or it has no graph.
            Forbidden: The caller may see ``collection`` but not read it.
            BadQuery: ``collection`` is not a reference collection.
            StoredDataInvalid: A collection read cannot be decoded, or its member class or rule is
                no longer one the schema accepts.
            DatabaseGone: The tenant database does not exist.
        """
        reads = self._reads
        reads.require_collections()
        reads.require_aggregate(collection)
        self._policy.decide(self._caller, self._access, collection, Action.READ)
        named, ruled = await reads.gather(collection, deep)
        return reads.listed(named, ruled)

    async def member_source(
        self, collection: str, *, deep: bool = False
    ) -> MemberJoin | MemberList:
        """What a listing filters by ``collection`` reads its members from: for a shallow read, the
        join of that one source, with its rule if the caller sees one, the members unread; for a
        ``deep`` read, or a ``has_part`` the caller sees that holds a literal, what ``members`` answers.

        Raises:
            As ``members``.
        """
        if not deep:  # a deep read is known to need ``members``: no read of its own
            reads = self._reads
            reads.require_collections()
            reads.require_aggregate(collection)
            self._policy.decide(self._caller, self._access, collection, Action.READ)
            if (join := await self._member_join(collection)) is not None:
                return join
        return await self.members(collection, deep=deep)

    async def _member_join(self, iri: str) -> MemberJoin | None:
        """The join that reads the members of ``iri`` in a query, or none where they must be resolved:
        a ``has_part`` literal the caller sees (listing-query-cost D-2, D-3)."""
        graph, graph_iri, _ = await self._session.head_graph(iri, sample=v.HAS_PART)
        collection = self._reads.decoded(iri, graph)  # refuses the sample as ``members`` would
        sampled = graph.value(URIRef(iri), v.HAS_PART)  # a literal if the store holds any
        if isinstance(sampled, Literal):
            return None
        plan = None
        if collection.membership_rule is not None:
            plan = self._checked_plan(iri, collection)
        source = MemberSource(
            source_collection=iri,
            source_graph=str(graph_iri),
            source_names=sampled is not None,
            rule_targets=plan.targets if plan else None,
            rule_conditions=plan.conditions if plan else None,
        )
        return MemberJoin(join_sources=[source])

    def _checked_plan(self, iri: str, collection: ReferenceCollection) -> ListPlan:
        """The listing of the collection's rule, refused as ``CollectionReads.direct`` and its
        ``find`` refuse it, in their order: the query that joins the rule runs no ``find``."""
        with self._reads.stored_valid(iri, BadQuery, ValueError, LookupError):
            rule_filters(collection)  # a path is refused before the class is looked up
            self._models.named(collection.member_class)
            plan = rule_plan(self._listings, collection)
            if (guard := self._session.guard) is not None:
                guard.require_listing()  # ``Forbidden``, which ``stored_valid`` lets through
                predicates = [c.predicate for c in plan.conditions or []]
                for predicate in [*predicates, *([plan.sort_by] if plan.sort_by else [])]:
                    slot = guard.refused_slot(predicate, plan.targets or [plan.target])
                    if slot is not None:
                        raise BadQuery(
                            f"the slot {slot} cannot be used to filter or sort this listing"
                        )
        return plan

    async def collections_of(self, iri: str) -> MemberList:
        """The collections that hold ``iri``, by name or by rule, that the caller may read, sorted
        in ``member_iris``; ``hidden_count`` is the number of other collections that hold it.
        ``by_rule_iris`` names, among the listed ones, those that hold it by their rule only and do
        not name it, sorted; it is absent when there are none.

        Raises:
            LookupError: The schema does not import the collection module.
            InvalidIri: ``iri`` is not an aggregate IRI the policy mints for the tenant.
            NotFound: The caller can see nothing of ``iri``.
            Forbidden: The caller may see ``iri`` but not read it.
            StoredDataInvalid: A stored collection cannot be decoded, or its member class or rule is
                no longer one the schema accepts; the message names the collection only if the
                caller may read it.
            DatabaseGone: The tenant database does not exist.
        """
        reads = self._reads
        reads.require_collections()
        reads.require_aggregate(iri)
        self._policy.decide(self._caller, self._access, iri, Action.READ)
        rows = await self._session.referrer_rows(iri)
        named = {
            row.referrer
            for row in rows
            if row.predicate == str(v.HAS_PART)
            and URIRef(row.referrer_class) in reads.collection_classes
        }
        ruled = await reads.rule_holders(iri)
        return reads.listed(named, ruled - named, count_ruled=True)

    async def delete_cascade(
        self, collection: str, if_version: str, *, readable: Readable | None = None
    ) -> None:
        """Delete the collection and each of its members, in one request, all or nothing (see ``CollectionCascade.delete_cascade``).

        Raises:
            LookupError: The schema does not import the collection module.
            InvalidIri: ``collection`` is the tenant root or not an aggregate IRI the policy mints
                for the tenant.
            NotFound: The caller can see nothing of ``collection``, or it has no graph.
            Forbidden: The caller may not delete ``collection``, or a member.
            BadQuery: ``collection`` is not a reference collection, or a member is of a class the
                service writes; nothing is deleted.
            StoredDataInvalid: The collection cannot be decoded, or its member class is not a
                served root, or its rule is no longer one the schema accepts, or it names a stored
                aggregate that is not of its member class.
            CommitTooLarge: The collection and its members are more than the mapper's ``max_roots``.
            Conflict: ``collection`` is not at ``if_version``, or a member changed, or was removed, or no
                longer meets the rule, after it was read; nothing is deleted.
            InUse: (a ``Conflict``) A member of a class the session refuses to remove is referred
                to by an aggregate outside the cascade; nothing is deleted.
            DatabaseGone: The tenant database does not exist.
        """
        await self._cascade.delete_cascade(collection, if_version, readable=readable)
