"""Steps of ``generation_across_targets.feature``: a converted model reused by a value target (T2).

A Given builds a small Enterprise Architect model with ``QeaBuilder`` and converts it with
``rp-uml2linkml``'s ``main``; a two-target project in ``tmp_path`` (the converted domain target and a
value target whose schema imports the converted records) is then generated through ``rp-generate``'s
``main``, as the command line does. The last test is E-3: a converter key unlike the target's package.
"""

from pathlib import Path

import pytest
import yaml
from pytest_bdd import given, parsers, scenario, scenarios, then, when

from rdf_persistence_generation.cli import main as generate_main
from rdf_persistence_generation.uml.entrypoints.cli import main as convert_main
from rdf_persistence_generation.uml.models.modules import module_name
from tests.generator.uml_library_stage2 import PREFIXES, write_prefixes
from tests.generator.uml_qea import QeaBuilder

from . import project_iri_steps, reset_lock_steps
from .project_iri_steps import *  # noqa: F403  (the steps and fixtures of the second Rule)
from .reset_lock_steps import *  # noqa: F403  (the steps and fixtures of the third Rule)

pytestmark = pytest.mark.spec(
    "rp-schema-migrations", "A project that re-seeds may reset the lock at an unchanged version"
)
SPEC_SCENARIOS = {
    "A value schema holds a class converted from UML": pytest.mark.spec(
        "rp-uml-import",
        "A converted schema names the package it is generated into",
        "a value target holds a converted class",
    ),
    "A model converted without a package is converted as before": pytest.mark.spec(
        "rp-uml-import",
        "A converted schema names the package it is generated into",
        "no package in the settings file",
    ),
    "A package that is not a Python name is refused": pytest.mark.spec(
        "rp-uml-import",
        "A converted schema names the package it is generated into",
        "a package that is not a dotted name",
    ),
    "A project that has not declared re-seeding cannot reset": pytest.mark.spec(
        "rp-schema-migrations",
        "A project that re-seeds may reset the lock at an unchanged version",
        "a target that does not declare it re-seeds",
    ),
    "Two schemas of the project give one IRI to two different things": [
        pytest.mark.spec(
            "rp-generation",
            "One IRI names one element across a project's targets",
            "one class IRI in two value targets",
        ),
        pytest.mark.spec(
            "rp-generation",
            "One IRI names one element across a project's targets",
            "a slot in one target and an enum value in another",
        ),
        pytest.mark.spec(
            "rp-generation",
            "One IRI names one element across a project's targets",
            "one property with two ranges",
        ),
    ],
    "Two classes of one schema on one IRI are refused": pytest.mark.spec(
        "rp-generation",
        "One IRI names one element across a project's targets",
        "two classes on one IRI inside one target",
    ),
    "A schema both targets import counts once": pytest.mark.spec(
        "rp-generation",
        "One IRI names one element across a project's targets",
        "a module shared by two targets",
    ),
    "One property under two names, both text, passes": pytest.mark.spec(
        "rp-generation",
        "One IRI names one element across a project's targets",
        "one property under two names",
    ),
    "Technical schemas are not compared": pytest.mark.spec(
        "rp-generation", "One IRI names one element across a project's targets", "technical modules"
    ),
}


# the hosted runner ran these more than 4 x slower than locally (safe-defaults-and-green-nightly D-16)
@pytest.mark.spec(
    "rp-schema-migrations",
    "A project that re-seeds may reset the lock at an unchanged version",
    "the next run keeps the record",
)
@pytest.mark.slow
@pytest.mark.timeout(600)
@scenario("generation_across_targets.feature", "A later generation keeps the record")
def test_a_later_generation_keeps_the_record() -> None:
    pass


@pytest.mark.spec(
    "rp-schema-migrations",
    "A project that re-seeds may reset the lock at an unchanged version",
    "two targets with migrations",
)
@pytest.mark.slow
@pytest.mark.timeout(600)
@scenario("generation_across_targets.feature", "Only the target that declares re-seeding is reset")
def test_only_the_target_that_declares_reseeding_is_reset() -> None:
    pass


@pytest.mark.spec(
    "rp-schema-migrations",
    "A project that re-seeds may reset the lock at an unchanged version",
    "a raised version",
)
@pytest.mark.spec(
    "rp-schema-migrations",
    "A project that re-seeds may reset the lock at an unchanged version",
    "a target that keeps data",
)
@pytest.mark.slow
@pytest.mark.timeout(600)
@scenario(
    "generation_across_targets.feature", "The reset is refused where it could hide stored data"
)
def test_the_reset_is_refused_where_it_could_hide_stored_data() -> None:
    pass


