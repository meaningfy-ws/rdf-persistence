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


BOTH = POLICY + WORKFLOWS.removeprefix("annotations:\n")


def _module(folder: Path, name: str, body: str = "") -> None:
    """A module ``name`` beside the root, with the annotations of ``body``."""
    text = HEADER.replace("name: library", f"name: {name}").replace("/library", f"/{name}")
    (folder / f"{name}.yaml").write_text(text + dedent(body), encoding="utf-8")


def _wrapper(folder: Path, modules: dict[str, str], root_body: str = "") -> Path:
    """A root ``wrapper`` that imports each module and the toolkit's prefixes, as a consumer does."""
    for name, body in modules.items():
        _module(folder, name, body)
    imports = (
        "".join(f"  - {name}\n" for name in modules) + "  - rdf_persistence/model/rp_prefixes\n"
    )
    path = folder / "wrapper.yaml"
    head = HEADER.replace("name: library", "name: wrapper")
    path.write_text(head + imports + dedent(root_body), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("modules", "root_body", "named"),
    [
        pytest.param({"converted": BOTH}, "", (), id="one module carries both: read from it"),
        pytest.param({"a": POLICY, "b": WORKFLOWS}, "", (), id="each annotation on its own module"),
        pytest.param({"a": POLICY}, WORKFLOWS, (), id="one on the root, the other on a module"),
        pytest.param({"a": POLICY, "b": POLICY}, "", ("rp_policy", "a", "b"), id="two modules"),
        pytest.param(
            {"a": POLICY}, POLICY, ("rp_policy", "a", "wrapper"), id="the root and a module"
        ),
        pytest.param(
            {"a": WORKFLOWS, "b": WORKFLOWS}, "", ("rp_workflows", "a", "b"), id="two workflows"
        ),
    ],
)
def test_an_annotation_is_read_from_its_one_carrier_and_two_carriers_are_refused(
    tmp_path: Path, modules: dict[str, str], root_body: str, named: tuple[str, ...]
) -> None:
    """TC-2.1-7: the root, else the one module that carries it; more than one is refused."""
    path = _wrapper(tmp_path, modules, root_body)
    found = _problems(path)
    if named:
        assert len(found) == 1, f"one problem, got {found}"
        assert all(part in found[0] for part in named), f"{found[0]!r} names {named}"
        return
    assert found == [], "no problem"
    view = load_schema(path)
    policy = policy_of(view)
    assert policy is not None, "the policy is read from its carrier"
    assert [r.role for r in policy.roles or []] == ["librarian", "reviewer"], "its roles"
    assert [w.workflow_name for w in workflows_of(view)] == ["review"], "its workflow"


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


@pytest.mark.parametrize(
    "file",
    ["library.roles.yaml", "review.workflow.yaml", "workflows/review.workflow.yaml"],
)
@pytest.mark.spec(
    "rp-generation",
    "Roles and workflows are generated from the model",
    "an annotation and a hand-written file",
)
def test_a_hand_written_file_without_the_annotation_is_ignored(tmp_path: Path, file: str) -> None:
    path = _root(tmp_path, "")
    (tmp_path / file).parent.mkdir(exist_ok=True)
    (tmp_path / file).write_text("roles: []\n", encoding="utf-8")
    assert _problems(path) == [], "no carrier, no conflict: the service may read the file"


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
