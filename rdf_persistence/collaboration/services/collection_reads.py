"""The reads of reference collections: their members and the collections that hold a resource (PD-7, PD-8, PD-28).

``CollectionReads`` holds one ``Session`` and the caller it acts for. ``ReferenceCollections`` asks
it for the members and the holders; ``CollectionCascade`` asks it for what a cascading delete reads.
What a collection is lives in ``collection_shape``.
"""

from collections.abc import Callable, Coroutine, Iterator
from collections.abc import Set as AbstractSet
from contextlib import contextmanager, suppress
from functools import cached_property

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.domain.generated.rp_collections import ReferenceCollection
from rdf_persistence.collaboration.services.collection_rules import rule_filters, rule_plan
from rdf_persistence.collaboration.services.collection_shape import (
    COLLECTION_MIXIN,
    Held,
    collection_class,
    collection_classes,
    decode_collection,
)
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import MemberList
from rdf_persistence.collaboration.services.toolkit_writes import trusted
from rdf_persistence.core.domain.exceptions import (
    BadQuery,
    InvalidIri,
    NotFound,
    StoredDataInvalid,
)
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.rp_persistence_services import ListPlan
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.mapper import GeneratedModels, Mapper
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services import vocabulary as v

Read = Callable[[str], Coroutine[None, None, ReferenceCollection]]  # reads a collection by IRI


