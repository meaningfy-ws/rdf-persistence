"""The dependence check (dependent-aggregates PD-12, DEC-7; attack A-10, A-12).

One schema per row under ``tests/generator/fixtures/dependence``: each refusal names its class and
slot (a cycle, its classes in order), and is made by one check, so a table row fails when that check
is removed.
"""

from dataclasses import dataclass
from pathlib import Path

import pytest

from rdf_persistence_generation.checks import dependence
from rdf_persistence_generation.generated.rp_generation import BoundaryRule

from .checks import boundary_problems

pytestmark = pytest.mark.spec(
    "rp-generation", "A dependent class points at its whole with a single slot"
)

FIXTURES = Path(__file__).parents[1] / "fixtures" / "dependence"
RULE = f"[{BoundaryRule.DEPENDENCE.value}]"


@dataclass(frozen=True)
class Refusal:
    """A schema the check refuses: the fixture, the class it names, the words the line holds, and the check that finds it."""

    fixture: str
    element: str
    mentions: tuple[str, ...]
    check: str


REFUSALS = (
    Refusal("refused_multivalued", "Result", ("runs", "multivalued"), "_cardinality_problems"),
    Refusal("refused_over_non_root", "Result", ("plain", "Plain"), "_range_problems"),
    Refusal(
        "refused_over_toolkit_written_root",
        "Result",
        ("ledger", "Ledger", "toolkit"),
        "_range_problems",
    ),
    Refusal(
        "refused_over_tenant_root", "Result", ("estate", "Estate", "tenant root"), "_range_problems"
    ),
    Refusal("refused_slot_missing", "Result", ("owner", "not a slot"), "_missing_slot_problems"),
    Refusal("refused_on_non_root", "Note", ("run", "not a served"), "_placement_problems"),
    Refusal(
        "refused_re_annotation",
        "Metric",
        ("batch", "run", "another slot"),
        "_re_annotation_problems",
    ),
    Refusal(
        "refused_cycle_two", "Alpha", ("Alpha -> Beta -> Alpha", "alpha", "beta"), "_cycle_problems"
    ),
    Refusal("refused_cycle_self", "Node", ("Node -> Node", "parent"), "_cycle_problems"),
    Refusal(
        "refused_cycle_through_subclass",
        "Xray",
        ("Xray -> Zulu -> Xray", "yankee", "xray"),
        "_cycle_problems",
    ),
    Refusal("refused_cycle_own_superclass", "Leaf", ("Leaf -> Leaf", "parent"), "_cycle_problems"),
)
ACCEPTED = (
    "ok_served_root",
    "ok_abstract_range",
    "ok_abstract_base",
    "ok_chain",
    "ok_concrete_subclass",
    "ok_optional_pointer",
)
MIXIN_FIXTURE = "ignored_mixin_annotation"


def dependence_lines(fixture: str) -> list[str]:
    """The lines of the boundary check of one fixture that carry the dependence rule."""
    return [p for p in boundary_problems(FIXTURES / f"{fixture}.yaml") if RULE in p]


@pytest.mark.parametrize("refusal", REFUSALS, ids=lambda r: r.fixture)
def test_a_refused_schema_gives_one_problem_naming_its_class_and_slot(refusal: Refusal) -> None:
    lines = dependence_lines(refusal.fixture)
    assert len(lines) == 1, f"one planted fault, one dependence problem: {lines}"
    assert lines[0].startswith(f"{RULE} {refusal.element}:"), f"wrong element: {lines[0]}"
    for word in refusal.mentions:
        assert word in lines[0], f"{word!r} is not named in {lines[0]}"


@pytest.mark.spec(
    "rp-generation",
    "A dependent class points at its whole with a single slot",
    "an optional pointer",
    confidence="medium",
)
@pytest.mark.parametrize("fixture", ACCEPTED)
def test_an_accepted_schema_passes_the_whole_boundary_check(fixture: str) -> None:
    found = boundary_problems(FIXTURES / f"{fixture}.yaml")
    assert found == [], f"{fixture} must pass: {found}"


@pytest.mark.spec(
    "rp-generation",
    "A dependent class points at its whole with a single slot",
    confidence="medium",
)
def test_a_class_mixing_in_an_annotated_mixin_is_not_dependent() -> None:
    lines = dependence_lines(MIXIN_FIXTURE)
    assert len(lines) == 1, f"only the mixin's own placement is refused; Memo is no part: {lines}"
    assert lines[0].startswith(f"{RULE} Tagged:"), f"wrong element: {lines[0]}"


