"""The write-time check of the roles and workflows the converter put into the root schema (PD-4, D-8).

They are annotations, not files, so the check dumps them as the documents the library loads into a
temporary folder inside the staging folder, loads those with the library's loaders and the start-up
check of the service, and removes the folder before anything is moved.
"""

import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path

from linkml_runtime.linkml_model.meta import SchemaDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.access.domain.generated.rp_access import PolicyDocument
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.collaboration.services.workflows import Workflows, load_workflow
from rdf_persistence.core.domain.exceptions import InvalidRoleDefinition, InvalidWorkflow
from rdf_persistence_generation.behaviour_files import render_files
from rdf_persistence_generation.config import WORKFLOWS_FOLDER
from rdf_persistence_generation.exceptions import StagedFileRefused
from rdf_persistence_generation.generated.rp_generation import GeneratedFile
from rdf_persistence_generation.model_behaviour import POLICY, WORKFLOWS, policy_of, workflows_of

BEHAVIOUR_PREFIX = ".behaviour-"
SCHEMA_SUFFIX = ".yaml"


def behaviour_root(schemas: Sequence[SchemaDefinition], root_name: str) -> SchemaDefinition | None:
    """The root schema when it carries ``rp_policy`` or ``rp_workflows``; the run has nothing to check otherwise."""
    for schema in schemas:
        if schema.name == root_name and {POLICY, WORKFLOWS} & set(schema.annotations or {}):
            return schema
    return None


def _dump(folder: Path, files: Sequence[GeneratedFile]) -> list[Path]:
    """Write each file into ``folder``; the paths, in order."""
    folder.mkdir(parents=True, exist_ok=True)
    paths = [folder / each.name for each in files]
    for path, each in zip(paths, files, strict=True):
        path.write_text(each.text, encoding="utf-8")
    return paths


def _read_back(roles: list[Path], workflows: list[Path]) -> None:
    for path in roles:
        load_policy(path)
    for path in workflows:
        load_workflow(path)


def _start_up(
    workflows: list[Path],
    policy: PolicyDocument | None,
    load_view: Callable[[Path], SchemaView],
    root_file: Path,
) -> None:
    """The check the service runs at start-up: the workflows against the roles and the classes."""
    rules = AccessRules(policy.roles or [] if policy else [])
    Workflows.from_files(workflows, load_view(root_file), rules)


def check_behaviour(
    staging: Path, out: Path, root: SchemaDefinition, load_view: Callable[[Path], SchemaView]
) -> None:
    """Dump the root's policy and workflows as files, load them as the service does, remove them.

    The files are in a temporary folder inside ``staging``. A refusal is the conversion's miss; the
    library's message has that folder replaced by ``out``. The whole-model check runs, and the staged
    root schema loads, only when a workflow is annotated.

    Raises:
        StagedFileRefused: The library refuses a document, or the start-up check refuses the workflows.
    """
    view = SchemaView(root)
    policy, workflows = policy_of(view), workflows_of(view)
    roles, flows = render_files(str(root.name), policy, workflows)
    with tempfile.TemporaryDirectory(dir=staging, prefix=BEHAVIOUR_PREFIX) as folder:
        base = Path(folder)
        role_paths = _dump(base, roles)
        flow_paths = _dump(base / WORKFLOWS_FOLDER, flows)
        try:
            _read_back(role_paths, flow_paths)
        except (InvalidRoleDefinition, InvalidWorkflow) as error:
            raise StagedFileRefused(str(error).replace(str(base), str(out))) from error
        if not flow_paths:
            return
        try:
            _start_up(flow_paths, policy, load_view, staging / f"{root.name}{SCHEMA_SUFFIX}")
        except (InvalidRoleDefinition, InvalidWorkflow) as error:
            shown = str(error).replace(str(base), str(out))
            raise StagedFileRefused(f"the written files would stop the service: {shown}") from error
