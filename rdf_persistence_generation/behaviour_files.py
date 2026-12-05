"""The policy step: the roles and workflows a model carries, written as the files the library loads (D-6).

``render_files`` makes the documents, ``load_back`` checks them with the library's own loaders and
``write_behaviour`` composes both into the run's staging folder. Reading the annotations is
``model_behaviour``'s.
"""

import os
from pathlib import Path

import yaml

from rdf_persistence.access.domain.generated.rp_access import PolicyDocument
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.collaboration.domain.generated.rp_workflow import Workflow
from rdf_persistence.collaboration.services.workflows import Workflows
from rdf_persistence.core.domain.exceptions import InvalidRoleDefinition, InvalidWorkflow
from rdf_persistence_generation.config import ROLES_SUFFIX, WORKFLOWS_FOLDER, WORKFLOWS_SUFFIX
from rdf_persistence_generation.exceptions import StepError
from rdf_persistence_generation.generated.rp_generation import CheckProblem, GeneratedFile
from rdf_persistence_generation.model_behaviour import POLICY, WORKFLOWS, policy_of, workflows_of
from rdf_persistence_generation.pipeline import Run, stage


def _dump(data: dict) -> str:
    text: str = yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
    return text


def _roles_text(policy: PolicyDocument) -> str:
    """B5's mapping form: ``roles`` then ``agents``; an empty ``agents`` is left out."""
    data = policy.model_dump(mode="json", exclude_none=True)
    if not data.get("agents"):
        data.pop("agents", None)
    return _dump(data)


def _workflow_text(workflow: Workflow) -> str:
    # exclude_defaults too: a transition's `clears_assignees: false` is the loader's default, and
    # today's example files do not write it (D-6 says exclude_none only; reported as a divergence)
    return _dump(workflow.model_dump(mode="json", exclude_none=True, exclude_defaults=True))


def render_files(
    root_name: str, policy: PolicyDocument | None, workflows: list[Workflow]
) -> tuple[list[GeneratedFile], list[GeneratedFile]]:
    """The roles file (none without a policy) and the workflow files, as files named for their folders."""
    roles = (
        [GeneratedFile(name=f"{root_name}{ROLES_SUFFIX}", text=_roles_text(policy))]
        if policy
        else []
    )
    flows = [
        GeneratedFile(name=f"{w.workflow_name}{WORKFLOWS_SUFFIX}", text=_workflow_text(w))
        for w in workflows
    ]
    return roles, flows


def _problem(tag: str, error: Exception, staging: Path) -> CheckProblem:
    """The refusal as a problem naming the annotation; the staging path in it is the output path."""
    message = str(error).replace(f"{staging}{os.sep}", "")
    return CheckProblem(element=tag, message=message)


def load_back(run: Run, policy_file: Path | None, workflow_files: list[Path]) -> None:
    """Load the staged files as the library does at start-up.

    Raises:
        StepError: The library refuses a file; the problem names ``rp_policy`` or ``rp_workflows``.
    """
    roles: AccessRules | None = None
    try:
        policy = load_policy(policy_file) if policy_file else None
        roles = AccessRules(policy.roles or [] if policy else [])
    except InvalidRoleDefinition as error:
        raise StepError([_problem(POLICY, error, run.staging)]) from error
    try:
        if workflow_files:
            Workflows.from_files(workflow_files, run.view, roles)
    except InvalidWorkflow as error:
        raise StepError([_problem(WORKFLOWS, error, run.staging)]) from error


def write_behaviour(run: Run) -> None:
    """Stage ``<root name>.roles.yaml`` and ``workflows/<name>.workflow.yaml`` into the Python folder, checked.

    Writes nothing for a model with neither annotation.
    """
    policy, workflows = policy_of(run.view), workflows_of(run.view)
    if policy is None and not workflows:
        return
    roles, flows = render_files(str(run.view.schema.name), policy, workflows)
    folder = run.python_dir
    stage(run, folder, roles)
    stage(run, folder / WORKFLOWS_FOLDER, flows)
    load_back(
        run,
        run.staging / folder / roles[0].name if roles else None,
        [run.staging / folder / WORKFLOWS_FOLDER / f.name for f in flows],
    )
