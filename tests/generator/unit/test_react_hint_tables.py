"""The React layer's hint tables equal the generator's form terms (react-layer D-5, D-10)."""

import re
from collections.abc import Mapping
from pathlib import Path

import pytest

from rdf_persistence_generation import form_terms
from rdf_persistence_generation.form_terms import EDITORS, VIEWERS

pytestmark = pytest.mark.spec(
    "rp-react-layer",
    "Every field can be the application's own",
    "a field rendered by the application",
)

LAYER = Path(__file__).parents[3] / "rdf_persistence_generation/templates/typescript/rp_react"
NAMESPACES = {"SHUI": form_terms.SHUI, "RP": str(form_terms.REFERENCES).removesuffix("references")}


def table(source: str, name: str) -> dict[str, str]:
    """The ``key: "value"`` pairs of the object literal bound to ``name`` in the TypeScript ``source``."""
    body = re.search(rf"\b{name}\b[^=]*=\s*\{{(.*?)\}};", source, re.DOTALL)
    assert body, f"{name} is not a table of the layer"
    return dict(re.findall(r"(\w+):\s*\"([^\"]*)\"", body.group(1)))


def hint_iris(source: str) -> dict[str, str]:
    """``HINT_IRIS`` with each ``${NAMESPACE}name`` expanded."""
    body = re.search(r"\bHINT_IRIS\b\s*=\s*\{(.*?)\};", source, re.DOTALL)
    assert body, "HINT_IRIS is not a table of the layer"
    return {
        key: NAMESPACES.get(prefix, prefix) + local
        for key, prefix, local in re.findall(r"(\w+):\s*`\$\{(\w+)\}(\w+)`", body.group(1))
    }


def drift(python: Mapping[str, object], layer: Mapping[str, str], kinds: set[str]) -> list[str]:
    """The names the two sides do not share, and the layer's kinds that are not a ``FieldKind``."""
    problems = [f"{name} is only in form_terms.py" for name in sorted(set(python) - set(layer))]
    problems += [f"{name} is only in the layer" for name in sorted(set(layer) - set(python))]
    problems += [
        f"{name} maps to {kind}, not a FieldKind"
        for name, kind in sorted(layer.items())
        if kind not in kinds
    ]
    return problems


def field_kinds(shapes: str) -> set[str]:
    union = re.search(r"type FieldKind\s*=(.*?);", shapes, re.DOTALL)
    assert union, "FieldKind is not a type of shapes.ts"
    return set(re.findall(r"\"(\w+)\"", union.group(1)))


FIELDS = (LAYER / "fields.tsx").read_text(encoding="utf-8")
SHAPES = (LAYER / "shapes.ts").read_text(encoding="utf-8")
KINDS = field_kinds(SHAPES)


@pytest.mark.parametrize(
    ("table_name", "names", "extra", "expected"),
    [
        ("EDITOR_KINDS", EDITORS, None, []),
        ("VIEWER_KINDS", VIEWERS, None, []),
        ("EDITOR_KINDS", EDITORS, "madeUpEditor", ["madeUpEditor is only in form_terms.py"]),
        ("VIEWER_KINDS", VIEWERS, "madeUpViewer", ["madeUpViewer is only in form_terms.py"]),
    ],
    ids=[
        "editors equal",
        "viewers equal",
        "an editor added to Python alone",
        "a viewer added to Python alone",
    ],
)
def test_every_editor_and_viewer_name_maps_to_a_kind(table_name, names, extra, expected):
    python = {**names, **({extra: object()} if extra else {})}
    assert drift(python, table(FIELDS, table_name), KINDS) == expected, (
        "the drift between form_terms.py and the layer"
    )


def test_a_name_only_the_layer_has_is_named():
    assert drift({}, {"extra": "text"}, KINDS) == ["extra is only in the layer"], (
        "a layer-only name"
    )


def test_a_kind_that_is_not_a_field_kind_is_named():
    assert drift({"x": 1}, {"x": "nonsense"}, KINDS) == ["x maps to nonsense, not a FieldKind"], (
        "a bad kind"
    )


def test_the_hint_iris_are_those_of_form_terms():
    expected = {
        "readOnly": str(form_terms.READ_ONLY),
        "editor": str(form_terms.EDITOR),
        "viewer": str(form_terms.VIEWER),
        "references": str(form_terms.REFERENCES),
    }
    found = hint_iris(SHAPES)
    assert {key: found.get(key) for key in expected} == expected, "HINT_IRIS against form_terms.py"
