"""The most specific class: one rule for the reads, the collections route and the referrer address.

It lives here, below ``api`` and ``collaboration``, so both reach it without importing each other.
"""

from collections.abc import Iterable, Sequence

from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import URIRef

from rdf_persistence.schema.services.schema_structure import family, served_roots


def _iri_of(view: SchemaView, cls: ClassDefinition) -> URIRef:
    return URIRef(view.get_uri(cls, expand=True))


def most_specific(view: SchemaView, names: Iterable[str]) -> str | None:
    """Of ``names``, one whose family holds none of the others; of several, the first by name; or None.

    "Descends from" is ``family`` (``is_a`` and mixins), decided by class IRI as the routes read a
    stored aggregate: two classes that share a ``class_uri`` descend from each other, so neither is
    a leaf.
    """
    classes = [view.get_class(name) for name in dict.fromkeys(names)]
    leaves = [
        cls.name
        for cls in classes
        if not any(
            other is not cls
            and _iri_of(view, other) in {_iri_of(view, kin) for kin in family(view, cls.name)}
            for other in classes
        )
    ]
    return min(leaves, default=None)


def served_root(
    view: SchemaView, name: str, roots: Sequence[ClassDefinition] | None = None
) -> ClassDefinition | None:
    """The most specific served root (``served_roots(view)``, or ``roots``) whose family holds ``name``;
    of several unrelated, the first by name; or None."""
    candidates = [
        root
        for root in (served_roots(view) if roots is None else roots)
        if name in {kin.name for kin in family(view, root.name)}
    ]
    chosen = most_specific(view, [root.name for root in candidates])
    return None if chosen is None else view.get_class(chosen)
