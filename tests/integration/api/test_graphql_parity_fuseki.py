"""The rows of ``graphql_parity.feature`` on the store container (graphql-read-write D-18)."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from pytest_bdd import scenarios

from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings
from rdf_persistence.persistence.adapters.fuseki import FusekiStore
from tests import parity_runner, parity_world
from tests.toy_service import unique_prefix

SPEC_SCENARIOS = parity_world.SPEC_SCENARIOS

scenarios(str(Path(__file__).parents[2] / "feature" / "graphql_parity.feature"))

# the steps and the acts fixture, registered as this module's own
globals().update(parity_world.steps())


@pytest.fixture(scope="module")
def parity(fuseki, toolkit: ToolkitSettings) -> Iterator[parity_runner.Parity]:
    store = FusekiStore(fuseki.url, fuseki.user, fuseki.password, http=toolkit.http)
    with parity_runner.parity_of(store, unique_prefix()) as world:
        yield world
