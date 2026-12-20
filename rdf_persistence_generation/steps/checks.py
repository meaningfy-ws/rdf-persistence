"""The check steps: rules, boundary and hard checks of a run's schema."""

from collections.abc import Callable
from pathlib import Path

from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.schema_roots import root_classes
from rdf_persistence.schema.services.schema_slots import is_toolkit_schema
from rdf_persistence_generation.checks.boundary.check import (
    boundary_problems as checked_boundary_problems,
)
from rdf_persistence_generation.checks.boundary.folders import (
    derived_kind,
    kind_folder_problems,
    mixed_kind_problems,
)
from rdf_persistence_generation.checks.hard.check import (
    hard_problems as checked_hard_problems,
)
from rdf_persistence_generation.checks.hard.check import stored_schema_problems
from rdf_persistence_generation.checks.python_package import python_package_problems
from rdf_persistence_generation.checks.rules import rules_problems as checked_rules_problems
from rdf_persistence_generation.config import (
    METAMODEL_ROOT,
    PYPROJECT,
    migrations_folder,
    read_targets,
    toolkit_roots,
)
from rdf_persistence_generation.generated.rp_generation import CheckProblem
from rdf_persistence_generation.model_behaviour import behaviour_problems, recorded_outputs
from rdf_persistence_generation.pipeline import Run
from rdf_persistence_generation.schema_reading import generated_schemas


def rules_problems(run: Run) -> list[CheckProblem]:
    return checked_rules_problems(run.view)


def boundary_problems(run: Run) -> list[CheckProblem]:
    folder = run.schema_path.parent
    mixed = mixed_kind_problems(
        run.view, folder
    )  # a mixed target gets no folder problem: its hint would mislead
    return [
        *checked_boundary_problems(run.view, folder),
        *(
            mixed
            or kind_folder_problems(
                folder, run.target.package, derived_kind(run.view, folder), run.view
            )
        ),
    ]


def _toolkit_packages(run: Run) -> tuple[str, ...]:
    """The packages of the toolkit's own targets, from its ``pyproject.toml``; none on an application's run (PD-3)."""
    project = run.base / PYPROJECT
    if (
        not is_toolkit_schema(run.schema_path.parent, roots=toolkit_roots())
        or not project.is_file()
    ):
        return ()
    return tuple(target.package for target in read_targets(project))


def _generated_by(run: Run) -> Callable[[str], tuple[str, frozenset[str]]]:
    """For a toolkit package: its target's root file name and the modules it generates, loaded once (PD-6)."""
    seen: dict[str, tuple[str, frozenset[str]]] = {}

    def generated_by(package: str) -> tuple[str, frozenset[str]]:
        if package not in seen:
            target = next(t for t in read_targets(run.base / PYPROJECT) if t.package == package)
            root = run.base / target.schema_file
            modules = generated_schemas(load_schema(root), root.parent)
            seen[package] = (root.name, frozenset(str(schema.name) for schema in modules))
        return seen[package]

    return generated_by


def _root_names(view: SchemaView, folder: Path) -> set[str]:
    return {cls.name for cls in root_classes(view, folder)}


def _metamodel_root_names(run: Run) -> set[str]:
    """The root classes checked on ``rp.yaml``'s target: those of its closure, found through the toolkit's targets."""
    for target in read_targets(run.base / PYPROJECT):
        if Path(target.schema_file).name == METAMODEL_ROOT:
            path = run.base / target.schema_file
            return _root_names(load_schema(path), path.parent)
    return set()


def _stores_its_roots_here(run: Run) -> bool:
    """Whether the stored-schema rules apply to this target: all but a toolkit target whose roots ``rp.yaml`` checks (PD-4, D-5).

    On the toolkit's run, ``rp.yaml`` holds every domain module, so its target answers for every
    root class and writes the one lock; a theme target declares no ``migrations``. A toolkit target
    with a root of its own, or one that sets ``migrations`` (its version is checked, D-10), keeps
    the rules.
    """
    folder = run.schema_path.parent
    if (
        not is_toolkit_schema(folder, roots=toolkit_roots())
        or run.schema_path.name == METAMODEL_ROOT
    ):
        return True
    if migrations_folder(run.target):
        return True
    roots = _root_names(run.view, folder)
    return not roots or not roots <= _metamodel_root_names(run)


def hard_problems(run: Run) -> list[CheckProblem]:
    folder = run.schema_path.parent
    stored = (
        stored_schema_problems(run.view, folder, migrations_folder(run.target))
        if _stores_its_roots_here(run)
        else []
    )
    return [
        *checked_hard_problems(run.view, folder),
        *behaviour_problems(run.view, run.schema_path, recorded_outputs(run.target, run.base)),
        *stored,
        *python_package_problems(
            run.view, folder, run.target.package, _toolkit_packages(run), _generated_by(run)
        ),
    ]
