import json
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

from linkml.generators.typescriptgen import TypescriptGenerator
from linkml_runtime.linkml_model.meta import ClassDefinition, SchemaDefinition, SlotDefinition
from rdflib import XSD, URIRef

from rdf_persistence.schema.services.schema import metamodel_importmap
from rdf_persistence.schema.services.schema_annotations import is_client_written, is_internal
from rdf_persistence.schema.services.schema_families import (
    ANY_CLASS_URI,
    derived_slots,
    family,
    held_members,
    is_held,
    write_form,
    write_set,
)
from rdf_persistence.schema.services.schema_roots import served_roots
from rdf_persistence.schema.services.schema_slots import is_lang_range
from rdf_persistence.schema.services.schema_structure import apply_defaults
from rdf_persistence_generation.config import toolkit_roots
from rdf_persistence_generation.extensions.typescript.files import file
from rdf_persistence_generation.extensions.typescript.presence import with_presence
from rdf_persistence_generation.extensions.typescript.types import (
    LANG_STRING_TYPE,
    NUMBER_URIS,
    UNION,
    array_of,
    doc,
    family_name,
    has_interface,
)
from rdf_persistence_generation.generated.rp_generation import (
    GeneratedFile,
    TsEnum,
    TsEnumValue,
    TsField,
    TsImport,
    TsInterface,
    TsModule,
    TsUnion,
)


