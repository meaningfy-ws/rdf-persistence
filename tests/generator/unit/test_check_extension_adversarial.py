"""The extension check (rules E1 to E8) on hostile schemas, each written under ``tmp_path`` as ``test_check_extension.py`` does.

Each row builds a schema an author (or a hostile generator input) could write and states what the
check must say: a problem naming class and rule, or none; never an exception.
"""

from collections.abc import Callable
from pathlib import Path

import pytest
import yaml

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.checks.extension import extension_problems

pytestmark = pytest.mark.spec(
    "rp-generation",
    "A declared extension of a toolkit class is checked",
    "an extension the generator refuses",
)

PREFIXES = {
    "ex": "https://example.org/ns/rev#",
    "oa": "http://www.w3.org/ns/oa#",
    "dcterms": "http://purl.org/dc/terms/",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "linkml": "https://w3id.org/linkml/",
}
IMPORTS = ["linkml:types", "rdf_persistence/model/rp_discussion"]


def _extension(**fields: object) -> dict:
    return {
        "title": "Review comment",
        "description": "A comment with a severity.",
        "is_a": "Comment",
        "class_uri": "oa:Annotation",
        "annotations": {"rp_extends": "Comment"},
        "slots": ["severity"],
        **fields,
    }


def _extends(value: object, **fields: object) -> dict:
    return _extension(annotations={"rp_extends": value}, **fields)


def _module(classes: dict, slots: dict | None = None, name: str = "rev") -> dict:
    return {
        "id": f"https://example.org/ns/{name}",
        "name": name,
        "title": name,
        "description": f"The {name} module.",
        "prefixes": PREFIXES,
        "default_prefix": "ex",
        "default_range": "string",
        "imports": IMPORTS,
        "classes": classes,
        "slots": slots
        if slots is not None
        else {"severity": {"slot_uri": "ex:severity", "description": "How bad."}},
    }


def _problems(tmp_path: Path, module: dict) -> list[tuple[str, str]]:
    (tmp_path / "rev.yaml").write_text(yaml.safe_dump(module), encoding="utf-8")
    found = extension_problems(load_schema(tmp_path / "rev.yaml"))
    return [(p.element, p.message.split()[0]) for p in found]


def _plain(name: str, **fields: object) -> dict:
    return {"title": name, "description": name, **fields}


def _attributes(**attributes: object) -> Callable[[], dict]:
    return lambda: _module({"ReviewComment": _extension(slots=[], attributes=attributes)}, slots={})


def _own_slot(uri: str) -> Callable[[], dict]:
    return lambda: _module(
        {"ReviewComment": _extension(slots=["note"])},
        slots={"note": {"slot_uri": uri, "description": "A note."}},
    )


