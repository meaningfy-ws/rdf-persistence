"""The workflows and roles the docs show, from the model or, deprecated, from files beside it (D-7).

The root schema's annotations come first (``model_behaviour``); a schema without them falls back to
the hand-written files beside it, with a warning. This module is the one place of that fallback, so
dropping the files at the version the warning names touches only it.
"""

from dataclasses import dataclass, field
from pathlib import Path

from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.access.domain.generated.rp_access import RoleDefinition
from rdf_persistence.access.services.access import load_role_definitions
from rdf_persistence.collaboration.domain.generated.rp_workflow import Workflow
from rdf_persistence.collaboration.services.workflows import load_workflow
from rdf_persistence.core.domain.exceptions import InvalidRoleDefinition, InvalidWorkflow
from rdf_persistence_generation.config import (
    deprecated_files_warning,
    roles_files,
    workflow_files,
)
from rdf_persistence_generation.exceptions import SchemaGenerationError
from rdf_persistence_generation.model_behaviour import POLICY, WORKFLOWS, policy_of, workflows_of


@dataclass(frozen=True)
class DocumentedBehaviour:
    """What the docs show of a model's behaviour, and the warnings to print for it."""

    workflows: dict[str, Workflow]
    roles: list[RoleDefinition]
    warnings: list[str] = field(default_factory=list)


def documented_behaviour(view: SchemaView, source: Path) -> DocumentedBehaviour:
    """The workflows (by name) and role definitions of the schema at ``source``.

    Raises:
        SchemaGenerationError: A hand-written file is invalid, a workflow is defined twice or there
            is more than one roles file.
    """
    folder = source.parent
    warnings: list[str] = []
    if WORKFLOWS in (view.schema.annotations or {}):
        workflows = {str(item.workflow_name): item for item in workflows_of(view)}
    else:
        paths = workflow_files(source)
        _warn(warnings, folder, paths, WORKFLOWS)
        workflows = _workflows_from_files(folder, paths)
    policy = policy_of(view)
    if policy is not None:
        roles = policy.roles or []
    else:
        paths = roles_files(source)
        _warn(warnings, folder, paths, POLICY)
        roles = _roles_from_files(folder, paths)
    return DocumentedBehaviour(workflows, roles, warnings)


def _relative(folder: Path, path: Path) -> str:
    return path.relative_to(folder).as_posix()


def _warn(warnings: list[str], folder: Path, paths: list[Path], annotation: str) -> None:
    """Add one warning for hand-written files that stand in for an absent annotation."""
    if paths:
        files = [_relative(folder, path) for path in paths]
        warnings.append(deprecated_files_warning(files, annotation))


def _workflows_from_files(folder: Path, paths: list[Path]) -> dict[str, Workflow]:
    """The workflows of the files by name (D-4); an invalid file or a name twice is a fault."""
    found: dict[str, tuple[Path, Workflow]] = {}
    for path in paths:
        try:
            workflow = load_workflow(path)
        except InvalidWorkflow as error:
            raise SchemaGenerationError(
                str(error).replace(str(path), _relative(folder, path))
            ) from error
        name = str(workflow.workflow_name)
        if name in found:
            raise SchemaGenerationError(
                f"{_relative(folder, found[name][0])} and {_relative(folder, path)} both define "
                f"the workflow {name!r}: one file per workflow"
            )
        found[name] = (path, workflow)
    return {name: workflow for name, (_, workflow) in found.items()}


def _roles_from_files(folder: Path, paths: list[Path]) -> list[RoleDefinition]:
    """The role definitions of the one roles file; none without a file."""
    if not paths:
        return []
    if len(paths) > 1:
        names = ", ".join(_relative(folder, path) for path in paths)
        raise SchemaGenerationError(f"one roles file beside the schema, found {names}")
    try:
        return load_role_definitions(paths[0])
    except InvalidRoleDefinition as error:
        raise SchemaGenerationError(
            str(error).replace(str(paths[0]), _relative(folder, paths[0]))
        ) from error
