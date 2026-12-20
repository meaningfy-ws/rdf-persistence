"""The ``python_package`` rules of the hard check (DEC-7, PD-6): where the toolkit's own modules say they live.

A toolkit run imports a metamodel class from ``<python_package>.<module>``, so every module of the
toolkit's own targets names that package, and it is the package of the target that generates the
module. An application's run only reads the annotations: the toolkit's ``pyproject.toml`` is not in
the wheel, so it has nothing to compare them with.
"""

from collections.abc import Callable, Iterator
from pathlib import Path

from linkml_runtime.linkml_model.meta import SchemaDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema_annotations import annotation_text
from rdf_persistence.schema.services.schema_slots import is_toolkit_schema, own_schemas
from rdf_persistence_generation.config import toolkit_roots
from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    GenerationAnnotation,
    HardRule,
)
from rdf_persistence_generation.problems import rule_problem
from rdf_persistence_generation.schema_reading import generated_schemas

GeneratedBy = Callable[[str], tuple[str, frozenset[str]]]
"""For a toolkit package: the file name of its target's root schema and the modules that target generates."""


def python_package_problems(
    view: SchemaView,
    folder: Path,
    package: str,
    toolkit_packages: tuple[str, ...],
    generated_by: GeneratedBy,
) -> list[CheckProblem]:
    """What the toolkit's modules in ``folder`` say about where they live; none outside the toolkit.

    The modules this target generates name no ``python_package`` or not the target's ``package``
    (problems); a module another target generates names the package of one of the toolkit's targets,
    ``toolkit_packages`` (PD-3), and that target generates it (PD-6, ``generated_by``).
    """
    if not is_toolkit_schema(folder, roots=toolkit_roots()):
        return []
    generated = generated_schemas(view, folder)
    kept = {schema.name for schema in generated}
    elsewhere = [schema for schema in own_schemas(view, folder) if schema.name not in kept]
    return [
        *_module_problems(generated, package),
        *_elsewhere_problems(elsewhere, toolkit_packages, generated_by),
    ]


def _elsewhere_problems(
    schemas: list[SchemaDefinition], toolkit_packages: tuple[str, ...], generated_by: GeneratedBy
) -> Iterator[CheckProblem]:
    tag = GenerationAnnotation.PYTHON_PACKAGE.value
    for schema in schemas:
        name = str(schema.name)
        declared = annotation_text(schema, GenerationAnnotation.PYTHON_PACKAGE)
        if declared not in toolkit_packages:
            yield rule_problem(
                HardRule.PYTHON_PACKAGE_MISMATCH,
                name,
                f"{name} names {tag} {declared}, which no toolkit target generates",
            )
            continue
        root_file, modules = generated_by(str(declared))
        if name not in modules:
            yield rule_problem(
                HardRule.PYTHON_PACKAGE_MISMATCH,
                name,
                f"{name} names {tag} {declared}, whose target {root_file} does not generate it",
            )


def _module_problems(schemas: list[SchemaDefinition], package: str) -> Iterator[CheckProblem]:
    tag = GenerationAnnotation.PYTHON_PACKAGE
    for schema in schemas:
        name = str(schema.name)
        declared = annotation_text(schema, tag)
        if declared is None:
            yield rule_problem(
                HardRule.PYTHON_PACKAGE,
                name,
                f"a toolkit module needs the {tag.value} annotation: the package of its target, {package}",
            )
        elif declared != package:
            yield rule_problem(
                HardRule.PYTHON_PACKAGE_MISMATCH,
                name,
                f"{tag.value} is {declared}, but its target generates into {package}",
            )
