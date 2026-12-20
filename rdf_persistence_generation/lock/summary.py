"""What a target stores, as RDF sees it: the lock of a schema (PD-3)."""

from collections.abc import Iterable
from pathlib import Path

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.schema.services.schema_annotations import annotation_text
from rdf_persistence.schema.services.schema_roots import database_of, iri_type_of, root_classes
from rdf_persistence.schema.services.schema_slots import holds_owned_part
from rdf_persistence_generation.generated.rp_generation import (
    LockedClass,
    LockedEnum,
    LockedSlot,
    SchemaLock,
)


def _iri(view: SchemaView, element: ClassDefinition | SlotDefinition) -> str:
    return str(view.get_uri(element, expand=True))


def _range_of(view: SchemaView, slot: SlotDefinition) -> str:
    """The range as an IRI; an enum's name for an enum."""
    range_ = str(slot.range)
    if range_ in view.all_classes():
        return _iri(view, view.get_class(range_))
    if range_ in view.all_enums():
        return range_
    return str(view.expand_curie(str(view.get_type(range_).uri)))


def _stored_classes(view: SchemaView, folder: Path) -> list[ClassDefinition]:
    """The own roots and the classes reachable from them through owned parts, concrete ones only."""
    found: dict[str, ClassDefinition] = {}
    pending = [root.name for root in root_classes(view, folder)]
    while pending:
        name = pending.pop()
        cls = view.get_class(name)
        if name in found or cls.mixin or cls.abstract:
            continue
        found[name] = cls
        for slot in view.class_induced_slots(name):
            if holds_owned_part(view, slot):
                pending.extend(view.class_descendants(str(slot.range)))
    return list(found.values())


def _locked_slot(view: SchemaView, slot: SlotDefinition) -> LockedSlot:
    return LockedSlot(
        slot_uri=_iri(view, slot),
        range=_range_of(view, slot),
        required=bool(slot.required),
        multivalued=bool(slot.multivalued),
        inlined=holds_owned_part(view, slot),
    )


def _locked_class(view: SchemaView, cls: ClassDefinition, roots: set[str]) -> LockedClass:
    is_root = cls.name in roots
    slots = sorted(
        (_locked_slot(view, s) for s in view.class_induced_slots(cls.name)), key=_slot_key
    )
    return LockedClass(
        class_uri=_iri(view, cls),
        iri_type=iri_type_of(cls) if is_root else None,
        root_path=annotation_text(cls, RpAnnotation.RP_PATH) if is_root else None,
        root_database=database_of(view, cls).value if is_root else None,
        locked_slots=slots,
    )


def _slot_key(slot: LockedSlot) -> tuple[str, str, bool, bool, bool]:
    """Every field, so slots sharing an IRI keep one order whatever the schema's declaration order."""
    return (
        slot.slot_uri,
        slot.range,
        bool(slot.required),
        bool(slot.multivalued),
        bool(slot.inlined),
    )


def merged(classes: Iterable[LockedClass]) -> list[LockedClass]:
    """One class per IRI, with the union of the slots: stored data cannot tell classes sharing an IRI apart."""
    by_uri: dict[str, list[LockedClass]] = {}
    for cls in classes:
        by_uri.setdefault(cls.class_uri, []).append(cls)
    return [_merge_group(uri, group) for uri, group in sorted(by_uri.items())]


def _merge_group(uri: str, group: list[LockedClass]) -> LockedClass:
    def first(field: str) -> str | None:
        return next((v for c in group if (v := getattr(c, field))), None)

    slots = {_slot_key(s): s for c in group for s in c.locked_slots or []}
    return LockedClass(
        class_uri=uri,
        iri_type=first("iri_type"),
        root_path=first("root_path"),
        root_database=first("root_database"),
        locked_slots=sorted(slots.values(), key=_slot_key),
    )


def _locked_enum(view: SchemaView, name: str) -> LockedEnum:
    values = [
        str(view.expand_curie(pv.meaning)) if pv.meaning else str(pv.text)
        for pv in view.get_enum(name).permissible_values.values()
    ]
    return LockedEnum(name=name, enum_values=sorted(values))


def summarise(view: SchemaView, folder: Path) -> SchemaLock:
    """The lock of the schema: what the modules kept in ``folder`` store, sorted so it is repeatable."""
    roots = {root.name for root in root_classes(view, folder)}
    stored = _stored_classes(view, folder)
    classes = [_locked_class(view, cls, roots) for cls in stored]
    enums = {
        str(slot.range)
        for cls in stored
        for slot in view.class_induced_slots(cls.name)
        if str(slot.range) in view.all_enums()
    }
    return SchemaLock(
        schema_id=str(view.schema.id),
        schema_version=str(view.schema.version),
        locked_classes=merged(classes),
        locked_enums=[_locked_enum(view, name) for name in sorted(enums)],
    )
