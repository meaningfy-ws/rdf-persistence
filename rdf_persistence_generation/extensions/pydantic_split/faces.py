"""The face a consumer's generated module imports a toolkit technical class from (D-5, DEC-9)."""

from linkml.generators.pydanticgen.template import Imports
from linkml_runtime.linkml_model.meta import SchemaDefinition

from rdf_persistence_generation.extensions.pydantic_split.aliases import (
    drop_imports,
    reroute_imports,
)
from rdf_persistence_generation.extensions.pydantic_split.modules import (
    public_package,
    target_module,
)
from rdf_persistence_generation.library_interface import SERVICE_FACE
from rdf_persistence_generation.technical_checks import api_names


def face_of(schema: SchemaDefinition) -> str:
    """The face a toolkit technical class of ``schema`` is imported from: the service face for the api theme, else the root."""
    return (
        SERVICE_FACE if target_module(schema).startswith(f"{SERVICE_FACE}.") else public_package()
    )


def face_imports(imports: Imports, unexported: set[str]) -> None:
    """Import no unexported name from either face; a name the service face does not list comes from the root."""
    for face in (public_package(), SERVICE_FACE):
        drop_imports(imports, unexported, only=face)
    reroute_imports(imports, source=SERVICE_FACE, keep=api_names(), target=public_package())
