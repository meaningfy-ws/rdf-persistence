"""Slot rules resolved against the served schema (fine-grained-access D-2): entries by class IRI, refusals at install."""

import pytest
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.access.domain.generated.rp_access import SlotRule
from rdf_persistence.access.services.slot_rules import SlotRules
from rdf_persistence.core.domain.exceptions import InvalidRoleDefinition
from rdf_persistence.schema.services.schema import load_schema
from tests.toy import BIBO, TOY_SCHEMA

pytestmark = pytest.mark.spec("rp-access", "Protected slots are declared in the policy file")

LIB = "https://example.org/ns/library#"
NOTE = LIB + "Note"
MARGIN_NOTE = LIB + "MarginNote"
TEXT = "http://schema.org/text"


@pytest.fixture(scope="module")
def view() -> SchemaView:
    return load_schema(TOY_SCHEMA)


def _rule(class_name: str, slot_name: str, readers=(), modifiers=("librarian",)) -> SlotRule:
    return SlotRule(
        class_name=class_name,
        slot_name=slot_name,
        reader_roles=list(readers),
        modifier_roles=list(modifiers),
    )


def test_a_rule_reaches_the_class_and_its_descendants(view) -> None:
    """TC-1.2-1: a rule on ``Note.text`` is an entry for ``Note`` and for ``MarginNote``."""
    rules = SlotRules.of([_rule("Note", "text", readers=["reader"])], view)
    expected = _rule("Note", "text", readers=["reader"])
    assert rules.protected(NOTE) == {TEXT: expected}, "the class itself is protected"
    assert rules.protected(MARGIN_NOTE) == {TEXT: expected}, "so is its descendant"
    assert rules.protected(BIBO + "Book") == {}, "a class with no rule has no entry"
    assert rules.any, "a rule makes the table non-empty"


def test_no_rule_is_no_table(view) -> None:
    """A file without slot rules answers at once: nothing is protected."""
    rules = SlotRules.of([], view)
    assert not rules.any, "no rule, no table"
    assert rules.protected(NOTE) == {}, "no entry for any class"


@pytest.mark.spec(
    "rp-access",
    "Protected slots are declared in the policy file",
    "a rule on a unique-key slot",
)
@pytest.mark.parametrize(
    ("rule", "named"),
    [
        (_rule("Book", "isbn"), "Book.isbn"),  # TC-1.2-2: a slot of a unique key
        (_rule("Book", "id"), "Book.id"),  # TC-1.2-3: the identifier
        (_rule("Book", "colour"), "Book.colour"),  # TC-1.2-3: not a slot of the class
        (_rule("Bok", "published"), "Bok.published"),  # TC-1.2-3: not a class
    ],
    ids=["unique key", "identifier", "unknown slot", "unknown class"],
)
def test_a_rule_that_cannot_hold_is_refused(view, rule, named) -> None:
    """TC-1.2-2, TC-1.2-3: the refusal names the class and the slot."""
    with pytest.raises(InvalidRoleDefinition, match=named):
        SlotRules.of([rule], view)


def test_a_slot_with_a_default_is_refused() -> None:
    """TC-1.2-13: a slot the server fills on every create (``ifabsent``) cannot be protected."""
    schema = load_schema(TOY_SCHEMA)
    schema.get_slot("published").ifabsent = "string(unknown)"
    schema.set_modified()
    with pytest.raises(InvalidRoleDefinition, match=r"Book\.published"):
        SlotRules.of([_rule("Book", "published")], schema)


@pytest.mark.parametrize(
    ("child_modifiers", "refused"),
    [(["cataloguer"], True), (["librarian"], False)],
    ids=["different roles", "same roles"],
)
def test_two_rules_on_one_predicate_agree(view, child_modifiers, refused) -> None:
    """TC-1.2-4: a parent's rule and a subclass's rule on one slot must give the same roles."""
    rules = [_rule("Note", "text"), _rule("MarginNote", "text", modifiers=child_modifiers)]
    if refused:
        with pytest.raises(InvalidRoleDefinition, match=r"MarginNote\.text"):
            SlotRules.of(rules, view)
    else:
        assert SlotRules.of(rules, view).protected(MARGIN_NOTE).keys() == {TEXT}, (
            "the same roles are one entry"
        )
