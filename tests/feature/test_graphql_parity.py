"""Scenarios of ``graphql_parity.feature`` in memory: GraphQL answers and refuses as the HTTP API does.

The world, the acts and the steps are those of ``tests.parity_world``, shared with the container run.
"""

from collections.abc import Iterator

import pytest
from pytest_bdd import scenarios

from tests import parity_world

CAPABILITY = "rp-graphql-surface"
SERVES = "A read-only GraphQL endpoint serves the schema's aggregates"
CHECKED = "GraphQL reads pass the same access check as the HTTP API"
BOUNDS = "GraphQL bounds what a request costs"
PARENTS = "A parent class is served with each item's own fields"
SPEC_SCENARIOS = {
    "the same reads": [
        pytest.mark.spec(CAPABILITY, SERVES, "a page with filters"),
        pytest.mark.spec(CAPABILITY, CHECKED, "the same books as the HTTP API"),
        pytest.mark.spec(CAPABILITY, PARENTS, "a page of mixed classes"),
    ],
    "the same refused reads": [
        pytest.mark.spec(CAPABILITY, SERVES, "a condition the listing refuses"),
        pytest.mark.spec(CAPABILITY, CHECKED, "a prohibited book"),
    ],
    "the same order for each sort": pytest.mark.spec(CAPABILITY, SERVES, "a page with filters"),
    "a value that tries an injection": pytest.mark.spec(
        CAPABILITY, BOUNDS, "a filter value that tries an injection"
    ),
    "a closed slot has no other way in": pytest.mark.spec(
        CAPABILITY, CHECKED, "the same books as the HTTP API"
    ),
}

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
