"""Steps of the third Rule of ``generation_across_targets.feature``: ``--reset-lock`` end to end (T8).

The project is the toy library copied to ``tmp_path`` and generated once at version 1, so its lock
exists; each Given edits the copy and each When runs ``rp-generate``'s ``main``, as the command line does.
The shared steps ("the developer generates the project", "nothing is written") live in the test module
and ask ``Library.active`` which project they run.
"""

import shutil
from pathlib import Path

import pytest
from pytest_bdd import given, parsers, then, when

from rdf_persistence_generation.cli import main
from rdf_persistence_generation.generated.rp_generation import SchemaLock

from .toy_run import copy_toy, edit

LOCK = Path("migrations") / "schema.lock.json"
ACCEPTED = "rp-generate: --reset-lock: "
NEW_VERSION = "set a new `version:`"
EXIT_FAILED, EXIT_USAGE = 1, 2
RESEEDS = "reseeds = true\n"
RENAME = ("books.yaml", "slot_uri: lib:shelf\n", "slot_uri: lib:location\n")
SECOND_SCHEMA = """\
id: https://example.org/ns/n
name: n
title: Second
version: "1"
description: A second schema, with its own lock.
prefixes:
  tst: https://example.org/ns/n#
  linkml: https://w3id.org/linkml/
default_prefix: tst
default_range: string
imports:
  - linkml:types
  - rdf_persistence/model/rp_core
  - rdf_persistence/model/rp_annotations
classes:
  Thing:
    title: Thing
    description: A thing.
    mixins: [AggregateRoot, Described]
    annotations:
      rp_path: things
    attributes:
      label:
        title: Label
        description: A label.
        slot_uri: tst:label
"""
SECOND_TARGET = (
    '\n[[tool.rp-generate]]\nschema = "n.yaml"\npackage = "app.n.domain.generated"\n'
    'migrations = "mig_n"\n'
)


class Library:
    """The library project of one scenario, and what its last run printed."""

    def __init__(self, folder: Path, capsys: pytest.CaptureFixture[str]) -> None:
        self.folder, self.capsys = folder, capsys
        self.active = False
        self.code: int | None = None
        self.out = self.err = ""
        self.before: dict[str, bytes] = {}

    @property
    def lock(self) -> Path:
        return self.folder / LOCK

    def edit(self, file: str, old: str, new: str) -> None:
        edit(self.folder / file, old, new)

    def files(self) -> dict[str, bytes]:
        return {
            str(p.relative_to(self.folder)): p.read_bytes()
            for p in sorted(self.folder.rglob("*"))
            if p.is_file() and ".rp-generate-" not in str(p)
        }

    def run(self, *flags: str) -> None:
        self.before = self.files()
        self.capsys.readouterr()
        self.code = main(["--project", str(self.folder / "pyproject.toml"), *flags])
        captured = self.capsys.readouterr()
        self.out, self.err = captured.out, captured.err

    def recorded(self) -> list[str] | None:
        return SchemaLock.model_validate_json(self.lock.read_text("utf-8")).reset_changes


