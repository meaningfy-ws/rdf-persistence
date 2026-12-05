"""S3 (connectors half): one owner for the association-class test and the direction rule (PD-5)."""

import pytest

from rdf_persistence_generation.generated.rp_generation import UmlLink
from rdf_persistence_generation.uml.models.connectors import is_association_class, wrong_direction
from rdf_persistence_generation.uml.models.ea_terms import (
    ASSOCIATION_CLASS,
    BIDIRECTIONAL,
    DIRECTED,
)
from tests.generator import uml_model as um

pytestmark = pytest.mark.spec(none="design decision S3|S4|S5")


def _link(**fields: object) -> UmlLink:
    made = um.link(1, 10, 11, target_role="part")
    for name, value in fields.items():
        setattr(made, name, value)
    return made


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"association_class": "Link"}, True),
        ({"sub_type": ASSOCIATION_CLASS}, True),
        ({}, False),
    ],
    ids=["association_class field", "sub_type Class", "plain association"],
)
def test_the_association_class_test(fields: dict[str, object], expected: bool) -> None:
    assert is_association_class(_link(**fields)) is expected, f"{fields} -> {expected}"


@pytest.mark.parametrize(
    ("fields", "reason"),
    [
        ({"direction": BIDIRECTIONAL, "source_role": "whole"}, None),
        ({"direction": DIRECTED}, None),
        (
            {"direction": DIRECTED, "source_role": "whole"},
            f"direction {DIRECTED} with a source role, which needs {BIDIRECTIONAL}",
        ),
        ({"direction": None}, "no direction"),
        ({"direction": "Unspecified"}, "direction Unspecified"),
    ],
    ids=[
        "bi-directional",
        "directed",
        "directed with source role",
        "no direction",
        "other direction",
    ],
)
def test_the_direction_rule(fields: dict[str, object], reason: str | None) -> None:
    assert wrong_direction(_link(**fields)) == reason, f"{fields} -> {reason}"
