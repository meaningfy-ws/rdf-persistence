"""The walk over nesting collections: decode them, build their skeleton, find a cycle (PD-4).

``NestingWalk`` reads the collections a write may nest in one another; ``CollectionGuard`` asks it,
and the write guard decodes the triples of a collection through it.
"""

import collections
from collections.abc import Collection, Iterable, Mapping

from rdflib import Graph, Literal, URIRef

from rdf_persistence.core.domain.exceptions import InvalidBody, StoredDataInvalid
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.guard_port import GuardContext
from rdf_persistence.persistence.services.mapper import GeneratedModels, Mapper
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.reference_collections.domain.generated.rp_collections import (
    ReferenceCollection,
)
from rdf_persistence.reference_collections.services.collection_check import (
    CollectionCheck,
    exact_heads,
)
from rdf_persistence.reference_collections.services.collection_shape import (
    collection_class,
    decode_collection,
)
from rdf_persistence.schema.services import vocabulary as v


def walk_from(
    root: str, new: Iterable[str], skeleton: Mapping[str, Collection[str]]
) -> tuple[frozenset[str], tuple[str, int] | None]:
    """Follow ``skeleton`` (``{collection: members}``) from each of the ``new`` members of ``root``.

    One multi-source breadth first walk, iterative, so the depth of a tree costs nothing: the first
    time ``root`` is met is on a shortest way back from any new member. A node not in ``skeleton``
    is reached and not entered. Returns ``(reached, cycle)``: ``reached`` is every node the walk
    reached (never ``root``); ``cycle`` is ``None``, or ``(closing, between)`` when ``root`` was
    reached: the new member that way starts from and the number of other collections on the way.
    """
    reached: set[str] = set()
    queue = collections.deque((member, member, 0) for member in new)  # (node, origin, depth)
    while queue:
        node, origin, depth = queue.popleft()
        if node == root:
            return frozenset(reached), (origin, max(depth - 1, 0))
        if node in reached:
            continue
        reached.add(node)
        queue.extend((member, origin, depth + 1) for member in skeleton.get(node, ()))
    return frozenset(reached), None


