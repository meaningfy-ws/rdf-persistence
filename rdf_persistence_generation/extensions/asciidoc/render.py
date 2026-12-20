from pathlib import Path

from rdf_persistence.schema.services.schema import metamodel_importmap
from rdf_persistence.schema.services.schema_slots import own_schemas
from rdf_persistence_generation.extensions.asciidoc.generator import ToolkitDocGenerator
from rdf_persistence_generation.generated.rp_generation import GeneratedFile


def render(schema_path: Path) -> list[GeneratedFile]:
    """One ``<module>.adoc`` per module, beside the schema, that defines a class or an enum, or carries the roles."""
    generator = ToolkitDocGenerator(
        str(schema_path), directory="", importmap=metamodel_importmap(), mergeimports=False
    )
    schemas = own_schemas(generator.schemaview, schema_path.parent)
    return generator.files(sorted(schemas, key=lambda schema: schema.name))
