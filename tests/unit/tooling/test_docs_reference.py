"""docs/tools/reference.py writes the public API and the rp-generate usage, and --check fails on a
stale copy (documentation-improvements DEC-6)."""

import argparse
import importlib.util
import types
from pathlib import Path

import pytest
from pydantic import BaseModel, Field

from rdf_persistence_generation.uml.entrypoints.cli import build_parser as uml_build_parser

_SPEC = importlib.util.spec_from_file_location(
    "reference", Path(__file__).resolve().parents[3] / "docs/tools/reference.py"
)
assert _SPEC, "the reference script was found"
assert _SPEC.loader, "the reference script has a loader"
reference = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(reference)


def test_the_api_table_has_a_row_per_name_with_its_first_sentence():
    module = types.ModuleType("pkg")

    class Widget:
        """A widget. More words follow here."""

    def make() -> None:
        """Make one."""

    module.Widget, module.make, module.LIMIT = Widget, make, 5
    module.__all__ = ["make", "Widget", "LIMIT"]

    table = reference.api_table(module)

    rows = [line for line in table.splitlines() if line.startswith("|`")]
    assert rows == [
        "|`LIMIT` |constant |",
        "|`make` |function |Make one.",
        "|`Widget` |class |A widget.",
    ], "one row per name, sorted without case, with its kind and first sentence"


def test_the_options_table_has_a_row_for_a_positional_and_a_default_metavar():
    parser = argparse.ArgumentParser()
    parser.add_argument("qea", help="the file")
    parser.add_argument("--out", help="the folder")

    table = reference.options_table(parser)

    rows = [line for line in table.splitlines() if line.startswith("|`")]
    assert rows[1:] == ["|`qea` |the file", "|`--out OUT` |the folder"], (
        "positional and option rows"
    )


def test_the_model_table_has_a_row_per_field_with_its_alias_and_flag():
    class Target(BaseModel):
        schema_file: str = Field(alias="schema", description="The root | schema.")
        out: str | None = None

    table = reference.model_table(Target, {"schema_file": "--schema"})

    rows = [line for line in table.splitlines() if line.startswith("|`")]
    assert rows == [
        "|`schema` |`--schema` |required |The root \\| schema.",
        "|`out` | |none |",
    ], "rows in field order: alias, flag, default, meaning with the bar escaped"


@pytest.mark.parametrize(
    ("field", "text"),
    [
        (Field(default=3), "3"),
        (Field(default=True), "True"),
        (Field(default="x"), "`x`"),
        (Field(default=["a", "b"]), "a, b"),
        (Field(), "required"),
        (Field(default_factory=lambda: ["c"]), "c"),
        (Field(default=None), "none"),
    ],
    ids=["number", "bool", "string", "list", "none-given", "factory", "none"],
)
def test_a_default_is_written_as_text(field, text):
    assert reference.default_text(field) == text, "the default as the table shows it"


@pytest.mark.parametrize(
    ("field", "text"),
    [
        (Field(default=1.0, ge=0.001, le=31536000), "0.001 to 31536000"),
        (Field(default="x", min_length=1), "at least 1"),
        (Field(default=1), ""),
    ],
    ids=["range", "min-length", "none"],
)
def test_bounds_are_written_as_text(field, text):
    assert reference.bounds_text(field) == text, "the bounds as the table shows them"


def test_the_settings_table_gives_each_field_its_group_default_bounds_and_description():
    table = reference.settings_table()

    retention = next(line for line in table.splitlines() if "`retention_seconds`" in line)
    assert "|604800 |" in retention, "the int default as it is, without a decimal point"
    assert "0.001 to 31536000" in retention, "the bounds follow the description"
    assert "The seconds an event stays in the stream." in retention, "the field's description"
    assert ".7+|`events` (`EventSettings`)" in table, "the group spans its fields"
    assert "Flag" not in table, "the table has no flag column"

    algorithms = next(line for line in table.splitlines() if "`allowed_algorithms`" in line)
    assert "RS256, RS384, RS512, PS256, PS384, PS512, ES256, ES384, ES512, EdDSA" in algorithms, (
        "a list default is joined by a comma"
    )


def test_a_model_table_without_flags_has_no_flag_column():
    class Policy(BaseModel):
        template: str = Field(default="{base}app", description="A template.")

    table = reference.model_table(Policy)

    assert "|Key |Default |Meaning" in table, "the header has no flag column"
    assert "|`template` |`{base}app` |A template." in table, "the row has no flag cell"


def test_the_uml2linkml_table_has_every_option_of_the_old_table():
    table = reference.options_table(uml_build_parser())

    for option in (
        "qea",
        "--package",
        "--prefixes",
        "--out",
        "--check",
        "--root-name",
        "--exclude-package",
        "--default-mixins",
        "--not-generated",
    ):
        assert f"|`{option}" in table, f"{option} is in the table"


def test_the_problem_table_has_every_kind_with_its_status_and_description():
    table = reference.problem_table()

    assert "|`key-conflict` |409 |Key conflict |" in table, "slug, status and title of a kind"
    assert "another aggregate of its class holds" in table, "the schema's description is shown"
    # 17 + invalid-prefix-declaration and prefix-taken (tenant-prefix-registry D-4)
    assert table.count("\n|`") == 19, "one row per kind of problem"


def test_check_fails_on_a_stale_partial_and_passes_once_written(tmp_path, monkeypatch):
    monkeypatch.setattr(reference, "ROOT", tmp_path)
    stale = tmp_path / "docs/modules/ROOT/partials/reference/public-api.adoc"
    stale.parent.mkdir(parents=True)
    stale.write_text("stale\n")

    assert reference.main(["--check"]) == 1, "a stale partial fails the check"
    assert reference.main([]) == 0, "writing succeeds"
    assert reference.main(["--check"]) == 0, "the written partials are fresh"
