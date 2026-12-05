"""What a schema says about its aggregates and its declared rules, in one place (PD-22).

The annotations the toolkit reads (typed by the generated ``RpAnnotation``), the application's own
modules, aggregate roots, owned and internal slots, the defaults of PD-11, and the two rules the
generated classes and the generated shapes both enforce: the presence alternatives of a class
(``exactly_one_of``, ``any_of``) and the keyed slots (``unique_keys``). Needs only ``linkml-runtime``,
so the mapper and the freshness check can use it without the ``generate`` extra.

The names only the served library reads moved to ``served_structure`` (generator-boundary D-2). This
module never imports it at its top; the module ``__getattr__`` at the end returns ``iri_types`` and
``aggregate_keys`` from it, with a ``DeprecationWarning``, because the user docs named them as deep
imports. That shim goes in the next minor release.
"""

import keyword
import re
import warnings
from collections.abc import Callable, Iterator
from enum import Enum
from pathlib import Path
from typing import Any

from linkml_runtime.linkml_model.meta import (
    ClassDefinition,
    SchemaDefinition,
    SlotDefinition,
    UniqueKey,
)
from linkml_runtime.utils.formatutils import underscore
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, RDFS, SKOS, XSD, URIRef

from rdf_persistence.core.domain.generated.rp_core import (
    DatabaseKind,
    DependenceLink,
    GraphKind,
    OnReferencedDelete,
    RpAnnotation,
    WritesKind,
)
from rdf_persistence.schema.services.schema import (
    AGGREGATE_ROOT as AGGREGATE_ROOT,  # re-exported: the checks import it from here
)
from rdf_persistence.schema.services.schema import (
    PACKAGE_DIR,
    give_identifier_to_abstract_roots,
    load_schema,
    merge_slot_usage_annotations,
    prefer_application_slots,
)

ACTIVITY = "Activity"  # the class of the things that happened (rp_provenance)
STORED_FILE_CLASS_URI = "rp:StoredFile"  # the class of a kept file's content (rp_files)
LABEL = "label"
FIELD_NAME_SLOT = "slot"  # the one value of the ``field_name`` annotation
# The generator's ``GenerationAnnotation.FIELD_NAME``, which the library cannot import; a test pins it.
FIELD_NAME = "field_name"
TRUE_TEXT = "true"  # an annotation switched on, as written
URI_TYPES = frozenset({"uri", "uriorcurie"})
LABEL_PREDICATES = frozenset({SKOS.prefLabel, RDFS.label})  # the properties of a label slot

KEBAB_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def annotation_text(element: object, tag: Enum | str) -> str | None:
    """The value of the element's annotation ``tag`` (a member of a generated annotation enum, or its text) as written; None when it has none."""
    annotations = getattr(element, "annotations", None) or {}
    name = tag.value if isinstance(tag, Enum) else tag
    # a class read from the schema holds a dict, an induced slot a JsonObj
    found = (
        annotations.get(name) if isinstance(annotations, dict) else getattr(annotations, name, None)
    )
    return None if found is None else str(found.value)


def annotation(element: object, tag: RpAnnotation) -> str | None:
    """The lower-cased value of the element's annotation ``tag``; None when it has none."""
    text = annotation_text(element, tag)
    return None if text is None else text.lower()


def workflow_name_of(view: SchemaView, class_name: str) -> str | None:
    """The workflow the class follows: the first non-empty ``workflow`` annotation up its ``is_a`` chain, as written."""
    return next(
        (
            text
            for ancestor in view.class_ancestors(class_name, mixins=False)
            if (text := annotation_text(view.get_class(ancestor), RpAnnotation.WORKFLOW))
        ),
        None,
    )