class NestingWalk:
    """The reads of nesting collections of one schema, built once and shared by every session."""

    def __init__(
        self, mapper: Mapper, models: GeneratedModels, collections: dict[URIRef, str]
    ) -> None:
        self._mapper = mapper
        self._models = models
        self._collections = collections

    @staticmethod
    def graph_of(triples: Iterable[Triple]) -> Graph:
        graph = Graph()
        for triple in triples:
            graph.add(triple)
        return graph

    def decoded(self, name: str, iri: str, graph: Graph) -> ReferenceCollection:
        try:
            return decode_collection(self._mapper, self._models, name, iri, graph)
        except (ValueError, StoredDataInvalid) as error:
            # the generated class (or the mapper) refuses the triples; its text names internals
            raise InvalidBody(f"the triples of {iri} are not those of a {name}") from error

    def decoded_of_class(self, name: str, iri: str, graph: Graph) -> ReferenceCollection | None:
        """``iri`` decoded when it is a collection of class ``name``: else none.

        A graph that does not decode is none: it is another collection's corruption, which neither
        blocks this save nor is named by it.
        """
        if collection_class(self._mapper.view, self._collections, iri, graph) != name:
            return None
        try:
            return decode_collection(self._mapper, self._models, name, iri, graph)
        except (ValueError, StoredDataInvalid):
            return None

    def decoded_if_nesting(self, name: str, iri: str, graph: Graph) -> ReferenceCollection | None:
        """``iri`` decoded when it is a collection of class ``name`` that nests: else none."""
        other = self.decoded_of_class(name, iri, graph)
        return other if other is not None and other.nests else None

    def nested(self, check: CollectionCheck, types: Mapping[str, Collection[str]]) -> list[str]:
        """The members typed with exactly the collection's own class, in IRI order."""
        own = self._mapper.view.get_uri(check.name, expand=True)
        return sorted(iri for iri, classes in types.items() if own in classes)

    async def check_no_cycle(
        self, check: CollectionCheck, types: Mapping[str, Collection[str]], stored: set[str]
    ) -> None:
        """Refuse a nested member that leads back to the collection, and rely on what was walked (PD-4)."""
        iri, context = check.iri, check.context
        own = self._mapper.view.get_uri(check.name, expand=True)
        nested = set(self.nested(check, types))
        if not (new := sorted(nested - stored)):
            return  # nothing nested is added: no walk, no guard
        skeleton = await self.skeleton(check.session, check.name, check.collection, context)
        walked, cycle = walk_from(
            iri, new, {each: members for each, (_, members) in skeleton.items()}
        )
        if cycle is not None:
            closing, between = cycle
            raise InvalidBody(
                f"saving {iri} would make a cycle: {iri} → {closing} → ({between} more) → {iri}"
            )
        reached = sorted(walked - set(context.collected))  # a collected one has its own guard
        await self.rely_on_walked(check.session, own, reached, skeleton, context)

    @staticmethod
    async def rely_on_walked(
        session: Session,
        own: str,
        reached: list[str],
        skeleton: dict[str, tuple[str | None, list[str]]],
        context: GuardContext,
    ) -> None:
        """Guard the versions of the collections a walk reached, and of the leaves that may become one."""
        for each in (i for i in reached if i in skeleton):
            context.rely_on(each, str(skeleton[each][0]))
        leaves = [i for i in reached if i not in skeleton]
        # a leaf (nests false) may be turned into a nesting collection meanwhile: guard it too
        for head in exact_heads(own, await session.heads(leaves)):
            context.rely_on(str(head.head_iri), str(head.head_version))

    @staticmethod
    async def stored_members(session: Session, iri: str, member_class: str) -> set[str]:
        """The members the stored collection already holds as nested ones: none if it does not nest.

        A stored leaf (nests false) holds no nested member, whatever it names, so every nested member
        of a leaf turned nesting is new and walked. So is each one when the member class changes: the
        stored ones were checked against the old class.
        """
        values = await session.root_values(iri, [v.HAS_PART, v.NESTS, v.MEMBER_CLASS])
        nests = Literal(True) in {Literal(n) for n in values[v.NESTS]}
        if not nests or {str(c) for c in values[v.MEMBER_CLASS]} != {member_class}:
            return set()
        return {str(m) for m in values[v.HAS_PART]}

    async def skeleton(
        self, session: Session, name: str, collection: ReferenceCollection, context: GuardContext
    ) -> dict[str, tuple[str | None, list[str]]]:
        """``{collection: (version, members)}`` of the tenant's nesting collections like ``collection``.

        The collections the transaction collected before overlay the stored ones; they have no version.
        """
        skeleton: dict[str, tuple[str | None, list[str]]] = {}
        for iri, graph in (await session.graphs_with(v.NESTS, Literal(True))).items():
            members = self.members_if_alike(name, collection, iri, graph)
            if members is not None:
                skeleton[iri] = (str(graph.value(graph_iri(iri), v.VERSION)), members)
        for iri, triples in context.collected.items():
            members = self.members_if_alike(name, collection, iri, self.graph_of(triples))
            if members is None:
                skeleton.pop(iri, None)
            else:
                skeleton[iri] = (None, members)
        for gone in context.removed:  # a collection removed earlier is no way back
            skeleton.pop(gone, None)
        return skeleton

    def members_if_alike(
        self, name: str, collection: ReferenceCollection, iri: str, graph: Graph
    ) -> list[str] | None:
        """The members of ``iri`` when it nests and is of ``collection``'s class and member class.

        A graph that does not decode is none (see ``decoded_of_class``).
        """
        other = self.decoded_if_nesting(name, iri, graph)
        if other is None or other.member_class != collection.member_class:
            return None
        return [str(m) for m in other.has_part or []]

    async def collected_or_stored(
        self, session: Session, iri: str, context: GuardContext
    ) -> tuple[Graph, str | None]:
        """The graph of ``iri`` as the transaction collected it (no version), else as stored with its version."""
        if iri in context.collected:
            return self.graph_of(context.collected[iri]), None
        graph, _, version = await session.get_graph(iri)
        return graph, version
