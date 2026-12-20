"""The policy step writes the roles and workflows a root schema carries (generator-boundary 2.2, D-6)."""

from pathlib import Path
from textwrap import dedent

import pytest
import yaml

from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.collaboration.services.workflows import Workflows
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.generated.rp_generation import GenerationTarget
from rdf_persistence_generation.manifest import freshness_problems, read_manifest
from rdf_persistence_generation.pipeline import generate
from rdf_persistence_generation.problems import format_problems
from rdf_persistence_generation.steps.order import POLICY_STEP

HEADER = """\
id: https://example.org/ns/library
name: library
prefixes:
  linkml: https://w3id.org/linkml/
  lib: https://example.org/ns/library#
default_prefix: lib
imports:
  - linkml:types
"""
POLICY = """\
annotations:
  rp_policy:
    tag: rp_policy
    value:
      roles:
        - {role: librarian, level: tenant, actions: [read, modify, delete, administer]}
        - {role: reviewer, level: tenant, actions: [read]}
      agents: []
"""
WORKFLOWS = """\
annotations:
  rp_workflows:
    tag: rp_workflows
    value:
      - id: https://example.org/ns/library#review
        workflow_name: review
        workflow_states: [accepted, draft, in_review]
        initial_state: draft
        workflow_transitions:
          - {from_state: draft, to_state: in_review, transition_roles: [librarian]}
          - {from_state: in_review, to_state: accepted, transition_roles: [reviewer]}
          - {from_state: in_review, to_state: draft, transition_roles: [reviewer], comment_required: true}
"""
BOTH = POLICY + WORKFLOWS.removeprefix("annotations:\n")
ROLES = "gen/library.roles.yaml"
REVIEW = "gen/workflows/review.workflow.yaml"
TARGET = GenerationTarget(schema_file="library.yaml", package="app.gen", python="gen")


def _project(folder: Path, body: str = "") -> Path:
    (folder / "library.yaml").write_text(HEADER + dedent(body), encoding="utf-8")
    (folder / "gen").mkdir(exist_ok=True)  # the manifest's folder; the step alone writes no Python
    return folder


def _tree(folder: Path) -> dict[str, bytes]:
    """Every file under ``folder`` by its relative path, with its bytes."""
    return {
        file.relative_to(folder).as_posix(): file.read_bytes()
        for file in sorted(folder.rglob("*"))
        if file.is_file()
    }


def _run(folder: Path) -> list[str]:
    """The lines of the problems a run of the policy step alone reports."""
    return format_problems(generate([TARGET], folder, (POLICY_STEP,), check=False)).splitlines()


@pytest.mark.spec(
    "rp-generation",
    "Roles and workflows are generated from the model",
    "a schema with roles and a workflow",
)
def test_a_model_with_both_annotations_gets_its_two_files(tmp_path: Path) -> None:
    """TC-2.2-1."""
    assert _run(_project(tmp_path, BOTH)) == [], "the run succeeds"
    roles = yaml.safe_load((tmp_path / ROLES).read_text(encoding="utf-8"))
    assert roles == {
        "roles": [
            {
                "role": "librarian",
                "level": "tenant",
                "actions": ["read", "modify", "delete", "administer"],
            },
            {"role": "reviewer", "level": "tenant", "actions": ["read"]},
        ]
    }, "the roles, no agents key, actions and levels as plain strings"
    review = yaml.safe_load((tmp_path / REVIEW).read_text(encoding="utf-8"))
    assert review["workflow_name"] == "review", "the workflow's name"
    assert review["workflow_transitions"][2] == {
        "from_state": "in_review",
        "to_state": "draft",
        "transition_roles": ["reviewer"],
        "comment_required": True,
    }, "a transition as the example file has it, nothing null kept"
    assert review["workflow_transitions"][0].keys() == {
        "from_state",
        "to_state",
        "transition_roles",
    }, "an absent comment_required is not written"


