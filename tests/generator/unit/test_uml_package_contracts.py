"""C1, C2: the converter's split packages keep their sibling order (module-size-and-layers DEC-5, D-4).

C1: every package below a layer of ``uml/`` that holds two or more modules is the container of a
``layers`` contract of ``.importlinter``, so a new split package cannot go without its order.
C2: per package, an import against the order breaks its contract, and an import along it does not.
"""

import configparser
import re
from pathlib import Path

import pytest

import rdf_persistence_generation.uml as uml_package
from tests.import_contracts import ROOT, lint_contracts

pytestmark = pytest.mark.spec(none="design decision D-4")

UML_DIR = Path(uml_package.__file__).parent
IMPORT_LINTER = ROOT / ".importlinter"
ROOT_PACKAGE = "rdf_persistence_generation"
UML = f"{ROOT_PACKAGE}.uml"
CONTRACT = "importlinter:contract:"


def _lines(value: str) -> list[str]:
    return [line.strip() for line in value.splitlines() if line.strip()]


def _layers_containers(config: Path = IMPORT_LINTER) -> set[str]:
    """The dotted container of every ``layers`` contract of the config."""
    parser = configparser.ConfigParser(inline_comment_prefixes=None, interpolation=None)
    parser.read(config, encoding="utf-8")
    return {
        container
        for name, section in parser.items()
        if name.startswith(CONTRACT) and section.get("type") == "layers"
        for container in _lines(section.get("containers", ""))
    }


def _uncovered(uml_dir: Path, containers: set[str]) -> list[str]:
    """The packages below a layer of ``uml_dir`` with two or more modules and no contract."""
    found = []
    for init in sorted(uml_dir.glob("*/*/**/__init__.py")):
        package = init.parent
        modules = [path for path in package.glob("*.py") if path.name != "__init__.py"]
        dotted = ".".join((UML, *package.relative_to(uml_dir).parts))
        if len(modules) >= 2 and dotted not in containers:
            found.append(dotted)
    return found


def test_every_split_package_of_the_converter_is_the_container_of_a_layers_contract() -> None:
    uncovered = _uncovered(UML_DIR, _layers_containers())
    assert not uncovered, f"no `layers` contract names these packages as a container: {uncovered}"


@pytest.mark.parametrize(
    ("modules", "covered", "named"),
    [
        pytest.param(("a", "b"), False, True, id="two-modules-no-contract"),
        pytest.param(("a", "b"), True, False, id="two-modules-with-contract"),
        pytest.param(("a",), False, False, id="one-module-no-contract"),
    ],
)
def test_a_package_with_two_modules_and_no_contract_is_named(
    tmp_path: Path, modules: tuple[str, ...], covered: bool, named: bool
) -> None:
    package = tmp_path / "services" / "fresh"
    package.mkdir(parents=True)
    for stem in ("__init__", *modules):
        (package / f"{stem}.py").write_text("", encoding="utf-8")
    dotted = f"{UML}.services.fresh"

    uncovered = _uncovered(tmp_path, {dotted} if covered else set())

    assert (dotted in uncovered) is named, f"the package is named {named}, got {uncovered}"


def _order(key: str) -> list[str]:
    """The modules the contract orders, top first, ``|`` siblings flattened."""
    parser = configparser.ConfigParser(inline_comment_prefixes=None, interpolation=None)
    parser.read(IMPORT_LINTER, encoding="utf-8")
    assert parser.has_section(CONTRACT + key), f"{IMPORT_LINTER.name} has no [{CONTRACT}{key}]"
    layers = _lines(parser[CONTRACT + key]["layers"])
    return [name.strip() for layer in layers for name in layer.split("|")]


@pytest.mark.parametrize(
    ("key", "package", "importer", "imported", "broken"),
    [
        ("uml-qea-order", "adapters.qea", "rows", "subtree", True),
        ("uml-aggregates-order", "services.aggregates", "findings", "screening", True),
        ("uml-classes-order", "services.classes", "class_definitions", "enumerations", True),
        ("uml-links-order", "services.links", "dependent_parts", "refusals", True),
        ("uml-conventions-order", "services.conventions", "names", "notes", True),
        ("uml-workflows-order", "services.workflows", "placement", "statechart", True),
        ("uml-qea-order", "adapters.qea", "reading", "rows", False),
    ],
)
def test_an_import_against_the_sibling_order_breaks_the_contract_of_its_package(
    tmp_path: Path, key: str, package: str, importer: str, imported: str, broken: bool
) -> None:
    directory = "uml/" + package.replace(".", "/")
    files = {"__init__.py": ""}
    for depth in range(1, len(directory.split("/")) + 1):
        files["/".join(directory.split("/")[:depth]) + "/__init__.py"] = ""
    files |= {f"{directory}/{name}.py": "" for name in _order(key)}
    files[f"{directory}/{importer}.py"] = f"import {UML}.{package}.{imported}\n"

    linted = lint_contracts(tmp_path, files, (key,), root_package=ROOT_PACKAGE)

    assert linted.broken == ([key] if broken else []), (
        f"{importer} -> {imported} should {'break' if broken else 'keep'} {key}: {linted.report}"
    )
    if broken:
        squeezed = re.sub(r"\s+", "", linted.report)
        for module in (importer, imported):
            assert f"{UML}.{package}.{module}" in squeezed, f"the report does not name {module}"
