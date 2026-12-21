"""The [tool.rp-generate] configuration (PD-18) becomes GenerationTarget models."""

import json
from pathlib import Path

import pytest

from rdf_persistence_generation import config
from rdf_persistence_generation.cli import build_parser
from rdf_persistence_generation.config import cli_flags, read_targets
from rdf_persistence_generation.exceptions import ConfigError
from rdf_persistence_generation.generated.rp_generation import GenerationTarget

from .golden import TOY

pytestmark = pytest.mark.spec("rp-generation", confidence="medium")

SINGLE = """
[tool.rp-generate]
schema = "m.yaml"
package = "app.domain.generated"
typescript = "web"
"""

SEVERAL = """
[[tool.rp-generate]]
schema = "a.yaml"
package = "app.a.domain.generated"

[[tool.rp-generate]]
schema = "b.yaml"
package = "app.b.domain.generated"
python = "out/b"
"""


def read(tmp_path: Path, toml: str | None, *flags: str) -> list[GenerationTarget]:
    project = tmp_path / "pyproject.toml"
    if toml is not None:
        project.write_text(toml, encoding="utf-8")
    return read_targets(project, build_parser().parse_args(flags))


@pytest.mark.spec("rp-generation", "Each artefact goes to its declared place", confidence="medium")
def test_a_table_is_one_target(tmp_path: Path) -> None:
    (target,) = read(tmp_path, SINGLE)
    assert target == GenerationTarget(
        schema_file="m.yaml", package="app.domain.generated", typescript="web"
    ), "the table did not become one target"


@pytest.mark.spec("rp-generation", "Each artefact goes to its declared place", confidence="medium")
def test_an_array_of_tables_is_one_target_per_entry(tmp_path: Path) -> None:
    targets = read(tmp_path, SEVERAL)
    assert [t.package for t in targets] == [
        "app.a.domain.generated",
        "app.b.domain.generated",
    ], "entries lost or reordered"
    assert targets[1].python == "out/b", "a key of the second entry was lost"


@pytest.mark.spec("rp-generation", "Each artefact goes to its declared place")
def test_a_flag_overrides_the_only_entry(tmp_path: Path) -> None:
    (target,) = read(tmp_path, SINGLE, "--package", "other.pkg", "--diagrams-out", "docs")
    assert (target.package, target.diagrams) == ("other.pkg", "docs"), "flags did not apply"
    assert (target.schema_file, target.typescript) == ("m.yaml", "web"), (
        "flags clobbered other keys"
    )


@pytest.mark.spec("rp-generation", "Each artefact goes to its declared place", confidence="medium")
def test_flags_alone_make_a_target_when_there_is_no_table(tmp_path: Path) -> None:
    (target,) = read(tmp_path, None, "--schema", "m.yaml", "--package", "p.domain.generated")
    assert target == GenerationTarget(schema_file="m.yaml", package="p.domain.generated"), (
        "flags did not make a target"
    )


@pytest.mark.parametrize(
    "flag",
    [flag.option for flag in cli_flags()][:2],  # Class: every flag takes the same path
)
def test_a_flag_with_several_entries_is_an_error_naming_it(tmp_path: Path, flag: str) -> None:
    with pytest.raises(ConfigError, match=flag):
        read(tmp_path, SEVERAL, flag, "x")


@pytest.mark.parametrize(
    ("toml", "flags", "message"),
    [
        (None, (), "no \\[tool.rp-generate\\]"),
        ("[tool.other]\nx = 1\n", (), "no \\[tool.rp-generate\\]"),
        ('[tool.rp-generate]\npackage = "p.domain.generated"\n', (), "schema"),
        ('[tool.rp-generate]\nschema = "m.yaml"\n', (), "package"),
        (
            '[tool.rp-generate]\nschema = "m.yaml"\npackage = "p.domain.generated"\ncolour = "red"\n',
            (),
            "colour",
        ),
    ],
    ids=["no-file", "no-table", "no-schema", "no-package", "unknown-key"],
)
def test_a_bad_configuration_is_an_error_naming_the_problem(
    tmp_path: Path, toml: str | None, flags: tuple[str, ...], message: str
) -> None:
    with pytest.raises(ConfigError, match=message):
        read(tmp_path, toml, *flags)