class CollectionReads:
    """What a caller may read of the reference collections of a tenant."""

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

    def may(self, iri: str, action: Action) -> bool:
        return self._policy.may(self._caller, self._access, iri, action)

    def require_aggregate(self, iri: str) -> None:
        if not self._iris.is_aggregate(self._access.tenant, iri):
            raise InvalidIri(f"{iri} is not an aggregate of the tenant")

    def require_collections(self) -> None:
        if self._view.get_class(COLLECTION_MIXIN) is None:
            raise LookupError("the schema does not import the module rp_collections")

    def require_served(self, iri: str, collection: ReferenceCollection) -> None:
        """A stored collection is not trusted: its member class must be a class the tenant serves."""
        with self.stored_valid(iri, ValueError):  # ``served_root`` refuses a class that is not one
            self._listings.served_root(collection.member_class)

    @cached_property
    def collection_classes(self) -> dict[URIRef, str]:
        return collection_classes(self._view)

    def listed(
        self, named: set[str], ruled: AbstractSet[str] = frozenset(), *, count_ruled: bool = False
    ) -> MemberList:
        """The IRIs of ``named`` and ``ruled`` the caller may read, sorted, and the number it may not.

        ``hidden_count`` counts the ``named`` it may not read; an aggregate that only meets a rule is
        dropped without being counted, unless ``count_ruled`` (a collection that holds an aggregate
        by its rule is counted when hidden). ``by_rule_iris`` is the readable ones in ``ruled`` that
        are not in ``named``, sorted, or absent when there are none."""
        every = named | ruled
        readable = {i for i in every if self.may(i, Action.READ)}
        hidden = every - readable if count_ruled else named - readable
        return MemberList(
            member_iris=sorted(readable) or None,
            hidden_count=len(hidden),
            by_rule_iris=sorted((readable & ruled) - named) or None,
        )

    async def gather(self, root: str, deep: bool) -> Held:
        """The members of ``root``, and with ``deep`` of the collections among them, breadth first (PD-6).

        The sub-collections a nesting collection holds that the caller may read are structure: entered,
        never listed. One it may not read stays among the members, to be counted, and is not entered.
        """
        named: set[str] = set()
        ruled: set[str] = set()
        structure: set[str] = set()
        visited = {root}
        queue = [(root, await self.collection(root))]
        while queue:
            iri, collection = queue.pop(0)
            if deep:
                self.require_served(iri, collection)
            found = await self.direct(iri, collection)
            named |= found[0]
            ruled |= found[1]
            if deep:
                members = found[0] | found[1]
                if collection.nests and not self._of_collections(collection):
                    members = await self.of_own_class(collection, members)
                entered, subs = await self.descend(
                    iri, collection, members, visited, self.collection
                )
                queue += entered
                structure |= subs
        return named - structure, ruled - named - structure

    def entered_classes(self, collection: ReferenceCollection) -> list[str] | None:
        """The classes whose aggregates ``descend`` enters from among the members, none entering none."""
        if self._of_collections(collection):
            return sorted(map(str, self.collection_classes))
        return [self._own_class(collection)] if collection.nests else None

    def _of_collections(self, collection: ReferenceCollection) -> bool:
        return COLLECTION_MIXIN in self._view.class_ancestors(collection.member_class)

    def _own_class(self, collection: ReferenceCollection) -> str:
        return str(self._view.get_uri(type(collection).__name__, expand=True))

    async def of_own_class(self, collection: ReferenceCollection, members: set[str]) -> set[str]:
        """The ``members`` that are registered aggregates of the class of ``collection``."""
        own = self._own_class(collection)
        heads = await self._session.heads(sorted(members))
        return {str(h.head_iri) for h in heads if own in h.head_types}

    async def descend(
        self,
        iri: str,
        collection: ReferenceCollection,
        members: set[str],
        visited: set[str],
        read: Read,
    ) -> tuple[list[tuple[str, ReferenceCollection]], set[str]]:
        """The collections among ``members`` to read next, and the ones of them that are structure.

        A collection of collections enters its members that are collections, which stay members; a
        nesting one enters its sub-collections, which are structure. ``members`` of a nesting one are
        of its own class. ``visited`` grows by those entered; ``read`` reads a collection.
        """
        if self._of_collections(collection):
            return await self.nested(members, visited, read), set()
        if not collection.nests:
            return [], set()
        subs = await self.sub_collections(iri, collection, members, read)
        entered = [(sub, c) for sub, c in subs if sub not in visited]
        visited |= {sub for sub, _ in entered}
        return entered, {sub for sub, _ in subs}

    async def sub_collections(
        self, iri: str, collection: ReferenceCollection, members: set[str], read: Read
    ) -> list[tuple[str, ReferenceCollection]]:
        """The ``members`` of a nesting ``collection``, of its own class, that the caller may read
        (PD-2), sorted, each read by ``read``.

        Raises:
            StoredDataInvalid: One of them has another member class than ``collection``.
        """
        subs = []
        for sub in sorted(m for m in members if self.may(m, Action.READ)):
            with suppress(NotFound, BadQuery):  # a member that is gone, or no longer a collection
                found = await read(sub)
                if found.member_class != collection.member_class:
                    raise StoredDataInvalid(
                        f"the collection {sub} is nested in {iri} but has another member class "
                        f"than {collection.member_class}"
                    )
                subs.append((sub, found))
        return subs

    async def nested(
        self, members: set[str], visited: set[str], read: Read
    ) -> list[tuple[str, ReferenceCollection]]:
        """The collections among ``members`` that the caller may read and that are not visited yet."""
        unseen = {m for m in members - visited if self.may(m, Action.READ)}
        visited |= unseen
        nested = []
        for iri in sorted(unseen):
            with suppress(NotFound, BadQuery):  # a member that is gone, or no longer a collection
                nested.append((iri, await read(iri)))
        return nested

    async def direct(self, iri: str, collection: ReferenceCollection) -> Held:
        """The members ``collection`` names, and those that only meet its rule."""
        named = set(collection.has_part or [])
        matched: set[str] = set()
        if collection.membership_rule is not None:
            equals: dict[str, list[str]] = {}
            # the generated class of the name: LookupError; ``find``: ValueError (not a root), BadQuery
            with self.stored_valid(iri, BadQuery, ValueError, LookupError):
                for f in rule_filters(collection):  # BadQuery: a stored rule with a path (D-13)
                    equals.setdefault(f.slot, []).append(f.value)
                member_class = self._models.named(collection.member_class)
                matched = set(await self._session.find(member_class, **equals))
        return named, matched - named

    async def collection(self, iri: str) -> ReferenceCollection:
        """The collection as the caller sees it: a ``members`` read, so a slot it may not read is empty."""
        graph, _, _ = await self._session.get_graph(iri)
        return self.decoded(iri, graph)

    async def stored_collection(self, iri: str) -> ReferenceCollection:
        """The collection as stored: the cascade must reach every member, whatever the caller may read."""
        graph, _, _ = await self._session.stored_graph(iri)
        return self.decoded(iri, graph)

    def decoded(self, iri: str, graph: Graph) -> ReferenceCollection:
        name = collection_class(self._view, self.collection_classes, iri, graph)
        if name is None:
            raise BadQuery(f"{iri} is not a reference collection")
        with self.stored_valid(iri, ValueError):  # the generated class refuses the triples
            return decode_collection(self._mapper, self._models, name, iri, graph)

    @contextmanager
    def stored_valid(self, iri: str, *caught: type[Exception]) -> Iterator[None]:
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

    async def rule_holders(self, iri: str) -> set[str]:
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
                if collection_class(self._view, self.collection_classes, root, graph) is None:
                    continue  # a stray rule triple on another aggregate is no collection
                collection = self.decoded(root, graph)
                self.require_served(root, collection)  # a class the schema no longer has: no IRI
                exact = self._view.get_uri(collection.member_class, expand=True)
                if exact in types and await self.meets(root, collection, iri):
                    held.add(root)
            return held

    async def meets(self, iri: str, collection: ReferenceCollection, member: str) -> bool:
        """Whether ``member`` meets the rule of the collection ``iri``, by the conditions ``find`` uses.

        A rule with a condition on a slot the caller may not read (stored before the slot was protected, so the write
        refusal never ran) meets no member: naming its collection would tell the value (fine-grained-access D-4).
        """
        plan = self.plan(iri, collection)
        guard = self._session.guard
        if guard is not None and any(
            guard.refused_slot(p) is not None
            for c in plan.conditions or []
            for p in (c.predicate, *(c.via or []))
        ):
            return False
        return await self._session.matches(member, plan.target, plan.conditions or [])

    def plan(self, iri: str, collection: ReferenceCollection) -> ListPlan:
        with self.stored_valid(iri, ValueError, BadQuery):
            return rule_plan(self._listings, collection)
