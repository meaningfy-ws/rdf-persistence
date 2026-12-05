"""The roles and workflows a model carries (generator-boundary D-5, DEC-4, DEC-5).

The root schema's ``rp_policy`` annotation holds the policy document (roles, optional agents) and its
``rp_workflows`` annotation a list of workflows. This module reads them (``policy_of``,
``workflows_of``) and checks them (``behaviour_problems``, the hard rule ``behaviour``). It writes
nothing: the files come from the policy step (``behaviour_files.write_behaviour``).
"""

from collections.abc import Collection, Iterator
from pathlib import Path
from typing import Any

from jsonasobj2 import JsonObj, as_dict  # type: ignore[import-untyped]
from linkml_runtime.linkml_model.meta import SchemaDefinition
from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel, ValidationError

from rdf_persistence.access.domain.generated.rp_access import PolicyDocument
from rdf_persistence.collaboration.domain.generated.rp_workflow import Workflow
from rdf_persistence.schema.services.schema_structure import own_schemas
from rdf_persistence_generation.config import roles_files, workflow_files
from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    GenerationAnnotation,
    GenerationTarget,
    HardRule,
)
from rdf_persistence_generation.manifest import read_manifest, resolve_recorded
from rdf_persistence_generation.problems import rule_problem

POLICY = GenerationAnnotation.RP_POLICY.value
WORKFLOWS = GenerationAnnotation.RP_WORKFLOWS.value
_ABSENT = object()


def _plain(value: Any) -> Any:
    """``value`` as plain data: a ``JsonObj`` becomes a ``dict``, a list its items made plain, recursively."""
    if isinstance(value, JsonObj):
        return {key: _plain(item) for key, item in as_dict(value).items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    return value


def _raw(schema: SchemaDefinition, tag: str) -> Any:
    """The plain value of the schema's annotation ``tag``; ``_ABSENT`` when it has none."""
    found = (schema.annotations or {}).get(tag)
    return _ABSENT if found is None else _plain(found.value)


def _where(error: ValidationError, tag: str, prefix: str = "") -> Iterator[str]:
    """One line per error of ``error``: ``<tag><prefix>: <path of the field>: <message>``."""
    for item in error.errors():
        path = ""
        for part in item["loc"]:
            path += f"[{part}]" if isinstance(part, int) else f"{'.' if path else ''}{part}"
        yield f"{tag}{prefix}: {path}: {item['msg']}"


def policy_of(view: SchemaView) -> PolicyDocument | None:
    """The root schema's ``rp_policy`` as a ``PolicyDocument``; ``None`` without the annotation.

    Raises:
        ValidationError: The value is no policy document (``behaviour_problems`` reports it first).
    """
    raw = _raw(view.schema, POLICY)
    return None if raw is _ABSENT else PolicyDocument.model_validate(raw)


def workflows_of(view: SchemaView) -> list[Workflow]:
    """The root schema's ``rp_workflows``, each item a ``Workflow``; ``[]`` without the annotation.

    Raises:
        ValidationError: An item is no workflow (``behaviour_problems`` reports it first).
    """
    raw = _raw(view.schema, WORKFLOWS)
    return [] if raw is _ABSENT else [Workflow.model_validate(item) for item in raw]


def _model_problems(
    model: type[BaseModel], tag: str, value: Any, prefix: str = ""
) -> tuple[BaseModel | None, list[CheckProblem]]:
    """``value`` validated as ``model``: the instance, or the problems naming the annotation and the field."""
    try:
        return model.model_validate(value), []
    except ValidationError as error:
        return None, [rule_problem(HardRule.BEHAVIOUR, tag, m) for m in _where(error, tag, prefix)]


def _policy_problems(schema: SchemaDefinition) -> list[CheckProblem]:
    raw = _raw(schema, POLICY)
    if raw is _ABSENT:
        return []
    if not isinstance(raw, dict):
        message = f"{POLICY}: must be a mapping with `roles` and optionally `agents`"
        return [rule_problem(HardRule.BEHAVIOUR, POLICY, message)]
    return _model_problems(PolicyDocument, POLICY, raw)[1]


def _duplicate_problems(workflows: dict[int, Workflow]) -> Iterator[CheckProblem]:
    """Two workflows with one ``workflow_name`` are one problem naming both items."""
    by_name: dict[str, list[int]] = {}
    for index, workflow in workflows.items():
        by_name.setdefault(workflow.workflow_name, []).append(index)
    for name, indexes in by_name.items():
        if len(indexes) > 1:
            items = " and ".join(f"{WORKFLOWS}[{i}]" for i in indexes)
            message = f"{items} are both named {name!r}: a workflow name is used once"
            yield rule_problem(HardRule.BEHAVIOUR, WORKFLOWS, message)


def _workflows_problems(schema: SchemaDefinition) -> list[CheckProblem]:
    raw = _raw(schema, WORKFLOWS)
    if raw is _ABSENT:
        return []
    if not isinstance(raw, list):
        message = f"{WORKFLOWS}: must be a list of workflows"
        return [rule_problem(HardRule.BEHAVIOUR, WORKFLOWS, message)]
    problems: list[CheckProblem] = []
    valid: dict[int, Workflow] = {}
    for index, item in enumerate(raw):
        workflow, found = _model_problems(Workflow, WORKFLOWS, item, f"[{index}]")
        problems += found
        if isinstance(workflow, Workflow):
            valid[index] = workflow
    return [*problems, *_duplicate_problems(valid)]


def _imported_problems(view: SchemaView, schema_path: Path) -> Iterator[CheckProblem]:
    """An annotation on a module other than the root is refused: only the root's is read."""
    root = view.schema.name
    for schema in own_schemas(view, schema_path.parent):
        if schema.name == root:
            continue
        for tag in (POLICY, WORKFLOWS):
            if tag in (schema.annotations or {}):
                message = f"{tag} is on the module {schema.name}: put it on the root schema {root}"
                yield rule_problem(HardRule.BEHAVIOUR, str(schema.name), message)


def _file_problems(
    view: SchemaView, schema_path: Path, recorded: Collection[Path]
) -> Iterator[CheckProblem]:
    """A file of the same kind beside the root schema, with the annotation present: which of the two counts?

    A file the target's manifest records as an output is the generator's own, so it is not one.
    """
    written = {path.resolve() for path in recorded}
    for tag, files in (
        (POLICY, roles_files(schema_path)),
        (WORKFLOWS, workflow_files(schema_path)),
    ):
        if tag not in (view.schema.annotations or {}):
            continue
        for file in files:
            if file.resolve() not in written:
                message = (
                    f"{tag} and the file {file.name} both give it: keep the annotation and "
                    f"delete {file.name}"
                )
                yield rule_problem(HardRule.BEHAVIOUR, tag, message)


def recorded_outputs(target: GenerationTarget, base: Path) -> frozenset[Path]:
    """The files the target's own manifest records as outputs; none without a readable manifest."""
    manifest = read_manifest(target, base)
    entries = (manifest.outputs or []) if manifest else []
    return frozenset(resolve_recorded(entry.path, base) for entry in entries)


def behaviour_problems(
    view: SchemaView, schema_path: Path, recorded: Collection[Path] = ()
) -> list[CheckProblem]:
    """The problems of the root schema's ``rp_policy`` and ``rp_workflows`` (the hard rule ``behaviour``).

    ``recorded`` is the outputs of the target's own manifest (``recorded_outputs``).
    """
    return [
        *_policy_problems(view.schema),
        *_workflows_problems(view.schema),
        *_imported_problems(view, schema_path),
        *_file_problems(view, schema_path, recorded),
    ]
