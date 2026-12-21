from collections.abc import Sequence
from functools import cache
from pathlib import Path

from rdf_persistence.schema.services.schema import SERVED_SCHEMAS, load_schema
from rdf_persistence.schema.services.schema_slots import own_schemas
from rdf_persistence.schema.services.vocabulary import METAMODEL
from rdf_persistence_generation.exceptions import SchemaGenerationError
from rdf_persistence_generation.extensions.typescript.files import (
    CLIENT_MODULE,
    FAKE_MODULE,
    REACT_MODULE,
    SERVICE_MODULE,
    file,
)
from rdf_persistence_generation.extensions.typescript.generator import (
    ToolkitTypescriptGenerator,
)
from rdf_persistence_generation.extensions.typescript.generator import (
    generator as generator_of,
)
from rdf_persistence_generation.extensions.typescript.owners import specifier
from rdf_persistence_generation.extensions.typescript.types import family_name
from rdf_persistence_generation.generated.rp_generation import GeneratedFile, TsImport, TsModule


def _clashes(generator: ToolkitTypescriptGenerator, folder: Path) -> list[str]:
    """The modules and types of the schemas kept in ``folder`` whose names the served types reserve."""
    served = [load_schema(path).schema for path in SERVED_SCHEMAS]
    reserved_modules = {
        SERVICE_MODULE,
        CLIENT_MODULE,
        FAKE_MODULE,
        REACT_MODULE,
        *(schema.name for schema in served),
    }
    reserved = {name for schema in served for name in (*schema.classes, *schema.enums)}
    found = []
    for schema in own_schemas(generator.schemaview, folder):
        if schema.name in reserved_modules:
            found.append(f"module {schema.name}")
        found += [
            f"{name} ({schema.name})"
            for name in (*schema.classes, *schema.enums)
            if name in reserved
        ]
    return found


def _family_clashes(generator: ToolkitTypescriptGenerator) -> list[str]:
    """The declared classes and enums named like the family type of a served root (D-9)."""
    view = generator.schemaview
    declared = {
        generator.name(element): schema.name
        for schema in view.schema_map.values()
        for element in (*schema.classes.values(), *schema.enums.values())
    }
    return [
        f"{name} ({declared[name]}) is the family type of {root}"
        for root in generator.families
        if (name := family_name(generator.name(view.get_class(root)))) in declared
    ]


def refuse_clashes(generator: ToolkitTypescriptGenerator, schema_path: Path) -> None:
    """Raise when a declared name is one the served types or a family type reserve."""
    if not _is_served(schema_path) and (
        clashes := _clashes(generator, schema_path.resolve().parent)
    ):
        raise SchemaGenerationError(
            f"{', '.join(clashes)}: reserved by the served types ({SERVICE_MODULE}.ts and its kin); rename"
        )
    if clashes := _family_clashes(generator):
        raise SchemaGenerationError(f"{'; '.join(clashes)}; rename the declared name")


def _is_served(schema_path: Path) -> bool:
    return schema_path.resolve() in {path.resolve() for path in SERVED_SCHEMAS}


@cache
def _shared(
    metamodel: Path, served: tuple[Path, ...]
) -> tuple[tuple[TsModule, ...], tuple[str, ...]]:
    """The shared modules and the names that stand for the toolkit's shared files (PD-3), built once."""
    served_names, served_modules = _served_modules(served)
    by_name = {m.name: m for m in generator_of(metamodel).modules() if m.name not in served_names}
    for built in served_modules:
        for module in built:
            if module.name not in served_names:
                by_name.setdefault(module.name, module)
    modules = tuple(by_name[name] for name in sorted(by_name))
    return modules, tuple(sorted({*by_name, *served_names, SERVICE_MODULE}))


def shared_modules() -> tuple[TsModule, ...]:
    """The toolkit's shared modules: the metamodel's and the served schemas' other modules (PD-3).

    The metamodel's render wins when both yield a module of the same name.
    """
    return _shared(METAMODEL, tuple(SERVED_SCHEMAS))[0]


