"""Load the container fixtures for the integration tests; the unit lane never imports testcontainers."""

from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from rdf_persistence import FusekiStore
from rdf_persistence.api import ToolkitSettings
from rdf_persistence.persistence.adapters.oxigraph import OxigraphStore
from tests.conftest import load_container_plugin


def pytest_configure(config: pytest.Config) -> None:
    """Register the container fixtures plugin (needs the extra ``rdf-persistence[testkit]``)."""
    load_container_plugin(config)


@pytest.fixture(scope="session")
def toolkit() -> ToolkitSettings:
    """The toolkit's settings, once per session: every adapter of the lane takes its group from here.

    A test that needs another value builds the group with ``replaced()`` (validated, so a misspelt
    option is an error), never ``model_copy(update=...)`` or an ad-hoc mapping.
    """
    return ToolkitSettings()


@pytest.fixture
async def fuseki_store(fuseki, toolkit: ToolkitSettings) -> AsyncIterator[FusekiStore]:
    """A client of the session's Fuseki container."""
    async with FusekiStore(fuseki.url, fuseki.user, fuseki.password, http=toolkit.http) as client:
        yield client


@pytest.fixture
async def oxigraph_store(tmp_path: Path) -> AsyncIterator[OxigraphStore]:
    """An embedded store on an empty directory; no container."""
    async with OxigraphStore(tmp_path / "oxigraph") as adapter:
        yield adapter


@pytest.fixture
def store(fuseki_store: FusekiStore) -> FusekiStore:
    """The store the lane's tests run on."""
    return fuseki_store