@pytest.mark.spec(
    "rp-generation",
    "Roles and workflows are generated from the model",
    "a schema with roles and a workflow",
)
def test_the_files_load_with_the_library_and_are_manifest_outputs(tmp_path: Path) -> None:
    """TC-2.2-2."""
    folder = _project(tmp_path, BOTH)
    assert _run(folder) == [], "the run succeeds"
    policy = load_policy(folder / ROLES)
    workflows = Workflows.from_files(
        [folder / REVIEW], load_schema(folder / "library.yaml"), AccessRules(policy.roles or [])
    )
    assert workflows is not None, "the library's loaders accept the files"
    recorded = read_manifest(TARGET, folder)
    outputs = {entry.path for entry in (recorded.outputs if recorded else None) or []}
    assert {ROLES, REVIEW} <= outputs, f"both files are manifest outputs: {sorted(outputs)}"


@pytest.mark.parametrize(
    ("body", "named"),
    [
        pytest.param(
            POLICY + WORKFLOWS.removeprefix("annotations:\n").replace("[reviewer]", "[archivist]"),
            ("rp_workflows", "archivist", REVIEW),
            id="TC-2.2-3-a transition names a role that is not defined",
        ),
        pytest.param(WORKFLOWS, ("rp_workflows", "librarian", REVIEW), id="TC-2.2-4-no policy"),
        pytest.param(
            POLICY.replace("actions: [read]", "actions: []"),
            ("rp_policy", "reviewer", ROLES),
            id="load_policy refuses a role without actions",
        ),
    ],
)
@pytest.mark.spec(
    "rp-generation",
    "Roles and workflows are generated from the model",
    "a transition with an undefined role",
)
def test_a_file_the_library_refuses_fails_the_run_naming_the_annotation(
    tmp_path: Path, body: str, named: tuple[str, ...]
) -> None:
    folder = _project(tmp_path, BOTH)
    assert _run(folder) == [], "the target is generated once"
    before = _tree(folder / "gen")
    (folder / "library.yaml").write_text(HEADER + dedent(body), encoding="utf-8")

    found = _run(folder)

    assert len(found) == 1, f"one problem, got {found}"
    assert all(part in found[0] for part in named), f"{found[0]!r} names {named}"
    assert ".rp-generate-" not in found[0], "the staging path is replaced by the output path"
    assert before, "the first run wrote files to compare"
    assert _tree(folder / "gen") == before, "no output file changes: same files, same bytes"


@pytest.mark.spec(
    "rp-generation",
    "Roles and workflows are generated from the model",
    "a generated policy file edited by hand",
)
def test_a_generated_file_edited_by_hand_is_named_by_the_check(tmp_path: Path) -> None:
    """TC-2.2-5."""
    folder = _project(tmp_path, BOTH)
    assert _run(folder) == [], "the run succeeds"
    (folder / REVIEW).write_text("workflow_name: mine\n", encoding="utf-8")
    found = format_problems(freshness_problems([TARGET], folder))
    assert f"edited by hand: {REVIEW}" in found, f"the file is named: {found}"


@pytest.mark.spec("rp-generation", "Roles and workflows are generated from the model")
def test_a_wrapper_root_gets_the_files_of_the_module_it_imports(tmp_path: Path) -> None:
    """The annotations are on the imported module, not on the root."""
    (tmp_path / "gen").mkdir()
    converted = HEADER.replace("name: library", "name: converted") + BOTH
    (tmp_path / "converted.yaml").write_text(converted, encoding="utf-8")
    wrapper = HEADER.replace("name: library", "name: wrapper")
    wrapper += "  - converted\n  - rdf_persistence/model/rp_prefixes\n"
    (tmp_path / "wrapper.yaml").write_text(wrapper, encoding="utf-8")
    target = GenerationTarget(schema_file="wrapper.yaml", package="app.gen", python="gen")
    found = format_problems(generate([target], tmp_path, (POLICY_STEP,), check=False))
    assert found == "", f"the run succeeds: {found}"
    assert (tmp_path / "gen/wrapper.roles.yaml").is_file(), "the roles file"
    assert (tmp_path / REVIEW).is_file(), "the workflow file"


@pytest.mark.spec("rp-generation", "Roles and workflows are generated from the model")
def test_a_model_without_the_annotations_writes_no_behaviour_file(tmp_path: Path) -> None:
    """TC-2.2-6."""
    assert _run(_project(tmp_path)) == [], "the run succeeds"
    written = [p.name for p in (tmp_path / "gen").rglob("*") if p.is_file()]
    assert not [n for n in written if n.endswith((".roles.yaml", ".workflow.yaml"))], written
    assert not (tmp_path / "gen" / "workflows").exists(), "no workflows folder"
