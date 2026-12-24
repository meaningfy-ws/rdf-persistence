"""gen-shacl with the toolkit's bookkeeping, its reference rule and the declared rules (PD-24, PD-7).

The stock generator lacks eight things:

* the predicates the session writes (``rp:version``, ``dcterms:created``, ``dcterms:modified``,
  ``dcterms:creator``, ``dcterms:contributor``) are added to the ignored properties of closed shapes,
  so a graph that carries them still validates;
* each class gets a shape of its own, named by its native IRI, because classes may share a
  ``class_uri`` (a narrowed ``Grant``);
* a slot that refers to another aggregate (not ``owned``) is checked as an IRI only, so an
  aggregate's graph validates on its own, without the referenced aggregate in it;
* a class whose instances have an identifier is a node that must be an IRI, which no property shape can
  say, since the IRI is the subject; a class without one (a grant) may be a blank node;
* an ``internal`` slot is optional: the toolkit writes it, never the client, so a body without it must
  validate, while the generated class keeps the slot as declared (PD-24);
* ``exactly_one_of``, ``any_of`` and ``unique_keys`` are translated (``shacl_constraints``);
* a ``pattern`` must match the whole value, as the generated classes require (``re.fullmatch``): a
  ``$`` also matches before a final newline in Python and in Java, so each pattern is wrapped as
  ``^(?:pattern)`` followed by a look-ahead for any further character (``NO_MORE_INPUT``), which no
  engine reads loosely. XPath regular expressions lack the
  look-ahead; the shape consumers of the toolkit, pyshacl and Jena, are not XPath engines;
* each property shape carries the non-validating form hints of ``form_hints`` (group, read-only,
  editor, viewer; the enums ``FormEditor`` and ``FormViewer``);
* the shape of a declared extension stands in for its toolkit class's, which is dropped, so one
  closed shape targets the shared IRI (``_stand_in_for_extended``, model-extension D-8).
"""

from dataclasses import dataclass
from pathlib import Path

from linkml.generators.shaclgen import ShaclGenerator
from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import SH

from rdf_persistence.core.services.artifacts import SHAPES_FILE
from rdf_persistence.schema.services.schema import metamodel_importmap
from rdf_persistence.schema.services.schema_annotations import is_bookkeeping, is_internal, is_owned
from rdf_persistence.schema.services.schema_structure import apply_defaults
from rdf_persistence.schema.services.vocabulary import BOOKKEEPING_PREDICATES
from rdf_persistence_generation.checks.extension import declared_extensions
from rdf_persistence_generation.config import toolkit_roots
from rdf_persistence_generation.extensions.form_hints import add_form_hints
from rdf_persistence_generation.extensions.shacl_constraints import (
    constraints_graph,
    property_shapes,
    shape_uri,
)
from rdf_persistence_generation.generated.rp_generation import GeneratedFile

NO_MORE_INPUT = r"(?![\s\S])"


def whole_value(pattern: str) -> str:
    """``pattern`` rewritten to match only a whole value: anchored at both ends, a final newline refused."""
    return f"^(?:{pattern}){NO_MORE_INPUT}"


