"""S9: the EA terms have one home, ``ea_terms.py``; the converter modules import them, none defines one (PD-8)."""

import ast
from pathlib import Path

import pytest

import rdf_persistence_generation.uml as uml_package

pytestmark = pytest.mark.spec(none="tooling")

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
    "NOT_MARKED",
    "SHARED_MARK",
    "COMPOSITE_MARK",
}


def _modules(root: Path) -> list[str]:
    """The path of every module below ``root``, relative to it, but the home."""
    return sorted(
        path.relative_to(root).as_posix() for path in root.rglob("*.py") if path.stem != HOME
    )


MODULES = _modules(UML_DIR)


def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def _defined_at_module_level(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                names.update(each.id for each in ast.walk(target) if isinstance(each, ast.Name))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
    return names


def test_the_home_defines_every_term() -> None:
    defined = _defined_at_module_level(_tree(UML_DIR / "models" / f"{HOME}.py"))
    assert defined >= EA_TERMS, f"ea_terms.py lacks {sorted(EA_TERMS - defined)}"


@pytest.mark.spec(none="design decision S6")
def test_the_collector_sees_a_module_below_a_sub_package(tmp_path: Path) -> None:
    (tmp_path / "pkg" / "sub").mkdir(parents=True)
    (tmp_path / "pkg" / "sub" / "x.py").write_text("", encoding="utf-8")
    assert _modules(tmp_path / "pkg") == ["sub/x.py"], "the collector skips a sub-package"


@pytest.mark.spec(none="design decision S4")
def test_the_collector_reads_a_tuple_target() -> None:
    assert _defined_at_module_level(ast.parse("A, B = 0, 1")) == {"A", "B"}, (
        "a tuple target is missed"
    )


@pytest.mark.parametrize("name", MODULES)
def test_no_other_module_defines_a_term(name: str) -> None:
    redefined = _defined_at_module_level(_tree(UML_DIR / name)) & EA_TERMS
    assert not redefined, f"{name} defines {sorted(redefined)}; import them from ea_terms"


@pytest.mark.parametrize(
    "relative_path",
    [
        *(f"services/conventions/{stem}.py" for stem in ("drawings", "lines", "names", "notes")),
        *(
            f"services/classes/{stem}.py"
            for stem in ("class_definitions", "classification", "enumerations", "generalisations")
        ),
    ],
)
def test_conventions_and_classes_import_nothing_from_qea(relative_path: str) -> None:
    imported = [
        node.module
        for node in ast.walk(_tree(UML_DIR / relative_path))
        if isinstance(node, ast.ImportFrom) and node.module
    ]
    assert not any(name.endswith(".qea") for name in imported), f"{relative_path} imports from qea"