def refuses_deletion(view: SchemaView, class_name: str) -> bool:
    """True when the class or an ``is_a`` ancestor says ``rp_on_referenced_delete: refuse``; mixins do not count (PD-2)."""
    return any(
        annotation(view.get_class(ancestor), RpAnnotation.RP_ON_REFERENCED_DELETE)
        == OnReferencedDelete.REFUSE.value
        for ancestor in view.class_ancestors(class_name, mixins=False)
    )


def flag(element: object, tag: RpAnnotation) -> bool:
    """True when the element's annotation ``tag`` is ``true``."""
    return annotation(element, tag) == TRUE_TEXT


def is_owned(slot: object) -> bool:
    return flag(slot, RpAnnotation.OWNED)


def json_name(slot: SlotDefinition) -> str:
    """The key of the slot in a JSON body: its alias, else its name, in snake case. The context uses it too."""
    return str(underscore(slot.alias or slot.name))


def field_name(name: str) -> str:
    """The generated field of the slot ``name``: snake case, with ``_`` after a Python keyword (D-1)."""
    text = str(underscore(name))
    return f"{text}_" if keyword.iskeyword(text) else text


def is_python_name(alias: str | None) -> bool:
    """Whether the stock field name, which is the slot's alias when it has one, can stand as it is.

    The stock generator names a field after the alias and sets ``alias=`` only when the two differ;
    a dotted alias (``rp.step``) would become ``rp_step``. Such a slot is named after itself instead.
    """
    return alias is None or (alias.isidentifier() and not keyword.iskeyword(alias))


def slot_field(slot: SlotDefinition) -> str:
    """The field the generated model has for ``slot``: the one naming rule, which the generator follows (#713).

    The slot's alias when that is a Python name and the slot does not opt in with
    ``field_name: slot`` (D-52); else the slot's own name, by ``field_name``.
    """
    opted_in = annotation_text(slot, FIELD_NAME) == FIELD_NAME_SLOT
    if slot.alias and is_python_name(slot.alias) and not opted_in:
        return str(slot.alias)
    return field_name(slot.name)


def holds_owned_part(view: SchemaView, slot: SlotDefinition) -> bool:
    """True when the values of the slot are objects the aggregate owns, written as nodes of its graph."""
    return slot.range in view.all_classes() and is_owned(slot)


def holds_iri(view: SchemaView, slot: SlotDefinition) -> bool:
    """True when the values of the slot are IRIs: a reference to another aggregate, or a ``uri`` slot."""
    if slot.range in view.all_classes():
        return not is_owned(slot)
    return bool(URI_TYPES & set(view.type_ancestors(slot.range)))


def datatype_of(view: SchemaView, range_: str) -> URIRef:
    """The datatype IRI of the type ``range_``: its URI, expanded."""
    return URIRef(view.expand_curie(str(view.get_type(range_).uri)))


def is_lang_range(view: SchemaView, range_name: str | None) -> bool:
    """True when the range is a type that is, or derives from, ``rdf:langString`` (PD-14).

    The test is on the expanded IRI of the type and of its ancestors, never on a CURIE (D-9).
    """
    return (
        range_name is not None
        and range_name in view.all_types()
        and any(
            datatype_of(view, ancestor) == RDF.langString
            for ancestor in view.type_ancestors(range_name)
        )
    )


def holds_lang_string(view: SchemaView, slot: SlotDefinition) -> bool:
    """True when the values of the slot are language strings: its range is ``lang_string`` or derives from it (PD-14)."""
    return is_lang_range(view, slot.range or str(view.schema.default_range))


def holds_text(view: SchemaView, slot: SlotDefinition) -> bool:
    """True when the values of the slot are plain text: ``rdf_term`` writes them as plain literals.

    Not an enum, not an IRI, and a type whose URI is ``xsd:string``: a type derived from string with a
    URI of its own is not text.
    """
    range_ = slot.range or str(view.schema.default_range)
    if range_ in view.all_enums() or range_ in view.all_classes() or holds_iri(view, slot):
        return False
    return datatype_of(view, range_) == XSD.string


