"""Golden test and behaviour of the model validators gen-pydantic is extended with (PD-24, PD-25).

``exactly_one_of`` and ``any_of`` become a validator on the class that declares them, ``unique_keys`` one on
every class with a multivalued slot whose range declares the key; ``rules`` is refused.
"""

import importlib
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import pytest
from pydantic import ValidationError

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.checks.rules import rules_problems
from rdf_persistence_generation.cli import main
from rdf_persistence_generation.exceptions import SchemaGenerationError
from rdf_persistence_generation.extensions.pydantic_split.render import render as render_modules

from .golden import Breaker, assert_matches_golden

pytestmark = pytest.mark.spec(
    "rp-generation", "LinkML is the single source of every model artefact", confidence="medium"
)

PREFIXES = """
prefixes: {v: "https://example.org/ns/v#", linkml: "https://w3id.org/linkml/"}
default_prefix: v
default_range: string
imports: [linkml:types]
"""

SCHEMA = (
    """
id: https://example.org/ns/validators
name: validators
title: Validators
description: Classes that declare each rule the validators enforce.
"""
    + PREFIXES
    + """
classes:
  Contact:
    title: Contact
    description: A contact reachable by exactly one of mail and phone.
    slots: [mail, phone]
    exactly_one_of:
      - slot_conditions: {mail: {name: mail, required: true}}
      - slot_conditions: {phone: {name: phone, value_presence: PRESENT}}
  Customer:
    title: Customer
    description: A contact that is also a customer.
    is_a: Contact
    slots: [account]
  Reach:
    title: Reach
    description: A way to reach somebody by at least one of mail and phone.
    slots: [mail, phone]
    any_of:
      - slot_conditions: {mail: {name: mail, value_presence: PRESENT}}
      - slot_conditions: {phone: {name: phone, value_presence: PRESENT}}
  Entry:
    title: Entry
    description: A ledger entry, one per name and tag.
    slots: [name, tag]
    unique_keys:
      entry_key:
        description: One entry per name and tag.
        unique_key_slots: [name, tag]
  Ledger:
    title: Ledger
    description: Entries and the people who care about them.
    slots: [entries, watchers]
  Archive:
    title: Archive
    description: A ledger that is kept.
    is_a: Ledger

slots:
  mail: {title: Mail, description: The mail address., range: string}
  phone: {title: Phone, description: The phone number., range: string}
  account: {title: Account, description: The account number., range: string}
  name: {title: Name, description: The name of the entry., range: string}
  tag: {title: Tag, description: The tag of the entry., range: string}
  entries:
    title: Entries
    description: The entries.
    range: Entry
    multivalued: true
    inlined_as_list: true
  watchers:
    title: Watchers
    description: The names of those who watch.
    range: string
    multivalued: true
"""
)

PACKAGE = "rp_validators_generated"


def _generate_into(root: Path) -> Path:
    """The validators schema generated into ``root / PACKAGE``, a folder importable as ``PACKAGE``."""
    (root / "validators.yaml").write_text(SCHEMA, encoding="utf-8")
    folder = root / PACKAGE
    folder.mkdir()
    for module in render_modules(root / "validators.yaml"):
        (folder / module.name).write_text(module.text, encoding="utf-8")
    return folder


