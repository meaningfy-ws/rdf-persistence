"""The keyed rule registry: what the three registries select and refuse (split-the-themes D-7, TC-4.5a, TC-4.5b)."""

from collections.abc import Callable
from typing import Any

import pytest

from rdf_persistence.collaboration.services.aggregate_validators import (
    AggregateValidators,
    DeleteValidators,
)
from rdf_persistence.collaboration.services.rule_registry import (
    RootRuleRegistry,
    RuleKind,
    RuleRegistry,
)
from rdf_persistence.collaboration.services.write_transformers import WriteTransformers
from rdf_persistence.schema.services.schema import load_schema
from tests.toy import TOY_SCHEMA

pytestmark = pytest.mark.spec(
    "rp-package-boundaries",
    "A theme module's concerns live in parts behind its face",
    "a face keeps its members",
)

FOLDER = TOY_SCHEMA.parent
VIEW = load_schema(TOY_SCHEMA)
KINDS = ("aggregate validator", "delete validator", "write transformer")


def general(*args: Any) -> None:
    return None


def middle(*args: Any) -> None:
    return None


def specific(*args: Any) -> None:
    return None


# Three keys on one is_a chain: LendingItem, Magazine, SpecialIssue.
CHAIN = {"LendingItem": [general], "Magazine": [middle], "SpecialIssue": [specific]}
# The literal recorded from the classes before the registry: the rules, most general first.
SELECTED = (general, middle, specific)


def build(kind: str, mapping: dict[str, list[Callable[..., Any]]]) -> Any:
    if kind == "write transformer":
        return WriteTransformers(
            VIEW,
            mapping,
            FOLDER,
            decode=lambda *_: None,  # type: ignore[arg-type,return-value]
            written=("SpecialIssue",),
            tenant_root="Library",
        )
    cls = AggregateValidators if kind == "aggregate validator" else DeleteValidators
    return cls(VIEW, mapping, FOLDER)


def chosen(kind: str, registry: Any) -> tuple[Callable[..., Any], ...]:
    if kind == "write transformer":
        return registry.select("SpecialIssue")
    iri = str(VIEW.get_uri("SpecialIssue", expand=True))
    selection = registry.select("urn:root", [iri])
    assert selection is not None, "a rule applies"
    assert selection[0] == "SpecialIssue", "the model class is the most specific"
    return selection[1]


@pytest.mark.parametrize("kind", KINDS)
def test_the_rules_of_a_chain_are_selected_most_general_first(kind: str):  # TC-4.5a
    assert chosen(kind, build(kind, CHAIN)) == SELECTED


@pytest.mark.parametrize("kind", KINDS)
def test_a_key_naming_a_mixin_is_refused_as_a_mixin(kind: str):  # TC-4.5b
    with pytest.raises(ValueError, match="Described: a mixin"):
        build(kind, {"Described": [general]})


def test_the_kinds_are_the_strings_the_messages_print():
    assert [kind.value for kind in RuleKind] == list(KINDS)


@pytest.mark.parametrize("kind", KINDS)
def test_each_registry_is_a_keyed_registry_of_its_kind(kind: str):
    registry = build(kind, CHAIN)
    assert isinstance(registry, RuleRegistry), "a subtype of the keyed registry"
    assert isinstance(registry, RootRuleRegistry) is (kind != "write transformer")
    assert registry.applies_to("Magazine"), "a key is the class"
    assert not registry.applies_to("Shelf"), "no key is kin of Shelf"
    iri = str(VIEW.get_uri("SpecialIssue", expand=True))
    assert registry.model_class([iri]) == "SpecialIssue"
