"""The roles and workflows a model carries (generator-boundary D-5, DEC-4, DEC-5).

The ``rp_policy`` annotation holds the policy document (roles, optional agents) and ``rp_workflows``
a list of workflows. Each is carried by the root schema or, when the root has none, by the one module
of the root's folder that has it (a hand-written root importing the converted one); a second carrier
is the hard rule ``behaviour``. This module reads them (``policy_of``, ``workflows_of``) and checks
them (``behaviour_problems``) through one carrier helper, so reader and checker agree. It writes
nothing: the files come from the policy step (``behaviour_files.write_behaviour``).
"""

from collections.abc import Collection, Iterator
from pathlib import Path
from typing import Any

from jsonasobj2 import (  # type: ignore[import-untyped]  # -- LinkML's dependency, untyped
    JsonObj,
    as_dict,
)
from linkml_runtime.linkml_model.meta import SchemaDefinition
from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel, ValidationError

from rdf_persistence.access.domain.generated.rp_access import PolicyDocument
from rdf_persistence.collaboration.domain.generated.rp_workflow import Workflow
from rdf_persistence.schema.services.schema_slots import own_schemas
from rdf_persistence_generation.config import roles_files, workflow_files
from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    GenerationAnnotation,
    GenerationTarget,
    HardRule,
)
from rdf_persistence_generation.manifest import manifest_path, recorded_outputs_of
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


def _carriers(view: SchemaView, tag: str) -> list[SchemaDefinition]:
    """The schemas of the target's own folder that carry the annotation ``tag``, the root first.

    The folder is the root schema's own (``source_file``); a root without one stands alone.
    """
    root = view.schema
    found = [root] if tag in (root.annotations or {}) else []
    if root.source_file:
        folder = Path(root.source_file).parent
        found += [
            schema
            for schema in own_schemas(view, folder)
            if schema.name != root.name and tag in (schema.annotations or {})
        ]
    return found


def _value(view: SchemaView, tag: str) -> Any:
    """The plain value of ``tag`` on its carrier (the first, when there are several: the check refuses it)."""
    carriers = _carriers(view, tag)
    return _raw(carriers[0], tag) if carriers else _ABSENT


def policy_of(view: SchemaView) -> PolicyDocument | None:
    """The target's ``rp_policy`` as a ``PolicyDocument``; ``None`` without the annotation.

    It is read from the root schema, or else from the one module of the root's folder that carries it.

    Raises:
        ValidationError: The value is no policy document (``behaviour_problems`` reports it first).
    """
    raw = _value(view, POLICY)
    return None if raw is _ABSENT else PolicyDocument.model_validate(raw)


def workflows_of(view: SchemaView) -> list[Workflow]:
    """The target's ``rp_workflows``, each item a ``Workflow``; ``[]`` without the annotation.

    It is read from the root schema, or else from the one module of the root's folder that carries it.

    Raises:
        ValidationError: An item is no workflow (``behaviour_problems`` reports it first).
    """
    raw = _value(view, WORKFLOWS)
    return [] if raw is _ABSENT else [Workflow.model_validate(item) for item in raw]


def _model_problems(
    model: type[BaseModel], tag: str, value: Any, prefix: str = ""
) -> tuple[BaseModel | None, list[CheckProblem]]:
    """``value`` validated as ``model``: the instance, or the problems naming the annotation and the field."""
    try:
        return model.model_validate(value), []
    except ValidationError as error:
        return None, [rule_problem(HardRule.BEHAVIOUR, tag, m) for m in _where(error, tag, prefix)]


def _policy_problems(view: SchemaView) -> list[CheckProblem]:
    raw = _value(view, POLICY)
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


def _workflows_problems(view: SchemaView) -> list[CheckProblem]:
    raw = _value(view, WORKFLOWS)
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


def _carrier_problems(view: SchemaView) -> Iterator[CheckProblem]:
    """An annotation on more than one schema of the target is refused: the problem names every carrier."""
    for tag in (POLICY, WORKFLOWS):
        names = [str(schema.name) for schema in _carriers(view, tag)]
        if len(names) > 1:
            message = (
                f"{tag} is on the modules {', '.join(names[:-1])} and {names[-1]}: keep it on one"
            )
            yield rule_problem(HardRule.BEHAVIOUR, tag, message)


def _file_problems(
    view: SchemaView, schema_path: Path, recorded: Collection[Path]
) -> Iterator[CheckProblem]:
    """A roles or workflow file beside the root schema, with the annotation of its kind present.

    The generator never reads such a file (D-3). With the annotation present the two conflict and the
    file is refused; without it the file is ignored, and the service may read it. A file the target's
    manifest records as an output is the generator's own, so it is not one.
    """
    written = {path.resolve() for path in recorded}
    for tag, files in (
        (POLICY, roles_files(schema_path)),
        (WORKFLOWS, workflow_files(schema_path)),
    ):
        if not _carriers(view, tag):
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
    return recorded_outputs_of(manifest_path(target, base))


def behaviour_problems(
    view: SchemaView, schema_path: Path, recorded: Collection[Path] = ()
) -> list[CheckProblem]:
    """The problems of the target's ``rp_policy`` and ``rp_workflows`` (the hard rule ``behaviour``).

    Each is read from its one carrier (``_carriers``); ``recorded`` is the outputs of the target's own
    manifest (``recorded_outputs``).
    """
    return [
        *_policy_problems(view),
        *_workflows_problems(view),
        *_carrier_problems(view),
        *_file_problems(view, schema_path, recorded),
    ]
