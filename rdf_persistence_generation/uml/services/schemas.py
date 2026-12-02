"""The schemas (PD-7): the classes, enums and slots the passes made, written as one ``SchemaDefinition`` per module.

Pure, like ``convert``, which calls it: ``build_classes``, ``build_enums`` and the others make the definitions,
``assemble`` writes the root schema and each module with its imports and prefixes.
"""

from collections.abc import Mapping
from typing import Final

from linkml_runtime.linkml_model import (
    ClassDefinition,
    EnumDefinition,
    Prefix,
    SchemaDefinition,
)

from rdf_persistence_generation.generated.rp_generation import (
    GenerationAnnotation,
    UmlAggregates,
    UmlElement,
    UmlModel,
    UmlRule,
)
from rdf_persistence_generation.uml.models.definitions import annotation, description_of
from rdf_persistence_generation.uml.models.ea_terms import DOMAIN, MODULE_KIND
from rdf_persistence_generation.uml.models.modules import ModulePath
from rdf_persistence_generation.uml.models.naming import title_for
from rdf_persistence_generation.uml.models.packages import leaf_of
from rdf_persistence_generation.uml.services.classes.class_definitions import build_class
from rdf_persistence_generation.uml.services.classes.enumerations import build_enum
from rdf_persistence_generation.uml.services.context import Context, below_of, path_of
from rdf_persistence_generation.uml.services.layout import Layout
from rdf_persistence_generation.uml.services.links.dependent_parts import tree_parts
from rdf_persistence_generation.uml.services.mixins import check_default_mixins
from rdf_persistence_generation.uml.services.shapes import Usage
from rdf_persistence_generation.uml.services.shared_slots import (
    SharedSlots,
)
from rdf_persistence_generation.uml.services.tags import package_kind

LINKML_TYPES: Final = "linkml:types"
LINKML_PREFIX: Final = ("linkml", "https://w3id.org/linkml/")
ANNOTATIONS_IMPORT: Final = "rdf_persistence/model/rp_annotations"
DEFAULT_RANGE: Final = "string"


def module_notes(ctx: Context) -> dict[ModulePath, str | None]:
    """The note of the first package at each module path (PD-7)."""
    found: dict[ModulePath, str | None] = {}
    for each in ctx.paths.values():
        found.setdefault(below_of(each), each.note)
    return found


def _prefixes_of(ctx: Context, schema: SchemaDefinition) -> None:
    """Declare the prefixes the definitions use, besides ``linkml`` and the default one."""
    wanted: dict[str, str] = dict([LINKML_PREFIX])
    wanted[ctx.settings.default_prefix] = ctx.default_namespace()
    curies = [definition.class_uri for definition in schema.classes.values()]
    curies += [definition.slot_uri for definition in schema.slots.values()]
    curies += [
        value.meaning
        for enum in schema.enums.values()
        for value in enum.permissible_values.values()
    ]
    for curie in curies:
        used = ctx.used_prefix(curie)
        if used is not None and used[1]:
            wanted[used[0]] = used[1]
    for name in sorted(wanted):
        schema.prefixes[name] = Prefix(prefix_prefix=name, prefix_reference=wanted[name])
    schema.default_prefix = ctx.settings.default_prefix
    schema.default_range = DEFAULT_RANGE


class Built:
    """What the passes made, before the modules are written."""

    def __init__(
        self,
        definitions: tuple[dict[int, ClassDefinition], dict[int, EnumDefinition]],
        shared: SharedSlots,
        slot_names: dict[int, list[str]],
        kinds: dict[ModulePath, str],
        notes: Mapping[ModulePath, str | None],
    ) -> None:
        self.classes, self.enums = definitions
        self.shared = shared
        self.slot_names = slot_names
        self.kinds = kinds
        self.notes = notes


def build_enums(ctx: Context) -> dict[int, EnumDefinition]:
    """The enum of each enumeration; an empty one makes none but a report line (D-10)."""
    found: dict[int, EnumDefinition] = {}
    for element in sorted(
        ctx.classified.elements.values(), key=lambda each: (path_of(each), each.label)
    ):
        built = build_enum(ctx, element) if element.is_enum else None
        if built is not None:
            found[element.uml_class.object_id] = built
    return found


def slot_names(usages: list[Usage]) -> dict[int, list[str]]:
    names: dict[int, list[str]] = {}
    for usage in sorted(usages, key=lambda each: each.order):
        held = names.setdefault(usage.holder.uml_class.object_id, [])
        if usage.name not in held:
            held.append(usage.name)
    return names


def module_kinds(ctx: Context, model: UmlModel, layout: Layout) -> dict[ModulePath, str]:
    """The ``module_kind`` of each module: its packages' tagged value, ``domain`` when none (#245).

    A value the toolkit's metamodel does not list is a problem naming the package. A package is its
    own module, but sibling packages of one name share a path (D-9): with different kinds that is a
    problem naming the module.
    """
    found: dict[ModulePath, set[str]] = {}
    for package in model.uml_packages or []:
        path = ctx.paths.get(package.package_id)
        if path is None or below_of(path) not in layout.names:
            continue  # a package with no class has no module
        written = ctx.classified.tags.get(package.object_id or 0, {}).get(MODULE_KIND, DOMAIN)
        kind = package_kind(ctx, package.name, written)
        if kind is not None:
            found.setdefault(below_of(path), set()).add(kind)
    for module, kinds in found.items():
        if len(kinds) > 1:
            ctx.findings.problem(
                UmlRule.PACKAGE_MODULE,
                layout.names[module],
                f"its packages have the kinds {' and '.join(sorted(kinds))}",
            )
    return {module: min(kinds) for module, kinds in found.items()}