@dataclass
class ToolkitTypescriptGenerator(TypescriptGenerator):  # type: ignore[misc, unused-ignore]  # -- LinkML is untyped
    """``gen-typescript`` with the toolkit's templates; use ``module_files`` instead of ``serialize``."""

    # the folder of the schema's modules: it has the write set
    source_folder: Path = field(kw_only=True)

    @cached_property
    def written(self) -> list[str]:
        """The classes that get a write form (D-6), read from ``write_set``, once per generator run."""
        return write_set(self.schemaview, self.source_folder)

    def module_of_type(self) -> dict[str, str]:
        """The schema module that defines each class, enum and write form, by TypeScript name."""
        defined = {
            self.name(element): schema.name
            for schema in self.schemaview.schema_map.values()
            for element in (*schema.classes.values(), *schema.enums.values())
        }
        defined |= {
            write_form(self.name(cls)): schema.name
            for schema in self.schemaview.schema_map.values()
            for cls in schema.classes.values()
            if cls.name in self.written
        }
        return defined

    def range(self, slot: SlotDefinition) -> str:
        """The TypeScript type of the slot's values (without ``[]``); a slot fixed to one value is that literal."""
        view = self.schemaview
        if slot.equals_string is not None:
            return json.dumps(slot.equals_string)
        if slot.range in view.all_classes():
            cls = view.get_class(slot.range)
            if cls.class_uri == ANY_CLASS_URI:
                return "unknown"
            if members := held_members(view, slot):  # D-3: the union of the concrete family
                return UNION.join(self.name(view.get_class(member)) for member in members)
            return self.name(cls) if is_held(view, slot) else "string"
        if slot.range in view.all_enums():
            return str(self.name(view.get_enum(slot.range)))
        return self._scalar(slot.range)

    def _scalar(self, type_name: str | None) -> str:
        """The TypeScript type of a LinkML type, by its IRI: decimal and float are strings (PD-8)."""
        view = self.schemaview
        if is_lang_range(view, type_name):
            return LANG_STRING_TYPE
        for ancestor in view.type_ancestors(type_name) if type_name in view.all_types() else []:
            curie = view.get_type(ancestor).uri
            if not curie:
                continue
            uri = URIRef(view.expand_curie(curie))
            if uri in NUMBER_URIS:
                return "number"
            if uri == XSD.boolean:
                return "boolean"
            return "string"
        return "string"

    def _field(self, slot: SlotDefinition) -> TsField:
        optional = not (slot.required or slot.identifier)
        return TsField(
            name=self.name(slot),
            type=array_of(self.range(slot), slot),
            optional=optional,
            doc=doc(slot.description),
        )

    def _interface(self, cls: ClassDefinition) -> TsInterface:
        slots = [
            slot for slot in self.schemaview.class_induced_slots(cls.name) if not is_internal(slot)
        ]
        return TsInterface(
            name=self.name(cls), doc=doc(cls.description), fields=[self._field(s) for s in slots]
        )

    def _write_field(self, slot: SlotDefinition, derived: tuple[str, ...]) -> TsField:
        """The field of a write form: optional when the service mints or derives it, a part as its write form."""
        field = self._field(slot)
        view = self.schemaview
        update: dict[str, object] = {
            "optional": field.optional or bool(slot.identifier) or slot.name in derived
        }
        members = held_members(view, slot)
        if members and all(member in self.written for member in members):  # D-3
            forms = [write_form(self.name(view.get_class(member))) for member in members]
            update["type"] = array_of(UNION.join(forms), slot)  # the union of the write forms
        elif slot.range in self.written and is_held(view, slot):
            update["type"] = array_of(write_form(self.name(view.get_class(slot.range))), slot)
        return field.replaced(**update)

    def _write_interface(self, cls: ClassDefinition) -> TsInterface:
        """The body of a create or replace of the class (D-7): ``_interface`` less what the service sets."""
        view = self.schemaview
        derived = derived_slots(view, cls.name)
        slots = [slot for slot in view.class_induced_slots(cls.name) if is_client_written(slot)]
        minted = "the service mints the id" + (
            f" and derives {', '.join(derived)}" if derived else ""
        )
        return TsInterface(
            name=write_form(self.name(cls)),
            doc=doc(f"The body of a create or replace of a {cls.name}: {minted}."),
            fields=[self._write_field(slot, derived) for slot in slots],
        )

    def _enum(self, name: str) -> TsEnum:
        enum = self.schemaview.get_enum(name)
        values = [
            TsEnumValue(literal=json.dumps(text), doc=doc(value.description))
            for text, value in enum.permissible_values.items()
        ]
        return TsEnum(name=self.name(enum), doc=doc(enum.description), values=values)

    def _imports(
        self, module: str, interfaces: list[TsInterface], unions: list[TsUnion]
    ) -> list[TsImport]:
        """The classes and enums the module's fields and unions name that another module defines."""
        defined_in = self.module_of_type()
        wanted: dict[str, set[str]] = {}
        names = [
            name
            for interface in interfaces
            for item in interface.fields
            for name in item.type.removesuffix("[]").strip("()").split(UNION)
        ]
        names += [member for union in unions for member in union.members]
        for name in names:
            source = defined_in.get(name)
            if source and source != module:
                wanted.setdefault(source, set()).add(name)
        return [
            TsImport(module=source, names=sorted(names)) for source, names in sorted(wanted.items())
        ]

    @cached_property
    def families(self) -> dict[str, list[str]]:
        """The members of the family type of each served root with concrete descendants, by root name.

        A family is the root, then its concrete descendants by name, a class that takes the root as a
        mixin among them (D-9); a root with none has no family. Computed once per generator run (F-S23).
        """
        view = self.schemaview
        found = {}
        for root in served_roots(view):
            kinds = family(view, root.name, concrete=True)
            if len(kinds) > 1:
                found[root.name] = [str(kind.name) for kind in kinds]
        return found

    def _unions(self, schema: SchemaDefinition) -> list[TsUnion]:
        """The family type of each served root the schema declares."""
        return [
            TsUnion(
                name=family_name(self.name(self.schemaview.get_class(root))),
                members=[self.name(self.schemaview.get_class(kind)) for kind in kinds],
            )
            for root, kinds in self.families.items()
            if root in schema.classes
        ]

    def _write_unions(self, schema: SchemaDefinition) -> list[TsUnion]:
        """The write family of each served root of the write set the schema declares (D-7)."""
        view = self.schemaview
        return [
            TsUnion(
                name=family_name(write_form(self.name(view.get_class(root)))),
                members=[write_form(self.name(view.get_class(kind))) for kind in kinds],
            )
            for root, kinds in self.families.items()
            if root in schema.classes and root in self.written
        ]

    def module(self, schema: SchemaDefinition) -> TsModule:
        classes = [cls for cls in schema.classes.values() if has_interface(cls)]
        interfaces, presence_unions = [], []
        for cls in classes:
            full = self.schemaview.get_class(cls.name)
            interface, union = with_presence(
                self.schemaview,
                full,
                self._interface(full),
                self.name,
                lambda slot: self._field(slot).type,
            )
            interfaces.append(interface)
            presence_unions += union
        interfaces += [
            self._write_interface(self.schemaview.get_class(cls.name))
            for cls in classes
            if cls.name in self.written
        ]
        unions = [*presence_unions, *self._unions(schema), *self._write_unions(schema)]
        return TsModule(
            name=schema.name,
            enums=[self._enum(name) for name in schema.enums],
            interfaces=interfaces,
            unions=unions,
            imports=self._imports(schema.name, interfaces, unions),
        )

    def modules(self) -> list[TsModule]:
        """The modules that define classes or enums, sorted by name.

        A schema the closure loads under several import strings (a technical module imported by its
        package path and by a relative path) is one module: the first of each name is kept (PD-1a).
        """
        self.schemaview.imports_closure()
        first: dict[str, SchemaDefinition] = {}
        for schema in self.schemaview.schema_map.values():
            if schema.enums or any(has_interface(cls) for cls in schema.classes.values()):
                # a schema name is unique within one import closure; two distinct schemas under one name would be merged here
                first.setdefault(schema.name, schema)
        modules = [self.module(schema) for schema in first.values()]
        return sorted(modules, key=lambda module: module.name)

    def module_files(self) -> list[GeneratedFile]:
        """One file per module that defines classes or enums."""
        return [file(module) for module in self.modules()]


def generator(schema_path: Path) -> ToolkitTypescriptGenerator:
    generated = ToolkitTypescriptGenerator(
        str(schema_path), importmap=metamodel_importmap(), source_folder=schema_path.parent
    )
    apply_defaults(generated.schemaview, schema_path.parent, roots=toolkit_roots())
    return generated