@pytest.mark.spec(
    "rp-schema-migrations",
    "A project that re-seeds may reset the lock at an unchanged version",
    "a rename at the same version with the flag",
)
@pytest.mark.slow
@pytest.mark.timeout(600)
@scenario("generation_across_targets.feature", "With the reset the rename is accepted and recorded")
def test_with_the_reset_the_rename_is_accepted_and_recorded() -> None:
    pass


@pytest.mark.spec(
    "rp-schema-migrations",
    "A project that re-seeds may reset the lock at an unchanged version",
    "a rename at the same version without the flag",
)
@pytest.mark.slow
@pytest.mark.timeout(600)
@scenario("generation_across_targets.feature", "Without the reset the rename is refused")
def test_without_the_reset_the_rename_is_refused() -> None:
    pass


scenarios("generation_across_targets.feature")

ROOT_NAME = "app"
PACKAGE = "app.domain.generated"
VALUE_PACKAGE = f"{PACKAGE}.preview"
UML_PACKAGE = "records"
CONVERTED = "converted"
EXIT_FAILED, EXIT_USAGE = 1, 2
PYPROJECT = f"""\
[[tool.rp-generate]]
schema = "{CONVERTED}/{ROOT_NAME}.yaml"
package = "{PACKAGE}"
python = "app/domain/generated"
migrations = "migrations"
openapi = false

[[tool.rp-generate]]
schema = "values/preview.yaml"
package = "{VALUE_PACKAGE}"
python = "app/domain/generated/preview"
openapi = false
"""
PREVIEW = """\
id: https://example.org/ns/preview
name: preview
title: Preview
description: A value the application computes and never stores; it lists converted notices.
prefixes: {{preview: "https://example.org/ns/preview#", linkml: "https://w3id.org/linkml/"}}
default_prefix: preview
default_range: string
imports: [linkml:types, ../{CONVERTED}/{module}]
annotations:
  module_kind: value
  python_package: {VALUE_PACKAGE}
classes:
  Preview:
    title: Preview
    description: A preview that lists notices.
    attributes:
      notices:
        title: Notices
        description: The notices it lists.
        range: Notice
        multivalued: true
        inlined_as_list: true
"""


