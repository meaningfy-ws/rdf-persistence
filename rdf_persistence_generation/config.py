"""Read the ``[tool.rp-generate]`` table or array of tables (PD-18) into GenerationTarget models."""

import functools
import posixpath
import tomllib
from argparse import Namespace
from importlib import resources
from pathlib import Path

from pydantic import ValidationError

from rdf_persistence.schema.services.schema import PACKAGE_DIR, load_schema
from rdf_persistence.schema.services.schema_annotations import annotation_text
from rdf_persistence.schema.services.vocabulary import METAMODEL
from rdf_persistence_generation.exceptions import ConfigError
from rdf_persistence_generation.generated.rp_generation import (
    CliFlag,
    GenerationAnnotation,
    GenerationTarget,
)

GENERATOR_PACKAGE = "rdf_persistence_generation"
GENERATOR_DIR = Path(str(resources.files(GENERATOR_PACKAGE))).resolve()
# The folders whose schemas are the toolkit's own (PD-5); read only through ``toolkit_roots()``, so a test patches this one constant.
TOOLKIT_ROOTS = (PACKAGE_DIR, GENERATOR_DIR)


def toolkit_roots() -> tuple[Path, ...]:
    """The folders whose schemas are the toolkit's own (PD-5, PD-7).

    Passed as ``roots=`` at every call of ``is_toolkit_schema``, ``apply_defaults`` and
    ``generation_view``, since the library knows only itself.
    """
    return TOOLKIT_ROOTS


# The root of the combined metamodel: its closure holds every domain module, so on the toolkit's own
# run it is the one target whose roots are checked against `migrations` and written to the lock (PD-4).
METAMODEL_ROOT = METAMODEL.name
# The project file every target is read from; the steps and the freshness plugin both name it here, since
# the pipeline cannot import the plugin (it needs ``pytest``).
PYPROJECT = "pyproject.toml"
# The converter's file names, which the docs step and the manifest read the same files by (DEC-5, DEC-6).
ROLES_SUFFIX = ".roles.yaml"  # the file is ``<root name>.roles.yaml``, beside the root schema
WORKFLOWS_FOLDER = "workflows/"
WORKFLOWS_SUFFIX = ".workflow.yaml"  # the file is ``workflows/<workflow name>.workflow.yaml``
NOT_PLAIN_NAMES = ("", ".", "..")  # what a path component can be without naming a file
PATH_SEPARATORS = ("/", "\\")


def is_plain_name(name: str) -> bool:
    """Whether ``name`` can be one file's name: not empty, ``.`` or ``..``, and no path separator."""
    return name not in NOT_PLAIN_NAMES and not any(sep in name for sep in PATH_SEPARATORS)


GENERATION_MODEL = GENERATOR_DIR / "model" / "rp_generation.yaml"
TARGET_CLASS = "GenerationTarget"


@functools.cache
def cli_flags() -> tuple[CliFlag, ...]:
    """The flags of ``rp-generate``: each slot of GenerationTarget that carries a ``cli_flag`` annotation."""
    slots = load_schema(GENERATION_MODEL).class_induced_slots(TARGET_CLASS)
    return tuple(
        CliFlag(option=option, field=str(slot.name))
        for slot in slots
        if (option := annotation_text(slot, GenerationAnnotation.CLI_FLAG))
    )


def _files_ending(folder: Path, suffix: str) -> list[Path]:
    """The files of ``folder`` whose names end in ``suffix``, sorted; none when it is no folder."""
    return sorted(p for p in folder.glob(f"*{suffix}") if p.is_file()) if folder.is_dir() else []


def workflow_files(schema_path: Path) -> list[Path]:
    """The workflow files of a schema: those beside it, then those under its ``workflows/`` folder (DEC-5).

    Never read: the ``behaviour`` check refuses the hand-written ones (D-3). Each group is sorted; files only, no recursion.
    """
    folder = schema_path.parent
    return [
        *_files_ending(folder, WORKFLOWS_SUFFIX),
        *_files_ending(folder / WORKFLOWS_FOLDER, WORKFLOWS_SUFFIX),
    ]


