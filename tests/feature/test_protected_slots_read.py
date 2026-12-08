"""Scenarios of ``protected_slots_read.feature``: a protected slot is hidden on every read path (rp-access).

The world and the steps are those of ``protected_slots_steps``, shared with ``protected_slots_write.feature``.
"""

import pytest
from pytest_bdd import scenarios

from tests.feature import protected_slots_steps as steps

SPEC = ("rp-access", "Protected slots are hidden from callers without access")
SPEC_SCENARIOS = {
    "A reader's answer holds no value of a protected slot": pytest.mark.spec(
        *SPEC, "a reader cannot see a protected slot"
    ),
    "A librarian is shown the protected slot": pytest.mark.spec(
        *SPEC, "a reader cannot see a protected slot"
    ),
    "A hidden slot takes its owned parts with it": pytest.mark.spec(
        *SPEC, "a hidden slot takes its owned parts with it"
    ),
    "A filter or a sort on a protected slot is refused": pytest.mark.spec(
        *SPEC, "a filter would reveal a protected value"
    ),
    "A referrer through a protected slot is not listed": pytest.mark.spec(
        *SPEC, "a referrer through a protected slot"
    ),
}

scenarios("protected_slots_read.feature")

# the steps and the worlds fixture, registered as this module's own
globals().update(
    {name: obj for name, obj in vars(steps).items() if name.startswith("pytestbdd_")}
    | {"worlds": steps.worlds}
)