def test_the_components_are_written_unless_an_entry_switches_them_off(tmp_path: Path) -> None:
    (default,) = read(tmp_path, SINGLE)
    (quiet,) = read(tmp_path, SINGLE + "openapi = false\n")
    assert (default.openapi, quiet.openapi) == (True, False), "on by default, off by the entry"


@pytest.mark.spec("rp-generation", "Stale or edited generated output is detected")
def test_the_regenerate_command_is_read_from_its_toml_key(tmp_path: Path) -> None:
    (named,) = read(tmp_path, SINGLE + 'regenerate-command = "make generate-models"\n')
    (unnamed,) = read(tmp_path, SINGLE)
    assert named.regenerate_command == "make generate-models", "the key was not read"
    assert unnamed.regenerate_command is None, "an absent key leaves the command unset"


def test_a_regenerate_command_that_is_not_a_string_is_an_error_naming_the_toml_key(
    tmp_path: Path,
) -> None:
    with pytest.raises(ConfigError, match="regenerate-command"):
        read(tmp_path, SINGLE + "regenerate-command = 3\n")


@pytest.mark.spec(
    "rp-generation",
    "A target's kind is derived from its modules",
    "an entry that still declares its kind",
)
@pytest.mark.parametrize("literal", ['"domain"', '"technical"', '"access"', "1", "[]"])
def test_an_entry_that_declares_a_kind_is_refused_naming_the_key(
    tmp_path: Path, literal: str
) -> None:
    """TC-01c: the kind is derived, so the key is an unknown one, whatever its value."""
    with pytest.raises(ConfigError, match=r"invalid entry: kind: Extra inputs are not permitted"):
        read(tmp_path, SINGLE + f"kind = {literal}\n")


@pytest.mark.spec(
    "rp-generation", "A target's kind is derived from its modules", confidence="medium"
)
def test_a_kind_spelt_target_kind_is_refused_naming_the_key(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="target_kind"):
        read(tmp_path, SINGLE + 'target_kind = "technical"\n')


@pytest.mark.spec(
    "rp-generation", "A target's kind is derived from its modules", "a target without a kind"
)
def test_the_toy_librarys_table_declares_no_kind() -> None:
    """Spec "a target without a kind": the table is read, and the model has no kind to hold."""
    targets = read_targets(TOY / "pyproject.toml")
    assert "target_kind" not in GenerationTarget.model_fields, "the model still holds a kind"
    assert targets, "the toy declares no target"
    assert not any(hasattr(t, "target_kind") for t in targets), "a target still holds a kind"


@pytest.mark.spec(
    "rp-schema-migrations", "A project that re-seeds may reset the lock at an unchanged version"
)
def test_reseeds_is_read_from_its_toml_key_and_is_no_flag(tmp_path: Path) -> None:
    (declared,) = read(tmp_path, SINGLE + "reseeds = true\n")
    (silent,) = read(tmp_path, SINGLE)
    assert declared.reseeds is True, "reseeds = true was not read"
    assert silent.reseeds is None, "an absent key leaves reseeds unset"
    assert "reseeds" not in {f.field for f in cli_flags()}, "reseeds became an rp-generate flag"


def test_the_regenerate_command_is_not_a_flag() -> None:
    assert "regenerate_command" not in {f.field for f in cli_flags()}, (
        "it became an rp-generate flag"
    )


def test_a_regenerate_command_spelt_with_an_underscore_is_refused_naming_the_key(
    tmp_path: Path,
) -> None:
    with pytest.raises(ConfigError, match="regenerate_command"):
        read(tmp_path, SINGLE + 'regenerate_command = "make generate-models"\n')


def test_a_schema_file_spelt_with_an_underscore_is_refused_naming_the_key(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="schema_file"):
        read(tmp_path, SINGLE.replace('schema = "m.yaml"', 'schema_file = "m.yaml"'))


# "   " stands for blank ("" and "   " are one class; "   " also guards the whitespace in the pattern)
@pytest.mark.parametrize("command", ["   ", "make a\nmake b", "make `x`"])
def test_a_regenerate_command_that_is_blank_multiline_or_backticked_is_refused(
    tmp_path: Path, command: str
) -> None:
    with pytest.raises(ConfigError, match="regenerate-command"):
        read(tmp_path, SINGLE + f"regenerate-command = {json.dumps(command)}\n")


