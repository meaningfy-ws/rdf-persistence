"""The roles and workflows a root schema carries as annotations (generator-boundary 2.1, D-5)."""

from pathlib import Path
from textwrap import dedent

import pytest

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.generated.rp_generation import (
    GenerationManifest,
    GenerationTarget,
    HardRule,
    ManifestEntry,
)
from rdf_persistence_generation.manifest import recorded_path, sha256_of, write_manifest
from rdf_persistence_generation.model_behaviour import (
    behaviour_problems,
    policy_of,
    recorded_outputs,
    workflows_of,
)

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
AGENT = "https://id.example.org/agents/assistant"


def _root(folder: Path, body: str = "", name: str = "library.yaml") -> Path:
    path = folder / name
    path.write_text(HEADER + dedent(body), encoding="utf-8")
    return path


def _problems(path: Path, recorded: frozenset[Path] = frozenset()) -> list[str]:
    found = behaviour_problems(load_schema(path), path, recorded)
    assert {p.rule for p in found} <= {HardRule.BEHAVIOUR.value}, "only the behaviour rule"
    return [f"{p.element}: {p.message}" for p in found]


pytestmark = pytest.mark.spec("rp-generation", "Roles and workflows are generated from the model")


def test_policy_of_reads_the_roles_of_the_root_schema(tmp_path: Path) -> None:
    """TC-2.1-1."""
    policy = policy_of(load_schema(_root(tmp_path, POLICY)))
    assert policy is not None, "the annotation is read"
    assert [r.role for r in policy.roles or []] == ["librarian", "reviewer"], "both roles"


def test_workflows_of_reads_the_workflows_of_the_root_schema(tmp_path: Path) -> None:
    """TC-2.1-2."""
    workflows = workflows_of(load_schema(_root(tmp_path, WORKFLOWS)))
    assert [w.workflow_name for w in workflows] == ["review"], "one workflow"
    assert workflows[0].initial_state == "draft", "its initial state"
    assert len(workflows[0].workflow_transitions or []) == 3, "three transitions"


def test_no_annotation_is_no_policy_no_workflow_no_problem(tmp_path: Path) -> None:
    """TC-2.1-3."""
    path = _root(tmp_path)
    view = load_schema(path)
    assert policy_of(view) is None, "no policy"
    assert workflows_of(view) == [], "no workflows"
    assert _problems(path) == [], "no problem"


@pytest.mark.parametrize(
    ("body", "named"),
    [
        pytest.param(
            POLICY.replace(
                "level: tenant, actions: [read, modify", "level: planet, actions: [read, modify"
            ),
            ("rp_policy", "roles[0]", "level"),
            id="TC-2.1-4-a role with an unknown level",
        ),
        pytest.param(
            "annotations:\n  rp_workflows:\n    tag: rp_workflows\n    value:\n      review: {}\n",
            ("rp_workflows", "a list of workflows"),
            id="TC-2.1-5-a mapping instead of a list",
        ),
        pytest.param(
            "annotations:\n  rp_policy:\n    tag: rp_policy\n    value: [librarian]\n",
            ("rp_policy", "a mapping"),
            id="rp_policy a list instead of a mapping",
        ),
        pytest.param(
            WORKFLOWS + WORKFLOWS.split("value:\n", 1)[1].replace("#review", "#again"),
            ("rp_workflows[0]", "rp_workflows[1]", "'review'"),
            id="TC-2.1-6-two workflows of one name",
        ),
    ],
)
def test_a_wrong_annotation_is_one_behaviour_problem_naming_it(
    tmp_path: Path, body: str, named: tuple[str, ...]
) -> None:
    found = _problems(_root(tmp_path, body))
    assert len(found) == 1, f"one problem, got {found}"
    assert all(part in found[0] for part in named), f"{found[0]!r} names {named}"


def test_an_annotation_on_an_imported_module_is_refused_and_not_read(tmp_path: Path) -> None:
    """TC-2.1-7."""
    (tmp_path / "part.yaml").write_text(
        HEADER.replace("name: library", "name: part").replace("/library", "/part") + dedent(POLICY),
        encoding="utf-8",
    )
    path = _root(tmp_path)
    path.write_text(path.read_text(encoding="utf-8") + "  - part\n", encoding="utf-8")
    found = _problems(path)
    assert len(found) == 1, f"one problem, got {found}"
    assert "part" in found[0], f"names the module: {found}"
    assert policy_of(load_schema(path)) is None, "an import's policy is not the root's"


@pytest.mark.parametrize(
    ("body", "file", "kept"),
    [
        pytest.param(POLICY, "library.roles.yaml", "rp_policy", id="TC-2.1-8-roles file"),
        pytest.param(WORKFLOWS, "review.workflow.yaml", "rp_workflows", id="workflow file beside"),
        pytest.param(WORKFLOWS, "workflows/review.workflow.yaml", "rp_workflows", id="workflows/"),
    ],
)
@pytest.mark.spec(
    "rp-generation",
    "Roles and workflows are generated from the model",
    "an annotation and a hand-written file",
)
def test_a_hand_written_file_of_the_same_kind_is_refused(
    tmp_path: Path, body: str, file: str, kept: str
) -> None:
    path = _root(tmp_path, body)
    (tmp_path / file).parent.mkdir(exist_ok=True)
    (tmp_path / file).write_text("roles: []\n", encoding="utf-8")
    found = _problems(path)
    assert len(found) == 1, f"one problem, got {found}"
    assert kept in found[0], f"names the annotation: {found[0]!r}"
    assert Path(file).name in found[0], f"names the file: {found[0]!r}"


def test_a_file_without_the_annotation_is_not_a_problem(tmp_path: Path) -> None:
    """The deprecated path: the files beside a schema that has no annotation."""
    path = _root(tmp_path)
    (tmp_path / "library.roles.yaml").write_text("roles: []\n", encoding="utf-8")
    assert _problems(path) == [], "no annotation, no conflict"


def test_an_agent_ceiling_is_kept(tmp_path: Path) -> None:
    """TC-2.1-9."""
    body = POLICY + f'      agents:\n        - {{agent: "{AGENT}", actions: [read]}}\n'
    policy = policy_of(load_schema(_root(tmp_path, body)))
    assert policy is not None, "the policy is read"
    assert [a.agent for a in policy.agents or []] == [AGENT], "the agent ceiling is kept"


def test_a_file_the_manifest_records_as_an_output_is_not_hand_written(tmp_path: Path) -> None:
    """TC-2.1-10: a target whose Python folder is the schema's folder checks clean at its next run."""
    (tmp_path / "lib").mkdir()
    (tmp_path / "pyproject.toml").write_text("[project]\n", encoding="utf-8")  # the manifests' base
    path = _root(tmp_path / "lib", POLICY)
    roles = tmp_path / "lib" / "library.roles.yaml"
    roles.write_text("roles: []\n", encoding="utf-8")
    target = GenerationTarget(schema_file="lib/library.yaml", package="library", python="lib")
    assert _problems(path, recorded_outputs(target, tmp_path)), (
        "no manifest: the file is a conflict"
    )
    entry = ManifestEntry(path=recorded_path(roles, tmp_path), sha256=sha256_of(roles))
    write_manifest(target, tmp_path, GenerationManifest(linkml="", inputs=[], outputs=[entry]))
    assert recorded_outputs(target, tmp_path) == {roles}, "the manifest records it"
    assert _problems(path, recorded_outputs(target, tmp_path)) == [], "recorded: no problem"
