"""The guard of a collection write: member class, members, rule and nesting (PD-2, PD-4, #1034).

``CollectionGuard.check_collection`` is what ``WriteGuards.prepare`` runs once it has decoded a
collection; the walk over nesting collections is ``nesting_walk``'s.
"""

from collections.abc import Collection, Mapping, Sequence

from rdflib import Literal, URIRef

from rdf_persistence.core.domain.exceptions import BadQuery, InvalidBody, InvalidIri
from rdf_persistence.persistence.services.commit_types import types_as_left
from rdf_persistence.persistence.services.generated.rp_persistence_services import ListPlan
from rdf_persistence.persistence.services.guard_port import CommitCheck, CommitView, GuardContext
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.reference_collections.domain.generated.rp_collections import (
    ReferenceCollection,
)
from rdf_persistence.reference_collections.services.collection_check import CollectionCheck
from rdf_persistence.reference_collections.services.collection_rules import rule_plan
from rdf_persistence.reference_collections.services.collection_shape import (
    COLLECTION_MIXIN,
    accepted_members,
    members_outside_types,
)
from rdf_persistence.reference_collections.services.nesting_walk import NestingWalk
from rdf_persistence.schema.services import vocabulary as v


class CollectionGuard:
    """The checks of a collection a write adds or replaces, built once and shared by every session."""

    def __init__(self, mapper: Mapper, listings: Listings, walk: NestingWalk) -> None:
        self._mapper = mapper
        self._listings = listings
        self._walk = walk

    async def check_collection(self, check: CollectionCheck) -> None:
        collection = check.collection
        if not check.adding:
            await self.check_held_member_class(check)
        # the nested members already stored stay valid (the check above); only new ones are checked
        stored = (
            await self._walk.stored_members(check.session, check.iri, collection.member_class)
            if collection.nests and not check.adding
            else set()
        )
        types = await self.check_members(check, stored)
        try:
            plan = rule_plan(self._listings, collection)
        except BadQuery as error:
            raise InvalidBody(str(error)) from error
        # members are shown to callers who may not read the slot: no writer may rule on it, whatever
        # its roles (D-4, DD-5); the guard answers from the policy, inside the trusted block too
        self.refuse_protected_slot(check, plan)
        if collection.nests:
            await self._walk.check_no_cycle(check, types, stored)

    @staticmethod
    def refuse_protected_slot(check: CollectionCheck, plan: ListPlan) -> None:
        guard = check.session.guard
        if guard is not None and any(guard.protects(c.predicate) for c in plan.conditions or []):
            raise InvalidBody("a membership rule may not use a protected slot")

    async def check_held_member_class(self, check: CollectionCheck) -> None:
        """Refuse another member class for a collection that a nesting one of its class holds (C-1).

        The holder's member class is the stored one of ``iri``: a nested member is checked against it
        when the holder is saved, so it must not drift after. The holders are the stored ones, the
        collected ones of the transaction overlaying them (as in ``NestingWalk.skeleton``). The text
        names no holder: it may be hidden. A change of member class also relies on no holder being
        stored when the request starts (PD-12): a holder saved meanwhile makes the commit a
        ``Conflict``.
        """
        iri = check.iri
        for other in await self.holders(check.session, iri, check.name, check.context):
            if other.member_class != check.collection.member_class:
                raise InvalidBody(
                    f"the member class of {iri} cannot change while a nesting collection holds it"
                )
        stored = await check.session.root_values(iri, [v.MEMBER_CLASS])
        if {str(c) for c in stored[v.MEMBER_CLASS]} != {check.collection.member_class}:
            own = self._mapper.view.get_uri(check.name, expand=True)
            check.context.rely_on_absent(own, [(v.HAS_PART, URIRef(iri)), (v.NESTS, Literal(True))])

    async def holders(
        self, session: Session, iri: str, name: str, context: GuardContext
    ) -> list[ReferenceCollection]:
        """The nesting collections of class ``name`` that name ``iri``, as the transaction leaves them."""
        graphs = dict(await session.graphs_with(v.HAS_PART, URIRef(iri)))
        for holder, triples in context.collected.items():
            graphs[holder] = self._walk.graph_of(
                triples
            )  # the collected state replaces the stored one
        for gone in context.removed:  # a collection removed earlier holds nothing
            graphs.pop(gone, None)
        decoded = (self._walk.decoded_if_nesting(name, h, g) for h, g in graphs.items())
        return [d for d in decoded if d is not None and iri in {str(m) for m in d.has_part or []}]

    async def check_members(
        self, check: CollectionCheck, stored: set[str]
    ) -> dict[str, frozenset[str]]:
        """The classes of the members the commit leaves, once the member class and the members are checked.

        A member counts when it is stored or written by the same commit, and not when the commit
        removes it. One a later change of the commit may still write is checked at the commit
        (#1034), where the context allows it; else it is refused now. ``stored`` are the nested
        members the stored collection already holds: not checked again.
        """
        session, collection, context = check.session, check.collection, check.context
        self.require_member_class(collection)
        members = collection.has_part or []
        if outside := session.not_aggregates(members):
            raise InvalidIri(f"not aggregate IRIs of the tenant: {outside}")
        accepted = accepted_members(self._mapper.view, check.name, collection)
        types = await types_as_left(
            members, context.collected, context.removed, session.heads, context.require_present
        )
        later = self.written_later(check, members, types)
        wrong = members_outside_types(accepted, [m for m in members if m not in later], types)
        if not wrong and collection.nests:
            wrong = await self.unlike_nested(check, self._walk.nested(check, types), stored)
        if wrong:  # the commit is refused: the members it might still write are named with the rest
            raise InvalidBody(self.not_stored(collection, [*wrong, *later]))
        if members and context.defer is not None:  # a later change may write or remove a member
            context.defer(self.member_check(check, later, accepted))
        return types

    def require_member_class(self, collection: ReferenceCollection) -> None:
        """Refuse a member class that is not served, or a nesting one that is a collection."""
        try:
            self._listings.served_root(collection.member_class)
        except ValueError as error:
            raise InvalidBody(str(error)) from error
        if collection.nests and COLLECTION_MIXIN in self._mapper.view.class_ancestors(
            collection.member_class
        ):
            raise InvalidBody("nests needs a member class that is not a collection")

    @staticmethod
    def written_later(
        check: CollectionCheck, members: Sequence[str], types: Mapping[str, Collection[str]]
    ) -> list[str]:
        """The members that are no aggregate yet and that a later change of the commit may write.

        None where the context cannot defer. A collection never names itself, so an add of one that
        does names no member "written later".
        """
        context = check.context
        if context.defer is None:
            return []
        return [
            m for m in members if m not in types and m not in context.removed and m != check.iri
        ]

    @staticmethod
    def not_stored(collection: ReferenceCollection, wrong: Sequence[str]) -> str:
        return f"not stored aggregates of {collection.member_class}: {list(wrong)}"

    def member_check(
        self, check: CollectionCheck, later: Sequence[str], accepted: set[str]
    ) -> CommitCheck:
        """The check of the members the commit may write after the collection, run once it is whole (#1034).

        It asks again for ``later`` and for each member the commit writes or removes after all, in one read.
        """

        async def at_commit(view: CommitView) -> None:
            collection = check.collection
            held = collection.has_part or []
            changed = (m for m in held if m in view.removed or m in view.collected)
            asked = list(dict.fromkeys([*later, *changed]))
            left = await types_as_left(
                asked,
                view.collected,
                view.removed,
                check.session.heads,
                check.context.require_present,
            )
            wrong = members_outside_types(accepted, asked, left)
            if not wrong and collection.nests:
                own = self._mapper.view.get_uri(check.name, expand=True)
                for iri in (i for i in asked if own in left[i] and i in view.collected):
                    graph = self._walk.graph_of(view.collected[iri])
                    if (
                        self._walk.decoded(check.name, iri, graph).member_class
                        != collection.member_class
                    ):
                        wrong.append(iri)
            if wrong:
                raise InvalidBody(self.not_stored(collection, wrong))

        return at_commit

    async def unlike_nested(
        self, check: CollectionCheck, nested: Sequence[str], stored: set[str]
    ) -> list[str]:
        """The new ``nested`` members (typed with exactly the collection's class) whose member class differs.

        A member the stored collection already nests, with the same member class, is not read: its
        member class cannot have changed while it is held (``check_held_member_class``). A member
        the transaction collected is read as collected, not as stored.
        """
        wrong = []
        for iri in nested:
            if iri in stored:
                continue
            graph, version = await self._walk.collected_or_stored(check.session, iri, check.context)
            if version is not None:
                check.context.rely_on(iri, version)
            if (
                self._walk.decoded(check.name, iri, graph).member_class
                != check.collection.member_class
            ):
                wrong.append(iri)
        return wrong
