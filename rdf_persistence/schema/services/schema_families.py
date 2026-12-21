"""The families of a class, its write forms and what a listing may filter on (PD-22).

A served class with its descendants, the classes a part may be, the dependence links, the write
set a client sends and the slots a listing filters or sorts on. Needs only ``linkml-runtime``.
"""

from collections.abc import Iterator
from pathlib import Path

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.formatutils import underscore
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import DependenceLink, RpAnnotation
from rdf_persistence.schema.services.schema_annotations import (
    annotation_text,
    flag,
    is_bookkeeping,
    is_internal,
    is_owned,
)
from rdf_persistence.schema.services.schema_roots import (
    is_service_written,
    served_roots,
    stored_file_class,
)
from rdf_persistence.schema.services.schema_slots import (
    holds_owned_part,
    own_classes,
    own_schemas,
)

WRITE_SUFFIX = "Write"
ANY_CLASS_URI = "linkml:Any"  # the class of an untyped value, as the generator reads it


def family(view: SchemaView, name: str, *, concrete: bool = False) -> list[ClassDefinition]:
    """The class ``name`` first, then its descendants by name: the family a route serves.

    Its callers are the reads, the listing, the OpenAPI, the reference collections and the
    TypeScript. ``concrete_class_names`` keeps its own ``is_a``-only rule on purpose: the generator's
    dependence checks follow the inheritance tree, not what a route serves.

    A descendant is a class derived through ``is_a`` or one that takes ``name`` (or a descendant)
    as a mixin: a class that takes a served class as a mixin is in its family, everywhere. With
    ``concrete``, the descendants that are abstract or mixins are left out; the class itself stays.
    """
    descendants = sorted(
        found for found in view.class_descendants(name, mixins=True) if found != name
    )
    kinds = [view.get_class(found) for found in descendants]
    if concrete:
        kinds = [kind for kind in kinds if not (kind.abstract or kind.mixin)]
    return [view.get_class(name), *kinds]


def extension_of(view: SchemaView, name: str) -> str:
    """The name of the class with ``rp_extends: <name>`` in the view (the first by name), else ``name`` (D-9).

    The one shared reading of a declared extension: the generator's check and shapes and the
    library's specificity rule all ask it.
    """
    return next(
        (
            found
            for found in sorted(view.all_classes())
            if annotation_text(view.get_class(found), RpAnnotation.RP_EXTENDS) == name
        ),
        name,
    )


def concrete_members(view: SchemaView, name: str) -> list[str]:
    """The classes a part ranging over ``name`` may be (D-1): the one definition of its concrete family.

    ``name`` first when it is concrete, then its concrete descendants by name (``family`` with
    ``concrete``); an abstract or mixin ``name`` is no member. It applies only to a slot that holds
    its class inline (``is_held``), never to a reference, which stays an IRI: the caller checks that.
    Callers: the Python and TypeScript generators and the OpenAPI components.
    """
    kinds = [str(kind.name) for kind in family(view, name, concrete=True)]
    own = view.get_class(name)
    return kinds[1:] if own.abstract or own.mixin else kinds


def concrete_class_names(view: SchemaView, name: str) -> list[str]:
    """The concrete classes of ``name`` and its ``is_a`` descendants, sorted by name."""
    return sorted(
        found
        for found in view.class_descendants(name, mixins=False)
        if not view.get_class(found).abstract and not view.get_class(found).mixin
    )


def own_pointer(view: SchemaView, name: str) -> str | None:
    """The slot the class itself names in ``rp_dependent_on``; None when it names none."""
    return annotation_text(view.get_class(name), RpAnnotation.RP_DEPENDENT_ON) or None


def inherited_pointer(view: SchemaView, name: str) -> str | None:
    """The slot a class's ``is_a`` ancestors name, leaving out the class itself."""
    return next(
        (
            pointer
            for ancestor in view.class_ancestors(name, mixins=False)
            if ancestor != name and (pointer := own_pointer(view, ancestor))
        ),
        None,
    )


def write_form(name: str) -> str:
    """The name of the class's write form: the body of a create or replace (D-5), the suffix's one source."""
    return f"{name}{WRITE_SUFFIX}"


