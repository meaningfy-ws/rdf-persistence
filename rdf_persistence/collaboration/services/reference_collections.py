"""Reference collections: what a collection is, and what a caller may ask of one (PD-7, PD-8, PD-28).

The helpers say what a collection is (a root typed with a class that has ``ReferenceCollection`` among
its ancestors, its member class, its rule); the write guard and the reads share them.
``ReferenceCollections`` holds one ``Session`` and the caller it acts for: the members of a
collection, the collections that hold a resource, and the cascading delete. ``Collaboration`` hands
these three over to it.
"""

from collections.abc import Collection, Iterator, Mapping, Sequence
from collections.abc import Set as AbstractSet
from contextlib import contextmanager, suppress
from functools import cached_property
from typing import cast

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.domain.generated.rp_collections import ReferenceCollection
from rdf_persistence.collaboration.services.collection_rules import rule_filters, rule_plan
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import MemberList
from rdf_persistence.collaboration.services.toolkit_writes import trusted
from rdf_persistence.core.domain.exceptions import (
    BadQuery,
    CommitTooLarge,
    Forbidden,
    InvalidIri,
    NotFound,
    StoredDataInvalid,
)
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    AggregateHead,
    ListPlan,
)
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.mapper import GeneratedModels, Mapper
from rdf_persistence.persistence.services.referrers import Readable
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema_families import family
from rdf_persistence.schema.services.schema_roots import is_service_written, stored_file_class
from rdf_persistence.schema.services.specificity import most_specific

COLLECTION_MIXIN = "ReferenceCollection"


def collection_classes(view: SchemaView) -> dict[URIRef, str]:
    """The schema name of each class with ``ReferenceCollection`` among its ancestors, by class IRI.

    Empty for a schema that does not import the collection module.
    """
    return {
        URIRef(view.get_uri(name, expand=True)): name
        for name in view.all_classes()
        if COLLECTION_MIXIN in view.class_ancestors(name)
    }


def collection_class(
    view: SchemaView, classes: dict[URIRef, str], iri: str, graph: Graph
) -> str | None:
    """The schema name of the most specific collection class ``iri`` is typed with in ``graph``, if any.

    A collection stored as a class and its parent is the class (D-16).
    """
    return most_specific(
        view,
        {
            classes[t]
            for t in graph.objects(URIRef(iri), RDF.type)
            if isinstance(t, URIRef) and t in classes
        },
    )


def member_class_iris(view: SchemaView, member_class: str) -> set[str]:
    """The IRIs of the classes whose aggregates are members of a collection of ``member_class``: it and its descendants."""
    return {view.get_uri(kind, expand=True) for kind in family(view, member_class)}


def accepted_members(
    view: SchemaView, collection_class_name: str, collection: ReferenceCollection
) -> set[str]:
    """The IRIs of the classes whose aggregates ``collection`` may name (PD-2).

    The member class and its descendants, and the collection's own class, exactly, when it nests.
    A nested member must also have the member class of ``collection``; that is checked on its graph.
    """
    accepted = member_class_iris(view, collection.member_class)
    if collection.nests:
        accepted.add(view.get_uri(collection_class_name, expand=True))
    return accepted


def outside_member_class(
    accepted: set[str], members: Sequence[str], heads: Sequence[AggregateHead]
) -> list[str]:
    """The ``members`` that are not stored aggregates of one of the ``accepted`` classes."""
    return members_outside_types(accepted, members, {str(h.head_iri): h.head_types for h in heads})


def members_outside_types(
    accepted: set[str], members: Sequence[str], types: Mapping[str, Collection[str]]
) -> list[str]:
    """The ``members`` that are not in ``types`` (IRI -> classes) or have none of the ``accepted`` classes."""
    return [m for m in members if m not in types or not accepted.intersection(types[m])]


def decode_collection(
    mapper: Mapper, models: GeneratedModels, name: str, iri: str, graph: Graph
) -> ReferenceCollection:
    """The collection of class ``name`` stored at ``iri`` in ``graph``, whose tracking is about ``graph_iri(iri)``."""
    model = models.named(name)
    return cast(ReferenceCollection, mapper.from_graph(model, iri, graph, graph_iri(iri)))


