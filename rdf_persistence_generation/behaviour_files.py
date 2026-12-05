"""The policy step: the roles and workflows a model carries, written as the files the library loads (D-6).

``behaviour_documents`` makes the documents and checks them with the library's own loaders;
``write_behaviour`` composes both into the run's staging folder. Reading the annotations is
``model_behaviour``'s.
"""

import os
from pathlib import Path

from rdf_persistence_generation.behaviour_documents import (
    BehaviourRefused,
    load_documents,
    render_files,
)
from rdf_persistence_generation.config import WORKFLOWS_FOLDER
from rdf_persistence_generation.exceptions import StepError
from rdf_persistence_generation.generated.rp_generation import CheckProblem
from rdf_persistence_generation.model_behaviour import policy_of, workflows_of
from rdf_persistence_generation.pipeline import Run, stage


def _problem(tag: str, error: Exception, staging: Path) -> CheckProblem:
    """The refusal as a problem naming the annotation; the staging path in it is the output path."""
    message = str(error).replace(f"{staging}{os.sep}", "")
    return CheckProblem(element=tag, message=message)


def load_back(run: Run, policy_file: Path | None, workflow_files: list[Path]) -> None:
    """Load the staged files as the library does at start-up.

    Raises:
        StepError: The library refuses a file; the problem names ``rp_policy`` or ``rp_workflows``.
    """
    try:
        load_documents(policy_file, workflow_files, lambda: run.view)
    except BehaviourRefused as error:
        raise StepError([_problem(error.tag, error.cause, run.staging)]) from error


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
