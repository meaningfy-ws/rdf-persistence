from linkml_runtime.linkml_model.meta import ClassDefinition, SchemaDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.access.domain.generated.rp_access import RoleDefinition
from rdf_persistence.collaboration.domain.generated.rp_workflow import Workflow
from rdf_persistence.core.domain.generated.rp_core import ModuleKind, RpAnnotation
from rdf_persistence.schema.services.schema_annotations import annotation, workflow_name_of
from rdf_persistence.schema.services.schema_roots import owned_slots
from rdf_persistence_generation.extensions.asciidoc.text import text_of
from rdf_persistence_generation.generated.rp_generation import DocRole, DocTransition, DocWorkflow


def roles(
    definitions: list[RoleDefinition],
    own: list[SchemaDefinition],
    workflows: dict[str, Workflow],
    view: SchemaView,
) -> tuple[list[DocRole], str | None]:
    """The rows of the roles table and the name of the module that carries it (D-9)."""
    if not definitions:
        return [], None
    rows = [
        DocRole(
            role=definition.role,
            level=text_of(definition.level),
            actions=[text_of(action) for action in definition.actions],
            role_transitions=role_transitions(workflows, definition.role),
        )
        for definition in definitions
    ]
    return rows, _access_module(own, view)


def _access_module(own: list[SchemaDefinition], view: SchemaView) -> str:
    access = sorted(
        str(schema.name)
        for schema in own
        if annotation(schema, RpAnnotation.MODULE_KIND) == ModuleKind.ACCESS.value
    )
    return access[0] if access else str(view.schema.name)


def role_transitions(workflows: dict[str, Workflow], role: str) -> list[DocTransition]:
    return [
        DocTransition(
            from_state=transition.from_state,
            to_state=transition.to_state,
            of_workflow=name,
        )
        for name, workflow in sorted(workflows.items())
        for transition in workflow.workflow_transitions or []
        if role in transition.transition_roles
    ]


def workflow(
    view: SchemaView, workflows: dict[str, Workflow], cls: ClassDefinition
) -> DocWorkflow | None:
    name = workflow_name_of(view, str(cls.name))
    if name is None:
        return None
    found = workflows.get(name)
    if found is None:
        return DocWorkflow(name=name, found=False)
    return DocWorkflow(
        name=name,
        iri=found.id,
        found=True,
        initial_state=found.initial_state,
        states=list(found.workflow_states),
        assignable=bool(found.assignable),
        doc_transitions=_doc_transitions(found),
    )


def _doc_transitions(found: Workflow) -> list[DocTransition]:
    return [
        DocTransition(
            from_state=transition.from_state,
            to_state=transition.to_state,
            transition_roles=list(transition.transition_roles),
            comment_required=bool(transition.comment_required),
            clears_assignees=bool(transition.clears_assignees),
        )
        for transition in found.workflow_transitions or []
    ]


def part_map(
    view: SchemaView, classes: dict[str, ClassDefinition]
) -> dict[str, list[tuple[str, str]]]:
    """For each own class, the ``(whole, slot)`` pairs it is a part of, sorted."""
    parts: dict[str, set[tuple[str, str]]] = {}
    for whole in classes.values():
        for slot, range_ in owned_slots(view, [whole]):
            for part in view.class_descendants(range_):
                parts.setdefault(str(part), set()).add((str(whole.name), slot))
    return {name: sorted(pairs) for name, pairs in parts.items()}