@pytest.mark.parametrize("refusal", REFUSALS, ids=lambda r: r.fixture)
def test_a_refusal_is_lost_when_its_check_is_removed(
    refusal: Refusal, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert hasattr(dependence, refusal.check), f"no check named {refusal.check}"
    monkeypatch.setattr(dependence, refusal.check, lambda *args, **kwargs: iter(()))  # X3
    lines = dependence_lines(refusal.fixture)
    assert lines == [], f"{refusal.check} is not what refuses {refusal.fixture}: {lines}"


METAMODEL = "rp-metamodel"
REQUIREMENT = "A dependent's reference slot may go with the root it names"
MARK_CHECK = "_marked_problems"
MARK_REFUSALS = (
    (
        Refusal(
            "refused_mark_without_pointer",
            "Result",
            ("run", "rp_delete_with_referenced", "no rp_dependent_on"),
            MARK_CHECK,
        ),
        "a mark on a class that depends on nothing",
    ),
    (
        Refusal(
            "refused_mark_owned",
            "Result",
            ("detail", "no reference to a served root", "owned"),
            MARK_CHECK,
        ),
        "a mark on a slot that is no reference",
    ),
    (
        Refusal(
            "refused_mark_inlined",
            "Result",
            ("checker", "no reference to a served root", "inlined"),
            MARK_CHECK,
        ),
        "a mark on a slot that is no reference",
    ),
    (
        Refusal(
            "refused_mark_not_class",
            "Result",
            ("tag", "no reference to a served root", "string is not a class"),
            MARK_CHECK,
        ),
        "a mark on a slot that is no reference",
    ),
    (
        Refusal(
            "refused_mark_pointer",
            "Result",
            ("run", "pointer slot", "already goes with"),
            MARK_CHECK,
        ),
        "a mark on the pointer slot",
    ),
    (
        Refusal("refused_mark_subclass", "Metric", ("Output", "batch", "unlike"), MARK_CHECK),
        "a subclass marks unlike its base",
    ),
)


def refusals_of(scenario: str) -> list[Refusal]:
    return [r for r, s in MARK_REFUSALS if s == scenario]


def refused_with_one_problem(refusal: Refusal, monkeypatch: pytest.MonkeyPatch) -> None:
    lines = dependence_lines(refusal.fixture)
    assert len(lines) == 1, f"one planted fault, one dependence problem: {lines}"
    assert lines[0].startswith(f"{RULE} {refusal.element}:"), f"wrong element: {lines[0]}"
    for word in refusal.mentions:
        assert word in lines[0], f"{word!r} is not named in {lines[0]}"
    assert hasattr(dependence, refusal.check), f"no check named {refusal.check}"
    monkeypatch.setattr(dependence, refusal.check, lambda *args, **kwargs: iter(()))  # X3
    assert dependence_lines(refusal.fixture) == [], f"{refusal.check} is not what refuses it"


@pytest.mark.spec(METAMODEL, REQUIREMENT, "a mark on a class that depends on nothing")
@pytest.mark.parametrize(
    "refusal", refusals_of("a mark on a class that depends on nothing"), ids=lambda r: r.fixture
)
def test_a_mark_on_a_class_that_depends_on_nothing_is_refused(refusal, monkeypatch) -> None:
    refused_with_one_problem(refusal, monkeypatch)


@pytest.mark.spec(METAMODEL, REQUIREMENT, "a mark on a slot that is no reference")
@pytest.mark.parametrize(
    "refusal", refusals_of("a mark on a slot that is no reference"), ids=lambda r: r.fixture
)
def test_a_mark_on_a_slot_that_is_no_reference_is_refused(refusal, monkeypatch) -> None:
    refused_with_one_problem(refusal, monkeypatch)


@pytest.mark.spec(METAMODEL, REQUIREMENT, "a mark on the pointer slot")
@pytest.mark.parametrize(
    "refusal", refusals_of("a mark on the pointer slot"), ids=lambda r: r.fixture
)
def test_a_mark_on_the_pointer_slot_is_refused(refusal, monkeypatch) -> None:
    refused_with_one_problem(refusal, monkeypatch)


@pytest.mark.spec(METAMODEL, REQUIREMENT, "a subclass marks unlike its base")
@pytest.mark.parametrize(
    "refusal", refusals_of("a subclass marks unlike its base"), ids=lambda r: r.fixture
)
def test_a_subclass_that_marks_unlike_its_base_is_refused(refusal, monkeypatch) -> None:
    refused_with_one_problem(refusal, monkeypatch)


@pytest.mark.spec(METAMODEL, REQUIREMENT, "a marked reference", confidence="medium")
def test_a_mark_on_a_multivalued_reference_passes_the_boundary_check() -> None:
    found = boundary_problems(FIXTURES / "ok_mark_multivalued.yaml")
    assert found == [], f"a marked multivalued reference must pass: {found}"


@pytest.mark.spec(none="test helper")
def test_every_fixture_on_disk_has_a_row() -> None:
    on_disk = {path.stem for path in FIXTURES.glob("*.yaml")}
    rows = (
        {r.fixture for r in REFUSALS}
        | {r.fixture for r, _ in MARK_REFUSALS}
        | set(ACCEPTED)
        | {MIXIN_FIXTURE, "ok_mark_multivalued"}
    )
    assert on_disk == rows, f"fixtures without a row, or rows without a fixture: {on_disk ^ rows}"
