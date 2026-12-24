"""The gen-pydantic subclass of split mode: imports, aliases, members, validators and attributes."""

import copy
from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any

from linkml.generators.common.build import ClassResult
from linkml.generators.pydanticgen import PydanticGenerator
from linkml.generators.pydanticgen.build import SlotResult
from linkml.generators.pydanticgen.pydanticgen import SplitMode
from linkml.generators.pydanticgen.template import (
    Import,
    Imports,
    ObjectImport,
    PydanticModule,
)
from linkml_runtime.linkml_model.meta import (
    ClassDefinition,
    EnumDefinition,
    SchemaDefinition,
    SlotDefinition,
)
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema_annotations import annotation_text
from rdf_persistence.schema.services.schema_families import ANY_CLASS_URI, is_held
from rdf_persistence_generation.exceptions import SchemaGenerationError
from rdf_persistence_generation.extensions.pydantic_split.aliases import (
    alias_heads,
    alias_imports,
    alias_leaf,
    drop_imports,
    import_type_checking,
)
from rdf_persistence_generation.extensions.pydantic_split.faces import face_imports, face_of
from rdf_persistence_generation.extensions.pydantic_split.fields import (
    internal_attribute,
    python_import,
    python_module,
)
from rdf_persistence_generation.extensions.pydantic_split.modules import (
    METAMODEL_DIR,
    RpBaseModel,
    RpModule,
    base_model_module,
    metamodel_module,
    target_module,
)
from rdf_persistence_generation.extensions.pydantic_validators import with_validators
from rdf_persistence_generation.generated.rp_generation import GenerationAnnotation
from rdf_persistence_generation.pydantic_members import Members, is_member, marked_member
from rdf_persistence_generation.schema_reading import is_generated_with
from rdf_persistence_generation.technical_checks import (
    is_toolkit_technical,
    unexported_technical,
)


