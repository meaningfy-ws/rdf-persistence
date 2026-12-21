"""The most specific class: one rule for the reads, the collections route and the referrer address.

It lives here, below ``api`` and ``collaboration``, so both reach it without importing each other.

Its users, and what each decides with it:

- the routes (``family_root``): which route serves a class;
- reference collections (``router.collection_items``, ``collection_shape.collection_class``):
  which collection class a collection's head is;
- the mapper's part class (``persistence/services/part_class.py``): which class an owned part is read as;
- documents (``Documents.served_class`` and ``stored_class``; ``named_part_class`` for a write body's
  parts): which class a read or a write builds;
- referrers (``collaboration/services/referrer_naming.named``): one item per slot, under the most
  specific known type;
- the aggregate validators (``rule_registry.model_class``): the model class of a root, by
  ``is_a`` only and in the strict mode (``unrelated="none"``);
- the create refusal (``served_elsewhere``, through ``create_guard.refuse_served_elsewhere``): whether
  a body belongs to another route; every root type counts.
"""

from collections.abc import Callable, Iterable
from functools import partial
from typing import Final, Literal

from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import URIRef

from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.schema.services.schema_annotations import annotation_text
from rdf_persistence.schema.services.schema_families import extension_of, family
from rdf_persistence.schema.services.schema_roots import served_roots

_STRICT: Final = "none"


def _iri_of(view: SchemaView, cls: ClassDefinition) -> URIRef:
    return URIRef(view.get_uri(cls, expand=True))


def _family_iris(view: SchemaView, name: str) -> set[URIRef]:
    return {_iri_of(view, kin) for kin in family(view, name)}


def _extends(view: SchemaView, iris: dict[str, URIRef], name: str, other: str) -> bool:
    """Whether ``name`` is the declared extension of ``other``, a class it shares its IRI with (D-9)."""
    return iris[name] == iris[other] and extension_of(view, other) == name


def _is_leaf(
    view: SchemaView, iris: dict[str, URIRef], families: dict[str, set[URIRef]], name: str
) -> bool:
    """Whether the family of ``name`` holds no other of ``iris``, a class it is the declared extension of aside."""
    return not any(
        iris[other] in families[name] and not _extends(view, iris, name, other)
        for other in iris
        if other != name
    )


def most_specific(
    view: SchemaView,
    names: Iterable[str],
    *,
    family_iris: Callable[[str], set[URIRef]] | None = None,
    unrelated: Literal["first", "none"] = "first",
) -> str | None:
    """Of ``names``, one whose family holds none of the others; of several, the first by name; or None.

    ``unrelated`` says what several leaves give: ``"first"`` (the default) the first by name,
    ``"none"`` None (the strict mode: the caller refuses what it cannot order).

    "Descends from" is ``family`` (``is_a`` and mixins), decided by class IRI as the routes read a
    stored aggregate: two classes that share a ``class_uri`` descend from each other, so neither is
    a leaf, but for a declared extension (``rp_extends``), the leaf of the class it extends. ``family_iris`` gives the family IRIs of a class name when the caller holds them
    already; by default they are computed from ``family``.
    """

    lookup = family_iris or partial(_family_iris, view)
    iris = {name: _iri_of(view, view.get_class(name)) for name in dict.fromkeys(names)}
    families = {name: lookup(name) for name in iris}
    leaves = [name for name in iris if _is_leaf(view, iris, families, name)]
    if unrelated == _STRICT and len(leaves) > 1:
        return None
    return min(leaves, default=None)


def family_root(view: SchemaView, name: str) -> ClassDefinition | None:
    """The most specific served root whose family holds ``name``; of several unrelated, the first
    by name; or None."""
    candidates = [
        root for root in served_roots(view) if name in {kin.name for kin in family(view, root.name)}
    ]
    chosen = most_specific(view, [root.name for root in candidates])
    return None if chosen is None else view.get_class(chosen)


def served_elsewhere(
    view: SchemaView, route_cls: ClassDefinition, type_names: Iterable[str]
) -> str | None:
    """The ``rp_path`` of the first, by name, of ``type_names`` that a route other than ``route_cls``'s
    serves, or None.

    Every root type counts, not the one class a read would pick: a body typed as two classes is
    judged on each. A type with no path of its own has the route's class as its served root, and
    passes.
    """
    for name in sorted(set(type_names)):
        root = family_root(view, name)
        if root is not None and root.name != route_cls.name:
            return annotation_text(root, RpAnnotation.RP_PATH)
    return None