def derived_slots(view: SchemaView, name: str) -> tuple[str, ...]:
    """The slots a write transformer fills for the class: its own ``rp_derived`` and its ``is_a`` ancestors', not its mixins'."""
    return tuple(
        sorted(
            {
                slot
                for ancestor in view.class_ancestors(name, mixins=False)
                for slot in (
                    annotation_text(view.get_class(ancestor), RpAnnotation.RP_DERIVED) or ""
                ).split()
            }
        )
    )


def is_held(view: SchemaView, slot: SlotDefinition) -> bool:
    """Whether the slot holds its values (owned or inlined) rather than pointing at them."""
    return is_owned(slot) or bool(view.is_inlined(slot))


def client_written_roots(view: SchemaView) -> list[ClassDefinition]:
    """The served roots a client writes: those the service does not write itself."""
    stored_file = stored_file_class(view)
    return [
        root
        for root in served_roots(view)
        if not is_service_written(view, root, stored_file=stored_file)
    ]


def held_members(view: SchemaView, slot: SlotDefinition) -> list[str]:
    """The members of the class a held slot ranges over when there are two or more (D-1); else none.

    A reference is never a union, and a slot with one member or none keeps the type it has today.
    The whole-root views of the TypeScript generator and the OpenAPI components call this.
    """
    held = slot.range in view.all_classes() and is_held(view, slot)
    if not held or view.get_class(slot.range).class_uri == ANY_CLASS_URI:
        return []
    found = concrete_members(view, str(slot.range))
    return found if len(found) > 1 else []


def held_classes(view: SchemaView, name: str) -> Iterator[str]:
    """The classes an owned or inlined slot of the class ranges over, its members too (not ``linkml:Any``)."""
    classes = view.all_classes()
    for slot in view.class_induced_slots(name):
        held = slot.range in classes and is_held(view, slot)
        if held and view.get_class(slot.range).class_uri != ANY_CLASS_URI:
            yield slot.range
            yield from held_members(view, slot)


def write_set(view: SchemaView, folder: Path) -> list[str]:
    """The classes that get a write form, sorted (D-6): what a client sends on the generic writes.

    The concrete family of each client-written served root, then every class those hold through an
    owned or inlined slot, to a fixed point; kept only when it is a class of ``folder``'s own schemas
    (a toolkit class keeps its own form). Read by the generator and the service alike.
    """
    found: set[str] = set()
    pending = [
        kind.name
        for root in client_written_roots(view)
        for kind in family(view, root.name, concrete=True)
    ]
    while pending:
        name = pending.pop()
        if name not in found:
            found.add(name)
            pending.extend(held_classes(view, name))
    own = {cls.name for cls in own_classes(own_schemas(view, folder))}
    return sorted(found & own)


def concrete_iris(view: SchemaView, name: str) -> list[str]:
    """The IRIs of the concrete classes of ``name`` and its ``is_a`` descendants, sorted."""
    return sorted(
        view.get_uri(view.get_class(found), expand=True)
        for found in concrete_class_names(view, name)
    )


def _swept_slots(view: SchemaView, cls: ClassDefinition, pointer: str) -> list[SlotDefinition]:
    """The slots of a dependent class marked ``rp_delete_with_referenced`` (the generator keeps the pointer unmarked)."""
    return [
        slot
        for slot in view.class_induced_slots(cls.name)
        if flag(slot, RpAnnotation.RP_DELETE_WITH_REFERENCED) and slot.name != pointer
    ]