def _write_module(
    ctx: Context, name: str, path: ModulePath, built: Built, members: list[UmlElement]
) -> SchemaDefinition:
    settings = ctx.settings
    first = path[-1] if path else leaf_of(settings.subtree_package)
    note = built.notes.get(path)
    schema = SchemaDefinition(
        id=settings.schema_base + name,
        name=name,
        title=title_for(first),
        description=description_of(note)
        or f"The {first} package of the {settings.root_name} model, converted from UML.",
        annotations={MODULE_KIND: annotation(MODULE_KIND, built.kinds.get(path, DOMAIN))},
    )
    _annotate_package(schema, settings.python_package)
    for element in members:
        _place(schema, element, built)
    for slot_name, slot in sorted(built.shared.definitions.items()):
        if built.shared.home[slot_name] == name:
            schema.slots[slot_name] = slot
    return schema


def _annotate_package(schema: SchemaDefinition, python_package: str | None) -> None:
    """The ``python_package`` annotation, when the settings give one (D-2)."""
    if python_package:
        key = GenerationAnnotation.PYTHON_PACKAGE.value
        schema.annotations[key] = annotation(key, python_package)


def _place(schema: SchemaDefinition, element: UmlElement, built: Built) -> None:
    key = element.uml_class.object_id
    if element.is_enum:
        schema.enums[element.label] = built.enums[key]
        return
    definition = built.classes[key]
    definition.slots = built.slot_names.get(key, [])
    definition.slot_usage = built.shared.class_usage.get(element.label, {})
    schema.classes[element.label] = definition


def _toolkit_imports(ctx: Context, members: list[ClassDefinition]) -> set[str]:
    """The module of each toolkit class a module's classes use as ``is_a`` or mixin (PD-17)."""
    used = {name for each in members for name in [each.is_a, *each.mixins] if name}
    return {ctx.toolkit.module_of(name) for name in used if ctx.toolkit.class_by_name(name)}


def _imports(
    ctx: Context, name: str, members: list[UmlElement], built: Built, refs: set[str]
) -> list[str]:
    classes = [built.classes[each.uml_class.object_id] for each in members if not each.is_enum]
    toolkit = {ANNOTATIONS_IMPORT} | _toolkit_imports(ctx, classes)
    toolkit.update(*(built.shared.toolkit_imports.get(each.label, set()) for each in members))
    return [LINKML_TYPES, *sorted(toolkit), *sorted(refs - {name})]


def parts(ctx: Context, found: UmlAggregates, parent_of: Mapping[int, str]) -> set[int]:
    """The classes that are parts: a tree member, or one that inherits from a part (PD-4, A-16)."""
    direct = tree_parts(ctx, found)
    by_label = {each.label: key for key, each in ctx.classified.elements.items()}
    found_parts: set[int] = set()
    for key in ctx.classified.elements:
        seen = {key}
        current: int | None = key
        while current is not None and current not in direct and parent_of.get(current) in by_label:
            current = by_label[parent_of[current]]
            if current in seen:
                break
            seen.add(current)
        if current in direct:
            found_parts.add(key)
    return found_parts


def build_classes(
    ctx: Context,
    elements: list[UmlElement],
    part_keys: set[int],
    parent_of: Mapping[int, str],
    pointers: Mapping[int, str],
) -> dict[int, ClassDefinition]:
    """The class of each UML class; a part is a member of the composition tree (PD-5, PD-17)."""
    defaults = check_default_mixins(ctx)
    return {
        e.uml_class.object_id: build_class(
            ctx,
            e,
            parent_of.get(e.uml_class.object_id),
            e.uml_class.object_id in part_keys,
            defaults,
            pointers.get(e.uml_class.object_id),
        )
        for e in elements
        if not e.is_enum
    }


def assemble(ctx: Context, layout: Layout, built: Built) -> list[SchemaDefinition]:
    """The root schema first, then each module by path, with its imports."""
    modules: list[SchemaDefinition] = []
    for path in sorted(layout.names):
        name = layout.names[path]
        members = layout.members(path)
        schema = _write_module(ctx, name, path, built, members)
        schema.imports = _imports(ctx, name, members, built, layout.refers_to(path))
        _prefixes_of(ctx, schema)
        modules.append(schema)
    return [_root(ctx, [m.name for m in modules]), *modules]


def _root(ctx: Context, module_names: list[str]) -> SchemaDefinition:
    settings = ctx.settings
    root = SchemaDefinition(
        id=settings.schema_base + settings.root_name,
        name=settings.root_name,
        title=title_for(settings.root_name),
        description=f"The {settings.root_name} model, converted from UML.",
        version=settings.schema_version,
        imports=[LINKML_TYPES, *module_names],
    )
    _annotate_package(root, settings.python_package)
    _prefixes_of(ctx, root)
    return root
