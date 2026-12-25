"""The toolkit's OpenAPI components sit with the generated service models of each served schema (TC-54)."""

import pytest

from rdf_persistence.api.services.components import served_folders


@pytest.mark.spec(
    "rp-generation",
    "Technical models are generated apart from domain models",
    "a served group used by an adapter",
)
@pytest.mark.spec("rp-service-api", confidence="medium")
def test_the_toolkit_components_files_are_found_under_the_generated_service_models():
    folders = served_folders()
    iris, persistence, migrations, access, tenancy, events = folders[:6]
    collections, collaboration, prefixes, workflow, service = folders[6:]
    assert iris.parts[-3:] == ("iris", "services", "generated"), "the iris theme's served schema"
    assert persistence.parts[-3:] == ("persistence", "services", "generated"), "persistence's"
    assert migrations.parts[-3:] == ("migrations", "services", "generated"), "migrations'"
    assert access.parts[-3:] == ("adapters", "generated", "callers"), "access'"
    assert tenancy.parts[-3:] == ("tenancy", "services", "generated"), "tenancy's"
    assert events.parts[-3:] == ("events", "adapters", "generated"), "events'"
    assert collections.parts[-3:] == ("reference_collections", "services", "generated"), "theirs"
    assert collaboration.parts[-3:] == ("collaboration", "services", "generated"), "collaboration's"
    assert prefixes.parts[-3:] == ("prefixes", "services", "generated"), "prefixes'"
    assert workflow.parts[-3:] == ("workflow", "services", "generated"), "workflow's"
    assert service.parts[-3:] == ("api", "entrypoints", "generated"), "the api theme's schema"
    assert all((folder / "openapi-components.json").is_file() for folder in folders)