@pytest.fixture(scope="session")
def bootstrapped_library(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The toy generated once per session at version 1, its lock written; never changed."""
    folder = tmp_path_factory.mktemp("library_template") / "library"
    copy_toy(folder)
    (folder / LOCK).unlink(missing_ok=True)
    assert main(["--project", str(folder / "pyproject.toml")]) == 0, "the library must generate"
    return folder


@pytest.fixture
def library(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Library:
    """Idle until a Given activates it, so the other Rules pay nothing for the template."""
    return Library(tmp_path / "library", capsys)


# --- Given ----------------------------------------------------------------------------------------------


@given('the library schema at version "1" with its lock')
def _library_with_lock(library: Library, bootstrapped_library: Path) -> None:
    shutil.copytree(bootstrapped_library, library.folder)
    library.active = True
    assert library.lock.is_file(), "the library has its lock"


@given("the project declares that the library's deployments are re-seeded")
def _declares_reseeds(library: Library) -> None:
    library.edit(
        "pyproject.toml", 'migrations = "migrations"\n', 'migrations = "migrations"\n' + RESEEDS
    )


@given('the slot "shelf" of the book is renamed "location" at version "1"')
def _renamed(library: Library) -> None:
    library.edit(*RENAME)


@given("the developer generated the project, resetting the lock")
def _generated_with_reset(library: Library) -> None:
    library.run("--reset-lock")
    assert library.code == 0, f"the reset must succeed: {library.err}"
    library.before = library.files()


@given("the migrations folder holds a migration")
def _holds_migration(library: Library) -> None:
    (library.folder / "migrations" / "0__1.yaml").write_text(
        "schema_id: https://example.org/ns/library\nfrom_version: '0'\nto_version: '1'\nsteps: []\n",
        encoding="utf-8",
    )


@given(parsers.parse('the schema\'s version is raised to "{version}"'))
def _version_raised(library: Library, version: str) -> None:
    library.edit("library.yaml", 'version: "1"', f'version: "{version}"')


@given("the project no longer declares that the library's deployments are re-seeded")
def _undeclares_reseeds(library: Library) -> None:
    library.edit("pyproject.toml", RESEEDS, "")


@given("a second schema with its own lock, not declared as re-seeded, with a slot renamed")
def _second_schema(library: Library) -> None:
    (library.folder / "n.yaml").write_text(SECOND_SCHEMA, encoding="utf-8")
    pyproject = library.folder / "pyproject.toml"
    pyproject.write_text(pyproject.read_text("utf-8") + SECOND_TARGET, encoding="utf-8")
    library.edit(RENAME[0], RENAME[2], RENAME[1])  # the library's rename waits: its lock is current
    library.run()
    assert library.code == 0, f"the second schema must bootstrap: {library.err}"
    library.edit(*RENAME)
    library.edit("n.yaml", "slot_uri: tst:label", "slot_uri: tst:name")


# --- When -----------------------------------------------------------------------------------------------


@when("the developer generates the project, resetting the lock")
def _generates_with_reset(library: Library) -> None:
    library.run("--reset-lock")


@when("the developer generates the project again")
def _generates_again(library: Library) -> None:
    library.run()


@when("the developer checks the project, resetting the lock")
def _checks_with_reset(library: Library) -> None:
    library.run("--check", "--reset-lock")


# --- Then -----------------------------------------------------------------------------------------------


@then("generation stops and asks for a new version")
def _asks_for_version(library: Library) -> None:
    assert library.code == EXIT_FAILED, f"generation must exit {EXIT_FAILED}: {library.err}"
    assert NEW_VERSION in library.err, f"the fix is not named: {library.err}"


@then("generation succeeds and lists each accepted change")
def _lists_changes(library: Library) -> None:
    assert library.code == 0, f"generation must succeed: {library.err}"
    lines = [line for line in library.out.splitlines() if line.startswith(ACCEPTED)]
    assert lines, f"no accepted change is listed: {library.out}"
    assert all(": accepted at version 1: " in line for line in lines), "each line names the version"
    assert all("library.yaml" in line for line in lines), "each line names the schema file"
    recorded = library.recorded() or []
    for change in recorded:
        assert any(line.endswith(change) for line in lines), f"{change!r} is not listed"


@then('the lock at version "1" records the accepted changes')
def _lock_records(library: Library) -> None:
    lock = SchemaLock.model_validate_json(library.lock.read_text("utf-8"))
    assert str(lock.schema_version) == "1", "the lock stays at version 1"
    assert lock.reset_changes, "the accepted changes are recorded in the lock"


@then("the lock is unchanged")
def _lock_unchanged(library: Library) -> None:
    assert library.code == 0, f"the plain run must succeed: {library.err}"
    assert library.files()[str(LOCK)] == library.before[str(LOCK)], "the lock changed"
    assert library.recorded(), "the record is kept"


@then("generation stops, naming the migrations folder")
def _names_folder(library: Library) -> None:
    assert library.code == EXIT_FAILED, f"generation must exit {EXIT_FAILED}: {library.err}"
    assert "migrations holds migrations, so this target keeps its data" in library.err, (
        f"the folder is not named: {library.err}"
    )


@then(parsers.parse('generation stops, naming the versions "{old}" and "{new}"'))
def _names_versions(library: Library, old: str, new: str) -> None:
    assert library.code == EXIT_FAILED, f"generation must exit {EXIT_FAILED}: {library.err}"
    assert f"the version changed from {old} to {new}" in library.err, f"not named: {library.err}"


@then("the command stops as unusable, naming the missing declaration")
def _names_declaration(library: Library) -> None:
    assert library.code == EXIT_USAGE, f"the command must exit {EXIT_USAGE}: {library.err}"
    assert "needs reseeds = true on a target with migrations" in library.err, library.err


@then("generation stops, asking the second schema for a new version")
def _asks_second(library: Library) -> None:
    assert library.code == EXIT_FAILED, f"generation must exit {EXIT_FAILED}: {library.err}"
    assert NEW_VERSION in library.err, f"the fix is not named: {library.err}"
    assert "n.yaml" in library.err, f"the second schema is not named: {library.err}"
    assert "library.yaml" not in library.err, (
        f"the library, which re-seeds, is refused: {library.err}"
    )
    assert ACCEPTED in library.out, f"the library's change is not accepted: {library.out}"


@then("the command stops as unusable")
def _unusable(library: Library) -> None:
    assert library.code == EXIT_USAGE, f"the command must exit {EXIT_USAGE}: {library.err}"
    assert "cannot run with --check" in library.err, library.err


def nothing_written(library: Library) -> None:
    assert library.files() == library.before, "a refused run changes nothing"