def is_internal(slot: object) -> bool:
    return flag(slot, RpAnnotation.INTERNAL)


def is_bookkeeping(slot: object) -> bool:
    """True for a slot the session writes about a graph, which closed shapes ignore."""
    return flag(slot, RpAnnotation.BOOKKEEPING)


def is_unlabelled(cls: object) -> bool:
    return flag(cls, RpAnnotation.RP_UNLABELLED)


def is_tenant_root(cls: ClassDefinition) -> bool:
    """The tenant's root object lives in the meta graph and needs no path (PD-8)."""
    return annotation(cls, RpAnnotation.GRAPH) == GraphKind.META.value


def stored_file_class(view: SchemaView) -> str | None:
    """The name of the stored-file class: the one whose ``class_uri`` is ``rp:StoredFile``; None when the schema has none (PD-8)."""
    wanted = view.expand_curie(STORED_FILE_CLASS_URI)
    return next(
        (
            name
            for name, cls in view.all_classes().items()
            if view.get_uri(cls, expand=True) == wanted
        ),
        None,
    )


class _Unset:
    """The type of ``_UNSET``: a ``stored_file`` that was not given, so it is computed."""


_UNSET = _Unset()


def is_stored_file(
    view: SchemaView, cls: ClassDefinition, *, stored_file: str | None | _Unset = _UNSET
) -> bool:
    """True when ``cls`` is the stored-file class or has it among its ancestors.

    ``stored_file`` is ``stored_file_class(view)`` when the caller has it already (PD-6): ``None``
    then means the schema has no such class, and the caller is trusted; left out, it is computed.
    """
    stored = stored_file_class(view) if isinstance(stored_file, _Unset) else stored_file
    return stored is not None and stored in view.class_ancestors(cls.name)


def is_service_written(
    view: SchemaView, cls: ClassDefinition, *, stored_file: str | None | _Unset = _UNSET
) -> bool:
    """True when the consumer writes the root through a session (PD-3): annotated, or a stored file.

    ``stored_file`` is as in ``is_stored_file``.
    """
    annotated = annotation(cls, RpAnnotation.RP_WRITES) == WritesKind.SERVICE.value
    return annotated or is_stored_file(view, cls, stored_file=stored_file)


def is_toolkit_written(cls: ClassDefinition) -> bool:
    """True when the toolkit writes the root itself (``rp_writes: toolkit``): no route serves it (PD-11)."""
    return annotation(cls, RpAnnotation.RP_WRITES) == WritesKind.TOOLKIT.value


def is_toolkit_schema(folder: Path, *, roots: tuple[Path, ...] = (PACKAGE_DIR,)) -> bool:
    """True for the toolkit's own schemas, which PD-23 exempts from the class-level rules.

    ``roots`` are the folders that count as the toolkit's; the library knows only its own. The
    generator passes its folder too, so the library never names it (PD-5).
    """
    return any(folder.resolve().is_relative_to(root) for root in roots)


def own_schemas(view: SchemaView, folder: Path) -> list[SchemaDefinition]:
    """The modules of the closure kept in ``folder``, beside the root schema (not the metamodel's)."""
    view.imports_closure()
    return [
        schema
        for schema in view.schema_map.values()
        if schema.source_file and Path(schema.source_file).resolve().parent == folder.resolve()
    ]


def own_classes(schemas: list[SchemaDefinition]) -> list[ClassDefinition]:
    return [cls for schema in schemas for cls in schema.classes.values()]


def declared_slot_names(cls: ClassDefinition) -> list[str]:
    """The slots a class declares or narrows itself, in declaration order, as opposed to inherited ones."""
    return list(dict.fromkeys([*cls.slots, *cls.attributes, *cls.slot_usage]))


def declared_slots(cls: ClassDefinition) -> set[str]:
    """The slots a class declares or narrows itself, as opposed to the ones it inherits."""
    return set(declared_slot_names(cls))


