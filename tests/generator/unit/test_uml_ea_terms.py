"""S9: the EA terms have one home, ``ea_terms.py``; the converter modules import them, none defines one (PD-8)."""

import ast
from pathlib import Path

import pytest

import rdf_persistence_generation.uml as uml_package

UML_DIR = Path(uml_package.__file__).parent
HOME = "ea_terms"
EA_TERMS = {
    "DIRECTED",
    "BIDIRECTIONAL",
    "ARROW",
    "NO_RULE_TAIL",
    "MODULE_KIND",
    "DOMAIN",
    "CLASS_TYPE",
    "ENUMERATION_TYPE",
    "STATECHART_TYPE",
    "ASSOCIATION_CLASS",
}
MODULES = sorted(path for path in UML_DIR.glob("*.py") if path.stem != HOME)


def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def _defined_at_module_level(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Assign):
            names.update(t.id for t in node.targets if isinstance(t, ast.Name))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
    return names


def test_the_home_defines_every_term() -> None:
    defined = _defined_at_module_level(_tree(UML_DIR / f"{HOME}.py"))
    assert defined >= EA_TERMS, f"ea_terms.py lacks {sorted(EA_TERMS - defined)}"


@pytest.mark.parametrize("path", MODULES, ids=lambda path: path.stem)
def test_no_other_module_defines_a_term(path: Path) -> None:
    redefined = _defined_at_module_level(_tree(path)) & EA_TERMS
    assert not redefined, f"{path.name} defines {sorted(redefined)}; import them from ea_terms"


@pytest.mark.parametrize("stem", ["conventions", "classes"])
def test_conventions_and_classes_import_nothing_from_qea(stem: str) -> None:
    imported = [
        node.module
        for node in ast.walk(_tree(UML_DIR / f"{stem}.py"))
        if isinstance(node, ast.ImportFrom) and node.module
    ]
    assert not any(name.endswith(".qea") for name in imported), f"{stem}.py imports from qea"