@pytest.mark.spec("rp-generation", "Stale or edited generated output is detected")
def test_make_generate_models_is_an_accepted_regenerate_command(tmp_path: Path) -> None:
    (target,) = read(tmp_path, SINGLE + 'regenerate-command = "make generate-models"\n')
    assert target.regenerate_command == "make generate-models", "a plain command was refused"


def test_the_regenerate_command_flag_is_refused_by_the_parser(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exit_info:
        build_parser().parse_args(["--regenerate-command", "make x"])
    assert exit_info.value.code == 2, "the parser accepted --regenerate-command"
    assert "--regenerate-command" in capsys.readouterr().err, "the flag is not named"


@pytest.mark.spec("rp-generation", "Stale or edited generated output is detected")
def test_each_row_of_several_entries_keeps_its_own_regenerate_command(tmp_path: Path) -> None:
    first, second = read(
        tmp_path,
        SEVERAL.replace(
            'package = "app.a.domain.generated"',
            'package = "app.a.domain.generated"\nregenerate-command = "x"',
        ),
    )
    assert (first.regenerate_command, second.regenerate_command) == ("x", None), "rows mixed up"


@pytest.mark.spec(
    "rp-generation", "A target's kind is derived from its modules", confidence="medium"
)
def test_a_row_with_the_aliased_keys_sets_the_fields(tmp_path: Path) -> None:
    """TC-45: `regenerate-command` is the model's own alias; `schema` too (D-52)."""
    (target,) = read(tmp_path, SINGLE + 'regenerate-command = "make g"\n')
    assert (target.schema_file, target.regenerate_command) == ("m.yaml", "make g"), (
        "an aliased key did not set its field"
    )
    assert GenerationTarget.model_fields["regenerate_command"].alias == "regenerate-command", (
        "the alias is not declared in the schema (PD-10)"
    )


@pytest.mark.spec(
    "rp-generation", "A target's kind is derived from its modules", confidence="medium"
)
def test_schema_is_an_alias_and_kind_is_none_not_entries_of_a_key_map() -> None:
    """TC-45: `schema` is the alias of `schema_file` (D-52), not a key map; `kind` is no key at all (TC-01c)."""
    aliases = {name: field.alias for name, field in GenerationTarget.model_fields.items()}
    assert aliases["schema_file"] == "schema", "no such alias"
    assert "kind" not in aliases.values(), "a key `kind` is still an alias of a field"
    assert not hasattr(config, "FIELD_OF_TOML_KEY"), "the key map outlived the aliases"


@pytest.mark.spec(
    "rp-generation", "A target's kind is derived from its modules", confidence="medium"
)
def test_a_row_naming_a_field_whose_alias_differs_is_refused_with_todays_text(
    tmp_path: Path,
) -> None:
    """TC-46: `schema_file` is refused before validation, as an extra input."""
    with pytest.raises(ConfigError) as refused:
        read(tmp_path, SINGLE.replace('schema = "m.yaml"', 'schema_file = "a.yaml"'))
    assert "invalid entry: schema_file: Extra inputs are not permitted" in str(refused.value), (
        "the refusal changed its text"
    )


@pytest.mark.spec(
    "rp-generation", "A target's kind is derived from its modules", confidence="medium"
)
def test_a_bad_regenerate_command_names_the_alias_not_the_field(tmp_path: Path) -> None:
    """TC-47: the message names the TOML key `regenerate-command`."""
    with pytest.raises(ConfigError) as refused:
        read(tmp_path, SINGLE + "regenerate-command = 3\n")
    problem = str(refused.value).split("invalid entry:")[1]
    assert "regenerate-command:" in problem, "the alias is not named"
    assert "regenerate_command" not in problem, "the field name leaked into the message"


def _entries(*entries: tuple[str, str | None, bool]) -> str:
    """A table of entries: (schema, typescript folder or None, owns the toolkit's TypeScript)."""
    return "".join(
        f'\n[[tool.rp-generate]]\nschema = "{schema}"\npackage = "app.{schema[0]}.generated"\n'
        + (f'typescript = "{folder}"\n' if folder else "")
        + ("toolkit-typescript = true\n" if owns else "")
        for schema, folder, owns in entries
    )


# PD-2: the cross-entry check; (table, the words the refusal holds, or None when the table is valid).
TOOLKIT_OWNER_CASES = [
    pytest.param(
        _entries(("a.yaml", None, True)),
        ["a.yaml: toolkit-typescript needs typescript on the same [[tool.rp-generate]] entry"],
        id="key-without-typescript",
    ),
    pytest.param(
        _entries(("a.yaml", "web/a", False), ("b.yaml", "web/b", False)),
        ["a.yaml, b.yaml write TypeScript in", "set toolkit-typescript = true on the one"],
        id="two-typescript-entries-no-owner",
    ),
    pytest.param(
        _entries(("a.yaml", "web/a", True), ("b.yaml", "web/b", True)),
        ["toolkit-typescript is set on a.yaml, b.yaml in", "set it on one"],
        id="two-owners",
    ),
    pytest.param(
        _entries(("a.yaml", "web/a", True), ("b.yaml", "web/a", False)),
        ["a.yaml, b.yaml write TypeScript into the same folder web/a in", "give each its own"],
        id="same-folder",
    ),
    pytest.param(
        _entries(("a.yaml", "web/a", True), ("b.yaml", "web/./a", False)),
        ["invalid entry: typescript:", "web/./a"],
        id="dotted-spelling-of-a-folder-is-refused-by-the-model-first",
    ),
    pytest.param(_entries(("a.yaml", "web/a", False)), None, id="one-typescript-entry-no-key"),
    pytest.param(_entries(("a.yaml", "web/a", True)), None, id="one-typescript-entry-with-key"),
    pytest.param(
        _entries(("a.yaml", "web/a", True), ("b.yaml", "web/b", False), ("c.yaml", None, False)),
        None,
        id="one-owner-among-several",
    ),
]


@pytest.mark.spec("rp-generation", "The toolkit's TypeScript has one owner in a project")
@pytest.mark.parametrize(("toml", "words"), TOOLKIT_OWNER_CASES)
def test_the_toolkit_owner_of_the_typescript_entries_is_checked_across_entries(
    tmp_path: Path, toml: str, words: list[str] | None
) -> None:
    if words is None:
        assert read(tmp_path, toml), "a valid table was not read"
        return
    with pytest.raises(ConfigError) as refused:
        read(tmp_path, toml)
    message = str(refused.value)
    for word in words:
        assert word in message, f"the refusal lacks {word!r}: {message}"
    assert str(tmp_path / "pyproject.toml") in message, "the refusal does not name the project file"


def _packaged(*entries: tuple[str, str]) -> str:
    """A table of entries: (schema, package)."""
    return "".join(
        f'\n[[tool.rp-generate]]\nschema = "{schema}"\npackage = "{package}"\n'
        for schema, package in entries
    )


SHARED_PACKAGE_CASES = [
    pytest.param(
        _packaged(("a.yaml", "app.a.generated"), ("b.yaml", "app.b.generated")),
        None,
        id="different-packages",
    ),
    pytest.param(
        _packaged(("a.yaml", "app.shared.generated"), ("b.yaml", "app.shared.generated")),
        ["app.shared.generated", "a.yaml", "b.yaml"],
        id="same-package",
    ),
]


@pytest.mark.spec("rp-generation", "The toolkit's TypeScript has one owner in a project")
@pytest.mark.parametrize(("toml", "words"), SHARED_PACKAGE_CASES)
def test_two_entries_naming_one_package_are_refused_before_any_step(
    tmp_path: Path, toml: str, words: list[str] | None
) -> None:
    """#760: both would write the one package's rp-manifest.json."""
    if words is None:
        assert len(read(tmp_path, toml)) == 2, "a valid table was not read"
        return
    with pytest.raises(ConfigError) as refused:
        read(tmp_path, toml)
    message = str(refused.value)
    for word in words:
        assert word in message, f"the refusal lacks {word!r}: {message}"
    assert str(tmp_path / "pyproject.toml") in message, "the refusal does not name the project file"


def _client_entries(*entries: tuple[str, str | None, bool, bool]) -> str:
    """Entries: (schema, typescript folder or None, owns the toolkit's TypeScript, has the key)."""
    return "".join(
        _entries((schema, folder, owns)) + ("typescript-client = true\n" if client else "")
        for schema, folder, owns, client in entries
    )


# typed-ts-client D-2: (table, the words the refusal holds or None when valid, the entries that read True).
CLIENT_KEY_CASES = [
    pytest.param(
        _client_entries(("a.yaml", "web/a", False, True)), None, ["a.yaml"], id="TC-1.1-1-one-entry"
    ),
    pytest.param(
        _client_entries(("a.yaml", None, False, True)),
        ["a.yaml: typescript-client needs typescript on the same [[tool.rp-generate]] entry in"],
        [],
        id="TC-1.1-2-no-typescript",
    ),
    pytest.param(
        _client_entries(("a.yaml", "web/a", True, False), ("b.yaml", "web/b", False, True)),
        [
            "b.yaml: typescript-client goes on the entry with toolkit-typescript = true in",
            "whose folder holds rp_service.ts",
        ],
        [],
        id="TC-1.1-3-key-off-the-owner",
    ),
    pytest.param(
        _client_entries(("a.yaml", "web/a", True, True), ("b.yaml", "web/b", False, False)),
        None,
        ["a.yaml"],
        id="TC-1.1-4-key-on-the-owner",
    ),
    pytest.param(
        _client_entries(
            ("a.yaml", "web/a", True, True),
            ("b.yaml", "web/b", False, True),
            ("c.yaml", "web/c", False, False),
        ),
        ["typescript-client is set on a.yaml, b.yaml in", "set it on one"],
        [],
        id="TC-1.1-5-key-on-two",
    ),
    pytest.param(
        _client_entries(("a.yaml", "web/a", True, False), ("b.yaml", "web/b", False, False)),
        None,
        [],
        id="TC-1.1-6-no-key",
    ),
]


@pytest.mark.spec(
    "rp-generation", "A TypeScript target may hold the client runtime", "the key on the wrong entry"
)
@pytest.mark.parametrize(("toml", "words", "keyed"), CLIENT_KEY_CASES)
def test_the_client_key_is_checked_across_entries(
    tmp_path: Path, toml: str, words: list[str] | None, keyed: list[str]
) -> None:
    if words is not None:
        with pytest.raises(ConfigError) as refused:
            read(tmp_path, toml)
        message = str(refused.value)
        for word in words:
            assert word in message, f"the refusal lacks {word!r}: {message}"
        assert str(tmp_path / "pyproject.toml") in message, "the refusal does not name the project"
        return
    targets = read(tmp_path, toml)
    assert [t.schema_file for t in targets if t.typescript_client] == keyed, (
        "the key read on the wrong entries"
    )


FOLDER = "web/src/adapters/api/generated"
ONE_WRITER = (
    '[[tool.rp-generate]]\nschema = "a.yaml"\npackage = "app.a.generated"\ntypescript = "web/a"\n'
)
TWO_WRITERS = _entries(("a.yaml", "web/a", True), ("b.yaml", "web/b", False))


@pytest.mark.spec(
    "rp-generation",
    "A TypeScript target may hold the client runtime",
    "the runtime in a folder of its own",
)
def test_the_client_key_reads_a_folder_path(tmp_path: Path) -> None:
    """TC-1.1a: the key is `true` or a folder, read as given."""
    [target] = read(tmp_path, ONE_WRITER + f'typescript-client = "{FOLDER}"\n')
    assert target.typescript_client == FOLDER, "the folder was not read as that string"


@pytest.mark.spec(
    "rp-generation",
    "A TypeScript target may hold the client runtime",
    "a folder that is not a relative path",
)
@pytest.mark.parametrize("folder", ["/abs/folder", "../outside", "", "a\\\\b"])
def test_a_client_folder_that_is_not_a_relative_path_is_refused(
    tmp_path: Path, folder: str
) -> None:
    """TC-1.1c, and TC-1.1f for the empty string beside `react-layer`."""
    with pytest.raises(ConfigError) as refused:
        read(tmp_path, ONE_WRITER + f'typescript-client = "{folder}"\nreact-layer = true\n')
    message = str(refused.value)
    assert "a.yaml" in message, f"the refusal does not name the entry: {message}"
    assert "typescript-client" in message, f"the refusal does not name the key: {message}"
    assert "react-layer" not in message, f"the react-layer refusal came first: {message}"


@pytest.mark.spec(
    "rp-generation", "A TypeScript target may hold the client runtime", "the key on the wrong entry"
)
def test_a_client_folder_off_the_owner_gets_the_owner_refusal(tmp_path: Path) -> None:
    """TC-1.1d."""
    with pytest.raises(ConfigError, match="toolkit-typescript"):
        read(tmp_path, TWO_WRITERS + f'typescript-client = "{FOLDER}"\n')


@pytest.mark.spec(
    "rp-generation",
    "A TypeScript target may hold the client runtime",
    "the runtime in a folder of its own",
)
def test_the_react_layer_rides_on_a_client_folder(tmp_path: Path) -> None:
    """TC-1.1e."""
    [target] = read(tmp_path, ONE_WRITER + f'typescript-client = "{FOLDER}"\nreact-layer = true\n')
    assert target.react_layer, "react-layer was not read"


# What read_targets gave before the key existed: each target's non-default fields.
BEFORE_THE_KEY = {
    "tests/fixtures/library/pyproject.toml": [
        {
            "schema_file": "library.yaml",
            "package": "tests.fixtures.library.domain.generated",
            "python": "domain/generated",
            "typescript": "web/src/domain/generated",
            "toolkit_typescript": True,
            "typescript_client": True,  # typed-ts-client G-10: task 1.4a set the key on the toy
            "react_layer": True,  # react-layer D-2: the toy opts in to the React layer
            "diagrams": "domain/generated/diagrams",
            "docs": "domain/generated/docs",
            "migrations": "migrations",
        },
        {
            "schema_file": "values/loan_checks.yaml",
            "package": "tests.fixtures.library.domain.generated.values",
            "python": "domain/generated/values",
            "typescript": "web/src/domain/generated/values",
            "openapi": False,
        },
        {
            "schema_file": "services/loan_checks_response.yaml",
            "package": "tests.fixtures.library.services.generated",
            "python": "services/generated",
            "typescript": "web/src/services/generated",
            "openapi": False,
        },
    ],
    "examples/toy-library/pyproject.toml": [
        {
            "schema_file": "models/library.yaml",
            "package": "library.domain.generated",
            "migrations": "migrations",
        },
    ],
    "examples/first-api/pyproject.toml": [
        {
            "schema_file": "models/library.yaml",
            "package": "library.domain.generated",
            "typescript": "web/src/generated",
            "toolkit_typescript": True,
            "typescript_client": True,  # docs-client-side D-4: the first React page uses the typed client
            "react_layer": True,  # #1020: the first React tutorial ends on the layer
            "migrations": "migrations",
        },
    ],
}


@pytest.mark.spec(
    "rp-generation", "A TypeScript target may hold the client runtime", "no key, no change"
)
@pytest.mark.parametrize("project", list(BEFORE_THE_KEY))
def test_a_project_without_the_key_reads_as_before(project: str) -> None:
    """TC-1.1-7 (DD-5): the toy's and the examples' targets are unchanged; the key is False."""
    targets = read_targets(Path(__file__).parents[3] / project)
    dumps = [t.model_dump(exclude_defaults=True, by_alias=False) for t in targets]
    assert dumps == BEFORE_THE_KEY[project], "a target differs from what was read before the key"
    keyed = ["typescript_client" in row for row in BEFORE_THE_KEY[project]]
    assert [t.typescript_client for t in targets] == keyed, "the key is set where none sets it"


@pytest.mark.spec("rp-generation", "Each artefact goes to its declared place", "the docs flag")
def test_t13_docs_out_sets_the_docs_folder_of_the_only_entry(tmp_path: Path) -> None:
    (target,) = read(tmp_path, SINGLE, "--docs-out", "pages")
    assert target.docs == "pages", "the flag did not set docs"
    assert (target.schema_file, target.typescript) == ("m.yaml", "web"), "other keys kept"


@pytest.mark.spec(
    "rp-generation",
    "Each artefact goes to its declared place",
    "the reference fragments from the table",
    confidence="medium",
    part=True,
)
def test_t13_docs_is_read_from_its_toml_key(tmp_path: Path) -> None:
    toml = '[tool.rp-generate]\nschema = "m.yaml"\npackage = "p.domain.generated"\ndocs = "pages"\n'
    (target,) = read(tmp_path, toml)
    assert target.docs == "pages", "the docs key was not read"


@pytest.mark.spec("rp-generation", "Each artefact goes to its declared place", confidence="medium")
def test_t13_docs_out_with_several_entries_is_an_error_naming_the_flag(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="--docs-out"):
        read(tmp_path, SEVERAL, "--docs-out", "pages")
