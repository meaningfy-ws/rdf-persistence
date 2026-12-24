"""Every implementation of a port runs the port's conformance suite (assurance-retrofit DEC-10).

The package is read as source, not imported, so an adapter whose optional dependency is not
installed is found too.
"""

import ast
from pathlib import Path

import pytest

import rdf_persistence
from rdf_persistence.access.services.identity import Identity
from rdf_persistence.collaboration.services.rule_types import AggregateReader
from rdf_persistence.events.services.events import EventBus
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.persistence.services.catalogue import Catalogue
from rdf_persistence.persistence.services.store import Store

pytestmark = pytest.mark.spec(
    "rp-developer-checks",
    "Every implementation of a port runs its conformance suite",
    "a new adapter without a suite run",
)

PACKAGE = Path(rdf_persistence.__file__).parent
TESTS = Path(__file__).parents[2]

PORTS = {
    "store": Store,
    "file_store": FileStore,
    "event_bus": EventBus,
    "identity": Identity,
    "reader": AggregateReader,
    "search": Catalogue,
}

# implementation, suite, the module below tests/ that runs the suite on it
TABLE = (
    ("FakeStore", "store", "unit/testkit/test_fake_store.py"),
    ("FusekiStore", "store", "integration/store/test_store_conformance.py"),
    ("OxigraphStore", "store", "integration/store/test_store_conformance.py"),
    ("FakeFileStore", "file_store", "unit/testkit/test_fake_file_store.py"),
    ("S3FileStore", "file_store", "integration/files/test_s3.py"),
    ("InMemoryEventBus", "event_bus", "unit/testkit/test_in_memory_event_bus.py"),
    ("RedisEventBus", "event_bus", "integration/adapters/test_redis_events.py"),
    ("FakeIdentity", "identity", "unit/testkit/test_fake_identity.py"),
    ("ZitadelIdentity", "identity", "integration/identity/test_zitadel.py"),
    ("FakeAggregateReader", "reader", "unit/testkit/test_reader_conformance.py"),
    ("Reader", "reader", "unit/testkit/test_reader_conformance.py"),
    ("SparqlCatalogue", "search", "unit/persistence/test_search_conformance.py"),
)

# each refuses every call or passes it through to another implementation
EXCLUDED = {"NoIdentity", "GuardedCatalogue", "ToolkitStore", "TracedStore"}


def _classes() -> list[ast.ClassDef]:
    return [
        node
        for path in PACKAGE.rglob("*.py")
        for node in ast.walk(ast.parse(path.read_text()))
        if isinstance(node, ast.ClassDef)
    ]


def _bases(node: ast.ClassDef) -> set[str]:
    return {base.id for base in node.bases if isinstance(base, ast.Name)}


def _methods(node: ast.ClassDef, named: dict[str, list[ast.ClassDef]]) -> set[str]:
    """Own and inherited methods; a base name shared by several classes counts all of them."""
    own = {f.name for f in node.body if isinstance(f, ast.FunctionDef | ast.AsyncFunctionDef)}
    parents = (parent for base in _bases(node) for parent in named.get(base, []))
    return own.union(*(_methods(parent, named) for parent in parents))


def _implementations() -> set[tuple[str, str]]:
    """Each concrete class of the package that has every public method of a port, with its suite."""
    classes = _classes()
    named: dict[str, list[ast.ClassDef]] = {}
    for node in classes:
        named.setdefault(node.name, []).append(node)
    return {
        (node.name, suite)
        for suite, port in PORTS.items()
        for node in classes
        if not _bases(node) & {"Protocol", "ABC"}
        and {m for m in vars(port) if not m.startswith("_")} <= _methods(node, named)
    }


def _runs_suite(source: str, implementation: str, suite: str) -> bool:
    """True when the module names the class, imports the suite and runs it or takes its cases."""
    nodes = list(ast.walk(ast.parse(source)))
    imported = {
        alias.asname or alias.name
        for node in nodes
        if isinstance(node, ast.ImportFrom)
        and node.module == f"rdf_persistence.testkit.{suite}_conformance"
        for alias in node.names
    }
    calls = [node for node in nodes if isinstance(node, ast.Call)]
    runs = any(
        isinstance(call.func, ast.Name)
        and call.func.id in imported
        and call.func.id.startswith("run_")
        for call in calls
    )
    takes_cases = any(
        isinstance(call.func, ast.Attribute)
        and call.func.attr == "parametrize"
        and any(
            isinstance(arg, ast.Name) and arg.id in imported and arg.id.endswith("CASES")
            for arg in call.args
        )
        for call in calls
    )
    named = any(isinstance(node, ast.Name) and node.id == implementation for node in nodes)
    return named and (runs or takes_cases)


def test_the_table_holds_every_implementation_of_a_port():
    found = {(name, suite) for name, suite in _implementations() if name not in EXCLUDED}
    listed = {(name, suite) for name, suite, _ in TABLE}
    assert found - listed == set(), "an implementation with no row: run its port's suite on it"
    assert listed - found == set(), "a row for a class that is no implementation of its port"


def test_a_later_class_of_the_same_name_does_not_hide_an_implementation(tmp_path, monkeypatch):
    methods = "".join(f"    def {name}(self): ...\n" for name in vars(FileStore) if name[0] != "_")
    (tmp_path / "a.py").write_text(f"class Twin:\n{methods}\nclass Twin(Protocol): ...\n")
    monkeypatch.setitem(globals(), "PACKAGE", tmp_path)
    assert ("Twin", "file_store") in _implementations(), "the later class hides the implementation"


@pytest.mark.parametrize(
    ("implementation", "suite", "module"), TABLE, ids=[row[0] for row in TABLE]
)
def test_the_module_of_a_row_runs_the_suite_on_its_class(implementation, suite, module):
    assert _runs_suite((TESTS / module).read_text(), implementation, suite), (
        f"{module} does not run the {suite} suite on {implementation}"
    )


_IMPORT = "from rdf_persistence.testkit.store_conformance import CASES, run_case\n"


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (_IMPORT + "run_case(case, FakeStore())", True),
        (_IMPORT + "@pytest.mark.parametrize('case', CASES)\ndef t(store: FakeStore): ...", True),
        (_IMPORT + "run_case(case, OtherStore())", False),
        ("run_case(case, FakeStore())", False),
        (_IMPORT + "FakeStore()", False),
    ],
    ids=["calls the runner", "takes the cases", "another class", "no import", "runs nothing"],
)
def test_a_module_runs_a_suite_only_when_it_does_all_three(source, expected):
    assert _runs_suite(source, "FakeStore", "store") is expected, source
