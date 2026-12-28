"""Scenarios of ``graphql_parity.feature`` in memory: GraphQL answers and refuses as the HTTP API does.

The world, the acts and the steps are those of ``tests.parity_world``, shared with the container run.
"""

from collections.abc import Iterator

import pytest
from pytest_bdd import scenarios

from tests import parity_runner, parity_world

SPEC_SCENARIOS = parity_world.SPEC_SCENARIOS

scenarios("graphql_parity.feature")

# the steps and the acts fixture, registered as this module's own
globals().update(parity_world.steps())


@pytest.fixture(scope="module")
def parity() -> Iterator[parity_runner.Parity]:
    with parity_runner.parity_of() as world:
        yield world
