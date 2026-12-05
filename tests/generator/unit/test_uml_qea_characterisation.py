"""Task 1.1 (S1): what the .qea reader gives for a nested subtree, recorded before the structure moves (PD-1).

One file is built with ``QeaBuilder`` and read with ``read_qea``; the model is dumped as YAML by
``dump.yaml_text``. ``reader_nested`` is the subtree ``Lib`` read whole; ``reader_excluded`` is the same
file read with ``excluded=("a/b",)`` and with ``("b",)``, both dumps in one golden. A later move of the
reader's package logic must leave the dumps as they are. The goldens are rewritten only by
``RP_REFRESH_GOLDEN=1 uv run pytest tests/generator/unit/test_uml_qea_characterisation.py``.
"""

import os
from collections.abc import Callable
from pathlib import Path

import pytest

from rdf_persistence_generation.generated.rp_generation import UmlModel
from rdf_persistence_generation.uml.adapters.qea import read_qea
from rdf_persistence_generation.uml.models.dump import yaml_text
from tests.generator.uml_qea import QeaBuilder

pytestmark = pytest.mark.spec(
    "rp-uml-import",
    "A UML class model converts to toolkit-conformant LinkML",
    "stable output",
    confidence="medium",
)

GOLDEN = Path(__file__).parents[1] / "fixtures" / "uml" / "characterisation"
REFRESH_VARIABLE = "RP_REFRESH_GOLDEN"
SUBTREE = "Lib"


def build_nested(path: Path) -> Path:
    """``Lib`` with ``Lib/a``, ``Lib/a/b`` and ``Lib/c/b``, and a package ``x`` outside whose class a link reaches."""
    builder = QeaBuilder(path)
    lib = builder.package(SUBTREE, note="The subtree.")
    a = builder.package("a", parent=lib, note="The a package.")
    b = builder.package("b", parent=a)
    c = builder.package("c", parent=lib, note="The c package.")
    other_b = builder.package("b", parent=c, note="A second package named b.")
    outside = builder.package("x")
    builder.cls(other_b, "lib:Sleeve", note="A sleeve, in Lib/c/b.")
    book = builder.cls(lib, "lib:Book", stereotype="root", note="A book.")
    builder.attribute(book, "title", "xsd:string", lower="1", upper="1", note="The title.")
    chapter = builder.cls(a, "lib:Chapter", note="A chapter.")
    page = builder.cls(b, "lib:Page", note="A page.")
    genre = builder.cls(b, "lib:Genre", object_type="Enumeration")
    builder.attribute(genre, "Fiction", pos=0)
    author = builder.cls(outside, "lib:Author", note="An author outside the subtree.")
    builder.generalisation(page, chapter)
    builder.association(book, chapter, "lib:hasChapter", "0..*", note="Chapters.")
    builder.association(chapter, page, "lib:hasPage", "0..*", note="Pages.")
    builder.association(book, author, "lib:writtenBy", "1..*", note="Written by.")
    builder.association(page, genre, "lib:genre", "0..1")
    return builder.finish()


def dumped(path: Path, excluded: tuple[str, ...] = ()) -> str:
    result = read_qea(path, SUBTREE, excluded)
    assert isinstance(result, UmlModel), f"the reader found problems: {result}"
    return yaml_text(result)


def nested(path: Path) -> str:
    return dumped(path)


def excluded(path: Path) -> str:
    return "\n".join(f"# excluded={each!r}\n{dumped(path, each)}" for each in (("a/b",), ("b",)))


READINGS: dict[str, Callable[[Path], str]] = {"reader_nested": nested, "reader_excluded": excluded}


@pytest.mark.parametrize("name", READINGS)
def test_the_reader_gives_the_recorded_model(name: str, tmp_path: Path) -> None:
    produced = READINGS[name](build_nested(tmp_path / "nested.qea"))
    golden = GOLDEN / f"{name}.txt"
    if os.environ.get(REFRESH_VARIABLE):
        golden.parent.mkdir(parents=True, exist_ok=True)
        golden.write_text(produced, encoding="utf-8")
    assert golden.exists(), f"{golden} is missing: record it with {REFRESH_VARIABLE}=1"
    assert produced == golden.read_text(encoding="utf-8"), (
        f"{name}: the reader's model changed; review the diff, then refresh if intended"
    )
