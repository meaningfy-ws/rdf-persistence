"""The first-api example's model stays a cut of the toy library it is taken from."""

from pathlib import Path
from typing import Any

import pytest
import yaml

pytestmark = pytest.mark.spec("rp-generation", confidence="medium")

EXAMPLE = Path(__file__).parents[3] / "examples" / "first-api"
TOY = Path(__file__).parents[2] / "fixtures" / "library"
TOY_MODULES = ("library_tenant.yaml", "books.yaml", "library_access.yaml")
KEPT_ELEMENT_KEYS = ("title", "description", "class_uri", "slot_uri", "range", "multivalued")


def _elements(files: list[Path], section: str) -> dict[str, dict[str, Any]]:
    """The ``classes`` or ``slots`` of the given schema files, by name."""
    found: dict[str, dict[str, Any]] = {}
    for file in files:
        found.update(yaml.safe_load(file.read_text()).get(section) or {})
    return found


@pytest.mark.parametrize("section", ["classes", "slots"])
def test_every_element_of_the_example_is_defined_identically_in_the_toy(section: str) -> None:
    ours = _elements([EXAMPLE / "models" / "library.yaml"], section)
    toys = _elements([TOY / name for name in TOY_MODULES], section)

    assert ours, f"the example defines {section}"
    for name, element in ours.items():
        assert name in toys, f"{name} is not in the toy library"
        for key in KEPT_ELEMENT_KEYS:
            assert element.get(key) == toys[name].get(key), f"{name}: {key} differs from the toy"
        for key in ("mixins", "slots", "is_a"):  # the toy may add more, never differ
            assert set(_as_list(element.get(key))) <= set(_as_list(toys[name].get(key))), (
                f"{name}: {key} is not in the toy's"
            )
        assert element.get("annotations") == _kept(toys[name].get("annotations"), element), (
            f"{name}: annotations differ from the toy"
        )


def _as_list(value: Any) -> list[str]:
    return [] if value is None else [value] if isinstance(value, str) else list(value)


def _kept(annotations: dict[str, Any] | None, element: dict[str, Any]) -> dict[str, Any] | None:
    """The toy's annotations restricted to the keys the example's element has (the toy may carry more)."""
    ours = element.get("annotations")
    if ours is None or annotations is None:
        return annotations if ours is not None else None
    return {key: annotations.get(key) for key in ours}