def dependence_links(view: SchemaView) -> list[DependenceLink]:
    """The links of dependence of the schema: one per class that names a pointer slot (``rp_dependent_on``) and has no ``is_a`` ancestor that does.

    A subclass of an annotated class shares its pointer, so it is a part of the same link: each side
    lists the class and its concrete subclasses. The whole is what the pointer slot ranges over, read
    from the annotated class. The slots it marks ``rp_delete_with_referenced`` give ``swept_pointers``
    (their predicates) and ``swept_classes`` (what they range over). The entries are in the order of
    the part classes' IRIs.
    """
    links = [
        DependenceLink(
            part_classes=concrete_iris(view, str(cls.name)),
            pointer=view.get_uri(view.induced_slot(pointer, cls.name), expand=True),
            pointer_optional=not view.induced_slot(pointer, cls.name).required,
            whole_classes=concrete_iris(view, str(view.induced_slot(pointer, cls.name).range)),
            # None when nothing is marked: the link is then what it was before the mark existed
            swept_pointers=sorted(
                view.get_uri(slot, expand=True) for slot in _swept_slots(view, cls, pointer)
            )
            or None,
            swept_classes=sorted(
                {
                    iri
                    for slot in _swept_slots(view, cls, pointer)
                    for iri in concrete_iris(view, str(slot.range))
                }
            )
            or None,
        )
        for cls in view.all_classes().values()
        if not cls.mixin  # a mixin's annotation does not count (D-7)
        and (pointer := own_pointer(view, str(cls.name)))
        and inherited_pointer(view, str(cls.name)) is None
    ]
    return sorted(links, key=lambda link: link.part_classes)


# The query parameters a listing reserves: a slot named like one is not listable.
LIMIT, OFFSET, SORT, ABSENT = "limit", "offset", "sort", "absent"
RESERVED = frozenset({LIMIT, OFFSET, SORT, ABSENT})


def listable_slots(view: SchemaView, cls: ClassDefinition) -> dict[str, SlotDefinition]:
    """The slots of ``cls`` a listing may filter or sort on, by name.

    Not the identifier (the IRI orders by itself), not the bookkeeping and ``internal`` slots, not
    the parts the aggregate owns, and not a slot named like a paging parameter.
    """
    return {
        underscore(slot.name): slot
        for slot in view.class_induced_slots(cls.name)
        if not (
            slot.identifier
            or is_internal(slot)
            or is_bookkeeping(slot)
            or holds_owned_part(view, slot)
            or underscore(slot.name) in RESERVED
        )
    }


def family_kinds(view: SchemaView, cls: ClassDefinition) -> list[ClassDefinition]:
    """The concrete, non-mixin classes of ``cls``'s family a route of ``cls`` may carry: ``cls`` first, then by name (D-8)."""
    return [cls, *family(view, cls.name, concrete=True)[1:]]


def family_listable_slots(view: SchemaView, cls: ClassDefinition) -> dict[str, SlotDefinition]:
    """The slots a listing of ``cls`` may filter or sort on: those of ``cls`` and of its kinds (D-7).

    A name some kind induces but ``listable_slots`` excludes for it (internal, bookkeeping, an
    owned part) is left out, ``cls``'s own included: the filter would probe a value the rendering
    hides. Every other listable slot of ``cls`` itself is kept, as ``cls`` induces it, whatever
    its descendants declare about range or multiplicity (F-W1). A name only descendants have is
    kept only when every kind inducing it induces it with the same ``slot_uri``, ``range`` and
    ``multivalued`` (DEC-7: the same filter would otherwise change meaning); the slot is then the
    one the first kind by name induces. The kinds
    are ``family_kinds``: an abstract or mixin descendant is never stored, so it adds no slot. A
    class without descendants gets ``listable_slots`` as it is.
    """
    kinds = sorted(family_kinds(view, cls), key=lambda kind: kind.name)
    by_name: dict[str, list[SlotDefinition]] = {}
    hidden: set[str] = set()
    for kind in kinds:
        listable = listable_slots(view, kind)
        hidden |= {
            underscore(slot.name)
            for slot in view.class_induced_slots(kind.name)
            if underscore(slot.name) not in listable
        }
        for key, slot in listable.items():
            by_name.setdefault(key, []).append(slot)

    def shape(slot: SlotDefinition) -> tuple[str, str | None, bool]:
        return (view.get_uri(slot, expand=True), slot.range, bool(slot.multivalued))

    own = listable_slots(view, cls)
    return {
        key: own.get(key, slots[0])
        for key, slots in sorted(by_name.items())
        if key not in hidden and (key in own or len({shape(slot) for slot in slots}) == 1)
    }
