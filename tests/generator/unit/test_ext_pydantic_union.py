"""A slot over a class family is typed as the union of the range's concrete classes in the generated Python (D-1, D-2)."""

import ast
import importlib
import sys
from pathlib import Path

import pytest

from rdf_persistence_generation.extensions.pydantic_split.render import render as render_modules

pytestmark = pytest.mark.spec(
    "rp-generation",
    "A slot over a class family is typed as its concrete classes",
    "a member declared in an importing module",
)

PACKAGE = "hier_pkg"
ALL_FORMATS = "Optional[list[DigitalFormat | PrintFormat | Scan]]"


def field_annotation(root: Path, module: str, cls: str, field: str) -> str:
    """The annotation of ``cls.field`` in the generated ``module``, as source text, the library aliases dropped."""
    text = {f.name: f.text for f in render_modules(root)}[f"{module}.py"]
    node = next(n for n in ast.parse(text).body if isinstance(n, ast.ClassDef) and n.name == cls)
    found = next(
        n.annotation
        for n in node.body
        if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and n.target.id == field
    )
    return ast.unparse(found).replace("_Optional", "Optional").replace("'", "").replace('"', "")


@pytest.mark.spec(
    "rp-generation",
    "A slot over a class family is typed as its concrete classes",
    "the union in Python, TypeScript and OpenAPI",
)
@pytest.mark.parametrize(
    ("cls", "expected"),
    [
        pytest.param("Book", ALL_FORMATS, id="an-abstract-range-is-its-concrete-descendants"),
        pytest.param(
            "Brochure",
            "Optional[list[DigitalFormat | Scan]]",
            id="a-slot-usage-narrows-the-union",
        ),
    ],
)
def test_an_abstract_range_is_typed_as_its_concrete_descendants_by_name(
    hierarchy_root: Path, cls: str, expected: str
) -> None:  # D-2, the Python half of "the union in Python, TypeScript and OpenAPI"
    assert field_annotation(hierarchy_root, "hier_books", cls, "kinds") == expected, cls


def test_a_member_declared_in_an_importing_module_is_in_the_union(hierarchy_root: Path) -> None:
    assert field_annotation(hierarchy_root, "hier_core", "Shelf", "formats") == ALL_FORMATS, (
        "the core's own view lacks the members of the module that imports it; the run's view has them"
    )


@pytest.mark.spec(
    "rp-generation",
    "A slot over a class family is typed as its concrete classes",
    "a concrete range keeps its place first",
)
def test_a_concrete_range_keeps_its_place_first(hierarchy_root: Path) -> None:
    found = field_annotation(hierarchy_root, "hier_books", "Book", "notes")
    assert found == "Optional[list[Note | MarginNote]]", "the range first, then its subclass"


@pytest.mark.spec(
    "rp-generation",
    "A slot over a class family is typed as its concrete classes",
    "a reference stays an IRI",
)
def test_a_reference_stays_an_iri(hierarchy_root: Path) -> None:
    found = field_annotation(hierarchy_root, "hier_books", "Book", "lends")
    assert found == "Optional[str]", "a reference over an abstract range is never a union"


@pytest.mark.spec(
    "rp-generation",
    "A slot over a class family is typed as its concrete classes",
    "a range with no concrete descendant is unchanged",
)
def test_a_range_with_no_concrete_descendant_is_unchanged(hierarchy_root: Path) -> None:
    found = field_annotation(hierarchy_root, "hier_books", "Book", "plaque")
    assert found == "Optional[Plaque]", "the range is the field's type, as before"


def test_the_importing_module_defers_the_member_that_closes_a_cycle(hierarchy_root: Path) -> None:
    """D-2: the core's union names a class of the module that imports the core; the existing defer path guards it."""
    files = {f.name: f.text for f in render_modules(hierarchy_root)}
    core = files["hier_core.py"]
    assert "from .hier_extra import" in core, "the member of the importing module is imported"
    assert "_TYPE_CHECKING" in core, "the import closes a cycle, so it is deferred"
    assert "DigitalFormat" in files["__init__.py"], "the package binds the deferred name"


def test_the_generated_package_imports_and_validates_each_member(
    hierarchy_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    package = tmp_path / PACKAGE
    package.mkdir()
    for file in render_modules(hierarchy_root):
        (package / file.name).write_text(file.text, encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    try:
        core = importlib.import_module(f"{PACKAGE}.hier_core")
        extra = importlib.import_module(f"{PACKAGE}.hier_extra")
        shelf = core.Shelf(
            id="s1",
            formats=[extra.Scan(id="f1", file_size=4, dpi=300), {"id": "f2", "pages": 3}],
        )
        assert [type(f).__name__ for f in shelf.formats] == ["Scan", "PrintFormat"], (
            "an instance keeps its class and a dict becomes the member whose fields it names"
        )
    finally:
        for name in [m for m in sys.modules if m.split(".")[0] == PACKAGE]:
            del sys.modules[name]


@pytest.mark.spec(
    "rp-generation",
    "A slot over a class family is typed as its concrete classes",
    "a dump validates back as the same member",
)
def test_a_dump_validates_back_as_the_same_member(
    hierarchy_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:  # D-13, "a dump validates back as the same member"
    package = tmp_path / PACKAGE
    package.mkdir()
    for file in render_modules(hierarchy_root):
        (package / file.name).write_text(file.text, encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    try:
        core = importlib.import_module(f"{PACKAGE}.hier_core")
        books = importlib.import_module(f"{PACKAGE}.hier_books")
        marks = {cls.__name__: cls.__rp_member__ for cls in (core.PrintFormat, books.Plaque)}
        assert marks == {"PrintFormat": True, "Plaque": False}, (
            "a member is marked, a lone class not"
        )
        shelf = core.Shelf(id="s1", formats=[core.PrintFormat(id="f1")])  # its own slot unset
        dumped = shelf.model_dump(exclude_none=True)
        assert dumped["formats"] == [{"id": "f1", "type": "PrintFormat"}], (
            "the member's dump names it"
        )
        back = core.Shelf.model_validate(dumped)
        assert [type(f).__name__ for f in back.formats] == ["PrintFormat"], "the same member"
    finally:
        for name in [m for m in sys.modules if m.split(".")[0] == PACKAGE]:
            del sys.modules[name]
