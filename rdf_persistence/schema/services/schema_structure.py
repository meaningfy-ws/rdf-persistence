"""What a schema says about its aggregates and its declared rules, in one place (PD-22).

The face of the schema reads: the defaults of PD-11 and the view the generators see. The reads
themselves live in the parts, from the bottom up: ``schema_annotations`` (the annotations the
toolkit reads, typed by the generated ``RpAnnotation``), ``schema_slots`` (a slot's range, the
application's own modules and declared slots), ``schema_roots`` (aggregate roots, owned slots and
keys) and ``schema_families`` (a class's family, its write forms and the listable slots). Needs
only ``linkml-runtime``, so the mapper and the freshness check can use it without the ``generate``
extra.

The names only the served library reads moved to ``served_structure`` (generator-boundary D-2);
``iri_types`` and ``aggregate_keys`` are imported as ``from rdf_persistence import iri_types``.
"""

from pathlib import Path

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema import (
    PACKAGE_DIR,
    give_identifier_to_abstract_roots,
    load_schema,
    merge_slot_usage_annotations,
    prefer_application_slots,
)
from rdf_persistence.schema.services.schema_annotations import is_unlabelled
from rdf_persistence.schema.services.schema_slots import (
    is_toolkit_schema,
    own_classes,
    own_schemas,
)

LABEL = "label"


def _set_required(cls: ClassDefinition, slot: str, required: bool) -> None:
    usage = cls.slot_usage.get(slot) or SlotDefinition(name=slot)
    usage.required = required
    cls.slot_usage[slot] = usage


def apply_defaults(
    view: SchemaView, folder: Path, *, roots: tuple[Path, ...] = (PACKAGE_DIR,)
) -> None:
    """Make an unlabelled class's label optional (PD-11); a root's description stays optional (PD-1).

    Only the application's classes change; the toolkit's own schemas, those under ``roots``, are
    left as they are (PD-23). A stock generator's view resolves slot names as ``load_schema`` does
    (#278), and so does an abstract aggregate root's identifier (#303).
    """
    prefer_application_slots(view)
    give_identifier_to_abstract_roots(view)
    merge_slot_usage_annotations(view)
    if is_toolkit_schema(folder, roots=roots):
        return
    classes = own_classes(own_schemas(view, folder))
    for cls in classes:
        if is_unlabelled(cls):  # Described gives it the label slot
            _set_required(cls, LABEL, False)
    view.set_modified()


def generation_view(path: str | Path, *, roots: tuple[Path, ...] = (PACKAGE_DIR,)) -> SchemaView:
    """The schema at ``path`` as the generators see it: loaded, with the defaults of PD-11 applied."""
    view = load_schema(path)
    apply_defaults(view, Path(path).parent, roots=roots)
    return view
