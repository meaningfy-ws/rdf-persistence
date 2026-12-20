"""The create refusal of a class another route serves (D-6).

A create through the route of a class takes the class and the descendants that route serves; a
body typed as one that has a route of its own is refused there, naming that route's path.
"""

from collections.abc import Mapping

from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, Graph, URIRef
from rdflib.term import Node

from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.schema.services.schema_annotations import annotation_text
from rdf_persistence.schema.services.schema_roots import served_roots
from rdf_persistence.schema.services.specificity import served_elsewhere


def refuse_served_elsewhere(
    view: SchemaView,
    route_cls: ClassDefinition,
    graph: Graph,
    root: Node,
    class_of: Mapping[URIRef, ClassDefinition],
) -> None:
    """Refuse a create whose ``root`` has a type that a route other than ``route_cls``'s serves.

    Every root type counts, not the one class a read would pick.

    Raises:
        InvalidBody: A type of the root is served at a path of its own.
    """
    types = [
        class_of[t].name
        for t in graph.objects(root, RDF.type)
        if isinstance(t, URIRef) and t in class_of
    ]
    path = served_elsewhere(view, route_cls, types)
    if path is not None:
        raise InvalidBody(f"a {_class_at(view, path)} is created at {path}")


def _class_at(view: SchemaView, path: str) -> str:
    """The name of the class served at ``path``."""
    (served,) = [r for r in served_roots(view) if annotation_text(r, RpAnnotation.RP_PATH) == path]
    return str(served.name)
