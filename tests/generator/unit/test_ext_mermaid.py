"""Step 7 (D-8, PD-25): one Mermaid class diagram per module, marking roots and owned parts."""

from pathlib import Path

import pytest

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.generated.rp_generation import GenerationTarget
from rdf_persistence_generation.pipeline import Run
from rdf_persistence_generation.steps.order import DIAGRAMS_STEP

from .golden import TOY_TARGET, assert_matches_toy, run_toy

pytestmark = pytest.mark.spec(
    "rp-generation", "LinkML is the single source of every model artefact", confidence="medium"
)


@pytest.fixture(scope="module")
def rendered(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return run_toy(DIAGRAMS_STEP, tmp_path_factory.mktemp("diagrams"))


@pytest.fixture(scope="module")
def staged(rendered: Path) -> Path:
    return rendered / str(TOY_TARGET.diagrams)


def block(staged: Path, module: str, name: str) -> str:
    """The lines of ``class <name>`` in a module's diagram, up to its closing brace."""
    lines = (staged / f"{module}.mmd").read_text(encoding="utf-8").splitlines()
    start = lines.index(f"    class {name} {{")
    return "\n".join(lines[start : lines.index("    }", start) + 1])


def test_the_output_equals_the_committed_tree(rendered: Path) -> None:
    assert_matches_toy(rendered, "domain/generated/diagrams/**/*.mmd")


@pytest.mark.spec("rp-generation", "Each artefact goes to its declared place", confidence="medium")
def test_one_diagram_per_module_of_the_application(staged: Path) -> None:
    names = sorted(p.name for p in staged.glob("*.mmd"))
    assert names == [
        "audits.mmd",
        "books.mmd",
        "books_activities.mmd",
        "library.mmd",  # the root schema now defines the toy's ReviewComment extension
        "library_access.mmd",
        "library_tenant.mmd",
        "scans.mmd",
        "templates.mmd",
    ], "the modules that define classes, and not the metamodel's"


@pytest.mark.parametrize(
    ("module", "name", "stereotype"),
    [
        ("books", "Book", "root"),
        ("books", "Chapter", "owned"),
        ("books", "Note", "owned"),
        ("scans", "Scan", "root"),
        ("library_tenant", "Library", "root"),
        ("library_access", "LibraryAccess", "root"),
    ],
)
def test_roots_and_owned_parts_are_marked(
    staged: Path, module: str, name: str, stereotype: str
) -> None:
    assert f"<<{stereotype}>>" in block(staged, module, name), f"{name} is <<{stereotype}>>"


def test_ownership_is_a_composition_and_a_reference_an_arrow(staged: Path) -> None:
    books = (staged / "books.mmd").read_text(encoding="utf-8")
    scans = (staged / "scans.mmd").read_text(encoding="utf-8")
    assert '    Book "1" *-- "*" Chapter : chapters' in books, "a root composes its chapters"
    assert '    Chapter "1" *-- "*" Note : notes' in books, "a chapter composes its notes"
    assert '    Scan "1" --> "0..1" Book : scan_of' in scans, "a scan refers to its book"


def test_a_class_of_another_module_is_shown_by_name_only(staged: Path) -> None:
    scans = (staged / "scans.mmd").read_text(encoding="utf-8").splitlines()
    assert "    class Book" in scans, "the book is named"
    assert not any(line.startswith("    class Book {") for line in scans), "and not described"
    assert "    class Chapter" not in scans, "nothing else of books is drawn"


def test_an_internal_slot_is_not_drawn(staged: Path) -> None:
    assert "file_key" not in "".join(
        p.read_text(encoding="utf-8") for p in staged.rglob("*.mmd")
    ), "an internal slot is not drawn"


@pytest.mark.spec("rp-generation", "Each artefact goes to its declared place")
def test_an_unconfigured_target_writes_nothing(tmp_path: Path) -> None:
    run_toy(DIAGRAMS_STEP, tmp_path, TOY_TARGET.model_copy(update={"diagrams": None}))
    assert not list(tmp_path.iterdir()), "no diagrams folder, no output"


@pytest.mark.spec("rp-generation", "Generated output is reproducible")
def test_the_output_is_reproducible(staged: Path, tmp_path: Path) -> None:
    again = run_toy(DIAGRAMS_STEP, tmp_path) / str(TOY_TARGET.diagrams)
    first = {p.relative_to(staged): p.read_bytes() for p in staged.rglob("*.mmd")}
    assert first == {p.relative_to(again): p.read_bytes() for p in again.rglob("*.mmd")}, (
        "two runs differ"
    )


# --- one state diagram per workflow of the root schema's annotations (generator-boundary 2.3, D-7) ---

LIBRARY = """\
id: https://example.org/ns/library
name: library
prefixes:
  linkml: https://w3id.org/linkml/
  lib: https://example.org/ns/library#
default_prefix: lib
imports:
  - linkml:types
"""
REVIEW = """\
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
DIAGRAMS = GenerationTarget(schema_file="library.yaml", package="app.gen", diagrams="diagrams")


def run_library(tmp_path: Path, body: str) -> Path:
    """The diagrams step over a root schema of ``body``; returns its staged ``diagrams`` folder."""
    folder, staging = tmp_path / "project", tmp_path / "staging"
    folder.mkdir()
    staging.mkdir()
    (folder / "library.yaml").write_text(LIBRARY + body, encoding="utf-8")
    run = Run(DIAGRAMS, folder, staging, load_schema(folder / "library.yaml"), targets=(DIAGRAMS,))
    DIAGRAMS_STEP.run(run)
    return staging / "diagrams"


@pytest.mark.spec(
    "rp-generation",
    "The reference shows a class's workflow and the roles from the model",
    "the state diagram",
)
def test_a_workflow_of_the_annotations_is_drawn_as_a_state_diagram(tmp_path: Path) -> None:
    """TC-2.3-3."""
    diagram = run_library(tmp_path, REVIEW) / "workflows" / "review.mmd"
    assert diagram.read_text(encoding="utf-8") == (
        "stateDiagram-v2\n"
        "    [*] --> draft\n"
        "    draft --> in_review : librarian\n"
        "    in_review --> accepted : reviewer\n"
        "    in_review --> draft : reviewer (comment)\n"
    ), "the initial state, then one line per transition"


@pytest.mark.spec(
    "rp-generation", "The reference shows a class's workflow and the roles from the model"
)
def test_a_schema_with_no_workflow_writes_no_workflow_diagram(tmp_path: Path) -> None:
    assert not (run_library(tmp_path, "") / "workflows").exists(), "no workflows, no folder"
