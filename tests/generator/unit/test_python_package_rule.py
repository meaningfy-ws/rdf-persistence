"""The ``python_package`` rules end to end through ``rp-generate`` (generator-package DEC-7, PD-6)."""

from collections.abc import Callable
from pathlib import Path

import pytest
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.checks.python_package import python_package_problems
from rdf_persistence_generation.cli import main
from rdf_persistence_generation.config import read_targets
from rdf_persistence_generation.generated.rp_generation import HardRule
from rdf_persistence_generation.pipeline import Run, generate
from rdf_persistence_generation.problems import format_problem
from rdf_persistence_generation.steps import order

from .conftest import TOOLKIT_DOMAIN, theme_package
from .golden import ROOT_SCHEMA

pytestmark = pytest.mark.spec(
    "rp-generation", "The metamodel declares where its generated classes are imported from"
)

FILES_PACKAGE = theme_package("files")
ACCESS_PACKAGE = theme_package("access")

PACKAGE_RULES = {HardRule.PYTHON_PACKAGE.value, HardRule.PYTHON_PACKAGE_MISMATCH.value}
CONSUMER_ANNOTATION = "python_package: somewhere.else"

Edit = Callable[[str, str, str], None]


@pytest.fixture
def edit(toolkit_project: Path) -> Edit:
    def apply(module: str, old: str, new: str) -> None:
        path = toolkit_project / "model" / f"{module}.yaml"
        text = path.read_text(encoding="utf-8")
        assert old in text, f"{old!r} is not in {module}"
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    return apply


def _declare_consumer_package(folder: Path) -> None:
    path = folder / ROOT_SCHEMA
    text = path.read_text(encoding="utf-8")
    if "\nannotations:" in text:
        text = text.replace("\nannotations:", f"\nannotations:\n  {CONSUMER_ANNOTATION}", 1)
    else:
        text += f"\nannotations:\n  {CONSUMER_ANNOTATION}\n"
    path.write_text(text, encoding="utf-8")


def test_rp_generate_refuses_a_module_without_python_package_and_writes_nothing(
    toolkit_project: Path, edit: Edit, capsys: pytest.CaptureFixture[str]
) -> None:
    """Error matrix: a metamodel module lacks python_package."""
    edit("rp_files", f"python_package: {FILES_PACKAGE}", "unrelated: note")
    code = main(["--project", str(toolkit_project / "pyproject.toml")])
    err = capsys.readouterr().err
    assert code == 1, f"exit code; stderr was {err}"
    assert "rp_files" in err, "the module is named"
    assert "python_package" in err, "the annotation is named"
    assert sorted(p.name for p in toolkit_project.iterdir()) == ["model", "pyproject.toml"], (
        "nothing written, no staging folder left"
    )


@pytest.mark.spec(
    "rp-generation",
    "The metamodel declares where its generated classes are imported from",
    "an annotation that disagrees",
)
def test_rp_generate_refuses_a_disagreeing_package_naming_both_values_and_writes_nothing(
    toolkit_project: Path, edit: Edit, capsys: pytest.CaptureFixture[str]
) -> None:
    """Error matrix: the root's python_package disagrees with the toolkit target's package."""
    edit("rp", f"python_package: {TOOLKIT_DOMAIN}", "python_package: x.generated")
    code = main(["--project", str(toolkit_project / "pyproject.toml")])
    err = capsys.readouterr().err
    assert code == 1, f"exit code; stderr was {err}"
    for named in ("rp", "x.generated", TOOLKIT_DOMAIN):
        assert named in err, f"{named} is named"
    assert sorted(p.name for p in toolkit_project.iterdir()) == ["model", "pyproject.toml"], (
        "nothing written"
    )


UNKNOWN_PACKAGE = "x.unknown.domain.generated"


def _toolkit_problems(project: Path) -> list[str]:
    targets = read_targets(project / "pyproject.toml")
    return [format_problem(p) for p in generate(targets, project, (order.HARD_STEP,), check=True)]


@pytest.mark.spec(
    "rp-generation",
    "A module of another target is imported, not generated again",
    "a package no target generates",
)
def test_a_toolkit_module_beside_the_root_naming_a_package_no_target_generates_is_refused(
    toolkit_project: Path, edit: Edit
) -> None:
    """E-2: the module is not generated here, and no toolkit entry generates it either."""
    edit("rp_access", f"python_package: {ACCESS_PACKAGE}", f"python_package: {UNKNOWN_PACKAGE}")
    found = _toolkit_problems(toolkit_project)
    expected = (
        f"rp_access names python_package {UNKNOWN_PACKAGE}, which no toolkit target generates"
    )
    assert [line for line in found if "rp_access" in line], found
    assert any(
        HardRule.PYTHON_PACKAGE_MISMATCH.value in line and expected in line for line in found
    ), f"{expected!r} is reported: {found}"


