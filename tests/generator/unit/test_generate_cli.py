"""rp-generate: exit codes, the lint gate, atomic output and --check (PD-2, PD-18)."""

import importlib
import sys
from pathlib import Path

import linkml.linter.linter as linkml_linter
import pytest
from linkml_runtime.utils.schemaview import SchemaView

import rdf_persistence_generation as generation
from rdf_persistence.schema.services.schema import metamodel_importmap
from rdf_persistence_generation.cli import build_parser, main
from rdf_persistence_generation.config import read_targets
from rdf_persistence_generation.exceptions import StepError
from rdf_persistence_generation.generated.rp_generation import CheckProblem
from rdf_persistence_generation.pipeline import Run, RunOptions, Step, generate
from rdf_persistence_generation.steps import lint
from tests.generator.unit.golden import PYPROJECT, SCHEMA, project

pytestmark = pytest.mark.spec("rp-generation", confidence="medium")

OUTPUT = Path("app/domain/generated/m.py")
PROJECT_FILES = ["app", "m.yaml", "migrations", "pyproject.toml"]  # what a run leaves in the folder


def tree(root: Path) -> dict[Path, bytes]:
    return {p.relative_to(root): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


@pytest.mark.spec("rp-generation", "Each artefact goes to its declared place")
def test_a_run_writes_the_classes_to_the_package_folder(tmp_path: Path) -> None:
    assert main(["--project", str(project(tmp_path))]) == 0, "the run failed"
    assert "class Thing(Described, AggregateRoot)" in (tmp_path / OUTPUT).read_text(), (
        "no class written"
    )


@pytest.mark.spec("rp-generation", "Each artefact goes to its declared place", confidence="medium")
def test_a_run_leaves_no_staging_folder_behind(tmp_path: Path) -> None:
    main(["--project", str(project(tmp_path))])
    assert sorted(p.name for p in tmp_path.iterdir()) == PROJECT_FILES, (
        "only the project files remain after a run"
    )


@pytest.fixture
def without_linkml(monkeypatch: pytest.MonkeyPatch) -> None:
    """``linkml`` cannot be imported and the pipeline's steps are not loaded."""
    for name in [
        m for m in sys.modules if m.startswith("linkml.")
    ]:  # a cached submodule would import
        monkeypatch.delitem(sys.modules, name)
    monkeypatch.setitem(sys.modules, "linkml", None)  # X5
    steps = "rdf_persistence_generation.steps"
    for name in [
        m for m in sys.modules if m == steps or m.startswith(f"{steps}.")
    ]:  # X5: its parts too
        monkeypatch.delitem(sys.modules, name)
    monkeypatch.delattr(generation, "steps")  # X5: a from-import would find the attribute


@pytest.mark.usefixtures("without_linkml")
def test_a_missing_extra_exits_2_naming_the_extra(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--project", str(project(tmp_path))]) == 2, "wrong exit code"
    assert "install rdf-persistence[generate]" in capsys.readouterr().err, "no install hint"
    assert not (tmp_path / "app").exists(), "something was written"


@pytest.mark.usefixtures("without_linkml")
def test_listing_the_python_folders_needs_no_linkml(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The flag writes nothing, so it works without the ``generate`` extra (issue #164)."""
    monkeypatch.chdir(tmp_path)
    assert main(["--project", str(project(tmp_path)), "--list-python-folders"]) == 0, (
        "the listing failed without linkml"
    )
    captured = capsys.readouterr()
    assert captured.out.split() == ["app/domain/generated"], captured.out
    assert "install rdf-persistence" not in captured.err, "the install hint was printed"
    assert not (tmp_path / "app").exists(), "something was written"


def test_a_bad_configuration_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--project", str(tmp_path / "pyproject.toml")]) == 2, "wrong exit code"
    assert "no [tool.rp-generate]" in capsys.readouterr().err, "the problem was not named"


@pytest.mark.spec(
    "rp-schema-migrations",
    "A project that re-seeds may reset the lock at an unchanged version",
    "a target that does not declare it re-seeds",
)
@pytest.mark.parametrize(
    ("flags", "pyproject", "message"),
    [
        pytest.param(
            ["--reset-lock", "--check"],
            PYPROJECT + "reseeds = true\n",
            "--reset-lock writes the lock; it cannot run with --check",
            id="E-13-with-check",
        ),
        pytest.param(
            ["--reset-lock"],
            PYPROJECT,
            "--reset-lock needs reseeds = true on a target with migrations",
            id="E-22-no-target-reseeds",
        ),
        pytest.param(
            ["--reset-lock"],
            PYPROJECT.replace('migrations = "migrations"\n', "") + "reseeds = true\n",
            "--reset-lock needs reseeds = true on a target with migrations",
            id="E-22-reseeds-without-migrations",
        ),
    ],
)
def test_a_reset_lock_that_cannot_run_is_a_usage_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    flags: list[str],
    pyproject: str,
    message: str,
) -> None:
    code = main(["--project", str(project(tmp_path, pyproject=pyproject)), *flags])
    assert code == 2, "wrong exit code"
    assert f"rp-generate: {message}" in capsys.readouterr().err, "the problem was not named"
    assert not (tmp_path / "app").exists(), "something was written"


@pytest.mark.spec(
    "rp-generation", "Generation fails on missing IRIs, labels or definitions", confidence="medium"
)
@pytest.mark.parametrize(
    ("rule", "break_schema", "element"),
    [
        ("recommended", lambda s: s.replace("    description: A thing.\n", ""), "Class 'Thing'"),
        ("standard_naming", lambda s: s.replace("Thing:", "thing_one:"), "'thing_one'"),
        (
            "canonical_prefixes",
            lambda s: s.replace("  linkml:", "  dct: http://purl.org/dc/terms/\n  linkml:"),
            "'dct'",
        ),
    ],
    ids=["recommended", "standard_naming", "canonical_prefixes"],
)
def test_a_raised_lint_rule_fails_the_run_and_names_the_element(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], rule: str, break_schema, element: str
) -> None:
    pyproject = project(tmp_path)
    (tmp_path / "m.yaml").write_text(break_schema(SCHEMA), encoding="utf-8")
    assert main(["--project", str(pyproject)]) == 1, f"{rule} did not fail the run"
    error = capsys.readouterr().err
    assert rule in error, f"the rule {rule} is not named"
    assert element in error, f"{element} is not named"


@pytest.mark.spec(
    "rp-generation", "Generation fails on missing IRIs, labels or definitions", confidence="medium"
)
def test_every_raised_rule_has_a_row_in_the_table() -> None:
    assert set(lint.raised_rules()) == {"recommended", "standard_naming", "canonical_prefixes"}, (
        "the raised rules changed: give the new rule a row in the lint test table"
    )


@pytest.mark.spec(
    "rp-generation", "Generation fails on missing IRIs, labels or definitions", confidence="medium"
)
def test_a_lint_problem_in_an_imported_module_fails_the_run(tmp_path: Path, capsys) -> None:
    pyproject = project(tmp_path, SCHEMA.replace("  - linkml:types", "  - linkml:types\n  - part"))
    (tmp_path / "part.yaml").write_text(
        SCHEMA.replace("name: m", "name: part")
        .replace("Thing:", "Part:")
        .replace("    description: A thing.\n", ""),
        encoding="utf-8",
    )
    assert main(["--project", str(pyproject)]) == 1, "the module's problem was ignored"
    assert "Class 'Part'" in capsys.readouterr().err, "the module's class is not named"


@pytest.mark.spec("rp-generation", "Each artefact goes to its declared place")
def test_a_failed_lint_leaves_the_previous_output_byte_identical(tmp_path: Path) -> None:
    pyproject = project(tmp_path)
    assert main(["--project", str(pyproject)]) == 0, "the first run succeeds"
    before = tree(tmp_path)
    (tmp_path / "m.yaml").write_text(SCHEMA.replace("Thing:", "thing_one:"), encoding="utf-8")
    broken = tree(tmp_path)
    assert main(["--project", str(pyproject)]) == 1, "the run with a failed lint fails"
    assert tree(tmp_path) == broken, "a failed run changed a file"
    assert broken[OUTPUT] == before[OUTPUT], "the previous output was touched"


def write_then(outcome: Step) -> tuple[Step, ...]:
    def write(run: Run) -> None:
        run.staged(Path("app/domain/generated/new.py")).write_text("new", encoding="utf-8")

    return (Step("write", write, writes=True), outcome)


@pytest.mark.spec("rp-generation", "Each artefact goes to its declared place")
def test_a_failure_after_a_write_moves_nothing_into_place(tmp_path: Path) -> None:

    pyproject = project(tmp_path)
    old = tmp_path / "app/domain/generated/old.py"
    old.parent.mkdir(parents=True)
    old.write_text("old", encoding="utf-8")

    def fail(run: Run) -> None:
        raise StepError([CheckProblem(message="boom")])

    targets = read_targets(pyproject, build_parser().parse_args([]))
    problems = generate(targets, tmp_path, write_then(Step("fail", fail)), check=False)
    assert problems == [CheckProblem(schema_file="m.yaml", step="fail", message="boom")], (
        "the failure was not reported"
    )
    assert tree(tmp_path / "app") == {Path("domain/generated/old.py"): b"old"}, (
        "output moved before success"
    )


@pytest.mark.spec("rp-generation", "Each artefact goes to its declared place", confidence="medium")
def test_a_successful_pipeline_moves_every_staged_file(tmp_path: Path) -> None:

    pyproject = project(tmp_path)
    ok = Step("ok", lambda run: None)
    targets = read_targets(pyproject, build_parser().parse_args([]))
    assert generate(targets, tmp_path, write_then(ok), check=False) == [], (
        "a successful pipeline reports no problems"
    )
    assert (tmp_path / "app/domain/generated/new.py").read_text() == "new", (
        "the staged file did not arrive"
    )


SECOND_TARGET = '\n[[tool.rp-generate]]\nschema = "n.yaml"\npackage = "app.n.domain.generated"\n'
NEW_FILE = Path("app/domain/generated/new.py")


def _write_in_python_folder(run: Run) -> None:
    run.staged(run.python_dir / "new.py").write_text("new", encoding="utf-8")


write_own_file = Step("write", _write_in_python_folder, writes=True)


def two_targets(tmp_path: Path, second_schema: str | None = None) -> list:
    """A project of two targets, ``m.yaml`` and ``n.yaml`` (T5)."""
    first = PYPROJECT.replace("[tool.rp-generate]", "[[tool.rp-generate]]")
    pyproject = project(tmp_path, pyproject=first + SECOND_TARGET)
    second = SCHEMA.replace("ns/m", "ns/n").replace("name: m", "name: n")
    (tmp_path / "n.yaml").write_text(second_schema or second, encoding="utf-8")
    return read_targets(pyproject, build_parser().parse_args([]))


@pytest.mark.spec("rp-generation", "One IRI names one element across a project's targets")
@pytest.mark.parametrize(
    ("check", "found", "outcome"),
    [
        (False, [], "published"),
        (False, [CheckProblem(message="clash")], "stopped"),
        (True, [CheckProblem(message="clash")], "stopped"),
    ],
    ids=["passes-and-publishes", "problem-stops-the-publish", "problem-fails-a-check"],
)
def test_a_project_check_sees_every_target_and_stops_the_publish(
    tmp_path: Path, check: bool, found: list[CheckProblem], outcome: str
) -> None:
    """T5: the check runs once the targets passed, on every target's view; its problem is a project-check step."""
    targets = two_targets(tmp_path)
    seen: list[list[str]] = []

    def project_check(views: object, base: Path) -> list[CheckProblem]:
        seen.append([str(view.schema.id) for view in views])  # type: ignore[attr-defined]
        return found

    problems = generate(
        targets,
        tmp_path,
        (write_own_file,),
        check=check,
        options=RunOptions(project_checks=(project_check,)),
    )

    assert seen == [["https://example.org/ns/m", "https://example.org/ns/n"]], (
        "the check must run once, on the views of both targets"
    )
    assert problems == [p.replaced(step="project check") for p in found], "the problems differ"
    assert (tmp_path / NEW_FILE).exists() == (outcome == "published"), f"output must be {outcome}"


@pytest.mark.spec("rp-generation", "One IRI names one element across a project's targets")
def test_a_target_that_fails_to_load_gives_its_problem_and_no_project_check(
    tmp_path: Path,
) -> None:
    """E-9."""
    targets = two_targets(tmp_path, second_schema="id: [")
    calls: list[object] = []

    def project_check(views: object, base: Path) -> list[CheckProblem]:
        calls.append(views)
        return [CheckProblem(message="clash")]

    problems = generate(
        targets,
        tmp_path,
        (write_own_file,),
        check=False,
        options=RunOptions(project_checks=(project_check,)),
    )

    assert [(p.schema_file, p.step) for p in problems] == [("n.yaml", "load")], (
        "only the load problem is reported"
    )
    assert calls == [], "the project check must not run when a target failed"
    assert not (tmp_path / NEW_FILE).exists(), "nothing may be published"


@pytest.mark.spec("rp-generation", "Stale or edited generated output is detected")
def test_check_writes_nothing(tmp_path: Path) -> None:
    pyproject = project(tmp_path)
    assert main(["--project", str(pyproject)]) == 0, "the project must generate"
    before = tree(tmp_path)
    assert main(["--project", str(pyproject), "--check"]) == 0, "a fresh project failed --check"
    assert tree(tmp_path) == before, "--check wrote files"
    assert sorted(p.name for p in tmp_path.iterdir()) == PROJECT_FILES, (
        "a check leaves only the project files"
    )


@pytest.mark.spec(
    "rp-generation", "Stale or edited generated output is detected", confidence="medium"
)
def test_check_fails_on_a_lint_problem(tmp_path: Path) -> None:
    pyproject = project(tmp_path, SCHEMA.replace("Thing:", "thing_one:"))
    assert main(["--project", str(pyproject), "--check"]) == 1, "--check ignored the lint"


def test_the_linter_patch_targets_a_name_linkml_still_has() -> None:
    """The lint step patches the SchemaView ``Linter`` looks up in its module (PD-22); if a linkml
    upgrade moves it, this fails by name instead of the lint silently losing the metamodel map."""
    module_name, _, attribute = lint.LINTER_SCHEMA_VIEW.rpartition(".")
    assert module_name == "linkml.linter.linter", "the patched module changed"
    assert attribute == "SchemaView", "the patched name changed"
    assert getattr(importlib.import_module(module_name), attribute) is SchemaView, (
        "linkml's Linter no longer builds its own SchemaView by that name"
    )


def test_inside_the_patch_the_linter_opens_schemas_through_the_metamodel_map() -> None:
    with lint.metamodel_aware_linter():
        view = linkml_linter.SchemaView("rdf_persistence/model/rp.yaml")
    assert view.importmap == metamodel_importmap(), "the linter would not find the metamodel"
    assert linkml_linter.SchemaView is SchemaView, "the patch was not undone"
