"""The parts of the API kit reach the kit only through its public face (split-the-api-kit D-5).

The modules are those of the ``kit-parts`` contract of ``.importlinter``, read from it, never listed by
hand. Each is read with ``ast`` and fails, naming module and line, on: an attribute of the kit read with a
leading underscore (``kit._x``, ``self._kit._x``); an import of the kit's module outside
``if TYPE_CHECKING:``; and, for each ``ignore_imports`` edge of ``kit-parts`` and ``route-parts``, that
import outside ``if TYPE_CHECKING:`` (``make check-architecture`` cannot see an ignored edge). A contract
the file lacks has no edges: ``route-parts`` does not exist before stage 3. The planted cases are strings,
so no fixture module is scanned by lint, type checks or pytest.
"""

import ast
import configparser
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec(
    "rp-package-boundaries",
    "The API kit's concerns live in their own modules behind their faces",
    "a kit part reads a private attribute",
)

ROOT = Path(__file__).resolve().parents[3]
KIT_MODULE = "rdf_persistence.api.entrypoints.kit"
PARTS = "importlinter:contract:kit-parts"
EDGE_CONTRACTS = ("kit-parts", "route-parts")


def _contract(importlinter_text: str, key: str) -> configparser.SectionProxy | None:
    parser = configparser.ConfigParser(interpolation=None, inline_comment_prefixes=None)
    parser.read_string(importlinter_text)
    section = f"importlinter:contract:{key}"
    return parser[section] if parser.has_section(section) else None


def _lines(contract: configparser.SectionProxy, option: str) -> list[str]:
    return [line.strip() for line in contract.get(option, "").splitlines() if line.strip()]


def kit_part_modules(importlinter_text: str) -> list[str]:
    """The modules the ``kit-parts`` layers name (``|`` or a new line between them), in order."""
    contract = _contract(importlinter_text, "kit-parts")
    if contract is None:
        return []
    containers = _lines(contract, "containers")
    names = [name.strip() for line in _lines(contract, "layers") for name in line.split("|")]
    return [
        name if "." in name or not containers else f"{containers[0]}.{name}"
        for name in names
        if name
    ]


def ignored_edges(importlinter_text: str) -> list[tuple[str, str]]:
    """The ``(importer, imported)`` pairs of ``ignore_imports`` of ``kit-parts`` and ``route-parts``."""
    edges = []
    for key in EDGE_CONTRACTS:
        contract = _contract(importlinter_text, key)
        for line in _lines(contract, "ignore_imports") if contract is not None else []:
            importer, _, imported = (side.strip() for side in line.partition("->"))
            edges.append((importer, imported))
    return edges


def _type_checking_lines(tree: ast.AST) -> set[int]:
    """Line numbers of every statement inside an ``if TYPE_CHECKING:`` body."""
    lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and ast.unparse(node.test) in {
            "TYPE_CHECKING",
            "typing.TYPE_CHECKING",
        }:
            for stmt in node.body:
                lines |= {n.lineno for n in ast.walk(stmt) if hasattr(n, "lineno")}
    return lines


def _imported(node: ast.Import | ast.ImportFrom) -> set[str]:
    """The module names an import statement reaches: the module, and each name as a submodule."""
    if isinstance(node, ast.Import):
        return {alias.name for alias in node.names}
    if node.level or not node.module:
        return set()
    return {node.module} | {f"{node.module}.{alias.name}" for alias in node.names}


def _is_kit(receiver: ast.expr) -> bool:
    """``kit``, ``self.kit``, ``self._kit``: what a part holds the kit as."""
    if isinstance(receiver, ast.Name):
        return receiver.id == "kit"
    return isinstance(receiver, ast.Attribute) and receiver.attr in {"kit", "_kit"}


