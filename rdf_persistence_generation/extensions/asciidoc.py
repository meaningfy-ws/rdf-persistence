"""Step 8: one AsciiDoc reference fragment per module (DEC-2, D-2, PD-25).

The stock ``gen-doc`` writes one Markdown page per element and knows nothing of aggregates. This
subclass keeps its ``cardinality`` and ``uri`` helpers, opens the schema through the metamodel import
map, and fills the generated view-models (``DocModule`` and the ones it holds); the template writes
every line of AsciiDoc. Aggregate roles come from the ``schema_structure`` helpers the diagram and the
lock use (D-3), workflows and roles from the annotations ``model_behaviour`` reads, never from files (D-4, D-9).
"""

import re
from pathlib import Path

from linkml.generators.docgen import DocGenerator
from linkml_runtime.linkml_model.meta import (
    ClassDefinition,
    EnumDefinition,
    SchemaDefinition,
    SlotDefinition,
)
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import DependenceLink, ModuleKind, RpAnnotation
from rdf_persistence.schema.services.schema import AGGREGATE_ROOT, metamodel_importmap
from rdf_persistence.schema.services.schema_annotations import (
    annotation,
    annotation_text,
    flag,
    is_internal,
    is_owned,
    is_tenant_root,
    refuses_deletion,
    workflow_name_of,
)
from rdf_persistence.schema.services.schema_families import dependence_links
from rdf_persistence.schema.services.schema_roots import (
    is_scoped,
    owned_slots,
    root_classes,
    unique_keys_of,
)
from rdf_persistence.schema.services.schema_slots import (
    declared_slot_names,
    own_classes,
    own_schemas,
)
from rdf_persistence_generation.checks.boundary.kinds import technical_classes
from rdf_persistence_generation.generated.rp_generation import (
    DocClass,
    DocEnum,
    DocKey,
    DocLink,
    DocModule,
    DocRef,
    DocRole,
    DocSlot,
    DocTransition,
    DocValue,
    DocWorkflow,
    GeneratedFile,
    ReferenceRole,
)
from rdf_persistence_generation.model_behaviour import policy_of, workflows_of
from rdf_persistence_generation.templating import environment

TEMPLATES = "asciidoc"
TEMPLATE = "module.adoc.jinja"
ATTRIBUTE_REFERENCE = re.compile(r"\{([A-Za-z0-9_][A-Za-z0-9_-]*)\}")
NO_PREFIX = ""
MAPPING_KINDS = ("exact", "close", "broad", "narrow", "related")


def mappings_of(element: ClassDefinition | SlotDefinition) -> list[str]:
    """The ``<kind>: <CURIE>`` of each mapping of a class or slot: exact, close, broad, narrow, related."""
    return [
        f"{kind}: {curie}"
        for kind in MAPPING_KINDS
        for curie in getattr(element, f"{kind}_mappings") or []
    ]


def adoc_text(text: str | None) -> str:
    """``text`` with each attribute reference ``{name}`` escaped, so AsciiDoc prints it (D-5)."""
    return ATTRIBUTE_REFERENCE.sub(r"\\{\1}", text or "")


def adoc_cell(text: str | None) -> str:
    """``adoc_text`` with each ``|`` escaped, so a table cell keeps its column (D-5)."""
    return adoc_text(text).replace("|", "\\|")


def _text(value: object) -> str:
    """The text of an enum member or a LinkML name."""
    return str(getattr(value, "value", value))


