"""rp-metamodel scenario "an application imports only what it uses" (fixture partial.yaml)."""

import shutil
from pathlib import Path

import pytest

from rdf_persistence_generation.cli import main

from .golden import TOY
from .terms import terms_of

pytestmark = pytest.mark.spec(
    "rp-metamodel",
    "The metamodel ships as separate modules",
    "an application imports only what it uses",
)

LEAKED = ("TenantAccess", "Grant", "StoredFile", "Provenanced")
OUTPUTS = {
    "classes": "domain/generated/partial.py",
    "shapes": "domain/generated/shapes.ttl",
    "context": "domain/generated/context.jsonld",
    "typescript": "web/partial.ts",
}


@pytest.fixture(scope="module")
def partial(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The partial schema generated with every artefact; returns the project folder."""
    project = tmp_path_factory.mktemp("partial") / "partial"
    project.mkdir()
    shutil.copy(TOY / "partial.yaml", project)
    (project / "pyproject.toml").write_text(
        '[tool.rp-generate]\nschema = "partial.yaml"\npackage = "partial.domain.generated"\n'
        'python = "domain/generated"\ntypescript = "web"\nmigrations = "migrations"\n'
    )
    assert main(["--project", str(project / "pyproject.toml")]) == 0, "the run failed"
    return project


@pytest.mark.slow
def test_the_application_class_is_generated(partial: Path) -> None:
    assert "class Shelf(" in (partial / OUTPUTS["classes"]).read_text(), "the class is missing"


@pytest.mark.parametrize("artefact", OUTPUTS)
@pytest.mark.parametrize("absent", LEAKED)
def test_no_class_of_a_module_the_schema_does_not_import_is_in_any_artefact(
    partial: Path, artefact: str, absent: str
) -> None:
    path = partial / OUTPUTS[artefact]
    leaked_in = [term for term in terms_of(path) if absent in term]
    assert leaked_in == [], (
        f"{absent} leaked into the {artefact} from a module not imported: {leaked_in[:3]}"
    )
