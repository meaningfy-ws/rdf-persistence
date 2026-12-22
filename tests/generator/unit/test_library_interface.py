"""The generator imports the library only across its interface (generator-boundary, D-1, DEC-1)."""

import ast
import importlib
import importlib.util
import sys
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pytest

import rdf_persistence
import rdf_persistence.api
import rdf_persistence_generation
from rdf_persistence_generation import library_interface as interface
from rdf_persistence_generation.library_interface import LIBRARY, SERVICE_FACE, is_allowed

pytestmark = pytest.mark.spec(
    "rp-package-boundaries", "The generator imports the library only across its interface"
)

GENERATOR_ROOT = Path(rdf_persistence_generation.__file__).parent
SESSION = "rdf_persistence.persistence.services.session"

# Files, relative to the generator package, that import modules by names they compute.
DYNAMIC_IMPORTERS = ("testkit/__init__.py", "testkit/conformance.py", "checks/importable.py")

Allowed = Callable[[str, str], bool]


class Breach(NamedTuple):
    """One import the interface refuses."""

    file: str
    line: int
    module: str
    text: str


def _spec_exists(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def _importer_name(root: Path, path: Path) -> str:
    parts = list(path.relative_to(root).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join([root.name, *parts])


def _imported_from_refused(
    module: str, name: str, importer: str, library: str, allowed: Allowed
) -> str | None:
    """The refused library module that allowed ``module`` re-exports as ``name``, if any."""
    mod = importlib.import_module(module)
    defined_in = getattr(getattr(mod, name, None), "__module__", None)
    if (
        isinstance(defined_in, str)
        and defined_in.startswith(library)
        and not allowed(importer, defined_in)
    ):
        return defined_in
    spec = importlib.util.find_spec(module)
    if spec is None or not spec.origin or not spec.origin.endswith(".py"):
        return None
    for node in ast.walk(ast.parse(Path(spec.origin).read_text(encoding="utf-8"))):
        if not isinstance(node, ast.ImportFrom) or node.module is None or node.level:
            continue
        refused = node.module.startswith(library) and not allowed(importer, node.module)
        if refused and any((a.asname or a.name) == name for a in node.names):
            return node.module
    return None


def _check_import(
    node: ast.stmt, importer: str, library: str, allowed: Allowed
) -> list[tuple[str, str]]:
    """The ``(module, text)`` pairs one import statement breaches."""
    found: list[tuple[str, str]] = []
    if isinstance(node, ast.Import):
        for alias in node.names:
            if _in_library(alias.name, library) and not allowed(importer, alias.name):
                found.append((alias.name, alias.name))
        return found
    assert isinstance(node, ast.ImportFrom)
    package = node.module or ""
    if node.level or not _in_library(package, library):
        return found
    for alias in node.names:
        if alias.name == "*":
            found += _star_breaches(package, importer, library, allowed)
        else:
            found += _name_breaches(package, alias.name, importer, library, allowed)
    return found


def _name_breaches(
    package: str, name: str, importer: str, library: str, allowed: Allowed
) -> list[tuple[str, str]]:
    """The ``(module, text)`` pairs ``from package import name`` breaches."""
    submodule = f"{package}.{name}"
    if _spec_exists(submodule):
        return [] if allowed(importer, submodule) else [(submodule, submodule)]
    if not allowed(importer, package):
        return [(package, package)]
    defined_in = _imported_from_refused(package, name, importer, library, allowed)
    return [(defined_in, f"{submodule} defined in {defined_in}")] if defined_in else []


def _star_breaches(
    package: str, importer: str, library: str, allowed: Allowed
) -> list[tuple[str, str]]:
    """The refused modules that the allowed ``package`` re-exports through ``from package import *``."""
    if not allowed(importer, package):
        return [(package, package)]
    mod = importlib.import_module(package)
    names = getattr(mod, "__all__", None) or [n for n in vars(mod) if not n.startswith("_")]
    found: list[tuple[str, str]] = []
    for name in sorted(names):
        defined_in = _imported_from_refused(package, name, importer, library, allowed)
        if defined_in:
            found.append((defined_in, f"{package}.{name} defined in {defined_in}"))
    return found


def _check_attribute(
    node: ast.Attribute, aliases: dict[str, str], importer: str, library: str, allowed: Allowed
) -> list[tuple[str, str]]:
    """The ``(module, text)`` pairs ``m.name`` breaches, ``m`` being ``import M as m`` of the library."""
    if not isinstance(node.value, ast.Name) or node.value.id not in aliases:
        return []
    module = aliases[node.value.id]
    if not allowed(importer, module):
        return []  # the import itself is the breach
    submodule = f"{module}.{node.attr}"
    if _spec_exists(submodule):
        return [] if allowed(importer, submodule) else [(submodule, submodule)]
    defined_in = _imported_from_refused(module, node.attr, importer, library, allowed)
    return [(defined_in, f"{module}.{node.attr} defined in {defined_in}")] if defined_in else []


def _in_library(module: str, library: str) -> bool:
    return module == library or module.startswith(library + ".")


_DYNAMIC = ("import_module", "__import__")


def _module_aliases(tree: ast.Module, library: str) -> dict[str, str]:
    """The names bound by ``import M as m`` for a module ``M`` of the library."""
    return {
        a.asname: a.name
        for n in ast.walk(tree)
        if isinstance(n, ast.Import)
        for a in n.names
        if a.asname and _in_library(a.name, library)
    }


def _dynamic_names(tree: ast.Module) -> frozenset[str]:
    """The names a call may import by: ``import_module``, ``__import__`` and their ``as`` aliases."""
    aliased = {
        a.asname
        for n in ast.walk(tree)
        if isinstance(n, ast.ImportFrom) and n.module in ("importlib", "builtins")
        for a in n.names
        if a.asname and a.name in _DYNAMIC
    }
    return frozenset((*_DYNAMIC, *aliased))


def _dynamic_target(node: ast.Call, names: frozenset[str]) -> ast.expr | None:
    func = node.func
    name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
    if name in names and node.args:
        return node.args[0]
    return None


def facade_names_not_exported(source: str, exported: frozenset[str]) -> set[str]:
    """The names ``source`` takes from the ``rdf_persistence`` facade that ``exported`` lacks.

    ``__all__`` itself is the one name read without being exported. A name is taken as
    ``rdf_persistence.n`` (also through ``import rdf_persistence as m``) or ``from rdf_persistence import n``.
    """
    tree = ast.parse(source)
    bound = {LIBRARY} | {
        a.asname
        for n in ast.walk(tree)
        if isinstance(n, ast.Import)
        for a in n.names
        if a.name == LIBRARY and a.asname
    }
    used = {
        n.attr
        for n in ast.walk(tree)
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in bound
    } | {
        a.name
        for n in ast.walk(tree)
        if isinstance(n, ast.ImportFrom) and n.module in (LIBRARY, SERVICE_FACE)
        for a in n.names
    }
    return used - exported - {"__all__"}


def scan(root: Path, allowed: Allowed = is_allowed, library: str = LIBRARY) -> list[Breach]:
    """Every import of the library under ``root`` that the interface refuses."""
    breaches: list[Breach] = []
    for path in sorted(root.rglob("*.py")):
        rel = path.relative_to(root).as_posix()
        importer = _importer_name(root, path)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        aliases = _module_aliases(tree, library)
        dynamic = _dynamic_names(tree)
        for node in ast.walk(tree):
            pairs: list[tuple[str, str]] = []
            if isinstance(node, ast.Import | ast.ImportFrom):
                pairs = _check_import(node, importer, library, allowed)
            elif isinstance(node, ast.Attribute):
                pairs = _check_attribute(node, aliases, importer, library, allowed)
            elif isinstance(node, ast.Call) and (target := _dynamic_target(node, dynamic)):
                if isinstance(target, ast.Constant) and isinstance(target.value, str):
                    if _in_library(target.value, library) and not allowed(importer, target.value):
                        pairs = [(target.value, target.value)]
                elif rel not in DYNAMIC_IMPORTERS:
                    pairs = [("<computed>", "<computed>")]
            breaches += [
                Breach(rel, node.lineno, m, f"{rel}:{node.lineno} imports {t}") for m, t in pairs
            ]
    return breaches


def missing_modules(*groups: tuple[str, ...]) -> list[str]:
    """The names in the groups that are not modules."""
    return [name for group in groups for name in group if not _spec_exists(name)]


def _tree(root: Path, files: dict[str, str]) -> Path:
    package = root / "rdf_persistence_generation"
    for name, source in files.items():
        (package / name).parent.mkdir(parents=True, exist_ok=True)
        (package / name).write_text(source, encoding="utf-8")
    return package


@pytest.mark.spec(
    "rp-package-boundaries",
    "The generator imports the library only across its interface",
    "the conformance testkit",
)
@pytest.mark.parametrize(
    ("case", "importer", "module", "expected"),
    [
        (
            "TC-1.1-1",
            "rdf_persistence_generation.steps",
            "rdf_persistence.schema.services.schema_structure",
            True,
        ),
        (
            "TC-1.1-2",
            "rdf_persistence_generation.steps",
            "rdf_persistence.access.domain.generated.rp_access",
            True,
        ),
        (
            "TC-1.1-3",
            "rdf_persistence_generation.checks.hard",
            "rdf_persistence.api.services.documents",
            False,
        ),
        (
            "TC-1.1-4",
            "rdf_persistence_generation.testkit.conformance",
            "rdf_persistence.api.services.documents",
            True,
        ),
        ("TC-1.1-5", "rdf_persistence_generation.cli", "rdf_persistence", False),
        ("TC-1.1-8", "rdf_persistence_generation.technical_checks", "rdf_persistence", True),
        ("D-5a", "rdf_persistence_generation.technical_checks", "rdf_persistence.api", True),
        ("D-5b", "rdf_persistence_generation.cli", "rdf_persistence.api", False),
        (
            "TC-1.1-18",
            "rdf_persistence_generation.testkit_extra",
            "rdf_persistence.api.services.documents",
            False,
        ),
    ],
)
def test_is_allowed(case: str, importer: str, module: str, expected: bool) -> None:
    assert is_allowed(importer, module) is expected, f"{case}: {importer} -> {module}"


@pytest.mark.spec(
    "rp-package-boundaries",
    "The generator imports the library only across its interface",
    "an import outside the interface",
)
@pytest.mark.parametrize(
    ("case", "source", "expected"),
    [
        (
            "TC-1.1-6",
            "def f():\n    from rdf_persistence.persistence.services.session import Session\n",
            [f"checks/x.py:2 imports {SESSION}"],
        ),
        (
            "TC-1.1-9",
            "from rdf_persistence.persistence.services import session\n",
            [f"checks/x.py:1 imports {SESSION}"],
        ),
        (
            "TC-1.1-11",
            'import importlib\nimportlib.import_module("rdf_persistence.api.services.documents")\n',
            ["checks/x.py:2 imports rdf_persistence.api.services.documents"],
        ),
    ],
)
def test_scan_refuses_a_bypass(tmp_path: Path, case: str, source: str, expected: list[str]) -> None:
    root = _tree(tmp_path, {"checks/x.py": source})
    assert [b.text for b in scan(root)] == expected, case


@pytest.mark.parametrize(
    ("file", "expected"),
    [("checks/hard.py", ["checks/hard.py:2 imports <computed>"]), ("checks/importable.py", [])],
)
def test_scan_computed_import_needs_a_dynamic_importer(
    tmp_path: Path, file: str, expected: list[str]
) -> None:
    root = _tree(tmp_path, {file: "from importlib import import_module\nimport_module(name)\n"})
    assert [b.text for b in scan(root)] == expected, f"TC-1.1-12: {file}"


@pytest.fixture
def fixture_library(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Allowed:
    """A tiny library ``fxlib`` whose reader re-exports a class and a constant from a refused module."""
    lib = tmp_path / "lib" / "fxlib"
    lib.mkdir(parents=True)
    (lib / "__init__.py").write_text("", encoding="utf-8")
    (lib / "session.py").write_text("class X:\n    pass\n\nC = 1\n", encoding="utf-8")
    (lib / "reader.py").write_text("from fxlib.session import C, X\n", encoding="utf-8")
    (lib / "clean.py").write_text("K = 1\n", encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path / "lib"))
    importlib.invalidate_caches()
    yield lambda importer, module: module != "fxlib.session"
    for name in [n for n in sys.modules if n == "fxlib" or n.startswith("fxlib.")]:
        del sys.modules[name]


@pytest.mark.parametrize(
    ("case", "name"),
    [("TC-1.1-10", "X"), ("TC-1.1-10b", "C")],
)
def test_scan_refuses_a_reexported_name(
    tmp_path: Path, fixture_library: Allowed, case: str, name: str
) -> None:
    root = _tree(tmp_path, {"checks/x.py": f"from fxlib.reader import {name}\n"})
    texts = [b.text for b in scan(root, allowed=fixture_library, library="fxlib")]
    assert texts == [f"checks/x.py:1 imports fxlib.reader.{name} defined in fxlib.session"], case


@pytest.mark.parametrize(
    ("case", "source", "expected"),
    [
        (
            "TC-1.1-13",
            "import fxlib.reader as r\nr.X\n",
            ["fxlib.reader.X defined in fxlib.session"],
        ),
        ("TC-1.1-14", "import fxlib as f\nf.session\n", ["fxlib.session"]),
        ("TC-1.1-14n", "import fxlib.clean as c\nc.K\n", []),
        (
            "TC-1.1-15",
            "from fxlib.reader import *\n",
            ["fxlib.reader.C defined in fxlib.session", "fxlib.reader.X defined in fxlib.session"],
        ),
        ("TC-1.1-15n", "from fxlib.clean import *\n", []),
        (
            "TC-1.1-16",
            'from importlib import import_module as im\nim("fxlib.session")\n',
            ["fxlib.session"],
        ),
        ("TC-1.1-16n", 'from importlib import import_module as im\nim("fxlib.clean")\n', []),
    ],
)
def test_scan_refuses_an_aliased_bypass(
    tmp_path: Path, fixture_library: Allowed, case: str, source: str, expected: list[str]
) -> None:
    root = _tree(tmp_path, {"checks/x.py": source})
    texts = [b.text.split(" imports ", 1)[1] for b in scan(root, fixture_library, "fxlib")]
    assert texts == expected, case


@pytest.mark.parametrize(
    ("case", "source", "expected"),
    [
        ("TC-1.1-17", "import rdf_persistence\nrdf_persistence.__all__\n", set()),
        ("TC-1.1-17b", "import rdf_persistence\nrdf_persistence.Known\n", set()),
        ("TC-1.1-17c", "import rdf_persistence\nrdf_persistence.nope\n", {"nope"}),
        ("TC-1.1-17d", "import rdf_persistence as rp\nrp.nope\n", {"nope"}),
        ("TC-1.1-17e", "from rdf_persistence import nope\n", {"nope"}),
        ("D-5c", "from rdf_persistence.api import nope\n", {"nope"}),
    ],
)
def test_facade_names_not_exported_are_found(case: str, source: str, expected: set[str]) -> None:
    assert facade_names_not_exported(source, frozenset({"Known"})) == expected, case


def test_facade_readers_use_only_exported_names() -> None:
    for name in interface.FACADE_READERS:
        spec = importlib.util.find_spec(name)
        assert spec is not None, f"{name} is not importable"
        assert spec.origin, f"{name} has no source file"
        source = Path(spec.origin).read_text(encoding="utf-8")
        exported = frozenset(rdf_persistence.__all__) | frozenset(rdf_persistence.api.__all__)
        used = facade_names_not_exported(source, exported)
        assert used == set(), f"TC-1.1-17: {name} uses names the faces do not export: {used}"


def missing_in_interface() -> list[str]:
    """The names in every table of the interface that are not modules."""
    tables = [
        value
        for name, value in vars(interface).items()
        if name.isupper() and isinstance(value, tuple)
    ]
    return missing_modules(*tables)


@pytest.mark.spec(
    "rp-package-boundaries",
    "The generator imports the library only across its interface",
    "a renamed library module",
)
@pytest.mark.parametrize(
    "table", ["READING", "CONTRACTS", "LOADERS", "TESTKIT_ONLY", "FACADE_READERS"]
)
def test_a_module_the_interface_names_must_exist(
    table: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    gone = "rdf_persistence.schema.services.gone"
    monkeypatch.setattr(interface, table, (*getattr(interface, table), gone))  # X1
    assert missing_in_interface() == [gone], f"TC-1.1-7: the planted name in {table} is found"
    monkeypatch.undo()
    real = missing_in_interface()
    assert real == [], f"modules the interface names that do not exist: {real}"


STRUCTURE_MODULE = "rdf_persistence.schema.services.schema_structure"
# The presence ``ABSENT`` is no longer listed: since task 1.5 ``schema_structure`` holds the
# listing's own, unrelated ``ABSENT`` query parameter (DD-7), so the name proves nothing.
GENERATOR_ONLY = [
    *("ANY_OF", "Alternative", "EXACTLY_ONE_OF", "PRESENT", "UNDER_WORKFLOW"),
    *("UnsupportedRuleError", "_SUPPORTED_CONDITION_FIELDS", "_alternative"),
    *("_condition_presence", "_holds_objects", "_keys_of", "generated_schemas"),
    *("inherits_from_metamodel", "is_dotted_name", "is_generated_with", "is_switched_on"),
    *("keyed_slots", "owned_class_names", "pointer_of", "presence_alternatives"),
    "python_package_of",
]
moved = frozenset(GENERATOR_ONLY)
LIBRARY_ROOT = Path(rdf_persistence.__file__).parent
STRUCTURE = LIBRARY_ROOT / "schema" / "services" / "schema_structure.py"


def _parse(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def _defined(tree: ast.Module) -> set[str]:
    """Every name a module defines at top level."""
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.ClassDef):
            names.add(node.name)
        elif isinstance(node, ast.Assign | ast.AnnAssign):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names |= {t.id for t in targets if isinstance(t, ast.Name)}
    return names


def _imported_from_structure(tree: ast.Module) -> set[str]:
    return {
        a.name
        for n in ast.walk(tree)
        if isinstance(n, ast.ImportFrom) and n.module == STRUCTURE_MODULE
        for a in n.names
    }


def test_generator_only_names_are_not_in_the_library() -> None:
    found = {f"schema_structure.py defines {n}" for n in _defined(_parse(STRUCTURE)) & moved}
    for path in LIBRARY_ROOT.rglob("*.py"):
        rel = path.relative_to(LIBRARY_ROOT).as_posix()
        found |= {f"{rel} imports {n}" for n in _imported_from_structure(_parse(path)) & moved}
    assert found == set(), f"TC-1.3-1: generator-only names still in the library: {sorted(found)}"


def test_the_moved_names_import_from_schema_reading() -> None:
    from rdf_persistence_generation.schema_reading import keyed_slots, presence_alternatives

    assert callable(presence_alternatives), "TC-1.3-2: presence_alternatives"
    assert callable(keyed_slots), "TC-1.3-2: keyed_slots"


@pytest.mark.spec("rp-package-boundaries", "The library never imports the generator")
def test_schema_structure_refers_to_no_moved_name() -> None:
    tree = _parse(STRUCTURE)
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    imported = {
        m for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for m in [n.module or ""]
    }
    assert used & set(GENERATOR_ONLY) == set(), "TC-1.3-3: a staying name refers to a moved one"
    assert not any(m.startswith("rdf_persistence_generation") for m in imported), "TC-1.3-3"


def test_the_generator_breaches_nothing() -> None:
    found = scan(GENERATOR_ROOT)
    assert found == [], "\n".join(b.text for b in found)
