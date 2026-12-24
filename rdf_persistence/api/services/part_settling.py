"""The settling of a parsed graph: parts named, strays refused, internal values kept (split-the-api-kit D-1).

``PartSettler`` roots a graph at the IRI of the path, gives its parts their IRIs, drops the
bookkeeping and refuses whatever is not the aggregate. It sits above ``PlainBodies``' neighbours
``DocumentClasses`` and ``DocumentScope`` and below ``Documents``.
"""

from collections.abc import Iterable, Iterator
from typing import cast

from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import RDF, BNode, Graph, Literal, URIRef
from rdflib.term import Node

from rdf_persistence.api.services.create_guard import refuse_served_elsewhere
from rdf_persistence.api.services.document_classes import DocumentClasses
from rdf_persistence.api.services.document_scope import DocumentScope
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.core.domain.sparql import FORBIDDEN_IRI_CHARS, Triple
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema_roots import iri_type_of
from rdf_persistence.schema.services.specificity import most_specific


class PartSettler:
    """A parsed graph rooted at the IRI of the path, its parts named, or the refusal."""

    def __init__(self, scope: DocumentScope, classes: DocumentClasses) -> None:
        self._scope = scope
        self._classes = classes

    def _part_iri(self, graph: Graph, node: Node, root: URIRef, tenant: str) -> URIRef:
        """A fresh IRI for the part ``node`` of ``root``, by the class its ``rdf:type`` names (PD-7a)."""
        types = list(graph.objects(node, RDF.type))
        owned = self._scope.class_of.get(types[0]) if len(types) == 1 else None  # type: ignore[call-overload]  # -- class_of is keyed by URIRef; another node finds nothing
        cls_type = iri_type_of(owned) if owned is not None else ""
        if self._scope.iris.part_needs_type() and cls_type not in self._scope.iris.owned_types:
            raise InvalidBody(
                f"a part of {root} needs a type that is an owned class: {types or 'none given'}"
            )
        return self._scope.iris.mint_part(tenant, str(root), cls_type)

    def _settle(
        self, graph: Graph, cls: ClassDefinition, iri: URIRef, creating: bool, tenant: str
    ) -> tuple[Graph, set[URIRef], set[URIRef]]:
        """``graph`` rooted at ``iri``, its parts named, without the bookkeeping, the subjects the
        body named itself (flat parts only) and the part IRIs minted now, or the refusal."""
        root = self._root(graph, iri, creating)
        self._refuse_wrong_class(graph, cls, root, creating)
        names: dict[Node, URIRef] = {}

        def named(node: Node) -> Node:
            if node == root:
                return iri
            if isinstance(node, BNode) and self._has_identifier(graph, node):
                if node not in names:
                    names[node] = self._part_iri(graph, node, iri, tenant)
                return names[node]
            return node

        settled = Graph()
        for s, p, o in graph:
            if p in v.BOOKKEEPING_PREDICATES:
                continue
            settled.add((named(s), p, named(o)))
        _refuse_bad_iris(settled)
        minted = set(names.values())
        claimed = self._named_subjects(settled, iri, minted)
        reached = self._refuse_strays(settled, iri, cls)
        self._refuse_foreign_slots(settled, reached)
        return settled, claimed, minted

    def _refuse_wrong_class(
        self, graph: Graph, cls: ClassDefinition, root: Node, creating: bool
    ) -> None:
        """Raise unless ``root`` is of the class the route accepts: any of ``cls``'s family on a create, ``cls`` alone on a replace."""
        # a create may name any class of the route's family (D-4); a replace keeps the route's own
        accepted = self._scope.family[cls.name] if creating else {self._classes._iri_of(cls)}
        if not any((root, RDF.type, accepted_type) in graph for accepted_type in accepted):
            raise InvalidBody(f"the body must be a {cls.name}")
        if creating:
            refuse_served_elsewhere(self._scope.view, cls, graph, root, self._scope.class_of)
        if not creating and any(
            (root, RDF.type, other) in graph for other in self._scope.family[cls.name] - accepted
        ):
            raise InvalidBody(f"the body must be a {cls.name}")

    def _named_subjects(self, graph: Graph, iri: URIRef, minted: set[URIRef]) -> set[URIRef]:
        """The subjects the body named itself when parts sit beside their root (none when nested); the
        root's graph IRI is never a part, and a nested part must be inside the root (PD-7, PD-12d)."""
        subjects = {s for s in graph.subjects() if isinstance(s, URIRef)}
        if graph_iri(iri) in subjects:
            raise InvalidBody(f"{graph_iri(iri)} is the aggregate's graph and cannot be a part")
        if not self._scope.iris.nested_parts:
            return subjects - {iri, *minted}
        outside = [s for s in subjects if not _inside(iri, s)]
        if outside:
            raise InvalidBody(f"{outside[0]} is not inside the aggregate {iri}")
        return set()

    def _refuse_strays(
        self, graph: Graph, root: URIRef, cls: ClassDefinition
    ) -> dict[Node, frozenset[Node]]:
        """Only the root and the parts reached from it through owned-part slots, each of the slot's
        class, may be described; answers the reached nodes with their types."""
        reached = self._reached(graph, root, cls)
        stray = next((s for s in graph.subjects() if s not in reached), None)
        if stray is not None:
            raise InvalidBody(f"{stray} is not part of the aggregate {root}")
        return reached

    def _reached(
        self, graph: Graph, root: URIRef, cls: ClassDefinition
    ) -> dict[Node, frozenset[Node]]:
        seen: set[Node] = {root}
        reached: dict[Node, frozenset[Node]] = {}
        pending: list[tuple[Node, set[URIRef]]] = [(root, self._scope.family[cls.name])]
        while pending:
            node, classes = pending.pop()
            types = frozenset(graph.objects(node, RDF.type))
            if not types or not types <= classes:
                raise InvalidBody(
                    f"{node} is not part of the aggregate {root}: it has the wrong type"
                )
            reached[node] = types
            for part, part_classes in self._owned_parts(graph, node):
                if part not in seen:
                    seen.add(part)
                    pending.append((part, part_classes))
        return reached

    def _refuse_foreign_slots(self, graph: Graph, reached: dict[Node, frozenset[Node]]) -> None:
        """Raise when a reached node carries a predicate that is no induced slot of its own class (#785).

        A closed shape ignores the properties of the class's ``is_a`` children and the mapper reads a
        node through its class's slots only, so such a predicate would be stored and lost on read.
        Every type is a class of the schema: ``_reached`` refused any other. A plain JSON body met the
        same rule in its walk already; a JSON-LD body meets it here.
        """
        for node, types in reached.items():
            name = self._own_class(types)
            foreign = set(graph.predicates(node)) - self._scope.slot_iris[name] - {RDF.type}
            if foreign:
                predicate = min(foreign, key=str)
                key = self._scope.slot_keys.get(predicate, str(predicate)[:100])
                raise InvalidBody(f"a {name} has no field {key!r}")

    def _own_class(self, types: frozenset[Node]) -> str:
        """The name of the class a node of ``types`` is read as: the most specific of them."""
        names = [self._scope.class_of[t].name for t in types]  # type: ignore[index]  # -- _reached refused any type that is no schema class IRI
        if len(names) == 1:
            return str(names[0])
        return str(
            most_specific(self._scope.view, names, family_iris=self._scope.family.__getitem__)
        )

    def _owned_parts(self, graph: Graph, node: Node) -> Iterator[tuple[Node, set[URIRef]]]:
        """The nodes ``node`` holds through owned-part slots, with the classes each slot takes."""
        for predicate, part in graph.predicate_objects(node):
            if predicate in self._scope.parts and not isinstance(part, Literal):
                yield part, self._scope.parts[predicate]

    def internal_values(self, stored: Graph, replacement: Iterable[Triple]) -> list[Triple]:
        """The statements of ``stored`` that give an ``internal`` slot a value, of the nodes ``replacement`` still describes.

        No body can set an internal slot, so a replacement is made without them; adding these keeps
        what the service stored for the root and the parts that persist, which a replace must not erase.
        """
        nodes = {subject for subject, _, _ in replacement}
        kept = [(s, p, o) for s, p, o in stored if p in self._scope.internal and s in nodes]
        # a stored graph holds only URIs, literals and blank nodes; rdflib types its terms as Node
        return cast(list[Triple], kept)

    @staticmethod
    def _root(graph: Graph, iri: URIRef, creating: bool) -> Node:
        contained = set(graph.objects())
        roots = [s for s in set(graph.subjects()) if s not in contained]
        if len(roots) != 1:
            raise InvalidBody(
                f"the body must describe one node that holds the others, found {len(roots)}"
            )
        root = roots[0]
        if isinstance(root, BNode):
            return root
        if creating:
            raise InvalidBody(f"the service assigns the IRI of a new object; the body names {root}")
        if root != iri:
            raise InvalidBody(f"the id {root} differs from the path {iri}")
        return root

    def _has_identifier(self, graph: Graph, node: Node) -> bool:
        """True when a typed blank node is an instance of a class with an identifier slot."""
        return any(
            (cls := self._scope.class_of.get(t)) is not None
            and self._scope.view.get_identifier_slot(cls.name) is not None
            for t in graph.objects(node, RDF.type)
            if isinstance(t, URIRef)
        )


def _refuse_bad_iris(graph: Graph) -> None:
    """Raise unless every IRI of ``graph`` is one SPARQL can carry: the store would refuse it later."""
    for term in {t for triple in graph for t in triple if isinstance(t, URIRef)}:
        if FORBIDDEN_IRI_CHARS.search(term):
            raise InvalidBody(f"{str(term)[:100]!r} is not a valid IRI")


def _inside(root: URIRef, iri: URIRef) -> bool:
    return iri == root or str(iri).startswith(f"{root}/")
