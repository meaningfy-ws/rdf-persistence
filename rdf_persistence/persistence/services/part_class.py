"""The class an owned part is read as (class-hierarchy-parts D-4, DEC-3).

A part is read as the most specific of its stored ``rdf:type`` classes that are members of the
slot's range (``concrete_members``): the range when it is concrete, and its concrete descendants.
A part typed outside the members, typed only as an abstract class, or untyped over a range that has
descendants is refused: guessing a class would hide stored data that is wrong.
"""

from linkml_runtime.linkml_model.meta import SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, Graph, URIRef
from rdflib.term import Node

from rdf_persistence.core.domain.exceptions import StoredDataInvalid
from rdf_persistence.schema.services.schema_structure import concrete_members
from rdf_persistence.schema.services.specificity import most_specific


class PartClasses:
    """Which class of a range a stored part is, with the members of each range kept (as ``Mapper`` keeps slots)."""

    def __init__(self, view: SchemaView) -> None:
        self._view = view
        self._members: dict[str, dict[URIRef, list[str]]] = {}

    def members(self, range_name: str) -> dict[URIRef, list[str]]:
        """The members of ``range_name`` by class IRI (several names under one IRI: RISK-5)."""
        if range_name not in self._members:
            by_iri: dict[URIRef, list[str]] = {}
            for name in concrete_members(self._view, range_name):
                iri = URIRef(self._view.get_uri(name, expand=True))
                by_iri.setdefault(iri, []).append(name)
            self._members[range_name] = by_iri
        return self._members[range_name]

    def of(self, owner: str, slot: SlotDefinition, node: Node, graph: Graph) -> str:
        """The schema class name of the part ``node`` held by ``slot`` of the class ``owner``.

        Raises:
            StoredDataInvalid: ``node`` is typed none of the members, is untyped over a range that has
                descendants, or two members share the class IRI it is typed with.
        """
        members = self.members(str(slot.range))
        types = _stored_types(graph, node)
        held = f"{owner}.{slot.name} holds {node.n3()}"
        _refuse_twins(held, members, types)
        allowed = [name for found in members.values() for name in found]
        if chosen := most_specific(self._view, [members[t][0] for t in types if t in members]):
            return chosen
        if not types and allowed == [str(slot.range)]:
            return allowed[0]
        stored = ", ".join(t.n3() for t in types) or "nothing"
        raise StoredDataInvalid(f"{held} typed {stored}, which is none of {', '.join(allowed)}")


def _stored_types(graph: Graph, node: Node) -> list[URIRef]:
    """The ``rdf:type`` IRIs of ``node``, by text."""
    return sorted((t for t in graph.objects(node, RDF.type) if isinstance(t, URIRef)), key=str)


def _refuse_twins(held: str, members: dict[URIRef, list[str]], types: list[URIRef]) -> None:
    """RISK-5: a stored type that two members claim names no one of them."""
    for iri in (t for t in types if len(members.get(t, [])) > 1):
        raise StoredDataInvalid(
            f"{held} typed {iri.n3()}, which both {' and '.join(members[iri])} claim: "
            "give each its own class_uri"
        )
