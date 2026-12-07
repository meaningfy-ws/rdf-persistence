"""docs/tools/reference.py writes the public API and the rp-generate usage, and --check fails on a
stale copy (documentation-improvements DEC-6)."""

import argparse
import importlib.util
import json
import types
from pathlib import Path

import pytest
from pydantic import BaseModel, Field

pytestmark = pytest.mark.spec(
    "rp-developer-checks", "The generated reference is fresh", confidence="medium"
)

_SPEC = importlib.util.spec_from_file_location(
    "reference", Path(__file__).resolve().parents[3] / "docs/tools/reference.py"
)
assert _SPEC, "the reference script was found"
assert _SPEC.loader, "the reference script has a loader"
reference = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(reference)


@pytest.mark.spec("rp-developer-checks", confidence="medium")
def test_the_api_table_has_a_row_per_name_with_its_first_sentence():
    module = types.ModuleType("pkg")

    class Widget:
        """A widget. More words follow here."""

    def make() -> None:
        """Make one."""

    module.Widget, module.make, module.LIMIT = Widget, make, 5
    module.__all__ = ["make", "Widget", "LIMIT"]

    table = reference.api_table(module, {"make": "persistence", "Widget": "core", "LIMIT": "core"})

    rows = [line for line in table.splitlines() if line.startswith("|<<")]
    assert rows == [
        "|<<api-LIMIT,`LIMIT`>> |core |constant |",
        "|<<api-make,`make`>> |persistence |function |Make one.",
        "|<<api-Widget,`Widget`>> |core |class |A widget.",
    ], "one row per name, sorted without case, linked to its section, with theme, kind and sentence"


def _widget_module() -> types.ModuleType:
    module = types.ModuleType("pkg")

    class Widget:
        """A widget."""

        def spin(self, speed: int = 1) -> None:
            """Spin it. Fast."""

        def _hidden(self) -> None:
            """Not public."""

    def make() -> None:
        """Make one."""

    module.Widget, module.make, module.LIMIT = Widget, make, 5
    module.__all__ = ["make", "Widget", "LIMIT"]
    return module


@pytest.mark.spec(
    "rp-developer-checks",
    "The generated reference is fresh",
    "a name added to the public API",
    confidence="medium",
)
def test_a_function_a_class_and_a_constant_each_get_a_section_without_private_methods():
    module = _widget_module()

    text = reference.api_sections(module, dict.fromkeys(module.__all__, "core"))

    for name in ("make", "Widget", "LIMIT"):
        assert f"[#api-{name}]\n==== {name}\n" in text, f"{name} has its section"
    assert text.count("\n==== ") == 3, "three sections"
    assert "spin(speed: int = 1) -> None" in text, "a public method with its signature"
    assert "_hidden" not in text, "a method with a leading underscore is absent"


@pytest.mark.spec("rp-developer-checks", confidence="medium")
def test_a_class_lists_the_methods_of_its_private_toolkit_bases_and_not_of_its_public_ones():
    module = types.ModuleType("pkg")

    class Helper:
        """A private base."""

        __module__ = "rdf_persistence.x"

        def help(self) -> None:
            """Help it."""

        def spin(self) -> None:
            """The base's spin."""

    class Shared:
        """A public base."""

        __module__ = "rdf_persistence.x"

        def share(self) -> None:
            """Share it."""

    class Widget(Helper, Shared):
        """A widget."""

        def spin(self) -> None:
            """Spin it."""

    module.Widget, module.Shared = Widget, Shared
    module.__all__ = ["Widget", "Shared"]

    text = reference.api_sections(module, dict.fromkeys(module.__all__, "core"))
    widget = text.split("[#api-Widget]")[1].split("[#api-Shared]")[0]

    assert "help() -> None" in widget, "a private base's method is listed"
    assert widget.count("spin(") == 1, "a name the class defines wins over the base's"
    assert widget.index("spin(") < widget.index("help("), "the class's own members come first"
    assert "share(" not in widget, "a public base's method is left to that base's entry"


def test_the_theme_is_the_second_segment_of_the_module_the_name_is_imported_from():
    source = "from pkg.persistence.services.x import f\nfrom pkg.core.domain import C as D\n"

    themes = reference.import_sites(source, {"g": "pkg.events.adapters.ports"})

    assert themes == {"f": "persistence", "D": "core", "g": "events"}, (
        "eager imports (by their bound name) and the lazy map give the theme"
    )


def test_aliases_wrapped_functions_and_fixtures_have_their_kinds_and_import_site_themes():
    import rdf_persistence
    import rdf_persistence.testkit

    themes = reference.themes(rdf_persistence)
    assert themes["AggregateValidator"] == "collaboration", "an alias takes its import site"
    assert themes["LangString"] == "core", "an eager import gives its theme"
    assert themes["Receive"] == "events", "a moved name follows the import site"
    kinds = {
        name: reference.kind(getattr(module, name))
        for module, name in (
            (rdf_persistence, "AggregateValidator"),
            (rdf_persistence, "LangString"),
            (rdf_persistence.testkit, "shared_key"),
            (rdf_persistence.testkit, "no_network"),
        )
    }
    assert kinds == {
        "AggregateValidator": "type alias",
        "LangString": "type alias",
        "shared_key": "cached function",
        "no_network": "pytest fixture",
    }, "the kinds"
    assert set(reference.themes(rdf_persistence.testkit).values()) == {"testkit"}, "testkit group"
    text = reference.api_sections(rdf_persistence) + reference.api_sections(rdf_persistence.testkit)
    assert "AggregateValidator = Callable[[" in text, "an alias shown as an assignment"
    assert "no_network(monkeypatch: MonkeyPatch) -> Iterator[None]" in text, (
        "a fixture shows the wrapped signature"
    )
    assert "collections.abc" not in text, "no module path of an alias"
    assert "typing." not in text, "no typing prefix"