@pytest.mark.spec(
    "rp-generation",
    "A module of another target is imported, not generated again",
    "a package whose target does not generate the module",
)
def test_a_toolkit_module_naming_a_toolkit_package_whose_target_does_not_generate_it_is_refused(
    toolkit_project: Path, edit: Edit
) -> None:
    """E-2 (192-a): the package is a toolkit target's, but that target does not generate the module."""
    edit("rp_access", f"python_package: {ACCESS_PACKAGE}", f"python_package: {FILES_PACKAGE}")
    found = _toolkit_problems(toolkit_project)
    expected = (
        f"rp_access names python_package {FILES_PACKAGE}, "
        "whose target rp_files.yaml does not generate it"
    )
    assert any(
        HardRule.PYTHON_PACKAGE_MISMATCH.value in line and expected in line for line in found
    ), f"{expected!r} is reported: {found}"


def _view_and_folder(project: Path) -> tuple[SchemaView, Path]:
    path = project / "model" / "rp.yaml"
    return load_schema(path), path.parent


@pytest.mark.spec(
    "rp-generation",
    "A module of another target is imported, not generated again",
    confidence="medium",
)
def test_generated_by_is_asked_only_for_toolkit_packages_and_never_on_an_applications_run(
    toolkit_project: Path, edit: Edit
) -> None:
    """PD-6: only a named toolkit package is looked up (memoised by the step); an application's run looks up none."""
    edit("rp_access", f"python_package: {ACCESS_PACKAGE}", f"python_package: {FILES_PACKAGE}")
    view, folder = _view_and_folder(toolkit_project)
    asked: list[str] = []

    def generated_by(package: str) -> tuple[str, frozenset[str]]:
        asked.append(package)
        return "rp_files.yaml", frozenset({"rp_files"})

    packages = tuple(t.package for t in read_targets(toolkit_project / "pyproject.toml"))
    python_package_problems(view, folder, TOOLKIT_DOMAIN, packages, generated_by)
    assert FILES_PACKAGE in asked, f"the named package is asked: {asked}"
    assert set(asked) <= set(packages), f"only toolkit packages are asked: {asked}"

    asked.clear()
    python_package_problems(view, folder, TOOLKIT_DOMAIN, (), generated_by)
    assert asked == [], "an application's run (no toolkit packages) never asks"


@pytest.mark.spec("rp-generation", "A module of another target is imported, not generated again")
@pytest.mark.spec(
    "rp-generation",
    "The metamodel declares where its generated classes are imported from",
    "a module beside the root that names another package",
)
def test_a_toolkit_module_beside_the_root_naming_another_toolkit_targets_package_passes(
    toolkit_project: Path, edit: Edit
) -> None:
    """E-2: the other side: a toolkit entry generates that package."""
    edit("rp_access", f"python_package: {ACCESS_PACKAGE}", f"python_package: {UNKNOWN_PACKAGE}")
    pyproject = toolkit_project / "pyproject.toml"
    pyproject.write_text(
        pyproject.read_text(encoding="utf-8")
        + f'\n[[tool.rp-generate]]\nschema = "model/rp_access.yaml"\npackage = "{UNKNOWN_PACKAGE}"\n'
        'regenerate-command = "make generate"\nopenapi = false\n',
        encoding="utf-8",
    )
    assert [p for p in _toolkit_problems(toolkit_project) if "rp_access" in p] == [], "allowed"


def test_a_consumer_python_package_is_never_checked_and_leaves_the_output_unchanged(
    toy_copy: Path, tmp_path: Path
) -> None:
    """TC-37 (consumer half): a consumer's own python_package is neither required nor compared (PD-6)."""
    target = read_targets(toy_copy / "pyproject.toml")[0]

    def render(folder: Path) -> dict[str, str]:
        out = tmp_path / folder.name
        order.PYTHON_STEP.run(Run(target, folder, out, load_schema(folder / ROOT_SCHEMA)))
        return {str(p.relative_to(out)): p.read_text(encoding="utf-8") for p in out.rglob("*.py")}

    before = render(toy_copy)
    _declare_consumer_package(toy_copy)
    found = generate([target], toy_copy, (order.HARD_STEP,), check=True)
    assert [format_problem(p) for p in found if p.rule in PACKAGE_RULES] == [], "no rule fires"
    assert render(toy_copy) == before, "the consumer's python_package changed generated code"
