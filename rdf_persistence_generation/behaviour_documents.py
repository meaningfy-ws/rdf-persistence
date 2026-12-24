"""The roles and workflows a model carries, as the documents the library loads, and the load-back check (D-6, D-8).

``render_files`` makes the documents; ``load_documents`` checks them with the library's own loaders
and the start-up check of the service. The policy step (``behaviour_files``) and the converter's
write-time check (``uml.adapters.staged_behaviour``) both use them, so the two refuse the same files
the same way; this module imports neither the pipeline nor an adapter.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.access.domain.generated.rp_access import PolicyDocument
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.collaboration.domain.generated.rp_workflow import Workflow
from rdf_persistence.collaboration.services.workflows import Workflows, load_workflow
from rdf_persistence.core.domain.exceptions import InvalidRoleDefinition, InvalidWorkflow
from rdf_persistence_generation.config import ROLES_SUFFIX, WORKFLOWS_SUFFIX
from rdf_persistence_generation.generated.rp_generation import GeneratedFile
from rdf_persistence_generation.model_behaviour import POLICY, WORKFLOWS


# nosemgrep: mfy-exception-outside-exceptions-module -- its callers import it with load_documents, which raises it (D-4)
class BehaviourRefused(Exception):  # noqa: N818 -- a refusal, named for what it says
    """The library refuses a staged document.

    Attributes:
        tag: The annotation the document came from, ``rp_policy`` or ``rp_workflows``.
        cause: The library's exception; its text names the file.
        at_start_up: The documents each loaded, but the service's start-up check refuses them together.
    """

    def __init__(self, tag: str, cause: Exception, at_start_up: bool = False) -> None:
        super().__init__(str(cause))
        self.tag = tag
        self.cause = cause
        self.at_start_up = at_start_up


def _dump(data: dict[str, Any]) -> str:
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


def load_documents(
    policy_file: Path | None, workflow_files: list[Path], view: Callable[[], SchemaView]
) -> None:
    """Load the staged documents as the library does: each alone, then the workflows against the roles and the classes.

    ``view`` opens the schema the workflows are checked against; it is called only when there is a
    workflow file.

    Raises:
        BehaviourRefused: The library refuses a document or the start-up check; it names the annotation.
    """
    try:
        policy = load_policy(policy_file) if policy_file else None
        rules = AccessRules(policy.roles or [] if policy else [])
    except InvalidRoleDefinition as error:
        raise BehaviourRefused(POLICY, error) from error
    if not workflow_files:
        return
    try:
        for path in workflow_files:
            load_workflow(path)
    except InvalidWorkflow as error:
        raise BehaviourRefused(WORKFLOWS, error) from error
    try:
        Workflows.from_files(workflow_files, view(), rules)
    except InvalidWorkflow as error:
        raise BehaviourRefused(WORKFLOWS, error, at_start_up=True) from error
    except InvalidRoleDefinition as error:
        raise BehaviourRefused(POLICY, error, at_start_up=True) from error
