"""S5: the converter passes are pure (DEC-8, PD-8).

A pass reads the model and returns values; only `qea` (reads the file), `write` (writes files),
`cli` and `toolkit` touch the world. Two checks hold it: the import-linter contract
`uml-passes-are-pure` and the `ast` scan below.
"""

import ast
import configparser
from pathlib import Path

import rdf_persistence_generation.uml as uml_package

UML_DIR = Path(uml_package.__file__).parent
IMPORT_LINTER = Path(__file__).parents[3] / ".importlinter"
CONTRACT = "importlinter:contract:uml-passes-are-pure"
PREFIX = "rdf_persistence_generation.uml."

NOT_PASSES = frozenset({"qea", "write", "cli", "toolkit", "__init__"})
PASS_MODULES = frozenset(
    {
        "aggregates",
        "classes",
        "connectors",
        "context",
        "conventions",
        "convert",
        "definitions",
        "dump",
        "ea_terms",
        "layout",
        "links",
        "mixins",
        "modules",
        "multiplicity",
        "naming",
        "packages",
        "roles",
        "shapes",
        "shared_slots",
        "slots",
        "tags",
        "toolkit_slots",
        "workflows",
        "xsd_types",
    }
)
IO_MODULES = frozenset({"sqlite3", "os", "pathlib", "shutil", "tempfile", "io"})


def _contract() -> configparser.SectionProxy:
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(IMPORT_LINTER)
    assert CONTRACT in parser, f"{IMPORT_LINTER} has no [{CONTRACT}] contract"
    return parser[CONTRACT]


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


def test_the_collector_sees_a_module_below_a_sub_package(tmp_path: Path) -> None:
    (tmp_path / "pkg" / "sub").mkdir(parents=True)
    (tmp_path / "pkg" / "sub" / "x.py").write_text("", encoding="utf-8")
    assert _modules(tmp_path / "pkg") == ["sub/x.py"], "the collector skips a sub-package"


def test_the_pass_modules_are_every_module_of_uml_but_the_ones_that_touch_the_world() -> None:
    on_disk = {name.removesuffix(".py") for name in _modules(UML_DIR)} - NOT_PASSES
    assert on_disk == PASS_MODULES, (
        f"not in PASS_MODULES: {sorted(on_disk - PASS_MODULES)}; "
        f"in PASS_MODULES but not in uml/: {sorted(PASS_MODULES - on_disk)}"
    )


def test_the_contract_lists_exactly_the_pass_modules() -> None:
    contract = _contract()
    listed = set(_lines(contract["source_modules"]))
    expected = {PREFIX + name for name in PASS_MODULES}
    assert listed == expected, (
        f"missing from the contract: {sorted(expected - listed)}; "
        f"not a pass module: {sorted(listed - expected)}"
    )


def test_the_contract_forbids_the_modules_that_touch_the_world() -> None:
    contract = _contract()
    assert contract["type"] == "forbidden", f"type is {contract['type']!r}, not 'forbidden'"
    forbidden = set(_lines(contract["forbidden_modules"]))
    assert forbidden == {PREFIX + "qea", PREFIX + "write", PREFIX + "cli"}, (
        f"forbidden_modules are {sorted(forbidden)}"
    )


def test_no_pass_module_imports_a_file_or_database_module_or_calls_open() -> None:
    offenders = {
        name: found
        for name in sorted(PASS_MODULES)
        if (found := _io_offences(UML_DIR / f"{name}.py"))
    }
    assert not offenders, f"pass modules that touch the world: {offenders}"
