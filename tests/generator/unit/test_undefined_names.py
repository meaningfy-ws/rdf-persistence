"""A misspelt name in a model is one line naming the file, the user, the use and the name (#1407)."""

from pathlib import Path

import pytest

from rdf_persistence_generation.cli import main
from tests.generator.unit.golden import SCHEMA, project

pytestmark = pytest.mark.spec("rp-generation", confidence="medium")

BOOK = """\
  Book:
    title: Book
    description: A book.
    is_a: Thing
    mixins: [Described]
    slots: [short_name]
"""
SLOTS = """\
slots:
  nickname:
    title: Nickname
    description: A nickname.
  short_name:
    title: Short name
    description: A short name.
    is_a: nickname
"""
MODEL = SCHEMA + BOOK + SLOTS


def misspelt(tmp_path: Path, capsys: pytest.CaptureFixture[str], old: str, new: str) -> str:
    assert old in MODEL, f"{old!r} is not in the model"
    pyproject = project(tmp_path, MODEL.replace(old, new, 1))
    assert main(["--project", str(pyproject)]) == 1, "the run did not fail"
    return capsys.readouterr().err


def test_the_model_generates_when_every_name_is_right(tmp_path: Path) -> None:
    assert main(["--project", str(project(tmp_path, MODEL))]) == 0, "a good model was refused"


@pytest.mark.parametrize(
    ("old", "new", "line"),
    [
        ("is_a: Thing", "is_a: Thin", "Book: is_a 'Thin' is not defined. Did you mean 'Thing'?"),
        (
            "mixins: [Described]",
            "mixins: [Descrbed]",
            "Book: mixin 'Descrbed' is not defined. Did you mean 'Described'?",
        ),
        (
            "slots: [short_name]",
            "slots: [short_nam]",
            "Book: slot 'short_nam' is not defined. Did you mean 'short_name'?",
        ),
        (
            "is_a: nickname",
            "is_a: nicknam",
            "short_name: is_a 'nicknam' is not defined. Did you mean 'nickname'?",
        ),
        (
            "is_a: nickname",
            "mixins: [nicknam]",
            "short_name: mixin 'nicknam' is not defined. Did you mean 'nickname'?",
        ),
        ("is_a: Thing", "is_a: Zzz", "Book: is_a 'Zzz' is not defined."),
    ],
)
def test_a_misspelt_name_is_one_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], old: str, new: str, line: str
) -> None:
    assert misspelt(tmp_path, capsys, old, new) == f"m.yaml: load: {line}\n"


def test_a_class_that_narrows_a_slot_is_named_too(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The annotated ``slot_usage`` walks the ancestors while loading, before any step."""
    usage = (
        "mixins: [Descrbed]\n    slot_usage:\n      short_name:\n"
        "        annotations:\n          rp_summary: true"
    )
    assert misspelt(tmp_path, capsys, "mixins: [Described]", usage) == (
        "m.yaml: load: Book: mixin 'Descrbed' is not defined. Did you mean 'Described'?\n"
    )


def test_every_wrong_name_is_reported_with_its_module_and_check_fails_too(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "other.yaml").write_text(
        "id: https://example.org/ns/other\nname: other\nprefixes:\n"
        "  tst: https://example.org/ns/m#\ndefault_prefix: tst\n"
        "classes:\n  Magazine:\n    is_a: Bok\n",
        encoding="utf-8",
    )
    model = MODEL.replace("rp_annotations\n", "rp_annotations\n  - other\n", 1)
    pyproject = project(tmp_path, model.replace("is_a: Thing", "is_a: Thin", 1))
    assert main(["--project", str(pyproject), "--check"]) == 1, "the check did not fail"
    assert capsys.readouterr().err.splitlines()[:2] == [
        "m.yaml: load: Book: is_a 'Thin' is not defined. Did you mean 'Thing'?",
        "other.yaml: load: Magazine: is_a 'Bok' is not defined. Did you mean 'Book'?",
    ]
