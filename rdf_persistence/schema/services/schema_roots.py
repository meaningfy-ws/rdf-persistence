"""The aggregate roots of a schema, where they live and what they own (PD-22).

Which classes are roots, who writes them, which database holds them, the classes and slots they
own, the ``{type}`` of their IRIs and the keys across aggregates. Needs only ``linkml-runtime``.
"""

import re
from collections.abc import Iterator
from pathlib import Path

from linkml_runtime.linkml_model.meta import ClassDefinition, UniqueKey
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import (
    DatabaseKind,
    RpAnnotation,
    WritesKind,
)
from rdf_persistence.schema.services.schema import AGGREGATE_ROOT
from rdf_persistence.schema.services.schema_annotations import (
    annotation,
    annotation_text,
    is_owned,
    is_tenant_root,
)
from rdf_persistence.schema.services.schema_slots import declared_slots, own_classes, own_schemas

STORED_FILE_CLASS_URI = "rp:StoredFile"  # the class of a kept file's content (rp_files)
KEBAB_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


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