@pytest.mark.spec(
    "rp-developer-checks",
    "The generated reference is fresh",
    "two runs give one text",
    confidence="medium",
)
def test_a_default_is_its_name_or_its_type_and_never_an_address():
    class Iris:
        pass

    def utc_now() -> None:
        """Now."""

    iris = Iris()

    def run(clock=utc_now, iris=iris, limit=3, name="x", rest=(), flag=None):
        """Run."""

    text = reference.signature_text("run", run)

    assert "clock=utc_now" in text, "a function default is its name"
    assert "iris=<Iris>" in text, "an object default is its type"
    assert "limit=3, name='x', rest=(), flag=None" in text, "plain defaults are their repr"
    assert "0x" not in text, "no address"


def test_a_dotted_annotation_is_cut_to_its_last_segment():
    def put(store: "a.b.Store | None") -> None:  # noqa: F821
        """Put."""

    assert reference.signature_text("put", put) == "put(store: Store | None) -> None", (
        "the dotted name is cut"
    )


def test_a_docstring_holding_a_literal_delimiter_gets_a_longer_one():
    def make() -> None:
        """Make.

        ....
        inner
        ....
        """

    module = types.ModuleType("pkg")
    module.make, module.__all__ = make, ["make"]

    text = reference.api_sections(module, {"make": "core"})

    assert "\n.....\n" in text, "a longer delimiter"
    assert text.count("\n.....\n") == 2, "the block is opened and closed once"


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
        (Field(default=True), "true"),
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


@pytest.mark.spec(
    "rp-developer-checks",
    "The generated reference is fresh",
    "a setting's default changed",
    confidence="medium",
)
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
    table = reference.options_table(reference.uml_build_parser())  # no generator import here (PD-9)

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


@pytest.mark.spec("rp-developer-checks", confidence="medium")
def test_check_fails_on_a_stale_partial_and_passes_once_written(tmp_path, monkeypatch):
    monkeypatch.setattr(reference, "ROOT", tmp_path)
    monkeypatch.setattr(reference, "llms_index", lambda root: "index\n")  # its own tests
    stale = tmp_path / "docs/modules/ROOT/partials/reference/public-api.adoc"
    stale.parent.mkdir(parents=True)
    stale.write_text("stale\n")

    assert reference.main(["--check"]) == 1, "a stale partial fails the check"
    assert reference.main([]) == 0, "writing succeeds"
    assert reference.main(["--check"]) == 0, "the written partials are fresh"


def test_render_writes_the_routes_partial_and_llms_txt_of_the_repository():
    files = reference.render()

    routes = files["docs/modules/ROOT/partials/reference/http-routes.adoc"]
    assert "|Route |Method |Does |Needs" in routes, "the routes table is written"
    assert files["llms.txt"].startswith("# "), "llms.txt is the docs' index"


@pytest.mark.spec(
    "rp-developer-checks",
    "The generated reference is fresh",
    "a route added",
    confidence="medium",
)
def test_check_names_the_routes_partial_when_a_route_is_added_to_the_served_document(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(reference, "ROOT", tmp_path)
    monkeypatch.setattr(reference, "llms_index", lambda root: "index\n")
    assert reference.main([]) == 0, "written once"
    served = json.loads(reference.OPENAPI_GOLDEN.read_text())
    served["paths"]["/libraries/{t}/rp-lookup-new"] = {
        "get": {
            "summary": "A new route",
            "description": "Needs: a token.",
            "tags": ["tenants"],
            "responses": {"200": {"description": "ok"}},
        }
    }
    document = tmp_path / "openapi.json"
    document.write_text(json.dumps(served))
    monkeypatch.setattr(reference, "OPENAPI_GOLDEN", document)

    assert reference.main(["--check"]) == 1, "the table no longer matches the document"
    assert "http-routes.adoc is stale" in capsys.readouterr().out, "the partial is named"


@pytest.mark.spec(
    "rp-developer-checks",
    "The generated reference is fresh",
    "a page added to the nav",
    confidence="medium",
)
def test_check_names_llms_txt_when_a_page_is_added_to_the_nav(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(reference, "ROOT", tmp_path)
    monkeypatch.setattr(reference, "llms_index", lambda root: "index\n")
    assert reference.main([]) == 0, "written once"
    monkeypatch.setattr(reference, "llms_index", lambda root: "index\n- a new page\n")

    assert reference.main(["--check"]) == 1, "the index no longer matches the nav"
    assert "llms.txt is stale" in capsys.readouterr().out, "llms.txt is named"
