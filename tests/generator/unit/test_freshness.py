"""The generation manifest and `rp-generate --check` (PD-26): stale input, edited output, version."""

import subprocess
import sys
from pathlib import Path

import pytest

import rdf_persistence_generation as generation
from rdf_persistence.schema.services.schema import PACKAGE_DIR
from rdf_persistence_generation import manifest as manifest_module
from rdf_persistence_generation.cli import main
from rdf_persistence_generation.config import GENERATOR_DIR, read_targets
from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    GenerationManifest,
    GenerationTarget,
)
from rdf_persistence_generation.library_interface import READING
from rdf_persistence_generation.manifest import recorded_path, resolve_recorded

from .golden import DEFAULT_HINT, MANIFEST, NAMED, PYPROJECT, SCHEMA, check, project, read_manifest

pytestmark = pytest.mark.spec("rp-generation", "Stale or edited generated output is detected")

OUTPUT = "app/domain/generated/m.py"
PART = SCHEMA.replace("name: m", "name: part").replace("Thing:", "Part:").replace("things", "parts")
NESTED = """
[[tool.rp-generate]]
schema = "m.yaml"
package = "app.domain.generated"
migrations = "migrations"

[[tool.rp-generate]]
schema = "part.yaml"
package = "app.domain.generated.inner"
migrations = "part_migrations"
"""
WITH_PART = SCHEMA.replace("  - linkml:types", "  - linkml:types\n  - part")


@pytest.fixture
def generated(tmp_path: Path) -> Path:
    """A generated one-schema project; returns its pyproject.toml."""
    pyproject = project(tmp_path)
    assert main(["--project", str(pyproject)]) == 0, "the project must generate"
    return pyproject


