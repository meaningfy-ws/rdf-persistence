"""Steps of ``collection_holder_class.feature``: a holder is named by its own kind and read where it is served.

The world and the steps are those of ``holder_steps``, which ``subclass_holders.feature`` shares.
"""

import pytest
from pytest_bdd import scenarios

from tests.feature import holder_steps

SPEC_SCENARIOS = {
    "Each holder is named by its own kind and read where the library serves it": [
        pytest.mark.spec(
            "rp-service-api",
            "The router serves the collections that hold an aggregate",
            "a holder of a subclass collection",
        ),
        pytest.mark.spec(
            "rp-service-api",
            "The router serves the collections that hold an aggregate",
            "a holder of a subclass collection with a path of its own",
        ),
    ]
}

# The world fixture and the steps, registered as fixtures of this module.
globals().update(
    {name: fixture for name, fixture in vars(holder_steps).items() if name.startswith("pytestbdd_")}
    | {"world": holder_steps.world}
)

scenarios("collection_holder_class.feature")
