"""The member join of a collection: the walk of the collections, never of their members (listing-query-cost D-2, D-3).

``ReferenceCollections.member_source`` asks ``MemberSources`` for the join a listing query filters
by. It follows ``CollectionReads.gather``, with the judgement of ``descend``, but reads each
collection by its head and asks the store only for the members it could enter.
"""

from functools import partial

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Literal, URIRef

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ListPlan,
    ListProjection,
    MemberJoin,
    MemberSource,
)
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.mapper import GeneratedModels
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.toolkit_writes import trusted
from rdf_persistence.reference_collections.domain.generated.rp_collections import (
    ReferenceCollection,
)
from rdf_persistence.reference_collections.services.collection_reads import CollectionReads
from rdf_persistence.reference_collections.services.collection_rules import rule_filters, rule_plan
from rdf_persistence.schema.services import vocabulary as v

Heads = dict[str, tuple[URIRef, object]]  # by IRI: the graph and the sampled has_part

_PAGE_LIMIT = 200  # required by the plan; a walk pages by its own size


class MemberSources:
    """The sources a listing joins to read the members of a collection in its query."""

    def __init__(
        self,
        reads: CollectionReads,
        *,
        session: Session,
        view: SchemaView,
        models: GeneratedModels,
        listings: Listings,
    ) -> None:
        self._reads = reads
        self._session = session
        self._view = view
        self._models = models
        self._listings = listings

    async def join(self, root: str, deep: bool) -> MemberJoin | None:
        """One source per collection ``gather`` would read, and the structure it would subtract; none
        where the members must be resolved: a ``has_part`` literal the caller sees, at any depth.

        Raises:
            As ``CollectionReads.gather``, at the same point.
        """
        heads: Heads = {}
        read = partial(self._read, heads)
        sources: list[MemberSource] = []
        structure: set[str] = set()
        visited = {root}
        queue = [(root, await read(root))]
        while queue:
            iri, collection = queue.pop(0)
            if deep:
                self._reads.require_served(iri, collection)
            graph_iri, sampled = heads[iri]
            if isinstance(sampled, Literal):
                return None
            source = self._source(iri, collection, graph_iri, sampled is not None)
            sources.append(source)
            if deep and (classes := self._reads.entered_classes(collection)):
                members = await self._members_of(source, classes)
                entered, subs = await self._reads.descend(iri, collection, members, visited, read)
                queue += entered
                structure |= subs
        return MemberJoin(join_sources=sources, join_structure=sorted(structure) or None)

    async def _read(self, heads: Heads, iri: str) -> ReferenceCollection:
        """The collection ``iri`` without its members; ``heads`` keeps what its head told."""
        graph, graph_iri, _ = await self._session.head_graph(iri, sample=v.HAS_PART)
        collection = self._reads.decoded(iri, graph)  # refuses the sample as ``members`` would
        heads[iri] = graph_iri, graph.value(URIRef(iri), v.HAS_PART)  # a literal if any is held
        return collection

    def _source(
        self, iri: str, collection: ReferenceCollection, graph_iri: URIRef, names: bool
    ) -> MemberSource:
        plan = None
        if collection.membership_rule is not None:
            plan = self._checked_plan(iri, collection)
        return MemberSource(
            source_collection=iri,
            source_graph=str(graph_iri),
            source_names=names,
            rule_targets=plan.targets if plan else None,
            rule_conditions=plan.conditions if plan else None,
        )

    async def _members_of(self, source: MemberSource, classes: list[str]) -> set[str]:
        """The members of ``source``, by name or rule, that are aggregates of ``classes``: in system
        reach, as the heads of the members are read, so the caller decides in ``descend``; but no
        graph hidden from the caller meets a rule."""
        guard = self._session.guard
        plan = ListPlan(
            hidden_graphs=sorted(guard.hidden()) or None if guard else None,
            target=classes[0],
            targets=classes,
            held_join=MemberJoin(join_sources=[source]),
            projection=ListProjection.IRI,
            limit=_PAGE_LIMIT,
            offset=0,
        )
        with trusted(self._session, "member-walk"):
            return {
                str(root)
                async for page in self._session.catalogue.walk(plan)
                for root, _ in page.items
            }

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