class World:
    """What one scenario has built and seen so far."""

    def __init__(self, folder: Path, capsys: pytest.CaptureFixture[str]) -> None:
        self.folder = folder
        self.capsys = capsys
        self.out = folder / CONVERTED
        self.code: int | None = None
        self.error = ""
        self.package = ""  # the package a Given has the settings name

    @property
    def module(self) -> str:
        """The module the converter writes the notices to."""
        return module_name(ROOT_NAME, (UML_PACKAGE,))

    def model(self) -> Path:
        """A model with one root class, ``Notice``, in the package ``records``."""
        builder = QeaBuilder(self.folder / "model.qea")
        model = builder.package("MODEL")
        records = builder.package(UML_PACKAGE, parent=model, note="The records.")
        notice = builder.cls(records, "lib:Notice", stereotype="root", note="A notice.")
        builder.attribute(notice, "dct:title", "xsd:string", "1", "1", note="Its title.")
        return builder.finish()

    def convert(self, package: str | None) -> None:
        """Run the converter; ``package`` is the settings file's ``python_package``, when it has one."""
        prefixes = write_prefixes(self.folder)
        if package is not None:
            prefixes.write_text(PREFIXES + f"python_package: {package}\n", encoding="utf-8")
        self.code = convert_main(
            [
                str(self.model()),
                "--package",
                "MODEL",
                "--prefixes",
                str(prefixes),
                "--out",
                str(self.out),
                "--root-name",
                ROOT_NAME,
            ]
        )
        self.error = self.capsys.readouterr().err

    def project(self) -> None:
        """The two-target project: the converted target and a value target that imports its records."""
        (self.folder / "values").mkdir()
        (self.folder / "values" / "preview.yaml").write_text(
            PREVIEW.format(CONVERTED=CONVERTED, module=self.module, VALUE_PACKAGE=VALUE_PACKAGE),
            encoding="utf-8",
        )
        (self.folder / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
        (self.folder / "migrations").mkdir()
        for folder in ("app", "app/domain"):
            (self.folder / folder).mkdir(exist_ok=True)
            (self.folder / folder / "__init__.py").write_text("", encoding="utf-8")

    def generate(self) -> None:
        self.capsys.readouterr()
        self.code = generate_main(["--project", str(self.folder / "pyproject.toml")])
        self.error = self.capsys.readouterr().err

    def value_code(self) -> str:
        return (self.folder / "app/domain/generated/preview/preview.py").read_text(encoding="utf-8")


@pytest.fixture
def world(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> World:
    return World(tmp_path, capsys)


# --- Given ----------------------------------------------------------------------------------------------


@given(parsers.parse('a UML model converted with the package "{package}"'))
def _converted_with(world: World, package: str) -> None:
    world.convert(package)
    assert world.code == 0, f"the model must convert: {world.error}"


@given("a UML model converted without a package")
def _converted_without(world: World) -> None:
    world.convert(None)
    assert world.code == 0, f"the model must convert: {world.error}"


@given("a value schema that imports the converted records and lists their notices")
def _value_schema(world: World) -> None:
    world.project()


@given(parsers.parse('the converter\'s settings name the package "{package}"'))
def _settings_name(world: World, package: str) -> None:
    world.package = package


# --- When -----------------------------------------------------------------------------------------------


@when("the developer generates the project")
def _generates(
    world: World, library: reset_lock_steps.Library, iri_project: project_iri_steps.IriProject
) -> None:
    if iri_project.active:
        iri_project.run()
    elif library.active:
        library.run()
    else:
        world.generate()


@when("the developer converts the model")
def _converts(world: World) -> None:
    world.convert(world.package)


# --- Then -----------------------------------------------------------------------------------------------


@then(parsers.parse('the value code uses the converted notice class from "{module}"'))
def _uses_converted(world: World, module: str) -> None:
    assert world.code == 0, f"generation must succeed: {world.error}"
    expected = f"from {module} import"
    imports = [line for line in world.value_code().splitlines() if line.startswith(expected)]
    assert any("Notice" in line for line in imports), f"no `{expected} Notice` in the value code"


@then("the value code defines no notice class of its own")
def _defines_none(world: World) -> None:
    lines = world.value_code().splitlines()
    assert not [line for line in lines if line.startswith("class Notice")], "Notice is redefined"


@then("no converted schema names a package")
def _names_none(world: World) -> None:
    files = sorted(world.out.glob("*.yaml"))
    assert files, "the conversion wrote no schema"
    named = [
        file.name
        for file in files
        if "python_package"
        in (yaml.safe_load(file.read_text(encoding="utf-8")).get("annotations") or {})
    ]
    assert not named, f"schemas that name a package: {named}"


@then(parsers.parse('the conversion stops as unusable, naming "{package}"'))
def _unusable(world: World, package: str) -> None:
    assert world.code == EXIT_USAGE, f"the command must exit {EXIT_USAGE}, got {world.code}"
    assert package in world.error, f"the error must name {package}: {world.error}"


@then("nothing is written")
def _nothing_written(
    world: World, library: reset_lock_steps.Library, iri_project: project_iri_steps.IriProject
) -> None:
    if iri_project.active:
        project_iri_steps.iri_nothing_written(iri_project)
    elif library.active:
        reset_lock_steps.nothing_written(library)
        return
    assert not world.out.exists() or not list(world.out.iterdir()), "no file may be written"


# --- E-3 ------------------------------------------------------------------------------------------------


@pytest.mark.spec("rp-uml-import", "A converted schema names the package it is generated into")
def test_a_package_unlike_the_targets_fails_the_import_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """E-3: the value code imports the notices from ``app.other``, which the target does not generate.

    The failing module is the value module, which does the importing; ``app.other`` is what is missing.
    """
    world = World(tmp_path, capsys)
    world.convert("app.other")
    assert world.code == 0, f"the model must convert: {world.error}"
    world.project()

    world.generate()

    assert world.code == EXIT_FAILED, f"generation must exit {EXIT_FAILED}: {world.error}"
    assert "import check" in world.error, f"the import check must fail: {world.error}"
    assert f"{VALUE_PACKAGE}.preview" in world.error, f"the module is not named: {world.error}"
    assert "app.other" in world.error, f"the missing package is not named: {world.error}"
