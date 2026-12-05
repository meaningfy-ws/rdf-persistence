"""S5: the converter passes are pure (DEC-8, PD-8).

A pass reads the model and returns values; only `adapters.qea` (reads the file), `adapters.write` (writes
files), `adapters.toolkit` and `entrypoints.cli` touch the world. The pure code is `services`,
and `models` (PD-6); a service holds the port to the toolkit, `adapters.toolkit` implements it (D-13).
Two checks hold it: the
import-linter contract `uml-passes-are-pure` and the `ast` scan below. The layer order is pinned too:
only services import adapters, never the reverse (uml-layers-direction).
"""

import ast
import configparser
from pathlib import Path

import pytest

import rdf_persistence_generation.uml as uml_package

pytestmark = pytest.mark.spec(none="design decision PD-6")

UML_DIR = Path(uml_package.__file__).parent
IMPORT_LINTER = Path(__file__).parents[3] / ".importlinter"
CONTRACT = "importlinter:contract:uml-passes-are-pure"
PREFIX = "rdf_persistence_generation.uml."

# PD-6: the pure layers are `services` and `models`.
PURE_PACKAGES = frozenset({"services", "models"})
# The modules of uml/ that touch the world, or hold no code: every other module is a pass.
QEA_MODULES = frozenset(
    {
        f"adapters.qea.{stem}"
        for stem in (
            "class_rows",
            "connector_rows",
            "database",
            "diagram_rows",
            "package_rows",
            "reading",
            "rows",
            "state_machines",
            "subtree",
        )
    }
)
NOT_PASSES = QEA_MODULES | {
    "adapters.write",
    "adapters.staged_behaviour",  # writes and removes a temporary folder in staging
    "adapters.toolkit",
    "entrypoints.cli",
}
PACKAGES = frozenset(
    {
        "adapters",
        "adapters.qea",
        "entrypoints",
        "models",
        "services",
        "services.aggregates",
        "services.classes",
        "services.conventions",
        "services.links",
        "services.workflows",
    }
)
IO_MODULES = frozenset({"sqlite3", "os", "pathlib", "shutil", "tempfile", "io"})


def _contract(name: str = CONTRACT) -> configparser.SectionProxy:
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(IMPORT_LINTER)
    assert name in parser, f"{IMPORT_LINTER} has no [{name}] contract"
    return parser[name]


@pytest.mark.spec(none="design decision PD-2")
def test_only_services_import_adapters_never_the_reverse() -> None:
    layers = _lines(_contract("importlinter:contract:uml-layers")["layers"])
    assert layers == ["entrypoints", "services", "adapters", "models"], (
        f"uml-layers must order entrypoints > services > adapters > models, got {layers}"
    )


def _lines(value: str) -> list[str]:
    return [line.strip() for line in value.splitlines() if line.strip()]


def _io_offences(path: Path) -> list[str]:
    offences = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            offences += [a.name for a in node.names if a.name.split(".")[0] in IO_MODULES]
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and (node.module or "").split(".")[0] in IO_MODULES:
                offences.append(node.module or "")
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "open"
        ):
            offences.append("open()")
    return offences


def _modules(root: Path) -> list[str]:
    """The path of every module below ``root``, relative to it."""
    return sorted(path.relative_to(root).as_posix() for path in root.rglob("*.py"))


def _dotted(relative_path: str) -> str:
    """The dotted module of a relative path: a package's ``__init__.py`` is the package."""
    parts = relative_path.removesuffix(".py").split("/")
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


@pytest.mark.parametrize(
    ("relative_path", "dotted"),
    [("x.py", "x"), ("sub/x.py", "sub.x"), ("sub/__init__.py", "sub"), ("__init__.py", "")],
)
def test_a_relative_path_maps_to_its_dotted_module(relative_path: str, dotted: str) -> None:
    assert _dotted(relative_path) == dotted, f"{relative_path!r} should map to {dotted!r}"


@pytest.mark.spec(none="design decision S6")
def test_the_collector_sees_a_module_below_a_sub_package(tmp_path: Path) -> None:
    (tmp_path / "pkg" / "sub").mkdir(parents=True)
    (tmp_path / "pkg" / "sub" / "x.py").write_text("", encoding="utf-8")
    assert _modules(tmp_path / "pkg") == ["sub/x.py"], "the collector skips a sub-package"


def _is_pure(dotted: str) -> bool:
    return dotted.split(".")[0] in PURE_PACKAGES


def _on_disk() -> dict[str, str]:
    """Every module of uml/ with code (no package), dotted name -> relative path."""
    return {_dotted(name): name for name in _modules(UML_DIR) if not name.endswith("__init__.py")}


def test_every_module_of_uml_is_pure_or_one_that_touches_the_world() -> None:
    on_disk = set(_on_disk())
    unplaced = {name for name in on_disk if not _is_pure(name)} - NOT_PASSES
    assert not unplaced, f"neither pure nor listed in NOT_PASSES: {sorted(unplaced)}"
    missing = NOT_PASSES - on_disk
    assert not missing, f"listed but not in uml/: {sorted(missing)}"


def test_every_sub_package_of_uml_is_one_of_the_four_layers() -> None:
    packages = {_dotted(name) for name in _modules(UML_DIR) if name.endswith("/__init__.py")}
    assert packages == PACKAGES, f"sub-packages are {sorted(packages)}"


def test_the_contract_lists_exactly_the_pure_code() -> None:
    contract = _contract()
    listed = set(_lines(contract["source_modules"]))
    expected = {PREFIX + name for name in PURE_PACKAGES}
    assert listed == expected, (
        f"missing from the contract: {sorted(expected - listed)}; "
        f"not pure code: {sorted(listed - expected)}"
    )


@pytest.mark.spec(none="design decision S3|S4|S5")
def test_the_contract_forbids_the_modules_that_touch_the_world() -> None:
    contract = _contract()
    assert contract["type"] == "forbidden", f"type is {contract['type']!r}, not 'forbidden'"
    forbidden = set(_lines(contract["forbidden_modules"]))
    assert forbidden == {
        PREFIX + "adapters.qea",
        PREFIX + "adapters.write",
        PREFIX + "entrypoints",
    }, f"forbidden_modules are {sorted(forbidden)}"


@pytest.mark.spec(none="design decision S3|S4|S5")
def test_no_pass_module_imports_a_file_or_database_module_or_calls_open() -> None:
    offenders = {
        name: found
        for name, path in sorted(_on_disk().items())
        if _is_pure(name) and (found := _io_offences(UML_DIR / path))
    }
    assert not offenders, f"pass modules that touch the world: {offenders}"
