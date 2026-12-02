"""Steps of the second Rule of ``generation_across_targets.feature``: one IRI, one meaning (T6).

Each Given writes the schemas of a small project into ``tmp_path``, one file and one target for
each schema; each When runs ``rp-generate``'s ``main``, as the command line does. The shared steps
("the developer generates the project", "nothing is written") live in the test module and ask
``IriProject.active`` which project they run.

The check names an IRI in full (``http://example.org/item``), so a step given ``ex:item`` expands it
with the ``ex`` prefix the schemas declare.
"""

from pathlib import Path

import pytest
from pytest_bdd import given, parsers, then

from rdf_persistence_generation.cli import main as generate_main

EXIT_FAILED = 1
EX = "http://example.org/"
TARGET = '[[tool.rp-generate]]\nschema = "{file}"\npackage = "{package}"\npython = "{folder}"\nopenapi = false\n'
SCHEMA = """\
id: https://example.org/ns/{name}
name: {name}
title: {name}
description: A schema of the project.
prefixes: {{{name}: "https://example.org/ns/{name}#", ex: "{ex}", linkml: "https://w3id.org/linkml/"}}
default_prefix: {name}
default_range: string
imports: [linkml:types{imports}]
annotations:
  module_kind: {kind}
  python_package: {package}
{body}"""
CLASS = """\
  {name}:
    title: {name}
    description: A class.
    class_uri: {iri}
"""
HOLDER = """\
  Holder:
    title: Holder
    description: Holds the slots.
    attributes:
{attributes}"""
ATTRIBUTE = """\
      {name}:
        title: {name}
        description: A slot.
        slot_uri: {iri}
        range: {range}
"""
ENUM = """\
  {name}:
    title: {name}
    description: An enum.
    {uri}permissible_values:
      pick:
        title: Pick
        description: A value.
        meaning: {meaning}
"""


def package_of(name: str, kind: str) -> str:
    """The package a target of this kind may name: a technical one sits in a ``services`` layer."""
    return f"app.{name}.{'services' if kind == 'technical' else 'domain'}.generated"


def curie(iri: str) -> str:
    """``http://example.org/item`` for ``ex:item``."""
    return iri.replace("ex:", EX, 1)


class IriProject:
    """The project of one scenario, and what its last run printed."""

    def __init__(self, folder: Path, capsys: pytest.CaptureFixture[str]) -> None:
        self.folder, self.capsys = folder, capsys
        self.active = False
        self.code: int | None = None
        self.err = ""
        self.targets: list[str] = []
        self.named: list[tuple[str, str]] = []  # (element name, schema file) a Then looks for
        self.before: dict[str, bytes] = {}

    def add(self, name: str, body: str, *, kind: str = "value", imports: str = "") -> str:
        """Write the schema ``name`` with ``body`` under ``classes:``/``enums:``; return its file."""
        file = f"{name}.yaml"
        text = SCHEMA.format(
            name=name, ex=EX, imports=imports, kind=kind, body=body, package=package_of(name, kind)
        )
        (self.folder / file).write_text(text, encoding="utf-8")
        self.active = True
        return file

    def target(self, name: str, body: str, **options: str) -> None:
        file = self.add(name, body, **options)
        package = package_of(name, options.get("kind", "value"))
        self.targets.append(
            TARGET.format(file=file, package=package, folder=package.replace(".", "/"))
        )

    def files(self) -> dict[str, bytes]:
        return {
            str(p.relative_to(self.folder)): p.read_bytes()
            for p in sorted(self.folder.rglob("*"))
            if p.is_file() and ".rp-generate-" not in str(p)
        }

    def run(self) -> None:
        (self.folder / "pyproject.toml").write_text("\n".join(self.targets), encoding="utf-8")
        self.before = self.files()
        self.capsys.readouterr()
        self.code = generate_main(["--project", str(self.folder / "pyproject.toml")])
        self.err = self.capsys.readouterr().err

    def line(self, iri: str) -> str:
        """The problem line that names ``iri``, or the whole output."""
        lines = [line for line in self.err.splitlines() if curie(iri) in line]
        assert lines, f"no line names {iri}: {self.err}"
        return lines[0]