# The members of a collection: those it names, and those that only meet its rule.
Held = tuple[set[str], set[str]]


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
        self._view = view
        self._mapper = mapper
        self._models = models
        self._listings = listings
        self._policy = policy
        self._iris = iris
        self._caller = caller
        self._access = access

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
        self._require_collections()
        self._require_aggregate(collection)
        self._policy.decide(self._caller, self._access, collection, Action.READ)
        named, ruled = await self._gather(collection, deep)
        return self._listed(named, ruled)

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
        self._require_collections()
        self._require_aggregate(iri)
        self._policy.decide(self._caller, self._access, iri, Action.READ)
        rows = await self._session.referrer_rows(iri)
        named = {
            row.referrer
            for row in rows
            if row.predicate == str(v.HAS_PART)
            and URIRef(row.referrer_class) in self._collection_classes
        }
        ruled = await self._rule_holders(iri)
        return self._listed(named, ruled - named, count_ruled=True)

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
        if collection == str(self._access.tenant):
            raise InvalidIri("the tenant root is not a collection to cascade")
        self._require_collections()
        self._require_aggregate(collection)
        self._policy.decide(self._caller, self._access, collection, Action.DELETE)
        stored = await self._stored_collection(collection)
        self._require_served(collection, stored)
        found_named, found_ruled = await self._direct(collection, stored)
        # a rule member the caller may not read is no member for it: not deleted, and no refusal that
        # would tell the rule's author that something hidden matches (PD-28)
        visible = {m for m in found_ruled - {collection} if self._may(m, Action.READ)}
        held: Held = (found_named - {collection}, visible)
        self._require_room(held)
        self._require_deletable(held)
        heads = await self._session.heads(sorted(held[0] | held[1]))
        self._require_of_member_class(collection, stored, heads)
        self._require_not_service_written(heads)  # after the member-class check (D-7)
        nested = await self._alike_nested_versions(collection, stored, heads)
        by_rule = held[1]
        plan = self._plan(collection, stored) if by_rule else None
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
    def _service_written_classes(self) -> dict[str, str]:
        """The name of each class the service writes, by class IRI (D-3)."""
        stored_file = stored_file_class(self._view)
        return {
            self._view.get_uri(name, expand=True): name
            for name, cls in self._view.all_classes().items()
            if is_service_written(self._view, cls, stored_file=stored_file)
        }

    def _require_not_service_written(self, heads: list[AggregateHead]) -> None:
        """A cascade deletes no aggregate the service writes (DEC-13, DEC-3): the first in IRI order is named."""
        for head in sorted(heads, key=lambda h: str(h.head_iri)):
            for type_iri in head.head_types or []:
                if (name := self._service_written_classes.get(str(type_iri))) is not None:
                    raise BadQuery(f"a cascade deletes no {name}: it is written by the service")

    def _require_of_member_class(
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

    async def _alike_nested_versions(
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

    def _require_room(self, held: Held) -> None:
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

    def _require_deletable(self, held: Held) -> None:
        """The caller may delete every member; a refusal names the refused it may read and counts the
        others, which the collection names (the rule members it may not read were left out)."""
        refused = {m for m in held[0] | held[1] if not self._may(m, Action.DELETE)}
        parts = sorted(m for m in refused if self._may(m, Action.READ))
        if hidden := len(refused) - len(parts):
            parts.append(f"{hidden} not readable")
        if parts:
            raise Forbidden(f"delete is not permitted on {', '.join(parts)}")

    def _may(self, iri: str, action: Action) -> bool:
        return self._policy.may(self._caller, self._access, iri, action)

    def _require_aggregate(self, iri: str) -> None:
        if not self._iris.is_aggregate(self._access.tenant, iri):
            raise InvalidIri(f"{iri} is not an aggregate of the tenant")

    def _require_collections(self) -> None:
        if self._view.get_class(COLLECTION_MIXIN) is None:
            raise LookupError("the schema does not import the module rp_collections")

    def _require_served(self, iri: str, collection: ReferenceCollection) -> None:
        """A stored collection is not trusted: its member class must be a class the tenant serves."""
        with self._stored_valid(iri, ValueError):  # ``served_root`` refuses a class that is not one
            self._listings.served_root(collection.member_class)

    @cached_property
    def _collection_classes(self) -> dict[URIRef, str]:
        return collection_classes(self._view)

    def _listed(
        self, named: set[str], ruled: AbstractSet[str] = frozenset(), *, count_ruled: bool = False
    ) -> MemberList:
        """The IRIs of ``named`` and ``ruled`` the caller may read, sorted, and the number it may not.

        ``hidden_count`` counts the ``named`` it may not read; an aggregate that only meets a rule is
        dropped without being counted, unless ``count_ruled`` (a collection that holds an aggregate
        by its rule is counted when hidden). ``by_rule_iris`` is the readable ones in ``ruled`` that
        are not in ``named``, sorted, or absent when there are none."""
        every = named | ruled
        readable = {i for i in every if self._may(i, Action.READ)}
        hidden = every - readable if count_ruled else named - readable
        return MemberList(
            member_iris=sorted(readable) or None,
            hidden_count=len(hidden),
            by_rule_iris=sorted((readable & ruled) - named) or None,
        )

    async def _gather(self, root: str, deep: bool) -> Held:
        """The members of ``root``, and with ``deep`` of the collections among them, breadth first (PD-6).

        The sub-collections a nesting collection holds that the caller may read are structure: entered,
        never listed. One it may not read stays among the members, to be counted, and is not entered.
        """
        named: set[str] = set()
        ruled: set[str] = set()
        structure: set[str] = set()
        visited = {root}
        queue = [(root, await self._collection(root))]
        while queue:
            iri, collection = queue.pop(0)
            if deep:
                self._require_served(iri, collection)
            found = await self._direct(iri, collection)
            named |= found[0]
            ruled |= found[1]
            if deep:
                entered, subs = await self._descend(iri, collection, found[0] | found[1], visited)
                queue += entered
                structure |= subs
        return named - structure, ruled - named - structure

    async def _descend(
        self, iri: str, collection: ReferenceCollection, members: set[str], visited: set[str]
    ) -> tuple[list[tuple[str, ReferenceCollection]], set[str]]:
        """The collections among ``members`` to read next, and the ones of them that are structure.

        A collection of collections enters its members that are collections, which stay members; a
        nesting one enters its sub-collections, which are structure. ``visited`` grows by those entered.
        """
        if COLLECTION_MIXIN in self._view.class_ancestors(collection.member_class):
            return await self._nested(members, visited), set()
        if not collection.nests:
            return [], set()
        subs = await self._sub_collections(iri, collection, members)
        entered = [(sub, c) for sub, c in subs if sub not in visited]
        visited |= {sub for sub, _ in entered}
        return entered, {sub for sub, _ in subs}

    async def _sub_collections(
        self, iri: str, collection: ReferenceCollection, members: set[str]
    ) -> list[tuple[str, ReferenceCollection]]:
        """The members of a nesting ``collection`` that are collections of its own class, that the caller
        may read (PD-2), sorted.

        Raises:
            StoredDataInvalid: One of them has another member class than ``collection``.
        """
        own = self._view.get_uri(type(collection).__name__, expand=True)
        heads = await self._session.heads(sorted(members))
        candidates = sorted(
            str(h.head_iri)
            for h in heads
            if own in h.head_types and self._may(str(h.head_iri), Action.READ)
        )
        subs = []
        for sub in candidates:
            with suppress(NotFound, BadQuery):  # a member that is gone, or no longer a collection
                found = await self._collection(sub)
                if found.member_class != collection.member_class:
                    raise StoredDataInvalid(
                        f"the collection {sub} is nested in {iri} but has another member class "
                        f"than {collection.member_class}"
                    )
                subs.append((sub, found))
        return subs

    async def _nested(
        self, members: set[str], visited: set[str]
    ) -> list[tuple[str, ReferenceCollection]]:
        """The collections among ``members`` that the caller may read and that are not visited yet."""
        unseen = {m for m in members - visited if self._may(m, Action.READ)}
        visited |= unseen
        nested = []
        for iri in sorted(unseen):
            with suppress(NotFound, BadQuery):  # a member that is gone, or no longer a collection
                nested.append((iri, await self._collection(iri)))
        return nested

    async def _direct(self, iri: str, collection: ReferenceCollection) -> Held:
        """The members ``collection`` names, and those that only meet its rule."""
        named = set(collection.has_part or [])
        matched: set[str] = set()
        if collection.membership_rule is not None:
            equals: dict[str, list[str]] = {}
            # the generated class of the name: LookupError; ``find``: ValueError (not a root), BadQuery
            with self._stored_valid(iri, BadQuery, ValueError, LookupError):
                for f in rule_filters(collection):  # BadQuery: a stored rule with a path (D-13)
                    equals.setdefault(f.slot, []).append(f.value)
                member_class = self._models.named(collection.member_class)
                matched = set(await self._session.find(member_class, **equals))
        return named, matched - named

    async def _collection(self, iri: str) -> ReferenceCollection:
        """The collection as the caller sees it: a ``members`` read, so a slot it may not read is empty."""
        graph, _, _ = await self._session.get_graph(iri)
        return self._decoded(iri, graph)

    async def _stored_collection(self, iri: str) -> ReferenceCollection:
        """The collection as stored: the cascade must reach every member, whatever the caller may read."""
        graph, _, _ = await self._session.stored_graph(iri)
        return self._decoded(iri, graph)

    def _decoded(self, iri: str, graph: Graph) -> ReferenceCollection:
        name = collection_class(self._view, self._collection_classes, iri, graph)
        if name is None:
            raise BadQuery(f"{iri} is not a reference collection")
        with self._stored_valid(iri, ValueError):  # the generated class refuses the triples
            return decode_collection(self._mapper, self._models, name, iri, graph)

    @contextmanager
    def _stored_valid(self, iri: str, *caught: type[Exception]) -> Iterator[None]:
        """Turns what a stored collection that the schema does not accept raises into ``StoredDataInvalid``.

        Only the ``caught`` types: each step names what it documents. The message names the
        collection, and why, only if the caller may read it.
        """
        try:
            yield
        except caught as error:
            if not self._policy.may(self._caller, self._access, iri, Action.READ):
                raise StoredDataInvalid("one collection of the tenant cannot be read") from error
            raise StoredDataInvalid(f"the collection {iri} cannot be read: {error}") from error

    async def _rule_holders(self, iri: str) -> set[str]:
        """The collections whose rule ``iri`` meets, of the class ``iri`` is (exactly, as ``find``)."""
        with trusted(
            self._session, "collections-of"
        ):  # system reach: hidden holders are counted (DD-31)
            heads = await self._session.heads([iri])
            types = set(heads[0].head_types) if heads else set()
            if not types:
                return set()
            held = set()
            for root, graph in sorted((await self._session.graphs_with(v.MEMBERSHIP_RULE)).items()):
                if collection_class(self._view, self._collection_classes, root, graph) is None:
                    continue  # a stray rule triple on another aggregate is no collection
                collection = self._decoded(root, graph)
                self._require_served(root, collection)  # a class the schema no longer has: no IRI
                exact = self._view.get_uri(collection.member_class, expand=True)
                if exact in types and await self._meets(root, collection, iri):
                    held.add(root)
            return held

    async def _meets(self, iri: str, collection: ReferenceCollection, member: str) -> bool:
        """Whether ``member`` meets the rule of the collection ``iri``, by the conditions ``find`` uses.

        A rule with a condition on a slot the caller may not read (stored before the slot was protected, so the write
        refusal never ran) meets no member: naming its collection would tell the value (fine-grained-access D-4).
        """
        plan = self._plan(iri, collection)
        guard = self._session.guard
        if guard is not None and any(
            guard.refused_slot(p) is not None
            for c in plan.conditions or []
            for p in (c.predicate, *(c.via or []))
        ):
            return False
        return await self._session.matches(member, plan.target, plan.conditions or [])

    def _plan(self, iri: str, collection: ReferenceCollection) -> ListPlan:
        with self._stored_valid(iri, ValueError, BadQuery):
            return rule_plan(self._listings, collection)