@pytest.fixture(scope="module")
def generated(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """The validators schema generated once into a folder importable as ``rp_validators_generated``."""
    root = tmp_path_factory.mktemp("validators")
    folder = _generate_into(root)
    sys.path.insert(0, str(root))
    yield folder
    sys.path.remove(str(root))
    for name in [m for m in sys.modules if m.split(".")[0] == PACKAGE]:
        del sys.modules[name]


@pytest.fixture(scope="module")
def models(generated: Path) -> ModuleType:
    return importlib.import_module(f"{PACKAGE}.validators")


@pytest.mark.spec("rp-generation", "LinkML is the single source of every model artefact")
def test_the_generated_validators_match_the_golden_files(tmp_path: Path) -> None:
    # A fresh folder: ``generated`` is imported by other tests, which leaves a ``__pycache__`` in it.
    assert_matches_golden("pydantic_validators", _generate_into(tmp_path))


@pytest.mark.parametrize(
    ("fields", "accepted"),
    [
        ({"mail": "a@example.org"}, True),
        ({"phone": "123"}, True),
        ({"mail": "a@example.org", "phone": "123"}, False),
        ({}, False),
    ],
    ids=["mail only", "phone only", "both", "neither"],
)
@pytest.mark.parametrize(("name", "declaring"), [("Contact", "Contact"), ("Customer", "Contact")])
def test_exactly_one_of_accepts_one_alternative_and_refuses_the_rest(
    models: ModuleType, name: str, declaring: str, fields: dict[str, str], accepted: bool
) -> None:
    """A subclass inherits the rule, so its message names the class that declares it."""
    cls = getattr(models, name)
    if accepted:
        assert cls(**fields), "one alternative must be accepted"
        return
    with pytest.raises(ValidationError, match=rf"{declaring}.*exactly_one_of.*mail"):
        cls(**fields)


def test_a_subclass_inherits_the_exactly_one_of_rule(models: ModuleType) -> None:
    with pytest.raises(ValidationError, match="exactly_one_of"):
        models.Customer(account="a-1")


@pytest.mark.parametrize(
    ("fields", "accepted"),
    [
        ({"mail": "a@example.org"}, True),
        ({"phone": "123"}, True),
        ({"mail": "a@example.org", "phone": "123"}, True),
        ({}, False),
    ],
    ids=["mail only", "phone only", "both", "neither"],
)
def test_any_of_accepts_one_alternative_or_more_and_refuses_none(
    models: ModuleType, fields: dict[str, str], accepted: bool
) -> None:
    if accepted:
        assert models.Reach(**fields), "at least one alternative must be accepted"
        return
    with pytest.raises(ValidationError, match=r"Reach.*any_of.*mail"):
        models.Reach(**fields)


def entry(models: ModuleType, name: str = "n", tag: str | None = None) -> object:
    return models.Entry(name=name, tag=tag)


@pytest.mark.parametrize("name", ["Ledger", "Archive"])
def test_unique_keys_refuse_two_entries_with_equal_keys(models: ModuleType, name: str) -> None:
    ledger = getattr(models, name)
    with pytest.raises(ValidationError, match=r"Ledger.entries.*entry_key.*name.*tag"):
        ledger(entries=[entry(models, tag="t"), entry(models, tag="t")])


def test_two_absent_key_values_are_equal(models: ModuleType) -> None:
    with pytest.raises(ValidationError, match="entry_key"):
        models.Ledger(entries=[entry(models), entry(models)])


def test_an_absent_value_differs_from_a_present_one(models: ModuleType) -> None:
    ledger = models.Ledger(entries=[entry(models), entry(models, tag="t")])
    assert len(ledger.entries) == 2, "an absent tag and a present one are different keys"


def test_the_message_names_the_repeated_key(models: ModuleType) -> None:
    with pytest.raises(ValidationError, match="'dup'"):
        models.Ledger(entries=[entry(models, name="dup"), entry(models, name="dup")])


def test_a_ledger_without_entries_is_accepted(models: ModuleType) -> None:
    assert models.Ledger().entries is None, "an absent list has no duplicates"


def test_the_class_that_only_inherits_the_slot_does_not_repeat_the_validator(
    generated: Path,
) -> None:
    text = (generated / "validators.py").read_text(encoding="utf-8")
    assert text.count("def unique_keys_") == 1, (
        "Archive must inherit Ledger's validator, not repeat it"
    )


SHAPES = (
    SCHEMA.split("classes:")[0]
    + """
classes:
  Route:
    title: Route
    description: A route with an identifier.
    slots: [rid]
    unique_keys:
      route_key:
        description: One route per rid.
        unique_key_slots: [rid]
  Table:
    title: Table
    description: Routes held as a list and as a dictionary.
    slots: [as_list, as_dict]

slots:
  rid: {title: Rid, description: The route id., range: string, identifier: true}
  as_list: {title: As list, description: Routes as a list., range: Route, multivalued: true, inlined_as_list: true}
  as_dict: {title: As dict, description: Routes by id., range: Route, multivalued: true, inlined: true}
"""
)


def test_a_unique_key_validator_iterates_only_the_shape_the_slot_holds(tmp_path: Path) -> None:
    """``warn_unreachable`` refuses a branch for a shape the declared type cannot have (#1046)."""
    (tmp_path / "shapes.yaml").write_text(SHAPES, encoding="utf-8")
    text = next(
        m.text for m in render_modules(tmp_path / "shapes.yaml") if "unique_keys_" in m.text
    )
    assert text.count("isinstance(value, dict)") == 1, "only the keyed slot has the dict branch"
    assert text.count("isinstance(value, list)") == 1, "only the list slot has the list branch"
    assert "value: _Any = self." in text, "the type admits the branches the declared type hides"


def render(tmp_path: Path, schema: str) -> list[str]:
    (tmp_path / "bad.yaml").write_text(schema, encoding="utf-8")
    return [module.name for module in render_modules(tmp_path / "bad.yaml")]


def bad_schema(rule: str) -> str:
    return (
        SCHEMA.split("classes:")[0]
        + f"""
classes:
  Broken:
    title: Broken
    description: A class whose rule uses a form the validators do not support.
    slots: [mail, phone]
{rule}
slots:
  mail: {{title: Mail, description: The mail address., range: string}}
  phone: {{title: Phone, description: The phone number., range: string}}
"""
    )


UNSUPPORTED = [
    (
        "    any_of:\n      - slot_conditions: {mail: {name: mail}}\n"
        "      - slot_conditions: {phone: {name: phone, required: true}}\n",
        r"Broken.*any_of.*mail.*exactly one of required",
    ),
    (
        "    exactly_one_of:\n      - slot_conditions: {mail: {name: mail, pattern: x}}\n"
        "      - slot_conditions: {phone: {name: phone, required: true}}\n",
        r"Broken.*exactly_one_of.*mail.*pattern",
    ),
    (
        "    any_of:\n      - slot_conditions: {mail: {name: mail, required: false}}\n"
        "      - slot_conditions: {phone: {name: phone, required: true}}\n",
        r"Broken.*any_of.*mail.*required",
    ),
    (
        "    exactly_one_of:\n      - is_a: Broken\n      - slot_conditions: {phone: {name: phone, required: true}}\n",
        r"Broken.*exactly_one_of.*is_a",
    ),
    (
        "    any_of:\n      - slot_conditions: {nowhere: {name: nowhere, required: true}}\n"
        "      - slot_conditions: {phone: {name: phone, required: true}}\n",
        r"Broken.*any_of.*nowhere",
    ),
]


@pytest.mark.spec("rp-generation", "LinkML is the single source of every model artefact")
@pytest.mark.parametrize(("rule", "message"), UNSUPPORTED)
def test_a_condition_the_validators_cannot_express_is_a_generation_error(
    tmp_path: Path, rule: str, message: str
) -> None:
    with pytest.raises(SchemaGenerationError, match=message):
        render(tmp_path, bad_schema(rule))


RULES = """    rules:
      - preconditions:
          slot_conditions: {text: {required: true}}
        postconditions:
          slot_conditions: {text: {required: true}}
"""


ALL_OF = """    all_of:
      - slot_conditions: {text: {required: true}}
"""
NONE_OF = """    none_of:
      - slot_conditions: {text: {required: true}}
"""


@pytest.mark.spec("rp-generation", "LinkML is the single source of every model artefact")
@pytest.mark.parametrize("check", [[], ["--check"]], ids=["generate", "check"])
@pytest.mark.parametrize(
    ("rule", "snippet"), [("rules", RULES), ("all_of", ALL_OF), ("none_of", NONE_OF)]
)
def test_a_schema_using_an_unsupported_rule_makes_rp_generate_exit_1_naming_the_class(
    break_toy: Breaker,
    capsys: pytest.CaptureFixture[str],
    check: list[str],
    rule: str,
    snippet: str,
) -> None:
    root = break_toy(
        "books.yaml", "    class_uri: lib:Note\n", "    class_uri: lib:Note\n" + snippet
    )
    code = main(["--project", str(root.parent / "pyproject.toml"), *check])
    assert code == 1, f"a schema using {rule} must fail"
    error = capsys.readouterr().err
    assert "Note" in error, f"the problem must name the class: {error}"
    assert f"`{rule}`" in error, f"the problem must name the rule: {error}"
    assert not (root.parent / "generated").exists(), "nothing may be written when a check fails"


@pytest.mark.spec("rp-generation", "LinkML is the single source of every model artefact")
def test_a_unique_key_over_a_slot_the_items_lack_is_a_generation_error(tmp_path: Path) -> None:
    schema = SCHEMA.replace("unique_key_slots: [name, tag]", "unique_key_slots: [name, nothing]")
    with pytest.raises(SchemaGenerationError, match=r"Ledger.*entry_key.*nothing"):
        render(tmp_path, schema)


@pytest.mark.spec("rp-generation", "LinkML is the single source of every model artefact")
def test_a_unique_key_name_that_is_not_an_identifier_is_refused(tmp_path: Path) -> None:
    (tmp_path / "validators.yaml").write_text(
        SCHEMA.replace("entry_key:", "entry-key:"), encoding="utf-8"
    )
    with pytest.raises(SchemaGenerationError, match="not an identifier"):
        render_modules(tmp_path / "validators.yaml")


# --- the same rules on a slot, an attribute or a slot_usage ---

SLOT_TEXT = "    slot_uri: schema:text\n    range: string\n"
ATTRIBUTE_END = "        range: string\n        annotations:\n          owned: false\n"
USAGE = "    slots: [text, about]\n    attributes:\n"
SLOT_RULES = {
    "all_of": "all_of:\n  - range: integer\n",
    "none_of": "none_of:\n  - range: integer\n",
    "exactly_one_of": "exactly_one_of:\n  - range: string\n  - range: integer\n",
    "any_of": "any_of:\n  - pattern: '^a$'\n  - pattern: '^b$'\n",
    "any_of-with-a-range-and-more": "any_of:\n  - range: string\n    minimum_value: 3\n  - range: integer\n",
}


def indented(snippet: str, spaces: int) -> str:
    return "".join(f"{' ' * spaces}{line}\n" for line in snippet.splitlines())


def planted(where: str, snippet: str) -> tuple[str, str]:
    """``(old, new)`` that put ``snippet`` on the slot ``text``, on Note's attribute ``shade`` or in Note's slot_usage."""
    if where == "slot":
        return SLOT_TEXT, SLOT_TEXT + indented(snippet, 4)
    if where == "attribute":
        return ATTRIBUTE_END, indented(snippet, 8) + ATTRIBUTE_END
    return USAGE, "    slots: [text, about]\n    slot_usage:\n      text:\n" + indented(
        snippet, 8
    ) + "    attributes:\n"


# One place per rule (one class); the places differ in the loop that reads them, so they are spread.
@pytest.mark.spec("rp-generation", "LinkML is the single source of every model artefact")
@pytest.mark.parametrize(
    ("rule", "where"),
    [
        ("all_of", "slot"),
        ("none_of", "attribute"),
        ("exactly_one_of", "slot_usage"),
        ("any_of", "slot"),
        ("any_of-with-a-range-and-more", "attribute"),
    ],
)
def test_an_unsupported_rule_on_a_slot_fails_the_run_naming_the_slot_and_the_rule(
    break_toy: Breaker, capsys: pytest.CaptureFixture[str], where: str, rule: str
) -> None:
    old, new = planted(where, SLOT_RULES[rule])
    root = break_toy("books.yaml", old, new)
    assert main(["--project", str(root.parent / "pyproject.toml")]) == 1, f"{rule} on a {where}"
    error = capsys.readouterr().err
    assert rule.split("-")[0] in error, f"the rule is not named: {error}"
    assert {"slot": "text", "attribute": "shade", "slot_usage": "Note"}[where] in error, (
        f"the element is not named: {error}"
    )


@pytest.mark.spec("rp-generation", "LinkML is the single source of every model artefact")
def test_a_union_of_ranges_on_a_slot_is_supported_because_classes_and_shapes_render_it(
    break_toy: Breaker,
) -> None:
    old, new = planted("slot", "any_of:\n  - range: string\n  - range: integer\n")
    root = break_toy("books.yaml", old, new)
    assert rules_problems(load_schema(root)) == [], "a plain union of ranges must pass"