def roles_files(schema_path: Path) -> list[Path]:
    """The roles files beside a schema, sorted; files only, no recursion (DEC-6)."""
    return _files_ending(schema_path.parent, ROLES_SUFFIX)


def python_folder(target: GenerationTarget) -> Path:
    """The Python output folder of ``target``, relative to the folder of the ``pyproject.toml``."""
    return Path(target.python or target.package.replace(".", "/"))


def migrations_folder(target: GenerationTarget) -> Path | None:
    """The migrations folder of ``target``, relative to the folder of the ``pyproject.toml``; ``None`` when it sets none."""
    return Path(target.migrations) if target.migrations else None


def _given_flags(flags: Namespace) -> dict[str, str]:
    return {
        f.field: getattr(flags, f.field)
        for f in cli_flags()
        if getattr(flags, f.field, None) is not None
    }


def _problems(error: ValidationError) -> str:
    """The errors of a validation, naming TOML keys rather than model fields."""
    return "; ".join(
        f"{'.'.join(str(part) for part in e['loc'])}: {e['msg']}" for e in error.errors()
    )


def _refuse_unusable(rows: int, given: dict[str, str], project: Path) -> None:
    """Flags override the keys of the only row; with no row they make the target; with several
    rows any flag is an error naming it."""
    if rows > 1 and given:
        names = ", ".join(f.option for f in cli_flags() if f.field in given)
        raise ConfigError(
            f"{names} cannot be used with {rows} [[tool.rp-generate]] entries in {project}"
        )
    if not rows and not {"schema_file", "package"} <= given.keys():
        raise ConfigError(
            f"no [tool.rp-generate] entry in {project}, and no --schema and --package flags"
        )


def toml_key(field: str) -> str:
    """The TOML key of a model field: its alias, or its own name when it has none."""
    return GenerationTarget.model_fields[field].alias or field


def _refuse_field_names(row: dict[str, object]) -> None:
    """A row naming a field whose TOML key (its alias) differs is refused as an extra input."""
    for key in row:
        field = GenerationTarget.model_fields.get(key)
        if field is not None and field.alias not in (None, key):
            raise ConfigError(f"invalid entry: {key}: Extra inputs are not permitted")


def _refuse_toolkit_owner(targets: list[GenerationTarget], project: Path) -> None:
    """PD-2: the toolkit's TypeScript has one owner among the entries that write TypeScript, and
    no two entries write into the same folder."""
    for target in targets:
        if target.toolkit_typescript and not target.typescript:
            raise ConfigError(
                f"{target.schema_file}: toolkit-typescript needs typescript on the same "
                f"[[tool.rp-generate]] entry in {project}"
            )
    writers = [t for t in targets if t.typescript]
    _refuse_owner_count(writers, project)
    _refuse_shared_folder(writers, project)


def _refuse_client_folder(targets: list[GenerationTarget], project: Path) -> None:
    """A folder given to ``typescript-client`` is a relative path: the form of ``typescript``.

    Checked first, so ``""`` is refused here and not read as an absent key.
    """
    for target in targets:
        folder = target.typescript_client
        if not isinstance(folder, str):
            continue
        segments = folder.split("/")
        if (
            folder.startswith("/")
            or any(c in folder for c in ("\\", ":"))
            or any(s in ("", ".", "..") for s in segments)
        ):
            raise ConfigError(
                f"{target.schema_file}: typescript-client is true or a relative folder path "
                f"(not {folder!r}) in {project}"
            )


def _refuse_client_owner(targets: list[GenerationTarget], project: Path) -> None:
    """The typed client's runtime key sits on one entry: one that writes TypeScript and, among
    several writers, owns the toolkit's TypeScript."""
    if not any(t.typescript_client for t in targets):
        return
    keyed = [t for t in targets if t.typescript_client]
    for target in keyed:
        if not target.typescript:
            raise ConfigError(
                f"{target.schema_file}: typescript-client needs typescript on the same "
                f"[[tool.rp-generate]] entry in {project}"
            )
    if len(keyed) > 1:
        names = ", ".join(t.schema_file for t in keyed)
        raise ConfigError(f"typescript-client is set on {names} in {project}: set it on one")
    _refuse_client_off_the_owner(keyed[0], targets, project)