def test_a_fresh_run_passes_the_check(generated: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, error = check(generated, capsys)
    assert code == 0, f"a fresh run failed the check: {error}"


def test_the_manifest_lists_sorted_posix_paths_with_raw_byte_hashes(generated: Path) -> None:
    manifest = read_manifest(generated)
    inputs = {entry.path: entry.sha256 for entry in manifest.inputs}
    paths = [entry.path for entry in manifest.inputs]
    assert paths == sorted(paths), "inputs are not sorted by path"
    assert OUTPUT in [e.path for e in manifest.outputs], "the generated module is not an output"
    assert str(MANIFEST) not in [e.path for e in manifest.outputs], "the manifest lists itself"
    assert inputs["m.yaml"] == manifest_module.sha256_of(generated.parent / "m.yaml"), (
        "the hash is not over the file's bytes"
    )


def test_package_inputs_are_recorded_under_the_package_name(generated: Path) -> None:
    paths = [entry.path for entry in read_manifest(generated).inputs]
    assert "rdf_persistence/model/rp_core.yaml" in paths, "the metamodel is not an input"
    assert "rdf_persistence_generation/cli.py" in paths, "the generator code is not an input"
    assert any(p.startswith("rdf_persistence_generation/templates/") for p in paths), (
        "the templates are not inputs"
    )


def test_every_module_that_decides_how_a_schema_is_read_is_an_input(generated: Path) -> None:
    paths = {entry.path for entry in read_manifest(generated).inputs}
    readers = {module.replace(".", "/") + ".py" for module in READING if ".schema" in module}
    assert {
        "rdf_persistence/schema/services/schema.py",
        "rdf_persistence/schema/services/schema_structure.py",
    } <= readers, "the interface lists no schema reader"
    assert readers <= paths, f"not inputs: {sorted(readers - paths)}"


def test_linkml_types_and_the_generated_folder_are_not_inputs(generated: Path) -> None:
    paths = [entry.path for entry in read_manifest(generated).inputs]
    assert not [p for p in paths if "types.yaml" in p], "linkml:types is an input"
    assert not [p for p in paths if p.startswith("rdf_persistence_generation/generated/")], (
        "the toolkit's own generated folder is an input"
    )


@pytest.mark.spec(
    "rp-generation", "Stale or edited generated output is detected", confidence="medium"
)
def test_the_generators_testkit_modules_are_not_inputs(generated: Path) -> None:
    """The freshness plugin, conformance, round trip and strategies never shape the output (TC-09)."""
    testkit = sorted(manifest_module.GENERATION_DIR.joinpath("testkit").glob("*.py"))
    assert testkit, "the scan found no generator testkit module"
    paths = [entry.path for entry in read_manifest(generated).inputs]
    assert not [p for p in paths if p.startswith("rdf_persistence_generation/testkit/")], (
        "a generator testkit module is an input"
    )
    assert "rdf_persistence_generation/manifest.py" in paths, "the generator's modules stay inputs"


def test_a_schema_changed_without_regenerating_is_stale_and_named(
    generated: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    schema = generated.parent / "m.yaml"
    schema.write_text(schema.read_text() + "# changed\n", encoding="utf-8")
    code, error = check(generated, capsys)
    assert code == 1, "a stale input passed the check"
    assert "m.yaml" in error, "the changed schema is not named"
    assert DEFAULT_HINT in error, "the fixing command is not named"


BASE_TEMPLATE = "rdf_persistence_generation/templates/pydantic/base_model.py.jinja"


@pytest.mark.spec(
    "rp-package-boundaries",
    "The public names survive the move, the old deep paths do not",
    "a consumer's generated code before it regenerates",
)
def test_a_consumer_generated_before_the_template_line_changed_is_stale_and_named(
    generated: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """thematic-structure D-26: code that imported ``RpModel`` from the old path is asked to regenerate.

    The consumer's generated code imports ``RpModel`` from ``rdf_persistence``; a manifest written
    when the template said another module records another hash of it, so the check names the template.
    """
    output = (generated.parent / OUTPUT).read_text(encoding="utf-8")
    assert "from rdf_persistence import RpModel" in output, (
        "a consumer imports RpModel from the top"
    )
    path = generated.parent / MANIFEST
    recorded = next(e.sha256 for e in read_manifest(generated).inputs if e.path == BASE_TEMPLATE)
    path.write_text(path.read_text(encoding="utf-8").replace(recorded, "0" * 64), encoding="utf-8")

    code, error = check(generated, capsys)

    assert code == 1, "code made by an older template passed the check"
    assert BASE_TEMPLATE in error, "the changed template is not named"
    assert DEFAULT_HINT in error, "the fixing command is not named"


@pytest.mark.spec(
    "rp-generation",
    "Stale or edited generated output is detected",
    "a generated file edited by hand",
)
def test_a_generated_file_edited_by_hand_is_named(
    generated: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = generated.parent / OUTPUT
    output.write_text(output.read_text() + "# by hand\n", encoding="utf-8")
    code, error = check(generated, capsys)
    assert code == 1, "an edited output passed the check"
    assert OUTPUT in error, "the edited file is not named"
    assert DEFAULT_HINT in error, "the fixing command is not named"


def test_a_missing_output_is_named(generated: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (generated.parent / OUTPUT).unlink()
    code, error = check(generated, capsys)
    assert code == 1, "a missing output passed the check"
    assert OUTPUT in error, "the missing file is not named"


def test_a_project_never_generated_fails_the_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, error = check(project(tmp_path), capsys)
    assert code == 1, "a project without a manifest passed the check"
    assert DEFAULT_HINT in error, "the fixing command is not named"


def rewritten(pyproject: Path, *, linkml: str | None = None, rehash: dict[str, str] | None = None):
    """Rewrite each target's recorded manifest: its ``linkml`` version, and the hash of the inputs in ``rehash``."""
    base = pyproject.parent
    for target in read_targets(pyproject):
        recorded = manifest_module.read_manifest(target, base)
        assert recorded is not None, "the project was generated, so it has a manifest"
        changes: dict = {}
        if linkml is not None:
            changes["linkml"] = linkml
        if rehash:
            changes["inputs"] = [
                entry.model_copy(update={"sha256": rehash.get(entry.path, entry.sha256)})
                for entry in recorded.inputs or []
            ]
        manifest_module.write_manifest(target, base, recorded.model_copy(update=changes))


def test_a_changed_linkml_version_is_stale(
    generated: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rewritten(generated, linkml="0.0.1")
    code, error = check(generated, capsys)
    assert code == 1, "a different linkml version passed the check"
    assert "linkml" in error, "the version is not named"


def test_without_the_extra_the_comparison_runs_and_the_version_is_not_compared(
    generated: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in [m for m in sys.modules if m.startswith("linkml.")]:
        monkeypatch.delitem(sys.modules, name)
    monkeypatch.setitem(sys.modules, "linkml", None)  # X5
    monkeypatch.setitem(sys.modules, "mypy", None)  # X5: the extra brings it (#242)
    steps = "rdf_persistence_generation.steps"
    for name in [
        m for m in sys.modules if m == steps or m.startswith(f"{steps}.")
    ]:  # X5: its parts too
        monkeypatch.delitem(sys.modules, name, raising=False)
    monkeypatch.delattr(  # X5
        generation, "steps", raising=False
    )  # a from-import would find the attribute
    monkeypatch.setattr(manifest_module, "linkml_version", lambda: None)  # X5
    code, error = check(generated, capsys)
    assert code == 0, f"the comparison failed without the extra: {error}"
    (generated.parent / "m.yaml").write_text(SCHEMA + "# changed\n", encoding="utf-8")
    code, error = check(generated, capsys)
    assert code == 1, "a stale input passed without the extra"
    assert "m.yaml" in error, "the changed schema is not named"


def test_a_second_run_deletes_what_it_no_longer_generates_and_keeps_foreign_files(
    tmp_path: Path,
) -> None:
    pyproject = project(tmp_path, WITH_PART)
    (tmp_path / "part.yaml").write_text(PART, encoding="utf-8")
    assert main(["--project", str(pyproject)]) == 0, "the two-module project must generate"
    part = tmp_path / "app/domain/generated/part.py"
    assert part.is_file(), "the first run did not write the imported module"
    foreign = tmp_path / "app/domain/generated/notes.txt"
    foreign.write_text("mine", encoding="utf-8")
    # a class leaves with the part, so the schema needs a new version (PD-3)
    (tmp_path / "m.yaml").write_text(
        SCHEMA.replace('version: "1"', 'version: "2"'), encoding="utf-8"
    )
    assert main(["--project", str(pyproject)]) == 0, "the second run failed"
    assert not part.exists(), "a file the schema no longer generates was kept"
    assert foreign.read_text() == "mine", "a file the manifest does not list was touched"


def test_nested_target_folders_keep_each_manifest_apart(tmp_path: Path) -> None:
    pyproject = project(tmp_path, pyproject=NESTED)
    (tmp_path / "part.yaml").write_text(PART, encoding="utf-8")
    assert main(["--project", str(pyproject)]) == 0, "the two targets must generate"
    outer = GenerationManifest.model_validate_json(
        (tmp_path / "app/domain/generated/rp-manifest.json").read_text()
    )
    assert not [e for e in outer.outputs if "/inner/" in e.path], (
        "the outer manifest lists the inner"
    )
    assert (tmp_path / "app/domain/generated/inner/rp-manifest.json").is_file(), "no inner manifest"


TWO_COMMANDS = """
[[tool.rp-generate]]
schema = "m.yaml"
package = "app.domain.generated"
migrations = "migrations"
regenerate-command = "make a"

[[tool.rp-generate]]
schema = "part.yaml"
package = "app.domain.generated.inner"
migrations = "part_migrations"
regenerate-command = "make b"
"""


def stale(tmp_path: Path, pyproject: str, *changed: str) -> Path:
    """A generated project (schemas m.yaml and part.yaml) whose ``changed`` schemas then change."""
    path = project(tmp_path, SCHEMA, pyproject)
    (tmp_path / "part.yaml").write_text(PART, encoding="utf-8")
    assert main(["--project", str(path)]) == 0, "the project must generate"
    for name in changed:
        file = tmp_path / name
        file.write_text(file.read_text() + "# changed\n", encoding="utf-8")
    return path


@pytest.mark.spec(
    "rp-generation",
    "Stale or edited generated output is detected",
    "an application that sets no command",
)
@pytest.mark.slow
def test_without_a_command_the_hint_names_rp_generate(
    generated: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (generated.parent / "m.yaml").write_text(SCHEMA + "# changed\n", encoding="utf-8")
    _, error = check(generated, capsys)
    assert error.rstrip().endswith(DEFAULT_HINT), "the default command is not the hint"


@pytest.mark.spec(
    "rp-generation",
    "Stale or edited generated output is detected",
    "an application that names its own command",
)
def test_an_entry_names_its_own_command_in_the_hint(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = stale(tmp_path, PYPROJECT + NAMED, "m.yaml")
    _, error = check(path, capsys)
    assert error.rstrip().endswith(
        "run `make generate-models` to regenerate, then commit the result"
    ), "the entry's command is not named"
    assert "rp-generate`" not in error, "the default is named beside the entry's command"


@pytest.mark.slow
def test_the_hint_names_the_command_of_each_stale_entry_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = stale(tmp_path, TWO_COMMANDS, "m.yaml", "part.yaml")
    assert (
        check(path, capsys)[1]
        .rstrip()
        .endswith("run `make a` or `make b` to regenerate, then commit the result")
    ), "both not named"
    (tmp_path / "other").mkdir()
    path = stale(tmp_path / "other", TWO_COMMANDS, "part.yaml")
    assert (
        check(path, capsys)[1]
        .rstrip()
        .endswith("run `make b` to regenerate, then commit the result")
    ), "a fresh entry's is named"


@pytest.mark.slow
def test_stale_targets_lists_only_the_targets_with_problems(
    tmp_path: Path,
) -> None:
    path = stale(tmp_path, TWO_COMMANDS, "part.yaml")
    targets = read_targets(path)
    ((target, problems),) = manifest_module.stale_targets(targets, tmp_path)
    assert target.regenerate_command == "make b", "the fresh target is listed"
    assert problems, "a stale target has no problem"
    assert manifest_module.freshness_problems(targets, tmp_path) == problems, "not the flattening"


def _problem(message: str) -> CheckProblem:
    return CheckProblem(message=message)


SHARED = "stale input: rdf_persistence_generation/cli.py (changed)"


@pytest.mark.spec(
    "rp-generation", "Stale or edited generated output is detected", confidence="medium"
)
def test_a_problem_shared_by_several_targets_is_reported_once_naming_them() -> None:
    """Issue #164 item 4: an edited generator module is one line, not one per target."""
    targets = [GenerationTarget(schema=f"{name}.yaml", package=f"app.{name}") for name in "abc"]
    stale = [
        (targets[0], [_problem(SHARED)]),
        (targets[1], [_problem(SHARED), _problem("edited by hand: app/b/b.py")]),
        (targets[2], [_problem(SHARED)]),
    ]
    report = [problem.message for problem in manifest_module.freshness_report(stale)]
    assert report == [
        f"{SHARED} [targets: a.yaml, b.yaml, c.yaml]",
        "edited by hand: app/b/b.py",
    ], report


@pytest.mark.spec(
    "rp-generation", "Stale or edited generated output is detected", confidence="medium"
)
def test_a_problem_of_one_target_keeps_its_line_unchanged() -> None:
    target = GenerationTarget(schema="a.yaml", package="app.a.domain.generated")
    report = manifest_module.freshness_report([(target, [_problem(SHARED)])])
    assert [problem.message for problem in report] == [SHARED], "a lone problem was annotated"


@pytest.mark.spec(
    "rp-generation", "Stale or edited generated output is detected", confidence="medium"
)
@pytest.mark.slow
def test_a_schema_shared_by_two_targets_is_reported_once_through_the_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pyproject = project(tmp_path, WITH_PART, NESTED)
    part = tmp_path / "part.yaml"
    part.write_text(PART, encoding="utf-8")
    assert main(["--project", str(pyproject)]) == 0, "the project must generate"
    part.write_text(PART + "# changed\n", encoding="utf-8")
    code, error = check(pyproject, capsys)
    assert code == 1, "a stale input passed the check"
    lines = [line for line in error.splitlines() if "stale input: part.yaml" in line]
    assert lines == ["stale input: part.yaml (changed) [targets: m.yaml, part.yaml]"], error


def test_fix_hint_dedupes_commands_in_entry_order() -> None:
    targets = [
        GenerationTarget(schema_file="a", package="a.domain.generated", regenerate_command=c)
        for c in ("make b", None, "make b", "make a")
    ]
    assert (
        manifest_module.fix_hint(targets)
        == "run `make b` or `rp-generate` or `make a` to regenerate, then commit the result"
    ), "the hint lists each command once in entry order"


@pytest.mark.slow
def test_two_stale_entries_with_the_same_command_name_it_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = stale(tmp_path, TWO_COMMANDS.replace("make b", "make a"), "m.yaml", "part.yaml")
    _, error = check(path, capsys)
    assert error.count("to regenerate, then commit the result") == 1, "not exactly one hint"
    assert error.rstrip().endswith("run `make a` to regenerate, then commit the result"), (
        "the shared command is not named once"
    )


@pytest.mark.slow
def test_a_stale_entry_without_a_command_and_one_with_name_both(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    mixed = TWO_COMMANDS.replace('regenerate-command = "make a"\n', "")
    path = stale(tmp_path, mixed, "m.yaml", "part.yaml")
    assert (
        check(path, capsys)[1]
        .rstrip()
        .endswith("run `rp-generate` or `make b` to regenerate, then commit the result")
    ), "not both"


@pytest.mark.spec(
    "rp-generation",
    "Stale or edited generated output is detected",
    "an application that names its own command",
    confidence="medium",
)
@pytest.mark.slow
def test_the_installed_rp_generate_command_exits_1_and_hints_the_entry_command(
    tmp_path: Path,
) -> None:
    path = stale(tmp_path, PYPROJECT + NAMED, "m.yaml")
    command = Path(sys.executable).parent / "rp-generate"
    done = subprocess.run(
        [str(command), "--project", str(path), "--check"], capture_output=True, text=True
    )
    assert done.returncode == 1, f"exit code {done.returncode}: {done.stderr}"
    assert done.stderr.rstrip().endswith(
        "run `make generate-models` to regenerate, then commit the result"
    ), "the hint is not last"
    assert done.stdout == "", "a failed check wrote to stdout"


@pytest.mark.spec(
    "rp-generation", "Stale or edited generated output is detected", confidence="medium"
)
@pytest.mark.slow
def test_a_fresh_project_through_the_installed_command_exits_0_with_no_problem(
    generated: Path,
) -> None:
    command = Path(sys.executable).parent / "rp-generate"
    done = subprocess.run(
        [str(command), "--project", str(generated), "--check"], capture_output=True, text=True
    )
    # the one-schema project imports no rp_provenance, so it is warned about (#781); nothing else
    problems = [line for line in done.stderr.splitlines() if not line.startswith("warning:")]
    assert (done.returncode, problems) == (0, []), "a fresh check was not a success"


# the hosted runner ran these more than 4 x slower than locally (safe-defaults-and-green-nightly D-16)
@pytest.mark.spec(
    "rp-generation", "TypeScript targets get the service's types", "the service schema changes"
)
@pytest.mark.slow
@pytest.mark.timeout(600)
def test_a_change_to_the_service_schema_makes_a_typescript_target_stale(
    toy_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pyproject = toy_copy / "pyproject.toml"
    assert main(["--project", str(pyproject)]) == 0, "the toy must generate"
    entrypoints = "rdf_persistence/model/technical/api/rp_api_entrypoints.yaml"
    rewritten(pyproject, rehash={entrypoints: "0" * 64})
    code, error = check(pyproject, capsys)
    assert code == 1, "a changed rp_api_entrypoints.yaml left rp_service.ts looking fresh"
    assert f"stale input: {entrypoints} (changed)" in error, error


def test_a_file_is_recorded_under_its_package_or_relative_to_the_base(tmp_path: Path) -> None:
    """TC-10 (PD-4): the library and the generator each have a prefix; the rest is relative."""
    library = PACKAGE_DIR / "model" / "rp.yaml"
    generator = GENERATOR_DIR / "model" / "rp_generation.yaml"
    other = tmp_path / "app" / "m.yaml"

    assert recorded_path(library, tmp_path) == "rdf_persistence/model/rp.yaml", "the library"
    assert recorded_path(generator, tmp_path) == (
        "rdf_persistence_generation/model/rp_generation.yaml"
    ), "the generator"
    assert recorded_path(other, tmp_path) == "app/m.yaml", "relative to the base"


@pytest.mark.spec(
    "rp-generation",
    "The freshness check is skipped when nothing it reads changed",
    confidence="medium",
)
@pytest.mark.parametrize(
    "file",
    [
        pytest.param(PACKAGE_DIR / "model" / "rp.yaml", id="the library"),
        pytest.param(GENERATOR_DIR / "model" / "rp_generation.yaml", id="the generator"),
        pytest.param(Path("app") / "m.yaml", id="relative to the base"),
    ],
)
def test_a_recorded_path_resolves_back_to_its_file(tmp_path: Path, file: Path) -> None:
    """#506: the freshness plugin reads the inverse of ``recorded_path`` from the same place."""
    base = tmp_path.resolve()
    absolute = base / file  # an absolute file stays itself
    assert resolve_recorded(recorded_path(absolute, base), base) == absolute, (
        "the recorded path does not name the file it was recorded for"
    )


def test_the_generators_modules_and_templates_are_inputs_of_every_target(
    generated: Path,
) -> None:
    paths = [e.path for e in read_manifest(generated).inputs or []]

    assert "rdf_persistence_generation/manifest.py" in paths, "a generator module"
    assert not [p for p in paths if p.startswith("rdf_persistence/generation/")], "the old folder"
    assert not [p for p in paths if "/generated/" in p and p.startswith("rdf_persistence_")], (
        "the generated folder is an output of the generator, not an input"
    )
