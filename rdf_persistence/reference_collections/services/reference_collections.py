"""Reference collections: what a caller may ask of one (PD-7, PD-8, PD-28).

``ReferenceCollections`` holds one ``Session`` and the caller it acts for: the members of a
collection, the collections that hold a resource, and the cascading delete. ``Collaboration`` hands
these three over to it. What a collection is lives in ``collection_shape``, the reads in
``collection_reads`` and the cascade in ``collection_cascade``.
"""

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.rp_persistence_services import MemberJoin
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.mapper import GeneratedModels, Mapper
from rdf_persistence.persistence.services.referrers import Readable
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.reference_collections.services.collection_cascade import CollectionCascade
from rdf_persistence.reference_collections.services.collection_reads import CollectionReads
from rdf_persistence.reference_collections.services.generated.rp_reference_collections_services import (
    MemberList,
)
from rdf_persistence.reference_collections.services.member_sources import MemberSources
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
        self._sources = MemberSources(
            self._reads,
            session=session,
            view=view,
            models=models,
            listings=listings,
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
        """What a listing filters by ``collection`` reads its members from: the join of the
        collection, and with ``deep`` of the collections it enters, the members unread; where a
        ``has_part`` the caller sees holds a plain literal, what ``members`` answers.

        Raises:
            As ``members``.
        """
        reads = self._reads
        reads.require_collections()
        reads.require_aggregate(collection)
        self._policy.decide(self._caller, self._access, collection, Action.READ)
        if (join := await self._sources.join(collection, deep)) is not None:
            return join
        return await self.members(collection, deep=deep)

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
