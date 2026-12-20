"""What ``rp-generate`` does with the schema lock and the migration files (PD-3, PD-4)."""

import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from rdf_persistence.migrations.services.migrations import load_migration
from rdf_persistence_generation.cli import main
from rdf_persistence_generation.generated.rp_generation import SchemaLock
from rdf_persistence_generation.lock_step import _reset_record, _write_draft
from rdf_persistence_generation.manifest import MANIFEST_NAME
from tests.toy_copy import toy_ignore

from .golden import SCHEMA, TOY, Breaker
from .lock_helpers import (
    BOOK_SLOTS,
    DROP_SHELF,
    ISBN_REQUIRED,
    NEW_PATH,
    Edits,
)

pytestmark = pytest.mark.spec(
    "rp-schema-migrations",
    "A schema change that stored data must follow needs a new version and a migration",
)

LOCK_NAME = "schema.lock.json"
MESSAGE_ROOM = 1500  # the whole output of a run, with the error text cut
VERSION_2 = (("library.yaml", 'version: "1"', 'version: "2"'),)
FAILED = 1
ADD_SUBTITLE: Edits = (
    ("books.yaml", BOOK_SLOTS, BOOK_SLOTS.replace("written_by]", "written_by, subtitle]")),
    (
        "books.yaml",
        "slots:\n  isbn:",
        "slots:\n  subtitle:\n    title: Subtitle\n    description: The subtitle of a book.\n"
        "    slot_uri: lib:subtitle\n    range: string\n  isbn:",
    ),
)