def _refuse_react_owner(targets: list[GenerationTarget], project: Path) -> None:
    """The React layer's key rides on the typed client: an entry with it also has ``typescript-client``."""
    for target in targets:
        if target.react_layer and not target.typescript_client:
            raise ConfigError(
                f"{target.schema_file}: react-layer needs typescript-client on the same "
                f"[[tool.rp-generate]] entry in {project}"
            )


def _refuse_client_off_the_owner(
    target: GenerationTarget, targets: list[GenerationTarget], project: Path
) -> None:
    """Among several TypeScript entries the key goes on the one that owns the toolkit's."""
    if sum(1 for t in targets if t.typescript) > 1 and not target.toolkit_typescript:
        raise ConfigError(
            f"{target.schema_file}: typescript-client goes on the entry with "
            f"toolkit-typescript = true in {project}, whose folder holds rp_service.ts"
        )


def _refuse_owner_count(writers: list[GenerationTarget], project: Path) -> None:
    """Of the entries that write TypeScript, exactly one owns the toolkit's when there are several."""
    owners = [t.schema_file for t in writers if t.toolkit_typescript]
    if len(writers) > 1 and not owners:
        names = ", ".join(t.schema_file for t in writers)
        raise ConfigError(
            f"{names} write TypeScript in {project}: set toolkit-typescript = true on the one "
            "whose folder holds the toolkit's types (rp_core.ts, rp_service.ts, ...); the others "
            "import them from it"
        )
    if len(owners) > 1:
        raise ConfigError(
            f"toolkit-typescript is set on {', '.join(owners)} in {project}: set it on one"
        )


def _refuse_shared_folder(writers: list[GenerationTarget], project: Path) -> None:
    """No two entries write TypeScript into the same folder (compared as normalised paths)."""
    by_folder: dict[str, list[str]] = {}
    for target in writers:
        folder = posixpath.normpath(str(target.typescript))
        by_folder.setdefault(folder, []).append(target.schema_file)
    for folder, names in by_folder.items():
        if len(names) > 1:
            raise ConfigError(
                f"{', '.join(names)} write TypeScript into the same folder {folder} in {project}: "
                "give each its own"
            )


def _refuse_shared_package(targets: list[GenerationTarget], project: Path) -> None:
    """No two entries name the same package: they would write one ``rp-manifest.json``."""
    by_package: dict[str, list[str]] = {}
    for target in targets:
        by_package.setdefault(target.package, []).append(target.schema_file)
    for package, names in by_package.items():
        if len(names) > 1:
            raise ConfigError(
                f"{', '.join(names)} name the same package {package} in {project}: give each its own"
            )


def _toml_entries(project: Path, given: dict[str, str]) -> list[GenerationTarget]:
    """The targets of ``project``'s table, each row validated with the flags laid over it."""
    table = (
        tomllib.loads(project.read_text(encoding="utf-8")).get("tool", {}).get("rp-generate", [])
        if project.is_file()
        else []
    )
    rows = table if isinstance(table, list) else [table]
    _refuse_unusable(len(rows), given, project)
    for row in rows:
        _refuse_field_names(row)
    try:
        targets = [
            GenerationTarget.model_validate({**row, **{toml_key(k): v for k, v in given.items()}})
            for row in rows or [{}]
        ]
    except ValidationError as error:
        raise ConfigError(f"{project}: invalid entry: {_problems(error)}") from error
    _refuse_toolkit_owner(targets, project)
    _refuse_client_folder(targets, project)
    _refuse_client_owner(targets, project)
    _refuse_shared_package(targets, project)
    _refuse_react_owner(targets, project)
    return targets


def read_targets(project: Path, flags: Namespace | None = None) -> list[GenerationTarget]:
    """Return the targets of ``project``'s ``[tool.rp-generate]``, with the flags applied.

    Raises:
        ConfigError: When no target can be made, a key is unknown or missing, or a flag conflicts.
    """
    return _toml_entries(project, _given_flags(flags or Namespace()))