def aggregate_roots(view: SchemaView, classes: list[ClassDefinition]) -> list[ClassDefinition]:
    """The concrete classes whose induced ancestors include ``AggregateRoot``."""
    return [
        cls
        for cls in classes
        if not cls.mixin and not cls.abstract and AGGREGATE_ROOT in view.class_ancestors(cls.name)
    ]


def root_classes(view: SchemaView, folder: Path) -> list[ClassDefinition]:
    """The aggregate roots and the tenant root of the modules kept in ``folder``, in schema order."""
    classes = own_classes(own_schemas(view, folder))
    roots = {root.name for root in aggregate_roots(view, classes)}
    return [cls for cls in classes if cls.name in roots or is_tenant_root(cls)]


_DATABASES = {kind.value: kind for kind in DatabaseKind}


def database_of(view: SchemaView, cls: ClassDefinition) -> DatabaseKind:
    """The database of ``cls``: the ``database`` annotation of the first class of its ``is_a`` chain that has one.

    Annotations are not inherited, so a subclass of an application class is told here; a mixin's
    annotation does not count. A class with none lives in the tenant databases, and so does one with
    an unknown value (the hard check reports that).
    """
    for name in view.class_ancestors(cls.name, mixins=False):
        value = annotation(view.get_class(name), RpAnnotation.DATABASE)
        if value is not None:
            return _DATABASES.get(value, DatabaseKind.TENANT)
    return DatabaseKind.TENANT


def database_roots(view: SchemaView, database: DatabaseKind) -> list[ClassDefinition]:
    """The concrete aggregate roots of the schema that live in ``database``, path or not."""
    roots = aggregate_roots(view, list(view.all_classes().values()))
    return [root for root in roots if database_of(view, root) == database]


def served_roots(
    view: SchemaView, database: DatabaseKind = DatabaseKind.TENANT
) -> list[ClassDefinition]:
    """The aggregate roots with a path that live in ``database``: the tenant databases are what the generic router serves.

    The tenant's access record lives in the system database and has its own routes, so the default leaves it out;
    so is a root the toolkit writes itself (``rp_writes: toolkit``), which no route serves (PD-11).
    """
    return [
        root
        for root in database_roots(view, database)
        if annotation_text(root, RpAnnotation.RP_PATH) and not is_toolkit_written(root)
    ]


def owned_slots(view: SchemaView, classes: list[ClassDefinition]) -> Iterator[tuple[str, str]]:
    """``(slot, range)`` of each declared slot marked ``owned: true`` whose range is a class."""
    for cls in classes:
        induced = {slot.name: slot for slot in view.class_induced_slots(cls.name)}
        for name in sorted(declared_slots(cls) & induced.keys()):
            slot = induced[name]
            if is_owned(slot) and slot.range in view.all_classes():
                yield name, slot.range


def owned_classes(view: SchemaView, classes: list[ClassDefinition]) -> set[str]:
    """The classes reached through ``owned`` slots, with their subclasses."""
    return {
        owned
        for _, range_ in owned_slots(view, classes)
        for owned in view.class_descendants(range_)
    }


def kebab_case(name: str) -> str:
    """``name`` in kebab case: the default ``{type}`` of a class."""
    return KEBAB_BOUNDARY.sub("-", name).lower()


def iri_type_of(cls: ClassDefinition) -> str:
    """The ``{type}`` of the IRIs of ``cls``: its ``rp_iri_type``, else its name in kebab case."""
    return annotation_text(cls, RpAnnotation.RP_IRI_TYPE) or kebab_case(cls.name)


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


def is_scoped(key: UniqueKey) -> bool:
    """True for a key across aggregates (annotated ``rp_unique_scope``); any other key is in-aggregate."""
    return annotation_text(key, RpAnnotation.RP_UNIQUE_SCOPE) is not None


