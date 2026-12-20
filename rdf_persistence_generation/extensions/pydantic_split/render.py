"""Render one module per schema module, and the package marker that completes a cycle (PD-1 to PD-7)."""

from dataclasses import dataclass
from pathlib import Path

from linkml.generators.pydanticgen.pydanticgen import MetadataMode, SplitMode

from rdf_persistence.schema.services.schema import load_schema, metamodel_importmap
from rdf_persistence.schema.services.schema_slots import is_toolkit_schema, own_schemas
from rdf_persistence.schema.services.schema_structure import apply_defaults
from rdf_persistence_generation.config import toolkit_roots
from rdf_persistence_generation.extensions.pydantic_split.generator import SplitPydanticGenerator
from rdf_persistence_generation.generated.rp_generation import GeneratedFile
from rdf_persistence_generation.module_cycles import (
    analyse,
    deferred_by_module,
    modules_in_cycles,
)
from rdf_persistence_generation.pydantic_members import Members, members_of_run
from rdf_persistence_generation.schema_reading import generated_schemas, python_package_of
from rdf_persistence_generation.technical_checks import refuse_unsupported_extensions

TEMPLATE_DIR = Path(__file__).parents[2] / "templates" / "pydantic"
INIT = "__init__.py"
INIT_DOC = "Completes the classes of the modules that import each other (rp-generate)."


@dataclass(frozen=True)
class _Run:
    """What every module's generator of one render shares: the folder, the root's package and the run's members (D-2).

    The members are the whole run's: a module's own view would miss one declared in a module that imports it.
    """

    folder: Path
    root_package: str | None
    members: Members


def _generator(
    path: Path,
    mode: SplitMode,
    run: _Run,
    deferred: dict[str, tuple[str, ...]] | None = None,
) -> SplitPydanticGenerator:
    """The generator of one module; ``deferred`` is None outside a cycle, else the names it defers per source module (PD-5)."""
    folder = run.folder
    generator = SplitPydanticGenerator(
        str(path),
        importmap=metamodel_importmap(),
        template_dir=TEMPLATE_DIR,
        metadata_mode=MetadataMode.NONE,
        emit_metadata=False,
        split=True,
        split_mode=mode,
        toolkit=is_toolkit_schema(folder, roots=toolkit_roots()),
        folder=folder.resolve(),
        root_package=run.root_package,
        deferred=deferred or {},
        in_cycle=deferred is not None,
        members=run.members,
    )
    apply_defaults(generator.schemaview, folder, roots=toolkit_roots())
    return generator


def render(schema_path: Path) -> list[GeneratedFile]:
    """Generate one module per schema module beside ``schema_path`` that its package holds, and an empty package marker.

    A consumer's root module imports every class of the closure, so it is the one place a consumer
    can import any class from; every other module imports only what its classes use. A module
    naming another package than the root's is left to the target that generates it (PD-1). On the
    toolkit's run, a root that shares its folder with such modules (a theme target's) re-exports no
    class of another theme: without classes of its own it writes no module, with some it imports
    only what it uses (PD-5).
    """
    folder = schema_path.parent
    view = load_schema(schema_path)
    root_package = python_package_of(view.schema)
    generated = generated_schemas(view, folder)
    refuse_unsupported_extensions(view, folder)  # PD-2, PD-2a: before anything is rendered
    shared = is_toolkit_schema(folder, roots=toolkit_roots()) and len(generated) < len(
        own_schemas(view, folder)
    )
    wanted = [
        (Path(str(schema.source_file)), schema)
        for schema in generated
        if not (
            shared
            and Path(str(schema.source_file)).resolve() == schema_path.resolve()
            and not schema.classes
        )
    ]
    run = _Run(
        folder, root_package, members_of_run(view)
    )  # D-2: the whole run's view, never a module's own
    first: dict[str, tuple[Path, SplitMode, str]] = {}  # pass 1: name -> (schema, mode, text)
    for path, _ in wanted:
        is_root = path.resolve() == schema_path.resolve()
        mode = SplitMode.FULL if is_root and not shared else SplitMode.AUTO
        generator = _generator(path, mode, run)
        name = generator.generate_module_import(generator.schema).lstrip(".")
        first[name] = (path, mode, generator.serialize())
    analysis = analyse({name: text for name, (_, _, text) in first.items()})  # PD-1 to PD-3
    deferred = deferred_by_module(analysis)
    modules, classes = _second_pass(first, modules_in_cycles(analysis), deferred, run)
    modules.append(GeneratedFile(name=INIT, text=_package_init(deferred, classes)))
    return sorted(modules, key=lambda module: module.name)


def _second_pass(
    first: dict[str, tuple[Path, SplitMode, str]],
    in_cycles: frozenset[str],
    deferred: dict[str, dict[str, tuple[str, ...]]],
    run: _Run,
) -> tuple[list[GeneratedFile], dict[str, list[str]]]:
    """The files of pass 1, the modules of a cycle re-rendered with their deferred names (PD-7), and their classes."""
    modules: list[GeneratedFile] = []
    classes: dict[str, list[str]] = {}
    for name, (path, mode, text) in first.items():
        if name in in_cycles:
            generator = _generator(path, mode, run, deferred.get(name, {}))
            text = generator.serialize()
            classes[name] = generator.class_names
        modules.append(GeneratedFile(name=f"{name}.py", text=text))
    return modules, classes


def _package_init(
    deferred: dict[str, dict[str, tuple[str, ...]]], classes: dict[str, list[str]]
) -> str:
    """The ``__init__.py`` of a target: empty, or with a cycle the text that binds the deferred names and rebuilds (PD-6)."""
    if not classes:
        return ""
    names = sorted(classes)
    lines = [f'"""{INIT_DOC}"""', ""]
    lines += [f"from . import {name} as _{name}" for name in names]
    lines.append("")
    for name in names:
        bound = sorted(
            (n, source) for source, found in deferred.get(name, {}).items() for n in found
        )
        lines += [f'setattr(_{name}, "{n}", _{source}.{n})' for n, source in bound]
    lines.append("")
    lines += [f"_{name}.{each}.model_rebuild()" for name in names for each in classes[name]]
    return "\n".join(lines) + "\n"
