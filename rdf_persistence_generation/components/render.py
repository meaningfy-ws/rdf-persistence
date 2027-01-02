import json
from pathlib import Path

from linkml.generators.jsonschemagen import JsonSchemaGenerator
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.services.artifacts import COMPONENTS_FILE, SCHEMAS
from rdf_persistence.schema.services.schema import SERVED_SCHEMAS, load_schema, metamodel_importmap
from rdf_persistence.schema.services.schema_annotations import json_name
from rdf_persistence.schema.services.schema_structure import apply_defaults
from rdf_persistence_generation.components.forms import (
    retargeted,
    trimmed,
    with_typed_branches,
    with_write_forms,
)
from rdf_persistence_generation.components.properties import JsonSchema
from rdf_persistence_generation.config import toolkit_roots
from rdf_persistence_generation.exceptions import SchemaGenerationError
from rdf_persistence_generation.generated.rp_generation import GeneratedFile


def _name_conditions_as_json(view: SchemaView) -> None:
    """Give each slot of an ``exactly_one_of`` branch the JSON name of its property; LinkML takes the slot's (#1261)."""
    for name, cls in view.all_classes().items():
        for branch in cls.exactly_one_of:
            for slot, condition in branch.slot_conditions.items():
                condition.alias = json_name(view.induced_slot(slot, name))


def _generated(schema_path: Path) -> dict[str, JsonSchema]:
    generator = JsonSchemaGenerator(
        str(schema_path), importmap=metamodel_importmap(), include_null=False
    )
    apply_defaults(
        generator.schemaview, schema_path.parent, roots=toolkit_roots()
    )  # PD-8: the same view as the Python
    _name_conditions_as_json(generator.schemaview)
    definitions: dict[str, JsonSchema] = json.loads(generator.serialize())["$defs"]
    return definitions


def _declared(schema_path: Path) -> set[str]:
    """The classes and enums the file at ``schema_path`` declares, not those it imports."""
    declared = load_schema(schema_path).schema
    return {*declared.classes, *declared.enums}


def _refuse_import_of_a_later_schema(schema_path: Path, later: list[Path]) -> None:
    """Refuse a served schema that imports one listed after it in ``SERVED_SCHEMAS``.

    Raises:
        SchemaGenerationError: ``schema_path`` imports a served schema in ``later``; it names both.
    """
    view = load_schema(schema_path)
    imported = {*view.all_classes(), *view.all_enums()} - _declared(schema_path)
    for served in later:
        if imported & _declared(served):
            raise SchemaGenerationError(
                f"{schema_path.name} imports {served.name}, which SERVED_SCHEMAS lists after it: "
                "list a schema before the ones that import it"
            )


def _left_out(schema_path: Path) -> set[str]:
    """The classes and enums that another served schema than ``schema_path`` publishes.

    The service merges the files of the served schemas and refuses a name in two of them (PD-10).
    A served schema leaves out what a served schema listed before it generates (its imports of
    another served schema, and of a metamodel module both import), except a class it declares
    itself: a class two served schemas declare stays in both files, so the merge refuses it. A
    schema that is not served leaves out everything the served schemas declare.

    Raises:
        SchemaGenerationError: The schema imports a served schema listed after it.
    """
    resolved = [served.resolve() for served in SERVED_SCHEMAS]
    if schema_path.resolve() not in resolved:
        return {name for served in SERVED_SCHEMAS for name in _declared(served)}
    position = resolved.index(schema_path.resolve())
    _refuse_import_of_a_later_schema(schema_path, list(SERVED_SCHEMAS[position + 1 :]))
    earlier = {name for served in SERVED_SCHEMAS[:position] for name in _generated(served)}
    return earlier - _declared(schema_path)


def render(schema_path: Path) -> list[GeneratedFile]:
    """``openapi-components.json``: the component schema of every class of the schema, by name.

    A class that another served schema publishes is left out (see ``_left_out``).
    """
    view = load_schema(schema_path)
    left_out = _left_out(schema_path)
    generated = _generated(schema_path)
    schemas = {
        name: retargeted(
            with_typed_branches(view, name, trimmed(view, name, definition), generated)
        )
        for name, definition in sorted(generated.items())
        if name not in left_out
    }
    schemas = with_write_forms(view, schema_path.parent, schemas)
    text = json.dumps({SCHEMAS: schemas}, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    return [GeneratedFile(name=COMPONENTS_FILE, text=text)]
