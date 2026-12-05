"""PD-27 item 7: every generated Python module imports (the generated code compiles)."""

import importlib
import pkgutil

import pytest

import rdf_persistence.core.domain.generated
import rdf_persistence_generation.generated
from tests.fixtures.library.domain import generated as toy_generated

pytestmark = pytest.mark.spec(
    "rp-generation", "LinkML is the single source of every model artefact", confidence="medium"
)

PACKAGES = [
    rdf_persistence.core.domain.generated,
    rdf_persistence_generation.generated,
    toy_generated,
]


def generated_modules() -> list[str]:
    return sorted(
        info.name
        for package in PACKAGES
        for info in pkgutil.walk_packages(package.__path__, f"{package.__name__}.")
    )


@pytest.mark.parametrize("module", generated_modules())
def test_the_generated_module_imports(module: str) -> None:
    assert importlib.import_module(module), f"{module} failed to import"
