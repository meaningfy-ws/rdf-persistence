"""The plain JSON read refuses the stored parts the mapper refuses (class-hierarchy-parts DD-21).

Framing shows a part with the type it is stored with, so a part stored only as an abstract class would
read 200 and then be refused on a ``PUT`` of that body. Before a plain JSON read frames an aggregate,
``StoredParts.refuse_invalid`` asks ``PartClasses`` (the rule and the message the mapper uses) about
every owned part reachable through a slot whose range has a concrete descendant (DD-24: a schema
without such a slot reads as before).
"""

from collections.abc import Iterator

from linkml_runtime.linkml_model.meta import SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, Graph, URIRef
from rdflib.term import Node

from rdf_persistence.persistence.services.part_class import PartClasses
from rdf_persistence.schema.services.schema_structure import holds_owned_part


class StoredParts:
    """The check of the stored parts of an aggregate; it keeps one ``PartClasses``, which caches."""

    def __init__(self, view: SchemaView) -> None:
        self._view = view
        self._parts = PartClasses(view)

    def refuse_invalid(self, graph: Graph, root_class: str) -> None:
        """Walk the owned parts of the aggregate of class ``root_class`` that ``graph`` holds.

        The root is the node typed ``root_class`` that no statement of ``graph`` points at (a graph
        has no name that gives it: the tenant root's is not an aggregate graph).

        Raises:
            StoredDataInvalid: A part is typed as ``PartClasses.of`` refuses.
        """
        root_type = URIRef(self._view.get_uri(root_class, expand=True))
        pointed_at = set(graph.objects())
        pending = [
            (root_class, node)
            for node in graph.subjects(RDF.type, root_type)
            if node not in pointed_at
        ]
        seen: set[Node] = set()
        while pending:
            owner, node = pending.pop()
            if node not in seen:  # a cycle is the mapper's to name
                seen.add(node)
                pending.extend(self._parts_of(owner, node, graph))

    def _parts_of(self, owner: str, node: Node, graph: Graph) -> Iterator[tuple[str, Node]]:
        """The owned parts of ``node``, of class ``owner``, each with its class (checked when it can vary)."""
        for slot in self._view.class_induced_slots(owner):
            if holds_owned_part(self._view, slot):
                predicate = URIRef(self._view.get_uri(slot, expand=True))
                for part in graph.objects(node, predicate):
                    yield self._class_of(owner, slot, part, graph), part

    def _class_of(self, owner: str, slot: SlotDefinition, part: Node, graph: Graph) -> str:
        range_ = str(slot.range)
        if list(self._parts.members(range_).values()) == [[range_]]:
            return range_  # no concrete descendant: nothing to check (DD-24)
        return self._parts.of(owner, slot, part, graph)
