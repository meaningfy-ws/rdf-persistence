"""The schema's names for the rows of a reverse-reference read (PD-8).

The session returns referrers as IRIs; the schema names their class and slot. These functions take
the schema view they read from, so ``Collaboration`` and the removal guard name rows alike.
"""

from collections.abc import Iterable

from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.collaboration.services.generated.rp_collaboration_services import Referrer
from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import ReferrerRow
from rdf_persistence.schema.services.schema_annotations import annotation_text
from rdf_persistence.schema.services.specificity import family_root, most_specific


def classes_by_iri(view: SchemaView) -> dict[str, str]:
    """The name of each class of the schema, by its expanded IRI."""
    return {view.get_uri(c, expand=True): name for name, c in view.all_classes().items()}


def located(view: SchemaView, iris: Iris, class_name: str, iri: str) -> tuple[str, str] | None:
    """``(rp_path, id)``, the address a referrer is served at, or ``None`` when it has none.

    The path is the ``rp_path`` of the most specific served root that holds ``class_name`` (itself when
    it is one; a class with no path of its own takes its nearest served ancestor's); the id is the one
    ``iri`` ends in as an aggregate IRI. When either is missing, there is no address, so neither is given.
    """
    root = family_root(view, class_name)
    path = None if root is None else annotation_text(root, RpAnnotation.RP_PATH)
    found = iris.aggregate_id_of(iri)
    return None if path is None or found is None else (path, found)


def referrer_item(
    iri: str, class_name: str, slot: str, address: tuple[str, str] | None
) -> Referrer:
    """The ``Referrer`` of one row; ``address`` (from ``located``) sets both of its location fields, or neither."""
    path, found = address or (None, None)
    return Referrer(
        referrer=iri,
        referrer_class=class_name,
        referrer_slot=slot,
        referrer_rp_path=path,
        referrer_id=found,
    )


def named(view: SchemaView, rows: Iterable[ReferrerRow]) -> set[tuple[str, str, str]]:
    """``(referrer, class name, slot name)`` of each link; an IRI the schema does not know stays as it is.

    A referrer with a type the schema knows is not also listed under the types it does not. The links
    of one referrer by one predicate from one subject class are one item, under the most specific of
    the referrer's known types (D-9).
    """
    rows = list(rows)
    classes = classes_by_iri(view)
    known: dict[str, list[str]] = {}
    for row in rows:
        if row.referrer_class in classes:
            known.setdefault(row.referrer, []).append(classes[row.referrer_class])
    items: set[tuple[str, str, str]] = set()
    for row in rows:
        names = known.get(row.referrer)
        own = None if names is None else most_specific(view, names) or min(names)
        class_name = own or row.referrer_class
        subject = classes.get(row.subject_class) if row.subject_class else own
        items.add((row.referrer, class_name, slot_name(view, subject, row.predicate)))
    return items


def slot_name(view: SchemaView, class_name: str | None, predicate: str) -> str:
    """The slot of ``class_name`` whose ``slot_uri`` is ``predicate``, or ``predicate`` itself.

    The identifier slot is the node's IRI, never a statement, so it never names one (#277).
    """
    slots = view.class_induced_slots(class_name) if class_name else []
    return next(
        (s.name for s in slots if not s.identifier and view.get_uri(s, expand=True) == predicate),
        predicate,
    )