class Toy:
    """The toy copy, run through the real command."""

    def __init__(
        self, folder: Path, break_toy: Breaker, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self.folder, self._break, self._capsys = folder, break_toy, capsys

    @property
    def migrations(self) -> Path:
        return self.folder / "migrations"

    @property
    def lock(self) -> Path:
        return self.migrations / LOCK_NAME

    def edit(self, edits: Edits) -> None:
        for edit in edits:
            self._break(*edit)

    def run(self, *flags: str) -> tuple[int, str]:
        """Run ``rp-generate``; return the exit code and everything it printed."""
        self._capsys.readouterr()
        code = main(["--project", str(self.folder / "pyproject.toml"), *flags])
        out = self._capsys.readouterr()
        return code, out.out + out.err

    def passes(self, *flags: str) -> str:
        """Run ``rp-generate``, assert it exits 0, and return what it printed."""
        code, printed = self.run(*flags)
        assert code == 0, f"rp-generate {flags} failed: {printed}"
        return printed

    def locked_version(self) -> str:
        return str(SchemaLock.model_validate_json(self.lock.read_text("utf-8")).schema_version)

    def files(self) -> dict[str, bytes]:
        """Every file of the copy, by path, to compare before and after a run."""
        return {
            str(p.relative_to(self.folder)): p.read_bytes()
            for p in sorted(self.folder.rglob("*"))
            if p.is_file() and ".rp-generate-" not in str(p)
        }


@pytest.fixture
def toy(toy_copy: Path, break_toy: Breaker, capsys: pytest.CaptureFixture[str]) -> Toy:
    """The toy with no lock: the fixture ships one, and a test that bootstraps starts without it."""
    (toy_copy / "migrations" / LOCK_NAME).unlink(missing_ok=True)
    return Toy(toy_copy, break_toy, capsys)


@pytest.fixture(scope="session")
def bootstrapped_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The toy generated once per session at version 1, with its lock written; never changed."""
    folder = tmp_path_factory.mktemp("bootstrapped") / "library"
    shutil.copytree(TOY, folder, ignore=toy_ignore("__pycache__", "generated"))
    (folder / "migrations" / LOCK_NAME).unlink(missing_ok=True)
    assert main(["--project", str(folder / "pyproject.toml")]) == 0, "the toy must generate"
    return folder


@pytest.fixture
def bootstrapped(toy: Toy, bootstrapped_template: Path) -> Toy:
    """The toy generated once at version 1: its lock is written (a copy of the session template)."""
    shutil.copytree(bootstrapped_template, toy.folder, dirs_exist_ok=True)
    return toy


def drafts(toy: Toy) -> list[str]:
    return sorted(p.name for p in toy.migrations.glob("*.yaml"))


# ---- bootstrap, the manifest and the freshness check (TC-12, TC-14) ------------------------------


@pytest.mark.spec(
    "rp-schema-migrations", "A project that re-seeds may reset the lock at an unchanged version"
)
def test_a_lock_written_before_the_reset_record_still_loads_without_one() -> None:
    lock = SchemaLock.model_validate_json(
        '{"schema_id": "https://example.org/ns/app", "schema_version": "1"}'
    )
    assert lock.reset_changes is None, "an existing lock has no reset record"


@pytest.mark.spec(
    "rp-schema-migrations",
    "A schema change that stored data must follow needs a new version and a migration",
    confidence="medium",
)
def test_the_first_run_writes_the_lock_and_no_migration(bootstrapped: Toy) -> None:
    assert bootstrapped.locked_version() == "1", "the lock records the schema's version"
    assert drafts(bootstrapped) == [], "no lock yet is a bootstrap: no migration"


# the hosted runner ran these more than 4 x slower than locally (safe-defaults-and-green-nightly D-16)
@pytest.mark.spec("rp-generation", "Generated output is reproducible", confidence="medium")
@pytest.mark.slow
@pytest.mark.timeout(600)
def test_the_lock_is_a_manifest_output_and_a_second_run_changes_nothing(bootstrapped: Toy) -> None:
    manifest = (bootstrapped.folder / "domain" / "generated" / MANIFEST_NAME).read_text("utf-8")
    assert "migrations/schema.lock.json" in manifest, "the lock is listed like a generated file"
    before = bootstrapped.files()
    bootstrapped.passes()
    assert bootstrapped.files() == before, "a second run writes the same bytes and removes nothing"


@pytest.mark.spec("rp-generation", "Stale or edited generated output is detected")
def test_a_hand_edited_lock_is_reported_stale(bootstrapped: Toy) -> None:
    """TC-12"""
    text = bootstrapped.lock.read_text("utf-8")
    bootstrapped.lock.write_text(text.replace('"1"', '"9"', 1), encoding="utf-8")
    code, printed = bootstrapped.run("--check")
    assert code == FAILED, printed
    assert "edited by hand: migrations/schema.lock.json" in printed, "the lock is named as edited"


# ---- the rules without a new version (TC-06, TC-05a, TC-09) --------------------------------------


@pytest.mark.spec(
    "rp-schema-migrations",
    "A schema change that stored data must follow needs a new version and a migration",
    "a removed slot without a new version",
)
@pytest.mark.slow
# the hosted runner takes far more than 3 x the local time (safe-defaults-and-green-nightly D-15)
@pytest.mark.timeout(600)
def test_a_removed_slot_with_the_version_unchanged_fails_naming_it(bootstrapped: Toy) -> None:
    """TC-06"""
    bootstrapped.edit(DROP_SHELF)
    before = bootstrapped.files()
    for flags in ((), ("--check",)):
        code, printed = bootstrapped.run(*flags)
        assert code == FAILED, f"{flags}: {printed}"
        assert "http://purl.org/ontology/bibo/Book" in printed, "the class is named"
        assert "https://example.org/ns/library#shelf" in printed, "the slot is named"
        assert "set a new `version:`" in printed, "the fix is named"
    assert bootstrapped.files() == before, "a refused run changes nothing"


@pytest.mark.spec(
    "rp-schema-migrations",
    "A schema change that stored data must follow needs a new version and a migration",
    "a change that would change stored IRIs",
)
@pytest.mark.parametrize(
    ("edits", "word"),
    [
        # one change kind: lock_step reads only the NOT_MIGRATABLE rule, test_lock classifies the kinds
        pytest.param(NEW_PATH, "IRI type or path", id="path"),
    ],
)
@pytest.mark.parametrize("version", [(), VERSION_2], ids=["same-version", "new-version"])
@pytest.mark.slow
def test_a_change_that_cannot_be_migrated_fails_with_any_version(
    bootstrapped: Toy, edits: Edits, word: str, version: Edits
) -> None:
    """TC-05a"""
    bootstrapped.edit((*edits, *version))
    code, printed = bootstrapped.run()
    assert code == FAILED, printed
    assert "not migratable" in printed, "the run says no step can do it"
    assert word in printed, "the change is named"
    assert drafts(bootstrapped) == [], "nothing is drafted for a change no step can do"
    assert bootstrapped.locked_version() == "1", "the lock is untouched"


@pytest.mark.parametrize("version", [(), VERSION_2], ids=["same-version", "new-version"])
# the hosted runner ran these more than 4 x slower than locally (safe-defaults-and-green-nightly D-16)
@pytest.mark.slow
@pytest.mark.timeout(600)
def test_a_slot_that_was_inlined_when_the_lock_was_written_is_not_migratable(
    bootstrapped: Toy, version: Edits
) -> None:
    """TC-05a: a schema that passes the boundary check cannot flip `inlined`, so the lock is edited."""
    lock = SchemaLock.model_validate_json(bootstrapped.lock.read_text("utf-8"))
    owned = [s for c in lock.locked_classes or [] for s in c.locked_slots or [] if s.inlined]
    assert owned, "the toy owns parts"
    owned[0].inlined = False
    bootstrapped.lock.write_text(lock.model_dump_json(indent=2) + "\n", encoding="utf-8")
    bootstrapped.edit(version)
    code, printed = bootstrapped.run()
    assert code == FAILED, printed
    assert "inlined changed" in printed, "the change is named"
    assert drafts(bootstrapped) == [], "nothing is drafted for a change no step can do"


# the hosted runner ran these more than 4 x slower than locally (safe-defaults-and-green-nightly D-16)
@pytest.mark.spec(
    "rp-schema-migrations",
    "A schema change that stored data must follow needs a new version and a migration",
    "an added optional slot",
)
@pytest.mark.slow
@pytest.mark.timeout(600)
def test_safe_changes_with_the_version_unchanged_rewrite_the_lock_only(bootstrapped: Toy) -> None:
    """TC-09"""
    bootstrapped.edit(ADD_SUBTITLE)
    before = bootstrapped.lock.read_bytes()
    code, printed = bootstrapped.run()
    assert code == 0, printed
    assert "subtitle" in bootstrapped.lock.read_text("utf-8"), "the lock follows the schema"
    assert bootstrapped.lock.read_bytes() != before, "the lock was rewritten"
    assert drafts(bootstrapped) == [], "no new version, no migration"


# the hosted runner ran these more than 4 x slower than locally (safe-defaults-and-green-nightly D-16)
@pytest.mark.slow
@pytest.mark.timeout(600)
def test_safe_changes_with_a_new_version_draft_a_migration_with_no_steps(
    bootstrapped: Toy,
) -> None:
    """TC-09"""
    bootstrapped.edit((*ADD_SUBTITLE, *VERSION_2))
    bootstrapped.passes()
    assert drafts(bootstrapped) == ["1__2.yaml"], "one draft, named from the two versions"
    migration = load_migration(bootstrapped.migrations / "1__2.yaml")
    assert migration.from_version == "1", "the draft starts at the old version"
    assert migration.to_version == "2", "the draft ends at the new version"
    assert migration.steps == [], "a safe change needs no step"


@pytest.mark.slow
def test_a_raised_version_with_no_change_drafts_a_migration_with_no_steps(
    bootstrapped: Toy,
) -> None:
    bootstrapped.edit(VERSION_2)
    bootstrapped.passes()
    steps = load_migration(bootstrapped.migrations / "1__2.yaml").steps
    assert steps == [], "nothing changed, so there is no step"
    assert bootstrapped.locked_version() == "2", "the lock follows the version"


# ---- the draft (TC-07, TC-08, TC-13) -------------------------------------------------------------


@pytest.mark.spec(
    "rp-schema-migrations",
    "A schema change that stored data must follow needs a new version and a migration",
    "a removed slot with a new version",
)
@pytest.mark.slow
# the hosted runner takes far more than 3 x the local time (safe-defaults-and-green-nightly D-15)
@pytest.mark.timeout(600)
def test_a_removed_slot_with_a_new_version_drafts_a_drop_and_prints_where(
    bootstrapped: Toy,
) -> None:
    """TC-07"""
    bootstrapped.edit((*DROP_SHELF, *VERSION_2))
    printed = bootstrapped.passes()
    draft = bootstrapped.migrations / "1__2.yaml"
    assert str(draft) in printed, "the run prints the path of the draft"
    (step,) = load_migration(draft).steps or []
    assert step.title.startswith("DROP "), step.title
    assert bootstrapped.locked_version() == "2", "the lock follows the version"
    manifest = (bootstrapped.folder / "domain" / "generated" / MANIFEST_NAME).read_text("utf-8")
    assert "1__2.yaml" not in manifest, "a draft is the developer's file, not a manifest output"
    again = bootstrapped.files()
    bootstrapped.passes()
    assert bootstrapped.files() == again, "a second run changes nothing and removes nothing"
    bootstrapped.passes("--check")


@pytest.mark.spec(
    "rp-schema-migrations",
    "A schema change that stored data must follow needs a new version and a migration",
    "a removed slot with a new version",
)
@pytest.mark.slow
# the hosted runner takes far more than 3 x the local time (safe-defaults-and-green-nightly D-15); 46 s alone: three runs
@pytest.mark.timeout(600)
def test_an_edited_draft_is_kept_byte_for_byte(bootstrapped: Toy) -> None:
    """TC-08"""
    bootstrapped.edit((*DROP_SHELF, *VERSION_2))
    bootstrapped.passes()
    draft = bootstrapped.migrations / "1__2.yaml"
    draft.write_text(
        draft.read_text("utf-8").replace("Review every step.", "Reviewed."), encoding="utf-8"
    )
    edited = draft.read_bytes()
    bootstrapped.passes()
    assert draft.read_bytes() == edited, "the run keeps the file"
    bootstrapped.passes("--check")


@pytest.mark.slow
# the hosted runner takes far more than 3 x the local time (safe-defaults-and-green-nightly D-15)
@pytest.mark.timeout(600)
def test_a_version_with_a_slash_is_written_with_an_underscore_in_the_file_name(
    toy: Toy,
) -> None:
    """TC-13"""
    toy.edit((("library.yaml", 'version: "1"', 'version: "1.0/beta"'),))
    toy.passes()
    toy.edit((("library.yaml", 'version: "1.0/beta"', 'version: "2"'),))
    toy.passes()
    assert drafts(toy) == ["1.0_beta__2.yaml"], "the slash is written as an underscore"
    migration = load_migration(toy.migrations / "1.0_beta__2.yaml")
    assert migration.from_version == "1.0/beta", "the file keeps the version as written"


# ---- a consumer whose lock still names `prov:hadMember` (TC-9, collection-has-part PD-5) ---------

SHELF = "https://example.org/ns/library#Shelf"
HAD_MEMBER = "http://www.w3.org/ns/prov#hadMember"
HAS_PART = "http://purl.org/dc/terms/hasPart"


def lock_as_before_the_rename(toy: Toy) -> None:
    """Plant the lock a consumer committed before `has_part`: `lib:Shelf` holds `prov:hadMember`."""
    lock = SchemaLock.model_validate_json(toy.lock.read_text("utf-8"))
    (shelf,) = [c for c in lock.locked_classes or [] if c.class_uri == SHELF]
    (members,) = [s for s in shelf.locked_slots or [] if s.slot_uri == HAS_PART]
    members.slot_uri = HAD_MEMBER
    toy.lock.write_text(lock.model_dump_json(indent=2) + "\n", encoding="utf-8")


# the hosted runner ran these more than 4 x slower than locally (safe-defaults-and-green-nightly D-16)
@pytest.mark.spec(
    "rp-schema-migrations",
    "A schema change that stored data must follow needs a new version and a migration",
    "a removed slot without a new version",
)
@pytest.mark.slow
@pytest.mark.timeout(600)
def test_a_lock_naming_had_member_with_the_version_unchanged_is_refused(bootstrapped: Toy) -> None:
    """TC-9: a consumer that regenerates without a new version is told which slot went."""
    lock_as_before_the_rename(bootstrapped)
    before = bootstrapped.files()
    code, printed = bootstrapped.run()
    assert code == FAILED, printed
    assert SHELF in printed, "the class is named"
    assert HAD_MEMBER in printed, "the removed slot is named"
    assert "set a new `version:`" in printed, "the fix is named"
    assert bootstrapped.files() == before, "a refused run changes nothing"


@pytest.mark.spec(
    "rp-schema-migrations",
    "A schema change that stored data must follow needs a new version and a migration",
    "a removed slot with a new version",
)
@pytest.mark.slow
# the hosted runner takes far more than 3 x the local time (safe-defaults-and-green-nightly D-15)
@pytest.mark.timeout(600)
def test_a_lock_naming_had_member_with_a_new_version_drafts_one_drop_and_nothing_unresolved(
    bootstrapped: Toy,
) -> None:
    """TC-9: the added `dcterms:hasPart` is safe, so the draft holds the DROP alone."""
    lock_as_before_the_rename(bootstrapped)
    bootstrapped.edit(VERSION_2)
    bootstrapped.passes()
    assert drafts(bootstrapped) == ["1__2.yaml"], "one draft, named from the two versions"
    steps = load_migration(bootstrapped.migrations / "1__2.yaml").steps or []
    (step,) = steps
    assert step.title.startswith("DROP "), step.title
    assert "hadMember" in step.title, "the step drops the old predicate"
    assert "hadMember" in (step.delete_pattern or ""), "the step deletes the old predicate"
    assert "hasPart" not in step.title, "the new predicate is not touched"
    assert step.unresolved is None, "nothing is left for the developer to write"
    bootstrapped.passes("--check")


# the hosted runner ran these more than 4 x slower than locally (safe-defaults-and-green-nightly D-16)
@pytest.mark.spec(
    "rp-schema-migrations",
    "A schema change that stored data must follow needs a new version and a migration",
    "a removed slot with a new version",
)
@pytest.mark.slow
@pytest.mark.timeout(600)
def test_a_draft_that_exists_is_not_overwritten_when_the_lock_names_had_member(
    bootstrapped: Toy,
) -> None:
    """TC-9: the developer's `1__2.yaml` is kept byte for byte."""
    lock_as_before_the_rename(bootstrapped)
    draft_path = bootstrapped.migrations / "1__2.yaml"
    draft_path.write_text(
        "schema_id: https://example.org/ns/library\nfrom_version: '1'\nto_version: '2'\n"
        "description: Written by the developer.\nsteps: []\n",
        encoding="utf-8",
    )
    kept = draft_path.read_bytes()
    bootstrapped.edit(VERSION_2)
    bootstrapped.passes()
    assert draft_path.read_bytes() == kept, "the run keeps the developer's file"
    assert drafts(bootstrapped) == ["1__2.yaml"], "no second draft"


# ---- an unresolved draft (TC-09a) and a file that does not load ----------------------------------


@pytest.mark.spec(
    "rp-schema-migrations",
    "A schema change that stored data must follow needs a new version and a migration",
    "an unresolved draft",
)
@pytest.mark.slow
# the hosted runner takes far more than 3 x the local time (safe-defaults-and-green-nightly D-15)
@pytest.mark.timeout(600)
def test_an_unresolved_draft_succeeds_once_then_fails_the_next_run_and_the_check(
    bootstrapped: Toy,
) -> None:
    """TC-09a"""
    bootstrapped.edit((*ISBN_REQUIRED, *VERSION_2))
    code, printed = bootstrapped.run()
    assert code == 0, f"the run that drafts succeeds: {printed}"
    assert bootstrapped.locked_version() == "2", "the lock follows the version"
    for flags in ((), ("--check",)):
        code, printed = bootstrapped.run(*flags)
        assert code == FAILED, f"{flags}: {printed}"
        assert "1__2.yaml" in printed, "the file is named"
        assert "step 1" in printed, "the step is named"


def test_a_migration_file_that_does_not_load_fails_the_run(bootstrapped: Toy) -> None:
    (bootstrapped.migrations / "1__2.yaml").write_text(
        "schema_id: https://example.org/ns/library\nfrom_version: '1'\nto_version: '2'\n"
        "steps:\n  - title: Half done\n    unresolved: still to write\n",
        encoding="utf-8",
    )
    code, printed = bootstrapped.run()
    assert code == FAILED, printed
    assert "1__2.yaml" in printed, "the file is named"
    assert "Half done" in printed, "the step is named"


@pytest.mark.slow  # 3.0 s alone: the `bootstrapped` toy
def test_a_run_that_fails_earlier_writes_no_draft(bootstrapped: Toy) -> None:
    bootstrapped.edit(
        (
            *DROP_SHELF,
            *VERSION_2,
            (
                "books.yaml",
                "    description: The International Standard Book Number of the book.\n",
                "",
            ),
        )
    )
    code, printed = bootstrapped.run()
    assert code == FAILED, printed
    assert drafts(bootstrapped) == [], "a draft is written only when the whole run succeeds"


# ---- the refusals of PD-3's last row (TC-14) -----------------------------------------------------


@pytest.mark.slow
# the hosted runner takes far more than 3 x the local time (safe-defaults-and-green-nightly D-15)
@pytest.mark.timeout(600)
def test_a_version_the_chain_already_left_is_refused(bootstrapped: Toy) -> None:
    """TC-14"""
    bootstrapped.edit(VERSION_2)
    bootstrapped.passes()
    bootstrapped.edit((("library.yaml", 'version: "2"', 'version: "1"'),))
    code, printed = bootstrapped.run()
    assert code == FAILED, printed
    assert "1__2.yaml" in printed, "the file that left the version is named"


def test_a_lock_of_another_schema_is_refused(bootstrapped: Toy) -> None:
    """TC-14"""
    text = bootstrapped.lock.read_text("utf-8")
    other = text.replace("https://example.org/ns/library", "https://example.org/ns/other", 1)
    bootstrapped.lock.write_text(other, encoding="utf-8")
    code, printed = bootstrapped.run()
    assert code == FAILED, printed
    assert "https://example.org/ns/other" in printed, "the lock's schema id is named"


def test_an_unreadable_lock_is_refused(bootstrapped: Toy) -> None:
    """TC-14"""
    bootstrapped.lock.write_text("{not json", encoding="utf-8")
    code, printed = bootstrapped.run()
    assert code == FAILED, printed
    assert LOCK_NAME in printed, "the lock is named"


# the hosted runner ran these more than 4 x slower than locally (safe-defaults-and-green-nightly D-16)
@pytest.mark.slow
@pytest.mark.timeout(600)
def test_a_lock_that_is_not_utf8_is_refused_with_a_problem(bootstrapped: Toy) -> None:
    """PD-22.10: bytes that are not text are a problem line, not a traceback."""
    bootstrapped.lock.write_bytes(b"\xff\xfe{")
    code, printed = bootstrapped.run()
    assert code == FAILED, printed
    assert LOCK_NAME in printed, "the lock is named"
    assert "Traceback" not in printed, "a problem line, not a crash"


# the hosted runner ran these more than 4 x slower than locally (safe-defaults-and-green-nightly D-16)
@pytest.mark.slow
@pytest.mark.timeout(600)
def test_a_long_lock_error_is_cut_in_the_message(bootstrapped: Toy) -> None:
    """PD-22.10: the pydantic text of a lock full of faults does not fill the screen."""
    bootstrapped.lock.write_text(
        '{"schema_id": 1, "schema_version": 2, "locked_classes": [' + "1," * 400 + "1]}",
        encoding="utf-8",
    )
    code, printed = bootstrapped.run()
    assert code == FAILED, printed
    assert len(printed) < MESSAGE_ROOM, f"{len(printed)} characters printed"


RESEEDS: Edits = (
    (
        "pyproject.toml",
        'migrations = "migrations"\n',
        'migrations = "migrations"\nreseeds = true\n',
    ),
)
RESET = "--reset-lock"
HOLDS_MIGRATIONS = "holds migrations, so this target keeps its data"
VERSION_CHANGED = "the version changed from 1 to 2"


def reset_record(toy: Toy) -> list[str] | None:
    return SchemaLock.model_validate_json(toy.lock.read_text("utf-8")).reset_changes


# ---- --reset-lock on a target that reseeds (DEC-5 to DEC-7; E-10 to E-15, E-19, E-21) -----------


@pytest.mark.spec(
    "rp-schema-migrations",
    "A project that re-seeds may reset the lock at an unchanged version",
    "a rename at the same version with the flag",
)
@pytest.mark.slow
# the hosted runner takes far more than 3 x the local time (safe-defaults-and-green-nightly D-15); 44 s alone: four runs
@pytest.mark.timeout(600)
def test_a_reset_is_accepted_recorded_kept_by_a_plain_run_and_dropped_at_a_new_version(
    bootstrapped: Toy,
) -> None:
    """E-10 (refused without the flag), then the reset, the record carried and dropped (DEC-7)."""
    bootstrapped.edit((*RESEEDS, *DROP_SHELF))
    code, printed = bootstrapped.run()
    assert code == FAILED, f"E-10: a reseeds target without the flag refuses as today: {printed}"
    assert "set a new `version:`" in printed, "E-10: the fix is named"
    printed = bootstrapped.passes(RESET)
    assert "accepted at version 1" in printed, "each accepted change is printed"
    recorded = reset_record(bootstrapped)
    assert recorded, "the accepted changes are recorded in the lock"
    bootstrapped.passes()
    assert reset_record(bootstrapped) == recorded, (
        "a plain run at the same version keeps the record"
    )
    bootstrapped.edit(VERSION_2)
    bootstrapped.passes()
    assert reset_record(bootstrapped) is None, "a new version drops the record"


@pytest.mark.spec(
    "rp-schema-migrations", "A project that re-seeds may reset the lock at an unchanged version"
)
@pytest.mark.slow
def test_a_reset_with_nothing_refused_writes_the_plain_runs_lock(bootstrapped: Toy) -> None:
    """E-15"""
    bootstrapped.edit(RESEEDS)
    before = bootstrapped.lock.read_bytes()
    printed = bootstrapped.passes(RESET)
    assert bootstrapped.lock.read_bytes() == before, "the lock is the plain run's, no record"
    assert "accepted at version" not in printed, "nothing is accepted, so nothing is printed"


@pytest.mark.spec(
    "rp-schema-migrations",
    "A project that re-seeds may reset the lock at an unchanged version",
    "a rename at the same version with the flag",
)
@pytest.mark.slow
# the hosted runner takes far more than 3 x the local time (safe-defaults-and-green-nightly D-15)
@pytest.mark.timeout(600)
def test_a_reset_accepts_a_not_migratable_change_at_an_unchanged_version(
    bootstrapped: Toy,
) -> None:
    """D-5: the reset accepts what a step cannot carry, such as a moved root path."""
    bootstrapped.edit((*RESEEDS, *NEW_PATH))
    code, printed = bootstrapped.run()
    assert code == FAILED, f"without the flag the change is refused: {printed}"
    assert "not migratable" in printed, "the refusal names the change as not migratable"
    printed = bootstrapped.passes(RESET)
    assert "accepted at version 1" in printed, "the accepted change is printed"
    assert reset_record(bootstrapped), "the not-migratable change is in reset_changes"


@pytest.mark.spec(
    "rp-schema-migrations",
    "A project that re-seeds may reset the lock at an unchanged version",
    "a target that keeps data",
)
@pytest.mark.spec(
    "rp-schema-migrations",
    "A project that re-seeds may reset the lock at an unchanged version",
    "a raised version",
)
@pytest.mark.parametrize(
    ("folder_holds_migration", "raised", "expected"),
    [
        pytest.param(True, False, [HOLDS_MIGRATIONS], id="E-11-migration-file"),
        pytest.param(False, True, [VERSION_CHANGED], id="E-12-raised-version"),
        pytest.param(True, True, [HOLDS_MIGRATIONS, VERSION_CHANGED], id="E-21-both"),
    ],
)
# the hosted runner ran these more than 4 x slower than locally (safe-defaults-and-green-nightly D-16)
@pytest.mark.slow
@pytest.mark.timeout(600)
def test_a_reset_is_refused_when_the_target_keeps_its_data(
    bootstrapped: Toy, folder_holds_migration: bool, raised: bool, expected: list[str]
) -> None:
    bootstrapped.edit((*RESEEDS, *DROP_SHELF, *(VERSION_2 if raised else ())))
    if folder_holds_migration:
        (bootstrapped.migrations / "9__10.yaml").write_text("{}\n", encoding="utf-8")
    code, printed = bootstrapped.run(RESET)
    assert code == FAILED, printed
    for phrase in expected:
        assert phrase in printed, f"{phrase!r} is reported"
    assert ("holds migrations" in printed) is folder_holds_migration, "the folder line only if due"
    assert ("version changed" in printed) is raised, "the version line only if due"


@pytest.mark.spec(
    "rp-schema-migrations", "A project that re-seeds may reset the lock at an unchanged version"
)
@pytest.mark.parametrize(
    ("spoil", "named"),
    [
        pytest.param(lambda lock: "{not json", LOCK_NAME, id="unreadable"),
        pytest.param(
            lambda lock: lock.replace(
                "https://example.org/ns/library", "https://example.org/ns/x", 1
            ),
            "https://example.org/ns/x",
            id="foreign",
        ),
    ],
)
def test_a_reset_does_not_accept_an_unreadable_or_foreign_lock(
    bootstrapped: Toy, spoil, named: str
) -> None:
    """E-14"""
    bootstrapped.edit(RESEEDS)
    bootstrapped.lock.write_text(spoil(bootstrapped.lock.read_text("utf-8")), encoding="utf-8")
    code, printed = bootstrapped.run(RESET)
    assert code == FAILED, printed
    assert named in printed, "the lock is refused as without the flag"


@pytest.mark.spec(
    "rp-schema-migrations",
    "A project that re-seeds may reset the lock at an unchanged version",
    "two targets with migrations",
)
def test_only_the_target_that_reseeds_resets(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """E-19: two targets with migrations, one reseeds; the other refuses as today."""
    base = tmp_path / "project"
    base.mkdir()
    other = SCHEMA.replace("/ns/m", "/ns/n").replace("name: m", "name: n")
    (base / "m.yaml").write_text(SCHEMA, encoding="utf-8")
    (base / "n.yaml").write_text(
        other.replace("rp_path: things", "rp_path: others"), encoding="utf-8"
    )
    entry = '[[tool.rp-generate]]\nschema = "{0}.yaml"\npackage = "app.{0}.domain.generated"\nmigrations = "mig_{0}"\n'
    project = base / "pyproject.toml"
    project.write_text(entry.format("m") + "reseeds = true\n" + entry.format("n"), encoding="utf-8")
    assert main(["--project", str(project)]) == 0, "both targets bootstrap"
    for name, was in (("m", "things"), ("n", "others")):
        path = base / f"{name}.yaml"
        path.write_text(
            path.read_text("utf-8").replace(f"rp_path: {was}", "rp_path: moved"), "utf-8"
        )
    capsys.readouterr()
    code = main(["--project", str(project), RESET])
    out = capsys.readouterr()
    assert code == FAILED, out.err
    assert "mig_n" in out.err or "n.yaml" in out.err, "the target without reseeds is refused"
    assert "m.yaml" not in out.err, "the target that reseeds is not"
    assert "accepted at version 1" in out.out, "the target that reseeds accepted its change"


def test_a_draft_is_never_written_through_a_link_at_its_path(bootstrapped: Toy) -> None:
    """PD-22.10: the draft is created exclusively, so a dangling link at its path is not followed."""
    old = SchemaLock.model_validate_json(bootstrapped.lock.read_text("utf-8"))
    elsewhere = bootstrapped.folder / "elsewhere.yaml"
    (bootstrapped.migrations / "1__2.yaml").symlink_to(elsewhere)
    _write_draft(bootstrapped.migrations, old, old.model_copy(update={"schema_version": "2"}))
    assert not elsewhere.exists(), "the draft was written through the link"


@pytest.mark.spec(
    "rp-schema-migrations", "A project that re-seeds may reset the lock at an unchanged version"
)
def test_a_reset_record_returns_the_accepted_lines_and_prints_nothing(
    bootstrapped: Toy, capsys: pytest.CaptureFixture[str]
) -> None:
    old = SchemaLock.model_validate_json(bootstrapped.lock.read_text("utf-8"))
    new = old.model_copy(deep=True)
    cls = next(c for c in new.locked_classes or [] if c.locked_slots)
    cls.locked_slots = (cls.locked_slots or [])[:-1]
    run = SimpleNamespace(
        reset_lock=True, target=SimpleNamespace(reseeds=True, schema_file="library.yaml")
    )
    capsys.readouterr()
    record, accepted = _reset_record(run, old, new)  # type: ignore[arg-type]
    assert accepted, "the removed slot is accepted"
    assert record == accepted, "no earlier record, so the record is the accepted lines"
    assert capsys.readouterr().out == "", "the caller prints, not the function"