ROWS = [
    # -- a name that names nothing usable
    pytest.param(
        lambda: _module({"ReviewComment": _extends("ReviewComment")}),
        [("ReviewComment", "E1")],
        id="extends-itself",
    ),
    pytest.param(
        lambda: _module({"ReviewComment": _extends(" Comment")}),
        [("ReviewComment", "E1")],
        id="leading-space",
    ),
    pytest.param(
        lambda: _module({"ReviewComment": _extends("Comment ")}),
        [("ReviewComment", "E1")],
        id="trailing-space",
    ),
    pytest.param(
        lambda: _module({"ReviewComment": _extends("comment")}),
        [("ReviewComment", "E1")],
        id="lower-case",
    ),
    pytest.param(
        lambda: _module({"ReviewComment": _extends("COMMENT")}),
        [("ReviewComment", "E1")],
        id="upper-case",
    ),
    pytest.param(
        lambda: _module({"ReviewComment": _extends("Comment\n")}),
        [("ReviewComment", "E1")],
        id="trailing-newline",
    ),
    pytest.param(
        lambda: _module({"ReviewComment": _extends(5)}),
        [("ReviewComment", "E1")],
        id="integer-value",
    ),
    pytest.param(
        lambda: _module({"ReviewComment": _extends(True)}),
        [("ReviewComment", "E1")],
        id="bool-value",
    ),
    pytest.param(
        lambda: _module({"ReviewComment": _extends(["Comment"])}),
        [("ReviewComment", "E1")],
        id="list-value",
    ),
    pytest.param(
        lambda: _module({"ReviewComment": _extends("Comment, Comment")}),
        [("ReviewComment", "E1")],
        id="comma-list",
    ),
    # -- inheritance shapes
    pytest.param(
        lambda: _module({"A": _extension(is_a="B"), "B": _extension(is_a="A")}),
        [("A", "E3"), ("B", "E3"), ("B", "E7")],
        id="cyclic-is-a",
    ),
    pytest.param(
        lambda: _module({"ReviewComment": _extension(is_a="ReviewComment")}),
        [("ReviewComment", "E3")],
        id="is-a-itself",
    ),
    pytest.param(
        lambda: _module(
            {
                "ReviewComment": _extension(),
                "Sub": _extension(
                    is_a="ReviewComment", annotations={"rp_extends": "ReviewComment"}
                ),
            }
        ),
        [("Sub", "E1")],
        id="extension-of-an-extension",
    ),
    pytest.param(
        lambda: _module(
            {
                "ReviewComment": _extension(),
                "Sub": _plain("Sub", is_a="ReviewComment", class_uri="oa:Annotation"),
            }
        ),
        [("Sub", "E8")],
        id="undeclared-subclass-of-the-extension",
    ),
    pytest.param(
        lambda: _module(
            {
                "ReviewComment": _extension(),
                "Mixy": _plain(
                    "Mixy", is_a="Comment", mixins=["ReviewComment"], class_uri="oa:Annotation"
                ),
            }
        ),
        [("Mixy", "E8")],
        id="multiple-inheritance-with-the-extension-as-mixin",
    ),
    pytest.param(
        lambda: _module(
            {
                "ReviewComment": _extension(),
                "Other": _plain("Other", is_a="Comment", class_uri="ex:Other"),
            }
        ),
        [],
        id="a-subclass-on-its-own-iri-is-no-extension",
    ),
    pytest.param(
        lambda: _module({"ReviewComment": _extension(is_a="Described", mixins=["Comment"])}),
        [("ReviewComment", "E3"), ("ReviewComment", "E5")],
        id="is-a-a-mixin-and-the-target-as-a-mixin",
    ),
    pytest.param(
        lambda: _module({"ReviewComment": _extends("Described", is_a="Described")}),
        [("ReviewComment", "E2"), ("ReviewComment", "E4")],
        id="extends-a-toolkit-mixin",
    ),
    # -- the slots an extension adds
    pytest.param(
        _attributes(severity={"description": "How bad."}), [], id="an-attribute-of-its-own"
    ),
    pytest.param(
        _attributes(severity={"description": "x", "required": True}),
        [("ReviewComment", "E5")],
        id="a-required-attribute",
    ),
    pytest.param(
        _attributes(severity={"description": "x", "slot_uri": "oa:bodyValue"}),
        [("ReviewComment", "E6")],
        id="an-attribute-on-a-toolkit-iri",
    ),
    pytest.param(
        _attributes(body_value={"description": "x", "slot_uri": "ex:other", "required": True}),
        [("ReviewComment", "E5")],
        id="an-attribute-redefining-an-inherited-slot",
    ),
    pytest.param(
        _attributes(body_value={"description": "x", "range": "integer", "multivalued": True}),
        [("ReviewComment", "E5")],
        id="an-attribute-retyping-an-inherited-slot",
    ),
    pytest.param(
        _attributes(body_value={"description": "x", "slot_uri": "oa:bodyValue"}),
        [("ReviewComment", "E5"), ("ReviewComment", "E6")],
        id="an-attribute-redefining-an-inherited-slot-on-its-iri",
    ),
    pytest.param(
        _own_slot("rdf:type"),
        [("ReviewComment", "E6")],
        id="own-slot-on-rdf-type",
        marks=pytest.mark.xfail(
            strict=True,
            raises=AssertionError,
            reason="DEFECT: extension.py:82 E6 compares only the IRIs of the target's slots, so an own slot on rdf:type, "
            "the predicate of the class typing, passes; "
            "tracked under the floor, see the stage 3 follow-up issue",
        ),
    ),
    pytest.param(
        _own_slot("http://www.w3.org/ns/oa#hasTarget"),
        [("ReviewComment", "E6")],
        id="own-slot-on-has-target-spelled-out",
    ),
    pytest.param(_own_slot("dcterms:created"), [("ReviewComment", "E6")], id="own-slot-on-created"),
    pytest.param(_own_slot("oa:bodyValue"), [("ReviewComment", "E6")], id="own-slot-on-body-value"),
    pytest.param(
        _own_slot("http://www.w3.org/ns/oa#bodyValue"),
        [("ReviewComment", "E6")],
        id="own-slot-on-body-value-spelled-out",
    ),
]


@pytest.mark.parametrize(("build", "expected"), ROWS)
def test_a_hostile_extension_is_answered_with_its_problems_never_an_exception(
    tmp_path: Path, build: Callable[[], dict], expected: list[tuple[str, str]]
) -> None:
    assert _problems(tmp_path, build()) == expected
