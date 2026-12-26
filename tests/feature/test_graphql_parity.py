"""Scenarios of ``graphql_parity.feature`` in memory: GraphQL answers and refuses as the HTTP API does.

The world, the acts and the steps are those of ``tests.parity_world``, shared with the container run.
"""

from collections.abc import Iterator

import pytest
from pytest_bdd import scenarios

from tests import parity_world

SPEC_SCENARIOS = parity_world.SPEC_SCENARIOS

scenarios("graphql_parity.feature")

# the steps and the acts fixture, registered as this module's own
globals().update(
    {name: obj for name, obj in vars(parity_world).items() if name.startswith("pytestbdd_")}
    | {"acts": parity_world.acts}
)


@pytest.fixture(scope="module")
def parity() -> Iterator[parity_world.Parity]:
    with parity_world.parity_of() as world:
        yield world
