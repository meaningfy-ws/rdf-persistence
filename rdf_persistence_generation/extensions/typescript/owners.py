import posixpath
from collections.abc import Mapping
from pathlib import Path

from rdf_persistence_generation.extensions.typescript.generator import ToolkitTypescriptGenerator
from rdf_persistence_generation.generated.rp_generation import TsImport, TsModule
from rdf_persistence_generation.schema_reading import python_package_of


def specifier(owner: Path, module: str, folder: Path) -> str:
    """The path of ``module`` in ``owner``'s folder as ``folder``'s files import it (PD-4)."""
    spec = posixpath.relpath((owner / module).as_posix(), folder.as_posix())
    return spec if spec.startswith(".") else f"./{spec}"


def imported_from_owners(
    generator: ToolkitTypescriptGenerator, owners: Mapping[str, Path], folder: Path
) -> dict[str, str]:
    """The specifier of each module another target writes as TypeScript, by module name (PD-3).

    A module is another target's when its ``python_package`` is a key of ``owners`` and is not the
    root schema's own.
    """
    own_package = python_package_of(generator.schemaview.schema)
    specifiers = {}
    for schema in generator.schemaview.schema_map.values():
        package = python_package_of(schema)
        if package is not None and package in owners and package != own_package:
            specifiers[schema.name] = specifier(owners[package], schema.name, folder)
    return specifiers


def importing(modules: list[TsModule], specifiers: Mapping[str, str]) -> list[TsModule]:
    """``modules`` without the imported ones, and the others' imports of them pointed at their owners."""
    kept = [module for module in modules if module.name not in specifiers]
    return [
        module.replaced(
            imports=sorted(
                (
                    TsImport(module=specifiers.get(item.module, item.module), names=item.names)
                    for item in module.imports
                ),
                key=lambda item: item.module,
            )
        )
        for module in kept
    ]
