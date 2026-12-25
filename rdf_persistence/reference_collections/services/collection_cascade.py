"""The cascading delete of a reference collection and its members (PD-28).

``CollectionCascade`` resolves the members through ``CollectionReads``, checks them, and removes the
collection and its members in one transaction. ``ReferenceCollections.delete_cascade`` hands over to it.
"""

from contextlib import suppress
from functools import cached_property

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.core.domain.exceptions import (
    BadQuery,
    CommitTooLarge,
    Forbidden,
    InvalidIri,
    NotFound,
    StoredDataInvalid,
)
from rdf_persistence.persistence.services.generated.rp_persistence_services import AggregateHead
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.referrers import Readable
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.reference_collections.domain.generated.rp_collections import (
    ReferenceCollection,
)
from rdf_persistence.reference_collections.services.collection_reads import CollectionReads
from rdf_persistence.reference_collections.services.collection_shape import (
    Held,
    accepted_members,
    outside_member_class,
)
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema_roots import is_service_written, stored_file_class


class CollectionCascade:
    """The cascading delete of the reference collections of a tenant."""

    def __init__(
        self,
        reads: CollectionReads,
        *,
        session: Session,
        view: SchemaView,
        policy: AccessPolicy,
        mapper: Mapper,
        caller: VerifiedCaller,
        access: CallerAccess,
    ) -> None:
        self._reads = reads
        self._session = session
        self._view = view
        self._policy = policy
        self._mapper = mapper
        self._caller = caller
        self._access = access

    async def delete_cascade(
        self, collection: str, if_version: str, *, readable: Readable | None = None
    ) -> None:
        """Delete the collection and each of its members, in one request, all or nothing.

        The members are those the collection names and those that meet its rule and that the caller
        may read, resolved now: not deep (a member that is a collection is deleted, its own members
        stay) and not the collection itself. An aggregate that only meets the rule and that the
        caller may not read stays, unmentioned. A member removed by another writer before the cascade
        adds its removal to the request is skipped. A plain delete of the collection keeps its
        members. ``readable`` tells which referrers of a refused member the caller may see (none:
        the session's full reach).

        Raises:
            LookupError: The schema does not import the collection module.
            InvalidIri: ``collection`` is the tenant root or not an aggregate IRI the policy mints
                for the tenant.
            NotFound: The caller can see nothing of ``collection``, or it has no graph.
            Forbidden: The caller may not delete ``collection``, or a member; the message names the
                members it may read and counts the others, which the collection names.
            BadQuery: ``collection`` is not a reference collection, or a member is of a class the
                service writes; nothing is deleted.
            StoredDataInvalid: The collection cannot be decoded, or its member class is not a
                served root, or its rule is no longer one the schema accepts, or it names a stored
                aggregate that is not of its member class (the message names the collection, not
                that aggregate).
            CommitTooLarge: The collection and its members are more than the mapper's ``max_roots``;
                the message gives the limit, not the number of members.
            Conflict: ``collection`` is not at ``if_version``, or a member changed, or was removed, or no
                longer meets the rule, after it was read; nothing is deleted.
            InUse: (a ``Conflict``) A member of a class the session refuses to remove is referred
                to by an aggregate outside the cascade; the whole cascade is refused and nothing is
                deleted. The collection's own link, and links from other deleted members, do not count.
            DatabaseGone: The tenant database does not exist.
        """
        reads = self._reads
        if collection == str(self._access.tenant):
            raise InvalidIri("the tenant root is not a collection to cascade")
        reads.require_collections()
        reads.require_aggregate(collection)
        self._policy.decide(self._caller, self._access, collection, Action.DELETE)
        stored = await reads.stored_collection(collection)
        reads.require_served(collection, stored)
        found_named, found_ruled = await reads.direct(collection, stored)
        # a rule member the caller may not read is no member for it: not deleted, and no refusal that
        # would tell the rule's author that something hidden matches (PD-28)
        visible = {m for m in found_ruled - {collection} if reads.may(m, Action.READ)}
        held: Held = (found_named - {collection}, visible)
        self.require_room(held)
        self.require_deletable(held)
        heads = await self._session.heads(sorted(held[0] | held[1]))
        self.require_of_member_class(collection, stored, heads)
        self.require_not_service_written(heads)  # after the member-class check (D-7)
        nested = await self.alike_nested_versions(collection, stored, heads)
        by_rule = held[1]
        plan = reads.plan(collection, stored) if by_rule else None
        async with self._session.transaction(readable=readable) as transaction:
            # DEC-2: rely on the version each nested collection's member class was read at
            for nested_iri, nested_version in nested:
                transaction._rely_on(nested_iri, nested_version)
            await transaction.remove(collection, if_version)
            for head in heads:
                iri, version = str(head.head_iri), str(head.head_version)
                with suppress(NotFound):  # went since the heads were read: nothing left to delete
                    await transaction.remove(iri, version)
                    if plan is not None and iri in by_rule:
                        transaction._require_match(iri, plan.target, plan.conditions or [])

    @cached_property
    def service_written_classes(self) -> dict[str, str]:
        """The name of each class the service writes, by class IRI (D-3)."""
        stored_file = stored_file_class(self._view)
        return {
            self._view.get_uri(name, expand=True): name
            for name, cls in self._view.all_classes().items()
            if is_service_written(self._view, cls, stored_file=stored_file)
        }

    def require_not_service_written(self, heads: list[AggregateHead]) -> None:
        """A cascade deletes no aggregate the service writes (DEC-13, DEC-3): the first in IRI order is named."""
        for head in sorted(heads, key=lambda h: str(h.head_iri)):
            for type_iri in head.head_types or []:
                if (name := self.service_written_classes.get(str(type_iri))) is not None:
                    raise BadQuery(f"a cascade deletes no {name}: it is written by the service")

    def require_of_member_class(
        self, collection: str, stored: ReferenceCollection, heads: list[AggregateHead]
    ) -> None:
        """A stored collection is not trusted: a cascade deletes only aggregates of its member class."""
        found = [str(h.head_iri) for h in heads]
        accepted = accepted_members(self._view, type(stored).__name__, stored)
        if outside_member_class(accepted, found, heads):
            raise StoredDataInvalid(
                f"the collection {collection} names an aggregate that is not of its member class "
                f"{stored.member_class}"
            )

    async def alike_nested_versions(
        self, collection: str, stored: ReferenceCollection, heads: list[AggregateHead]
    ) -> list[tuple[str, str]]:
        """The ``(iri, version)`` of each nested collection checked alike (PD-14).

        A nesting collection's nested collections must have its member class. A nested collection
        whose graph is gone when it is read is skipped, as is any member already gone (D-10). The cascade relies on the versions returned (D-2).

        Raises:
            StoredDataInvalid: A nested collection has another member class; the text names the
                nesting collection, not the nested one.
        """
        if not stored.nests:
            return []
        own = self._view.get_uri(type(stored).__name__, expand=True)
        checked: list[tuple[str, str]] = []
        for head in heads:
            if own not in (head.head_types or []):
                continue
            iri = str(head.head_iri)
            try:
                graph, _, version = await self._session.stored_graph(iri)
            except NotFound:  # went since the heads were read: nothing to check or rely on
                continue
            if {str(c) for c in graph.objects(URIRef(iri), v.MEMBER_CLASS)} != {
                stored.member_class
            }:
                raise StoredDataInvalid(
                    f"the collection {collection} names a nested collection of another member class"
                )
            checked.append((iri, version))
        return checked

    def require_room(self, held: Held) -> None:
        """Only ``UnitOfWork.commit`` enforces the limit, so a cascade counts before it reads more, against
        the mapper's ``max_roots``, the limit every unit of work over it uses.

        The message gives the limit and not how many members there are: some of them may match the
        rule of a caller who may not read them.
        """
        limit = self._mapper.max_roots
        if len(held[0] | held[1]) + 1 > limit:
            raise CommitTooLarge(
                f"the collection and its members are more than the {limit} roots one commit holds"
            )

    def require_deletable(self, held: Held) -> None:
        """The caller may delete every member; a refusal names the refused it may read and counts the
        others, which the collection names (the rule members it may not read were left out)."""
        refused = {m for m in held[0] | held[1] if not self._reads.may(m, Action.DELETE)}
        parts = sorted(m for m in refused if self._reads.may(m, Action.READ))
        if hidden := len(refused) - len(parts):
            parts.append(f"{hidden} not readable")
        if parts:
            raise Forbidden(f"delete is not permitted on {', '.join(parts)}")
