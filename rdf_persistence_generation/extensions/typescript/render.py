from collections.abc import Mapping
from pathlib import Path

from rdf_persistence_generation.extensions.typescript.files import with_index
from rdf_persistence_generation.extensions.typescript.generator import generator as generator_of
from rdf_persistence_generation.extensions.typescript.owners import (
    imported_from_owners,
    importing,
)
from rdf_persistence_generation.extensions.typescript.served import (
    importing_toolkit,
    refuse_clashes,
    shared_modules,
    with_served,
)
from rdf_persistence_generation.generated.rp_generation import GeneratedFile


def _module_files(schema_path: Path) -> list[GeneratedFile]:
    return generator_of(schema_path).module_files()


def render(
    schema_path: Path,
    *,
    folder: Path | None = None,
    owners: Mapping[str, Path] | None = None,
    toolkit: Path | None = None,
    owns_toolkit: bool = False,
) -> list[GeneratedFile]:
    """The TypeScript files of the schema at ``schema_path`` plus the types of every served schema.

    A consumer's API carries the service types (``rp_service`` and the other served schemas, PD-10),
    so they are written beside the modules the schema imports, in the order of ``SERVED_SCHEMAS``;
    the index exports every module once.

    A module whose ``python_package`` is a key of ``owners`` (the packages of the project's other
    targets that write TypeScript, to their folders) gets no file here: the modules that use it
    import it from the owner's folder, relative to ``folder``, this target's own.

    With ``toolkit`` (the folder of the project's one owner of the toolkit's shared modules), the
    owner (``owns_toolkit``) also writes every shared module its schema does not import, and any
    other target writes none of them and imports them from ``toolkit``, relative to ``folder``.

    Raises:
        SchemaGenerationError: When the schema defines a module or type named like one of the served
            schemas, which both would be exported by ``index.ts``.
    """
    generator = generator_of(schema_path)
    refuse_clashes(generator, schema_path)
    modules = generator.modules()
    if folder is not None and owners:  # no folder or no owner: every module is copied
        modules = importing(modules, imported_from_owners(generator, owners, folder))
    if toolkit is None:
        return with_index(with_served(modules))
    if owns_toolkit:
        by_name = {module.name: module for module in modules}
        for module in shared_modules():
            by_name.setdefault(module.name, module)
        return with_index(with_served(sorted(by_name.values(), key=lambda m: m.name)))
    if folder is None:  # no folder to be relative to: nothing to import from
        return with_index(with_served(modules))
    return with_index(importing_toolkit(modules, toolkit, folder))