@dataclass
class RpShaclGenerator(ShaclGenerator):  # type: ignore[misc, unused-ignore]  # -- LinkML is untyped
    """gen-shacl as the module docstring describes."""

    use_class_uri_names: bool = False

    def _bookkeeping(self) -> set[URIRef]:
        """The session's predicates, by IRI: an application slot may have taken the name of one (#278)."""
        sv = self.schemaview
        in_view = {
            URIRef(sv.get_uri(slot, expand=True))
            for slot in sv.all_slots().values()
            if is_bookkeeping(slot)
        }
        if not in_view:  # a closure without the toolkit's bookkeeping slots has none to ignore
            return in_view
        return in_view | {URIRef(p) for p in BOOKKEEPING_PREDICATES}

    def _build_ignored_properties(self, g: Graph, c: ClassDefinition) -> BNode:
        node: BNode = super()._build_ignored_properties(g, c)
        if not (self.closed and not (c.mixin or c.abstract)):
            return node
        items = Collection(g, node)
        merged = sorted({*items, *self._bookkeeping()}, key=str)
        items.clear()  # type: ignore[no-untyped-call, unused-ignore]  # -- rdflib leaves it untyped
        Collection(g, node, merged)
        return node

    def _refer_by_iri(self, g: Graph) -> None:
        """Drop the class or shape check from every slot that refers to another aggregate."""
        sv = self.schemaview
        classes = sv.all_classes()
        for cls in classes.values():
            shape = shape_uri(sv, cls)
            for slot in sv.class_induced_slots(cls.name):
                if slot.range not in classes or is_owned(slot):
                    continue
                path = URIRef(sv.get_uri(slot, expand=True))
                for prop in g.objects(shape, SH.property):
                    if (prop, SH.path, path) in g:
                        g.remove((prop, SH.node, None))
                        g.remove((prop, SH["class"], None))

    def _require_iri_nodes(self, g: Graph) -> None:
        """Add ``sh:nodeKind sh:IRI`` to the shape of every class with an identifier slot.

        The identifier slot's own property shape goes (#277): its value is the node, never a
        statement, so a business slot on the same property (``dcterms:identifier``) must not be
        asked for an IRI. The stock generator numbers the properties of a class by its induced
        slots (``sh:order``), which finds the identifier's among those sharing its path.
        """
        sv = self.schemaview
        for cls in sv.all_classes().values():
            if sv.get_identifier_slot(cls.name) is None:
                continue
            shape = shape_uri(sv, cls)
            g.add((shape, SH.nodeKind, SH.IRI))
            for slot, prop in property_shapes(g, sv, cls):
                if slot.identifier:
                    g.remove((shape, SH.property, prop))
                    g.remove((prop, None, None))

    def _relax_internal_slots(self, g: Graph) -> None:
        """Drop ``sh:minCount`` from the properties of ``internal`` slots."""
        sv = self.schemaview
        for cls in sv.all_classes().values():
            shape = shape_uri(sv, cls)
            for slot in sv.class_induced_slots(cls.name):
                if not is_internal(slot):
                    continue
                path = URIRef(sv.get_uri(slot, expand=True))
                for prop in g.objects(shape, SH.property):
                    if (prop, SH.path, path) in g:
                        g.remove((prop, SH.minCount, None))

    def _match_whole_values(self, g: Graph) -> None:
        """Rewrite every ``sh:pattern`` so that it matches the whole value."""
        for shape, pattern in list(g.subject_objects(SH.pattern)):
            g.remove((shape, SH.pattern, pattern))
            g.add((shape, SH.pattern, Literal(whole_value(str(pattern)))))

    def _stand_in_for_extended(self, g: Graph) -> None:
        """Drop the node shape of each toolkit class that has a declared extension (D-8).

        The extension shares its IRI, so its shape takes the place: what pointed at the toolkit
        class's shape (``sh:node``) points at the extension's.
        """
        sv = self.schemaview
        for base, extension in declared_extensions(sv).items():
            old = shape_uri(sv, sv.get_class(base))
            new = shape_uri(sv, sv.get_class(extension))
            for subject, predicate in list(g.subject_predicates(old)):
                g.add((subject, predicate, new))
            g.remove((None, None, old))
            g -= g.cbd(old)

    def as_graph(self) -> Graph:
        g: Graph = super().as_graph()
        self._match_whole_values(g)
        self._refer_by_iri(g)
        self._require_iri_nodes(g)
        self._relax_internal_slots(g)
        add_form_hints(g, self.schemaview)
        g += constraints_graph(self.schemaview)
        self._stand_in_for_extended(g)
        return g


def render(schema_path: Path) -> list[GeneratedFile]:
    """The closed shapes of the schema and its closure, as Turtle in a canonical form."""
    generator = RpShaclGenerator(str(schema_path), importmap=metamodel_importmap())
    apply_defaults(generator.schemaview, schema_path.parent, roots=toolkit_roots())
    return [GeneratedFile(name=SHAPES_FILE, text=generator.serialize())]
