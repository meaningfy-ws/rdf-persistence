"""The whole pipeline on the toy library whose roles and workflow are annotations of its root schema (generator-boundary 2.2, RISK-1)."""

import json
from pathlib import Path

import pytest
import yaml

from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.collaboration.services.workflows import load_workflow

from .toy_run import copy_toy, generate

ROLES = "library.roles.yaml"
WORKFLOW = "review.workflow.yaml"


@pytest.mark.slow
@pytest.mark.timeout(600)
def test_the_toy_with_its_roles_and_workflow_as_annotations_generates_the_two_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "library"
    copy_toy(folder)
    roles = yaml.safe_load((folder / ROLES).read_text(encoding="utf-8"))
    workflow = yaml.safe_load((folder / WORKFLOW).read_text(encoding="utf-8"))
    (folder / ROLES).unlink()
    (folder / WORKFLOW).unlink()
    annotations = {
        "rp_policy": {"tag": "rp_policy", "value": {"roles": roles}},
        "rp_workflows": {"tag": "rp_workflows", "value": [workflow]},
    }
    root = folder / "library.yaml"
    root.write_text(
        root.read_text(encoding="utf-8") + f"annotations: {json.dumps(annotations)}\n",
        encoding="utf-8",
    )
    code, printed = generate(folder / "pyproject.toml", capsys)
    assert code == 0, f"the toy must generate: {printed}"
    written = folder / "domain" / "generated"
    assert [r.role for r in load_policy(written / ROLES).roles or []] == [
        r["role"] for r in roles
    ], "the roles file holds the annotation's roles"
    assert load_workflow(written / "workflows" / WORKFLOW).workflow_name == "review", (
        "the workflow file is written under workflows/"
    )