def _shared_names() -> tuple[str, ...]:
    """The names of the shared modules, of the served schemas and ``SERVICE_MODULE`` (PD-3)."""
    return _shared(METAMODEL, tuple(SERVED_SCHEMAS))[1]


def importing_toolkit(modules: list[TsModule], toolkit: Path, folder: Path) -> list[GeneratedFile]:
    """The files of ``modules`` without the shared ones, their imports of those pointed at ``toolkit`` (PD-5)."""
    served_names, _ = _served_modules(tuple(SERVED_SCHEMAS))
    shared = set(_shared_names())
    files = []
    for module in modules:
        if module.name in shared:
            continue
        module = _pointing_at_merged(module, served_names)
        imports = sorted(
            (
                TsImport(
                    module=specifier(toolkit, item.module, folder)
                    if item.module in shared
                    else item.module,
                    names=item.names,
                )
                for item in module.imports
            ),
            key=lambda item: item.module,
        )
        files.append(file(module.replaced(imports=imports)))
    return files


@cache
def _served_modules(
    served: tuple[Path, ...],
) -> tuple[tuple[str, ...], tuple[tuple[TsModule, ...], ...]]:
    """The names of the ``served`` schemas and, for each, its TypeScript modules, built once per process.

    They depend only on ``SERVED_SCHEMAS`` (the argument, so the cache follows it), never on the
    target, so every render of a generation reuses them (D-9); tuples keep a caller from changing
    the cached value.
    """
    names = tuple(load_schema(path).schema.name for path in served)
    return names, tuple(tuple(generator_of(path).modules()) for path in served)


def with_served(modules: list[TsModule]) -> list[GeneratedFile]:
    """``modules`` and the served schemas' modules; the served schemas' own types share one file.

    The file is named ``SERVICE_MODULE`` (``rp_service``) whichever schema is served first, and holds
    the types of every served schema in ``SERVED_SCHEMAS`` order, so splitting the service schema
    changes neither its name nor the order of its types (TC-07).
    """
    served_names, served_modules = _served_modules(tuple(SERVED_SCHEMAS))
    by_name = {m.name: m for m in modules if m.name not in served_names}
    own: list[TsModule] = []
    for name, built in zip(served_names, served_modules, strict=True):
        for module in built:
            if module.name == name:
                own.append(module)
            elif module.name not in served_names:
                by_name.setdefault(module.name, module)
    if own:
        by_name[SERVICE_MODULE] = _merged(own, served_names)
    return [file(_pointing_at_merged(by_name[name], served_names)) for name in sorted(by_name)]


def _pointing_at_merged(module: TsModule, served_names: Sequence[str]) -> TsModule:
    """``module`` with each import of a served schema's module pointed at ``SERVICE_MODULE``.

    A served schema has no file of its own (its types are in the merged one), so an import of
    ``./<served schema>`` would name a file that is not written (D-10).
    """
    if not any(item.module in served_names for item in module.imports):
        return module
    imports: dict[str, set[str]] = {}
    for item in module.imports:
        source = SERVICE_MODULE if item.module in served_names else item.module
        imports.setdefault(source, set()).update(item.names)
    return module.replaced(
        imports=[
            TsImport(module=source, names=sorted(names))
            for source, names in sorted(imports.items())
        ]
    )


def _merged(modules: list[TsModule], served_names: Sequence[str]) -> TsModule:
    """One module named ``SERVICE_MODULE``, with the enums and interfaces of all in order."""
    return TsModule(
        name=SERVICE_MODULE,
        enums=[e for module in modules for e in module.enums],
        interfaces=[i for module in modules for i in module.interfaces],
        unions=[u for module in modules for u in module.unions],
        imports=_merged_imports(modules, served_names),
    )


def _merged_imports(modules: list[TsModule], served_names: Sequence[str]) -> list[TsImport]:
    """The imports of all ``modules`` in one list, without those of the served schemas' own modules."""
    imports: dict[str, set[str]] = {}
    for module in modules:
        for item in module.imports:
            imports.setdefault(item.module, set()).update(item.names)
    return [
        TsImport(module=source, names=sorted(names))
        for source, names in sorted(imports.items())
        if source not in served_names
    ]