@pytest.fixture
def iri_project(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> IriProject:
    """Idle until a Given writes a schema, so the other Rules pay nothing."""
    return IriProject(tmp_path, capsys)


def element(description: str, iri: str) -> str:
    """The body of a schema holding what ``description`` says on ``iri``."""
    kind, _, quoted = description.partition(' "')
    label = quoted.rstrip('"') or "pick"
    uri = curie(iri)
    if kind == "the class":
        return "classes:\n" + CLASS.format(name=label, iri=uri)
    if kind == "the enum":
        return "enums:\n" + ENUM.format(
            name=label, uri=f"enum_uri: {uri}\n    ", meaning=f"{EX}{label}_pick"
        )
    if kind == "an enum value meaning it":
        return "enums:\n" + ENUM.format(name="Choice", uri="", meaning=uri)
    slot_range = {"the text slot": "string", "the number slot": "integer"}.get(kind, "string")
    attribute = ATTRIBUTE.format(name=label, iri=uri, range=slot_range)
    return "classes:\n" + HOLDER.format(attributes=attribute)


# --- Given ----------------------------------------------------------------------------------------------


@given(parsers.parse('a schema of one target with {first} on the IRI "{iri}"'))
def _first_schema(iri_project: IriProject, first: str, iri: str) -> None:
    iri_project.target("one", element(first, iri))
    iri_project.named.append((first.partition(' "')[2].rstrip('"') or "Choice", "one.yaml"))


@given(parsers.parse('a schema of another target with {second} on the IRI "{iri}"'))
def _second_schema(iri_project: IriProject, second: str, iri: str) -> None:
    iri_project.target("two", element(second, iri))
    iri_project.named.append((second.partition(' "')[2].rstrip('"') or "Choice", "two.yaml"))


@given(parsers.parse('a schema with the classes "{one}" and "{two}", both on the IRI "{iri}"'))
def _two_classes(iri_project: IriProject, one: str, two: str, iri: str) -> None:
    body = "classes:\n" + CLASS.format(name=one, iri=curie(iri))
    iri_project.target("one", body + CLASS.format(name=two, iri=curie(iri)))
    iri_project.named.extend([(one, "one.yaml"), (two, "one.yaml")])


@given(parsers.parse('two targets that import one schema with the class "{name}" on "{iri}"'))
def _shared_schema(iri_project: IriProject, name: str, iri: str) -> None:
    iri_project.target("shared", "classes:\n" + CLASS.format(name=name, iri=curie(iri)))
    for target in ("one", "two"):
        body = "classes:\n" + CLASS.format(name=f"Own{target.title()}", iri=f"{target}:Own")
        iri_project.target(target, body, imports=", shared")


@given(
    parsers.parse(
        'a slot "{one}" in one target and a slot "{two}" in another, both text, on one IRI'
    )
)
def _one_property(iri_project: IriProject, one: str, two: str) -> None:
    for name, label in (("one", one), ("two", two)):
        attribute = ATTRIBUTE.format(name=label, iri=f"{EX}tag", range="string")
        iri_project.target(name, "classes:\n" + HOLDER.format(attributes=attribute))


@given("two technical targets whose schemas give one IRI to a slot and an enum value")
def _technical(iri_project: IriProject) -> None:
    slot = ATTRIBUTE.format(name="item", iri=f"{EX}item", range="string")
    iri_project.target("one", "classes:\n" + HOLDER.format(attributes=slot), kind="technical")
    body = "enums:\n" + ENUM.format(name="Choice", uri="", meaning=f"{EX}item")
    iri_project.target("two", body, kind="technical")


# --- Then -----------------------------------------------------------------------------------------------


@then(parsers.parse('generation stops, naming "{iri}" and both elements with their schemas'))
def _names_both(iri_project: IriProject, iri: str) -> None:
    assert iri_project.code == EXIT_FAILED, f"must exit {EXIT_FAILED}: {iri_project.err}"
    line = iri_project.line(iri)
    assert "project check: [project_iri]" in line, f"not the project IRI check: {line}"
    for name, file in iri_project.named:
        assert name in line, f"{name} is not named: {line}"
        assert file in line, f"{file} is not named: {line}"


@then(parsers.parse('generation stops, naming "{iri}" and both classes'))
def _names_classes(iri_project: IriProject, iri: str) -> None:
    assert iri_project.code == EXIT_FAILED, f"must exit {EXIT_FAILED}: {iri_project.err}"
    line = iri_project.line(iri)
    for name, _ in iri_project.named:
        assert f"the class {name} of one.yaml" in line, f"{name} is not named: {line}"


@then("generation succeeds")
def _succeeds(iri_project: IriProject) -> None:
    assert iri_project.code == 0, f"generation must succeed: {iri_project.err}"


def iri_nothing_written(iri_project: IriProject) -> None:
    assert iri_project.files() == iri_project.before, "a refused run changes nothing"
