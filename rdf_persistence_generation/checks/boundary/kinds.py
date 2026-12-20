from linkml_runtime.linkml_model.meta import ClassDefinition, SchemaDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import ModuleKind, RpAnnotation
from rdf_persistence.schema.services.schema_annotations import annotation

VALUE = ModuleKind.VALUE.value
NEVER_STORED = (ModuleKind.TECHNICAL.value, VALUE)  # the kinds whose classes no root owns


def kind_of(schema: SchemaDefinition) -> str | None:
    return annotation(schema, RpAnnotation.MODULE_KIND)


def technical_classes(schemas: list[SchemaDefinition]) -> list[ClassDefinition]:
    """The classes that are never stored: those of the modules annotated ``module_kind: technical`` or ``value``.

    The name stays for the callers that read it as "exempt from the stored-class rules" (D-1); a class is
    told apart by object, not by name.
    """
    return [
        cls
        for schema in schemas
        if kind_of(schema) in NEVER_STORED
        for cls in schema.classes.values()
    ]


def is_technical(schema: SchemaDefinition) -> bool:
    return annotation(schema, RpAnnotation.MODULE_KIND) == ModuleKind.TECHNICAL.value


def never_stored_homes(view: SchemaView) -> dict[str, tuple[str, str]]:
    """Class name to (module name, module kind) for every class of a technical or value module of the view.

    Read over the whole import closure, not one target's own modules: a value module in a folder of its
    own is another target's, yet a stored class must not hold its classes either (D-2).
    """
    view.imports_closure()
    return {
        str(cls.name): (str(schema.name), str(kind_of(schema)))
        for schema in view.schema_map.values()
        if kind_of(schema) in NEVER_STORED
        for cls in schema.classes.values()
    }