@dataclass
class SplitPydanticGenerator(PydanticGenerator):  # type: ignore[misc, unused-ignore]  # -- LinkML is untyped
    """gen-pydantic that imports as the rule above says, names enum members by key, marks internals."""

    toolkit: bool = False
    folder: Path | None = None
    root_package: str | None = None
    # PD-5: per source module (its name, no dot), the names this module imports for the type checker only
    deferred: dict[str, tuple[str, ...]] = field(default_factory=dict)
    in_cycle: bool = False
    class_names: list[str] = field(
        default_factory=list, init=False
    )  # the classes the module defines, in order
    members: Members = field(default_factory=Members)  # D-2: of the whole run, not of this module

    def _members_of(self, slot: SlotDefinition) -> list[str]:
        """The members a slot's range is typed as: two or more for a held class range, else none (D-1)."""
        found = self.members.by_range.get(str(slot.range), [])
        return found if found and is_held(self.schemaview, slot) else []

    def generate_module_import(
        self, schema: SchemaDefinition, context: dict[str, Any] | None = None
    ) -> str:
        module: str = super().generate_module_import(schema, context)
        source = Path(str(schema.source_file)).resolve()
        if source.parent == self.folder:
            return module if self._generated_here(schema) else target_module(schema)  # PD-2
        if source.parent == METAMODEL_DIR:
            return metamodel_module(schema, toolkit=self.toolkit)
        if not self.toolkit and is_toolkit_technical(source):
            return face_of(schema)  # a toolkit technical class, imported from its face (PD-2)
        if annotation_text(schema, GenerationAnnotation.PYTHON_PACKAGE) is not None:
            return target_module(schema)  # a module of another target (PD-3)
        raise SchemaGenerationError(
            f"{schema.name} is neither beside the root schema, nor in the metamodel, "
            f"nor says where its classes live ({GenerationAnnotation.PYTHON_PACKAGE.value})"
        )

    def _generated_here(self, schema: SchemaDefinition) -> bool:
        """Whether a module beside the root is written into the root's package: it names that package, or the root names none."""
        return is_generated_with(schema, self.root_package)

    @property
    def class_bases(self) -> dict[str, list[str]]:
        """The stock bases with the ``is_a`` parent first, wherever it is declared (#242).

        The stock generator orders the bases by the parents' places in this module and puts an
        imported one last, after the mixins it already has, which no MRO allows.
        """
        reordered: dict[str, list[str]] | None = self._class_bases
        if reordered is not None:  # reordered on the first access
            return reordered
        bases: dict[str, list[str]] = super().class_bases
        for cls in self.schemaview.all_classes().values():
            name = self._get_class_python_name(cls.name)
            if cls.is_a and name in bases:
                parent = self._get_class_python_name(cls.is_a)
                bases[name] = [parent, *(base for base in bases[name] if base != parent)]
        return bases

    def before_render_template(self, module: PydanticModule, sv: SchemaView) -> PydanticModule:
        """Name the module ``RpModel`` is imported from (PD-8); import the library names as aliases (#243).

        A module of a cycle imports its deferred names under ``if _TYPE_CHECKING:`` (PD-5).
        """
        module.base_model = RpBaseModel(
            **module.base_model.model_dump(), module=base_model_module(toolkit=self.toolkit)
        )
        alias_imports(module.python_imports)
        drop_imports(module.python_imports, self._any_classes)
        if (
            not self.toolkit
        ):  # the root imports every class of its closure; only the exported ones exist (PD-2)
            face_imports(module.python_imports, unexported_technical(sv))
        self.class_names = list(module.class_names)
        if not self.in_cycle:
            return module
        # the field values themselves, not model_dump(): the classes keep their InternalAttribute
        fields = {name: getattr(module, name) for name in PydanticModule.model_fields}
        imports = module.python_imports.model_copy(
            deep=True
        )  # its objects are shared between modules
        fields["python_imports"] = imports
        return RpModule(**fields, deferred=self._defer(imports), in_cycle=True)

    def _defer(self, imports: Imports) -> Imports | None:
        """Move the deferred names out of ``imports``; the moved ones, or None when nothing moves."""
        moved = [
            leaving
            for each in imports.imports
            if (leaving := self._take_deferred(each)) is not None
        ]
        if not moved:
            return None
        imports.imports = [each for each in imports.imports if each.objects != []]
        import_type_checking(imports)
        return Imports(imports=sorted(moved, key=lambda each: str(each.module)))

    def _take_deferred(self, each: Import) -> Import | None:
        """Remove the deferred names from a relative import and return them as an import of their own."""
        module = str(each.module)
        if not module.startswith(".") or not each.objects:
            return None
        names = self.deferred.get(module.lstrip("."), ())
        leaving = sorted((o for o in each.objects if o.name in names), key=lambda o: o.name)
        if not leaving:
            return None
        each.objects = [o for o in each.objects if o.name not in names]
        return Import(module=module, objects=leaving)

    @cached_property
    def _any_classes(self) -> set[str]:
        """The classes that stand for ``typing.Any`` (``class_uri: linkml:Any``): never generated, so never imported."""
        sv = self.schemaview
        return {
            self._get_class_python_name(cls.name)
            for cls in sv.all_classes().values()
            if cls.class_uri == ANY_CLASS_URI
        }

    def _inline_as_simple_dict_with_value(self, slot_def: SlotDefinition) -> str | None:
        """The stock value type of a simple-dict slot, as its alias: the stock generator reads it
        from the type directly, not through ``generate_python_range`` (#243)."""
        value: str | None = super()._inline_as_simple_dict_with_value(slot_def)
        return alias_leaf(value) if value else value

    def _clean_injected_classes(self, injected_classes: list[str | type]) -> list[str] | None:
        """None: the only injected class, ``LinkMLMeta``, holds the metadata, which is off (#243)."""
        return None

    def generate_python_range(
        self, slot_range: str, slot_def: SlotDefinition, class_def: ClassDefinition
    ) -> str:
        """The stock range, with a type's library name (``Decimal``, ``Any``) as its alias (#243).

        A class or an enum keeps its name, even one that is also a library name: only this method
        knows which of the two ``Decimal`` is.
        """
        pyrange: str = super().generate_python_range(slot_range, slot_def, class_def)
        sv = self.schemaview
        names_a_class = (
            slot_range in sv.all_classes()
            and pyrange == self._get_class_python_name(slot_range)
            and pyrange not in self._any_classes
        )
        if slot_range in sv.all_enums() or names_a_class:
            return pyrange
        return alias_leaf(pyrange)

    def _get_imports(self, element: ClassDefinition | SlotDefinition | None = None) -> Imports:
        """The stock class imports, plus the enums of other modules that a slot ranges over, plus
        the Python import of a type whose ``repr`` names a class (the ``python_import`` annotation)."""
        imports = super()._get_imports(element) + self._python_imports(element)
        if not self.split or (self.split_mode == SplitMode.FULL and element is not None):
            return imports
        return imports + self._member_imports(element) + self._enum_imports(element)

    def _enum_imports(self, element: ClassDefinition | SlotDefinition | None) -> Imports:
        """The imports of the enums of other modules that a slot (or, for None, the whole schema) ranges over."""
        sv = self.schemaview
        if element is None:
            used = list(sv.all_enums())
        elif isinstance(element, SlotDefinition):
            used = [name for name in sv.slot_range_as_union(element) if name in sv.all_enums()]
        else:
            used = []
        local = sv.all_enums(imports=False)
        imports = Imports()
        for name in used:
            if name not in local:
                imports += self._get_element_import(name)
        return imports

    def _member_imports(self, slot: ClassDefinition | SlotDefinition | None) -> Imports:
        """The import of each member of a slot's range that another module declares (D-2).

        The module's own view may not know a member (it is declared in a module that imports this one),
        so the declaring module comes from the run's map, not from the stock ``_get_element_import``.
        """
        if not isinstance(slot, SlotDefinition):
            return Imports()
        local = self.schemaview.all_classes(imports=False)
        return Imports(
            imports=[
                Import(
                    module=self.generate_module_import(
                        self.members.homes[name], self.split_context
                    ),
                    objects=[ObjectImport(name=self._get_class_python_name(name))],
                    is_schema=True,
                )
                for name in self._members_of(slot)
                if name not in local
            ]
        )

    def _python_imports(self, element: ClassDefinition | SlotDefinition | None) -> Imports:
        """``from <python_import> import <repr>`` for each type a slot ranges over that declares both."""
        if not isinstance(element, SlotDefinition):
            return Imports()
        sv = self.schemaview
        types = [
            sv.get_type(name) for name in sv.slot_range_as_union(element) if name in sv.all_types()
        ]
        return Imports(imports=[python_import(t) for t in types if t.repr and python_module(t)])

    def before_generate_enums(
        self, enum: Iterable[EnumDefinition], sv: SchemaView
    ) -> Iterable[EnumDefinition]:
        """Keep this module's enums (the stock generator repeats imported ones); label them by key."""
        local = sv.all_enums(imports=False)
        keyed = [copy.deepcopy(e) for e in enum if e.name in local]
        for definition in keyed:
            for value in definition.permissible_values.values():
                value.title = None
        return keyed

    def generate_enum_label(self, value: str) -> str:
        label: str = super().generate_enum_label(value)
        return label.upper()

    def after_generate_class(self, cls: ClassResult, sv: SchemaView) -> ClassResult:
        # the stock generator escapes quotes for its triple-quoted template; ours quotes the text itself
        cls.cls.description = cls.source.description
        if cls.cls.type_alias_value:  # a union_of class
            cls.cls.type_alias_value = alias_heads(cls.cls.type_alias_value)
        cls = with_validators(cls, sv)
        return marked_member(cls) if is_member(self.members, cls.source.name) else cls

    def after_generate_slot(self, slot: SlotResult, sv: SchemaView) -> SlotResult:
        slot.attribute = internal_attribute(
            slot, sv, self._members_of(slot.source), self._get_class_python_name
        )
        return slot