def unique_keys_of(view: SchemaView, range_: str) -> dict[str, UniqueKey]:
    """The unique keys of a class and its ancestors by name; the nearest declaration of a name wins."""
    keys: dict[str, UniqueKey] = {}
    for name in view.class_ancestors(range_):
        for key_name, key in (view.get_class(name).unique_keys or {}).items():
            keys.setdefault(key_name, key)
    return keys


def in_system_database(view: SchemaView, cls: ClassDefinition) -> bool:
    """True when ``cls`` lives in the system database (``database_of``: its ``is_a`` chain, not its mixins)."""
    return database_of(view, cls) == DatabaseKind.SYSTEM


def keyed_roots(view: SchemaView, classes: list[ClassDefinition]) -> list[ClassDefinition]:
    """The concrete aggregate roots among ``classes`` outside the system database: they can carry a key across aggregates.

    The tenant databases and the application database both qualify; the system database is shared by all tenants.
    """
    return [root for root in aggregate_roots(view, classes) if not in_system_database(view, root)]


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


WRITE_SUFFIX = "Write"
ANY_CLASS_URI = "linkml:Any"  # the class of an untyped value, as the generator reads it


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


def _held_classes(view: SchemaView, name: str) -> Iterator[str]:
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
            pending.extend(_held_classes(view, name))
    own = {cls.name for cls in own_classes(own_schemas(view, folder))}
    return sorted(found & own)


def _concrete_iris(view: SchemaView, name: str) -> list[str]:
    """The IRIs of the concrete classes of ``name`` and its ``is_a`` descendants, sorted."""
    return sorted(
        view.get_uri(view.get_class(found), expand=True)
        for found in concrete_class_names(view, name)
    )


def dependence_links(view: SchemaView) -> list[DependenceLink]:
    """The links of dependence of the schema: one per class that names a pointer slot (``rp_dependent_on``) and has no ``is_a`` ancestor that does.

    A subclass of an annotated class shares its pointer, so it is a part of the same link: each side
    lists the class and its concrete subclasses. The whole is what the pointer slot ranges over, read
    from the annotated class. The entries are in the order of the part classes' IRIs.
    """
    links = [
        DependenceLink(
            part_classes=_concrete_iris(view, str(cls.name)),
            pointer=view.get_uri(view.induced_slot(pointer, cls.name), expand=True),
            whole_classes=_concrete_iris(view, str(view.induced_slot(pointer, cls.name).range)),
        )
        for cls in view.all_classes().values()
        if not cls.mixin  # a mixin's annotation does not count (D-7)
        and (pointer := own_pointer(view, str(cls.name)))
        and inherited_pointer(view, str(cls.name)) is None
    ]
    return sorted(links, key=lambda link: link.part_classes)


def label_slots(view: SchemaView, cls: ClassDefinition) -> list[SlotDefinition]:
    """The slots of ``cls`` whose ``slot_uri`` expands to ``skos:prefLabel`` or ``rdfs:label`` (D-5).

    A language-string slot comes first, then the others by name (D-36): the first is the one shown.
    """
    found = [
        slot
        for slot in view.class_induced_slots(cls.name)
        if URIRef(view.get_uri(slot, expand=True)) in LABEL_PREDICATES
    ]
    return sorted(found, key=lambda slot: (not holds_lang_string(view, slot), str(slot.name)))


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


_MOVED_WITH_SHIM = ("iri_types", "aggregate_keys")


def __getattr__(name: str) -> Callable[..., Any]:
    """The two moved names the user docs named, from ``served_structure``, for one more minor release."""
    if name not in _MOVED_WITH_SHIM:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from rdf_persistence.schema.services import served_structure  # lazy: no import cycle

    warnings.warn(
        f"{__name__}.{name} moved: use `from rdf_persistence import {name}`; this shim goes in the next minor release",
        DeprecationWarning,
        stacklevel=2,
    )
    function: Callable[..., Any] = getattr(served_structure, name)
    return function