class ToolkitDocGenerator(DocGenerator):
    """``gen-doc`` with the toolkit's view-models and template, one AsciiDoc fragment per module."""

    def __post_init__(self) -> None:
        super().__post_init__()
        # the stock generator rebuilt its view without the import map; nothing has read an import yet
        self.schemaview.importmap = metamodel_importmap()
        view = self.schemaview
        self.source = Path(self.schema.source_file)
        self.folder = self.source.parent
        self.own = own_schemas(view, self.folder)
        self.classes = {str(cls.name): cls for cls in own_classes(self.own)}
        self.anchors = {
            str(element.name): f"{_prefix_of(schema)}_{element.name}"
            for schema in self.own
            for element in [*schema.classes.values(), *schema.enums.values()]
        }
        self.roots = {str(cls.name) for cls in root_classes(view, self.folder)}
        self.not_stored = {str(cls.name) for cls in technical_classes(self.own)}
        self.parts = self._part_map()
        self.links = dependence_links(view)
        self.iris = {
            str(view.get_uri(cls, expand=True)): name for name, cls in self.classes.items()
        }
        self.workflows = {str(item.workflow_name): item for item in workflows_of(view)}
        policy = policy_of(view)
        self.definitions = (policy.roles or []) if policy is not None else []
        self.roles, self.roles_module = self._roles()

    # --- roles ---------------------------------------------------------------------------------

    def _roles(self) -> tuple[list[DocRole], str | None]:
        """The rows of the roles table and the name of the module that carries it (D-9)."""
        definitions = self.definitions
        if not definitions:
            return [], None
        rows = [
            DocRole(
                role=definition.role,
                level=_text(definition.level),
                actions=[_text(action) for action in definition.actions],
                role_transitions=self._role_transitions(definition.role),
            )
            for definition in definitions
        ]
        access = sorted(
            str(schema.name)
            for schema in self.own
            if annotation(schema, RpAnnotation.MODULE_KIND) == ModuleKind.ACCESS.value
        )
        return rows, (access[0] if access else str(self.schemaview.schema.name))

    def _role_transitions(self, role: str) -> list[DocTransition]:
        return [
            DocTransition(
                from_state=transition.from_state,
                to_state=transition.to_state,
                of_workflow=name,
            )
            for name, workflow in sorted(self.workflows.items())
            for transition in workflow.workflow_transitions or []
            if role in transition.transition_roles
        ]

    # --- aggregate structure -------------------------------------------------------------------

    def _part_map(self) -> dict[str, list[tuple[str, str]]]:
        """For each own class, the ``(whole, slot)`` pairs it is a part of, sorted."""
        view = self.schemaview
        parts: dict[str, set[tuple[str, str]]] = {}
        for whole in self.classes.values():
            for slot, range_ in owned_slots(view, [whole]):
                for part in view.class_descendants(range_):
                    parts.setdefault(str(part), set()).add((str(whole.name), slot))
        return {name: sorted(pairs) for name, pairs in parts.items()}

    def _ref(self, name: str) -> DocRef:
        """A link to the section of an own class or enum; code text for any other name."""
        return DocRef(text=name, anchor=self.anchors.get(name))

    def _iri_ref(self, iri: str) -> DocRef:
        own = self.iris.get(iri)
        if own is not None:
            return self._ref(own)
        return DocRef(text=self._curie(iri))

    def _curie(self, iri: str) -> str:
        return str(self.schemaview.namespaces().curie_for(iri) or iri)

    def _links_as_part(self, cls: ClassDefinition) -> list[DependenceLink]:
        iri = str(self.schemaview.get_uri(cls, expand=True))
        return [link for link in self.links if iri in link.part_classes]

    def _links_as_whole(self, cls: ClassDefinition) -> list[DependenceLink]:
        iri = str(self.schemaview.get_uri(cls, expand=True))
        return [link for link in self.links if iri in link.whole_classes]

    def _role(self, cls: ClassDefinition) -> ReferenceRole:
        """The aggregate role of a class: the first that holds (D-3)."""
        view = self.schemaview
        name = str(cls.name)
        if cls.mixin:
            return ReferenceRole.MIXIN
        if cls.abstract:
            if AGGREGATE_ROOT in view.class_ancestors(name):
                return ReferenceRole.ABSTRACT_ROOT
            return ReferenceRole.ABSTRACT
        if name in self.not_stored:
            return ReferenceRole.NOT_STORED
        if is_tenant_root(cls):
            return ReferenceRole.TENANT_ROOT
        if name in self.roots:
            if self._links_as_part(cls):
                return ReferenceRole.DEPENDENT_ROOT
            return ReferenceRole.ROOT
        if name in self.parts:
            return ReferenceRole.PART
        return ReferenceRole.NONE

    def _dependent_on(self, cls: ClassDefinition) -> list[DocLink]:
        found = {
            (self._iri_ref(whole).text, self._curie(str(link.pointer))): DocLink(
                link_target=self._iri_ref(whole), through=self._curie(str(link.pointer))
            )
            for link in self._links_as_part(cls)
            for whole in link.whole_classes
        }
        return [found[key] for key in sorted(found)]

    def _dependents(self, cls: ClassDefinition) -> list[DocRef]:
        found = {
            self._iri_ref(part).text: self._iri_ref(part)
            for link in self._links_as_whole(cls)
            for part in link.part_classes
        }
        return [found[key] for key in sorted(found)]

    def _part_of(self, cls: ClassDefinition) -> list[DocLink]:
        return [
            DocLink(link_target=self._ref(whole), through=slot)
            for whole, slot in self.parts.get(str(cls.name), [])
        ]

    # --- the view-models -----------------------------------------------------------------------

    def _slot(self, name: str, cls: ClassDefinition) -> DocSlot | None:
        slot: SlotDefinition = self.schemaview.induced_slot(name, cls.name)
        if is_internal(slot):
            return None
        return DocSlot(
            name=name,
            iri=self.uri(slot, expand=False),
            doc_range=self._ref(str(slot.range)),
            cardinality=self.cardinality(slot),
            description=slot.description,
            owned=is_owned(slot),
            loaded_graph=flag(slot, RpAnnotation.RP_LOADED_GRAPH),
            doc_mappings=mappings_of(slot),
        )

    def _key(self, name: str, view: SchemaView, cls: ClassDefinition) -> DocKey:
        key = unique_keys_of(view, str(cls.name))[name]
        return DocKey(
            key_name=name,
            key_slots=[str(slot) for slot in key.unique_key_slots],
            scoped=is_scoped(key),
        )

    def _workflow(self, cls: ClassDefinition) -> DocWorkflow | None:
        name = workflow_name_of(self.schemaview, str(cls.name))
        if name is None:
            return None
        workflow = self.workflows.get(name)
        if workflow is None:
            return DocWorkflow(name=name, found=False)
        return DocWorkflow(
            name=name,
            iri=workflow.id,
            found=True,
            initial_state=workflow.initial_state,
            states=list(workflow.workflow_states),
            assignable=bool(workflow.assignable),
            doc_transitions=[
                DocTransition(
                    from_state=transition.from_state,
                    to_state=transition.to_state,
                    transition_roles=list(transition.transition_roles),
                    comment_required=bool(transition.comment_required),
                    clears_assignees=bool(transition.clears_assignees),
                )
                for transition in workflow.workflow_transitions or []
            ],
        )

    def _doc_slots(self, cls: ClassDefinition) -> list[DocSlot]:
        slots = (self._slot(name, cls) for name in declared_slot_names(cls))
        return [slot for slot in slots if slot is not None]

    def _doc_keys(self, cls: ClassDefinition) -> list[DocKey]:
        view = self.schemaview
        names = sorted(unique_keys_of(view, str(cls.name)))
        return [self._key(name, view, cls) for name in names]

    def _role_dependents(self, cls: ClassDefinition, role: ReferenceRole) -> list[DocRef]:
        if role in (ReferenceRole.ROOT, ReferenceRole.DEPENDENT_ROOT):
            return self._dependents(cls)
        return []

    def _root_path(self, cls: ClassDefinition, role: ReferenceRole) -> str | None:
        if role == ReferenceRole.ROOT:
            return annotation_text(cls, RpAnnotation.RP_PATH)
        return None

    def _refuses_deletion(self, cls: ClassDefinition, role: ReferenceRole) -> bool:
        return role == ReferenceRole.ROOT and refuses_deletion(self.schemaview, str(cls.name))

    def doc_class(self, cls: ClassDefinition) -> DocClass:
        """The section of one class."""
        role = self._role(cls)
        return DocClass(
            name=str(cls.name),
            anchor=self.anchors[str(cls.name)],
            iri=self.uri(cls, expand=False),
            description=cls.description,
            parent=self._ref(str(cls.is_a)) if cls.is_a else None,
            mixins=[self._ref(str(mixin)) for mixin in cls.mixins],
            reference_role=role,
            doc_part_of=self._part_of(cls) if role == ReferenceRole.PART else [],
            dependent_on=self._dependent_on(cls) if role == ReferenceRole.DEPENDENT_ROOT else [],
            dependents=self._role_dependents(cls, role),
            root_path=self._root_path(cls, role),
            refuses_deletion=self._refuses_deletion(cls, role),
            keys=self._doc_keys(cls),
            workflow=self._workflow(cls),
            doc_mappings=mappings_of(cls),
            doc_slots=self._doc_slots(cls),
        )

    def doc_enum(self, enum: EnumDefinition) -> DocEnum:
        """The section of one enum."""
        return DocEnum(
            name=str(enum.name),
            anchor=self.anchors[str(enum.name)],
            iri=self.uri(enum, expand=False),
            description=enum.description,
            doc_values=[
                DocValue(
                    text=str(value.text), value_meaning=value.meaning, description=value.description
                )
                for value in enum.permissible_values.values()
            ],
        )

    def module(self, schema: SchemaDefinition) -> DocModule:
        """The fragment of the classes and enums ``schema`` defines."""
        carries = self.roles_module == schema.name
        return DocModule(
            header=f"Generated by rp-generate from {Path(str(schema.source_file)).name}; do not edit.",
            description=schema.description,
            default_prefix=_prefix_of(schema),
            doc_classes=[
                self.doc_class(cls)
                for cls in sorted(schema.classes.values(), key=lambda cls: cls.name)
            ],
            doc_enums=[
                self.doc_enum(enum)
                for enum in sorted(schema.enums.values(), key=lambda enum: enum.name)
            ],
            doc_roles=self.roles if carries else [],
        )

    def files(self, schemas: list[SchemaDefinition]) -> list[GeneratedFile]:
        """One ``<module>.adoc`` per schema that defines a class or an enum, or carries the roles."""
        env = environment(TEMPLATES)
        env.filters.update({"adoc_text": adoc_text, "adoc_cell": adoc_cell})
        template = env.get_template(TEMPLATE)
        return [
            GeneratedFile(
                name=f"{schema.name}.adoc", text=template.render(module=self.module(schema))
            )
            for schema in schemas
            if schema.classes or schema.enums or (self.roles and self.roles_module == schema.name)
        ]


def _prefix_of(schema: SchemaDefinition) -> str:
    return str(schema.default_prefix or schema.name)


def render(schema_path: Path) -> list[GeneratedFile]:
    """One ``<module>.adoc`` per module, beside the schema, that defines a class or an enum, or carries the roles."""
    generator = ToolkitDocGenerator(
        str(schema_path), directory="", importmap=metamodel_importmap(), mergeimports=False
    )
    schemas = own_schemas(generator.schemaview, schema_path.parent)
    return generator.files(sorted(schemas, key=lambda schema: schema.name))
