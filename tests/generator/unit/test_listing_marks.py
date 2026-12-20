"""The hard checks of ``rp_summary`` and ``rp_lookup``, and the warning for a slot named like a reserved parameter (catalogue-port D-5, D-19)."""

import pytest

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.checks.hard.check import warning_problems
from rdf_persistence_generation.cli import main
from rdf_persistence_generation.generated.rp_generation import HardRule
from rdf_persistence_generation.problems import format_problem

from .checks import hard_check_problems as problems_of
from .golden import Breaker

pytestmark = pytest.mark.spec("rp-metamodel", "A class marks its summary and lookup slots")

BOOK_SLOTS = (
    "    slots: [isbn, titles, authors, published, genre, chapters, shelf, sequel_of, written_by]\n"
)
SLOTS_SECTION = "slots:\n  isbn:"
ANNOTATION = HardRule.ANNOTATION.value
# A slot the module declares carries its mark in its own annotations (a `slot_usage` annotation
# replaces them, an owned part would stop being owned); one the metamodel declares, in the `slot_usage`.
DECLARED = {
    "chapters": ("      owned: true\n  number:", "      owned: true\n      {tag}: true\n  number:"),
    "published": ("    range: date\n", "    range: date\n    annotations:\n      {tag}: true\n"),
}


# The toy's `Book` marks `description` `rp_search` in its `slot_usage`; a planted entry joins that
# block (a second `slot_usage` key is refused), and replaces the toy's entry for `description`.
TOY_USAGE = "    slot_usage:\n      description:\n        annotations:\n          rp_search: true\n"


def _plant(break_toy: Breaker, slots_line: str, entries: str) -> list[str]:
    """The problems of the toy where ``Book`` has ``slots_line`` and ``entries`` in its ``slot_usage``."""
    kept = "" if entries.lstrip().startswith("description:") else TOY_USAGE.split("\n", 1)[1]
    new = slots_line + "    slot_usage:\n" + entries + kept
    return problems_of(break_toy("books.yaml", BOOK_SLOTS + TOY_USAGE, new))


def _marked(break_toy: Breaker, slot: str, tag: str) -> list[str]:
    """The problems of the toy where ``slot`` of ``Book`` is annotated ``tag: true``."""
    if slot in DECLARED:
        old, new = DECLARED[slot]
        return problems_of(break_toy("books.yaml", old, new.format(tag=tag)))
    entries = f"      {slot}:\n        annotations:\n          {tag}: true\n"
    return _plant(break_toy, BOOK_SLOTS, entries)


def _with_slot(break_toy: Breaker, name: str, entries: str = "") -> list[str]:
    """The problems of the toy where ``Book`` has a plain string slot ``name``, and ``entries`` in its ``slot_usage``."""
    slot = (
        f"  {name}:\n    title: Probe\n    description: A probe.\n    slot_uri: lib:{name}Probe\n"
    )
    break_toy("books.yaml", SLOTS_SECTION, f"slots:\n{slot}  isbn:")
    return _plant(break_toy, BOOK_SLOTS.replace("[isbn,", f"[{name}, isbn,"), entries)


def _named(problems: list[str], slot: str) -> list[str]:
    return [p for p in problems if p.startswith(f"[{ANNOTATION}] Book: ") and f"'{slot}'" in p]


SEARCH_ADDS = pytest.mark.spec(
    "rp-metamodel",
    "A class marks its search slots",
    "a mark adds a search slot to the lookup slots",
)
SEARCH_REFUSED = pytest.mark.spec(
    "rp-metamodel", "Generation refuses a misplaced search mark", "a date marked as a search slot"
)