def kit_violations(source: str, module: str, edges: frozenset[str]) -> list[str]:
    """``module:line: why`` for each way ``source`` goes round the kit's public face.

    ``edges`` are the modules the contracts' ``ignore_imports`` let ``module`` import: each must sit
    under ``TYPE_CHECKING``, as the kit's own module must.
    """
    tree = ast.parse(source)
    guarded = _type_checking_lines(tree)
    found = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Attribute)
            and node.attr.startswith("_")
            and not node.attr.startswith("__")
            and _is_kit(node.value)
        ):
            found.append(f"{module}:{node.lineno}: private attribute {node.attr} of the kit read")
        elif isinstance(node, ast.Import | ast.ImportFrom) and node.lineno not in guarded:
            reached = _imported(node)
            if KIT_MODULE in reached:
                found.append(f"{module}:{node.lineno}: the kit imported outside TYPE_CHECKING")
            for edge in sorted(edges & reached - {KIT_MODULE}):
                found.append(f"{module}:{node.lineno}: {edge} imported outside TYPE_CHECKING")
    return sorted(found)


@pytest.mark.parametrize(
    ("source", "edges", "expected"),
    [
        # TC-2.1a
        ("def f(kit):\n    return kit._tenancy\n", (), ["x:2: private attribute _tenancy"]),
        (
            "class P:\n    def f(self):\n        return self._kit._x\n",
            (),
            ["x:3: private attribute _x"],
        ),
        (f"from {KIT_MODULE} import ServiceKit\n", (), ["x:1: the kit imported outside"]),
        (f"import {KIT_MODULE}\n", (), ["x:1: the kit imported outside"]),
        (
            "from rdf_persistence.api.entrypoints import kit\n",
            (),
            ["x:1: the kit imported outside"],
        ),
        ("from a.b import C\n", ("a.b",), ["x:1: a.b imported outside"]),
        # the allowed forms
        ("def f(kit):\n    return kit.tenancy, kit.__class__\n", (), []),
        ("class P:\n    def f(self):\n        return self._tenancy\n", (), []),
        (
            f"from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from {KIT_MODULE} import ServiceKit\n",
            (),
            [],
        ),
        (
            "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from a.b import C\n",
            ("a.b",),
            [],
        ),
        ("from rdf_persistence.api.entrypoints.kit_wiring import wire\n", (), []),
    ],
    ids=[
        "kit._x",
        "self._kit._x",
        "run-time from-import of the kit",
        "run-time import of the kit",
        "run-time import of the kit module by name",
        "ignored edge at run time",
        "public attribute and dunder",
        "own private attribute",
        "kit under TYPE_CHECKING",
        "ignored edge under TYPE_CHECKING",
        "the wiring module is not the kit",
    ],
)
def test_the_planted_cases(source, edges, expected):
    found = kit_violations(source, "x", frozenset(edges))

    assert len(found) == len(expected), f"expected {expected}, found {found}"
    assert all(f.startswith(e) for f, e in zip(found, expected, strict=True)), found


def test_a_contract_the_file_lacks_has_no_edges_and_no_modules():
    assert ignored_edges("[importlinter]\nroot_package = x\n") == [], "an absent contract: no edge"
    assert kit_part_modules("[importlinter]\nroot_package = x\n") == [], "an absent contract: none"


@pytest.mark.spec(
    "rp-package-boundaries",
    "An oversized service module lives in parts behind its face",
    "a part imports its face",
)
def test_the_kit_parts_never_go_round_the_kit():
    """The modules of the real contract, read from ``.importlinter``."""
    text = (ROOT / ".importlinter").read_text("utf-8")
    modules = kit_part_modules(text)
    edges = ignored_edges(text)

    assert modules, "no kit modules: the kit-parts contract lists none"
    found = []
    for module in modules:
        path = ROOT.joinpath(*module.split(".")).with_suffix(".py")
        imported = frozenset(imported for importer, imported in edges if importer == module)
        found += kit_violations(path.read_text("utf-8"), module, imported)

    assert found == [], found