@pytest.mark.parametrize(
    ("slot", "tag", "refused"),
    [
        pytest.param("description", "rp_summary", False, id="summary-text"),
        pytest.param("description", "rp_lookup", False, id="lookup-text"),
        pytest.param("chapters", "rp_summary", True, id="nested-part-summary"),
        pytest.param("chapters", "rp_lookup", True, id="nested-part-lookup"),
        pytest.param("id", "rp_lookup", True, id="identifier-lookup"),
        pytest.param("published", "rp_lookup", True, id="date-lookup"),
    ],
)
def test_a_mark_that_cannot_work_is_refused_naming_the_class_and_the_slot(
    break_toy: Breaker, slot: str, tag: str, refused: bool
) -> None:
    """Spec "A class marks its summary and lookup slots": the refused scenarios, and a mark that works."""
    _check_mark(break_toy, slot, tag, refused)


def _check_mark(break_toy: Breaker, slot: str, tag: str, refused: bool) -> None:
    problems = _marked(break_toy, slot, tag)
    named = _named(problems, slot)
    assert bool(named) is refused, f"{tag} on {slot}: refused={refused}, problems {problems}"
    assert all(tag in p for p in named), f"the problem names the annotation {tag}: {named}"


@SEARCH_ADDS
def test_a_search_mark_on_a_text_slot_is_accepted(break_toy: Breaker) -> None:
    _check_mark(break_toy, "description", "rp_search", refused=False)


@SEARCH_REFUSED
@pytest.mark.parametrize(
    "slot", ["chapters", "id", "published"], ids=["nested-part", "identifier", "date"]
)
def test_a_search_mark_that_cannot_work_is_refused_naming_the_class_and_the_slot(
    break_toy: Breaker, slot: str
) -> None:
    _check_mark(break_toy, slot, "rp_search", refused=True)


@SEARCH_REFUSED
def test_a_search_mark_on_the_identifier_says_it_is_never_a_search_slot(
    break_toy: Breaker,
) -> None:
    """D-2: the identifier's reason speaks of search, not of lookup."""
    named = _named(_marked(break_toy, "id", "rp_search"), "id")
    assert any("is the identifier, which is never a search slot" in p for p in named), (
        f"the reason: {named}"
    )


@pytest.mark.parametrize(
    ("name", "refused"), [("type", True), ("shade", False)], ids=["reserved-key", "other-name"]
)
def test_a_summary_slot_named_like_a_summary_key_is_refused(
    break_toy: Breaker, name: str, refused: bool
) -> None:
    """D-5: ``iri``, ``type``, ``rp_path``, ``id`` and ``label`` are the keys of a summary."""
    usage = f"      {name}:\n        annotations:\n          rp_summary: true\n"
    problems = _with_slot(break_toy, name, usage)
    assert bool(_named(problems, name)) is refused, f"slot {name}: refused={refused}: {problems}"


@pytest.mark.spec(
    "rp-service-api", "Reserved listing parameters bind HTTP listings only", confidence="medium"
)
@pytest.mark.parametrize(
    ("name", "warned"),
    [("cursor", True), ("fields", True), ("q", True), ("q_in", True), ("shade", False)],
)
def test_a_listable_slot_named_like_a_reserved_parameter_is_warned_about(
    break_toy: Breaker, name: str, warned: bool
) -> None:
    """D-19, D-33 S1-10: over HTTP the slot can no longer be filtered; ``find`` still can, so it is a warning."""
    _with_slot(break_toy, name)
    root = break_toy("books.yaml", "  Book:\n", "  Book:\n")
    found = [format_problem(p) for p in warning_problems(load_schema(root), root.parent)]
    assert bool(found) is warned, f"slot {name}: warned={warned}: {found}"
    assert all("Book" in p and name in p for p in found), (
        f"the warning names class and slot: {found}"
    )


@pytest.mark.spec(
    "rp-service-api", "Reserved listing parameters bind HTTP listings only", confidence="medium"
)
def test_a_warning_is_printed_and_does_not_fail_the_run(
    break_toy: Breaker, capsys: pytest.CaptureFixture[str]
) -> None:
    """The run exits 0 and says so on stderr."""
    _with_slot(break_toy, "cursor")
    root = break_toy("books.yaml", "  Book:\n", "  Book:\n")
    assert main(["--project", str(root.parent / "pyproject.toml")]) == 0, "a warning fails the run"
    assert "warning" in capsys.readouterr().err, "the warning is not printed"
